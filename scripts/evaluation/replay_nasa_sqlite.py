"""Offline replay of every stored tool call: current readers against SQLite.

Draft card "Move All MCP Server Data into One Indexed SQLite Store". Takes
every executed MCP tool call stored in the project's evaluation evidence, for
every tool: the 01A-219 replay set (``scripts/evaluation/replay_nasa_tool_calls.py``)
and every other evidence file under ``docs/evaluation`` that stores executed
calls, which adds the Global Solar Atlas and discovery tool calls. Each
distinct call (tool name plus arguments) is replayed through the MCP server's
``call_tool`` twice against the same published store:

1. with the current readers (the default): the in-memory index for NASA POWER
   (01A-219) and the file readers for Global Solar Atlas data;
2. with ``NASA_POWER_SQLITE=on``: the read-only SQLite store of that version.

The two results must be identical: ``isError``, the full structured content
(compared as canonical JSON) and the text content. The advertised tool list
(``list_tools``, which carries the place lists) is compared the same way. The
replay also proves the SQLite pass was really answered by SQLite: it fails if
the SQLite file is missing, if any lookup fell back, if the in-memory index
was built, or if a GSA file reader ran during the SQLite pass. A stored call
to a tool the server no longer offers is counted and skipped. Where a stored
call was made against the same dataset version as the replay store, the
replayed result is also compared with the stored ``mcp_result`` (reported, not
the criterion). No model request is sent and nothing is written to the store.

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
)

OWN_EVIDENCE = "docs/evaluation/draft-sqlite-nasa-index"


def family(name: str) -> str:
    if name in NASA_TOOLS:
        return "nasa_power"
    if "global_solar_atlas" in name:
        return "global_solar_atlas"
    return "discovery"


def stored_tool_calls(path: Path) -> list[dict]:
    """Executed MCP tool calls stored in one evidence file, for every tool.

    Runner evidence stores each call with its full result (``mcp_result``);
    the 01A-180 direct MCP checks store the tool, its arguments and a summary
    of the outcome (``mcp_result`` is then None).
    """

    try:
        evidence = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    results = evidence.get("results") if isinstance(evidence, dict) else None
    calls = []
    for result in results if isinstance(results, list) else []:
        if not isinstance(result, dict):
            continue
        if isinstance(result.get("tool"), str) and "arguments" in result:
            calls.append(
                {
                    "name": result["tool"],
                    "arguments": result.get("arguments") or {},
                    "mcp_is_error": (result.get("observed") or {}).get("is_error"),
                    "mcp_result": None,
                }
            )
        for call in result.get("tool_calls") or []:
            if (
                isinstance(call, dict)
                and isinstance(call.get("name"), str)
                and "mcp_result" in call
            ):
                calls.append(
                    {
                        "name": call["name"],
                        "arguments": call.get("arguments") or {},
                        "mcp_is_error": call.get("mcp_is_error"),
                        "mcp_result": call["mcp_result"],
                    }
                )
    return calls


def evidence_files() -> list[Path]:
    """The 01A-219 set first, then every other evidence file with stored calls."""

    files = [ROOT / name for name in DEFAULT_EVIDENCE]
    for path in sorted((ROOT / "docs/evaluation").rglob("*.json")):
        relative = path.relative_to(ROOT).as_posix()
        if path in files or relative.startswith(OWN_EVIDENCE):
            continue
        if stored_tool_calls(path):
            files.append(path)
    return files


def tool_list() -> str:
    from src.mcp.server import server

    tools = asyncio.run(server.list_tools())
    return canonical([tool.model_dump(mode="json") for tool in tools])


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
    import src.mcp.gsa_pilot_data as gsa
    import src.mcp.nasa_power_index as nindex
    import src.mcp.nasa_power_sqlite as nsqlite
    from src.mcp.nasa_power_data import load_pointer, resolve_store
    from src.mcp.server import server

    store = resolve_store()
    pointer = load_pointer(store)
    data_path = store / pointer["data_path"]
    sqlite_file = nsqlite.sqlite_path(data_path)
    if not sqlite_file.is_file():
        print(f"no SQLite file for the current version: {sqlite_file}", file=sys.stderr)
        return 2
    verification = nsqlite.verify_sqlite(data_path, pointer["dataset_version"])
    manifest = json.loads(nsqlite.manifest_path(sqlite_file).read_text("utf-8"))
    files = evidence_files() if not args.evidence else args.evidence
    offered = {tool.name for tool in asyncio.run(server.list_tools())}

    distinct: dict[str, dict] = {}
    per_file = []
    not_offered: dict[str, int] = {}
    for path in files:
        calls = stored_tool_calls(path)
        counts: dict[str, int] = {}
        for stored in calls:
            if stored["name"] not in offered:
                not_offered[stored["name"]] = not_offered.get(stored["name"], 0) + 1
                continue
            counts[family(stored["name"])] = counts.get(family(stored["name"]), 0) + 1
            key = canonical([stored["name"], stored["arguments"]])
            entry = distinct.setdefault(
                key,
                {
                    "name": stored["name"],
                    "arguments": stored["arguments"],
                    "stored": [],
                    "in_01A_219_set": False,
                },
            )
            if str(path.relative_to(ROOT)) in DEFAULT_EVIDENCE:
                entry["in_01A_219_set"] = stored["name"] in NASA_TOOLS
            entry["stored"].append(
                {
                    "dataset_version": _dataset_version(stored["mcp_result"]),
                    "sha256": hashlib.sha256(
                        canonical(stored["mcp_result"]).encode()
                    ).hexdigest(),
                }
            )
        per_file.append(
            {
                "file": str(path.relative_to(ROOT)),
                "in_01A_219_set": str(path.relative_to(ROOT)) in DEFAULT_EVIDENCE,
                "stored_calls": counts,
            }
        )
    entries = list(distinct.values())

    def reset():
        nindex.clear_index()
        nsqlite.close_sqlite()
        for name in gsa.FILE_READS:
            gsa.FILE_READS[name] = 0

    # Pass 1: the current readers (SQLite off).
    os.environ[nindex.INDEX_ENV] = "on"
    os.environ[nsqlite.SQLITE_ENV] = "off"
    reset()
    current_tools = tool_list()
    current_seconds = 0.0
    for entry in entries:
        entry["current"], elapsed = call(entry["name"], entry["arguments"])
        entry["current_seconds"] = elapsed
        current_seconds += elapsed
    current_pass = {
        "index": nindex.index_stats(),
        "sqlite": nsqlite.sqlite_stats(),
        "gsa_file_reads": dict(gsa.FILE_READS),
    }

    # Pass 2: SQLite. The in-memory index and the file-read counters are
    # reset first, so any use of the current readers here would show up.
    os.environ[nsqlite.SQLITE_ENV] = "on"
    reset()
    sqlite_tools = tool_list()
    sqlite_seconds = 0.0
    for entry in entries:
        served_before = nsqlite.sqlite_stats()["served"]
        entry["sqlite"], elapsed = call(entry["name"], entry["arguments"])
        entry["sqlite_seconds"] = elapsed
        entry["sqlite_reads"] = nsqlite.sqlite_stats()["served"] - served_before
        sqlite_seconds += elapsed
    sqlite_pass = {
        "index": nindex.index_stats(),
        "sqlite": nsqlite.sqlite_stats(),
        "gsa_file_reads": dict(gsa.FILE_READS),
    }

    rows, mismatches = [], 0
    for number, entry in enumerate(entries, 1):
        old, new = entry["current"], entry["sqlite"]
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
        structured = new["structured"] if isinstance(new["structured"], dict) else {}
        rows.append(
            {
                "name": entry["name"],
                "family": family(entry["name"]),
                "arguments": entry["arguments"],
                "stored_calls": len(entry["stored"]),
                "in_01A_219_replay_set": entry["in_01A_219_set"],
                "identical_current_and_sqlite": identical,
                "same_is_error": same_error,
                "same_structured_content": same_structured,
                "same_text_content": same_text,
                "is_error": new["is_error"],
                "reason": structured.get("reason"),
                "result_sha256": replay_hash,
                "current_result_sha256": hashlib.sha256(
                    canonical(old["structured"]).encode()
                ).hexdigest(),
                "current_seconds": round(entry["current_seconds"], 4),
                "sqlite_seconds": round(entry["sqlite_seconds"], 4),
                "sqlite_reads": entry["sqlite_reads"],
                "stored_same_version": len(same_version),
                "stored_same_version_identical": sum(
                    s["sha256"] == replay_hash for s in same_version
                ),
            }
        )
        if not identical or number % 50 == 0 or number == len(entries):
            print(
                "%4d/%d %s %s"
                % (number, len(entries), "OK " if identical else "DIFF", entry["name"]),
                flush=True,
            )

    served_by_sqlite = (
        sqlite_pass["sqlite"]["served"] > 0
        and sqlite_pass["sqlite"]["fallbacks"] == 0
        and sqlite_pass["index"]["builds"] == 0
        and sum(sqlite_pass["gsa_file_reads"].values()) == 0
        and current_pass["sqlite"]["served"] == 0
    )
    same_tools = current_tools == sqlite_tools
    families = sorted({r["family"] for r in rows})
    same = [r for r in rows if r["stored_same_version"]]
    report = {
        "task": "draft card: all MCP server data in one indexed SQLite store",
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
        "gsa_source": gsa.data_source()["kind"],
        "sqlite_file": {
            "name": sqlite_file.name,
            "rows": manifest.get("rows"),
            "tables": manifest.get("tables"),
            "sources": {
                name: {key: entry.get(key) for key in ("file", "sha256", "stored")}
                for name, entry in (manifest.get("sources") or {}).items()
            },
            "sqlite_sha256": manifest.get("sqlite_sha256"),
            "source_csv_sha256": manifest.get("source_csv_sha256"),
            "verified": verification["ok"],
            "checks": verification["checks"],
        },
        "current_pass": current_pass,
        "sqlite_pass": sqlite_pass,
        "tool_list": {
            "identical_current_and_sqlite": same_tools,
            "sha256": hashlib.sha256(sqlite_tools.encode()).hexdigest(),
        },
        "files": per_file,
        "summary": {
            "evidence_files": len(per_file),
            "stored_calls": sum(len(e["stored"]) for e in entries),
            "stored_calls_to_tools_no_longer_offered": not_offered,
            "distinct_calls": len(rows),
            "identical_current_and_sqlite": len(rows) - mismatches,
            "different": mismatches,
            "tool_list_identical": same_tools,
            "of_which_01A_219_replay_set": {
                "distinct_calls": sum(r["in_01A_219_replay_set"] for r in rows),
                "identical": sum(
                    r["in_01A_219_replay_set"] and r["identical_current_and_sqlite"]
                    for r in rows
                ),
            },
            "sqlite_pass_served_by_sqlite_only": served_by_sqlite,
            "by_family": {
                name: {
                    "stored_calls": sum(
                        r["stored_calls"] for r in rows if r["family"] == name
                    ),
                    "distinct_calls": sum(r["family"] == name for r in rows),
                    "identical": sum(
                        r["family"] == name and r["identical_current_and_sqlite"]
                        for r in rows
                    ),
                    "calls_that_read_sqlite": sum(
                        r["family"] == name and r["sqlite_reads"] > 0 for r in rows
                    ),
                    "errors_or_status_replayed": sum(
                        r["family"] == name
                        and (r["is_error"] or r["reason"] is not None)
                        for r in rows
                    ),
                }
                for name in families
            },
            "by_tool": {
                tool: sum(r["name"] == tool for r in rows)
                for tool in sorted({r["name"] for r in rows})
            },
            "current_seconds_total": round(current_seconds, 2),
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
    ok = mismatches == 0 and same_tools and served_by_sqlite and verification["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
