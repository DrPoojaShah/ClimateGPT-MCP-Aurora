"""Checksum manifest for the processed Sprint 2 artefacts (task 01A-79).

build   walk data/processed/gsa (or PROCESSED_DIR), hash every file, write
        docs/provenance/processed_manifest.json and .md
verify  re-hash the files at PROCESSED_DIR and compare with the manifest;
        prints one line per file and ends with ALL PASS or FAIL
release validate records and stage the release note/manifests before publication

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
import tempfile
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


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _read_json(path):
    return json.loads(
        Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique_object
    )


def _publish(contents):
    """Stage every file first; roll back handled publication failures.

    This is a local single-writer transaction, not power-loss atomicity across
    multiple files. No target is replaced until all content/backups are staged.
    """
    staged, backups, replaced = {}, {}, []
    retain_backups = False
    try:
        for target, data in contents.items():
            target = Path(target)
            if target.is_symlink() or (target.exists() and not target.is_file()):
                raise OSError(f"release target is not a regular file: {target}")
            target.parent.mkdir(parents=True, exist_ok=True)
            for mapping, payload in (
                (staged, data),
                (backups, target.read_bytes() if target.exists() else None),
            ):
                if payload is None:
                    mapping[target] = None
                    continue
                with tempfile.NamedTemporaryFile(
                    dir=target.parent, prefix=".release-", delete=False
                ) as handle:
                    mapping[target] = Path(handle.name)
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
        for target, temporary in staged.items():
            os.replace(temporary, target)
            replaced.append(target)
    except BaseException as failure:
        for target in reversed(replaced):
            try:
                if backups[target] is None:
                    target.unlink()
                else:
                    os.replace(backups[target], target)
            except OSError:
                retain_backups = True
                failure.add_note(
                    f"Rollback failed for {target}; retained backup: {backups[target]}"
                )
        raise
    finally:
        cleanup = (
            (*staged.values(),)
            if retain_backups
            else (*staged.values(), *backups.values())
        )
        for temporary in cleanup:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


def load_provenance() -> dict:
    """Read producer declarations; never infer a producer from packaging HEAD."""
    path = os.environ.get("PIPELINE_PROVENANCE")
    if not path:
        raise ValueError("PIPELINE_PROVENANCE must name the producer run JSON")
    provenance = _read_json(path)
    validate_provenance(provenance)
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


def validate_provenance(provenance):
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


def build(directory: Path, *, readme: bytes | None = None, write: bool = True) -> dict:
    provenance = load_provenance()
    files = sorted(
        p for p in directory.rglob("*") if p.is_file() and p.name not in SKIP
    )
    if not files:
        sys.exit(f"no files under {directory}")
    entries = []
    for p in files:
        if p.is_symlink() or not p.resolve().is_relative_to(directory.resolve()):
            raise ValueError(
                "release inventory must contain regular files inside its root"
            )
        if readme is not None and p.relative_to(directory).as_posix() == "README.txt":
            continue
        entries.append(
            {
                "file": p.relative_to(directory).as_posix(),
                "bytes": p.stat().st_size,
                "sha256": sha256_of(p),
                "rows": row_count(p),
            }
        )
    if readme is not None:
        entries.append(
            {
                "file": "README.txt",
                "bytes": len(readme),
                "sha256": hashlib.sha256(readme).hexdigest(),
                "rows": None,
            }
        )
        entries.sort(key=lambda entry: entry["file"])
    manifest = {
        "task": "01A-79",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        **provenance,
        "packaging_commit": git_commit(),
        "processed_dir": str(directory),
        "files": entries,
        "total_bytes": sum(e["bytes"] for e in entries),
    }
    if write:
        _publish(_manifest_contents(manifest))
        print(f"manifest written: {len(entries)} files -> {MANIFEST_MD}")
    return manifest


def _manifest_contents(manifest):
    lines = [
        "# Processed artefacts manifest (Sprint 2, task 01A-79)",
        "",
        (
            f"Generated {manifest['generated_at']} from pipeline commit "
            f"`{manifest['pipeline_commit']}` (producer declaration). "
            f"Packaging commit `{manifest['packaging_commit']}`. "
            f"Source folder `{manifest['processed_dir']}`. "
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
    for e in manifest["files"]:
        rows = "" if e["rows"] is None else f"{e['rows']:,}"
        lines.append(f"| `{e['file']}` | {e['bytes']:,} | {rows} | `{e['sha256']}` |")
    return {
        MANIFEST_JSON: (json.dumps(manifest, indent=2) + "\n").encode(),
        MANIFEST_MD: ("\n".join(lines) + "\n").encode(),
    }


def _entries(manifest):
    if (
        not isinstance(manifest, dict)
        or not isinstance(manifest.get("files"), list)
        or not manifest["files"]
    ):
        raise ValueError("manifest requires a nonempty files list")
    validate_provenance(manifest)
    names = set()
    for entry in manifest["files"]:
        if not isinstance(entry, dict):
            raise ValueError("manifest entry must be an object")
        name = entry.get("file")
        if not isinstance(name, str) or not name or "\\" in name:
            raise ValueError("invalid manifest filename")
        path = Path(name)
        if path.is_absolute() or any(
            part in ("", ".", "..") for part in name.split("/")
        ):
            raise ValueError("manifest paths must be normalized and relative")
        if path.name in SKIP:
            raise ValueError("ignored files cannot be manifest entries")
        if name in names:
            raise ValueError("duplicate manifest filename")
        names.add(name)
        if type(entry.get("bytes")) is not int or entry["bytes"] < 0:
            raise ValueError("manifest bytes must be a nonnegative integer")
        digest = entry.get("sha256")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("invalid manifest SHA256")
        rows = entry.get("rows")
        if rows is not None and (type(rows) is not int or rows < 0):
            raise ValueError("manifest rows must be null or a nonnegative integer")
    if type(manifest.get("total_bytes")) is not int or manifest["total_bytes"] != sum(
        e["bytes"] for e in manifest["files"]
    ):
        raise ValueError("manifest total_bytes differs from inventory")
    return manifest["files"]


def verify(
    directory: Path, *, manifest: dict | None = None, readme: bytes | None = None
) -> bool:
    try:
        manifest = _read_json(MANIFEST_JSON) if manifest is None else manifest
        entries = _entries(manifest)
        expected = {e["file"] for e in entries}
        actual = {
            p.relative_to(directory).as_posix()
            for p in directory.rglob("*")
            if p.is_file() and p.name not in SKIP
        }
        if readme is not None:
            actual.add("README.txt")
        ok = directory.is_dir()
        for name in sorted(actual - expected):
            print(f"UNEXPECTED {name}")
            ok = False
        for entry in entries:
            path = directory / entry["file"]
            if path.is_symlink() or not path.resolve().is_relative_to(
                directory.resolve()
            ):
                raise ValueError("manifest file resolves outside root or is a symlink")
            if readme is not None and entry["file"] == "README.txt":
                digest, size = hashlib.sha256(readme).hexdigest(), len(readme)
            elif path.is_file():
                digest, size = sha256_of(path), path.stat().st_size
            else:
                print(f"MISSING  {entry['file']}")
                ok = False
                continue
            status = (
                "PASS"
                if digest == entry["sha256"] and size == entry["bytes"]
                else "FAIL"
            )
            ok = ok and status == "PASS"
            print(f"{status:8} {entry['file']}")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"FAIL - invalid manifest or unreadable copy: {exc}")
        return False
    print("ALL PASS" if ok else "FAIL - copy does not match the manifest")
    return ok


def release(directory: Path):
    """Package existing candidate bytes; publish note/manifests only after checks."""
    from src.preprocessing import check_dictionary_coverage as coverage

    dictionary = (ROOT / "docs/data_dictionary/gsa_pvout_processed.md").read_text()
    problems = coverage.check(directory, dictionary, require_records=True)
    if problems:
        raise ValueError("; ".join(problems))
    manifest = build(directory, write=False)
    lines = [
        "Team Aurora - Global Solar Atlas output records (ADR 0002 schema), Sprint 2 processed release",
        f"Packaged {manifest['generated_at']} (task 01A-79).",
        f"Declared producer pipeline commit: {manifest['pipeline_commit']}",
        f"Packaging checkout commit: {manifest['packaging_commit']}",
        f"Dataset version: {manifest['dataset_version']}",
        f"Generation command/configuration: {manifest['generation_command']}",
        f"Producer run evidence: {manifest['run_evidence']}",
        "Producer declarations require independent review; hashes do not prove execution.",
        "Files, sizes, row counts and SHA-256 sums: docs/provenance/processed_manifest.md in the repository.",
        "Record schema: docs/adr/0002-generic-output-schema.md and src/schema/output_record.py.",
        "Field definitions and reading rules: docs/data_dictionary/ in the repository.",
        "Limitations: docs/limitations/gsa_pvout_limitations.md.",
        "",
        "Attribution (required with any value shown to a user):",
        "Obtained from the Global Solar Atlas 2.0, a free, web-based application developed and operated by Solargis s.r.o. on behalf of the World Bank Group, utilizing Solargis data, with funding provided by the Energy Sector Management Assistance Program (ESMAP).",
        "",
        "Row counts (excluding this release note):",
    ]
    lines.extend(
        f"  {e['file']}: {e['rows'] if e['rows'] is not None else 'n/a'} rows, {e['bytes']:,} bytes"
        for e in manifest["files"]
        if e["file"] != "README.txt"
    )
    note = ("\n".join(lines) + "\n").encode()
    manifest = build(directory, readme=note, write=False)
    if not verify(directory, manifest=manifest, readme=note):
        raise ValueError("candidate changed while preparing release")
    _publish({directory / "README.txt": note, **_manifest_contents(manifest)})
    print("Verified release note and manifests published; review before committing.")


def main(argv: list[str]) -> None:
    if len(argv) != 1 or argv[0] not in {"build", "verify", "release"}:
        sys.exit(__doc__)
    if argv[0] in {"build", "release"}:
        try:
            (build if argv[0] == "build" else release)(processed_dir())
        except (OSError, ValueError) as exc:
            sys.exit(f"release failed: {exc}")
    else:
        sys.exit(0 if verify(processed_dir()) else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
