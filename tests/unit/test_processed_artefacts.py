"""Offline checks for the Sprint 2 processed artefacts (task 01A-79).

No data is needed. The tests read the dictionary, build tiny record files in
a temporary folder, and check that the coverage check and the manifest behave
as the exit criteria require. The comparison with the real schema module
(src/schema/output_record.py, ADR 0002) runs whenever that module is present.
"""

import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.preprocessing import check_dictionary_coverage as cov
from src.preprocessing import processed_manifest as pm

ROOT = Path(__file__).resolve().parents[2]
DICTIONARY = ROOT / "docs" / "data_dictionary" / "gsa_pvout_processed.md"
README = ROOT / "docs" / "data_dictionary" / "README.md"
HANDOFF = ROOT / "docs" / "handoff" / "sprint2_processed_handoff.md"

DICTIONARY_TEXT = DICTIONARY.read_text(encoding="utf-8")
DOCUMENTED = cov.documented_fields(DICTIONARY_TEXT)

# One available point value, one unavailable, in the documented field order.
_FAIRFAX = {
    "schema_version": "0.1.0",
    "record_id": "gsa:PVOUT:point_38.8500_-77.3000",
    "record_kind": "point_value",
    "source_id": "gsa",
    "source_version": "v2.2.68",
    "source_product": "Global Solar Atlas 2.0, World GIS data (GeoTIFF)",
    "dataset_version": "gsa-v2.2.68-2026-05-06",
    "retrieved_at": None,
    "layer": "PVOUT",
    "variable_name": "PV power potential",
    "value": 4.01,
    "unit": "kWh/kWp/day",
    "source_unit": "kWh/kWp/day",
    "status": "available",
    "geometry_type": "point",
    "query_lat": 38.85,
    "query_lon": -77.30,
    "cell_lat": 38.8542,
    "cell_lon": -77.2958,
    "data_basis": "cell_at_point",
    "resolution_arcsec": 30,
    "temporal_interpretation": "long_term_climatology",
    "temporal_resolution": "long_term",
    "period_description": "long-term average of daily totals, release 2026",
    "provisional": False,
    "completeness": "complete",
}


def _record(**overrides) -> dict:
    rec = {f: None for f in DOCUMENTED}
    rec.update(_FAIRFAX)
    rec.update(overrides)
    return rec


def _write_processed(tmp_path: Path, extra_col: str = "") -> Path:
    d = tmp_path / "processed"
    d.mkdir()
    records = [
        _record(),
        _record(
            record_id="gsa:PVOUT:point_64.1300_-21.9000",
            value=None,
            status="unavailable",
            reason="masked_in_bounds",
            query_lat=64.13,
            query_lon=-21.90,
            cell_lat=64.1292,
            cell_lon=-21.8958,
            completeness="unavailable",
        ),
    ]
    header = list(DOCUMENTED) + ([extra_col] if extra_col else [])
    with (d / "gsa_output_records.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=header)
        writer.writeheader()
        writer.writerows(records)
    (d / "gsa_output_records.metadata.json").write_text(
        json.dumps({"dataset_version": "gsa-v2.2.68-2026-05-06"})
    )
    (d / "gsa_output_records.json").write_text(
        json.dumps({"metadata": {}, "records": records})
    )
    return d


@pytest.fixture(autouse=True)
def producer_provenance(tmp_path, monkeypatch):
    declaration = {
        "pipeline_commit": "a" * 40,
        "dataset_version": "synthetic-test-only",
        "generation_command": "synthetic fixture; not a real pipeline run",
        "run_evidence": "synthetic test; no production evidence",
    }
    path = tmp_path / "producer-run.json"
    path.write_text(json.dumps(declaration))
    monkeypatch.setenv("PIPELINE_PROVENANCE", str(path))
    monkeypatch.delenv("PIPELINE_CMD", raising=False)
    return declaration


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
    assert "01A-77" in text, "README must say the artefacts wait for 01A-77"


def test_dictionary_field_tables_parse():
    assert len(DOCUMENTED) == len(set(DOCUMENTED)), "a field is documented twice"
    for name in ("schema_version", "status", "reason", "within_uncertainty"):
        assert name in DOCUMENTED
    for old in ("place_id", "pvout_ltay", "nodata_reason", "pvout_available"):
        assert old not in DOCUMENTED, f"pre-ADR field {old} still documented"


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
    pq.write_table(table, d / "gsa_output_records.parquet")
    assert cov.file_columns(d / "gsa_output_records.parquet") == list(DOCUMENTED)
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


def test_manifest_build_and_verify(tmp_path, monkeypatch, schema_from_dictionary):
    d = _write_processed(tmp_path)
    monkeypatch.setattr(pm, "MANIFEST_JSON", tmp_path / "m.json")
    monkeypatch.setattr(pm, "MANIFEST_MD", tmp_path / "m.md")
    manifest = pm.build(d)
    assert {e["file"] for e in manifest["files"]} == {
        "gsa_output_records.csv",
        "gsa_output_records.metadata.json",
        "gsa_output_records.json",
    }
    csv_entry = next(
        e for e in manifest["files"] if e["file"] == "gsa_output_records.csv"
    )
    assert csv_entry["rows"] == 2
    assert pm.verify(d) is True
    (d / "gsa_output_records.metadata.json").write_text("changed\n")
    assert pm.verify(d) is False


def test_handoff_note_exists_and_names_consumers():
    text = HANDOFF.read_text(encoding="utf-8")
    for phrase in ("Task 5.2", "Sprint 3", "processed_manifest", "unsupported"):
        assert phrase in text, f"handoff note lacks {phrase}"
    assert "status" in text and "reason" in text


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
        ("`0.1.0`", "`1.0`", "schema_version"),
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
    with (d / "gsa_output_records.csv").open("a") as stream:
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
    (d / "gsa_output_records.csv").unlink()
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


def test_packaging_head_is_not_producer_commit(
    tmp_path, monkeypatch, producer_provenance
):
    directory = _write_processed(tmp_path)
    monkeypatch.setattr(pm, "MANIFEST_JSON", tmp_path / "m.json")
    monkeypatch.setattr(pm, "MANIFEST_MD", tmp_path / "m.md")
    monkeypatch.setattr(pm, "git_commit", lambda: "b" * 40)
    manifest = pm.build(directory)
    assert manifest["pipeline_commit"] == "a" * 40
    assert manifest["packaging_commit"] == "b" * 40
    for key, value in producer_provenance.items():
        assert manifest[key] == value
    assert "producer declaration" in (tmp_path / "m.md").read_text()


def test_missing_producer_provenance_writes_nothing(tmp_path, monkeypatch):
    directory = _write_processed(tmp_path)
    monkeypatch.delenv("PIPELINE_PROVENANCE")
    manifest = tmp_path / "m.json"
    monkeypatch.setattr(pm, "MANIFEST_JSON", manifest)
    with pytest.raises(ValueError, match="PIPELINE_PROVENANCE"):
        pm.build(directory)
    assert not manifest.exists()


@pytest.mark.parametrize(
    "field,value",
    [
        ("pipeline_commit", "HEAD"),
        ("pipeline_commit", "abc1234"),
        ("generation_command", ""),
        ("dataset_version", None),
        ("run_evidence", " "),
    ],
)
def test_incomplete_producer_declarations_fail(
    tmp_path, monkeypatch, producer_provenance, field, value
):
    producer_provenance[field] = value
    path = tmp_path / "producer-run.json"
    path.write_text(json.dumps(producer_provenance))
    with pytest.raises(ValueError):
        pm.load_provenance()


def test_pipeline_command_must_match_declaration(monkeypatch):
    monkeypatch.setenv("PIPELINE_CMD", "different command")
    with pytest.raises(ValueError, match="differs"):
        pm.load_provenance()


def test_release_script_preserves_producer_identity(tmp_path, monkeypatch):
    checkout = tmp_path / "packaging"
    checkout.mkdir()
    shutil.copytree(
        ROOT / "src", checkout / "src", ignore=shutil.ignore_patterns("__pycache__")
    )
    shutil.copytree(ROOT / "docs/data_dictionary", checkout / "docs/data_dictionary")
    directory = _write_processed(tmp_path)
    env = dict(os.environ, PROCESSED_DIR=str(directory))
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    result = subprocess.run(
        ["bash", str(ROOT / "scripts/release_processed.sh")],
        cwd=checkout,
        env=env,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    manifest = json.loads(
        (checkout / "docs/provenance/processed_manifest.json").read_text()
    )
    note = (directory / "README.txt").read_text()
    assert manifest["pipeline_commit"] == "a" * 40
    assert "Declared producer pipeline commit: " + "a" * 40 in note
    assert "Packaging checkout commit:" in note
    assert "synthetic fixture; not a real pipeline run" in note
    assert "ALL PASS" in result.stdout
    assert any(e["file"] == "README.txt" for e in manifest["files"])

    # Missing provenance must stop even an explicitly supplied pipeline command.
    marker = tmp_path / "must-not-run"
    env.pop("PIPELINE_PROVENANCE")
    env["PIPELINE_CMD"] = f"touch {marker}"
    result = subprocess.run(
        ["bash", str(ROOT / "scripts/release_processed.sh")],
        cwd=checkout,
        env=env,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode != 0
    assert not marker.exists()


def test_manifest_verify_rejects_duplicate_entries(tmp_path, monkeypatch):
    directory = _write_processed(tmp_path)
    monkeypatch.setattr(pm, "MANIFEST_JSON", tmp_path / "m.json")
    monkeypatch.setattr(pm, "MANIFEST_MD", tmp_path / "m.md")
    manifest = pm.build(directory)
    manifest["files"].append(manifest["files"][0])
    pm.MANIFEST_JSON.write_text(json.dumps(manifest))
    assert not pm.verify(directory)


def test_manifest_build_failure_preserves_previous_json(tmp_path, monkeypatch):
    directory = _write_processed(tmp_path)
    manifest = tmp_path / "m.json"
    manifest.write_text("previous accepted manifest")
    markdown = tmp_path / "m.md"
    markdown.mkdir()  # Reproducible failure after JSON write in original build.
    monkeypatch.setattr(pm, "MANIFEST_JSON", manifest)
    monkeypatch.setattr(pm, "MANIFEST_MD", markdown)
    with pytest.raises(OSError):
        pm.build(directory)
    assert manifest.read_text() == "previous accepted manifest"


def test_release_note_failure_preserves_existing_manifest(tmp_path):
    checkout = tmp_path / "packaging"
    checkout.mkdir()
    shutil.copytree(
        ROOT / "src", checkout / "src", ignore=shutil.ignore_patterns("__pycache__")
    )
    shutil.copytree(ROOT / "docs/data_dictionary", checkout / "docs/data_dictionary")
    directory = _write_processed(tmp_path)
    (directory / "README.txt").mkdir()
    manifest = checkout / "docs/provenance/processed_manifest.json"
    manifest.parent.mkdir()
    manifest.write_text("previous accepted manifest")
    env = dict(os.environ, PROCESSED_DIR=str(directory))
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    result = subprocess.run(
        ["bash", str(ROOT / "scripts/release_processed.sh")],
        cwd=checkout,
        env=env,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode != 0
    assert manifest.read_text() == "previous accepted manifest"


@pytest.mark.parametrize(
    "mutation",
    [
        lambda m: m.update(files=None),
        lambda m: m.update(files=[None]),
        lambda m: m["files"][0].update(file="../outside.csv"),
        lambda m: m["files"][0].update(file="/absolute.csv"),
        lambda m: m["files"][0].update(file="nested/../alias.csv"),
        lambda m: m["files"][0].update(bytes=True),
        lambda m: m["files"][0].update(sha256="not-a-hash"),
        lambda m: m["files"][0].update(rows=True),
        lambda m: m.update(total_bytes=0),
    ],
)
def test_malformed_manifest_fails_closed(tmp_path, monkeypatch, mutation):
    directory = _write_processed(tmp_path)
    monkeypatch.setattr(pm, "MANIFEST_JSON", tmp_path / "m.json")
    monkeypatch.setattr(pm, "MANIFEST_MD", tmp_path / "m.md")
    manifest = pm.build(directory)
    mutation(manifest)
    pm.MANIFEST_JSON.write_text(json.dumps(manifest))
    assert pm.verify(directory) is False


def test_duplicate_json_keys_fail_closed(tmp_path, monkeypatch):
    path = tmp_path / "manifest.json"
    path.write_text('{"files": [], "files": []}')
    monkeypatch.setattr(pm, "MANIFEST_JSON", path)
    assert not pm.verify(tmp_path)
    monkeypatch.setenv("PIPELINE_PROVENANCE", str(path))
    with pytest.raises(ValueError, match="duplicate JSON key"):
        pm.load_provenance()


def test_manifest_rejects_symlink_to_external_bytes(tmp_path, monkeypatch):
    directory = _write_processed(tmp_path)
    monkeypatch.setattr(pm, "MANIFEST_JSON", tmp_path / "m.json")
    monkeypatch.setattr(pm, "MANIFEST_MD", tmp_path / "m.md")
    pm.build(directory)
    file = directory / "gsa_output_records.csv"
    outside = tmp_path / "outside.csv"
    file.replace(outside)
    file.symlink_to(outside)
    assert not pm.verify(directory)
    with pytest.raises(ValueError):
        pm.build(directory)


def test_release_publish_failure_rolls_back_note_and_manifests(tmp_path, monkeypatch):
    directory = _write_processed(tmp_path)
    note = directory / "README.txt"
    note.write_text("previous note")
    manifest, markdown = tmp_path / "m.json", tmp_path / "m.md"
    manifest.write_text("previous manifest")
    markdown.write_text("previous markdown")
    monkeypatch.setattr(pm, "MANIFEST_JSON", manifest)
    monkeypatch.setattr(pm, "MANIFEST_MD", markdown)
    original_replace = pm.os.replace
    failed = False

    def fail_once(source, target):
        nonlocal failed
        if Path(target) == markdown and not failed:
            failed = True
            raise OSError("injected final publication failure")
        original_replace(source, target)

    monkeypatch.setattr(pm.os, "replace", fail_once)
    with pytest.raises(OSError, match="injected"):
        pm.release(directory)
    assert note.read_text() == "previous note"
    assert manifest.read_text() == "previous manifest"
    assert markdown.read_text() == "previous markdown"
    assert not list(tmp_path.rglob(".release-*"))


def test_pipeline_refuses_populated_output_before_execution(
    tmp_path, producer_provenance
):
    directory = _write_processed(tmp_path)
    marker = tmp_path / "must-not-run"
    command = f"touch {marker}"
    producer_provenance["generation_command"] = command
    (tmp_path / "producer-run.json").write_text(json.dumps(producer_provenance))
    before = {p.name: p.read_bytes() for p in directory.iterdir()}
    env = dict(os.environ, PROCESSED_DIR=str(directory), PIPELINE_CMD=command)
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    result = subprocess.run(
        ["bash", str(ROOT / "scripts/release_processed.sh")],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode != 0
    assert "populated destination" in result.stdout
    assert not marker.exists()
    assert before == {p.name: p.read_bytes() for p in directory.iterdir()}


@pytest.mark.parametrize(
    "field",
    ["pipeline_commit", "dataset_version", "generation_command", "run_evidence"],
)
def test_verify_requires_complete_provenance_shape(tmp_path, monkeypatch, field):
    directory = _write_processed(tmp_path)
    monkeypatch.setattr(pm, "MANIFEST_JSON", tmp_path / "m.json")
    monkeypatch.setattr(pm, "MANIFEST_MD", tmp_path / "m.md")
    manifest = pm.build(directory)
    manifest.pop(field)
    pm.MANIFEST_JSON.write_text(json.dumps(manifest))
    assert not pm.verify(directory)


def test_publication_retains_backup_if_rollback_storage_fails(tmp_path, monkeypatch):
    first, second = tmp_path / "first", tmp_path / "second"
    first.write_bytes(b"previous first")
    second.write_bytes(b"previous second")
    replace = pm.os.replace
    calls = 0

    def fail_after_first(source, target):
        nonlocal calls
        calls += 1
        if calls > 1:
            raise OSError("storage unavailable")
        replace(source, target)

    monkeypatch.setattr(pm.os, "replace", fail_after_first)
    with pytest.raises(OSError) as failure:
        pm._publish({first: b"new first", second: b"new second"})
    assert "retained backup" in str(failure.value.__notes__)
    assert b"previous first" in [p.read_bytes() for p in tmp_path.glob(".release-*")]
