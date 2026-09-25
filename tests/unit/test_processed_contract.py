"""Synthetic submitted records test the adapter, not production output."""

from copy import deepcopy
import json
from pathlib import Path
import pytest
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
    if "bbox" in ref:
        record.update(
            record_kind="area_statistic",
            geometry_type="bbox",
            statistic="mean",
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
        record.update(record_kind="point_value", geometry_type="point")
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
