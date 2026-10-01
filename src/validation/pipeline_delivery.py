"""Validate Task77 artifacts against source bytes; never call producer extractors."""

import csv
import json
import math
import platform
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window

from src.schema.output_record import FIELDS, validate_record
from src.validation.gsa_reference import check_raster, point_reference, sha256

BBOX = (-83.6754, 36.5407, -75.2422, 39.4660)
PRODUCT = "World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF"
PERIOD = (
    "long-term average; regional window 1994-2025 to 2019-2025; provider release 2026"
)
ARTIFACTS = tuple(
    "gsa_pvout_records" + suffix
    for suffix in (".json", ".csv", ".metadata.json", ".geojson")
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def equal(actual, expected, label):
    if isinstance(expected, np.generic):
        expected = expected.item()
    if isinstance(actual, np.generic):
        actual = actual.item()
    if type(expected) is float:
        ok = (
            type(actual) in (int, float)
            and math.isfinite(actual)
            and math.isclose(
                actual, expected, rel_tol=0, abs_tol=1e-6 if label == "value" else 1e-9
            )
        )
    else:
        ok = type(actual) is type(expected) and actual == expected
    require(ok, f"{label}: expected {expected!r}, got {actual!r}")


def rounded_window_reference(dataset, bbox):
    """Task77 policy: floor(NW pixel offsets + 0.1), nearest integer dimensions.

    Independent affine arithmetic, not producer aggregate_bbox or from_bounds.
    This is a rounded raster window, NOT a cell-centre inclusion predicate.
    """
    check_raster(dataset)
    west, south, east, north = bbox
    t = dataset.transform
    require(
        dataset.bounds.left <= west < east <= dataset.bounds.right
        and dataset.bounds.bottom <= south < north <= dataset.bounds.top,
        "Area must be inside raster",
    )
    col = math.floor((west - t.c) / t.a + 0.1)
    row = math.floor((north - t.f) / t.e + 0.1)
    width = math.floor((east - west) / t.a + 0.5)
    height = math.floor((south - north) / t.e + 0.5)
    require(0 < width * height <= 2_000_000, "Invalid or oversized window")
    data = dataset.read(1, window=Window(col, row, width, height), masked=True)
    valid = ~np.ma.getmaskarray(data) & np.isfinite(data.data)
    count = int(valid.sum())
    expected = int(data.size)
    return {
        "value": float(data.data[valid].astype("float64").mean()) if count else None,
        "status": "available" if count else "unavailable",
        "reason": None if count else "no_valid_values",
        "n_expected": expected,
        "n_valid": count,
        "n_missing": expected - count,
        "coverage": count / expected,
        "statistic": "mean",
        "weighting": "unweighted",
        "completeness": (
            "unavailable"
            if not count
            else "complete" if count == expected else "partial"
        ),
        "window": [col, row, width, height],
    }


def validate_delivery(root, archive, artifact_dir):
    root, archive, artifact_dir = map(Path, (root, archive, artifact_dir))
    manifest_path = root / "docs/provenance/gsa_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    layer = manifest["layers"]["PVOUT_LTAy"]
    source_hash = sha256(archive)
    require(source_hash == layer["sha256"], "Source archive differs from manifest")
    run = json.loads((artifact_dir / "gsa_pvout_records.run.json").read_text())
    require(set(run["artifacts"]) == set(ARTIFACTS), "Artifact inventory differs")
    for name in ARTIFACTS:
        require(
            sha256(artifact_dir / name) == run["artifacts"][name],
            f"Artifact hash: {name}",
        )
    for key in ("source_sha256_expected", "source_sha256_verified"):
        require(run[key] == source_hash, f"Run {key} mismatch")
    inputs = {
        "source_archive": archive,
        "source_manifest": manifest_path,
        "pilot_places": root / "docs/limitations/evidence/pilot-places.csv",
    }
    require(set(run["inputs"]) == set(inputs), "Input inventory differs")
    for name, path in inputs.items():
        require(run["inputs"][name]["sha256"] == sha256(path), f"Input hash: {name}")
    script = root / "src/preprocessing/raster_pipeline.py"
    require(
        run["pipeline_script"] == "src/preprocessing/raster_pipeline.py",
        "Unexpected script identity",
    )
    require(
        run["pipeline_script_sha256"] == sha256(script), "Pipeline script hash mismatch"
    )
    require(
        datetime.fromisoformat(run["generated_at"]).tzinfo is not None,
        "Run timestamp needs timezone",
    )
    payload = json.loads((artifact_dir / ARTIFACTS[0]).read_text())
    records = payload["records"]
    require(
        set(payload) == {"metadata", "records", "response_examples"}, "JSON envelope"
    )
    require(
        payload["metadata"] == json.loads((artifact_dir / ARTIFACTS[2]).read_text()),
        "Sidecar differs",
    )
    require(payload["metadata"]["crs"] == "EPSG:4326", "Metadata CRS")
    with inputs["pilot_places"].open(newline="") as stream:
        places = list(csv.DictReader(stream))
    require(len(places) >= 26, "Need at least 26 pilot points")
    require(
        len(records) == len(places) + 1 == run["record_count"], "Record inventory/count"
    )
    require(
        len({r["record_id"] for r in records}) == len(records), "Duplicate record IDs"
    )
    common = dict(
        source_id="gsa",
        source_version="v2.2.68",
        source_product=PRODUCT,
        dataset_version="gsa-v2.2.68-2026-05-06",
        unit=layer["unit"],
        source_unit=layer["unit"],
        resolution_arcsec=30.0,
        temporal_interpretation="long_term_climatology",
        temporal_resolution="long_term",
        period_description=PERIOD,
        month=None,
        period_start=None,
        period_end=None,
        provisional=False,
    )
    for record in records:
        require(not validate_record(record), f"Schema: {record.get('record_id')}")
        for key, value in common.items():
            equal(record.get(key), value, key)
    for key in ("source_version", "source_product", "dataset_version"):
        equal(run[key], common[key], key)
    points = [r for r in records if r["record_kind"] == "point_value"]
    require(len(points) == len(places), "Point count")
    point_checks = []
    raster_hash = None
    with zipfile.ZipFile(archive) as z:
        import hashlib

        digest = hashlib.sha256()
        with z.open(PRODUCT + "/PVOUT.tif") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        raster_hash = digest.hexdigest()
    with rasterio.open(f"/vsizip/{archive.resolve()}/{PRODUCT}/PVOUT.tif") as dataset:
        check_raster(dataset)
        equal(abs(dataset.transform.a) * 3600, 30.0, "raster resolution")
        equal(abs(dataset.transform.e) * 3600, 30.0, "raster resolution")
        for place in places:
            lat, lon = float(place["query_lat"]), float(place["query_lon"])
            matches = [
                r for r in points if r["query_lat"] == lat and r["query_lon"] == lon
            ]
            require(len(matches) == 1, f"Point pairing: {place['place']}")
            record = matches[0]
            ref = point_reference(dataset, lat, lon)
            for key in (
                "value",
                "status",
                "reason",
                "query_lat",
                "query_lon",
                "cell_lat",
                "cell_lon",
            ):
                equal(record.get(key), ref.get(key), key)
            equal(record["variable_name"], "PV power potential", "variable_name")
            equal(record["data_basis"], "cell_at_point", "data_basis")
            equal(record["geometry_type"], "point", "geometry_type")
            point_checks.append(
                {"place": place["place"], "record_id": record["record_id"], **ref}
            )
        areas = [r for r in records if r["record_kind"] == "area_statistic"]
        require(len(areas) == 1, "Area inventory")
        area = areas[0]
        require(
            tuple(map(float, area["area_bbox"].split(","))) == BBOX,
            "Area boundary differs",
        )
        ref = rounded_window_reference(dataset, BBOX)
        for key, value in ref.items():
            if key != "window":
                equal(area.get(key), value, key)
        for key, value in dict(
            geometry_type="bbox",
            data_basis="area_statistic",
            variable_name="PV power potential, mean over Virginia bounding box",
            area_name="Virginia bounding box",
            aggregation_method="mean of valid cells; NoData excluded",
        ).items():
            equal(area.get(key), value, key)
        require(ref["n_missing"] > 0, "Need partial-coverage area evidence")
    with (artifact_dir / ARTIFACTS[1]).open(newline="") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames == list(FIELDS), "CSV fields/order")
        csv_rows = list(reader)
    require(len(csv_rows) == len(records), "CSV count")
    for row, record in zip(csv_rows, records):
        for key, value in record.items():
            expected = (
                ""
                if value is None
                else (
                    str(value).lower()
                    if isinstance(value, bool)
                    else ";".join(value) if isinstance(value, list) else str(value)
                )
            )
            require(row[key] == expected, f"CSV field differs: {key}")
    geo = json.loads((artifact_dir / ARTIFACTS[3]).read_text())
    require(
        geo["type"] == "FeatureCollection" and geo["metadata"] == payload["metadata"],
        "GeoJSON metadata",
    )
    require(len(geo["features"]) == len(records), "GeoJSON count")
    for feature, record in zip(geo["features"], records):
        require(feature["properties"] == record, "GeoJSON properties")
        if record["geometry_type"] == "point":
            expected = {
                "type": "Point",
                "coordinates": [record["query_lon"], record["query_lat"]],
            }
        else:
            w, s, e, n = BBOX
            expected = {
                "type": "Polygon",
                "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]],
            }
        require(feature["geometry"] == expected, "GeoJSON geometry")
    return {
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "rasterio": rasterio.__version__,
        "numpy": np.__version__,
        "scope": "Actual Task77 pilot artifacts; independent raw reads; no producer extraction calls",
        "source_archive_sha256": source_hash,
        "source_raster_sha256": raster_hash,
        "run_record_sha256": sha256(artifact_dir / "gsa_pvout_records.run.json"),
        "artifact_sha256": run["artifacts"],
        "inputs": {k: sha256(v) for k, v in inputs.items()},
        "producer_script_sha256": sha256(script),
        "validator_script_sha256": sha256(Path(__file__)),
        "point_checks": point_checks,
        "area_check": {"bbox": list(BBOX), **ref},
        "selection": "Task77 rounded window: floor(NW offsets + 0.1), nearest integer dimensions; not centre inclusion",
        "result": "pass",
        "independent_team_verifier": "pending",
    }
