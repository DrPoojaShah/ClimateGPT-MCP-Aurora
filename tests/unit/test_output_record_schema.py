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
    pq = pytest.importorskip("pyarrow.parquet")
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
    power = [r for r in build_records() if r["source_id"] == "nasa_power"]
    assert len(power) == 7
    for record in power:
        assert record["unit"] == "kWh/m2/day"
        assert record["temporal_interpretation"] == "historical_dated"
        assert record["period_start"] == record["period_end"]
        assert record["time_standard"] == "LST"
        assert record["retrieved_at"] is not None
