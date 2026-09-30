"""Hand-calculated missingness cases and real raster/Parquet round trips."""

import csv
import json

import duckdb
import numpy as np
import pytest
import rasterio
from rasterio.io import MemoryFile
from rasterio.transform import from_origin

from src.preprocessing.audit_gsa_missingness import (
    finite_summary,
    footprint_classifications,
    monthly_statistics,
)
from src.preprocessing.audit_gsa_quality import sample, sha256, write_csv


def test_zero_missing_and_nonfinite_have_separate_denominators():
    result = finite_summary([0, 2, None, float("inf"), float("nan")])
    assert result == dict(
        expected_count=5,
        valid_count=2,
        missing_count=1,
        nonfinite_count=2,
        coverage_fraction=0.4,
        zero_count=1,
        mean=1,
        available_sum=2,
        status="partial",
    )


@pytest.mark.parametrize("values", [[None, None], [float("nan"), float("inf")], []])
def test_unavailable_is_not_zero(values):
    result = finite_summary(values)
    assert result["valid_count"] == 0
    assert result["mean"] is None and result["available_sum"] is None
    assert result["status"] == "unavailable"


def test_valid_negative_temperature_is_retained():
    assert finite_summary([-2, 0, 2])["valid_count"] == 3
    assert finite_summary([-2, 0, 2])["mean"] == 0


def test_climatology_weights_and_missing_month():
    months = [1.0] * 12
    months[1] = 3.0
    expected = (365.25 + 2 * 28.25) / 365.25
    result = monthly_statistics(expected, months)
    assert result["weighted_daily"] == pytest.approx(expected)
    assert result["residual"] == pytest.approx(0)
    assert result["valid_count"] == 12
    months[1] = None
    result = monthly_statistics(expected, months)
    assert result["valid_count"] == 11
    assert result["valid_day_weight"] == 337
    assert result["weight_coverage_fraction"] == pytest.approx(337 / 365.25)
    assert result["weighted_daily"] is None
    assert result["comparison_status"] == "not_comparable"


@pytest.mark.parametrize("annual", [None, float("inf"), float("nan")])
def test_invalid_annual_prevents_comparison(annual):
    result = monthly_statistics(annual, [1.0] * 12)
    assert result["annual_valid_count"] == 0
    assert result["residual"] is None


def test_requires_twelve_months():
    with pytest.raises(ValueError, match="12"):
        monthly_statistics(1, [1] * 11)


def test_disk_raster_mask_zero_and_serialized_null_survive(tmp_path):
    path = tmp_path / "input.tif"
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=3,
        height=1,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=from_origin(0, 1, 1, 1),
        nodata=-999,
    ) as ds:
        ds.write(np.array([[0, -999, 4]], dtype="float32"), 1)
    original = sha256(path)
    with rasterio.open(path) as ds:
        records = [sample(ds, 0.5, x) for x in [0.5, 1.5, 2.5]]
    assert [r["value"] for r in records] == [0, None, 4]
    assert records[1]["status"] == "masked_nodata"
    json_path = tmp_path / "samples.json"
    json_path.write_text(json.dumps(records, allow_nan=False))
    assert json.loads(json_path.read_text())[1]["value"] is None
    write_csv(tmp_path / "samples.csv", records)
    with (tmp_path / "samples.csv").open() as stream:
        output = list(csv.DictReader(stream))
    assert output[1]["value"] == "" and output[0]["value"] == "0.0"
    assert sha256(path) == original
    con = duckdb.connect()
    # Real nullable Parquet round trip with a valid zero; no pandas coercion assumptions.
    target = str(tmp_path / "roundtrip.parquet").replace("'", "''")
    con.execute(
        f"COPY (SELECT * FROM (VALUES (0.0), (NULL), (4.0)) t(value)) "
        f"TO '{target}' (FORMAT PARQUET)"
    )
    vals = con.execute("SELECT value FROM read_parquet(?)", [target]).fetchall()
    assert [v[0] for v in vals] == [0, None, 4]
    con.close()


def test_masked_zero_is_not_valid_zero():
    with MemoryFile() as mem:
        with mem.open(
            driver="GTiff",
            width=1,
            height=1,
            count=1,
            dtype="float32",
            transform=from_origin(0, 1, 1, 1),
            nodata=0,
        ) as ds:
            ds.write(np.array([[0]], dtype="float32"), 1)
            assert sample(ds, 0.5, 0.5)["value"] is None


def test_footprint_checks_all_support_not_just_center():
    with MemoryFile() as bm, MemoryFile() as sm:
        with bm.open(
            driver="GTiff",
            width=3,
            height=1,
            count=1,
            dtype="float32",
            crs="EPSG:4326",
            transform=from_origin(0, 2, 2, 2),
        ) as base:
            with sm.open(
                driver="GTiff",
                width=4,
                height=2,
                count=1,
                dtype="float32",
                crs="EPSG:4326",
                transform=from_origin(0, 2, 1, 1),
                nodata=-999,
            ) as src:
                # First base footprint all masked; second has a valid zero in one corner.
                src.write(
                    np.array(
                        [[-999, -999, 0, -999], [-999, -999, -999, -999]],
                        dtype="float32",
                    ),
                    1,
                )
                out = list(footprint_classifications(base, src, [1, 1, 1], [1, 3, 5]))
                assert [r["category"] for r in out] == [
                    "source_layer_missingness",
                    "other_unknown",
                    "coverage_related",
                ]
                assert out[1]["source_valid_cells"] == 1
                assert list(footprint_classifications(base, src, [], [])) == []


def test_full_audit_reconciles_and_preserves_inputs(tmp_path):
    from src.preprocessing.audit_gsa_missingness import audit
    from src.preprocessing.audit_gsa_quality import LAYERS, column

    raw, parquet, output = [tmp_path / n for n in ["raw", "parquet", "output"]]
    raw.mkdir()
    parquet.mkdir()
    for layer in LAYERS:
        values = [0, np.nan, 2] if layer == "PVOUT" else [0, np.nan, np.nan]
        with rasterio.open(
            raw / f"{layer}.tif",
            "w",
            driver="GTiff",
            width=3,
            height=1,
            count=1,
            dtype="float32",
            crs="EPSG:4326",
            transform=from_origin(0, 1, 1, 1),
            nodata=float("nan"),
        ) as ds:
            ds.write(np.array([values], dtype="float32"), 1)
    conn = duckdb.connect()
    data = {"lat": [0.5, 0.5], "lon": [0.5, 2.5]}
    data.update(
        {column(layer): [0.0, 2.0 if layer == "PVOUT" else None] for layer in LAYERS}
    )
    target = str(parquet / "part.parquet").replace("'", "''")
    columns = ",".join(data)
    row1 = ",".join(str(values[0]) for values in data.values())
    row2 = ",".join(
        "NULL" if values[1] is None else str(values[1]) for values in data.values()
    )
    conn.execute(
        f"COPY (SELECT * FROM (VALUES ({row1}), ({row2})) t({columns})) "
        f"TO '{target}' (FORMAT PARQUET)"
    )
    conn.close()
    places = tmp_path / "places.csv"
    write_csv(
        places,
        [
            dict(place=f"p{i}", query_lat=0.5, query_lon=0.5 if i % 2 else 2.5)
            for i in range(26)
        ],
    )
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"provider": {"name": "tiny test fixture"}}))
    originals = {
        p: sha256(p) for p in list(raw.glob("*.tif")) + list(parquet.glob("*.parquet"))
    }
    audit(raw, parquet, output, places, manifest)
    summary = json.loads((output / "run.json").read_text())
    assert summary["missing_month_union"] == summary["missing_all_12_months"] == 1
    assert summary["comparable_pilot_count"] == 13
    assert summary["dataset_values_written"] is False
    assert all(sha256(p) == digest for p, digest in originals.items())
    with (output / "layer-statistics.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert rows[0]["valid_zero_count"] == "1" and rows[0]["null_count"] == "0"
    assert rows[1]["null_count"] == "1" and rows[1]["cell_mean"] == "0.0"
    with (output / "missingness-classification.csv").open() as stream:
        classified = list(csv.DictReader(stream))
    assert len(classified) == 19
    assert all(
        r["category"] == "source_layer_missingness" and r["count"] == "1"
        for r in classified
    )
    # All unavailable pilots must still finish, preserving null summary values.
    write_csv(
        places, [dict(place=f"p{i}", query_lat=0.5, query_lon=2.5) for i in range(26)]
    )
    audit(raw, parquet, output, places, manifest)
    summary = json.loads((output / "run.json").read_text())
    assert summary["comparable_pilot_count"] == 0
    assert summary["max_absolute_pilot_residual"] is None
