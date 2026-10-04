"""GSA source-update check and processed-release versioning (task 01A-93).

The Global Solar Atlas has no refresh schedule. This module decides, from
recorded provenance only, whether anything has changed and keeps every
validated release when something has.

Commands
--------
    check    Compare the provider's download list with the validated raw
             manifest (docs/provenance/gsa_manifest.json): file name, size and
             provider file date per layer. Read-only: nothing is downloaded,
             written or replaced. Also checks that the pipeline's hard-coded
             source checksum and dataset_version agree with the manifest.
             Exit 0 = no change, 2 = change detected, 1 = error.
    publish  Called by scripts/release_processed.sh before a release folder is
             replaced. Checks the new pipeline output against its run manifest
             and the raw manifest, compares it with the current release, and:
               - same dataset_version and same record files: NO CHANGE, exit 3,
                 the current release stays exactly as it is;
               - same dataset_version but different record files: REFUSED,
                 exit 1, unless --allow-reprocess is given (pipeline fix);
               - new dataset_version (or allowed reprocess): the current
                 release and its committed checksum manifest are copied to
                 data/processed/gsa_releases/<name>/ and verified, then exit 0
                 so the script may install the new release.
    record   Append the installed release to docs/provenance/gsa_release_history.json.
    trace    Follow one record back to the source archive and the provider
             release: record -> dataset_version -> run manifest -> source
             SHA-256 -> raw manifest entry -> provider file and date.
    status   Show the current release, archived releases and the history.

    python -m src.preprocessing.gsa_versioning check
    python -m src.preprocessing.gsa_versioning check --provider-list world_manifest.json
    python -m src.preprocessing.gsa_versioning trace gsa:PVOUT:fairfax-va-gmu

Raw archives are never replaced here. A changed archive is downloaded as a
candidate into a separate folder (see docs/provenance/gsa_update_and_versioning.md)
and only becomes the validated raw copy after its checksum and validation pass.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_MANIFEST = ROOT / "docs" / "provenance" / "gsa_manifest.json"
PROCESSED_MANIFEST_JSON = ROOT / "docs" / "provenance" / "processed_manifest.json"
PROCESSED_MANIFEST_MD = ROOT / "docs" / "provenance" / "processed_manifest.md"
HISTORY = ROOT / "docs" / "provenance" / "gsa_release_history.json"
PIPELINE_SCRIPT = ROOT / "src" / "preprocessing" / "raster_pipeline.py"
RELEASE_DIR = ROOT / "data" / "processed" / "gsa"
ARCHIVE_ROOT = ROOT / "data" / "processed" / "gsa_releases"
PROVIDER_LIST_URL = "https://api.globalsolaratlas.info/download/World"
STEM = "gsa_pvout_records"
RUN_FILE = f"{STEM}.run.json"
RECORDS_FILE = f"{STEM}.json"
PVOUT_YEARLY_ARCHIVE = (
    "World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip"
)

EXIT_OK, EXIT_ERROR, EXIT_CHANGED, EXIT_NO_CHANGE = 0, 1, 2, 3


def rel(path) -> str:
    """A path relative to the repository when it is inside it."""
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


class VersioningError(RuntimeError):
    """A check failed; the message says which and why."""


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise VersioningError(f"cannot read {path}: {exc}") from exc


def model_version(raw_manifest: dict) -> str:
    """'v2.2.68' from the provider model_version text in the raw manifest."""
    text = (raw_manifest.get("provider") or {}).get("model_version", "")
    token = text.split()[0] if text.split() else ""
    if not token.startswith("v"):
        raise VersioningError(f"no model version in the raw manifest: {text!r}")
    return token


def layer_for_file(raw_manifest: dict, filename: str) -> tuple[str, dict]:
    for layer_id, rec in (raw_manifest.get("layers") or {}).items():
        if rec.get("filename") == filename:
            return layer_id, rec
    raise VersioningError(f"{filename} is not in the raw manifest")


def expected_dataset_version(raw_manifest: dict, filename: str) -> str:
    """dataset_version rule: gsa-<model version>-<provider file date>."""
    _, rec = layer_for_file(raw_manifest, filename)
    return f"gsa-{model_version(raw_manifest)}-{rec['provider_file_date']}"


def pipeline_constants(path: Path = PIPELINE_SCRIPT) -> dict:
    """Module-level string constants of the pipeline, read without importing it."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name):
                try:
                    values[target.id] = ast.literal_eval(node.value)
                except ValueError:
                    continue
    return values


def load_provider_list(source: str | None) -> list[dict]:
    """The provider's download list from a file, or live from the provider."""
    if source and not source.startswith("http"):
        data = read_json(Path(source))
    else:
        import requests  # only needed for the live check

        url = source or PROVIDER_LIST_URL
        try:
            response = requests.get(url, timeout=60)
            response.raise_for_status()
            data = response.json()
        except Exception as exc:  # noqa: BLE001 - reported, never silent
            raise VersioningError(f"provider list unavailable ({url}): {exc}") from exc
    if not isinstance(data, list) or not all(isinstance(e, dict) for e in data):
        raise VersioningError("provider list is not a list of file entries")
    return data


# --------------------------------------------------------------------------
# check
# --------------------------------------------------------------------------
def compare_with_provider(raw_manifest: dict, provider: list[dict]) -> list[dict]:
    """One result per validated layer: unchanged, changed or missing_at_provider."""
    by_name = {e.get("name"): e for e in provider}
    results = []
    for layer_id, rec in (raw_manifest.get("layers") or {}).items():
        entry = by_name.get(rec["filename"])
        row = {
            "layer": layer_id,
            "filename": rec["filename"],
            "validated_bytes": rec.get("bytes"),
            "validated_file_date": rec.get("provider_file_date"),
        }
        if entry is None:
            row.update(status="missing_at_provider", changed=[])
        else:
            provider_date = str(entry.get("lastModified", ""))[:10]
            row.update(
                provider_bytes=entry.get("size"), provider_file_date=provider_date
            )
            changed = []
            if entry.get("size") != rec.get("bytes"):
                changed.append("size")
            if provider_date != rec.get("provider_file_date"):
                changed.append("file_date")
            row.update(status="changed" if changed else "unchanged", changed=changed)
        results.append(row)
    known = {rec["filename"] for rec in (raw_manifest.get("layers") or {}).values()}
    for name in sorted(by_name):
        if name and name.endswith("_GEOTIFF.zip") and name not in known:
            results.append(
                {
                    "layer": None,
                    "filename": name,
                    "status": "new_at_provider",
                    "changed": [],
                }
            )
    return results


def check_pipeline(raw_manifest: dict, constants: dict) -> list[str]:
    """Problems between the pipeline's hard-coded source identity and the manifest."""
    problems = []
    filename = PVOUT_YEARLY_ARCHIVE
    try:
        _, rec = layer_for_file(raw_manifest, filename)
        expected = expected_dataset_version(raw_manifest, filename)
    except VersioningError as exc:
        return [str(exc)]
    if constants.get("GSA_SOURCE_SHA256") != rec.get("sha256"):
        problems.append("pipeline GSA_SOURCE_SHA256 differs from the raw manifest")
    if constants.get("GSA_DATASET_VERSION") != expected:
        problems.append(
            f"pipeline GSA_DATASET_VERSION {constants.get('GSA_DATASET_VERSION')!r} "
            f"is not {expected!r}"
        )
    if constants.get("GSA_SOURCE_VERSION") != model_version(raw_manifest):
        problems.append("pipeline GSA_SOURCE_VERSION differs from the raw manifest")
    return problems


def cmd_check(args) -> int:
    raw_manifest = read_json(Path(args.manifest))
    provider = load_provider_list(args.provider_list)
    results = compare_with_provider(raw_manifest, provider)
    if args.layer:
        wanted = {x.upper() for x in args.layer}
        results = [r for r in results if (r["layer"] or "").upper() in wanted]
    problems = check_pipeline(raw_manifest, pipeline_constants(Path(args.pipeline)))
    print(
        f"validated release: {model_version(raw_manifest)} (raw manifest {rel(args.manifest)})"
    )
    print(f"provider list: {args.provider_list or PROVIDER_LIST_URL}")
    for r in results:
        detail = ", ".join(r["changed"]) if r["changed"] else ""
        print(f"  {r['status']:<20} {r['layer'] or '-':<11} {r['filename']} {detail}")
    for p in problems:
        print(f"  PIPELINE  {p}")
    changed = [r for r in results if r["status"] != "unchanged"]
    report = {
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "provider_list": args.provider_list or PROVIDER_LIST_URL,
        "validated_model_version": model_version(raw_manifest),
        "results": results,
        "pipeline_problems": problems,
        "outcome": "change_detected" if changed else "no_change",
    }
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"report written: {out}")
    if problems:
        print("ERROR: the pipeline does not match the validated raw manifest")
        return EXIT_ERROR
    if changed:
        print(
            "CHANGE DETECTED: download the changed archive(s) as candidates into a "
            "separate folder and follow docs/provenance/gsa_update_and_versioning.md. "
            "The validated release stays active until a new release passes."
        )
        return EXIT_CHANGED
    print(
        "NO CHANGE: the provider files match the validated release; nothing is "
        "downloaded and the current release stays active."
    )
    return EXIT_OK


# --------------------------------------------------------------------------
# publish
# --------------------------------------------------------------------------
def verify_candidate(candidate: Path, raw_manifest: dict) -> dict:
    """The candidate run manifest, after checking its files and its source."""
    run = read_json(candidate / RUN_FILE)
    artifacts = run.get("artifacts") or {}
    if RECORDS_FILE not in artifacts:
        raise VersioningError(f"{RUN_FILE} lists no {RECORDS_FILE}")
    for name, digest in artifacts.items():
        path = candidate / name
        if not path.is_file():
            raise VersioningError(f"candidate is missing {name}")
        if sha256_of(path) != digest:
            raise VersioningError(f"candidate {name} differs from its run manifest")
    archive = run.get("source_archive")
    _, rec = layer_for_file(raw_manifest, archive)
    if run.get("source_sha256_verified") != rec.get("sha256"):
        raise VersioningError(
            "candidate was built from a source archive whose SHA-256 is not the "
            "validated one in the raw manifest"
        )
    expected = expected_dataset_version(raw_manifest, archive)
    if run.get("dataset_version") != expected:
        raise VersioningError(
            f"candidate dataset_version {run.get('dataset_version')!r} does not follow "
            f"the raw manifest ({expected!r}); update the pipeline constants with the "
            "manifest in the same pull request"
        )
    return run


def archive_release(release: Path, archive_root: Path, name: str) -> Path:
    """Copy the current release and its committed manifest; verify every copy."""
    target = archive_root / name
    if target.exists():
        raise VersioningError(
            f"archive {target} already exists; archives are never overwritten"
        )
    staging = archive_root / f".{name}.partial"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    sources = [
        p for p in sorted(release.iterdir()) if p.is_file() and p.name != ".gitkeep"
    ]
    for extra in (PROCESSED_MANIFEST_JSON, PROCESSED_MANIFEST_MD):
        if extra.is_file():
            sources.append(extra)
    for src in sources:
        shutil.copy2(src, staging / src.name)
        if sha256_of(staging / src.name) != sha256_of(src):
            raise VersioningError(f"archive copy of {src.name} does not match")
    staging.rename(target)
    return target


def decide(current_run: dict | None, candidate_run: dict, allow_reprocess: bool) -> str:
    """first_release, no_change, new_version, reprocess - or raise when refused."""
    if current_run is None:
        return "first_release"
    same_version = current_run.get("dataset_version") == candidate_run.get(
        "dataset_version"
    )
    same_files = (current_run.get("artifacts") or {}) == (
        candidate_run.get("artifacts") or {}
    )
    if same_version and same_files:
        return "no_change"
    if same_version and not allow_reprocess:
        raise VersioningError(
            "REFUSED: same dataset_version but different record files. A source change "
            "must come with a new dataset_version; a pipeline fix needs --allow-reprocess "
            "so the current release is archived first"
        )
    return "reprocess" if same_version else "new_version"


def cmd_publish(args) -> int:
    candidate, release = Path(args.candidate), Path(args.release)
    raw_manifest = read_json(Path(args.manifest))
    candidate_run = verify_candidate(candidate, raw_manifest)
    current_run = (
        read_json(release / RUN_FILE) if (release / RUN_FILE).is_file() else None
    )
    action = decide(current_run, candidate_run, args.allow_reprocess)
    print(
        f"candidate: {candidate_run['dataset_version']} ({candidate_run.get('generated_at')})"
    )
    if current_run:
        print(
            f"current:   {current_run['dataset_version']} ({current_run.get('generated_at')})"
        )
    if action == "no_change":
        print(
            "NO CHANGE: the candidate records are identical to the current release; "
            "nothing was replaced"
        )
        return EXIT_NO_CHANGE
    if action == "first_release":
        print(f"FIRST RELEASE in {rel(release)}: nothing to archive")
        return EXIT_OK
    name = current_run["dataset_version"]
    if action == "reprocess":
        stamp = str(current_run.get("generated_at", "unknown"))[:19].replace(":", "")
        name = f"{name}__run-{stamp}"
    target = archive_release(release, Path(args.archive_root), name)
    print(f"ARCHIVED the current release to {rel(target)} (verified)")
    print(f"archived={target}")
    return EXIT_OK


# --------------------------------------------------------------------------
# record, trace, status
# --------------------------------------------------------------------------
def history_entry(release: Path, raw_manifest: dict, archived: str | None) -> dict:
    """The installed release, described by its committed processed manifest.

    The producer details come from the committed manifest when it describes the
    same dataset_version and records file; otherwise from the run manifest.
    """
    run = read_json(release / RUN_FILE)
    processed = (
        read_json(PROCESSED_MANIFEST_JSON) if PROCESSED_MANIFEST_JSON.is_file() else {}
    )
    producer = processed.get("producer") or {}
    listed = {e["file"]: e["sha256"] for e in processed.get("files", [])}
    records_sha = (run.get("artifacts") or {}).get(RECORDS_FILE)
    if producer.get("dataset_version") == run.get("dataset_version") and (
        listed.get(RECORDS_FILE) == records_sha
    ):
        run_at = producer.get("generated_at")
    else:
        run_at, processed = run.get("generated_at"), {}
    layer_id, rec = layer_for_file(raw_manifest, run.get("source_archive"))
    return {
        "dataset_version": run.get("dataset_version"),
        "source_version": run.get("source_version"),
        "source_layer": layer_id,
        "source_archive": run.get("source_archive"),
        "source_sha256": run.get("source_sha256_verified"),
        "provider_file_date": rec.get("provider_file_date"),
        "pipeline_script_sha256": run.get("pipeline_script_sha256"),
        "pipeline_run_at": run_at,
        "record_count": run.get("record_count"),
        "records_sha256": records_sha,
        "packaging_commit": processed.get("packaging_commit"),
        "packaged_at": processed.get("generated_at"),
        "release_dir": rel(release),
        "archived_previous": rel(archived) if archived else None,
    }


def cmd_record(args) -> int:
    raw_manifest = read_json(Path(args.manifest))
    entry = history_entry(Path(args.release), raw_manifest, args.archived)
    history_path = Path(args.history)
    history = read_json(history_path) if history_path.is_file() else {"releases": []}
    for old in history["releases"]:
        if (old["dataset_version"], old["records_sha256"]) == (
            entry["dataset_version"],
            entry["records_sha256"],
        ):
            print(f"history already lists {entry['dataset_version']}; not added again")
            return EXIT_OK
    history["releases"].append(entry)
    history["current"] = entry["dataset_version"]
    history_path.write_text(json.dumps(history, indent=2) + "\n", encoding="utf-8")
    print(f"history: {entry['dataset_version']} recorded in {rel(history_path)}")
    return EXIT_OK


def trace(
    record_id: str, release: Path, raw_manifest: dict
) -> list[tuple[str, str, bool]]:
    """(step, value, ok) from one served record back to the provider release."""
    steps = []
    payload = read_json(release / RECORDS_FILE)
    records = [r for r in payload.get("records", []) if r.get("record_id") == record_id]
    if not records:
        raise VersioningError(f"record {record_id} is not in {release / RECORDS_FILE}")
    record = records[0]
    run = read_json(release / RUN_FILE)
    records_sha = sha256_of(release / RECORDS_FILE)
    steps.append(
        (
            "record",
            f"{record_id} = {record.get('value')} {record.get('unit')} "
            f"({record.get('status')})",
            True,
        )
    )
    steps.append(
        (
            "dataset_version",
            record.get("dataset_version"),
            record.get("dataset_version") == run.get("dataset_version"),
        )
    )
    steps.append(
        (
            "records file sha256",
            records_sha,
            (run.get("artifacts") or {}).get(RECORDS_FILE) == records_sha,
        )
    )
    processed = (
        read_json(PROCESSED_MANIFEST_JSON) if PROCESSED_MANIFEST_JSON.is_file() else {}
    )
    listed = {e["file"]: e["sha256"] for e in processed.get("files", [])}
    same_dir = (
        ROOT / str(processed.get("processed_dir", ""))
    ).resolve() == release.resolve()
    if listed and same_dir:
        steps.append(
            (
                "committed processed manifest",
                str(PROCESSED_MANIFEST_JSON.relative_to(ROOT)),
                listed.get(RECORDS_FILE) == records_sha,
            )
        )
    steps.append(
        (
            "pipeline run",
            f"{run.get('pipeline_script')} sha256 "
            f"{str(run.get('pipeline_script_sha256'))[:16]}... at {run.get('generated_at')}",
            True,
        )
    )
    layer_id, rec = layer_for_file(raw_manifest, run.get("source_archive"))
    steps.append(
        (
            "source archive sha256",
            run.get("source_sha256_verified"),
            run.get("source_sha256_verified") == rec.get("sha256"),
        )
    )
    steps.append(
        (
            "raw manifest entry",
            f"{layer_id}: {rec.get('filename')}, " f"{rec.get('bytes'):,} bytes",
            True,
        )
    )
    steps.append(
        (
            "provider release",
            f"{model_version(raw_manifest)}, file date "
            f"{rec.get('provider_file_date')}, {rec.get('url')}",
            record.get("source_version") == model_version(raw_manifest),
        )
    )
    return steps


def cmd_trace(args) -> int:
    steps = trace(args.record_id, Path(args.release), read_json(Path(args.manifest)))
    for step, value, ok in steps:
        print(f"{'PASS' if ok else 'FAIL':<5} {step:<30} {value}")
    ok = all(s[2] for s in steps)
    print("TRACE OK" if ok else "TRACE FAILED")
    return EXIT_OK if ok else EXIT_ERROR


def cmd_status(args) -> int:
    release, archive_root = Path(args.release), Path(args.archive_root)
    if (release / RUN_FILE).is_file():
        run = read_json(release / RUN_FILE)
        print(
            f"current release: {run['dataset_version']}, {run.get('record_count')} records, "
            f"run {run.get('generated_at')} ({rel(release)})"
        )
    else:
        print(f"no release in {release}")
    archived = (
        sorted(p.name for p in archive_root.glob("*") if p.is_dir())
        if archive_root.is_dir()
        else []
    )
    print("archived releases: " + (", ".join(archived) if archived else "none"))
    history_path = Path(args.history)
    if history_path.is_file():
        for e in read_json(history_path)["releases"]:
            print(
                f"history: {e['dataset_version']} packaged {e.get('packaged_at')} "
                f"from {e.get('source_archive')} (file date {e.get('provider_file_date')})"
            )
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--manifest", default=str(RAW_MANIFEST), help="raw manifest (JSON)"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check", help="compare the provider list with the raw manifest")
    p.add_argument("--provider-list", help="file or URL (default: live provider list)")
    p.add_argument("--layer", action="append", help="limit to a layer id (repeatable)")
    p.add_argument("--pipeline", default=str(PIPELINE_SCRIPT))
    p.add_argument("--json-out", help="write the result as JSON evidence")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser(
        "publish", help="decide and archive before a release is replaced"
    )
    p.add_argument(
        "--candidate", required=True, help="folder with the new pipeline output"
    )
    p.add_argument("--release", default=str(RELEASE_DIR))
    p.add_argument("--archive-root", default=str(ARCHIVE_ROOT))
    p.add_argument("--allow-reprocess", action="store_true")
    p.set_defaults(func=cmd_publish)

    p = sub.add_parser("record", help="append the installed release to the history")
    p.add_argument("--release", default=str(RELEASE_DIR))
    p.add_argument("--history", default=str(HISTORY))
    p.add_argument("--archived", help="path of the archived previous release, if any")
    p.set_defaults(func=cmd_record)

    p = sub.add_parser("trace", help="trace one record back to the provider release")
    p.add_argument("record_id")
    p.add_argument("--release", default=str(RELEASE_DIR))
    p.set_defaults(func=cmd_trace)

    p = sub.add_parser("status", help="current and archived releases")
    p.add_argument("--release", default=str(RELEASE_DIR))
    p.add_argument("--archive-root", default=str(ARCHIVE_ROOT))
    p.add_argument("--history", default=str(HISTORY))
    p.set_defaults(func=cmd_status)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except VersioningError as exc:
        print(f"ERROR: {exc}")
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
