"""Reusable GSA raster-to-tabular preprocessing pipeline for 01A-77."""

import csv
import json
from pathlib import Path

import numpy as np
import rasterio

from src.schema.output_record import FIELDS, SCHEMA_VERSION, validate_record

ROOT = Path(__file__).resolve().parents[2]

GSA_RAW_DIR = ROOT / "data" / "raw" / "gsa"
PROCESSED_DIR = ROOT / "data" / "processed"

PIPELINE_JSON = PROCESSED_DIR / "gsa_pvout_records.json"
PIPELINE_CSV = PROCESSED_DIR / "gsa_pvout_records.csv"

PILOT_PLACES_CSV = ROOT / "docs" / "limitations" / "evidence" / "pilot-places.csv"
GSA_YEARLY_ZIP = (
    GSA_RAW_DIR
    / "World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip"
)

GSA_YEARLY_TIF = (
    "World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF/" "PVOUT.tif"
)
GSA_SOURCE_VERSION = "v2.2.68"
GSA_DATASET_VERSION = "gsa-v2.2.68-2026-05-06"
GSA_MANIFEST = "docs/provenance/gsa_manifest.json"
GSA_SOURCE_SHA256 = "97a206a0ba78ce4d0b08cb640003d0bc5c6066ffc79c63a5dd335bc3ec4852eb"

GSA_SOURCE_PRODUCT = (
    "World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF"
)
GSA_PERIOD = (
    "long-term average; regional window 1994-2025 to 2019-2025; "
    "provider release 2026"
)
GSA_UNIT = "kWh/kWp/day"
GSA_RESOLUTION_ARCSEC = 30.0
PILOT_PLACES_CSV = ROOT / "docs" / "limitations" / "evidence" / "pilot-places.csv"


def open_yearly_pvout():
    """Open the annual-average PVOUT GeoTIFF directly from the provider ZIP."""
    if not GSA_YEARLY_ZIP.exists():
        raise FileNotFoundError(f"GSA PVOUT source archive not found: {GSA_YEARLY_ZIP}")

    raster_path = f"/vsizip/{GSA_YEARLY_ZIP}/{GSA_YEARLY_TIF}"
    return rasterio.open(raster_path)


def extract_point(dataset, lat, lon):
    """Extract one PVOUT raster cell while preserving source NoData."""
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid latitude or longitude.")

    row, col = dataset.index(lon, lat)

    if row < 0 or row >= dataset.height or col < 0 or col >= dataset.width:
        return {
            "status": "unavailable",
            "reason": "outside_bounds",
            "value": None,
            "row": None,
            "col": None,
            "cell_lat": None,
            "cell_lon": None,
        }

    value = dataset.read(1, window=((row, row + 1), (col, col + 1)))[0, 0]

    cell_lon, cell_lat = dataset.xy(row, col)

    if not np.isfinite(value):
        return {
            "status": "unavailable",
            "reason": "masked_in_bounds",
            "value": None,
            "row": row,
            "col": col,
            "cell_lat": float(cell_lat),
            "cell_lon": float(cell_lon),
        }

    return {
        "status": "available",
        "reason": None,
        "value": float(value),
        "row": row,
        "col": col,
        "cell_lat": float(cell_lat),
        "cell_lon": float(cell_lon),
    }


VIRGINIA_BBOX = (-83.6754, 36.5407, -75.2422, 39.4660)


def aggregate_bbox(dataset, bbox=VIRGINIA_BBOX):
    """Calculate an unweighted mean over valid raster cells in a bounding box."""
    west, south, east, north = bbox

    window = rasterio.windows.from_bounds(
        west,
        south,
        east,
        north,
        transform=dataset.transform,
    )
    window = window.round_offsets().round_lengths()

    data = dataset.read(1, window=window, masked=True)
    values = np.asarray(data.filled(np.nan), dtype=float)

    n_expected = int(values.size)
    valid_mask = np.isfinite(values)
    n_valid = int(valid_mask.sum())
    n_missing = n_expected - n_valid

    if n_valid == 0:
        return {
            "status": "unavailable",
            "reason": "no_valid_values",
            "value": None,
            "statistic": "mean",
            "aggregation_method": "mean of valid cells; NoData excluded",
            "weighting": "unweighted",
            "n_expected": n_expected,
            "n_valid": n_valid,
            "n_missing": n_missing,
            "coverage": 0.0,
            "completeness": "unavailable",
        }

    return {
        "status": "available",
        "reason": None,
        "value": float(np.mean(values[valid_mask])),
        "statistic": "mean",
        "aggregation_method": "mean of valid cells; NoData excluded",
        "weighting": "unweighted",
        "n_expected": n_expected,
        "n_valid": n_valid,
        "n_missing": n_missing,
        "coverage": n_valid / n_expected,
        "completeness": "complete" if n_missing == 0 else "partial",
    }


def build_point_record(dataset, record_id, lat, lon):
    """Build and validate one GSA PVOUT point record using the 01A-76 schema."""
    result = extract_point(dataset, lat, lon)

    record = {name: None for name in FIELDS}
    record.update(
        schema_version=SCHEMA_VERSION,
        record_id=record_id,
        record_kind="point_value",
        source_id="gsa",
        source_version=GSA_SOURCE_VERSION,
        source_product=GSA_SOURCE_PRODUCT,
        dataset_version=GSA_DATASET_VERSION,
        retrieved_at=None,
        layer="PVOUT",
        variable_name="PV power potential",
        value=result["value"],
        unit=GSA_UNIT,
        source_unit=GSA_UNIT,
        status=result["status"],
        reason=result["reason"],
        geometry_type="point",
        query_lat=float(lat),
        query_lon=float(lon),
        cell_lat=result["cell_lat"],
        cell_lon=result["cell_lon"],
        data_basis="cell_at_point",
        resolution_arcsec=GSA_RESOLUTION_ARCSEC,
        temporal_interpretation="long_term_climatology",
        temporal_resolution="long_term",
        period_description=GSA_PERIOD,
        provisional=False,
    )

    problems = validate_record(record)
    if problems:
        raise ValueError("Invalid 01A-76 point record: " + "; ".join(problems))

    return record


def build_area_record(dataset, record_id, area_name, bbox=VIRGINIA_BBOX):
    """Build and validate one GSA PVOUT area-statistic record."""
    result = aggregate_bbox(dataset, bbox)

    bbox_string = ",".join(str(value) for value in bbox)

    record = {name: None for name in FIELDS}
    record.update(
        schema_version=SCHEMA_VERSION,
        record_id=record_id,
        record_kind="area_statistic",
        source_id="gsa",
        source_version=GSA_SOURCE_VERSION,
        source_product=GSA_SOURCE_PRODUCT,
        dataset_version=GSA_DATASET_VERSION,
        retrieved_at=None,
        layer="PVOUT",
        variable_name=f"PV power potential, mean over {area_name}",
        value=result["value"],
        unit=GSA_UNIT,
        source_unit=GSA_UNIT,
        status=result["status"],
        reason=result["reason"],
        geometry_type="bbox",
        area_name=area_name,
        area_bbox=bbox_string,
        data_basis="area_statistic",
        resolution_arcsec=GSA_RESOLUTION_ARCSEC,
        temporal_interpretation="long_term_climatology",
        temporal_resolution="long_term",
        period_description=GSA_PERIOD,
        provisional=False,
        statistic=result["statistic"],
        aggregation_method=result["aggregation_method"],
        weighting=result["weighting"],
        n_expected=result["n_expected"],
        n_valid=result["n_valid"],
        n_missing=result["n_missing"],
        coverage=float(result["coverage"]),
        completeness=result["completeness"],
    )

    problems = validate_record(record)
    if problems:
        raise ValueError("Invalid 01A-76 area record: " + "; ".join(problems))

    return record


def build_pilot_records(dataset, pilot_file=PILOT_PLACES_CSV):
    """Build schema-valid annual PVOUT records for all pilot locations."""
    records = []

    with pilot_file.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)

        for row in reader:
            place = row["place"]
            lat = float(row["query_lat"])
            lon = float(row["query_lon"])

            record_id = "gsa:PVOUT:" + place.lower().replace(" ", "-").replace(
                ",", ""
            ).replace("(", "").replace(")", "")

            records.append(
                build_point_record(
                    dataset,
                    record_id,
                    lat,
                    lon,
                )
            )

    return records


def regenerate_outputs():
    """Regenerate schema-valid GSA point and Virginia area outputs."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    with open_yearly_pvout() as dataset:
        records = build_pilot_records(dataset)

        records.append(
            build_area_record(
                dataset,
                "gsa:PVOUT:virginia-bbox:mean",
                "Virginia bounding box",
            )
        )

    for record in records:
        problems = validate_record(record)
        if problems:
            raise ValueError(f"{record['record_id']}: {'; '.join(problems)}")
    payload = {
        "schema_version": SCHEMA_VERSION,
        "dataset_version": GSA_DATASET_VERSION,
        "source_version": GSA_SOURCE_VERSION,
        "source_product": GSA_SOURCE_PRODUCT,
        "source_manifest": GSA_MANIFEST,
        "source_sha256": GSA_SOURCE_SHA256,
        "records": records,
    }

    PIPELINE_JSON.write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
    )

    with PIPELINE_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(FIELDS)

        for record in records:
            writer.writerow(
                (
                    json.dumps(record[name])
                    if isinstance(record[name], list)
                    else record[name]
                )
                for name in FIELDS
            )

    return records


if __name__ == "__main__":
    records = regenerate_outputs()
    print(f"Wrote {len(records)} validated records")
    print(f"JSON: {PIPELINE_JSON}")
    print(f"CSV : {PIPELINE_CSV}")
