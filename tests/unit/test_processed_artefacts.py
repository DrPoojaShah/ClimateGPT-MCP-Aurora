"""Offline checks for the Sprint 2 processed artefacts (task 01A-79).

No data is needed. The tests read the dictionary, build tiny record files in
a temporary folder, and check that the coverage check and the manifest behave
as the exit criteria require. The comparison with the real schema module
(src/schema/output_record.py, ADR 0002) runs whenever that module is present.
"""

import csv
import json
from pathlib import Path

import pytest

from src.preprocessing import check_dictionary_coverage as cov
from src.preprocessing import processed_manifest as pm

ROOT = Path(__file__).resolve().parents[2]
DICTIONARY = ROOT / "docs" / "data_dictionary" / "gsa_pvout_processed.md"
README = ROOT / "docs" / "data_dictionary" / "README.md"
HANDOFF = ROOT / "docs" / "handoff" / "archive" / "sprint2_processed_handoff.md"

DICTIONARY_TEXT = DICTIONARY.read_text(encoding="utf-8")
DOCUMENTED = cov.documented_fields(DICTIONARY_TEXT)
STEM = "gsa_pvout_records"

# One available point value, one unavailable, in the documented field order.
_FAIRFAX = {
    "schema_version": "0.1.0",
    "record_id": "gsa:PVOUT:fairfax-va-gmu",
    "record_kind": "point_value",
    "source_id": "gsa",
    "source_version": "v2.2.68",
    "source_product": "World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF",
    "dataset_version": "gsa-v2.2.68-2026-05-06",
    "retrieved_at": None,
    "layer": "PVOUT",
    "variable_name": "PV power potential",
    "value": 4.01,
    "unit": "kWh/kWp/day",
    "source_unit": "kWh/kWp/day",
    "status": "available",
    "geometry_type": "point",
    "query_lat": 38.8304,
    "query_lon": -77.3078,
    "cell_lat": 38.8292,
    "cell_lon": -77.3042,
    "data_basis": "cell_at_point",
    "resolution_arcsec": 30.0,
    "temporal_interpretation": "long_term_climatology",
    "temporal_resolution": "long_term",
    "period_description": (
        "long-term average; regional window 1994-2025 to 2019-2025; "
        "provider release 2026"
    ),
    "provisional": False,
}


def _record(**overrides) -> dict:
    rec = {f: None for f in DOCUMENTED}
    rec.update(_FAIRFAX)
    rec.update(overrides)
    return rec


def _records() -> list[dict]:
    return [
        _record(),
        _record(
            record_id="gsa:PVOUT:reykjavik-iceland",
            value=None,
            status="unavailable",
            reason="masked_in_bounds",
            query_lat=64.1466,
            query_lon=-21.9426,
            cell_lat=64.1458,
            cell_lon=-21.9458,
        ),
    ]


def _write_processed(tmp_path: Path, extra_col: str = "") -> Path:
    d = tmp_path / "processed"
    d.mkdir()
    records = _records()
    header = list(DOCUMENTED) + ([extra_col] if extra_col else [])
    with (d / f"{STEM}.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=header)
        writer.writeheader()
        writer.writerows(records)
    (d / f"{STEM}.metadata.json").write_text(
        json.dumps({"schema_version": "0.1.0", "datasets": {}})
    )
    (d / f"{STEM}.json").write_text(
        json.dumps({"metadata": {}, "records": records, "response_examples": []})
    )
    return d


def _write_release_layout(tmp_path: Path) -> Path:
    """The real five-file layout of the 01A-77 pipeline output."""
    d = _write_processed(tmp_path)
    records = _records()
    features = [
        {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [r["query_lon"], r["query_lat"]],
            },
            "properties": r,
        }
        for r in records
    ]
    (d / f"{STEM}.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "metadata": {}, "features": features})
    )
    artifacts = {
        f"{STEM}{suffix}": pm.sha256_of(d / f"{STEM}{suffix}")
        for suffix in (".json", ".csv", ".metadata.json", ".geojson")
    }
    (d / f"{STEM}.run.json").write_text(
        json.dumps(
            {
                "generated_at": "2026-09-30T00:00:00+00:00",
                "dataset_version": "gsa-v2.2.68-2026-05-06",
                "pipeline_script": "src/preprocessing/raster_pipeline.py",
                "pipeline_script_sha256": "ab" * 32,
                "record_count": len(records),
                "source_sha256_verified": "cd" * 32,
                "artifacts": artifacts,
            }
        )
    )
    return d


@pytest.fixture
def schema_from_dictionary(monkeypatch):
    """Stand in for src/schema/output_record.py when it is not on the branch."""
    monkeypatch.setattr(cov, "schema_field_names", lambda: list(DOCUMENTED))


def test_readme_covers_required_semantics():
    text = README.read_text(encoding="utf-8")
    lower = text.lower()
    for phrase in (
        "nodata",
        "long-term average",
        "temporal_interpretation",
        "dataset_version",
        "data_basis",
        "coverage",
        "completeness",
        "adr 0002",
    ):
        assert phrase in lower, f"README does not cover {phrase}"
    assert "](../limitations/gsa_pvout_limitations.md)" in text
    assert "01A-77" in text, "README must name the pipeline task"


def test_dictionary_field_tables_parse():
    assert len(DOCUMENTED) == len(set(DOCUMENTED)), "a field is documented twice"
    for name in ("schema_version", "status", "reason", "within_uncertainty"):
        assert name in DOCUMENTED
    for old in ("place_id", "pvout_ltay", "nodata_reason", "pvout_available"):
        assert old not in DOCUMENTED, f"pre-ADR field {old} still documented"


def test_dictionary_uses_real_pipeline_strings():
    for real in (
        "gsa:PVOUT:reykjavik-iceland",
        "gsa:PVOUT:virginia-bbox:mean",
        "long-term average; regional window 1994-2025 to 2019-2025; "
        "provider release 2026",
        "gsa_pvout_records.json",
    ):
        assert real in DICTIONARY_TEXT, f"dictionary lacks {real}"
    assert "gsa_output_records" not in DICTIONARY_TEXT


def test_dictionary_matches_schema_module():
    pytest.importorskip("src.schema.output_record")
    assert cov.check_schema(DICTIONARY_TEXT, cov.schema_field_names()) == []


def test_coverage_passes_when_every_column_documented(tmp_path, schema_from_dictionary):
    d = _write_processed(tmp_path)
    assert cov.check(d, DICTIONARY_TEXT) == []


def test_coverage_fails_on_undocumented_column(tmp_path, schema_from_dictionary):
    d = _write_processed(tmp_path, extra_col="mystery")
    problems = cov.check(d, DICTIONARY_TEXT)
    assert any("mystery" in p for p in problems)


def test_coverage_reads_parquet_list_columns_by_name(tmp_path, schema_from_dictionary):
    pa = pytest.importorskip("pyarrow")
    pq = pytest.importorskip("pyarrow.parquet")
    d = tmp_path / "processed"
    d.mkdir()
    rec = _record(record_kind="comparison", operands=["a", "b"])
    table = pa.table({f: [rec.get(f)] for f in DOCUMENTED})
    pq.write_table(table, d / f"{STEM}.parquet")
    assert cov.file_columns(d / f"{STEM}.parquet") == list(DOCUMENTED)
    assert cov.check(d, DICTIONARY_TEXT) == []


def test_coverage_reports_schema_field_missing_from_dictionary(tmp_path, monkeypatch):
    monkeypatch.setattr(
        cov, "schema_field_names", lambda: list(DOCUMENTED) + ["new_field"]
    )
    problems = cov.check(None, DICTIONARY_TEXT)
    assert problems == [
        "dictionary: field 'new_field' is in the schema but not documented"
    ]


def test_coverage_skips_files_when_folder_missing(tmp_path, schema_from_dictionary):
    assert cov.check(tmp_path / "absent", DICTIONARY_TEXT) == []


def test_release_layout_of_the_real_pipeline_passes(tmp_path, schema_from_dictionary):
    """Regression: the run manifest is not a records file (PR #40 review)."""
    d = _write_release_layout(tmp_path)
    assert sorted(p.name for p in d.iterdir()) == sorted(
        f"{STEM}{s}"
        for s in (".json", ".csv", ".metadata.json", ".geojson", ".run.json")
    )
    assert cov.check(d, DICTIONARY_TEXT, require_records=True) == []


def test_release_check_reads_geojson_feature_properties(tmp_path):
    d = _write_release_layout(tmp_path)
    data = json.loads((d / f"{STEM}.geojson").read_text())
    data["features"][1]["properties"]["mystery"] = 1
    del data["features"][1]["properties"]["status"]
    (d / f"{STEM}.geojson").write_text(json.dumps(data))
    problems = cov.check(d, DICTIONARY_TEXT, require_records=True)
    assert any("geojson: record 2: column 'mystery'" in p for p in problems)
    assert any("geojson: record 2: schema field 'status'" in p for p in problems)
    (d / f"{STEM}.geojson").write_text(json.dumps({"type": "FeatureCollection"}))
    assert any(
        "geojson: expected a nonempty records list" in p
        for p in cov.check(d, DICTIONARY_TEXT, require_records=True)
    )


def test_manifest_build_and_verify(tmp_path, monkeypatch, schema_from_dictionary):
    d = _write_processed(tmp_path)
    monkeypatch.setattr(pm, "MANIFEST_JSON", tmp_path / "m.json")
    monkeypatch.setattr(pm, "MANIFEST_MD", tmp_path / "m.md")
    manifest = pm.build(d)
    assert {e["file"] for e in manifest["files"]} == {
        f"{STEM}.csv",
        f"{STEM}.metadata.json",
        f"{STEM}.json",
    }
    csv_entry = next(e for e in manifest["files"] if e["file"] == f"{STEM}.csv")
    assert csv_entry["rows"] == 2
    rows = {e["file"]: e["rows"] for e in manifest["files"]}
    assert rows[f"{STEM}.json"] == 2
    assert rows[f"{STEM}.metadata.json"] is None
    assert manifest["producer"] is None
    assert pm.verify(d) is True
    (d / f"{STEM}.metadata.json").write_text("changed\n")
    assert pm.verify(d) is False


def test_manifest_records_producer_from_run_manifest(tmp_path, monkeypatch):
    d = _write_release_layout(tmp_path)
    monkeypatch.setattr(pm, "MANIFEST_JSON", tmp_path / "m.json")
    monkeypatch.setattr(pm, "MANIFEST_MD", tmp_path / "m.md")
    monkeypatch.setenv("PRODUCER_COMMIT", "36956ff")
    manifest = pm.build(d)
    assert "pipeline_commit" not in manifest
    assert manifest["packaging_commit"]
    producer = manifest["producer"]
    assert producer["run_manifest"] == f"{STEM}.run.json"
    assert producer["pipeline_script_sha256"] == "ab" * 32
    assert producer["record_count"] == 2
    assert producer["producer_commit"] == "36956ff"
    rows = {e["file"]: e["rows"] for e in manifest["files"]}
    assert rows[f"{STEM}.geojson"] == 2
    assert rows[f"{STEM}.run.json"] is None
    assert "pipeline_script_sha256" in (tmp_path / "m.md").read_text()
    assert pm.verify(d) is True


def test_manifest_refuses_artefacts_from_another_run(tmp_path, monkeypatch):
    d = _write_release_layout(tmp_path)
    monkeypatch.setattr(pm, "MANIFEST_JSON", tmp_path / "m.json")
    monkeypatch.setattr(pm, "MANIFEST_MD", tmp_path / "m.md")
    (d / f"{STEM}.csv").write_text("changed after the run\n")
    with pytest.raises(SystemExit):
        pm.build(d)


def test_handoff_note_exists_and_names_consumers():
    text = HANDOFF.read_text(encoding="utf-8")
    for phrase in ("Task 5.2", "Sprint 3", "processed_manifest", "unsupported"):
        assert phrase in text, f"handoff note lacks {phrase}"
    assert "status" in text and "reason" in text
    assert "Future-layer tests" in text


@pytest.mark.parametrize("stage", ["raw", "interim", "processed"])
def test_layout_keeps_stages_separate(stage):
    readme = README.read_text(encoding="utf-8")
    assert f"`data/{stage}/gsa/`" in readme


def test_dictionary_rejects_semantic_drift():
    assert cov.check_definitions(DICTIONARY_TEXT) == []
    for old, new, message in [
        ("| operands | list | yes |", "| operands | str | yes |", "operands"),
        (
            "| retrieved_at | datetime | yes |",
            "| retrieved_at | datetime | no |",
            "retrieved_at",
        ),
        ("`0.2.0`", "`1.0`", "schema_version"),
    ]:
        assert old in DICTIONARY_TEXT
        assert any(
            message in p
            for p in cov.check_definitions(DICTIONARY_TEXT.replace(old, new))
        )


def test_release_requires_records(tmp_path):
    assert cov.check(tmp_path / "absent", DICTIONARY_TEXT, require_records=True)
    (tmp_path / "README.txt").write_text("Release not produced yet")
    assert cov.check(tmp_path, DICTIONARY_TEXT, require_records=True)
    (tmp_path / "empty.csv").write_text(",".join(DOCUMENTED) + "\n")
    assert any(
        "no records" in p
        for p in cov.check(tmp_path, DICTIONARY_TEXT, require_records=True)
    )


@pytest.mark.parametrize("bad", [{"extra": 1}, None, []])
def test_coverage_checks_later_json_records(tmp_path, bad):
    (tmp_path / "records.json").write_text(json.dumps({"records": [_record(), bad]}))
    problems = cov.check(tmp_path, DICTIONARY_TEXT, require_records=True)
    assert any("record 2" in p for p in problems)


def test_release_checks_csv_width_and_valid_rows(tmp_path):
    d = _write_processed(tmp_path)
    assert cov.check(d, DICTIONARY_TEXT, require_records=True) == []
    with (d / f"{STEM}.csv").open("a") as stream:
        stream.write("too,few,columns\n")
    assert any(
        "wrong column count" in p
        for p in cov.check(d, DICTIONARY_TEXT, require_records=True)
    )


def test_release_rejects_empty_parquet(tmp_path):
    pa = pytest.importorskip("pyarrow")
    pq = pytest.importorskip("pyarrow.parquet")
    pq.write_table(pa.table({f: [] for f in DOCUMENTED}), tmp_path / "empty.parquet")
    assert any(
        "no records" in p
        for p in cov.check(tmp_path, DICTIONARY_TEXT, require_records=True)
    )


def test_manifest_rejects_extra_and_missing_files(tmp_path, monkeypatch):
    d = _write_processed(tmp_path)
    monkeypatch.setattr(pm, "MANIFEST_JSON", tmp_path / "manifest.json")
    monkeypatch.setattr(pm, "MANIFEST_MD", tmp_path / "manifest.md")
    pm.build(d)
    (d / ".DS_Store").write_text("ignored consistently")
    assert pm.verify(d)
    extra = d / "nested" / "stale.csv"
    extra.parent.mkdir()
    extra.write_text("extra")
    assert not pm.verify(d)
    extra.unlink()
    (d / f"{STEM}.csv").unlink()
    assert not pm.verify(d)


def test_manifest_counts_csv_records_not_lines(tmp_path):
    path = tmp_path / "records.csv"
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["description", "value"])
        writer.writerow(["first line\nsecond line", 1])
    assert pm.row_count(path) == 1


def test_manifest_rejects_empty_inventory(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"files": []}))
    monkeypatch.setattr(pm, "MANIFEST_JSON", manifest)
    assert not pm.verify(tmp_path / "absent")
