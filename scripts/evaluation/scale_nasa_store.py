"""Write a copy of the published NASA POWER store scaled to N times the places.

Draft card "Move the NASA POWER Store Index to SQLite": the benchmark needs a
store with at least 10 times the places to show how the in-memory index and
the SQLite file behave as the data grows. This writes a new store folder whose
data file holds the current version's rows ``factor`` times: once unchanged,
then ``factor - 1`` more times with the place renamed ``<place> [copy k]``.
Every other column is kept, so each copy is a full, realistic place (same
years, parameters and values). The original places keep their names, so the
same benchmark calls run against both stores.

The scaled store is benchmark material only: it is written to ``--out`` and
the source store is opened for reading only. No model request is sent.

Usage::

    python -m scripts.evaluation.scale_nasa_store \\
        --store /srv/team-aurora/data/nasa_power_sprint3 \\
        --out ~/sqlite-bench/store-x10 --factor 10 --sqlite
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from pathlib import Path


class _HashingWriter:
    """Text file that also hashes the UTF-8 bytes written to it."""

    def __init__(self, handle):
        self.handle = handle
        self.digest = hashlib.sha256()

    def write(self, text: str) -> int:
        self.digest.update(text.encode("utf-8"))
        return self.handle.write(text)


def scale_store(source: Path, out: Path, factor: int, sqlite: bool = False) -> dict:
    """Write the scaled store and return a summary; ``out`` must not exist."""

    if factor < 1:
        raise ValueError("factor must be 1 or more")
    source, out = Path(source), Path(out)
    # Never write into an existing folder: it could be a published store
    # (or the source itself), whose current.json would be replaced.
    if out.exists() or out.is_symlink():
        raise FileExistsError(f"{out} already exists; choose a new folder")
    pointer = json.loads((source / "current.json").read_text(encoding="utf-8"))
    source_data = source / pointer["data_path"]
    version = f"{pointer['dataset_version']}-x{factor}"
    relative = f"versions/{version}/{source_data.name}"
    data_path = out / relative
    out.mkdir(parents=True, exist_ok=False)
    data_path.parent.mkdir(parents=True, exist_ok=False)

    started = time.perf_counter()
    rows = 0
    places = set()
    with data_path.open("w", newline="", encoding="utf-8") as handle:
        hashing = _HashingWriter(handle)
        writer = csv.writer(hashing, lineterminator="\n")
        for copy in range(factor):
            with source_data.open(newline="", encoding="utf-8") as source_handle:
                reader = csv.reader(source_handle)
                header = next(reader)
                place_at = header.index("place")
                if copy == 0:
                    writer.writerow(header)
                for row in reader:
                    if not row:
                        continue
                    if copy:
                        row[place_at] = f"{row[place_at]} [copy {copy}]"
                    places.add(row[place_at])
                    writer.writerow(row)
                    rows += 1
    scaled = {
        **pointer,
        "dataset_version": version,
        "data_path": relative,
        "sha256": hashing.digest.hexdigest(),
        "rows": rows,
        "scaled_from": pointer["dataset_version"],
        "scale_factor": factor,
    }
    (out / "current.json").write_text(json.dumps(scaled, indent=2) + "\n", "utf-8")
    summary = {
        "store": str(out),
        "dataset_version": version,
        "factor": factor,
        "rows": rows,
        "places": len(places),
        "csv_bytes": data_path.stat().st_size,
        "csv_sha256": scaled["sha256"],
        "write_seconds": round(time.perf_counter() - started, 1),
    }
    if sqlite:
        from src.mcp.nasa_power_sqlite import build_sqlite

        manifest = build_sqlite(
            data_path, version, expected_rows=rows, expected_sha256=scaled["sha256"]
        )
        summary["sqlite_bytes"] = manifest["sqlite_bytes"]
        summary["sqlite_build_seconds"] = manifest["build_seconds"]
    return summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--factor", type=int, default=10)
    parser.add_argument(
        "--sqlite", action="store_true", help="also build the SQLite file"
    )
    args = parser.parse_args(argv)
    try:
        summary = scale_store(args.store, args.out, args.factor, args.sqlite)
    except (FileExistsError, ValueError) as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
