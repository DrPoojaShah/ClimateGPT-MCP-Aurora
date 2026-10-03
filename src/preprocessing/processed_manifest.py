"""Checksum manifest for the processed Sprint 2 artefacts (task 01A-79).

build   walk data/processed/gsa (or PROCESSED_DIR), hash every file, write
        docs/provenance/processed_manifest.json and .md
verify  re-hash the files at PROCESSED_DIR and compare with the manifest;
        prints one line per file and ends with ALL PASS or FAIL

Standard library only, so it runs on the VM, in Colab and on a laptop alike.
Row counts are recorded for record files: CSV (logical records excluding the
header), JSON (records), GeoJSON (features) and, when pyarrow is importable,
Parquet; sidecars, run manifests and text files have a null count.

Two identities are recorded and kept apart:

- producer: who made the records. Read from the pipeline run manifest
  (*.run.json, written by the 01A-77 pipeline): pipeline script and its
  SHA-256, run time, dataset_version, record count and verified source
  checksum. PRODUCER_COMMIT may name the commit of that pipeline.
- packaging_commit: the checkout that ran this script to package the release.

build refuses to write a manifest when the run manifest lists an artefact
whose current checksum differs, so a release cannot mix files from two runs.

    python -m src.preprocessing.processed_manifest build
    PROCESSED_DIR=/path/to/copy python -m src.preprocessing.processed_manifest verify
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DIR = ROOT / "data" / "processed" / "gsa"
MANIFEST_JSON = ROOT / "docs" / "provenance" / "processed_manifest.json"
MANIFEST_MD = ROOT / "docs" / "provenance" / "processed_manifest.md"
SKIP = {".DS_Store", "Thumbs.db"}
RUN_SUFFIX = ".run.json"
PRODUCER_KEYS = (
    "pipeline_script",
    "pipeline_script_sha256",
    "generated_at",
    "dataset_version",
    "record_count",
    "source_sha256_verified",
)


def processed_dir() -> Path:
    return Path(os.environ.get("PROCESSED_DIR", DEFAULT_DIR))


def display_path(directory: Path) -> str:
    """The folder relative to the repository when inside it, else as given."""
    try:
        return directory.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(directory)


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def row_count(path: Path) -> int | None:
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8") as fh:
            rows = csv.reader(fh)
            next(rows, None)
            return sum(1 for row in rows if row)
    if path.suffix.lower() in {".json", ".geojson"} and not path.name.endswith(
        (".metadata.json", RUN_SUFFIX)
    ):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            return None
        key = "features" if path.suffix.lower() == ".geojson" else "records"
        items = data.get(key) if isinstance(data, dict) else data
        return len(items) if isinstance(items, list) else None
    if path.suffix.lower() == ".parquet":
        try:
            import pyarrow.parquet as pq  # type: ignore

            return pq.ParquetFile(path).metadata.num_rows
        except Exception:  # noqa: BLE001 - pyarrow optional
            return None
    return None


def git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            cwd=ROOT,
            check=True,
        )
        return out.stdout.strip()
    except Exception:  # noqa: BLE001 - not a git checkout
        return "unknown"


def producer_identity(directory: Path, hashes: dict[str, str]) -> dict | None:
    """Producer fields from the pipeline run manifest, checked against the files.

    Returns None when the folder holds no run manifest. Exits when there is more
    than one, or when an artefact listed in it no longer has the recorded checksum.
    """
    runs = sorted(p for p in directory.rglob(f"*{RUN_SUFFIX}") if p.is_file())
    if not runs:
        return None
    if len(runs) > 1:
        sys.exit(f"more than one run manifest under {directory}: {runs}")
    run = json.loads(runs[0].read_text(encoding="utf-8"))
    base = runs[0].parent.relative_to(directory)
    for name, digest in (run.get("artifacts") or {}).items():
        key = (base / name).as_posix()
        if key not in hashes:
            sys.exit(f"{runs[0].name} lists {name}, which is not in {directory}")
        if hashes[key] != digest:
            sys.exit(f"{name} does not match the checksum in {runs[0].name}")
    producer = {"run_manifest": runs[0].relative_to(directory).as_posix()}
    producer.update({k: run.get(k) for k in PRODUCER_KEYS})
    producer["producer_commit"] = os.environ.get("PRODUCER_COMMIT") or None
    return producer


def build(directory: Path) -> dict:
    files = sorted(
        p for p in directory.rglob("*") if p.is_file() and p.name not in SKIP
    )
    if not files:
        sys.exit(f"no files under {directory}")
    entries = []
    for p in files:
        entries.append(
            {
                "file": p.relative_to(directory).as_posix(),
                "bytes": p.stat().st_size,
                "sha256": sha256_of(p),
                "rows": row_count(p),
            }
        )
    producer = producer_identity(directory, {e["file"]: e["sha256"] for e in entries})
    manifest = {
        "task": "01A-79",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "packaging_commit": git_commit(),
        "producer": producer,
        "processed_dir": display_path(directory),
        "files": entries,
        "total_bytes": sum(e["bytes"] for e in entries),
    }
    MANIFEST_JSON.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_JSON.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Processed artefacts manifest (Sprint 2, task 01A-79)",
        "",
        (
            f"Generated {manifest['generated_at']}, packaged from commit "
            f"`{manifest['packaging_commit']}`. Source folder "
            f"`{manifest['processed_dir']}`. "
            f"Total {manifest['total_bytes']:,} bytes. Verify a copy with "
            "`PROCESSED_DIR=<copy> python -m src.preprocessing.processed_manifest "
            "verify`."
        ),
        "",
    ]
    if producer:
        lines += [
            "Producer (from the pipeline run manifest "
            f"`{producer['run_manifest']}`):",
            "",
            "| Item | Value |",
            "|---|---|",
        ]
        for key in ("producer_commit",) + PRODUCER_KEYS:
            if producer.get(key) is not None:
                lines.append(f"| {key} | `{producer[key]}` |")
        lines.append("")
    lines += [
        "| File | Bytes | Rows | SHA-256 |",
        "|---|---:|---:|---|",
    ]
    for e in entries:
        rows = "" if e["rows"] is None else f"{e['rows']:,}"
        lines.append(f"| `{e['file']}` | {e['bytes']:,} | {rows} | `{e['sha256']}` |")
    MANIFEST_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"manifest written: {len(entries)} files, "
        f"{manifest['total_bytes']:,} bytes -> {MANIFEST_MD}"
    )
    return manifest


def verify(directory: Path) -> bool:
    manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))
    expected = {e["file"] for e in manifest["files"]}
    actual = {
        p.relative_to(directory).as_posix()
        for p in directory.rglob("*")
        if p.is_file() and p.name not in SKIP
    }
    ok = bool(expected) and directory.is_dir()
    if not expected:
        print("FAIL - manifest contains no files")
    for name in sorted(actual - expected):
        print(f"UNEXPECTED {name}")
        ok = False
    for e in manifest["files"]:
        p = directory / e["file"]
        if not p.is_file():
            print(f"MISSING  {e['file']}")
            ok = False
            continue
        digest = sha256_of(p)
        status = (
            "PASS"
            if digest == e["sha256"] and p.stat().st_size == e["bytes"]
            else "FAIL"
        )
        ok = ok and status == "PASS"
        print(f"{status:8} {e['file']}")
    print("ALL PASS" if ok else "FAIL - copy does not match the manifest")
    return ok


def main(argv: list[str]) -> None:
    if len(argv) != 1 or argv[0] not in {"build", "verify"}:
        sys.exit(__doc__)
    if argv[0] == "build":
        build(processed_dir())
    else:
        sys.exit(0 if verify(processed_dir()) else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
