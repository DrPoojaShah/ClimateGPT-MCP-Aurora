"""Checksum manifest for the processed Sprint 2 artefacts (task 01A-79).

build   walk data/processed/gsa (or PROCESSED_DIR), hash every file, write
        docs/provenance/processed_manifest.json and .md
verify  re-hash the files at PROCESSED_DIR and compare with the manifest;
        prints one line per file and ends with ALL PASS or FAIL

Standard library only, so it runs on the VM, in Colab and on a laptop alike.
Row counts are recorded for CSV files (logical records excluding the header) and, when
pyarrow is importable, for Parquet files; otherwise the count is null.

    PIPELINE_PROVENANCE=/path/to/reviewed-producer-run.json \
        python -m src.preprocessing.processed_manifest build
    PROCESSED_DIR=/srv/aurora/data/processed/gsa \
        python -m src.preprocessing.processed_manifest verify
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DIR = ROOT / "data" / "processed" / "gsa"
MANIFEST_JSON = ROOT / "docs" / "provenance" / "processed_manifest.json"
MANIFEST_MD = ROOT / "docs" / "provenance" / "processed_manifest.md"
SKIP = {".DS_Store", "Thumbs.db"}


def processed_dir() -> Path:
    return Path(os.environ.get("PROCESSED_DIR", DEFAULT_DIR))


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
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            cwd=ROOT,
            check=True,
        )
        return out.stdout.strip()
    except Exception:  # noqa: BLE001 - not a git checkout
        return "unknown"


def load_provenance() -> dict:
    """Read producer declarations; never infer a producer from packaging HEAD."""
    path = os.environ.get("PIPELINE_PROVENANCE")
    if not path:
        raise ValueError("PIPELINE_PROVENANCE must name the producer run JSON")
    provenance = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(provenance, dict):
        raise ValueError("producer run provenance must be an object")
    for field in (
        "pipeline_commit",
        "dataset_version",
        "generation_command",
        "run_evidence",
    ):
        if not isinstance(provenance.get(field), str) or not provenance[field].strip():
            raise ValueError(f"producer provenance requires nonempty {field}")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", provenance["pipeline_commit"]):
        raise ValueError("pipeline_commit must be the full producer commit hash")
    command = os.environ.get("PIPELINE_CMD")
    if command and command != provenance["generation_command"]:
        raise ValueError("PIPELINE_CMD differs from declared generation_command")
    return {
        key: provenance[key]
        for key in (
            "pipeline_commit",
            "dataset_version",
            "generation_command",
            "run_evidence",
        )
    }


def build(directory: Path) -> dict:
    provenance = load_provenance()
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
    manifest = {
        "task": "01A-79",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        **provenance,
        "packaging_commit": git_commit(),
        "processed_dir": str(directory),
        "files": entries,
        "total_bytes": sum(e["bytes"] for e in entries),
    }
    MANIFEST_JSON.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_JSON.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Processed artefacts manifest (Sprint 2, task 01A-79)",
        "",
        (
            f"Generated {manifest['generated_at']} from pipeline commit "
            f"`{manifest['pipeline_commit']}` (producer declaration). "
            f"Packaging commit `{manifest['packaging_commit']}`. "
            f"Source folder `{directory}`. "
            f"Total {manifest['total_bytes']:,} bytes. Verify a copy with "
            "`python -m src.preprocessing.processed_manifest verify`."
        ),
        "",
        f"Dataset version: `{manifest['dataset_version']}`.",
        f"Generation command/configuration: `{manifest['generation_command']}`.",
        f"Producer run evidence: {manifest['run_evidence']}",
        "Declarations require independent review; hashing does not prove execution.",
        "",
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
        try:
            build(processed_dir())
        except (OSError, ValueError) as exc:
            sys.exit(f"invalid producer provenance: {exc}")
    else:
        sys.exit(0 if verify(processed_dir()) else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
