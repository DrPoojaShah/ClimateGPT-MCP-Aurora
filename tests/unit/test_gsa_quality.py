"""Quality guardrails using tiny rasters; no team datasets or network required."""

import csv

import numpy as np
import pytest
from rasterio.io import MemoryFile
from rasterio.transform import from_origin

from src.preprocessing.audit_gsa_quality import (
    DAYS,
    LAYERS,
    discover,
    load_places,
    monthly_check,
    sample,
)


def test_containing_cell_and_boundary_semantics():
    with MemoryFile() as mem:
        with mem.open(
            driver="GTiff",
            width=2,
            height=2,
            count=1,
            dtype="float32",
            crs="EPSG:4326",
            transform=from_origin(-1, 1, 1, 1),
            nodata=float("nan"),
        ) as ds:
            ds.write(np.array([[0, np.nan], [2, 3]], dtype="float32"), 1)
            zero = sample(ds, 0.5, -0.5)
            assert zero["status"] == "value" and zero["value"] == 0
            # An in-bounds masked cell cannot be replaced by nearby valid land.
            assert sample(ds, 0.5, 0.5)["status"] == "masked_nodata"
            assert sample(ds, 0, 1)["status"] == "outside_extent"
            assert sample(ds, -1, 0)["status"] == "outside_extent"
            assert sample(ds, 1, -1)["status"] == "value"
            assert sample(ds, 1.0001, -1)["status"] == "outside_extent"


def test_nonfinite_without_nodata_flag():
    with MemoryFile() as mem:
        with mem.open(
            driver="GTiff",
            width=1,
            height=1,
            count=1,
            dtype="float32",
            transform=from_origin(0, 1, 1, 1),
        ) as ds:
            ds.write(np.array([[np.inf]], dtype="float32"), 1)
            assert sample(ds, 0.5, 0.5)["status"] == "nonfinite"


def test_weighted_climatology_missingness_and_discrepancy():
    months = [1.0] * 12
    months[1] = 3.0
    expected = (365.25 + 2 * 28.25) / 365.25
    assert sum(DAYS) == 365.25
    assert monthly_check(expected, months)["weighted_daily"] == pytest.approx(expected)
    assert monthly_check(expected, months)["status"] == "within_rounding"
    assert monthly_check(expected + 0.1, months)["status"] == "review"
    assert monthly_check(None, months)["status"] == "not_comparable"
    months[0] = None
    assert monthly_check(expected, months)["status"] == "not_comparable"


def test_inventory_rejects_missing_and_duplicate_months(tmp_path):
    for layer in LAYERS:
        (tmp_path / f"{layer}.tif").touch()
    assert len(discover(tmp_path)) == 20
    (tmp_path / "PVOUT_12.tif").unlink()
    with pytest.raises(ValueError, match="inventory mismatch"):
        discover(tmp_path)
    (tmp_path / "PVOUT_12.tif").touch()
    nested = tmp_path / "duplicate"
    nested.mkdir()
    (nested / "PVOUT.tif").touch()
    with pytest.raises(ValueError, match="Duplicate raster"):
        discover(tmp_path)


def test_pilot_roster_requires_unique_places_and_valid_coordinates(tmp_path):
    path = tmp_path / "places.csv"

    def write(names, latitude=0):
        with path.open("w") as stream:
            writer = csv.writer(stream)
            writer.writerow(["place", "query_lat", "query_lon"])
            writer.writerows((name, latitude, 0) for name in names)

    write([str(i) for i in range(26)])
    assert len(load_places(path)) == 26
    write(["duplicate"] * 26)
    with pytest.raises(ValueError, match="unique"):
        load_places(path)
    write([str(i) for i in range(26)], latitude=91)
    with pytest.raises(ValueError, match="Invalid coordinate"):
        load_places(path)
