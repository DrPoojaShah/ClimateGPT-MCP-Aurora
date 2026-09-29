"""Audit rerun controls with real tiny rasters and Parquet, never measured evidence."""

import builtins
import csv
import json
from argparse import Namespace
from pathlib import Path

import duckdb
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from src.preprocessing import audit_gsa_quality as audit


def test_empty_csv_does_not_truncate_existing_file(tmp_path):
    path = tmp_path / "evidence.csv"
    path.write_text("keep existing evidence\n")
    with pytest.raises(ValueError, match="empty CSV"):
        audit.write_csv(path, [])
    assert path.read_text() == "keep existing evidence\n"


@pytest.mark.parametrize(
    "body,message",
    [
        ("place,query_lat,query_lon\n", "nonempty roster"),
        ("place,query_lat,query_lon\n,0,0\n", "nonempty pilot names"),
        ("place,latitude,longitude\na,0,0\n", "requires unique columns"),
        ("place,query_lat,query_lon\na,0\n", "Malformed"),
        ("place,query_lat,query_lon\na,0,0,extra\n", "Malformed"),
        ("place,query_lat,query_lon\na,no,0\n", "Invalid coordinate: a"),
        ("place,query_lat,query_lon\na,nan,0\n", "Invalid coordinate: a"),
        ("place,query_lat,query_lon\na,0,inf\n", "Invalid coordinate: a"),
    ],
)
def test_malformed_roster_has_actionable_error(tmp_path, body, message):
    path = tmp_path / "places.csv"
    path.write_text(body)
    with pytest.raises(ValueError, match=message):
        audit.load_places(path)


def test_roster_count_is_dynamic_and_unicode_is_preserved(tmp_path):
    path = tmp_path / "places.csv"
    path.write_text(
        "place,query_lat,query_lon\nReykjavík,64.1,-21.9\n", encoding="utf-8"
    )
    assert audit.load_places(path) == [
        {"place": "Reykjavík", "query_lat": 64.1, "query_lon": -21.9}
    ]


def test_defaults_are_repo_relative_and_overrides_remain_cwd_relative(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    calls = []
    monkeypatch.setattr(audit, "run", calls.append)
    audit.main(["--raw-dir", "raw", "--output", "out"])
    assert calls[-1].places == audit.ROOT / "docs/limitations/evidence/pilot-places.csv"
    assert calls[-1].manifest == audit.ROOT / "docs/provenance/gsa_manifest.json"
    audit.main(["--raw-dir", "raw", "--output", "out", "--places", "local.csv"])
    assert calls[-1].places == Path("local.csv")


def test_cli_file_failure_is_concise(tmp_path, monkeypatch, capsys):
    def fail(args):
        raise FileNotFoundError("missing roster.csv")

    monkeypatch.setattr(audit, "run", fail)
    with pytest.raises(SystemExit) as exc:
        audit.main(["--raw-dir", str(tmp_path), "--output", str(tmp_path / "out")])
    assert exc.value.code == 1
    assert "Audit failed: missing roster.csv" in capsys.readouterr().err


def test_optional_duckdb_failure_explains_native_only_option(tmp_path, monkeypatch):
    original = builtins.__import__

    def missing(name, *args, **kwargs):
        if name == "duckdb":
            raise ImportError("test missing dependency")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", missing)
    with pytest.raises(ValueError, match="omit --parquet-dir"):
        audit.derived_checks(tmp_path, tmp_path, {})


def test_empty_parquet_has_clear_error_and_closes_connection(tmp_path, monkeypatch):
    path = tmp_path / "empty.parquet"
    columns = [f"NULL::DOUBLE AS {audit.column(layer)}" for layer in audit.LAYERS]
    with duckdb.connect() as writer:
        writer.execute(
            "COPY (SELECT " + ",".join(columns) + " WHERE false) TO ? (FORMAT PARQUET)",
            [str(path)],
        )
    connection = duckdb.connect()
    monkeypatch.setattr(duckdb, "connect", lambda: connection)
    with pytest.raises(ValueError, match="contains no rows"):
        audit.derived_checks(tmp_path, tmp_path, {})
    with pytest.raises(duckdb.ConnectionException):
        connection.execute("SELECT 1")


@pytest.mark.parametrize("all_missing", [False, True])
def test_real_native_run_preserves_zero_and_nodata_with_dynamic_counts(
    tmp_path, monkeypatch, all_missing
):
    # Keep the 13 PVOUT layers needed for annual/monthly checks, plus one auxiliary.
    layers = ["PVOUT"] + [f"PVOUT_{m:02d}" for m in range(1, 13)] + ["ELE"]
    monkeypatch.setattr(audit, "LAYERS", layers)
    raw = tmp_path / "raw"
    raw.mkdir()
    manifest = {"layers": {}}
    for layer in layers:
        path = raw / f"{layer}.tif"
        with rasterio.open(
            path,
            "w",
            driver="GTiff",
            width=2,
            height=1,
            count=1,
            dtype="float32",
            crs="EPSG:4326",
            transform=from_origin(0, 1, 1, 1),
            nodata=-9999,
        ) as ds:
            ds.write(
                np.array([[-9999 if all_missing else 0, -9999]], dtype="float32"), 1
            )
        path.with_suffix(".tif.xml").write_text(
            "<root><abstract>synthetic</abstract></root>"
        )
        manifest["layers"][audit.archive_key(layer)] = {
            "filename": "synthetic.zip",
            "sha256": "synthetic",
            "bytes": 0,
            "provider_file_date": "test",
            "unit": "test",
            "url": "test-only",
        }
    places = tmp_path / "places.csv"
    places.write_text("place,query_lat,query_lon\nzero,0.5,0.5\nmissing,0.5,1.5\n")
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest))
    output = tmp_path / "out"
    audit.run(
        Namespace(
            raw_dir=raw,
            places=places,
            manifest=manifest_path,
            output=output,
            verify_archives=False,
            parquet_dir=None,
            pilot_extract=places,
        )
    )
    result = json.loads((output / "run.json").read_text())
    assert result["pilot_count"] == 2
    assert result["raster_count"] == 14
    assert result["native_samples"] == 28
    assert result["max_absolute_pilot_residual"] == (None if all_missing else 0)
    with (output / "pilot-coverage.csv").open() as stream:
        coverage = list(csv.DictReader(stream))
    assert coverage[0]["available_layers"] == ("0" if all_missing else "14")
    assert coverage[1]["available_layers"] == "0"
    assert result["status_counts"]["masked_nodata"] == (28 if all_missing else 14)
    assert (
        json.loads((output / "legacy-extract-audit.json").read_text())["missing_places"]
        == []
    )


def test_duplicate_headers_and_malformed_legacy_rows_fail(tmp_path):
    path = tmp_path / "legacy.csv"
    path.write_text("place,place\nfirst,second\n")
    with pytest.raises(ValueError, match="unique columns"):
        audit.read_csv_rows(path, {"place"})
    path.write_text("place,value\nfirst,1,extra\n")
    with pytest.raises(ValueError, match="Malformed CSV row 2"):
        audit.read_csv_rows(path, {"place"})
