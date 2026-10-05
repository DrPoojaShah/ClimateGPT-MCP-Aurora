"""Tests for the GSA dataset update workflow."""

from datetime import date
from pathlib import Path
import pytest
from src.preprocessing import acquire_gsa as aq
from src.preprocessing import gsa_update_workflow as workflow
from src.preprocessing.gsa_update_workflow import (
    compare_checksum,
    sha256_of,
    should_check,
)
import zipfile
import numpy as np
import rasterio
import json


def test_sha256_of_returns_expected_checksum(tmp_path: Path):
    artifact = tmp_path / "artifact.zip"
    artifact.write_bytes(b"gsa-test-data")

    import hashlib

    expected = hashlib.sha256(b"gsa-test-data").hexdigest()

    assert sha256_of(artifact) == expected


def test_same_checksum_is_unchanged(tmp_path: Path):
    artifact = tmp_path / "artifact.zip"
    artifact.write_bytes(b"same-gsa-data")

    current_sha256 = sha256_of(artifact)

    assert compare_checksum(artifact, current_sha256) == "unchanged"


def test_different_checksum_is_changed(tmp_path: Path):
    candidate = tmp_path / "candidate.zip"
    candidate.write_bytes(b"new-gsa-data")

    current_sha256 = "0" * 64

    assert compare_checksum(candidate, current_sha256) == "changed"


def test_first_check_of_monitoring_year():
    assert should_check(
        today=date(2027, 1, 1),
        last_checked=None,
        monitoring_year=2027,
    )


def test_check_is_not_due_before_15_days():
    assert not should_check(
        today=date(2027, 1, 10),
        last_checked=date(2027, 1, 1),
        monitoring_year=2027,
    )


def test_check_is_due_after_15_days():
    assert should_check(
        today=date(2027, 1, 16),
        last_checked=date(2027, 1, 1),
        monitoring_year=2027,
    )


def test_completed_monitoring_year_does_not_check_again():
    assert not should_check(
        today=date(2027, 8, 1),
        last_checked=date(2027, 7, 15),
        monitoring_year=2027,
        monitoring_completed=True,
    )


def test_next_year_starts_new_monitoring_cycle():
    assert should_check(
        today=date(2028, 1, 1),
        last_checked=date(2027, 12, 15),
        monitoring_year=2027,
        monitoring_completed=True,
    )


def test_provider_layer_metadata_matches_filename():
    layer = {"filename": "example.zip"}

    provider_manifest = [
        {
            "name": "example.zip",
            "size": 1234,
            "lastModified": "2027-01-15T10:00:00Z",
        }
    ]

    result = workflow.provider_layer_metadata(
        layer,
        provider_manifest,
    )

    assert result["name"] == "example.zip"
    assert result["size"] == 1234
    assert result["lastModified"] == "2027-01-15T10:00:00Z"


def test_provider_layer_metadata_missing_file():
    layer = {"filename": "missing.zip"}

    provider_manifest = [
        {
            "name": "other.zip",
            "size": 1234,
        }
    ]

    try:
        workflow.provider_layer_metadata(
            layer,
            provider_manifest,
        )
    except ValueError as exc:
        assert "missing.zip" in str(exc)
    else:
        raise AssertionError("Missing provider layer should raise ValueError")


def test_detect_updates_returns_empty_when_metadata_matches(monkeypatch):
    provider_manifest = [
        {
            "name": "example.zip",
            "size": 1234,
            "lastModified": "2027-01-15T10:00:00Z",
        }
    ]

    validated_manifest = {
        "layers": {
            "example": {
                "provider_file_date": "2027-01-15",
                "bytes": 1234,
            }
        }
    }

    monkeypatch.setattr(
        aq,
        "LAYERS",
        [{"id": "example", "filename": "example.zip"}],
    )

    assert (
        workflow.detect_updates(
            provider_manifest,
            validated_manifest,
        )
        == []
    )


def test_detect_updates_identifies_changed_metadata(monkeypatch):
    provider_manifest = [
        {
            "name": "example.zip",
            "size": 5678,
            "lastModified": "2027-04-15T10:00:00Z",
        }
    ]

    validated_manifest = {
        "layers": {
            "example": {
                "provider_file_date": "2027-01-15",
                "bytes": 1234,
            }
        }
    }

    monkeypatch.setattr(
        aq,
        "LAYERS",
        [{"id": "example", "filename": "example.zip"}],
    )

    changes = workflow.detect_updates(
        provider_manifest,
        validated_manifest,
    )

    assert len(changes) == 1
    assert changes[0]["layer_id"] == "example"
    assert changes[0]["previous_size"] == 1234
    assert changes[0]["provider_size"] == 5678


def test_valid_candidate_is_promoted(tmp_path: Path):
    current = tmp_path / "current.zip"
    candidate = tmp_path / "candidate.zip"

    current.write_bytes(b"old-gsa-data")
    candidate.write_bytes(b"new-gsa-data")

    def validator(path: Path) -> bool:
        return path.read_bytes() == b"new-gsa-data"

    result = workflow.promote_candidate(
        candidate,
        current,
        validator,
    )

    assert result is True
    assert current.read_bytes() == b"new-gsa-data"
    assert not candidate.exists()


def test_invalid_candidate_does_not_replace_current(tmp_path: Path):
    current = tmp_path / "current.zip"
    candidate = tmp_path / "candidate.zip"

    current.write_bytes(b"validated-gsa-data")
    candidate.write_bytes(b"invalid-gsa-data")

    def validator(path: Path) -> bool:
        return False

    result = workflow.promote_candidate(
        candidate,
        current,
        validator,
    )

    assert result is False
    assert current.read_bytes() == b"validated-gsa-data"
    assert candidate.exists()


def test_build_update_status_for_unchanged_layer():
    status = workflow.build_update_status(
        monitoring_year=2027,
        source_version="v2.2.68",
        provider_file_date="2026-05-06",
        layer_id="PVOUT_LTAy",
        previous_sha256="abc123",
        candidate_sha256=None,
        change_status="unchanged",
        validation_status="not_run",
        publication_status="current_retained",
        retrieved_at="2027-05-15T12:30:00+00:00",
    )

    assert status["monitoring_year"] == 2027
    assert status["source"]["version"] == "v2.2.68"
    assert status["source"]["provider_file_date"] == "2026-05-06"
    assert status["layer_id"] == "PVOUT_LTAy"
    assert status["previous_sha256"] == "abc123"
    assert status["candidate_sha256"] is None
    assert status["change_status"] == "unchanged"
    assert status["validation_status"] == "not_run"
    assert status["publication_status"] == "current_retained"
    assert status["checked_at"]
    assert status["retrieved_at"] == "2027-05-15T12:30:00+00:00"


def test_build_update_status_for_failed_candidate():
    status = workflow.build_update_status(
        monitoring_year=2027,
        source_version="v2.2.69",
        provider_file_date="2027-04-15",
        layer_id="PVOUT_LTAy",
        previous_sha256="old-sha",
        candidate_sha256="new-sha",
        change_status="changed",
        validation_status="failed",
        publication_status="current_retained",
    )

    assert status["change_status"] == "changed"
    assert status["validation_status"] == "failed"
    assert status["publication_status"] == "current_retained"
    assert status["previous_sha256"] == "old-sha"
    assert status["candidate_sha256"] == "new-sha"


def test_build_update_status_for_promoted_candidate():
    status = workflow.build_update_status(
        monitoring_year=2027,
        source_version="v2.2.69",
        provider_file_date="2027-04-15",
        layer_id="PVOUT_LTAy",
        previous_sha256="old-sha",
        candidate_sha256="new-sha",
        change_status="changed",
        validation_status="passed",
        publication_status="promoted",
    )

    assert status["validation_status"] == "passed"
    assert status["publication_status"] == "promoted"


def test_save_and_load_update_status(tmp_path: Path):
    status = workflow.build_update_status(
        monitoring_year=2027,
        source_version="v2.2.68",
        provider_file_date="2026-05-06",
        layer_id="PVOUT_LTAy",
        previous_sha256="old-sha",
        candidate_sha256=None,
        change_status="unchanged",
        validation_status="not_run",
        publication_status="current_retained",
    )

    path = tmp_path / "gsa_update_status.json"

    workflow.save_update_status(status, path)
    loaded = workflow.load_update_status(path)

    assert loaded == status
    assert path.exists()


def test_save_status_history_is_append_only(tmp_path: Path):
    status_path = tmp_path / "status" / "PVOUT_LTAy.json"

    first_status = {"action": "first"}
    second_status = {"action": "second"}

    first_history = workflow.save_status_history(
        first_status,
        status_path,
    )
    second_history = workflow.save_status_history(
        second_status,
        status_path,
    )

    history_files = sorted((tmp_path / "status" / "history").glob("PVOUT_LTAy-*.json"))

    assert first_history.exists()
    assert second_history.exists()
    assert first_history != second_history
    assert len(history_files) == 2

    assert json.loads(first_history.read_text(encoding="utf-8")) == first_status
    assert json.loads(second_history.read_text(encoding="utf-8")) == second_status


def test_validate_candidate_archive_accepts_valid_zip(tmp_path: Path):
    candidate = tmp_path / "candidate.zip"

    with zipfile.ZipFile(candidate, "w") as archive:
        archive.writestr("PVOUT.tif", b"test-raster")

    assert workflow.validate_candidate_archive(candidate) is True


def test_validate_candidate_archive_rejects_non_zip(tmp_path: Path):
    candidate = tmp_path / "candidate.zip"
    candidate.write_bytes(b"not a zip file")

    assert workflow.validate_candidate_archive(candidate) is False


def test_validate_candidate_archive_rejects_zip_without_geotiff(
    tmp_path: Path,
):
    candidate = tmp_path / "candidate.zip"

    with zipfile.ZipFile(candidate, "w") as archive:
        archive.writestr("metadata.xml", "<metadata />")

    assert workflow.validate_candidate_archive(candidate) is False


def test_validate_expected_raster_accepts_expected_layer(tmp_path: Path):
    candidate = tmp_path / "candidate.zip"

    with zipfile.ZipFile(candidate, "w") as archive:
        archive.writestr(
            "World_PVOUT/PVOUT.tif",
            b"test-raster",
        )

    assert workflow.validate_expected_raster(
        candidate,
        "PVOUT.tif",
    )


def test_validate_expected_raster_rejects_wrong_layer(tmp_path: Path):
    candidate = tmp_path / "candidate.zip"

    with zipfile.ZipFile(candidate, "w") as archive:
        archive.writestr(
            "World_GHI/GHI.tif",
            b"test-raster",
        )

    assert not workflow.validate_expected_raster(
        candidate,
        "PVOUT.tif",
    )


def test_validate_raster_accepts_valid_geotiff(tmp_path: Path):
    raster_path = tmp_path / "PVOUT.tif"

    with rasterio.open(
        raster_path,
        "w",
        driver="GTiff",
        height=2,
        width=2,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=rasterio.transform.from_origin(
            -77.5,
            39.0,
            0.01,
            0.01,
        ),
    ) as dataset:
        dataset.write(
            np.array(
                [[100.0, 110.0], [120.0, 130.0]],
                dtype="float32",
            ),
            1,
        )

    assert workflow.validate_raster(raster_path) is True


def test_validate_raster_rejects_invalid_file(tmp_path: Path):
    raster_path = tmp_path / "invalid.tif"
    raster_path.write_bytes(b"not-a-real-raster")

    assert workflow.validate_raster(raster_path) is False


def test_stage_candidate_archive_extracts_files(tmp_path: Path):
    candidate = tmp_path / "candidate.zip"
    staging = tmp_path / "staging"

    with zipfile.ZipFile(candidate, "w") as archive:
        archive.writestr(
            "World_PVOUT/PVOUT.tif",
            b"test-raster",
        )
        archive.writestr(
            "World_PVOUT/PVOUT.tif.xml",
            "<metadata />",
        )

    result = workflow.stage_candidate_archive(
        candidate,
        staging,
    )

    assert result == staging
    assert (staging / "World_PVOUT" / "PVOUT.tif").exists()
    assert (staging / "World_PVOUT" / "PVOUT.tif.xml").exists()


def test_stage_candidate_archive_rejects_parent_traversal(tmp_path: Path):
    candidate = tmp_path / "candidate.zip"
    staging = tmp_path / "staging"

    with zipfile.ZipFile(candidate, "w") as archive:
        archive.writestr("PVOUT.tif", b"test-raster")
        archive.writestr("../evil.tif", b"unsafe")

    try:
        workflow.stage_candidate_archive(candidate, staging)
    except ValueError as exc:
        assert "Unsafe ZIP member path" in str(exc)
    else:
        raise AssertionError("Parent traversal ZIP path should be rejected")


def test_stage_candidate_archive_rejects_absolute_path(tmp_path: Path):
    candidate = tmp_path / "candidate.zip"
    staging = tmp_path / "staging"

    with zipfile.ZipFile(candidate, "w") as archive:
        archive.writestr("PVOUT.tif", b"test-raster")
        archive.writestr("/tmp/evil.tif", b"unsafe")

    try:
        workflow.stage_candidate_archive(candidate, staging)
    except ValueError as exc:
        assert "Unsafe ZIP member path" in str(exc)
    else:
        raise AssertionError("Absolute ZIP path should be rejected")


def test_stage_candidate_archive_rejects_invalid_archive(tmp_path: Path):
    candidate = tmp_path / "invalid.zip"
    staging = tmp_path / "staging"

    candidate.write_bytes(b"not-a-zip")

    try:
        workflow.stage_candidate_archive(
            candidate,
            staging,
        )
    except ValueError as exc:
        assert "structural validation" in str(exc)
    else:
        raise AssertionError("Invalid candidate archive should be rejected")


def test_build_candidate_manifest_updates_only_candidate_layer(
    tmp_path: Path,
):
    candidate = tmp_path / "candidate.zip"
    candidate.write_bytes(b"new-gsa-artifact")

    original = {
        "layers": {
            "PVOUT_LTAy": {
                "bytes": 10,
                "sha256": "old-sha",
                "provider_file_date": "2026-05-06",
                "retrieved": "2026-09-15",
                "retrieved_by": "old-user",
                "title": "PVOUT",
            },
            "GHI": {
                "bytes": 20,
                "sha256": "ghi-sha",
                "provider_file_date": "2026-05-06",
            },
        }
    }

    result = workflow.build_candidate_manifest(
        original,
        "PVOUT_LTAy",
        candidate,
        "2027-05-06",
        "2027-01-15",
        "Task-01A-98",
    )

    assert result["layers"]["PVOUT_LTAy"]["bytes"] == candidate.stat().st_size
    assert result["layers"]["PVOUT_LTAy"]["sha256"] == workflow.sha256_of(candidate)
    assert result["layers"]["PVOUT_LTAy"]["provider_file_date"] == "2027-05-06"
    assert result["layers"]["PVOUT_LTAy"]["retrieved_by"] == "Task-01A-98"

    assert result["layers"]["GHI"] == original["layers"]["GHI"]

    # The validated manifest itself was not modified.
    assert original["layers"]["PVOUT_LTAy"]["sha256"] == "old-sha"


def test_build_candidate_manifest_does_not_change_original(
    tmp_path: Path,
):
    candidate = tmp_path / "candidate.zip"
    candidate.write_bytes(b"candidate")

    original = {
        "layers": {
            "PVOUT_LTAy": {
                "bytes": 10,
                "sha256": "old-sha",
            }
        }
    }

    workflow.build_candidate_manifest(
        original,
        "PVOUT_LTAy",
        candidate,
        "2027-05-06",
        "2027-01-15",
        "Task-01A-98",
    )

    assert original["layers"]["PVOUT_LTAy"]["sha256"] == "old-sha"
    assert original["layers"]["PVOUT_LTAy"]["bytes"] == 10


def test_build_audit_args(tmp_path: Path):
    staging = tmp_path / "candidate"
    output = tmp_path / "audit"
    manifest = tmp_path / "manifest.json"
    places = tmp_path / "places.csv"

    args = workflow.build_audit_args(
        staging,
        output,
        manifest,
        places,
    )

    assert args.raw_dir == staging
    assert args.output == output
    assert args.manifest == manifest
    assert args.places == places
    assert args.parquet_dir is None
    assert args.pilot_extract is None
    assert args.verify_archives is True


def test_run_candidate_audit_returns_true_when_audit_succeeds(
    tmp_path: Path,
    monkeypatch,
):
    staging = tmp_path / "candidate"
    output = tmp_path / "audit"
    manifest = tmp_path / "manifest.json"
    places = tmp_path / "places.csv"
    baseline = tmp_path / "baseline.csv"
    baseline.write_text(
        "place,result,missing_layers\n" "Fairfax,covered,\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(workflow, "BASELINE_COVERAGE_PATH", baseline)

    def fake_run(args):
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "run.json").write_text("{}")
        (args.output / "pilot-coverage.csv").write_text(
            "place,result,missing_layers\n" "Fairfax,covered,\n",
            encoding="utf-8",
        )

    monkeypatch.setattr(workflow.audit, "run", fake_run)

    assert (
        workflow.run_candidate_audit(
            staging,
            output,
            manifest,
            places,
        )
        is True
    )


def test_run_candidate_audit_returns_false_for_partial_exception(
    tmp_path: Path,
    monkeypatch,
):
    staging = tmp_path / "candidate"
    output = tmp_path / "audit"
    manifest = tmp_path / "manifest.json"
    places = tmp_path / "places.csv"

    def fake_run(args):
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "run.json").write_text(
            "{}",
            encoding="utf-8",
        )
        (args.output / "pilot-coverage.csv").write_text(
            "place,result,missing_layers\n" "Fairfax,partial_exception,GHI\n",
            encoding="utf-8",
        )

    monkeypatch.setattr(workflow.audit, "run", fake_run)

    assert (
        workflow.run_candidate_audit(
            staging,
            output,
            manifest,
            places,
        )
        is False
    )


def test_run_candidate_audit_allows_known_baseline_exception(
    tmp_path: Path,
    monkeypatch,
):
    staging = tmp_path / "candidate"
    output = tmp_path / "audit"
    manifest = tmp_path / "manifest.json"
    places = tmp_path / "places.csv"
    baseline = tmp_path / "baseline-coverage.csv"

    missing_layers = (
        "PVOUT;PVOUT_01;PVOUT_02;PVOUT_03;PVOUT_04;PVOUT_05;"
        "PVOUT_06;PVOUT_07;PVOUT_08;PVOUT_09;PVOUT_10;PVOUT_11;"
        "PVOUT_12;GHI;DNI;DIF;GTI;OPTA"
    )

    baseline.write_text(
        "place,result,missing_layers\n"
        f'"Reykjavik, Iceland",partial_exception,{missing_layers}\n',
        encoding="utf-8",
    )

    def fake_run(args):
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "run.json").write_text(
            "{}",
            encoding="utf-8",
        )
        (args.output / "pilot-coverage.csv").write_text(
            "place,result,missing_layers\n"
            f'"Reykjavik, Iceland",partial_exception,{missing_layers}\n',
            encoding="utf-8",
        )

    monkeypatch.setattr(
        workflow,
        "BASELINE_COVERAGE_PATH",
        baseline,
    )
    monkeypatch.setattr(workflow.audit, "run", fake_run)

    assert (
        workflow.run_candidate_audit(
            staging,
            output,
            manifest,
            places,
        )
        is True
    )


def test_run_candidate_audit_rejects_new_missing_layer_for_known_exception(
    tmp_path: Path,
    monkeypatch,
):
    staging = tmp_path / "candidate"
    output = tmp_path / "audit"
    manifest = tmp_path / "manifest.json"
    places = tmp_path / "places.csv"
    baseline = tmp_path / "baseline-coverage.csv"

    baseline.write_text(
        "place,result,missing_layers\n"
        '"Reykjavik, Iceland",partial_exception,PVOUT;GHI\n',
        encoding="utf-8",
    )

    def fake_run(args):
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "run.json").write_text(
            "{}",
            encoding="utf-8",
        )
        (args.output / "pilot-coverage.csv").write_text(
            "place,result,missing_layers\n"
            '"Reykjavik, Iceland",partial_exception,PVOUT;GHI;DNI\n',
            encoding="utf-8",
        )

    monkeypatch.setattr(
        workflow,
        "BASELINE_COVERAGE_PATH",
        baseline,
    )
    monkeypatch.setattr(workflow.audit, "run", fake_run)

    assert (
        workflow.run_candidate_audit(
            staging,
            output,
            manifest,
            places,
        )
        is False
    )


def test_run_candidate_audit_returns_false_when_audit_fails(
    tmp_path: Path,
    monkeypatch,
):
    def fake_run(args):
        raise ValueError("audit failed")

    monkeypatch.setattr(workflow.audit, "run", fake_run)

    assert (
        workflow.run_candidate_audit(
            tmp_path / "candidate",
            tmp_path / "audit",
            tmp_path / "manifest.json",
            tmp_path / "places.csv",
        )
        is False
    )


def test_stage_candidate_release_extracts_multiple_archives(
    tmp_path: Path,
):
    candidate_one = tmp_path / "pvout.zip"
    candidate_two = tmp_path / "ghi.zip"
    staging = tmp_path / "staging"

    with zipfile.ZipFile(candidate_one, "w") as archive:
        archive.writestr("PVOUT/PVOUT.tif", b"pvout")

    with zipfile.ZipFile(candidate_two, "w") as archive:
        archive.writestr("GHI/GHI.tif", b"ghi")

    result = workflow.stage_candidate_release(
        [candidate_one, candidate_two],
        staging,
    )

    assert result == staging
    assert (staging / "PVOUT" / "PVOUT.tif").exists()
    assert (staging / "GHI" / "GHI.tif").exists()


def test_stage_candidate_release_rejects_invalid_archive(
    tmp_path: Path,
):
    candidate = tmp_path / "invalid.zip"
    staging = tmp_path / "staging"

    candidate.write_bytes(b"not-a-zip")

    try:
        workflow.stage_candidate_release(
            [candidate],
            staging,
        )
    except ValueError as exc:
        assert "failed validation" in str(exc)
    else:
        raise AssertionError("Invalid candidate release should be rejected")


def test_stage_candidate_release_requires_archives(tmp_path: Path):
    try:
        workflow.stage_candidate_release(
            [],
            tmp_path / "staging",
        )
    except ValueError as exc:
        assert "No candidate archives" in str(exc)
    else:
        raise AssertionError("Empty candidate release should be rejected")


def test_validate_release_inventory_accepts_complete_inventory(
    tmp_path: Path,
):
    for layer in workflow.audit.LAYERS:
        layer_path = tmp_path / f"{layer}.tif"
        layer_path.write_bytes(b"test")

    assert workflow.validate_release_inventory(tmp_path) is True


def test_validate_release_inventory_rejects_missing_layer(
    tmp_path: Path,
):
    for layer in workflow.audit.LAYERS[:-1]:
        layer_path = tmp_path / f"{layer}.tif"
        layer_path.write_bytes(b"test")

    assert workflow.validate_release_inventory(tmp_path) is False


def test_validate_release_inventory_rejects_extra_layer(
    tmp_path: Path,
):
    for layer in workflow.audit.LAYERS:
        layer_path = tmp_path / f"{layer}.tif"
        layer_path.write_bytes(b"test")

    (tmp_path / "UNEXPECTED.tif").write_bytes(b"test")

    assert workflow.validate_release_inventory(tmp_path) is False


def test_validate_candidate_release_rejects_missing_inventory(
    tmp_path: Path,
):
    for layer in workflow.audit.LAYERS[:-1]:
        (tmp_path / f"{layer}.tif").write_bytes(b"test")

    assert workflow.validate_candidate_release(tmp_path) is False


def test_validate_candidate_release_rejects_unreadable_raster(
    tmp_path: Path,
):
    for layer in workflow.audit.LAYERS:
        (tmp_path / f"{layer}.tif").write_bytes(b"not-a-real-raster")

    assert workflow.validate_candidate_release(tmp_path) is False


def test_validate_candidate_release_accepts_valid_inventory(
    tmp_path: Path,
    monkeypatch,
):
    for layer in workflow.audit.LAYERS:
        (tmp_path / f"{layer}.tif").write_bytes(b"test")

    monkeypatch.setattr(
        workflow,
        "validate_raster",
        lambda path: True,
    )

    assert workflow.validate_candidate_release(tmp_path) is True


def test_validate_and_audit_candidate_rejects_structural_failure(
    tmp_path: Path,
    monkeypatch,
):
    monkeypatch.setattr(
        workflow,
        "validate_candidate_release",
        lambda path: False,
    )

    assert (
        workflow.validate_and_audit_candidate(
            tmp_path / "candidate",
            tmp_path / "audit",
            tmp_path / "manifest.json",
            tmp_path / "places.csv",
        )
        is False
    )


def test_validate_and_audit_candidate_runs_audit_after_structure_passes(
    tmp_path: Path,
    monkeypatch,
):
    monkeypatch.setattr(
        workflow,
        "validate_candidate_release",
        lambda path: True,
    )

    monkeypatch.setattr(
        workflow,
        "run_candidate_audit",
        lambda *args: True,
    )

    assert (
        workflow.validate_and_audit_candidate(
            tmp_path / "candidate",
            tmp_path / "audit",
            tmp_path / "manifest.json",
            tmp_path / "places.csv",
        )
        is True
    )


def test_validate_and_audit_candidate_returns_audit_failure(
    tmp_path: Path,
    monkeypatch,
):
    monkeypatch.setattr(
        workflow,
        "validate_candidate_release",
        lambda path: True,
    )

    monkeypatch.setattr(
        workflow,
        "run_candidate_audit",
        lambda *args: False,
    )

    assert (
        workflow.validate_and_audit_candidate(
            tmp_path / "candidate",
            tmp_path / "audit",
            tmp_path / "manifest.json",
            tmp_path / "places.csv",
        )
        is False
    )


def test_promote_candidate_keeps_current_when_validation_fails(
    tmp_path: Path,
):
    candidate = tmp_path / "candidate.zip"
    current = tmp_path / "current.zip"

    candidate.write_bytes(b"new-data")
    current.write_bytes(b"validated-data")

    result = workflow.promote_candidate(
        candidate,
        current,
        lambda path: False,
    )

    assert result is False
    assert current.read_bytes() == b"validated-data"
    assert candidate.exists()


def test_promote_candidate_replaces_current_when_validation_passes(
    tmp_path: Path,
):
    candidate = tmp_path / "candidate.zip"
    current = tmp_path / "current.zip"

    candidate.write_bytes(b"new-data")
    current.write_bytes(b"validated-data")

    result = workflow.promote_candidate(
        candidate,
        current,
        lambda path: True,
    )

    assert result is True
    assert current.read_bytes() == b"new-data"
    assert not candidate.exists()


def test_check_for_update_returns_not_due():
    result = workflow.check_for_update(
        today=date(2027, 1, 10),
        last_checked=date(2027, 1, 1),
        monitoring_year=2027,
        monitoring_completed=False,
        provider_manifest=[],
        validated_manifest={"layers": {}},
    )

    assert result["action"] == "not_due"


def test_check_for_update_returns_unchanged(monkeypatch):
    monkeypatch.setattr(
        workflow,
        "detect_updates",
        lambda provider, validated: [],
    )

    result = workflow.check_for_update(
        today=date(2027, 1, 16),
        last_checked=date(2027, 1, 1),
        monitoring_year=2027,
        monitoring_completed=False,
        provider_manifest=[],
        validated_manifest={"layers": {}},
    )

    assert result == {
        "action": "unchanged",
        "changes": [],
    }


def test_check_for_update_returns_update_available(monkeypatch):
    changes = [
        {
            "layer_id": "PVOUT_LTAy",
            "filename": "candidate.zip",
        }
    ]

    monkeypatch.setattr(
        workflow,
        "detect_updates",
        lambda provider, validated: changes,
    )

    result = workflow.check_for_update(
        today=date(2027, 1, 16),
        last_checked=date(2027, 1, 1),
        monitoring_year=2027,
        monitoring_completed=False,
        provider_manifest=[],
        validated_manifest={"layers": {}},
    )

    assert result["action"] == "update_available"
    assert result["changes"] == changes


def test_download_candidate_layers_returns_empty_for_no_changes(
    tmp_path: Path,
):
    result = workflow.download_candidate_layers(
        [],
        tmp_path / "candidate",
    )

    assert result == []


def test_download_candidate_layers_downloads_changed_layer(
    tmp_path: Path,
    monkeypatch,
):
    changes = [
        {
            "layer_id": "PVOUT_LTAy",
        }
    ]

    class FakeResponse:
        def raise_for_status(self):
            pass

        def iter_content(self, chunk_size):
            yield b"gsa-data"

    monkeypatch.setattr(
        workflow.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(),
    )

    original_layers = aq.LAYERS
    aq.LAYERS = [
        {
            "id": "PVOUT_LTAy",
            "filename": "PVOUT.zip",
            "url": "https://example.test/PVOUT.zip",
        }
    ]

    try:
        result = workflow.download_candidate_layers(
            changes,
            tmp_path / "candidate",
        )

        assert len(result) == 1
        assert result[0].exists()
        assert result[0].read_bytes() == b"gsa-data"
    finally:
        aq.LAYERS = original_layers


def test_assemble_candidate_release_combines_changed_and_unchanged_layers(
    tmp_path: Path,
    monkeypatch,
):
    current = tmp_path / "current"
    candidate = tmp_path / "candidate"
    current.mkdir()

    changed = tmp_path / "PVOUT.zip"
    changed.write_bytes(b"new-pvout")

    original_layers = aq.LAYERS
    aq.LAYERS = [
        {
            "id": "PVOUT_LTAy",
            "filename": "PVOUT.zip",
        },
        {
            "id": "GHI",
            "filename": "GHI.zip",
        },
    ]

    try:
        (current / "GHI.zip").write_bytes(b"existing-ghi")

        result = workflow.assemble_candidate_release(
            [{"filename": "PVOUT.zip"}],
            [changed],
            current,
            candidate,
        )

        assert len(result) == 2
        assert (candidate / "PVOUT.zip").read_bytes() == b"new-pvout"
        assert (candidate / "GHI.zip").read_bytes() == b"existing-ghi"
    finally:
        aq.LAYERS = original_layers


def test_assemble_candidate_release_rejects_missing_changed_download(
    tmp_path: Path,
):
    original_layers = aq.LAYERS
    aq.LAYERS = [
        {
            "id": "PVOUT_LTAy",
            "filename": "PVOUT.zip",
        }
    ]

    try:
        try:
            workflow.assemble_candidate_release(
                [{"filename": "PVOUT.zip"}],
                [],
                tmp_path / "current",
                tmp_path / "candidate",
            )
        except ValueError as exc:
            assert "was not downloaded" in str(exc)
        else:
            raise AssertionError("Missing changed archive should fail")
    finally:
        aq.LAYERS = original_layers


def test_assemble_candidate_release_rejects_missing_unchanged_layer(
    tmp_path: Path,
):
    original_layers = aq.LAYERS
    aq.LAYERS = [
        {
            "id": "GHI",
            "filename": "GHI.zip",
        }
    ]

    try:
        try:
            workflow.assemble_candidate_release(
                [],
                [],
                tmp_path / "current",
                tmp_path / "candidate",
            )
        except ValueError as exc:
            assert "missing from current dataset" in str(exc)
        else:
            raise AssertionError("Missing current archive should fail")
    finally:
        aq.LAYERS = original_layers


def test_stage_candidate_release_keeps_archive_and_extracts_contents(
    tmp_path: Path,
):
    archive_path = tmp_path / "PVOUT.zip"

    tif_path = tmp_path / "PVOUT.tif"
    tif_path.write_bytes(b"fake-raster-data")

    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.write(tif_path, arcname="PVOUT.tif")

    staging_dir = tmp_path / "staging"

    result = workflow.stage_candidate_release(
        [archive_path],
        staging_dir,
    )

    assert result == staging_dir
    assert (staging_dir / "PVOUT.zip").exists()
    assert (staging_dir / "PVOUT.tif").exists()


def test_build_candidate_release_manifest_updates_multiple_changed_layers(
    tmp_path: Path,
):
    pvout = tmp_path / "PVOUT.zip"
    ghi = tmp_path / "GHI.zip"

    pvout.write_bytes(b"new-pvout")
    ghi.write_bytes(b"new-ghi")

    original = {
        "layers": {
            "PVOUT_LTAy": {
                "bytes": 10,
                "sha256": "old-pvout",
                "provider_file_date": "2026-05-06",
            },
            "GHI": {
                "bytes": 20,
                "sha256": "old-ghi",
                "provider_file_date": "2026-05-06",
            },
            "DNI": {
                "bytes": 30,
                "sha256": "old-dni",
                "provider_file_date": "2026-05-06",
            },
        }
    }

    changes = [
        {
            "layer_id": "PVOUT_LTAy",
            "filename": "PVOUT.zip",
            "provider_file_date": "2027-05-10",
        },
        {
            "layer_id": "GHI",
            "filename": "GHI.zip",
            "provider_file_date": "2027-05-10",
        },
    ]

    result = workflow.build_candidate_release_manifest(
        original,
        changes,
        [pvout, ghi],
        "2027-05-15",
        "Task-01A-98",
    )

    assert result["layers"]["PVOUT_LTAy"]["sha256"] == workflow.sha256_of(pvout)
    assert result["layers"]["GHI"]["sha256"] == workflow.sha256_of(ghi)

    assert result["layers"]["PVOUT_LTAy"]["provider_file_date"] == "2027-05-10"
    assert result["layers"]["GHI"]["provider_file_date"] == "2027-05-10"

    assert result["layers"]["DNI"] == original["layers"]["DNI"]

    # The currently validated manifest must remain untouched.
    assert original["layers"]["PVOUT_LTAy"]["sha256"] == "old-pvout"
    assert original["layers"]["GHI"]["sha256"] == "old-ghi"


def test_build_candidate_release_manifest_rejects_missing_changed_archive(
    tmp_path: Path,
):
    original = {
        "layers": {
            "PVOUT_LTAy": {
                "bytes": 10,
                "sha256": "old-pvout",
            }
        }
    }

    changes = [
        {
            "layer_id": "PVOUT_LTAy",
            "filename": "PVOUT.zip",
            "provider_file_date": "2027-05-10",
        }
    ]

    try:
        workflow.build_candidate_release_manifest(
            original,
            changes,
            [],
            "2027-05-15",
            "Task-01A-98",
        )
    except ValueError as exc:
        assert "Candidate archive missing" in str(exc)
    else:
        raise AssertionError("Missing changed archive should fail")


def test_save_candidate_manifest(tmp_path: Path):
    manifest = {
        "layers": {
            "PVOUT_LTAy": {
                "sha256": "candidate-sha",
                "bytes": 123,
            }
        }
    }

    path = tmp_path / "candidate_manifest.json"

    result = workflow.save_candidate_manifest(
        manifest,
        path,
    )

    assert result == path
    assert path.exists()

    saved = json.loads(path.read_text(encoding="utf-8"))

    assert saved == manifest


def test_promote_candidate_release_does_nothing_when_validation_fails(
    tmp_path: Path,
):
    current_raw = tmp_path / "current"
    current_raw.mkdir()

    current_archive = current_raw / "PVOUT.zip"
    current_archive.write_bytes(b"validated-data")

    current_manifest = tmp_path / "gsa_manifest.json"
    current_manifest.write_text(
        '{"status": "validated"}',
        encoding="utf-8",
    )

    candidate_archive = tmp_path / "candidate" / "PVOUT.zip"
    candidate_archive.parent.mkdir()
    candidate_archive.write_bytes(b"new-data")

    candidate_manifest = tmp_path / "candidate_manifest.json"
    candidate_manifest.write_text(
        '{"status": "candidate"}',
        encoding="utf-8",
    )

    result = workflow.promote_candidate_release(
        [candidate_archive],
        candidate_manifest,
        current_raw,
        current_manifest,
        validation_passed=False,
    )

    assert result is False

    assert current_archive.read_bytes() == b"validated-data"

    assert current_manifest.read_text(encoding="utf-8") == '{"status": "validated"}'


def test_promote_candidate_release_promotes_validated_release(
    tmp_path: Path,
):
    current_raw = tmp_path / "current"
    current_raw.mkdir()

    current_archive = current_raw / "PVOUT.zip"
    current_archive.write_bytes(b"old-data")

    current_manifest = tmp_path / "gsa_manifest.json"
    current_manifest.write_text(
        '{"status": "old"}',
        encoding="utf-8",
    )

    candidate_dir = tmp_path / "candidate"
    candidate_dir.mkdir()

    candidate_archive = candidate_dir / "PVOUT.zip"
    candidate_archive.write_bytes(b"new-data")

    candidate_manifest = tmp_path / "candidate_manifest.json"
    candidate_manifest.write_text(
        '{"status": "new"}',
        encoding="utf-8",
    )

    result = workflow.promote_candidate_release(
        [candidate_archive],
        candidate_manifest,
        current_raw,
        current_manifest,
        validation_passed=True,
    )

    assert result is True
    assert current_archive.read_bytes() == b"new-data"

    assert current_manifest.read_text(encoding="utf-8") == '{"status": "new"}'


def test_promote_candidate_release_rolls_back_on_copy_failure(
    tmp_path: Path,
    monkeypatch,
):
    current_raw = tmp_path / "current"
    current_raw.mkdir()

    current_pvout = current_raw / "PVOUT.zip"
    current_ghi = current_raw / "GHI.zip"

    current_pvout.write_bytes(b"old-pvout")
    current_ghi.write_bytes(b"old-ghi")

    current_manifest = tmp_path / "gsa_manifest.json"
    current_manifest.write_text(
        '{"status": "validated"}',
        encoding="utf-8",
    )

    candidate_dir = tmp_path / "candidate"
    candidate_dir.mkdir()

    candidate_pvout = candidate_dir / "PVOUT.zip"
    candidate_ghi = candidate_dir / "GHI.zip"

    candidate_pvout.write_bytes(b"new-pvout")
    candidate_ghi.write_bytes(b"new-ghi")

    candidate_manifest = tmp_path / "candidate_manifest.json"
    candidate_manifest.write_text(
        '{"status": "candidate"}',
        encoding="utf-8",
    )

    real_copy2 = workflow.shutil.copy2
    failed_once = False

    def failing_copy2(src, dst, *args, **kwargs):
        nonlocal failed_once

        if Path(src) == candidate_ghi and not failed_once:
            failed_once = True
            raise OSError("simulated promotion failure")

        return real_copy2(src, dst, *args, **kwargs)

    monkeypatch.setattr(
        workflow.shutil,
        "copy2",
        failing_copy2,
    )

    with pytest.raises(OSError, match="simulated promotion failure"):
        workflow.promote_candidate_release(
            [candidate_pvout, candidate_ghi],
            candidate_manifest,
            current_raw,
            current_manifest,
            validation_passed=True,
        )
    assert current_pvout.read_bytes() == b"old-pvout"
    assert current_ghi.read_bytes() == b"old-ghi"

    assert current_manifest.read_text(encoding="utf-8") == '{"status": "validated"}'


def test_promote_candidate_release_removes_new_layer_on_rollback(
    tmp_path: Path,
    monkeypatch,
):
    current_raw = tmp_path / "current"
    current_raw.mkdir()

    current_pvout = current_raw / "PVOUT.zip"
    current_pvout.write_bytes(b"old-pvout")

    current_manifest = tmp_path / "gsa_manifest.json"
    current_manifest.write_text(
        '{"status": "validated"}',
        encoding="utf-8",
    )

    candidate_dir = tmp_path / "candidate"
    candidate_dir.mkdir()

    candidate_pvout = candidate_dir / "PVOUT.zip"
    candidate_new_layer = candidate_dir / "NEW_LAYER.zip"

    candidate_pvout.write_bytes(b"new-pvout")
    candidate_new_layer.write_bytes(b"new-layer")

    candidate_manifest = tmp_path / "candidate_manifest.json"
    candidate_manifest.write_text(
        '{"status": "candidate"}',
        encoding="utf-8",
    )

    real_copy2 = workflow.shutil.copy2

    def failing_copy2(src, dst, *args, **kwargs):
        if Path(src) == candidate_manifest:
            raise RuntimeError("simulated manifest failure")

        return real_copy2(src, dst, *args, **kwargs)

    monkeypatch.setattr(
        workflow.shutil,
        "copy2",
        failing_copy2,
    )

    with pytest.raises(RuntimeError, match="simulated manifest failure"):
        workflow.promote_candidate_release(
            [candidate_pvout, candidate_new_layer],
            candidate_manifest,
            current_raw,
            current_manifest,
            validation_passed=True,
        )

    assert current_pvout.read_bytes() == b"old-pvout"
    assert not (current_raw / "NEW_LAYER.zip").exists()
    assert current_manifest.read_text(encoding="utf-8") == '{"status": "validated"}'


def test_run_update_workflow_stops_when_not_due(tmp_path: Path):
    result = workflow.run_update_workflow(
        today=date(2026, 1, 10),
        last_checked=date(2026, 1, 5),
        monitoring_year=2026,
        monitoring_completed=False,
        provider_manifest=[],
        validated_manifest={},
        current_raw_dir=tmp_path / "current",
        current_manifest_path=tmp_path / "manifest.json",
        work_dir=tmp_path / "work",
        places_path=tmp_path / "places.csv",
        retrieved_by="test",
    )

    assert result == {
        "action": "not_due",
        "published": False,
        "acknowledged_provider_metadata": {},
        "monitoring_completed": False,
    }


def test_run_update_workflow_stops_when_unchanged(
    tmp_path: Path,
    monkeypatch,
):
    monkeypatch.setattr(
        workflow,
        "detect_updates",
        lambda provider_manifest, validated_manifest: [],
    )

    result = workflow.run_update_workflow(
        today=date(2026, 1, 20),
        last_checked=date(2026, 1, 5),
        monitoring_year=2026,
        monitoring_completed=False,
        provider_manifest=[],
        validated_manifest={},
        current_raw_dir=tmp_path / "current",
        current_manifest_path=tmp_path / "manifest.json",
        work_dir=tmp_path / "work",
        places_path=tmp_path / "places.csv",
        retrieved_by="test",
    )

    assert result == {
        "action": "unchanged",
        "published": False,
        "acknowledged_provider_metadata": {},
        "monitoring_completed": False,
    }

    run_status_path = tmp_path / "work/status/run.json"
    assert run_status_path.exists()

    run_status = json.loads(run_status_path.read_text(encoding="utf-8"))
    assert run_status["action"] == "unchanged"
    assert run_status["retrieved_at"] is None
    assert run_status["validation_status"] == "not_run"
    assert run_status["publication_status"] == "current_retained"


def test_run_update_workflow_does_not_publish_when_validation_fails(
    tmp_path: Path,
    monkeypatch,
):
    changes = [
        {
            "layer_id": "PVOUT_LTAy",
            "filename": "PVOUT.zip",
            "provider_file_date": "2027-05-01",
            "provider_size": len(b"same-content"),
        }
    ]

    candidate_archive = tmp_path / "candidate" / "PVOUT.zip"
    candidate_archive.parent.mkdir(parents=True, exist_ok=True)
    candidate_archive.write_bytes(b"candidate-content")

    monkeypatch.setattr(
        workflow,
        "check_for_update",
        lambda **kwargs: {
            "action": "update_available",
            "changes": changes,
        },
    )

    monkeypatch.setattr(
        workflow,
        "download_candidate_layers",
        lambda changes, candidate_dir: [candidate_archive],
    )

    monkeypatch.setattr(
        workflow,
        "assemble_candidate_release",
        lambda changes, downloaded, current, candidate: [candidate_archive],
    )

    monkeypatch.setattr(
        workflow,
        "build_candidate_release_manifest",
        lambda *args, **kwargs: {"layers": {}},
    )

    monkeypatch.setattr(
        workflow,
        "save_candidate_manifest",
        lambda manifest, path: path,
    )

    monkeypatch.setattr(
        workflow,
        "stage_candidate_release",
        lambda archives, staging_dir: staging_dir,
    )

    monkeypatch.setattr(
        workflow,
        "validate_and_audit_candidate",
        lambda *args, **kwargs: False,
    )

    promoted = False

    def fake_promote(*args, **kwargs):
        nonlocal promoted
        promoted = True
        return True

    monkeypatch.setattr(
        workflow,
        "promote_candidate_release",
        fake_promote,
    )

    result = workflow.run_update_workflow(
        today=date(2027, 5, 15),
        last_checked=date(2027, 4, 30),
        monitoring_year=2027,
        monitoring_completed=False,
        provider_manifest=[],
        validated_manifest={"layers": {}},
        current_raw_dir=tmp_path / "current",
        current_manifest_path=tmp_path / "manifest.json",
        work_dir=tmp_path / "work",
        places_path=tmp_path / "places.csv",
        retrieved_by="test",
    )

    assert result["action"] == "validation_failed"
    assert result["published"] is False
    assert result["monitoring_completed"] is False
    assert promoted is False


def test_run_update_workflow_publishes_valid_candidate(
    tmp_path: Path,
    monkeypatch,
):
    changes = [
        {
            "layer_id": "PVOUT_LTAy",
            "filename": "PVOUT.zip",
            "provider_file_date": "2027-05-01",
        }
    ]

    candidate_archive = tmp_path / "candidate" / "PVOUT.zip"
    candidate_archive.parent.mkdir(parents=True, exist_ok=True)
    candidate_archive.write_bytes(b"candidate-content")
    monkeypatch.setattr(
        workflow,
        "check_for_update",
        lambda **kwargs: {
            "action": "update_available",
            "changes": changes,
        },
    )

    monkeypatch.setattr(
        workflow,
        "download_candidate_layers",
        lambda changes, candidate_dir: [candidate_archive],
    )

    monkeypatch.setattr(
        workflow,
        "assemble_candidate_release",
        lambda changes, downloaded, current, candidate: [candidate_archive],
    )

    monkeypatch.setattr(
        workflow,
        "build_candidate_release_manifest",
        lambda *args, **kwargs: {"layers": {}},
    )

    monkeypatch.setattr(
        workflow,
        "save_candidate_manifest",
        lambda manifest, path: path,
    )

    monkeypatch.setattr(
        workflow,
        "stage_candidate_release",
        lambda archives, staging_dir: staging_dir,
    )

    monkeypatch.setattr(
        workflow,
        "validate_and_audit_candidate",
        lambda *args, **kwargs: True,
    )

    monkeypatch.setattr(
        workflow,
        "promote_candidate_release",
        lambda *args, **kwargs: True,
    )

    result = workflow.run_update_workflow(
        today=date(2027, 5, 15),
        last_checked=date(2027, 4, 30),
        monitoring_year=2027,
        monitoring_completed=False,
        provider_manifest=[],
        validated_manifest={"layers": {}},
        current_raw_dir=tmp_path / "current",
        current_manifest_path=tmp_path / "manifest.json",
        work_dir=tmp_path / "work",
        places_path=tmp_path / "places.csv",
        retrieved_by="test",
    )

    assert result["action"] == "published"
    assert result["published"] is True
    assert result["monitoring_completed"] is True
    assert result["changes"] == changes


def test_run_update_workflow_reports_publication_failure(
    tmp_path: Path,
    monkeypatch,
):
    changes = [
        {
            "layer_id": "PVOUT_LTAy",
            "filename": "PVOUT.zip",
            "provider_file_date": "2027-05-01",
        }
    ]

    candidate_archive = tmp_path / "candidate" / "PVOUT.zip"
    candidate_archive.parent.mkdir(parents=True, exist_ok=True)
    candidate_archive.write_bytes(b"candidate-content")
    monkeypatch.setattr(
        workflow,
        "check_for_update",
        lambda **kwargs: {
            "action": "update_available",
            "changes": changes,
        },
    )

    monkeypatch.setattr(
        workflow,
        "download_candidate_layers",
        lambda changes, candidate_dir: [candidate_archive],
    )

    monkeypatch.setattr(
        workflow,
        "assemble_candidate_release",
        lambda changes, downloaded, current, candidate: [candidate_archive],
    )

    monkeypatch.setattr(
        workflow,
        "build_candidate_release_manifest",
        lambda *args, **kwargs: {"layers": {}},
    )

    monkeypatch.setattr(
        workflow,
        "save_candidate_manifest",
        lambda manifest, path: path,
    )

    monkeypatch.setattr(
        workflow,
        "stage_candidate_release",
        lambda archives, staging_dir: staging_dir,
    )

    monkeypatch.setattr(
        workflow,
        "validate_and_audit_candidate",
        lambda *args, **kwargs: True,
    )

    monkeypatch.setattr(
        workflow,
        "promote_candidate_release",
        lambda *args, **kwargs: False,
    )

    result = workflow.run_update_workflow(
        today=date(2027, 5, 15),
        last_checked=date(2027, 4, 30),
        monitoring_year=2027,
        monitoring_completed=False,
        provider_manifest=[],
        validated_manifest={"layers": {}},
        current_raw_dir=tmp_path / "current",
        current_manifest_path=tmp_path / "manifest.json",
        work_dir=tmp_path / "work",
        places_path=tmp_path / "places.csv",
        retrieved_by="test",
    )

    assert result["action"] == "publication_failed"
    assert result["published"] is False
    assert result["monitoring_completed"] is False
    assert result["changes"] == changes


def test_run_update_workflow_reports_download_failure(
    tmp_path: Path,
    monkeypatch,
):
    changes = [
        {
            "layer_id": "PVOUT_LTAy",
            "filename": "PVOUT.zip",
            "provider_file_date": "2027-05-01",
        }
    ]

    monkeypatch.setattr(
        workflow,
        "check_for_update",
        lambda **kwargs: {
            "action": "update_available",
            "changes": changes,
        },
    )

    def fail_download(*args, **kwargs):
        raise RuntimeError("simulated download failure")

    monkeypatch.setattr(
        workflow,
        "download_candidate_layers",
        fail_download,
    )

    result = workflow.run_update_workflow(
        today=date(2027, 5, 15),
        last_checked=date(2027, 4, 30),
        monitoring_year=2027,
        monitoring_completed=False,
        provider_manifest=[],
        validated_manifest={
            "provider": {"model_version": "test-version"},
            "layers": {},
        },
        current_raw_dir=tmp_path / "current",
        current_manifest_path=tmp_path / "manifest.json",
        work_dir=tmp_path / "work",
        places_path=tmp_path / "places.csv",
        retrieved_by="test",
    )

    assert result["action"] == "download_failed"
    assert result["published"] is False
    assert result["monitoring_completed"] is False
    assert result["changes"] == changes

    run_status = json.loads(
        (tmp_path / "work/status/run.json").read_text(encoding="utf-8")
    )

    assert run_status["action"] == "download_failed"
    assert run_status["validation_status"] == "not_run"
    assert run_status["publication_status"] == "current_retained"
    assert run_status["retrieved_at"] is not None


def test_run_update_workflow_skips_validation_when_checksum_is_unchanged(
    tmp_path: Path,
    monkeypatch,
):
    changes = [
        {
            "layer_id": "PVOUT_LTAy",
            "filename": "PVOUT.zip",
            "provider_file_date": "2027-05-01",
            "provider_size": len(b"same-content"),
        }
    ]

    candidate_archive = tmp_path / "candidate" / "PVOUT.zip"
    candidate_archive.parent.mkdir(parents=True)
    candidate_archive.write_bytes(b"same-content")

    current_sha256 = sha256_of(candidate_archive)

    monkeypatch.setattr(
        workflow,
        "check_for_update",
        lambda **kwargs: {
            "action": "update_available",
            "changes": changes,
        },
    )

    monkeypatch.setattr(
        workflow,
        "download_candidate_layers",
        lambda changes, candidate_dir: [candidate_archive],
    )

    validation_called = False

    def fake_validate(*args, **kwargs):
        nonlocal validation_called
        validation_called = True
        return True

    monkeypatch.setattr(
        workflow,
        "validate_and_audit_candidate",
        fake_validate,
    )

    result = workflow.run_update_workflow(
        today=date(2027, 5, 15),
        last_checked=date(2027, 4, 30),
        monitoring_year=2027,
        monitoring_completed=False,
        provider_manifest=[],
        validated_manifest={
            "layers": {
                "PVOUT_LTAy": {
                    "sha256": current_sha256,
                }
            }
        },
        current_raw_dir=tmp_path / "current",
        current_manifest_path=tmp_path / "manifest.json",
        work_dir=tmp_path / "work",
        places_path=tmp_path / "places.csv",
        retrieved_by="test",
    )

    assert result["action"] == "unchanged"
    assert result["published"] is False
    assert result["changes"] == []
    assert validation_called is False
    acknowledged = result["acknowledged_provider_metadata"]["PVOUT_LTAy"]

    assert acknowledged["sha256"] == current_sha256
    assert acknowledged["bytes"] == len(b"same-content")
    assert acknowledged["provider_file_date"] == "2027-05-01"
    assert not (tmp_path / "manifest.json").exists()
    run_status = json.loads(
        (tmp_path / "work/status/run.json").read_text(encoding="utf-8")
    )
    assert run_status["action"] == "unchanged"
    assert run_status["retrieved_at"] is not None
    assert run_status["validation_status"] == "not_run"
    assert run_status["publication_status"] == "current_retained"

    layer_status = json.loads(
        (tmp_path / "work/status/PVOUT_LTAy.json").read_text(encoding="utf-8")
    )
    assert layer_status["previous_sha256"] == current_sha256
    assert layer_status["candidate_sha256"] == current_sha256
    assert layer_status["retrieved_at"] == run_status["retrieved_at"]


def test_run_update_workflow_continues_when_checksum_changed(
    tmp_path: Path,
    monkeypatch,
):
    changes = [
        {
            "layer_id": "PVOUT_LTAy",
            "filename": "PVOUT.zip",
            "provider_file_date": "2027-05-01",
        }
    ]

    candidate_archive = tmp_path / "candidate" / "PVOUT.zip"
    candidate_archive.parent.mkdir(parents=True)
    candidate_archive.write_bytes(b"new-content")

    monkeypatch.setattr(
        workflow,
        "check_for_update",
        lambda **kwargs: {
            "action": "update_available",
            "changes": changes,
        },
    )

    monkeypatch.setattr(
        workflow,
        "download_candidate_layers",
        lambda changes, candidate_dir: [candidate_archive],
    )

    monkeypatch.setattr(
        workflow,
        "assemble_candidate_release",
        lambda changes, downloaded, current, candidate: [candidate_archive],
    )

    monkeypatch.setattr(
        workflow,
        "build_candidate_release_manifest",
        lambda *args, **kwargs: {"layers": {}},
    )

    monkeypatch.setattr(
        workflow,
        "save_candidate_manifest",
        lambda manifest, path: path,
    )

    monkeypatch.setattr(
        workflow,
        "stage_candidate_release",
        lambda archives, staging_dir: staging_dir,
    )

    validation_called = False

    def fake_validate(*args, **kwargs):
        nonlocal validation_called
        validation_called = True
        return True

    monkeypatch.setattr(
        workflow,
        "validate_and_audit_candidate",
        fake_validate,
    )

    monkeypatch.setattr(
        workflow,
        "promote_candidate_release",
        lambda *args, **kwargs: True,
    )

    result = workflow.run_update_workflow(
        today=date(2027, 5, 15),
        last_checked=date(2027, 4, 30),
        monitoring_year=2027,
        monitoring_completed=False,
        provider_manifest=[],
        validated_manifest={
            "layers": {
                "PVOUT_LTAy": {
                    "sha256": "0" * 64,
                }
            }
        },
        current_raw_dir=tmp_path / "current",
        current_manifest_path=tmp_path / "manifest.json",
        work_dir=tmp_path / "work",
        places_path=tmp_path / "places.csv",
        retrieved_by="test",
    )

    assert result["action"] == "published"
    assert result["published"] is True
    assert result["changes"] == changes
    assert validation_called is True


def test_mixed_update_persists_unchanged_metadata_when_changed_layer_fails(
    tmp_path: Path,
    monkeypatch,
):
    same_archive = tmp_path / "downloads" / "PVOUT.zip"
    changed_archive = tmp_path / "downloads" / "GHI.zip"
    same_archive.parent.mkdir(parents=True)
    same_archive.write_bytes(b"same-content")
    changed_archive.write_bytes(b"new-ghi-content")

    same_sha = sha256_of(same_archive)

    changes = [
        {
            "layer_id": "PVOUT_LTAy",
            "filename": "PVOUT.zip",
            "provider_file_date": "2027-05-01",
            "provider_size": len(b"same-content"),
        },
        {
            "layer_id": "GHI",
            "filename": "GHI.zip",
            "provider_file_date": "2027-05-01",
        },
    ]

    monkeypatch.setattr(
        workflow,
        "check_for_update",
        lambda **kwargs: {
            "action": "update_available",
            "changes": changes,
        },
    )
    monkeypatch.setattr(
        workflow,
        "download_candidate_layers",
        lambda changes, candidate_dir: [same_archive, changed_archive],
    )
    monkeypatch.setattr(
        workflow,
        "assemble_candidate_release",
        lambda *args, **kwargs: [changed_archive],
    )
    monkeypatch.setattr(
        workflow,
        "stage_candidate_release",
        lambda archives, staging_dir: staging_dir,
    )
    monkeypatch.setattr(
        workflow,
        "validate_and_audit_candidate",
        lambda *args, **kwargs: False,
    )

    current_manifest_path = tmp_path / "manifest.json"

    result = workflow.run_update_workflow(
        today=date(2027, 5, 15),
        last_checked=date(2027, 4, 30),
        monitoring_year=2027,
        monitoring_completed=False,
        provider_manifest=[],
        validated_manifest={
            "provider": {
                "model_version": "test-version",
            },
            "layers": {
                "PVOUT_LTAy": {
                    "sha256": same_sha,
                    "provider_file_date": "2026-05-06",
                },
                "GHI": {
                    "sha256": "0" * 64,
                    "provider_file_date": "2026-05-06",
                },
            },
        },
        current_raw_dir=tmp_path / "current",
        current_manifest_path=current_manifest_path,
        work_dir=tmp_path / "work",
        places_path=tmp_path / "places.csv",
        retrieved_by="test",
    )

    assert result["action"] == "validation_failed"
    assert result["published"] is False

    acknowledged = result["acknowledged_provider_metadata"]

    assert acknowledged["PVOUT_LTAy"] == {
        "provider_file_date": "2027-05-01",
        "bytes": len(b"same-content"),
        "sha256": same_sha,
    }
    assert "GHI" not in acknowledged
    assert not current_manifest_path.exists()


def test_should_check_restarts_in_new_calendar_year():
    assert (
        workflow.should_check(
            today=date(2027, 1, 15),
            last_checked=date(2026, 5, 15),
            monitoring_year=2026,
            monitoring_completed=True,
        )
        is True
    )


def test_main_default_mode_only_detects(monkeypatch, tmp_path):
    """Default CLI mode must detect updates without applying them."""
    monkeypatch.chdir(tmp_path)

    manifest_path = tmp_path / "docs/provenance/gsa_manifest.json"
    manifest_path.parent.mkdir(parents=True)
    manifest_path.write_text(
        json.dumps({"provider": {}, "layers": {}}),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        workflow,
        "fetch_provider_manifest",
        lambda: [],
    )
    monkeypatch.setattr(
        workflow,
        "check_for_update",
        lambda **kwargs: {
            "action": "update_available",
            "changes": [
                {
                    "layer_id": "PVOUT_LTAy",
                    "filename": "pvout.zip",
                }
            ],
        },
    )

    apply_called = False

    def fake_run_update_workflow(**kwargs):
        nonlocal apply_called
        apply_called = True
        return {"action": "published"}

    monkeypatch.setattr(
        workflow,
        "run_update_workflow",
        fake_run_update_workflow,
    )
    monkeypatch.setattr(
        "sys.argv",
        ["gsa_update_workflow.py"],
    )

    result = workflow.main()

    assert result == 0
    assert apply_called is False

    state = json.loads(
        (tmp_path / "data/interim/gsa_update/gsa_update_state.json").read_text(
            encoding="utf-8"
        )
    )
    assert state["last_action"] == "update_available"
    assert state["monitoring_completed"] is False


def test_main_apply_runs_full_workflow(monkeypatch, tmp_path):
    """--apply must invoke the complete validation/publication workflow."""
    monkeypatch.chdir(tmp_path)

    manifest_path = tmp_path / "docs/provenance/gsa_manifest.json"
    manifest_path.parent.mkdir(parents=True)
    manifest_path.write_text(
        json.dumps({"provider": {}, "layers": {}}),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        workflow,
        "fetch_provider_manifest",
        lambda: [],
    )

    captured = {}

    def fake_run_update_workflow(**kwargs):
        captured.update(kwargs)
        return {
            "action": "published",
            "published": True,
            "monitoring_completed": True,
            "changes": [],
        }

    monkeypatch.setattr(
        workflow,
        "run_update_workflow",
        fake_run_update_workflow,
    )
    monkeypatch.setattr(
        "sys.argv",
        ["gsa_update_workflow.py", "--apply"],
    )

    result = workflow.main()

    assert result == 0
    assert captured
    assert captured["current_raw_dir"] == workflow.aq.RAW_DIR
    assert captured["work_dir"] == Path("data/interim/gsa_update")

    state = json.loads(
        (tmp_path / "data/interim/gsa_update/gsa_update_state.json").read_text(
            encoding="utf-8"
        )
    )
    assert state["last_action"] == "published"
    assert state["monitoring_completed"] is True


def test_date_only_bump_acknowledged_on_second_run(tmp_path: Path, monkeypatch):
    archive = tmp_path / "PVOUT.zip"
    archive.write_bytes(b"same-content")
    checksum = sha256_of(archive)
    size = archive.stat().st_size

    monkeypatch.setattr(
        workflow.aq,
        "LAYERS",
        [{"id": "PVOUT_LTAy", "filename": "PVOUT.zip"}],
    )

    validated_manifest = {
        "layers": {
            "PVOUT_LTAy": {
                "provider_file_date": "2026-05-06",
                "bytes": size,
                "sha256": checksum,
            }
        }
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps(validated_manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    original_manifest_bytes = manifest_path.read_bytes()

    provider_manifest = [
        {
            "name": "PVOUT.zip",
            "lastModified": "2027-05-01",
            "size": size,
        }
    ]
    download_calls = []

    def fake_download(changes, candidate_dir):
        download_calls.append(changes)
        return [archive]

    def unexpected_validation(*args, **kwargs):
        raise AssertionError("Unchanged content must skip validation")

    monkeypatch.setattr(workflow, "download_candidate_layers", fake_download)
    monkeypatch.setattr(workflow, "validate_and_audit_candidate", unexpected_validation)

    common = {
        "monitoring_year": 2027,
        "monitoring_completed": False,
        "provider_manifest": provider_manifest,
        "validated_manifest": validated_manifest,
        "current_raw_dir": tmp_path / "current",
        "current_manifest_path": manifest_path,
        "work_dir": tmp_path / "work",
        "places_path": tmp_path / "places.csv",
        "retrieved_by": "test",
    }

    first = workflow.run_update_workflow(
        today=date(2027, 5, 15),
        last_checked=date(2027, 4, 30),
        **common,
    )

    assert first["action"] == "unchanged"
    assert len(download_calls) == 1
    assert manifest_path.read_bytes() == original_manifest_bytes
    assert first["acknowledged_provider_metadata"]["PVOUT_LTAy"] == {
        "provider_file_date": "2027-05-01",
        "bytes": size,
        "sha256": checksum,
    }

    state_path = tmp_path / "state.json"
    workflow.save_update_status(
        {"acknowledged_provider_metadata": first["acknowledged_provider_metadata"]},
        state_path,
    )
    saved_state = workflow.load_update_status(state_path)

    second = workflow.run_update_workflow(
        today=date(2027, 5, 30),
        last_checked=date(2027, 5, 15),
        acknowledged_provider_metadata=saved_state["acknowledged_provider_metadata"],
        **common,
    )

    assert second["action"] == "unchanged"
    assert second["published"] is False
    assert len(download_calls) == 1
    assert manifest_path.read_bytes() == original_manifest_bytes


def test_assembly_failure_records_candidate_failed(tmp_path: Path, monkeypatch):
    current_dir = tmp_path / "current"
    current_dir.mkdir()
    current_archive = current_dir / "PVOUT.zip"
    current_archive.write_bytes(b"old-content")

    candidate_archive = tmp_path / "PVOUT.zip"
    candidate_archive.write_bytes(b"new-content")

    validated_manifest = {
        "layers": {
            "PVOUT_LTAy": {
                "sha256": sha256_of(current_archive),
                "provider_file_date": "2026-05-06",
            }
        }
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps(validated_manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    original_manifest = manifest_path.read_bytes()

    changes = [
        {
            "layer_id": "PVOUT_LTAy",
            "filename": "PVOUT.zip",
            "provider_file_date": "2027-05-01",
            "provider_size": candidate_archive.stat().st_size,
        }
    ]

    monkeypatch.setattr(
        workflow,
        "check_for_update",
        lambda **kwargs: {
            "action": "update_available",
            "changes": changes,
        },
    )
    monkeypatch.setattr(
        workflow,
        "download_candidate_layers",
        lambda changes, candidate_dir: [candidate_archive],
    )

    assembly_called = False

    def fail_assembly(*args, **kwargs):
        nonlocal assembly_called
        assembly_called = True
        raise ValueError("Forced assembly failure")

    def unexpected_publish(*args, **kwargs):
        raise AssertionError("Failed candidate must not be published")

    monkeypatch.setattr(workflow, "assemble_candidate_release", fail_assembly)
    monkeypatch.setattr(workflow, "promote_candidate_release", unexpected_publish)

    result = workflow.run_update_workflow(
        today=date(2027, 5, 15),
        last_checked=date(2027, 4, 30),
        monitoring_year=2027,
        monitoring_completed=False,
        provider_manifest=[],
        validated_manifest=validated_manifest,
        current_raw_dir=current_dir,
        current_manifest_path=manifest_path,
        work_dir=tmp_path / "work",
        places_path=tmp_path / "places.csv",
        retrieved_by="test",
    )

    assert assembly_called
    assert result["action"] == "candidate_failed"
    assert result["published"] is False
    assert result["monitoring_completed"] is False
    assert current_archive.read_bytes() == b"old-content"
    assert manifest_path.read_bytes() == original_manifest

    status = json.loads((tmp_path / "work/status/run.json").read_text(encoding="utf-8"))
    assert status["action"] == "candidate_failed"
    assert status["validation_status"] == "not_run"
    assert status["publication_status"] == "current_retained"
    assert status["retrieved_at"] is not None


def test_candidate_audit_rejects_missing_baseline_place(tmp_path: Path, monkeypatch):
    baseline_path = tmp_path / "baseline.csv"
    baseline_path.write_text(
        "place,result,missing_layers\n" "Richmond,covered,\n" "Melbourne,covered,\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(workflow, "BASELINE_COVERAGE_PATH", baseline_path)

    output_dir = tmp_path / "audit"

    def fake_audit(args):
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "run.json").write_text("{}", encoding="utf-8")
        (output_dir / "pilot-coverage.csv").write_text(
            "place,result,missing_layers\n" "Richmond,covered,\n",
            encoding="utf-8",
        )

    monkeypatch.setattr(workflow.audit, "run", fake_audit)

    assert (
        workflow.run_candidate_audit(
            staging_dir=tmp_path / "staging",
            output_dir=output_dir,
            manifest_path=tmp_path / "manifest.json",
            places_path=tmp_path / "places.csv",
        )
        is False
    )
