"""Offline replay of every stored NASA POWER tool call: index against SQLite.

Draft card "Move the NASA POWER Store Index to SQLite". Uses the 01A-219
replay set (``scripts/evaluation/replay_nasa_tool_calls.py``: every executed
NASA POWER call stored in the pilot, smoke test, robustness and other campaign
evidence) and replays each distinct call (tool name plus arguments) through
the MCP server's ``call_tool`` twice against the same published store:

1. with the in-memory index (01A-219, the current default);
2. with ``NASA_POWER_SQLITE=on``: the read-only SQLite file of that version.

The two results must be identical: ``isError``, the full structured content
(compared as canonical JSON) and the text content. The replay also proves the
SQLite pass was really answered by SQLite: it fails if the SQLite file is
missing, if any call fell back to the in-memory index, or if the in-memory
index was built during the SQLite pass. Where a stored call was made against
the same dataset version as the replay store, the replayed result is also
compared with the stored ``mcp_result`` (reported, not the criterion). No
model request is sent and nothing is written to the store.

Usage::

    python -m src.mcp.nasa_power_sqlite build --store "$NASA_POWER_STORE"
    NASA_POWER_STORE=/srv/team-aurora/data/nasa_power_sprint3 \\
        python -m scripts.evaluation.replay_nasa_sqlite --out OUT.json
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import hashlib
import json
import os
import platform
import sys
import time
from pathlib import Path

from scripts.evaluation.replay_nasa_tool_calls import (
    DEFAULT_EVIDENCE,
    NASA_TOOLS,
    ROOT,
    _dataset_version,
    _git,
    canonical,
    stored_calls,
)


def call(name: str, arguments: dict) -> tuple[dict, float]:
    from src.mcp.server import server

    started = time.perf_counter()
    result = asyncio.run(server.call_tool(name, arguments))
    elapsed = time.perf_counter() - started
    return (
        {
            "is_error": bool(result.is_error),
            "structured": result.structured_content,
            "text": [getattr(item, "text", None) for item in result.content],
        },
        elapsed,
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("evidence", nargs="*", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    os.environ.pop("NASA_POWER_RESULT_CACHE", None)  # replay every call for real
    import src.mcp.nasa_power_index as nindex
    import src.mcp.nasa_power_sqlite as nsqlite
    from src.mcp.nasa_power_data import load_pointer, resolve_store

    store = resolve_store()
    pointer = load_pointer(store)
    data_path = store / pointer["data_path"]
    sqlite_file = nsqlite.sqlite_path(data_path)
    if not sqlite_file.is_file():
        print(f"no SQLite file for the current version: {sqlite_file}", file=sys.stderr)
        return 2
    verification = nsqlite.verify_sqlite(data_path, pointer["dataset_version"])
    manifest = json.loads(nsqlite.manifest_path(sqlite_file).read_text("utf-8"))
    files = [ROOT / p for p in DEFAULT_EVIDENCE] if not args.evidence else args.evidence

    distinct: dict[str, dict] = {}
    per_file = []
    for path in files:
        calls = stored_calls(path)
        per_file.append({"file": str(path.relative_to(ROOT)), "nasa_calls": len(calls)})
        for stored in calls:
            key = canonical([stored["name"], stored["arguments"]])
            entry = distinct.setdefault(
                key,
                {
                    "name": stored["name"],
                    "arguments": stored["arguments"],
                    "stored": [],
                },
            )
            entry["stored"].append(
                {
                    "file": str(path.relative_to(ROOT)),
                    "mcp_is_error": stored["mcp_is_error"],
                    "dataset_version": _dataset_version(stored["mcp_result"]),
                    "sha256": hashlib.sha256(
                        canonical(stored["mcp_result"]).encode()
                    ).hexdigest(),
                }
            )
    entries = list(distinct.values())

    # Pass 1: the in-memory index (SQLite off).
    os.environ[nindex.INDEX_ENV] = "on"
    os.environ[nsqlite.SQLITE_ENV] = "off"
    nindex.clear_index()
    nsqlite.close_sqlite()
    index_seconds = 0.0
    for entry in entries:
        entry["index"], elapsed = call(entry["name"], entry["arguments"])
        entry["index_seconds"] = elapsed
        index_seconds += elapsed
    index_pass = {"index": nindex.index_stats(), "sqlite": nsqlite.sqlite_stats()}

    # Pass 2: SQLite. The in-memory index is dropped first, so any use of it
    # here would show up as a build.
    os.environ[nsqlite.SQLITE_ENV] = "on"
    nindex.clear_index()
    nsqlite.close_sqlite()
    sqlite_seconds = 0.0
    for entry in entries:
        served_before = nsqlite.sqlite_stats()["served"]
        entry["sqlite"], elapsed = call(entry["name"], entry["arguments"])
        entry["sqlite_seconds"] = elapsed
        entry["sqlite_reads"] = nsqlite.sqlite_stats()["served"] - served_before
        sqlite_seconds += elapsed
    sqlite_pass = {"index": nindex.index_stats(), "sqlite": nsqlite.sqlite_stats()}

    rows, mismatches = [], 0
    for number, entry in enumerate(entries, 1):
        old, new = entry["index"], entry["sqlite"]
        same_error = old["is_error"] == new["is_error"]
        same_structured = canonical(old["structured"]) == canonical(new["structured"])
        same_text = old["text"] == new["text"]
        identical = same_error and same_structured and same_text
        mismatches += not identical
        replay_hash = hashlib.sha256(canonical(new["structured"]).encode()).hexdigest()
        same_version = [
            s
            for s in entry["stored"]
            if s["dataset_version"] == pointer["dataset_version"]
        ]
        rows.append(
            {
                "name": entry["name"],
                "arguments": entry["arguments"],
                "stored_calls": len(entry["stored"]),
                "identical_index_and_sqlite": identical,
                "same_is_error": same_error,
                "same_structured_content": same_structured,
                "same_text_content": same_text,
                "is_error": new["is_error"],
                "reason": (new["structured"] or {}).get("reason"),
                "result_sha256": replay_hash,
                "index_result_sha256": hashlib.sha256(
                    canonical(old["structured"]).encode()
                ).hexdigest(),
                "index_seconds": round(entry["index_seconds"], 4),
                "sqlite_seconds": round(entry["sqlite_seconds"], 4),
                "sqlite_reads": entry["sqlite_reads"],
                "stored_same_version": len(same_version),
                "stored_same_version_identical": sum(
                    s["sha256"] == replay_hash for s in same_version
                ),
            }
        )
        print(
            "%3d/%d %s %s index %.3fs sqlite %.3fs"
            % (
                number,
                len(entries),
                "OK " if identical else "DIFF",
                entry["name"].replace("_at_location", ""),
                entry["index_seconds"],
                entry["sqlite_seconds"],
            ),
            flush=True,
        )

    served_by_sqlite = (
        sqlite_pass["sqlite"]["served"] > 0
        and sqlite_pass["sqlite"]["fallbacks"] == 0
        and sqlite_pass["index"]["builds"] == 0
        and index_pass["sqlite"]["served"] == 0
    )
    same = [r for r in rows if r["stored_same_version"]]
    report = {
        "task": "draft card: SQLite index for the NASA POWER store",
        "description": __doc__.split("Usage::")[0].strip(),
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "commit": _git("rev-parse", "HEAD"),
        "tracked_files_clean": _git("status", "--porcelain", "--untracked-files=no")
        == "",
        "host": {
            "os": platform.system(),
            "machine": platform.machine(),
            "node": platform.node(),
            "python": platform.python_version(),
        },
        "store": {
            "dataset_version": pointer["dataset_version"],
            "rows": pointer.get("rows"),
            "sha256": pointer.get("sha256"),
        },
        "sqlite_file": {
            "name": sqlite_file.name,
            "rows": manifest.get("rows"),
            "sqlite_sha256": manifest.get("sqlite_sha256"),
            "source_csv_sha256": manifest.get("source_csv_sha256"),
            "verified_against_csv": verification["ok"],
            "checks": verification["checks"],
        },
        "index_pass": index_pass,
        "sqlite_pass": sqlite_pass,
        "files": per_file,
        "summary": {
            "stored_nasa_calls": sum(f["nasa_calls"] for f in per_file),
            "distinct_calls": len(rows),
            "identical_index_and_sqlite": len(rows) - mismatches,
            "different": mismatches,
            "sqlite_pass_served_by_sqlite_only": served_by_sqlite,
            "calls_that_read_sqlite": sum(r["sqlite_reads"] > 0 for r in rows),
            "by_tool": {
                tool: sum(r["name"] == tool for r in rows) for tool in NASA_TOOLS
            },
            "errors_or_status_replayed": sum(
                r["is_error"] or r["reason"] is not None for r in rows
            ),
            "index_seconds_total": round(index_seconds, 2),
            "sqlite_seconds_total": round(sqlite_seconds, 2),
            "stored_at_this_version": {
                "distinct_calls": len(same),
                "identical_to_stored_result": sum(
                    r["stored_same_version_identical"] == r["stored_same_version"]
                    for r in same
                ),
            },
        },
        "calls": rows,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    ok = mismatches == 0 and served_by_sqlite and verification["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
