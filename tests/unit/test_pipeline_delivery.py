"""Independent checks for the final-delivery verifier's numerical policy."""

import numpy as np
import pytest
from rasterio.io import MemoryFile
from rasterio.transform import from_origin

from src.validation.pipeline_delivery import equal, rounded_window_reference


@pytest.fixture
def grid():
    with MemoryFile() as memory:
        with memory.open(
            driver="GTiff",
            width=4,
            height=4,
            count=1,
            dtype="float32",
            crs="EPSG:4326",
            transform=from_origin(0, 4, 1, 1),
            nodata=-9999,
        ) as ds:
            values = np.arange(16, dtype="float32").reshape(4, 4)
            values[0, 0] = -9999
            ds.write(values, 1)
            yield ds


def test_rounded_window_independently_expected_cells(grid):
    result = rounded_window_reference(grid, (0.6, 1.8, 2.8, 3.6))
    # Offset floor=(0,0), rounded dimensions=(2,2), cells [-9999,1;4,5].
    assert result["window"] == [0, 0, 2, 2]
    assert result["n_expected"] == 4
    assert result["n_valid"] == 3
    assert result["n_missing"] == 1
    assert result["value"] == pytest.approx(10 / 3)
    assert result["coverage"] == 0.75


def test_all_masked_window(grid):
    result = rounded_window_reference(grid, (0, 3, 1, 4))
    assert result["value"] is None
    assert result["status"] == "unavailable"
    assert result["n_valid"] == 0


def test_outside_window_is_rejected(grid):
    with pytest.raises(ValueError, match="inside raster"):
        rounded_window_reference(grid, (-1, 0, 2, 3))


@pytest.mark.parametrize(
    "actual,expected,key",
    [
        (True, 1, "n_valid"),
        (0.0, None, "value"),
        (2.01, 2.0, "value"),
        (1.0000001, 1.0, "cell_lat"),
        (float("nan"), 2.0, "value"),
    ],
)
def test_discrepancies_are_not_silently_coerced(actual, expected, key):
    with pytest.raises(ValueError):
        equal(actual, expected, key)


def test_float32_value_tolerance():
    equal(4.0100002, 4.01, "value")


def test_offset_point_one_pixel_adjustment(grid):
    result = rounded_window_reference(grid, (0.95, 1.05, 2.95, 3.05))
    assert result["window"] == [1, 1, 2, 2]
    assert result["value"] == 7.5
