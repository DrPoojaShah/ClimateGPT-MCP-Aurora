"""Offline unit coverage using a tiny real GeoTIFF, not the provider archive."""

import csv
import json

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from src.preprocessing import raster_pipeline as pipeline
from src.schema.output_record import validate_record


@pytest.fixture
def pvout_dataset(tmp_path):
    path = tmp_path / "pvout.tif"
    # Four 30-arcsecond cells: valid zero, two positive values, source NoData.
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=2,
        height=2,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=from_origin(-78, 39, 1 / 120, 1 / 120),
        nodata=np.nan,
    ) as dataset:
        dataset.write(np.array([[0, 2], [4, np.nan]], dtype="float32"), 1)
    with rasterio.open(path) as dataset:
        yield dataset


def point(dataset, row, col):
    lon, lat = dataset.xy(row, col)
    return lat, lon


def test_point_extraction_preserves_zero_and_cell(pvout_dataset):
    lat, lon = point(pvout_dataset, 0, 0)
    result = pipeline.extract_point(pvout_dataset, lat, lon)
    assert result == dict(
        status="available",
        reason=None,
        value=0.0,
        row=0,
        col=0,
        cell_lat=lat,
        cell_lon=lon,
    )


def test_source_nodata_is_unavailable(pvout_dataset):
    result = pipeline.extract_point(pvout_dataset, *point(pvout_dataset, 1, 1))
    assert result["value"] is None
    assert result["status"] == "unavailable"
    assert result["reason"] == "masked_in_bounds"


def test_area_mean_counts_and_coverage(pvout_dataset):
    result = pipeline.aggregate_bbox(pvout_dataset, tuple(pvout_dataset.bounds))
    assert result["value"] == pytest.approx(2)
    assert (result["n_expected"], result["n_valid"], result["n_missing"]) == (4, 3, 1)
    assert result["coverage"] == pytest.approx(0.75)
    assert result["completeness"] == "partial"
    assert result["statistic"] == "mean"


def test_all_missing_area(pvout_dataset):
    bbox = rasterio.windows.bounds(
        rasterio.windows.Window(1, 1, 1, 1), pvout_dataset.transform
    )
    result = pipeline.aggregate_bbox(pvout_dataset, bbox)
    assert result["status"] == "unavailable"
    assert result["value"] is None
    assert result["n_valid"] == 0
    assert result["n_missing"] == 1
    assert result["coverage"] == 0


@pytest.mark.parametrize("row,col", [(0, 0), (1, 1)])
def test_point_record_schema_and_metadata(pvout_dataset, row, col):
    record = pipeline.build_point_record(
        pvout_dataset, "fixture-point", *point(pvout_dataset, row, col)
    )
    assert validate_record(record) == []
    assert record["resolution_arcsec"] == 30
    assert record["temporal_interpretation"] == "long_term_climatology"
    assert record["unit"] == "kWh/kWp/day"
    assert record["value"] == (0.0 if row == 0 else None)


def test_area_record_schema_and_metadata(pvout_dataset):
    record = pipeline.build_area_record(
        pvout_dataset, "fixture-area", "Test bounds", tuple(pvout_dataset.bounds)
    )
    assert validate_record(record) == []
    assert record["n_valid"] == 3
    assert record["n_missing"] == 1
    assert record["resolution_arcsec"] == 30
    assert record["temporal_interpretation"] == "long_term_climatology"


def test_outside_bounds(pvout_dataset):
    result = pipeline.extract_point(pvout_dataset, 0, 0)
    assert result["status"] == "unavailable"
    assert result["reason"] == "outside_bounds"
    assert result["value"] is None


def test_invalid_coordinates(pvout_dataset):
    with pytest.raises(ValueError, match="Invalid latitude"):
        pipeline.extract_point(pvout_dataset, 91, 0)


def test_missing_archive_has_clear_error(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "GSA_YEARLY_ZIP", tmp_path / "absent.zip")
    with pytest.raises(FileNotFoundError, match="source archive not found"):
        pipeline.open_yearly_pvout()


def test_regenerate_agreed_outputs(tmp_path, monkeypatch, pvout_dataset):
    pilot = tmp_path / "places.csv"
    lat, lon = point(pvout_dataset, 0, 0)
    pilot.write_text(
        f"place,query_lat,query_lon\nFixture,{lat},{lon}\n",
        encoding="utf-8",
    )

    original_points = pipeline.build_pilot_records
    original_area = pipeline.build_area_record

    monkeypatch.setattr(
        pipeline,
        "build_pilot_records",
        lambda ds: original_points(ds, pilot),
    )
    monkeypatch.setattr(
        pipeline,
        "build_area_record",
        lambda ds, rid, name: original_area(ds, rid, name, tuple(ds.bounds)),
    )
    monkeypatch.setattr(
        pipeline,
        "open_yearly_pvout",
        lambda: rasterio.open(pvout_dataset.name),
    )

    # Use a tiny fake archive whose checksum becomes the expected checksum.
    fake_archive = tmp_path / "source.zip"
    fake_archive.write_bytes(b"fixture-gsa-archive")
    monkeypatch.setattr(pipeline, "GSA_YEARLY_ZIP", fake_archive)
    monkeypatch.setattr(
        pipeline,
        "GSA_SOURCE_SHA256",
        pipeline._sha256(fake_archive),
    )

    monkeypatch.setattr(pipeline, "PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(pipeline, "PIPELINE_JSON", tmp_path / "out.json")
    monkeypatch.setattr(pipeline, "PIPELINE_CSV", tmp_path / "out.csv")
    monkeypatch.setattr(
        pipeline,
        "PIPELINE_METADATA",
        tmp_path / "out.metadata.json",
    )
    monkeypatch.setattr(
        pipeline,
        "PIPELINE_GEOJSON",
        tmp_path / "out.geojson",
    )
    monkeypatch.setattr(
        pipeline,
        "PIPELINE_RUN",
        tmp_path / "out.run.json",
    )

    records = pipeline.regenerate_outputs()

    # JSON envelope.
    payload = json.loads(pipeline.PIPELINE_JSON.read_text(encoding="utf-8"))
    assert payload["records"] == records
    assert payload["metadata"]["schema_version"] == pipeline.SCHEMA_VERSION
    assert payload["response_examples"] == []
    assert len(records) == 2
    assert all(validate_record(record) == [] for record in records)

    # CSV serialization.
    with pipeline.PIPELINE_CSV.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 2
    assert float(rows[0]["value"]) == 0
    assert int(rows[1]["n_missing"]) == 1
    assert rows[0]["provisional"] == "false"

    # CSV metadata sidecar.
    metadata = json.loads(pipeline.PIPELINE_METADATA.read_text(encoding="utf-8"))
    assert metadata == payload["metadata"]

    # GeoJSON map representation.
    geojson = json.loads(pipeline.PIPELINE_GEOJSON.read_text(encoding="utf-8"))
    assert geojson["type"] == "FeatureCollection"
    assert len(geojson["features"]) == 2
    assert geojson["features"][0]["geometry"]["type"] == "Point"
    assert geojson["features"][1]["geometry"]["type"] == "Polygon"

    # Processing provenance.
    run = json.loads(pipeline.PIPELINE_RUN.read_text(encoding="utf-8"))
    assert run["record_count"] == 2
    assert run["source_sha256_expected"] == pipeline.GSA_SOURCE_SHA256
    assert run["source_sha256_verified"] == pipeline.GSA_SOURCE_SHA256
    assert run["pipeline_script_sha256"]
    assert run["inputs"]["source_archive"]["sha256"] == pipeline.GSA_SOURCE_SHA256
    # Provenance never records an absolute (home) path.
    assert run["inputs"]["source_archive"]["path"] == "source.zip"
    assert (
        pipeline._recorded_path(pipeline.GSA_RAW_DIR / "a.zip") == "data/raw/gsa/a.zip"
    )
    assert run["inputs"]["source_manifest"]["sha256"]
    assert run["inputs"]["pilot_places"]["sha256"]
    assert set(run["artifacts"]) == {
        pipeline.PIPELINE_JSON.name,
        pipeline.PIPELINE_CSV.name,
        pipeline.PIPELINE_METADATA.name,
        pipeline.PIPELINE_GEOJSON.name,
    }
