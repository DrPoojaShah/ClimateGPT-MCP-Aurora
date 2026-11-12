"""Offline replay of every stored NASA POWER tool call (01A-219).

Reads the executed tool calls stored in runner evidence files (pilot, smoke
test, robustness and other campaign evidence), keeps the NASA POWER calls, and
replays each distinct call (tool name plus arguments) through the MCP server's
``call_tool`` twice against the same published store:

1. with ``NASA_POWER_INDEX=off``: the reader used before 01A-219, which scans
   the whole CSV;
2. with the in-memory index (the 01A-219 default).

The two results must be identical (``isError`` and the full structured
content, compared as canonical JSON). Where a stored call was made against the
same dataset version as the replay store, the replayed result is also compared
with the stored ``mcp_result``; a difference there can come from later
output-format changes (01A-176, 01A-178), so it is reported but is not the
criterion. No model request is sent and nothing is written to the store.

Usage::

    NASA_POWER_STORE=/srv/team-aurora/data/nasa_power_sprint3 \\
        python -m scripts.evaluation.replay_nasa_tool_calls --out OUT.json
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NASA_TOOLS = (
    "get_nasa_power_daily_solar_and_weather_at_location",
    "get_nasa_power_seasonal_cycle_at_location",
    "compare_nasa_power_periods_at_location",
)
# Evidence with stored executed NASA POWER calls (steps files repeat these).
DEFAULT_EVIDENCE = (
    "docs/evaluation/01A-153/pilot-mcp-2026-10-15.json",
    "docs/evaluation/01A-153/pilot-mcp-2026-10-15-full.json",
    "docs/evaluation/01A-153/pilot-mcp-2026-10-16-symlink.json",
    "docs/evaluation/01A-211/pilot-mcp-2026-10-28-local.json",
    "docs/evaluation/01A-211/pilot-mcp-2026-10-28-local-run2.json",
    "docs/evaluation/01A-211/pilot-mcp-2026-10-28-local-run3-c317a30.json",
    "docs/evaluation/01A-211/pilot-mcp-2026-10-29-vm-c317a30.json",
    "docs/evaluation/01A-211/current-main-3q-2026-10-27.json",
    "docs/evaluation/01A-170/smoke-test-2026-10-31/smoke-20261031-mcp.json",
    "docs/evaluation/01A-170/smoke-test-2026-10-31/smoke-20261031-mcp-tool3.json",
    "docs/evaluation/01A-180/climategpt-mcp-2026-10-30.json",
    "docs/evaluation/01A-180/climategpt-mcp-broken-store-2026-10-30.json",
    "docs/evaluation/01A-180/mcp-direct-2026-10-30.json",
    "docs/evaluation/01A-169/dry-run-mcp-2026-10-27-evidence.json",
    "docs/evaluation/01A-176/three-question-dry-run-initial-2026-10-27.json",
    "docs/evaluation/01A-176/three-question-dry-run-final-2026-10-27.json",
    "docs/evaluation/01A-204/B026-retry-evidence.json",
    "docs/evaluation/01A-204/pending-14-evidence-part1.json",
    "docs/evaluation/01A-204/pending-14-evidence-part2.json",
)


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def stored_calls(path: Path) -> list[dict]:
    """Executed NASA POWER calls in one evidence file.

    Runner evidence stores each call with its full result (``mcp_result``);
    the 01A-180 direct MCP checks store the tool, arguments and a summary of
    the outcome only (``mcp_result`` is then None).
    """

    evidence = json.loads(path.read_text(encoding="utf-8"))
    calls = []
    for result in evidence.get("results", []):
        if result.get("tool") in NASA_TOOLS:
            calls.append(
                {
                    "question": result.get("scenario"),
                    "repeat": result.get("repeat"),
                    "name": result["tool"],
                    "arguments": result.get("arguments") or {},
                    "mcp_is_error": (result.get("observed") or {}).get("is_error"),
                    "mcp_result": None,
                }
            )
        for call in result.get("tool_calls", []):
            if call.get("name") in NASA_TOOLS and "mcp_result" in call:
                calls.append(
                    {
                        "question": result.get("id"),
                        "repeat": result.get("repeat"),
                        "name": call["name"],
                        "arguments": call.get("arguments") or {},
                        "mcp_is_error": call.get("mcp_is_error"),
                        "mcp_result": call["mcp_result"],
                    }
                )
    return calls


def _dataset_version(result) -> str | None:
    text = canonical(result)
    marker = '"dataset_version":"'
    at = text.find(marker)
    if at < 0:
        return None
    return text[at + len(marker) : text.index('"', at + len(marker))]


def daily_values(result) -> list | None:
    """(layer, date, value, status) of a daily result in either output layout.

    The compact layout (01A-176) has ``series.parameter_series[].values``;
    earlier evidence has one full record per day in ``series.records``.
    """

    series = (result or {}).get("series") if isinstance(result, dict) else None
    if not isinstance(series, dict):
        return None
    if "parameter_series" in series:
        return sorted(
            (block["layer"], row[0], row[1], row[2])
            for block in series["parameter_series"]
            for row in block["values"]
        )
    if "records" in series:
        return sorted(
            (r["layer"], r["period_start"], r["value"], r["status"])
            for r in series["records"]
        )
    return None


def replay(name: str, arguments: dict, index: bool) -> tuple[bool, dict, float]:
    import src.mcp.nasa_power_index as nindex
    from src.mcp.server import server

    os.environ[nindex.INDEX_ENV] = "on" if index else "off"
    started = time.perf_counter()
    result = asyncio.run(server.call_tool(name, arguments))
    elapsed = time.perf_counter() - started
    return bool(result.is_error), result.structured_content, elapsed


def _git(*args) -> str | None:
    try:
        return subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("evidence", nargs="*", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    os.environ.pop("NASA_POWER_RESULT_CACHE", None)  # replay every call for real
    import src.mcp.nasa_power_index as nindex
    from src.mcp.nasa_power_data import load_pointer, resolve_store

    store = resolve_store()
    pointer = load_pointer(store)
    files = [ROOT / p for p in DEFAULT_EVIDENCE] if not args.evidence else args.evidence

    distinct: dict[str, dict] = {}
    per_file = []
    for path in files:
        calls = stored_calls(path)
        per_file.append({"file": str(path.relative_to(ROOT)), "nasa_calls": len(calls)})
        for call in calls:
            key = canonical([call["name"], call["arguments"]])
            entry = distinct.setdefault(
                key,
                {"name": call["name"], "arguments": call["arguments"], "stored": []},
            )
            entry["stored"].append(
                {
                    "file": str(path.relative_to(ROOT)),
                    "question": call["question"],
                    "repeat": call["repeat"],
                    "mcp_is_error": call["mcp_is_error"],
                    "dataset_version": _dataset_version(call["mcp_result"]),
                    "sha256": hashlib.sha256(
                        canonical(call["mcp_result"]).encode()
                    ).hexdigest(),
                    "daily_values": daily_values(call["mcp_result"]),
                }
            )

    rows, mismatches = [], 0
    old_seconds = new_seconds = 0.0
    for number, entry in enumerate(distinct.values(), 1):
        old_error, old, old_time = replay(entry["name"], entry["arguments"], False)
        new_error, new, new_time = replay(entry["name"], entry["arguments"], True)
        old_seconds += old_time
        new_seconds += new_time
        identical = old_error == new_error and canonical(old) == canonical(new)
        mismatches += not identical
        replay_hash = hashlib.sha256(canonical(new).encode()).hexdigest()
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
                "identical_old_reader_and_index": identical,
                "is_error": new_error,
                "reason": (new or {}).get("reason"),
                "result_sha256": replay_hash,
                "old_reader_seconds": round(old_time, 4),
                "index_seconds": round(new_time, 4),
                "stored_same_version": len(same_version),
                "stored_same_version_identical": sum(
                    s["sha256"] == replay_hash for s in same_version
                ),
                "stored_same_version_same_values": sum(
                    s["sha256"] == replay_hash
                    or (
                        s["daily_values"] is not None
                        and s["daily_values"] == daily_values(new)
                    )
                    for s in same_version
                ),
                "stored": [
                    {k: v for k, v in s.items() if k != "daily_values"}
                    for s in entry["stored"]
                ],
            }
        )
        print(
            "%3d/%d %s %s old %.2fs index %.3fs"
            % (
                number,
                len(distinct),
                "OK " if identical else "DIFF",
                entry["name"].replace("_at_location", ""),
                old_time,
                new_time,
            ),
            flush=True,
        )

    same = [r for r in rows if r["stored_same_version"]]
    report = {
        "task": "01A-219",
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
        "index_builds": nindex.index_stats()["builds"],
        "files": per_file,
        "summary": {
            "stored_nasa_calls": sum(f["nasa_calls"] for f in per_file),
            "distinct_calls": len(rows),
            "identical_old_reader_and_index": len(rows) - mismatches,
            "different": mismatches,
            "by_tool": {
                tool: sum(r["name"] == tool for r in rows) for tool in NASA_TOOLS
            },
            "errors_or_status_replayed": sum(
                r["is_error"] or r["reason"] is not None for r in rows
            ),
            "old_reader_seconds_total": round(old_seconds, 1),
            "index_seconds_total": round(new_seconds, 2),
            "stored_at_this_version": {
                "distinct_calls": len(same),
                "identical_to_stored_result": sum(
                    r["stored_same_version_identical"] == r["stored_same_version"]
                    for r in same
                ),
                "same_values_as_stored_result": sum(
                    r["stored_same_version_same_values"] == r["stored_same_version"]
                    for r in same
                ),
            },
        },
        "calls": rows,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    return 0 if mismatches == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
