"""Tests for the generic output schema (01A-76) and its committed samples.

Checks that every serialisation carries the same records with the same meaning,
and that unavailable data are never represented as zero or a substitute value.
"""

import csv
import json
from copy import deepcopy
from pathlib import Path

import pytest

from scripts.make_schema_samples import build_records, response_examples, write_samples
from src.schema.output_record import FIELDS, validate_record

SAMPLES = Path(__file__).parents[2] / "docs" / "schema" / "samples"


def by_id(records):
    return {r["record_id"]: r for r in records}


def test_every_sample_record_is_valid():
    for record in build_records() + response_examples():
        assert validate_record(record) == [], record["record_id"]


def test_committed_samples_match_the_generator(tmp_path):
    """Samples are regenerated identically from the script (01A-75 Scenario 2)."""
    write_samples(tmp_path)
    for name in ("json", "csv", "geojson", "metadata.json"):
        fresh = (tmp_path / f"output_records.{name}").read_text()
        committed = (SAMPLES / f"output_records.{name}").read_text()
        assert fresh == committed, f"output_records.{name} is out of date"


def test_json_and_geojson_carry_identical_records():
    records = json.loads((SAMPLES / "output_records.json").read_text())["records"]
    geo = json.loads((SAMPLES / "output_records.geojson").read_text())
    properties = [f["properties"] for f in geo["features"]]
    assert records == properties
    assert geo["metadata"]["crs"] == "EPSG:4326"


def test_csv_round_trips_to_the_same_records():
    expected = by_id(build_records())
    with open(SAMPLES / "output_records.csv", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert list(rows[0]) == list(FIELDS)
    assert len(rows) == len(expected)
    for row in rows:
        record = expected[row["record_id"]]
        for name, (kind, _) in FIELDS.items():
            if record[name] is None:
                assert row[name] == "", f"{row['record_id']}.{name} should be empty"
            elif kind == "float":
                assert float(row[name]) == pytest.approx(record[name])
            else:
                assert row[name] != ""


def test_parquet_has_typed_nulls_and_same_records():
    import pyarrow.parquet as pq

    table = pq.read_table(SAMPLES / "output_records.parquet")
    assert table.column_names == list(FIELDS)
    assert str(table.schema.field("value").type) == "double"
    assert by_id(table.to_pylist()) == by_id(build_records())


@pytest.mark.parametrize("fmt", ["json", "geojson", "csv"])
def test_nodata_is_null_not_zero_in_every_format(fmt):
    """Reykjavik is masked in GSA (01A-68); it must stay null with a reason."""
    if fmt == "csv":
        with open(SAMPLES / "output_records.csv", newline="") as handle:
            row = next(
                r for r in csv.DictReader(handle) if "reykjavik" in r["record_id"]
            )
        assert row["value"] == ""
    else:
        data = json.loads((SAMPLES / f"output_records.{fmt}").read_text())
        items = data.get("records") or [f["properties"] for f in data["features"]]
        row = next(r for r in items if "reykjavik" in r["record_id"])
        assert row["value"] is None
    assert row["status"] == "unavailable"
    assert row["reason"] == "masked_in_bounds"


def test_area_statistic_reports_counts_and_coverage():
    area = by_id(build_records())["gsa:PVOUT:virginia-bbox:mean"]
    assert area["n_valid"] + area["n_missing"] == area["n_expected"]
    assert area["completeness"] == "partial"
    assert area["weighting"] == "unweighted"


def test_comparison_states_direction_and_uncertainty():
    comparison = by_id(build_records())["gsa:PVOUT:fairfax-minus-richmond"]
    assert comparison["value"] == pytest.approx(4.010 - 4.136, abs=1e-9)
    assert comparison["within_uncertainty"] is True  # 3 % < 5 % rule (L5)


@pytest.mark.parametrize(
    "change,problem",
    [
        ({"value": 0.0}, "must have value null"),
        ({"value": float("nan"), "status": "available", "reason": None}, "finite"),
        ({"value": True, "status": "available", "reason": None}, "not bool"),
        ({"reason": "timeout"}, "not valid for status"),
        ({"status": "mystery"}, "not in"),
        ({"unit": None}, "unit must not be null"),
    ],
)
def test_validator_rejects_misleading_records(change, problem):
    record = deepcopy(by_id(build_records())["gsa:PVOUT:reykjavik"])
    record.update(change)
    assert any(problem in p for p in validate_record(record))


def test_validator_rejects_available_aggregate_with_no_valid_cells():
    record = deepcopy(by_id(build_records())["gsa:PVOUT:virginia-bbox:mean"])
    record.update(n_valid=0, n_missing=record["n_expected"], coverage=0.0)
    assert any("R-G4" in p for p in validate_record(record))


def test_power_records_are_dated_radiation_not_pv_output():
    power = [
        r
        for r in build_records()
        if r["source_id"] == "nasa_power" and r["record_kind"] == "point_value"
    ]
    assert len(power) == 7
    for record in power:
        assert record["unit"] == "kWh/m2/day"
        assert record["temporal_interpretation"] == "historical_dated"
        assert record["period_start"] == record["period_end"]
        assert record["time_standard"] == "LST"
        assert record["retrieved_at"] is not None


def test_derived_statistic_sample_is_a_dated_calculated_value():
    """01A-128: a per-place calculated value is distinguishable from a direct one."""
    record = by_id(build_records())["power:ALLSKY_SFC_SW_DWN:fairfax:2015-2019:mean"]
    assert record["record_kind"] == "derived_statistic"
    assert record["data_basis"] == "derived"
    assert record["statistic"] == "mean"
    assert record["weighting"] == "day_weighted_calendar"
    assert record["operands"] is None
    assert record["period_start"] != record["period_end"]
    assert record["n_valid"] + record["n_missing"] == record["n_expected"]
    assert validate_record(record) == []


@pytest.mark.parametrize(
    "change, message",
    [
        ({"data_basis": "grid_cell"}, "derived_statistic needs data_basis derived"),
        ({"statistic": None}, "derived_statistic needs statistic"),
        ({"weighting": None}, "derived_statistic needs weighting"),
        ({"coverage": None}, "derived_statistic needs coverage"),
        ({"operands": ["a", "b"]}, "derived_statistic must have operands null"),
        (
            {"within_uncertainty": False},
            "derived_statistic must have within_uncertainty null",
        ),
        ({"n_valid": 4}, "n_valid + n_missing must equal n_expected"),
        ({"coverage": 0.5}, "coverage must equal n_valid / n_expected"),
        ({"query_lat": None}, "derived_statistic needs query_lat and query_lon"),
        ({"geometry_type": "bbox"}, "derived_statistic needs geometry_type point"),
    ],
)
def test_derived_statistic_rejects_inconsistent_metadata(change, message):
    record = deepcopy(
        by_id(build_records())["power:ALLSKY_SFC_SW_DWN:fairfax:2015-2019:mean"]
    )
    record.update(change)
    assert message in validate_record(record)


def test_derived_statistic_with_zero_valid_inputs_cannot_be_available():
    record = deepcopy(
        by_id(build_records())["power:ALLSKY_SFC_SW_DWN:fairfax:2015-2019:mean"]
    )
    record.update(n_valid=0, n_missing=5, coverage=0.0)
    assert "zero valid inputs cannot be available (R-G4)" in validate_record(record)


@pytest.mark.parametrize("basis", ["cell_at_point", "grid_cell"])
def test_point_value_accepts_direct_data_bases(basis):
    record = deepcopy(by_id(build_records())["gsa:PVOUT:fairfax"])
    record["data_basis"] = basis
    assert validate_record(record) == []


@pytest.mark.parametrize("basis", ["derived", "area_statistic", None, "invalid"])
def test_point_value_rejects_inconsistent_data_basis(basis):
    record = deepcopy(by_id(build_records())["gsa:PVOUT:fairfax"])
    record["data_basis"] = basis
    assert "point_value needs data_basis cell_at_point or grid_cell" in validate_record(
        record
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("statistic", "mean"),
        ("aggregation_method", "mean of cells"),
        ("weighting", "unweighted"),
        ("n_expected", 0),
        ("n_valid", 0),
        ("n_missing", 0),
        ("coverage", 0.0),
        ("completeness", "complete"),
        ("operands", []),
        ("within_uncertainty", False),
    ],
)
def test_point_value_rejects_each_aggregation_field(field, value):
    record = deepcopy(by_id(build_records())["gsa:PVOUT:fairfax"])
    record[field] = value
    assert f"point_value must have {field} null" in validate_record(record)


@pytest.mark.parametrize(
    "basis", ["cell_at_point", "grid_cell", "derived", None, "invalid"]
)
def test_area_statistic_rejects_inconsistent_data_basis(basis):
    record = deepcopy(by_id(build_records())["gsa:PVOUT:virginia-bbox:mean"])
    record["data_basis"] = basis
    assert "area_statistic needs data_basis area_statistic" in validate_record(record)


@pytest.mark.parametrize(
    "basis", ["cell_at_point", "grid_cell", "area_statistic", None, "invalid"]
)
def test_comparison_rejects_inconsistent_data_basis(basis):
    record = deepcopy(by_id(build_records())["gsa:PVOUT:fairfax-minus-richmond"])
    record["data_basis"] = basis
    assert "comparison needs data_basis derived" in validate_record(record)


@pytest.mark.parametrize(
    "operands",
    [None, [], ["A"], ["A", "B", "C"], "AB", 2, ["A", None], ["A", ""], ["A", " "]],
)
def test_comparison_requires_two_record_id_operands(operands):
    record = deepcopy(by_id(build_records())["gsa:PVOUT:fairfax-minus-richmond"])
    record["operands"] = operands
    assert "comparison needs exactly two operands" in validate_record(record)


@pytest.mark.parametrize("statistic", [None, "", " ", 2])
def test_comparison_requires_statistic(statistic):
    record = deepcopy(by_id(build_records())["gsa:PVOUT:fairfax-minus-richmond"])
    record["statistic"] = statistic
    assert "comparison needs a statistic" in validate_record(record)


@pytest.mark.parametrize("method", ["A minus B", ""])
def test_comparison_requires_null_aggregation_method(method):
    record = deepcopy(by_id(build_records())["gsa:PVOUT:fairfax-minus-richmond"])
    record["aggregation_method"] = method
    assert "comparison must have aggregation_method null" in validate_record(record)


def test_comparison_sample_uses_null_aggregation_method():
    record = by_id(build_records())["gsa:PVOUT:fairfax-minus-richmond"]
    assert record["data_basis"] == "derived"
    assert record["statistic"] == "difference"
    assert record["aggregation_method"] is None
    assert validate_record(record) == []


def test_mcp_comparison_fixtures_follow_schema_convention():
    fixture = Path(__file__).parents[1] / "fixtures/mcp/gsa_response_cases.json"
    cases = json.loads(fixture.read_text())["cases"]
    comparisons = [
        case["expected"]
        for case in cases
        if case["expected"]["record_kind"] == "comparison"
    ]
    assert comparisons, "No comparison fixtures found"
    for record in comparisons:
        assert record["aggregation_method"] is None
        assert validate_record(record) == [], record["record_id"]
