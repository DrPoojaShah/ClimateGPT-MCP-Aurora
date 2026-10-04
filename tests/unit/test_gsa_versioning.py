"""Tests for the GSA source-update check and release versioning (task 01A-93).

Offline: the provider list is a saved copy of the real download list
(tests/fixtures/gsa/provider_download_list_2026-10-04.json) and every release
is a small folder built in a temporary directory.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from src.preprocessing import gsa_versioning as gv

ROOT = Path(__file__).resolve().parents[2]
PROVIDER_SNAPSHOT = (
    ROOT / "tests" / "fixtures" / "gsa" / "provider_download_list_2026-10-04.json"
)
ARCHIVE = gv.PVOUT_YEARLY_ARCHIVE
SOURCE_SHA = "a" * 64


def real_manifest() -> dict:
    return json.loads(gv.RAW_MANIFEST.read_text(encoding="utf-8"))


def small_manifest(file_date="2026-05-06", sha=SOURCE_SHA, version="v2.2.68") -> dict:
    return {
        "provider": {"model_version": f"{version} (test release)"},
        "layers": {
            "PVOUT_LTAy": {
                "filename": ARCHIVE,
                "bytes": 361720317,
                "sha256": sha,
                "provider_file_date": file_date,
                "url": "https://example.invalid/" + ARCHIVE,
            }
        },
    }


def make_release(
    folder: Path, dataset_version: str, value: float, sha=SOURCE_SHA
) -> Path:
    """A minimal pipeline output: records JSON, CSV and a run manifest."""
    folder.mkdir(parents=True, exist_ok=True)
    record = {
        "record_id": "gsa:PVOUT:fairfax-va-gmu",
        "dataset_version": dataset_version,
        "source_version": dataset_version.split("-")[1],
        "value": value,
        "unit": "kWh/kWp/day",
        "status": "available",
    }
    (folder / gv.RECORDS_FILE).write_text(
        json.dumps({"records": [record]}), encoding="utf-8"
    )
    (folder / "gsa_pvout_records.csv").write_text(
        f"record_id,value\nfairfax,{value}\n", encoding="utf-8"
    )
    artifacts = {
        name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
        for name in (gv.RECORDS_FILE, "gsa_pvout_records.csv")
    }
    run = {
        "generated_at": f"2026-10-04T00:00:0{int(value) % 10}+00:00",
        "dataset_version": dataset_version,
        "source_version": dataset_version.split("-")[1],
        "source_archive": ARCHIVE,
        "source_sha256_expected": sha,
        "source_sha256_verified": sha,
        "pipeline_script": "src/preprocessing/raster_pipeline.py",
        "pipeline_script_sha256": "b" * 64,
        "record_count": 1,
        "artifacts": artifacts,
    }
    (folder / gv.RUN_FILE).write_text(json.dumps(run), encoding="utf-8")
    return folder


def folder_hashes(folder: Path) -> dict:
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(folder.iterdir())
    }


def publish(tmp_path, candidate, release, manifest, *extra) -> int:
    manifest_path = tmp_path / "raw_manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return gv.main(
        [
            "--manifest",
            str(manifest_path),
            "publish",
            "--candidate",
            str(candidate),
            "--release",
            str(release),
            "--archive-root",
            str(tmp_path / "archive"),
            *extra,
        ]
    )


# ---------------------------------------------------------------- criterion 1
def test_raw_manifest_records_version_date_and_checksum_for_every_layer():
    manifest = real_manifest()
    assert gv.model_version(manifest) == "v2.2.68"
    for layer in manifest["layers"].values():
        assert len(layer["sha256"]) == 64
        assert layer["provider_file_date"] and layer["bytes"] > 0


def test_pipeline_source_identity_matches_the_raw_manifest():
    assert gv.check_pipeline(real_manifest(), gv.pipeline_constants()) == []
    assert (
        gv.expected_dataset_version(real_manifest(), ARCHIVE)
        == "gsa-v2.2.68-2026-05-06"
    )


# ------------------------------------------------------------ criteria 2 and 3
def test_check_on_the_real_provider_list_finds_no_change(capsys):
    code = gv.main(["check", "--provider-list", str(PROVIDER_SNAPSHOT)])
    out = capsys.readouterr().out
    assert code == gv.EXIT_OK
    assert "NO CHANGE" in out and out.count("unchanged") == 9


def test_check_writes_nothing_but_its_report(tmp_path):
    before = gv.RAW_MANIFEST.read_bytes()
    report = tmp_path / "check.json"
    gv.main(
        ["check", "--provider-list", str(PROVIDER_SNAPSHOT), "--json-out", str(report)]
    )
    assert gv.RAW_MANIFEST.read_bytes() == before
    assert json.loads(report.read_text())["outcome"] == "no_change"


@pytest.mark.parametrize(
    "edit, expected",
    [
        (lambda e: e.update(size=e["size"] + 1), ["size"]),
        (lambda e: e.update(lastModified="2027-01-15T10:00:00.000Z"), ["file_date"]),
    ],
)
def test_check_detects_a_changed_layer(tmp_path, capsys, edit, expected):
    provider = json.loads(PROVIDER_SNAPSHOT.read_text())
    entry = next(e for e in provider if e["name"] == ARCHIVE)
    edit(entry)
    changed = tmp_path / "provider.json"
    changed.write_text(json.dumps(provider))
    code = gv.main(["check", "--provider-list", str(changed)])
    assert code == gv.EXIT_CHANGED
    results = gv.compare_with_provider(real_manifest(), provider)
    row = next(r for r in results if r["layer"] == "PVOUT_LTAy")
    assert row["status"] == "changed" and row["changed"] == expected
    assert "CHANGE DETECTED" in capsys.readouterr().out


def test_check_reports_missing_and_new_provider_files():
    provider = [
        e for e in json.loads(PROVIDER_SNAPSHOT.read_text()) if e["name"] != ARCHIVE
    ]
    provider.append(
        {
            "name": "World_NEW_GISdata_GlobalSolarAtlas-v3_GEOTIFF.zip",
            "size": 1,
            "lastModified": "2027-01-01T00:00:00Z",
        }
    )
    statuses = {
        r["filename"]: r["status"]
        for r in gv.compare_with_provider(real_manifest(), provider)
    }
    assert statuses[ARCHIVE] == "missing_at_provider"
    assert (
        statuses["World_NEW_GISdata_GlobalSolarAtlas-v3_GEOTIFF.zip"]
        == "new_at_provider"
    )


def test_check_fails_when_the_pipeline_does_not_follow_the_manifest():
    constants = dict(
        gv.pipeline_constants(), GSA_DATASET_VERSION="gsa-v2.2.68-2020-01-01"
    )
    assert any(
        "GSA_DATASET_VERSION" in p
        for p in gv.check_pipeline(real_manifest(), constants)
    )


# ------------------------------------------------- criteria 3 and 5: processed
def test_same_output_twice_is_no_change_and_replaces_nothing(tmp_path):
    release = make_release(tmp_path / "release", "gsa-v2.2.68-2026-05-06", 4.01)
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    for p in release.iterdir():
        (candidate / p.name).write_bytes(p.read_bytes())
    before = folder_hashes(release)
    assert publish(tmp_path, candidate, release, small_manifest()) == gv.EXIT_NO_CHANGE
    assert folder_hashes(release) == before
    assert not (tmp_path / "archive").exists()


def test_new_dataset_version_archives_the_previous_release_first(tmp_path, capsys):
    release = make_release(tmp_path / "release", "gsa-v2.2.68-2026-05-06", 4.01)
    before = folder_hashes(release)
    candidate = make_release(tmp_path / "candidate", "gsa-v2.3.0-2027-01-15", 4.05)
    manifest = small_manifest(file_date="2027-01-15", version="v2.3.0")
    assert publish(tmp_path, candidate, release, manifest) == gv.EXIT_OK
    archived = tmp_path / "archive" / "gsa-v2.2.68-2026-05-06"
    copies = folder_hashes(archived)
    assert all(copies[name] == digest for name, digest in before.items())
    assert f"archived={archived}" in capsys.readouterr().out


def test_same_version_with_different_records_is_refused(tmp_path):
    release = make_release(tmp_path / "release", "gsa-v2.2.68-2026-05-06", 4.01)
    before = folder_hashes(release)
    candidate = make_release(tmp_path / "candidate", "gsa-v2.2.68-2026-05-06", 4.02)
    assert publish(tmp_path, candidate, release, small_manifest()) == gv.EXIT_ERROR
    assert folder_hashes(release) == before
    assert not (tmp_path / "archive").exists()


def test_pipeline_fix_is_allowed_only_explicitly_and_archives_first(tmp_path):
    release = make_release(tmp_path / "release", "gsa-v2.2.68-2026-05-06", 4.01)
    candidate = make_release(tmp_path / "candidate", "gsa-v2.2.68-2026-05-06", 4.02)
    code = publish(tmp_path, candidate, release, small_manifest(), "--allow-reprocess")
    assert code == gv.EXIT_OK
    names = [p.name for p in (tmp_path / "archive").iterdir()]
    assert len(names) == 1 and names[0].startswith("gsa-v2.2.68-2026-05-06__run-")


def test_candidate_from_an_unvalidated_source_archive_is_refused(tmp_path):
    release = make_release(tmp_path / "release", "gsa-v2.2.68-2026-05-06", 4.01)
    candidate = make_release(
        tmp_path / "candidate", "gsa-v2.3.0-2027-01-15", 4.05, sha="c" * 64
    )
    manifest = small_manifest(file_date="2027-01-15", version="v2.3.0")
    assert publish(tmp_path, candidate, release, manifest) == gv.EXIT_ERROR


def test_candidate_whose_version_does_not_follow_the_manifest_is_refused(tmp_path):
    release = make_release(tmp_path / "release", "gsa-v2.2.68-2026-05-06", 4.01)
    candidate = make_release(tmp_path / "candidate", "gsa-v2.3.0-2027-01-15", 4.05)
    assert publish(tmp_path, candidate, release, small_manifest()) == gv.EXIT_ERROR


def test_tampered_candidate_file_is_refused(tmp_path):
    release = make_release(tmp_path / "release", "gsa-v2.2.68-2026-05-06", 4.01)
    candidate = make_release(tmp_path / "candidate", "gsa-v2.3.0-2027-01-15", 4.05)
    (candidate / "gsa_pvout_records.csv").write_text("edited by hand\n")
    manifest = small_manifest(file_date="2027-01-15", version="v2.3.0")
    assert publish(tmp_path, candidate, release, manifest) == gv.EXIT_ERROR


def test_existing_archive_is_never_overwritten(tmp_path):
    release = make_release(tmp_path / "release", "gsa-v2.2.68-2026-05-06", 4.01)
    (tmp_path / "archive" / "gsa-v2.2.68-2026-05-06").mkdir(parents=True)
    candidate = make_release(tmp_path / "candidate", "gsa-v2.3.0-2027-01-15", 4.05)
    manifest = small_manifest(file_date="2027-01-15", version="v2.3.0")
    assert publish(tmp_path, candidate, release, manifest) == gv.EXIT_ERROR


def test_first_release_needs_no_archive(tmp_path):
    candidate = make_release(tmp_path / "candidate", "gsa-v2.2.68-2026-05-06", 4.01)
    assert (
        publish(tmp_path, candidate, tmp_path / "empty", small_manifest()) == gv.EXIT_OK
    )


# ---------------------------------------------------------------- criterion 6
def test_trace_follows_a_record_back_to_the_provider_release(tmp_path):
    release = make_release(tmp_path / "release", "gsa-v2.2.68-2026-05-06", 4.01)
    steps = gv.trace("gsa:PVOUT:fairfax-va-gmu", release, small_manifest())
    assert all(ok for _, _, ok in steps)
    labels = [s[0] for s in steps]
    assert labels[0] == "record" and labels[-1] == "provider release"


def test_trace_fails_when_the_records_file_was_changed(tmp_path):
    release = make_release(tmp_path / "release", "gsa-v2.2.68-2026-05-06", 4.01)
    payload = json.loads((release / gv.RECORDS_FILE).read_text())
    payload["records"][0]["value"] = 9.99
    (release / gv.RECORDS_FILE).write_text(json.dumps(payload))
    steps = gv.trace("gsa:PVOUT:fairfax-va-gmu", release, small_manifest())
    assert not all(ok for _, _, ok in steps)


def test_trace_fails_for_a_source_that_is_not_the_validated_one(tmp_path):
    release = make_release(tmp_path / "release", "gsa-v2.2.68-2026-05-06", 4.01)
    manifest = small_manifest(sha="d" * 64)
    steps = dict(
        (s[0], s[2]) for s in gv.trace("gsa:PVOUT:fairfax-va-gmu", release, manifest)
    )
    assert steps["source archive sha256"] is False


def test_history_records_each_release_once(tmp_path):
    release = make_release(tmp_path / "release", "gsa-v2.2.68-2026-05-06", 4.01)
    manifest_path = tmp_path / "raw_manifest.json"
    manifest_path.write_text(json.dumps(small_manifest()))
    history = tmp_path / "history.json"
    args = [
        "--manifest",
        str(manifest_path),
        "record",
        "--release",
        str(release),
        "--history",
        str(history),
    ]
    assert gv.main(copy.copy(args)) == gv.EXIT_OK
    assert gv.main(copy.copy(args)) == gv.EXIT_OK
    data = json.loads(history.read_text())
    assert len(data["releases"]) == 1 and data["current"] == "gsa-v2.2.68-2026-05-06"
    assert data["releases"][0]["source_sha256"] == SOURCE_SHA
    assert data["releases"][0]["provider_file_date"] == "2026-05-06"


# ---------------------------------------------------------------- criterion 4
def test_workflow_document_covers_every_stage_and_criterion():
    text = (ROOT / "docs" / "provenance" / "gsa_update_and_versioning.md").read_text(
        encoding="utf-8"
    )
    for stage in (
        "Acquire",
        "Checksum",
        "Structural validation",
        "Preprocessing",
        "Quality validation",
        "Versioned processed artefact",
        "Downstream availability",
    ):
        assert stage in text, stage
    for command in (
        "gsa_versioning check",
        "gsa_versioning trace",
        "release_processed.sh",
    ):
        assert command in text, command
    assert "Exit criteria" in text
