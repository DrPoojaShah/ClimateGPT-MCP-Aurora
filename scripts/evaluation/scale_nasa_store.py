"""Write a copy of the published store scaled to N times the places.

Draft card "Move All MCP Server Data into One Indexed SQLite Store": the
benchmark needs a store with at least 10 times the places to show how the
current readers and the SQLite file behave as the data grows. This writes a
new store folder whose
data file holds the current version's rows ``factor`` times: once unchanged,
then ``factor - 1`` more times with the place renamed ``<place> [copy k]``.
Every other column is kept, so each copy is a full, realistic place (same
years, parameters and values). The original places keep their names, so the
same benchmark calls run against both stores.

The Global Solar Atlas data is scaled the same way into ``<out>/gsa/``: the
records JSON the server serves now and its place roster, each ``factor``
times, with the copies renamed ``<place> [copy k]`` and moved ``k`` times
0.001 degrees east so that every point keeps its own coordinates. The server
reads these when ``GSA_RECORDS_PATH`` and ``GSA_PLACES_PATH`` name them (the
benchmark sets both for a store that has a ``gsa`` folder).

The scaled store is benchmark material only: it is written to ``--out`` and
the source store is opened for reading only. No model request is sent.
``--gsa-only`` adds the ``gsa`` folder to a scaled store written earlier.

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


GSA_FOLDER = "gsa"
GSA_RECORDS_FILE = "gsa_pvout_records.json"
GSA_PLACES_FILE = "pilot-places.csv"


def gsa_sources(store: Path) -> dict | None:
    """The scaled GSA files of a scaled store, or None if it has none."""

    folder = Path(store) / GSA_FOLDER
    if not folder.is_dir():
        return None
    return {
        "gsa_records": folder / GSA_RECORDS_FILE,
        "gsa_places": folder / GSA_PLACES_FILE,
    }


def scale_gsa(out: Path, factor: int) -> dict:
    """Write ``<out>/gsa`` with the served GSA records and roster ``factor`` times."""

    from src.mcp import gsa_pilot_data as gsa

    if factor < 1:
        raise ValueError("factor must be 1 or more")
    folder = Path(out) / GSA_FOLDER
    if folder.exists() or folder.is_symlink():
        raise FileExistsError(f"{folder} already exists")
    records_path = gsa.resolve_records_path()
    if records_path is None:
        raise ValueError("no GSA records JSON to scale")
    payload = json.loads(records_path.read_text(encoding="utf-8"))
    with gsa.pilot_places_path().open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames
        roster = list(reader)

    records, rows = list(payload["records"]), list(roster)
    for copy in range(1, factor):
        shift = round(copy * 0.001, 3)
        for record in payload["records"]:
            scaled = dict(record)
            scaled["record_id"] = f"{record['record_id']}:copy-{copy}"
            if record.get("record_kind") == "point_value":
                scaled["query_lon"] = round(record["query_lon"] + shift, 6)
            elif record.get("area_name"):
                scaled["area_name"] = f"{record['area_name']} [copy {copy}]"
            records.append(scaled)
        for row in roster:
            scaled_row = dict(row)
            scaled_row["place"] = f"{row['place']} [copy {copy}]"
            scaled_row["query_lon"] = repr(round(float(row["query_lon"]) + shift, 6))
            rows.append(scaled_row)

    folder.mkdir(parents=True)
    records_file = folder / GSA_RECORDS_FILE
    records_file.write_text(
        json.dumps({**payload, "records": records}, indent=1) + "\n", encoding="utf-8"
    )
    with (folder / GSA_PLACES_FILE).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    gsa.load_records(records_file)  # every scaled record is a valid record
    return {
        "gsa_records": len(records),
        "gsa_roster_places": len(rows),
        "gsa_records_bytes": records_file.stat().st_size,
        "gsa_scaled_from": records_path.name,
    }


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
    summary.update(scale_gsa(out, factor))
    if sqlite:
        from src.mcp.nasa_power_sqlite import build_sqlite

        manifest = build_sqlite(
            data_path,
            version,
            expected_rows=rows,
            expected_sha256=scaled["sha256"],
            sources=gsa_sources(out),
        )
        summary["sqlite_bytes"] = manifest["sqlite_bytes"]
        summary["sqlite_build_seconds"] = manifest["build_seconds"]
    return summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--store", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--factor", type=int, default=10)
    parser.add_argument(
        "--sqlite", action="store_true", help="also build the SQLite file"
    )
    parser.add_argument(
        "--gsa-only",
        action="store_true",
        help="only add the gsa folder to the scaled store at --out",
    )
    args = parser.parse_args(argv)
    try:
        if args.gsa_only:
            pointer = json.loads((args.out / "current.json").read_text("utf-8"))
            if pointer.get("scale_factor") != args.factor:
                raise ValueError(f"{args.out} is not a store scaled by {args.factor}")
            summary = scale_gsa(args.out, args.factor)
        elif args.store is None:
            raise ValueError("--store is required")
        else:
            summary = scale_store(args.store, args.out, args.factor, args.sqlite)
    except (FileExistsError, ValueError, OSError) as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
