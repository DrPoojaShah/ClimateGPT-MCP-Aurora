"""Opt-in checks against the full provider archive; see preprocessing README."""

import os

import pytest

from src.preprocessing.raster_pipeline import (
    VIRGINIA_BBOX,
    aggregate_bbox,
    build_area_record,
    build_point_record,
    extract_point,
    open_yearly_pvout,
)
from src.schema.output_record import validate_record


@pytest.fixture(scope="module")
def pvout_dataset():
    if os.environ.get("GSA_RUN_REAL_DATA_TESTS") != "1":
        pytest.skip("Set GSA_RUN_REAL_DATA_TESTS=1 with the provider ZIP installed")
    dataset = open_yearly_pvout()
    yield dataset
    dataset.close()


def test_fairfax_point_extraction(pvout_dataset):
    result = extract_point(
        pvout_dataset,
        38.8304,
        -77.3078,
    )

    assert result["status"] == "available"
    assert result["reason"] is None
    assert result["value"] == pytest.approx(4.0100002, abs=1e-5)
    assert result["row"] == 3140
    assert result["col"] == 12323


def test_reykjavik_preserves_nodata(pvout_dataset):
    result = extract_point(
        pvout_dataset,
        64.1466,
        -21.9426,
    )

    assert result["status"] == "unavailable"
    assert result["reason"] == "masked_in_bounds"
    assert result["value"] is None


def test_virginia_bbox_aggregation(pvout_dataset):
    result = aggregate_bbox(
        pvout_dataset,
        VIRGINIA_BBOX,
    )

    assert result["status"] == "available"
    assert result["value"] == pytest.approx(3.9276065, abs=1e-5)
    assert result["n_expected"] == 355212
    assert result["n_valid"] == 345750
    assert result["n_missing"] == 9462
    assert result["coverage"] == pytest.approx(
        345750 / 355212,
        abs=1e-6,
    )
    assert result["completeness"] == "partial"


def test_point_record_passes_schema(pvout_dataset):
    record = build_point_record(
        pvout_dataset,
        "gsa:PVOUT:fairfax-va",
        38.8304,
        -77.3078,
    )

    assert validate_record(record) == []


def test_nodata_record_passes_schema(pvout_dataset):
    record = build_point_record(
        pvout_dataset,
        "gsa:PVOUT:reykjavik",
        64.1466,
        -21.9426,
    )

    assert record["value"] is None
    assert record["status"] == "unavailable"
    assert record["reason"] == "masked_in_bounds"
    assert validate_record(record) == []


def test_area_record_passes_schema(pvout_dataset):
    record = build_area_record(
        pvout_dataset,
        "gsa:PVOUT:virginia-bbox:mean",
        "Virginia bounding box",
    )

    assert record["n_valid"] == 345750
    assert record["n_missing"] == 9462
    assert validate_record(record) == []
