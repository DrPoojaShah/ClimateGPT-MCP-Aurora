"""Reusable GSA raster-to-tabular preprocessing pipeline for 01A-77."""

import csv
import json
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import rasterio
import hashlib
from src.schema.output_record import FIELDS, SCHEMA_VERSION, validate_record

ROOT = Path(__file__).resolve().parents[2]

GSA_RAW_DIR = ROOT / "data" / "raw" / "gsa"
PROCESSED_DIR = ROOT / "data" / "processed"

PIPELINE_JSON = PROCESSED_DIR / "gsa_pvout_records.json"
PIPELINE_CSV = PROCESSED_DIR / "gsa_pvout_records.csv"
PIPELINE_METADATA = PROCESSED_DIR / "gsa_pvout_records.metadata.json"
PIPELINE_GEOJSON = PROCESSED_DIR / "gsa_pvout_records.geojson"
PIPELINE_RUN = PROCESSED_DIR / "gsa_pvout_records.run.json"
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
PIPELINE_METADATA_BLOCK = {
    "schema_version": SCHEMA_VERSION,
    "crs": "EPSG:4326",
    "adr": "docs/adr/0002-generic-output-schema.md",
    "datasets": {
        GSA_DATASET_VERSION: {
            "source": "Global Solar Atlas 2.0 (Solargis for World Bank/ESMAP)",
            "model_version": GSA_SOURCE_VERSION,
            "release": "2026-05",
            "source_file_date": "2026-05-06",
            "licence": "CC BY 4.0 with the Global Solar Atlas terms of use",
            "definition": (
                "PVOUT: PV power potential of a reference 1 kWp fixed, optimally "
                "tilted crystalline-silicon system (long-term daily average)."
            ),
            "coverage": (
                "60S-65N with regional northern-limit variation; "
                "ocean and out-of-coverage cells are NoData"
            ),
            "manifest": GSA_MANIFEST,
        }
    },
}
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


def _csv_cell(value):
    """Serialize one value using the ADR-0002 CSV conventions."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return ";".join(value)
    return value


def _geometry(record):
    """Build RFC 7946 geometry for a schema record."""
    if record["geometry_type"] == "bbox":
        west, south, east, north = (
            float(value) for value in record["area_bbox"].split(",")
        )
        ring = [
            [west, south],
            [east, south],
            [east, north],
            [west, north],
            [west, south],
        ]
        return {"type": "Polygon", "coordinates": [ring]}

    if record["query_lat"] is None:
        return None

    return {
        "type": "Point",
        "coordinates": [record["query_lon"], record["query_lat"]],
    }


def _recorded_path(path):
    """Path as written to provenance: relative to the repository, never a home path.

    A file outside the checkout is recorded by its file name only.
    """
    path = Path(path)
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return path.name


def _sha256(path):
    """Return the SHA-256 checksum of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def regenerate_outputs():
    """Regenerate ADR-0002 outputs with source and processing provenance."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    # Verify that the actual provider archive is the release recorded in the
    # committed provenance manifest before generating any processed artefacts.
    actual_source_sha256 = _sha256(GSA_YEARLY_ZIP)
    if actual_source_sha256 != GSA_SOURCE_SHA256:
        raise ValueError(
            "GSA source archive checksum mismatch: "
            f"expected {GSA_SOURCE_SHA256}, got {actual_source_sha256}"
        )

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

    # ADR-0002 JSON envelope.
    payload = {
        "metadata": PIPELINE_METADATA_BLOCK,
        "records": records,
        "response_examples": [],
    }
    PIPELINE_JSON.write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
    )

    # ADR-0002 CSV metadata sidecar.
    PIPELINE_METADATA.write_text(
        json.dumps(PIPELINE_METADATA_BLOCK, indent=2) + "\n",
        encoding="utf-8",
    )

    # ADR-0002 CSV: schema field order, empty nulls, lowercase booleans,
    # semicolon-separated list values.
    with PIPELINE_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(FIELDS)
        for record in records:
            writer.writerow(_csv_cell(record[name]) for name in FIELDS)

    # ADR-0002 map serialization.
    features = [
        {
            "type": "Feature",
            "geometry": _geometry(record),
            "properties": record,
        }
        for record in records
    ]
    geojson = {
        "type": "FeatureCollection",
        "metadata": PIPELINE_METADATA_BLOCK,
        "features": features,
    }
    PIPELINE_GEOJSON.write_text(
        json.dumps(geojson, indent=2) + "\n",
        encoding="utf-8",
    )

    # Bind the verified source, processing implementation, and generated
    # artifacts together with checksums for reproducibility.
    pipeline_script = Path(__file__).resolve()
    run_record = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "schema_version": SCHEMA_VERSION,
        "dataset_version": GSA_DATASET_VERSION,
        "source_version": GSA_SOURCE_VERSION,
        "source_product": GSA_SOURCE_PRODUCT,
        "source_manifest": GSA_MANIFEST,
        "source_archive": GSA_YEARLY_ZIP.name,
        "source_sha256_expected": GSA_SOURCE_SHA256,
        "source_sha256_verified": actual_source_sha256,
        "inputs": {
            "source_archive": {
                "path": _recorded_path(GSA_YEARLY_ZIP),
                "sha256": actual_source_sha256,
            },
            "source_manifest": {
                "path": GSA_MANIFEST,
                "sha256": _sha256(ROOT / GSA_MANIFEST),
            },
            "pilot_places": {
                "path": str(PILOT_PLACES_CSV.relative_to(ROOT)),
                "sha256": _sha256(PILOT_PLACES_CSV),
            },
        },
        "pipeline_script": str(pipeline_script.relative_to(ROOT)),
        "pipeline_script_sha256": _sha256(pipeline_script),
        "record_count": len(records),
        "artifacts": {
            PIPELINE_JSON.name: _sha256(PIPELINE_JSON),
            PIPELINE_CSV.name: _sha256(PIPELINE_CSV),
            PIPELINE_METADATA.name: _sha256(PIPELINE_METADATA),
            PIPELINE_GEOJSON.name: _sha256(PIPELINE_GEOJSON),
        },
    }
    PIPELINE_RUN.write_text(
        json.dumps(run_record, indent=2) + "\n",
        encoding="utf-8",
    )

    return records


if __name__ == "__main__":
    records = regenerate_outputs()
    print(f"Wrote {len(records)} validated records")
    print(f"JSON: {PIPELINE_JSON}")
    print(f"CSV : {PIPELINE_CSV}")
    print(f"Metadata: {PIPELINE_METADATA}")
    print(f"GeoJSON : {PIPELINE_GEOJSON}")
    print(f"Run     : {PIPELINE_RUN}")
