"""Small, independent annual-PVOUT references for 01A-78 preparation."""

import csv
import hashlib
import math

import numpy as np
from rasterio.windows import Window, from_bounds


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def check_raster(dataset):
    if dataset.crs is None or dataset.crs.to_epsg() != 4326:
        raise ValueError("Reference requires EPSG:4326")
    t = dataset.transform
    if t.b or t.d or t.a <= 0 or t.e >= 0 or dataset.count != 1:
        raise ValueError("Reference requires one north-up band")
    if dataset.scales != (1.0,) or dataset.offsets != (0.0,):
        raise ValueError("Scaled/offset rasters need an explicit conversion")


def point_reference(dataset, lat, lon):
    check_raster(dataset)
    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise ValueError("Coordinates must be finite")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Coordinates outside geographic range")
    row, col = dataset.index(lon, lat)
    result = {"query_lat": lat, "query_lon": lon, "value": None}
    if not (0 <= row < dataset.height and 0 <= col < dataset.width):
        return dict(result, status="unavailable", reason="outside_bounds")
    cell_lon, cell_lat = dataset.xy(row, col)
    result.update(row=row, col=col, cell_lat=cell_lat, cell_lon=cell_lon)
    cell = dataset.read(1, window=Window(col, row, 1, 1), masked=True)
    if np.ma.getmaskarray(cell)[0, 0]:
        return dict(result, status="unavailable", reason="masked_in_bounds")
    value = float(cell[0, 0])
    if not math.isfinite(value):
        return dict(result, status="unavailable", reason="nonfinite")
    return dict(result, value=value, status="available", reason=None)


def area_reference(dataset, bbox, max_cells=2_000_000):
    """Unweighted mean of native cells whose centres lie inside a bbox.

    West/south inclusive, east/north exclusive. No polygon clipping or area
    weighting. Reject partially outside rasters rather than hiding lost coverage.
    """
    check_raster(dataset)
    west, south, east, north = bbox
    if not all(math.isfinite(x) for x in bbox) or not (west < east and south < north):
        raise ValueError("Invalid bbox")
    b = dataset.bounds
    if west < b.left or east > b.right or south < b.bottom or north > b.top:
        raise ValueError("BBox must be inside raster bounds")
    w = from_bounds(*bbox, transform=dataset.transform)
    left, top = max(0, math.floor(w.col_off)), max(0, math.floor(w.row_off))
    right = min(dataset.width, math.ceil(w.col_off + w.width))
    bottom = min(dataset.height, math.ceil(w.row_off + w.height))
    if (right - left) * (bottom - top) > max_cells:
        raise ValueError("BBox exceeds bounded reference size")
    data = dataset.read(
        1, window=Window(left, top, right - left, bottom - top), masked=True
    )
    xs = dataset.transform.c + (np.arange(left, right) + 0.5) * dataset.transform.a
    ys = dataset.transform.f + (np.arange(top, bottom) + 0.5) * dataset.transform.e
    selected = ((ys >= south) & (ys < north))[:, None] & ((xs >= west) & (xs < east))[
        None, :
    ]
    valid = selected & ~np.ma.getmaskarray(data) & np.isfinite(data.data)
    expected, count = int(selected.sum()), int(valid.sum())
    return {
        "bbox": list(bbox),
        "status": "available" if count else "unavailable",
        "value": float(data.data[valid].astype("float64").mean()) if count else None,
        "n_expected": expected,
        "n_valid": count,
        "n_missing": expected - count,
        "coverage": count / expected if expected else None,
        "weighting": "unweighted",
        "selection": "cell centres; west/south inclusive; east/north exclusive",
        "completeness": (
            "unavailable"
            if not count
            else "complete" if count == expected else "partial"
        ),
    }


def compare_legacy_points(references, csv_path, unit, tolerance=1e-9):
    """Compare existing 01A-64 annual columns; does not certify 01A-77 output."""
    with open(csv_path, newline="") as source:
        rows = list(csv.DictReader(source))
    names = [row["place"] for row in rows]
    if len(names) != len(set(names)):
        raise ValueError("Duplicate processed place keys")
    expected = {row["place"] for row in references}
    if set(names) != expected:
        raise ValueError("Processed/reference place sets differ")
    by_name = {row["place"]: row for row in rows}
    checks = []
    for reference in references:
        row = by_name[reference["place"]]
        differences = []
        for field in ("query_lat", "query_lon", "cell_lat", "cell_lon", "row", "col"):
            try:
                if not math.isclose(
                    float(row[field]), reference[field], rel_tol=0, abs_tol=tolerance
                ):
                    differences.append(field)
            except (ValueError, KeyError):
                differences.append(field)
        if row.get("unit") != unit:
            differences.append("unit")
        raw = row.get("pvout_annual", "")
        if reference["value"] is None:
            if raw.strip() != "" or row.get("status") != "masked_nodata":
                differences.append("NoData preservation")
        else:
            try:
                if not math.isclose(
                    float(raw), reference["value"], rel_tol=0, abs_tol=tolerance
                ):
                    differences.append("value")
            except ValueError:
                differences.append("value")
            if row.get("status") != "value":
                differences.append("status")
        checks.append({"place": reference["place"], "differences": differences})
    return checks
