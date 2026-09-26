"""Synthetic submitted records test the adapter, not production output."""

from copy import deepcopy
import json
from pathlib import Path
import pytest
import numpy as np
from src.validation.processed_contract import compare_record

EVIDENCE = json.loads(
    (Path(__file__).parents[2] / "docs/validation/01A-78/reference.json").read_text()
)


def submission(ref):
    record = {
        k: ref[k]
        for k in (
            "unit",
            "status",
            "value",
            "source_product",
            "temporal_interpretation",
        )
    }
    record.update(
        source_id="gsa",
        source_version="v2.2.68",
        layer="PVOUT",
        resolution_arcsec=30.0,
        temporal_resolution="long_term",
        month=None,
        provisional=False,
        period_start=None,
        period_end=None,
        period_description=ref["period_description"],
        dataset_version="synthetic-submission",
        record_id="synthetic-record",
    )
    provenance = {
        k: ref[k]
        for k in (
            "source_archive_sha256",
            "source_raster_sha256",
            "source_version",
            "crs",
        )
    }
    provenance["dataset_version"] = "synthetic-submission"
    if "bbox" in ref:
        record.update(
            record_kind="area_statistic",
            geometry_type="bbox",
            statistic="mean",
            data_basis="area_statistic",
            area_name=ref["name"],
            aggregation_method="mean of valid cells; NoData excluded",
            variable_name="PV power potential, mean over Virginia bounding box",
            reason=None if ref["n_valid"] else "no_valid_values",
            area_bbox=",".join(map(str, ref["bbox"])),
        )
        record.update(
            {
                k: ref[k]
                for k in (
                    "n_expected",
                    "n_valid",
                    "n_missing",
                    "coverage",
                    "weighting",
                    "completeness",
                )
            }
        )
        provenance.update({k: ref[k] for k in ("bbox", "selection")})
    else:
        record.update(
            record_kind="point_value",
            geometry_type="point",
            data_basis="cell_at_point",
            variable_name=f"PV power potential ({ref['place']})",
        )
        record.update(
            {
                k: ref.get(k)
                for k in ("query_lat", "query_lon", "cell_lat", "cell_lon", "reason")
            }
        )
    return record, provenance


@pytest.mark.parametrize(
    "ref",
    EVIDENCE["references"] + [EVIDENCE["area_reference"]],
    ids=lambda r: r.get("place", r.get("name")),
)
def test_adapter_accepts_synthetic_projection_of_reference(ref):
    record, provenance = submission(ref)
    assert compare_record(record, ref, provenance) == []


@pytest.mark.parametrize(
    "field,value",
    [
        ("value", 0.0),
        ("n_valid", True),
        ("coverage", 1.0),
        ("weighting", "area_weighted"),
        ("area_bbox", "0,0,1,1"),
        ("unit", "kWh/m2/day"),
        ("source_version", "other"),
        ("temporal_interpretation", "current_condition"),
    ],
)
def test_adapter_rejects_wrong_area_semantics(field, value):
    ref = EVIDENCE["area_reference"]
    record, provenance = submission(ref)
    record[field] = value
    assert compare_record(record, ref, provenance)


def test_nodata_cannot_be_zero_and_provenance_cannot_be_omitted():
    ref = next(r for r in EVIDENCE["references"] if r["value"] is None)
    record, provenance = submission(ref)
    record["value"] = 0.0
    assert compare_record(record, ref, provenance)
    record["value"] = None
    assert compare_record(record, ref, {})


def test_point_coordinates_and_source_hash_are_checked():
    ref = EVIDENCE["references"][0]
    record, provenance = submission(ref)
    record["query_lat"] += 1
    provenance["source_archive_sha256"] = "wrong"
    result = compare_record(record, ref, provenance)
    assert any("query_lat" in e for e in result)
    assert any("source_archive_sha256" in e for e in result)


@pytest.mark.parametrize(
    "field,value",
    [
        ("area_name", "Virginia"),
        ("data_basis", "cell_at_point"),
        ("aggregation_method", "median of valid cells"),
        ("statistic", "median"),
        ("month", 6),
        ("provisional", True),
        ("provisional", 0),
        ("period_start", "2025-01-01"),
        ("period_end", "2025-12-31"),
        ("period_description", "2025 observation"),
        ("variable_name", "GHI"),
        ("dataset_version", "different-output"),
        ("reason", "imputed"),
    ],
)
def test_metadata_corruptions_are_rejected(field, value):
    ref = EVIDENCE["area_reference"]
    record, provenance = submission(ref)
    record[field] = value
    assert any(field in e for e in compare_record(record, ref, provenance))


def test_area_label_may_be_null_but_must_be_explicit():
    ref = EVIDENCE["area_reference"]
    record, provenance = submission(ref)
    record["area_name"] = None
    assert compare_record(record, ref, provenance) == []
    del record["area_name"]
    assert compare_record(record, ref, provenance)


def test_numpy_and_float32_roundoff_are_accepted_without_relaxing_metadata():
    ref = EVIDENCE["area_reference"]
    record, provenance = submission(ref)
    record["value"] = np.float32(record["value"])
    record["n_valid"] = np.int64(record["n_valid"])
    record["coverage"] = np.float64(record["coverage"])
    record["provisional"] = np.bool_(False)
    assert compare_record(record, ref, provenance) == []
    record["n_valid"] = np.bool_(True)
    assert compare_record(record, ref, provenance)
    record, provenance = submission(ref)
    record["value"] += 2e-6
    assert compare_record(record, ref, provenance)


def test_serialized_point_value_roundoff_is_accepted_but_shifted_cell_is_not():
    ref = EVIDENCE["references"][0]
    record, provenance = submission(ref)
    record["value"] = 4.136
    assert compare_record(record, ref, provenance) == []
    record["cell_lat"] += 1e-7
    assert compare_record(record, ref, provenance)


@pytest.mark.parametrize("bad", [True, -1, float("nan"), float("inf")])
def test_invalid_tolerance_rejected(bad):
    ref = EVIDENCE["area_reference"]
    record, provenance = submission(ref)
    with pytest.raises(ValueError):
        compare_record(record, ref, provenance, atol=bad)


def test_dataset_version_must_be_in_handoff():
    ref = EVIDENCE["area_reference"]
    record, provenance = submission(ref)
    del provenance["dataset_version"]
    assert compare_record(record, ref, provenance)
