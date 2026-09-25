"""Independent small-raster expectations, including missing cells and real zero."""

import csv

import numpy as np
import pytest
from rasterio.io import MemoryFile
from rasterio.transform import from_origin

from src.validation.gsa_reference import (
    area_reference,
    compare_legacy_points,
    point_reference,
)


@pytest.fixture
def raster():
    with MemoryFile() as memory:
        with memory.open(
            driver="GTiff",
            height=2,
            width=3,
            count=1,
            dtype="float32",
            crs="EPSG:4326",
            transform=from_origin(0, 2, 1, 1),
            nodata=-9999,
        ) as dataset:
            dataset.write(
                np.array([[0, 2, -9999], [4, np.nan, -9999]], dtype="float32"), 1
            )
            yield dataset


@pytest.mark.parametrize(
    "lat,lon,value,reason",
    [
        (1.5, 0.5, 0, None),
        (1.5, 1.5, 2, None),
        (1.5, 2.5, None, "masked_in_bounds"),
        (0.5, 1.5, None, "nonfinite"),
        (1, 3, None, "outside_bounds"),
        (0, 1, None, "outside_bounds"),
    ],
)
def test_points(raster, lat, lon, value, reason):
    actual = point_reference(raster, lat, lon)
    assert actual["value"] == value
    assert actual["reason"] == reason
    assert actual["status"] == ("available" if reason is None else "unavailable")


def test_partial_area_counts_and_zero(raster):
    actual = area_reference(raster, (0, 0, 3, 2))
    assert actual["value"] == 2  # includes zero; excludes both mask and NaN
    assert (actual["n_expected"], actual["n_valid"], actual["n_missing"]) == (6, 3, 3)
    assert actual["coverage"] == 0.5
    assert actual["completeness"] == "partial"


def test_all_missing(raster):
    actual = area_reference(raster, (2, 0, 3, 2))
    assert actual["value"] is None
    assert actual["coverage"] == 0
    assert actual["n_missing"] == 2
    assert actual["status"] == "unavailable"


def test_center_selection_and_no_centers(raster):
    actual = area_reference(raster, (0.5, 0.5, 1.5, 1.5))
    assert actual["value"] == 4
    assert actual["n_expected"] == 1
    empty = area_reference(raster, (0.01, 0.01, 0.1, 0.1))
    assert empty["n_expected"] == 0
    assert empty["value"] is None
    assert empty["coverage"] is None


@pytest.mark.parametrize("bbox", [(-1, 0, 3, 2), (0, 0, 0, 1), (0, 0, np.nan, 1)])
def test_bad_bounds(raster, bbox):
    with pytest.raises(ValueError):
        area_reference(raster, bbox)


def test_read_limit(raster):
    with pytest.raises(ValueError, match="bounded"):
        area_reference(raster, (0, 0, 3, 2), max_cells=5)


@pytest.mark.parametrize("lat,lon", [(np.nan, 1), (91, 1), (1, 181)])
def test_bad_coordinates(raster, lat, lon):
    with pytest.raises(ValueError):
        point_reference(raster, lat, lon)


def test_legacy_comparison_detects_mutations(raster, tmp_path):
    ref = dict(point_reference(raster, 1.5, 0.5), place="zero")
    row = {
        k: ref[k]
        for k in (
            "place",
            "query_lat",
            "query_lon",
            "cell_lat",
            "cell_lon",
            "row",
            "col",
        )
    }
    row.update(unit="kWh/kWp/day", pvout_annual=0, status="value")
    path = tmp_path / "points.csv"

    def write(rows):
        with path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(row))
            writer.writeheader()
            writer.writerows(rows)

    write([row])
    assert compare_legacy_points([ref], path, row["unit"])[0]["differences"] == []
    write([dict(row, pvout_annual=1, cell_lon=2, unit="wrong")])
    assert set(compare_legacy_points([ref], path, row["unit"])[0]["differences"]) == {
        "value",
        "cell_lon",
        "unit",
    }
    write([row, row])
    with pytest.raises(ValueError, match="Duplicate"):
        compare_legacy_points([ref], path, row["unit"])
    write([])
    with pytest.raises(ValueError, match="sets differ"):
        compare_legacy_points([ref], path, row["unit"])


def test_legacy_nodata_cannot_be_zero(raster, tmp_path):
    ref = dict(point_reference(raster, 1.5, 2.5), place="missing")
    row = {
        k: ref[k]
        for k in (
            "place",
            "query_lat",
            "query_lon",
            "cell_lat",
            "cell_lon",
            "row",
            "col",
        )
    }
    row.update(unit="u", pvout_annual="0", status="masked_nodata")
    path = tmp_path / "points.csv"
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)
    assert compare_legacy_points([ref], path, "u")[0]["differences"] == [
        "NoData preservation"
    ]
