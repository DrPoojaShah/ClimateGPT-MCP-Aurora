"""Detect and manage Global Solar Atlas dataset updates.

Task 01A-98:
Define a reproducible workflow for detecting GSA source updates,
validating candidate artifacts, and protecting the current validated
dataset until a candidate passes validation.
"""

from __future__ import annotations
import argparse
import json
import shutil
import hashlib
from pathlib import Path
from typing import Literal
import requests
from datetime import date, datetime, timezone
from src.preprocessing import acquire_gsa as aq
import zipfile
import rasterio
from types import SimpleNamespace
from src.preprocessing import audit_gsa_quality as audit
import csv

ChangeStatus = Literal["unchanged", "changed"]
BASELINE_COVERAGE_PATH = Path("docs/limitations/evidence/pilot-coverage.csv")


def sha256_of(path: Path) -> str:
    """Return the SHA-256 checksum of a file."""
    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)

    return digest.hexdigest()


def compare_checksum(
    candidate_path: Path,
    current_sha256: str,
) -> ChangeStatus:
    """Compare a candidate artifact with the current validated checksum."""
    candidate_sha256 = sha256_of(candidate_path)

    if candidate_sha256 == current_sha256:
        return "unchanged"

    return "changed"


CHECK_INTERVAL_DAYS = 15


def should_check(
    today: date,
    last_checked: date | None,
    monitoring_year: int,
    monitoring_completed: bool = False,
) -> bool:
    """Return whether a GSA update check should run today.

    Monitoring is active during the configured calendar year.
    Checks occur at most once every 15 days. Once an update has been
    successfully validated and published, monitoring is complete for
    that year and resumes in the next calendar year.
    """
    if today.year > monitoring_year:
        return True

    if today.year < monitoring_year:
        return False

    if monitoring_completed:
        return False

    if last_checked is None:
        return True

    return (today - last_checked).days >= CHECK_INTERVAL_DAYS


def fetch_provider_manifest() -> list[dict]:
    """Retrieve the current GSA provider download manifest."""
    response = requests.get(
        aq.PROVIDER["download_manifest"],
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def provider_layer_metadata(
    layer: dict,
    provider_manifest: list[dict],
) -> dict:
    """Return current provider metadata for one configured GSA layer."""
    for record in provider_manifest:
        if record.get("name") == layer["filename"]:
            return record

    raise ValueError(f"Provider manifest does not contain {layer['filename']}")


def detect_updates(
    provider_manifest: list[dict],
    validated_manifest: dict,
    acknowledged_provider_metadata: dict | None = None,
) -> list[dict]:
    """Identify provider metadata not matching the release or acknowledged state."""
    changes = []
    acknowledged_provider_metadata = acknowledged_provider_metadata or {}

    for layer in aq.LAYERS:
        layer_id = layer["id"]
        current = validated_manifest.get("layers", {}).get(layer_id, {})
        provider = provider_layer_metadata(layer, provider_manifest)
        acknowledged = acknowledged_provider_metadata.get(layer_id, {})

        provider_date = provider.get("lastModified", "")[:10]
        provider_size = provider.get("size")

        manifest_match = provider_date == current.get(
            "provider_file_date"
        ) and provider_size == current.get("bytes")
        acknowledged_match = (
            bool(acknowledged)
            and acknowledged.get("sha256") == current.get("sha256")
            and provider_date == acknowledged.get("provider_file_date")
            and provider_size == acknowledged.get("bytes")
        )

        if not (manifest_match or acknowledged_match):
            changes.append(
                {
                    "layer_id": layer_id,
                    "filename": layer["filename"],
                    "previous_provider_file_date": current.get("provider_file_date"),
                    "provider_file_date": provider_date,
                    "previous_size": current.get("bytes"),
                    "provider_size": provider_size,
                }
            )

    return changes


def validate_candidate(
    candidate_path: Path,
    validator,
) -> bool:
    """Validate a candidate GSA artifact using the supplied validator."""
    return bool(validator(candidate_path))


def promote_candidate(
    candidate_path: Path,
    current_path: Path,
    validator,
) -> bool:
    """Promote a candidate only when validation succeeds.

    The current validated artifact is left untouched when validation fails.
    """
    if not validate_candidate(candidate_path, validator):
        return False

    current_path.parent.mkdir(parents=True, exist_ok=True)
    candidate_path.replace(current_path)
    return True


def promote_candidate_release(
    candidate_archives: list[Path],
    candidate_manifest_path: Path,
    current_raw_dir: Path,
    current_manifest_path: Path,
    validation_passed: bool,
) -> bool:
    """Promote a complete validated GSA release with rollback protection."""
    if not validation_passed:
        return False

    if not candidate_archives:
        raise ValueError("No candidate archives supplied")

    if not candidate_manifest_path.exists():
        raise ValueError("Candidate manifest does not exist")

    current_raw_dir.mkdir(parents=True, exist_ok=True)
    current_manifest_path.parent.mkdir(parents=True, exist_ok=True)

    backup_dir = current_raw_dir.parent / f"{current_raw_dir.name}_backup"

    if backup_dir.exists():
        shutil.rmtree(backup_dir)

    backup_dir.mkdir(parents=True)

    manifest_backup = None
    preexisting_archives: set[str] = set()
    manifest_preexisting = current_manifest_path.exists()

    try:
        # Back up current archives and remember which files existed.
        for archive in candidate_archives:
            current_archive = current_raw_dir / archive.name

            if current_archive.exists():
                preexisting_archives.add(archive.name)
                shutil.copy2(
                    current_archive,
                    backup_dir / archive.name,
                )

        # Back up current validated manifest.
        if manifest_preexisting:
            manifest_backup = backup_dir / current_manifest_path.name
            shutil.copy2(
                current_manifest_path,
                manifest_backup,
            )

        # Promote all candidate archives.
        for archive in candidate_archives:
            shutil.copy2(
                archive,
                current_raw_dir / archive.name,
            )

        # Promote candidate manifest last.
        shutil.copy2(
            candidate_manifest_path,
            current_manifest_path,
        )

    except Exception:
        # Restore archives that existed before promotion.
        for archive in candidate_archives:
            current_archive = current_raw_dir / archive.name

            if archive.name in preexisting_archives:
                backup_archive = backup_dir / archive.name
                if backup_archive.exists():
                    shutil.copy2(
                        backup_archive,
                        current_archive,
                    )
            elif current_archive.exists():
                current_archive.unlink()

        # Restore or remove the manifest to its pre-promotion state.
        if manifest_preexisting and manifest_backup is not None:
            shutil.copy2(
                manifest_backup,
                current_manifest_path,
            )
        elif current_manifest_path.exists():
            current_manifest_path.unlink()

        raise

    finally:
        if backup_dir.exists():
            shutil.rmtree(backup_dir)

    return True


def build_update_status(
    *,
    monitoring_year: int,
    source_version: str | None,
    provider_file_date: str | None,
    layer_id: str,
    previous_sha256: str | None,
    candidate_sha256: str | None,
    change_status: ChangeStatus,
    validation_status: str,
    publication_status: str,
    retrieved_at: str | None = None,
) -> dict:
    """Build a reproducible record describing one GSA update check."""
    return {
        "monitoring_year": monitoring_year,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "retrieved_at": retrieved_at,
        "source": {
            "version": source_version,
            "provider_file_date": provider_file_date,
        },
        "layer_id": layer_id,
        "previous_sha256": previous_sha256,
        "candidate_sha256": candidate_sha256,
        "change_status": change_status,
        "validation_status": validation_status,
        "publication_status": publication_status,
    }


def save_update_status(status: dict, path: Path) -> None:
    """Write an update status record as formatted JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(status, indent=2) + "\n",
        encoding="utf-8",
    )


def save_status_history(status: dict, path: Path) -> Path:
    """Write an append-only timestamped audit-status snapshot."""
    history_dir = path.parent / "history"
    history_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    history_path = history_dir / f"{path.stem}-{timestamp}.json"

    history_path.write_text(
        json.dumps(status, indent=2) + "\n",
        encoding="utf-8",
    )

    return history_path


def save_run_status(
    path: Path,
    *,
    monitoring_year: int,
    source_version: str | None,
    action: str,
    validation_status: str,
    publication_status: str,
    retrieved_at: str | None = None,
) -> None:
    """Persist one workflow-run audit record."""
    status = {
        "monitoring_year": monitoring_year,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "retrieved_at": retrieved_at,
        "source": {
            "version": source_version,
        },
        "action": action,
        "validation_status": validation_status,
        "publication_status": publication_status,
    }
    save_update_status(status, path)
    save_status_history(status, path)


def load_update_status(path: Path) -> dict:
    """Load a previously written update status record."""
    return json.loads(path.read_text(encoding="utf-8"))


def validate_candidate_archive(candidate_path: Path) -> bool:
    """Perform basic structural validation of a GSA candidate ZIP."""
    if not candidate_path.exists():
        return False

    if not zipfile.is_zipfile(candidate_path):
        return False

    try:
        with zipfile.ZipFile(candidate_path) as archive:
            members = archive.namelist()

            if not members:
                return False

            geotiffs = [
                name for name in members if name.lower().endswith((".tif", ".tiff"))
            ]

            if not geotiffs:
                return False

            bad_files = archive.testzip()
            if bad_files is not None:
                return False

    except (OSError, zipfile.BadZipFile):
        return False

    return True


def validate_expected_raster(
    candidate_path: Path,
    expected_raster_name: str,
) -> bool:
    """Check that a candidate ZIP contains the expected raster."""
    if not validate_candidate_archive(candidate_path):
        return False

    with zipfile.ZipFile(candidate_path) as archive:
        members = {Path(name).name.lower() for name in archive.namelist()}

    return expected_raster_name.lower() in members


def validate_raster(
    raster_path: Path,
) -> bool:
    """Validate that a candidate GeoTIFF is readable and structurally valid."""
    if not raster_path.exists():
        return False

    try:
        with rasterio.open(raster_path) as dataset:
            if dataset.count < 1:
                return False

            if dataset.width < 1 or dataset.height < 1:
                return False

            if dataset.crs is None:
                return False

            dataset.read(1, masked=True)

    except (OSError, rasterio.errors.RasterioIOError):
        return False

    return True


def safe_extract_zip(
    archive: zipfile.ZipFile,
    destination: Path,
) -> None:
    """Extract a ZIP archive after rejecting unsafe member paths."""
    destination = destination.resolve()

    for member in archive.infolist():
        member_path = Path(member.filename)

        if member_path.is_absolute() or ".." in member_path.parts:
            raise ValueError(f"Unsafe ZIP member path: {member.filename}")

        target = (destination / member_path).resolve()

        if destination != target and destination not in target.parents:
            raise ValueError(f"ZIP member escapes staging directory: {member.filename}")

    archive.extractall(destination)


def stage_candidate_archive(
    candidate_path: Path,
    staging_dir: Path,
) -> Path:
    """Extract a GSA candidate archive into a clean staging directory."""
    if not validate_candidate_archive(candidate_path):
        raise ValueError("Candidate archive failed structural validation")

    staging_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(candidate_path) as archive:
        safe_extract_zip(archive, staging_dir)
    return staging_dir


def build_candidate_manifest(
    validated_manifest: dict,
    layer_id: str,
    candidate_path: Path,
    provider_file_date: str | None,
    retrieved: str,
    retrieved_by: str,
) -> dict:
    """Create an isolated manifest for validating a candidate artifact."""
    manifest = json.loads(json.dumps(validated_manifest))

    layer = manifest["layers"][layer_id]
    layer["bytes"] = candidate_path.stat().st_size
    layer["sha256"] = sha256_of(candidate_path)
    layer["provider_file_date"] = provider_file_date
    layer["retrieved"] = retrieved
    layer["retrieved_by"] = retrieved_by

    return manifest


def build_candidate_release_manifest(
    validated_manifest: dict,
    changes: list[dict],
    candidate_archives: list[Path],
    retrieved: str,
    retrieved_by: str,
) -> dict:
    """Build a candidate manifest containing metadata for all changed layers."""
    manifest = json.loads(json.dumps(validated_manifest))

    archives_by_name = {path.name: path for path in candidate_archives}

    for change in changes:
        layer_id = change["layer_id"]
        filename = change["filename"]

        candidate_path = archives_by_name.get(filename)

        if candidate_path is None:
            raise ValueError(f"Candidate archive missing for changed layer: {filename}")

        manifest = build_candidate_manifest(
            manifest,
            layer_id,
            candidate_path,
            change.get("provider_file_date"),
            retrieved,
            retrieved_by,
        )

    return manifest


def save_candidate_manifest(
    manifest: dict,
    path: Path,
) -> Path:
    """Save an isolated candidate manifest for audit validation."""
    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )

    return path


def build_audit_args(
    staging_dir: Path,
    output_dir: Path,
    manifest_path: Path,
    places_path: Path,
) -> SimpleNamespace:
    """Build arguments for the existing GSA quality audit."""
    return SimpleNamespace(
        raw_dir=staging_dir,
        parquet_dir=None,
        pilot_extract=None,
        places=places_path,
        manifest=manifest_path,
        output=output_dir,
        verify_archives=True,
    )


def run_candidate_audit(
    staging_dir: Path,
    output_dir: Path,
    manifest_path: Path,
    places_path: Path,
) -> bool:
    """Run the GSA quality audit and reject coverage regressions from baseline."""
    args = build_audit_args(
        staging_dir,
        output_dir,
        manifest_path,
        places_path,
    )

    try:
        audit.run(args)
    except (OSError, ValueError):
        return False

    run_path = output_dir / "run.json"
    coverage_path = output_dir / "pilot-coverage.csv"

    if not run_path.exists() or not coverage_path.exists():
        return False

    try:
        json.loads(run_path.read_text(encoding="utf-8"))

        with coverage_path.open(
            "r",
            encoding="utf-8",
            newline="",
        ) as handle:
            rows = list(csv.DictReader(handle))
    except (OSError, json.JSONDecodeError, csv.Error):
        return False

    if not rows:
        return False

    try:
        with BASELINE_COVERAGE_PATH.open(
            "r",
            encoding="utf-8",
            newline="",
        ) as handle:
            baseline_rows = list(csv.DictReader(handle))
    except (OSError, csv.Error):
        return False

    baseline_by_place = {row["place"]: row for row in baseline_rows}

    candidate_places = {row.get("place") for row in rows}
    missing_places = set(baseline_by_place) - candidate_places
    if missing_places:
        return False

    for row in rows:
        place = row.get("place")
        result = row.get("result")

        if result == "covered":
            continue

        baseline = baseline_by_place.get(place)

        if baseline is None:
            return False

        if baseline.get("result") != "partial_exception":
            return False

        baseline_missing = {
            layer for layer in baseline.get("missing_layers", "").split(";") if layer
        }
        candidate_missing = {
            layer for layer in row.get("missing_layers", "").split(";") if layer
        }

        if not candidate_missing.issubset(baseline_missing):
            return False

    return True


def stage_candidate_release(
    candidate_archives: list[Path],
    staging_dir: Path,
) -> Path:
    """Stage complete GSA archives and extract them for validation."""
    if not candidate_archives:
        raise ValueError("No candidate archives supplied")

    if staging_dir.exists():
        shutil.rmtree(staging_dir)

    staging_dir.mkdir(parents=True, exist_ok=True)

    for archive_path in candidate_archives:
        if not validate_candidate_archive(archive_path):
            raise ValueError(
                f"Candidate archive failed validation: {archive_path.name}"
            )

        staged_archive = staging_dir / archive_path.name
        shutil.copy2(archive_path, staged_archive)

        with zipfile.ZipFile(staged_archive) as archive:
            safe_extract_zip(archive, staging_dir)
    return staging_dir


def validate_release_inventory(staging_dir: Path) -> bool:
    """Check that the staged release contains all expected GSA rasters."""
    expected = set(audit.LAYERS)

    found = {path.stem for path in staging_dir.rglob("*.tif")}

    return found == expected


def validate_candidate_release(
    staging_dir: Path,
) -> bool:
    """Run structural checks before the full GSA quality audit."""
    if not validate_release_inventory(staging_dir):
        return False

    for layer in audit.LAYERS:
        raster_path = next(
            staging_dir.rglob(f"{layer}.tif"),
            None,
        )

        if raster_path is None:
            return False

        if not validate_raster(raster_path):
            return False

    return True


def validate_and_audit_candidate(
    staging_dir: Path,
    audit_output_dir: Path,
    manifest_path: Path,
    places_path: Path,
) -> bool:
    """Run structural validation and the existing GSA quality audit."""
    if not validate_candidate_release(staging_dir):
        return False

    return run_candidate_audit(
        staging_dir,
        audit_output_dir,
        manifest_path,
        places_path,
    )


def check_for_update(
    *,
    today: date,
    last_checked: date | None,
    monitoring_year: int,
    monitoring_completed: bool,
    provider_manifest: list[dict],
    validated_manifest: dict,
    acknowledged_provider_metadata: dict | None = None,
) -> dict:
    """Determine the next action for a GSA update check."""
    if not should_check(
        today=today,
        last_checked=last_checked,
        monitoring_year=monitoring_year,
        monitoring_completed=monitoring_completed,
    ):
        return {"action": "not_due"}

    if acknowledged_provider_metadata:
        changes = detect_updates(
            provider_manifest,
            validated_manifest,
            acknowledged_provider_metadata,
        )
    else:
        changes = detect_updates(
            provider_manifest,
            validated_manifest,
        )
    if not changes:
        return {
            "action": "unchanged",
            "changes": [],
        }

    return {
        "action": "update_available",
        "changes": changes,
    }


def download_candidate_layers(
    changes: list[dict],
    candidate_dir: Path,
) -> list[Path]:
    """Download changed GSA layers into an isolated candidate directory."""
    if not changes:
        return []

    candidate_dir.mkdir(parents=True, exist_ok=True)
    downloaded = []

    for change in changes:
        layer_id = change["layer_id"]

        layer = next(
            (item for item in aq.LAYERS if item["id"] == layer_id),
            None,
        )

        if layer is None:
            raise ValueError(f"Unknown GSA layer: {layer_id}")

        target = candidate_dir / layer["filename"]

        response = requests.get(
            layer["url"],
            stream=True,
            timeout=120,
        )
        response.raise_for_status()

        with target.open("wb") as handle:
            for block in response.iter_content(1024 * 1024):
                if block:
                    handle.write(block)

        downloaded.append(target)

    return downloaded


def assemble_candidate_release(
    changes: list[dict],
    downloaded_archives: list[Path],
    current_raw_dir: Path,
    candidate_dir: Path,
) -> list[Path]:
    """Assemble a complete candidate release from changed and unchanged layers."""
    candidate_dir.mkdir(parents=True, exist_ok=True)

    downloaded_by_name = {path.name: path for path in downloaded_archives}

    changed_filenames = {change["filename"] for change in changes}

    result = []

    for layer in aq.LAYERS:
        filename = layer["filename"]

        if filename in changed_filenames:
            source = downloaded_by_name.get(filename)

            if source is None:
                raise ValueError(f"Changed layer was not downloaded: {filename}")
        else:
            source = current_raw_dir / filename

            if not source.exists():
                raise ValueError(
                    f"Unchanged layer is missing from current dataset: {filename}"
                )

        target = candidate_dir / filename

        if source != target:
            shutil.copy2(source, target)

        result.append(target)

    return result


def run_update_workflow(
    *,
    today: date,
    last_checked: date | None,
    monitoring_year: int,
    monitoring_completed: bool,
    provider_manifest: list[dict],
    validated_manifest: dict,
    current_raw_dir: Path,
    current_manifest_path: Path,
    work_dir: Path,
    places_path: Path,
    retrieved_by: str,
    acknowledged_provider_metadata: dict | None = None,
) -> dict:
    """Run the complete GSA candidate update workflow."""
    acknowledged_provider_metadata = dict(acknowledged_provider_metadata or {})

    decision = check_for_update(
        today=today,
        last_checked=last_checked,
        monitoring_year=monitoring_year,
        monitoring_completed=monitoring_completed,
        provider_manifest=provider_manifest,
        validated_manifest=validated_manifest,
        acknowledged_provider_metadata=acknowledged_provider_metadata,
    )

    run_status_path = work_dir / "status" / "run.json"
    source_version = validated_manifest.get("provider", {}).get("model_version")

    if decision["action"] == "not_due":
        save_run_status(
            run_status_path,
            monitoring_year=monitoring_year,
            source_version=source_version,
            action="not_due",
            validation_status="not_run",
            publication_status="current_retained",
        )
        return {
            "action": "not_due",
            "published": False,
            "acknowledged_provider_metadata": acknowledged_provider_metadata,
            "monitoring_completed": monitoring_completed,
        }

    if decision["action"] == "unchanged":
        save_run_status(
            run_status_path,
            monitoring_year=monitoring_year,
            source_version=source_version,
            action="unchanged",
            validation_status="not_run",
            publication_status="current_retained",
        )
        return {
            "action": "unchanged",
            "published": False,
            "acknowledged_provider_metadata": acknowledged_provider_metadata,
            "monitoring_completed": False,
        }

    changes = decision["changes"]

    download_dir = work_dir / "downloads"
    candidate_dir = work_dir / "candidate"
    staging_dir = work_dir / "staging"
    audit_output_dir = work_dir / "audit"
    candidate_manifest_path = work_dir / "candidate_manifest.json"
    status_dir = work_dir / "status"

    try:
        downloaded_archives = download_candidate_layers(
            changes,
            download_dir,
        )
    except Exception:
        retrieved_at = datetime.now(timezone.utc).isoformat()
        save_run_status(
            run_status_path,
            monitoring_year=monitoring_year,
            source_version=source_version,
            action="download_failed",
            validation_status="not_run",
            publication_status="current_retained",
            retrieved_at=retrieved_at,
        )
        return {
            "action": "download_failed",
            "published": False,
            "acknowledged_provider_metadata": acknowledged_provider_metadata,
            "monitoring_completed": False,
            "changes": changes,
        }

    retrieved_at = datetime.now(timezone.utc).isoformat()
    try:
        downloaded_by_name = {path.name: path for path in downloaded_archives}
        content_changes = []
        unchanged_changes = []

        for change in changes:
            candidate_path = downloaded_by_name.get(change["filename"])

            if candidate_path is None:
                raise ValueError(
                    f"Downloaded candidate missing for changed layer: "
                    f"{change['filename']}"
                )

            current_layer = validated_manifest.get("layers", {}).get(
                change["layer_id"],
                {},
            )
            current_sha256 = current_layer.get("sha256")
            candidate_sha256 = sha256_of(candidate_path)

            if current_sha256 is None:
                checksum_status = "changed"
            else:
                checksum_status = compare_checksum(
                    candidate_path,
                    current_sha256,
                )

            status = build_update_status(
                monitoring_year=monitoring_year,
                source_version=validated_manifest.get("provider", {}).get(
                    "model_version"
                ),
                provider_file_date=change.get("provider_file_date"),
                layer_id=change["layer_id"],
                previous_sha256=current_sha256,
                candidate_sha256=candidate_sha256,
                change_status=checksum_status,
                validation_status="not_run",
                publication_status="current_retained",
                retrieved_at=retrieved_at,
            )

            save_update_status(
                status,
                status_dir / f"{change['layer_id']}.json",
            )
            save_status_history(
                status,
                status_dir / f"{change['layer_id']}.json",
            )

            if checksum_status == "changed":
                content_changes.append(change)
                continue
            unchanged_changes.append(change)

        for change in unchanged_changes:
            candidate_path = downloaded_by_name[change["filename"]]
            acknowledged_provider_metadata[change["layer_id"]] = {
                "provider_file_date": change.get("provider_file_date"),
                "bytes": change.get("provider_size"),
                "sha256": sha256_of(candidate_path),
            }
        if not content_changes:
            save_run_status(
                run_status_path,
                monitoring_year=monitoring_year,
                source_version=source_version,
                action="unchanged",
                validation_status="not_run",
                publication_status="current_retained",
                retrieved_at=retrieved_at,
            )
            return {
                "action": "unchanged",
                "published": False,
                "acknowledged_provider_metadata": acknowledged_provider_metadata,
                "monitoring_completed": False,
                "changes": [],
            }

        changes = content_changes

        candidate_archives = assemble_candidate_release(
            changes,
            downloaded_archives,
            current_raw_dir,
            candidate_dir,
        )

        candidate_manifest = build_candidate_release_manifest(
            validated_manifest,
            changes,
            candidate_archives,
            retrieved=retrieved_at,
            retrieved_by=retrieved_by,
        )

        save_candidate_manifest(
            candidate_manifest,
            candidate_manifest_path,
        )

        stage_candidate_release(
            candidate_archives,
            staging_dir,
        )

    except Exception:
        save_run_status(
            run_status_path,
            monitoring_year=monitoring_year,
            source_version=source_version,
            action="candidate_failed",
            validation_status="not_run",
            publication_status="current_retained",
            retrieved_at=retrieved_at,
        )
        return {
            "action": "candidate_failed",
            "published": False,
            "acknowledged_provider_metadata": acknowledged_provider_metadata,
            "monitoring_completed": False,
            "changes": changes,
        }

    validation_passed = validate_and_audit_candidate(
        staging_dir,
        audit_output_dir,
        candidate_manifest_path,
        places_path,
    )

    def save_final_statuses(
        validation_status: str,
        publication_status: str,
    ) -> None:
        for change in changes:
            candidate_path = downloaded_by_name[change["filename"]]
            current_layer = validated_manifest.get("layers", {}).get(
                change["layer_id"],
                {},
            )

            status = build_update_status(
                monitoring_year=monitoring_year,
                source_version=validated_manifest.get("provider", {}).get(
                    "model_version"
                ),
                provider_file_date=change.get("provider_file_date"),
                layer_id=change["layer_id"],
                previous_sha256=current_layer.get("sha256"),
                candidate_sha256=sha256_of(candidate_path),
                change_status="changed",
                validation_status=validation_status,
                publication_status=publication_status,
                retrieved_at=retrieved_at,
            )

            save_update_status(
                status,
                status_dir / f"{change['layer_id']}.json",
            )
            save_status_history(
                status,
                status_dir / f"{change['layer_id']}.json",
            )

    if not validation_passed:
        save_final_statuses("failed", "current_retained")
        save_run_status(
            run_status_path,
            monitoring_year=monitoring_year,
            source_version=source_version,
            action="validation_failed",
            validation_status="failed",
            publication_status="current_retained",
            retrieved_at=retrieved_at,
        )
        return {
            "action": "validation_failed",
            "published": False,
            "acknowledged_provider_metadata": acknowledged_provider_metadata,
            "monitoring_completed": False,
            "changes": changes,
        }
    try:
        published = promote_candidate_release(
            candidate_archives,
            candidate_manifest_path,
            current_raw_dir,
            current_manifest_path,
            validation_passed=True,
        )
    except Exception:
        save_final_statuses("passed", "current_retained")
        save_run_status(
            run_status_path,
            monitoring_year=monitoring_year,
            source_version=source_version,
            action="publication_failed",
            validation_status="passed",
            publication_status="current_retained",
            retrieved_at=retrieved_at,
        )
        return {
            "action": "publication_failed",
            "published": False,
            "acknowledged_provider_metadata": acknowledged_provider_metadata,
            "monitoring_completed": False,
            "changes": changes,
        }

    if not published:
        save_final_statuses("passed", "current_retained")
        save_run_status(
            run_status_path,
            monitoring_year=monitoring_year,
            source_version=source_version,
            action="publication_failed",
            validation_status="passed",
            publication_status="current_retained",
            retrieved_at=retrieved_at,
        )
        return {
            "action": "publication_failed",
            "published": False,
            "acknowledged_provider_metadata": acknowledged_provider_metadata,
            "monitoring_completed": False,
            "changes": changes,
        }
    save_final_statuses("passed", "promoted")
    save_run_status(
        run_status_path,
        monitoring_year=monitoring_year,
        source_version=source_version,
        action="published",
        validation_status="passed",
        publication_status="promoted",
        retrieved_at=retrieved_at,
    )
    return {
        "action": "published",
        "published": True,
        "acknowledged_provider_metadata": acknowledged_provider_metadata,
        "monitoring_completed": True,
        "changes": changes,
    }


def main() -> int:
    """Run one GSA update check, optionally applying a validated update."""
    parser = argparse.ArgumentParser(
        description="Check Global Solar Atlas source artifacts for updates."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help=(
            "Download, validate, and publish changed GSA artifacts. "
            "Without this flag, only update detection is performed."
        ),
    )
    args = parser.parse_args()

    manifest_path = Path("docs/provenance/gsa_manifest.json")
    state_path = Path("data/interim/gsa_update/gsa_update_state.json")
    work_dir = Path("data/interim/gsa_update")
    current_raw_dir = aq.RAW_DIR
    places_path = Path("data/processed/pilot_locations.csv")

    today = date.today()

    if state_path.exists():
        state = load_update_status(state_path)
    else:
        state = {
            "monitoring_year": today.year,
            "last_checked": None,
            "monitoring_completed": False,
            "last_action": None,
        }

    monitoring_year = int(state.get("monitoring_year", today.year))
    monitoring_completed = bool(state.get("monitoring_completed", False))

    last_checked_raw = state.get("last_checked")
    last_checked = date.fromisoformat(last_checked_raw) if last_checked_raw else None

    # A new calendar year starts a new monitoring cycle.
    if monitoring_year != today.year:
        monitoring_year = today.year
        monitoring_completed = False
        last_checked = None

    validated_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    provider_manifest = fetch_provider_manifest()

    if args.apply:
        result = run_update_workflow(
            today=today,
            last_checked=last_checked,
            monitoring_year=monitoring_year,
            monitoring_completed=monitoring_completed,
            provider_manifest=provider_manifest,
            validated_manifest=validated_manifest,
            current_raw_dir=current_raw_dir,
            current_manifest_path=manifest_path,
            work_dir=work_dir,
            places_path=places_path,
            retrieved_by="gsa_update_workflow.py",
            acknowledged_provider_metadata=state.get(
                "acknowledged_provider_metadata", {}
            ),
        )
        state["acknowledged_provider_metadata"] = result.get(
            "acknowledged_provider_metadata",
            state.get("acknowledged_provider_metadata", {}),
        )
        state["monitoring_year"] = monitoring_year
        state["last_action"] = result["action"]
        state["monitoring_completed"] = bool(result.get("monitoring_completed", False))

        if result["action"] != "not_due":
            state["last_checked"] = today.isoformat()

        save_update_status(state, state_path)

        print(f"GSA update workflow result: {result['action']}.")
        return (
            0
            if result["action"]
            not in {
                "download_failed",
                "candidate_failed",
                "validation_failed",
                "publication_failed",
            }
            else 1
        )

    decision = check_for_update(
        today=today,
        last_checked=last_checked,
        monitoring_year=monitoring_year,
        monitoring_completed=monitoring_completed,
        provider_manifest=provider_manifest,
        validated_manifest=validated_manifest,
        acknowledged_provider_metadata=state.get("acknowledged_provider_metadata", {}),
    )

    if decision["action"] == "not_due":
        print("GSA update check is not due.")
        return 0

    state["monitoring_year"] = monitoring_year
    state["last_checked"] = today.isoformat()
    state["monitoring_completed"] = monitoring_completed
    state["last_action"] = decision["action"]

    if decision["action"] == "update_available":
        state["detected_changes"] = decision["changes"]
        print(
            f"GSA update detected: {len(decision['changes'])} "
            "configured archive(s) changed."
        )
        for change in decision["changes"]:
            print(f"- {change['layer_id']}: {change['filename']}")
    else:
        state.pop("detected_changes", None)
        print("No GSA source update detected.")

    save_update_status(state, state_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
