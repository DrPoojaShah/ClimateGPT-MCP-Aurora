"""NASA POWER store: in-memory index against the SQLite file (draft card).

Same method as 01A-219 section 5 (``scripts/evaluation/nasa_index_benchmark.py``):
offline, the team MCP server's NASA POWER tools are called against a published
store, and no model request is sent. Each mode runs in a fresh Python process
so that its cold start and peak memory are measured on their own:

* ``index``: the in-memory index (01A-219, the current default). The first
  NASA POWER call builds the index of the whole data file; later calls are
  warm.
* ``sqlite``: ``NASA_POWER_SQLITE=on``. The first call opens the read-only
  SQLite file of the current version; later calls are warm.
* ``load``: the cold load on its own, three times: ``StoreIndex.build`` for
  the index and ``SqliteStore.open`` for SQLite.
* ``stdio``: the server started over stdio exactly as the runner starts it
  (``open_mcp_session``), for both readers: the time to start and list the
  tools, then each ``call_tool`` round trip, first and warm.

The three numbers reported for each reader are:

* **cold start**: seconds from a new process to its first NASA POWER answer
  (in process: importing the server plus the first call; over stdio: starting
  the server and listing its tools plus the first call);
* **warm call time**: the median of 20 repeated calls, for each of the five
  01A-219 benchmark calls;
* **peak memory**: the process high-water mark (``VmHWM`` on Linux,
  ``ru_maxrss`` elsewhere) after all calls.

Run it once against the published store and once against a store scaled to at
least 10 times the places (``scripts/evaluation/scale_nasa_store.py``); the
SQLite file must already be built for both.

Usage::

    NASA_POWER_STORE=/srv/team-aurora/data/nasa_power_sprint3 \\
        python -m scripts.evaluation.nasa_sqlite_benchmark --out OUT.json
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

from scripts.evaluation.nasa_index_benchmark import (
    CALLS,
    ROOT,
    _call,
    _git,
    _stats,
    peak_memory_mib,
)

SQLITE_ENV = "NASA_POWER_SQLITE"
INDEX_ENV = "NASA_POWER_INDEX"
RESULT_CACHE_ENV = "NASA_POWER_RESULT_CACHE"
WARM_CALLS = 20


def child(mode: str, repeats: int) -> dict:
    """One mode in this (fresh) process; the caller set the environment."""

    process_started = time.perf_counter()
    import src.mcp.nasa_power_index as nindex
    import src.mcp.nasa_power_sqlite as nsqlite
    from src.mcp.nasa_power_data import load_pointer, resolve_store
    from src.mcp.server import server

    import_seconds = time.perf_counter() - process_started
    store = resolve_store()
    pointer = load_pointer(store)
    data_path = store / pointer["data_path"]
    out = {
        "mode": mode,
        "settings": {
            INDEX_ENV: os.environ.get(INDEX_ENV),
            SQLITE_ENV: os.environ.get(SQLITE_ENV),
        },
        "import_seconds": round(import_seconds, 3),
        "peak_memory_after_import_mib": peak_memory_mib(),
        "store": {
            "dataset_version": pointer["dataset_version"],
            "rows": pointer.get("rows"),
            "csv_bytes": data_path.stat().st_size,
        },
    }

    if mode == "load":
        builds, opens = [], []
        for _ in range(repeats):
            started = time.perf_counter()
            index = nindex.StoreIndex.build(data_path)
            builds.append(time.perf_counter() - started)
            del index
        out["peak_memory_after_index_build_mib"] = peak_memory_mib()
        for _ in range(repeats):
            started = time.perf_counter()
            opened = nsqlite.SqliteStore.open(
                nsqlite.sqlite_path(data_path), pointer["dataset_version"]
            )
            opens.append(time.perf_counter() - started)
            out["query_plan"] = opened.query_plan()
            opened.close()
        out["index_build_seconds"] = _stats(builds)
        out["sqlite_open_seconds"] = _stats(opens)
        return out

    out["calls"] = {}
    first = True
    for label, (name, arguments) in CALLS.items():
        cold = _call(server, name, arguments)
        if first:
            out["cold_start_seconds"] = round(time.perf_counter() - process_started, 3)
            out["peak_memory_after_first_call_mib"] = peak_memory_mib()
        warm = [_call(server, name, arguments) for _ in range(WARM_CALLS)]
        out["calls"][label] = {
            "first_call_seconds": round(cold, 4),
            "first_call_of_the_process": first,
            "warm": _stats(warm),
        }
        first = False
    out["index_stats"] = nindex.index_stats()
    out["sqlite_stats"] = nsqlite.sqlite_stats()
    if mode == "index":
        index = nindex.get_index(data_path, pointer["dataset_version"])
        out["index_memory_estimate_mib"] = round(index.memory_bytes() / 2**20, 1)
    out["peak_memory_mib"] = peak_memory_mib()
    return out


async def _stdio(repeats: int) -> dict:
    from scripts.integration.climategpt_mcp_nl import open_mcp_session

    out = {
        "settings": {
            INDEX_ENV: os.environ.get(INDEX_ENV),
            SQLITE_ENV: os.environ.get(SQLITE_ENV),
        },
        "calls": {},
    }
    started = time.perf_counter()
    async with open_mcp_session() as client:
        await client.list_tools()
        out["start_and_list_tools_seconds"] = round(time.perf_counter() - started, 3)
        first = True
        for label, (name, arguments) in CALLS.items():
            times = []
            for _ in range(1 + repeats):
                call_started = time.perf_counter()
                result = await client.call_tool(name, arguments)
                times.append(time.perf_counter() - call_started)
                if result.is_error:
                    raise SystemExit("stdio call failed: %s" % label)
            if first:
                out["cold_start_seconds"] = round(
                    out["start_and_list_tools_seconds"] + times[0], 3
                )
            out["calls"][label] = {
                "first_call_seconds": round(times[0], 4),
                "first_call_of_the_process": first,
                "warm": _stats(times[1:]),
            }
            first = False
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--label", default="published store")
    parser.add_argument("--child", choices=("index", "sqlite", "load"))
    parser.add_argument("--stdio", action="store_true")
    args = parser.parse_args(argv)

    if args.child:
        print(json.dumps(child(args.child, args.repeats)))
        return 0
    if args.stdio:
        print(json.dumps(asyncio.run(_stdio(args.repeats))))
        return 0

    from src.mcp import nasa_power_sqlite as nsqlite
    from src.mcp.nasa_power_data import load_pointer, resolve_store

    store = resolve_store()
    pointer = load_pointer(store)
    data_path = store / pointer["data_path"]
    sqlite_file = nsqlite.sqlite_path(data_path)
    if not sqlite_file.is_file():
        print(f"no SQLite file for the current version: {sqlite_file}", file=sys.stderr)
        return 2
    manifest = json.loads(nsqlite.manifest_path(sqlite_file).read_text("utf-8"))

    readers = {
        "index": {INDEX_ENV: "on", SQLITE_ENV: "off"},
        "sqlite": {INDEX_ENV: "on", SQLITE_ENV: "on"},
    }

    def run(*extra, env):
        environment = {**os.environ, **env}
        environment.pop(RESULT_CACHE_ENV, None)
        started = time.perf_counter()
        completed = subprocess.run(
            [sys.executable, "-m", "scripts.evaluation.nasa_sqlite_benchmark", *extra],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env=environment,
        )
        if completed.returncode != 0:
            # A mode that cannot finish is a result too (for example the stdio
            # client's read timeout while a large in-memory index is built).
            return {
                "failed": True,
                "returncode": completed.returncode,
                "seconds_until_failure": round(time.perf_counter() - started, 1),
                "error": completed.stderr.strip().splitlines()[-12:],
            }
        return json.loads(completed.stdout.strip().splitlines()[-1])

    report = {
        "task": "draft card: SQLite index for the NASA POWER store",
        "label": args.label,
        "description": __doc__.split("Usage::")[0].strip(),
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "commit": _git("rev-parse", "HEAD"),
        "tracked_files_clean": _git("status", "--porcelain", "--untracked-files=no")
        == "",
        "host": {
            "os": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "node": platform.node(),
            "python": platform.python_version(),
            "cpus": os.cpu_count(),
            "load_average_at_start": list(os.getloadavg()),
        },
        "store": {
            "path": str(store),
            "dataset_version": pointer["dataset_version"],
            "rows": manifest["rows"],
            "places": manifest["places"],
            "csv_bytes": data_path.stat().st_size,
            "sqlite_bytes": sqlite_file.stat().st_size,
            "sqlite_build_seconds_once_per_version": manifest["build_seconds"],
        },
        "warm_calls_per_benchmark_call": WARM_CALLS,
        "modes": {},
    }
    print("running load", flush=True)
    report["modes"]["load"] = run(
        "--child", "load", "--repeats", str(args.repeats), env=readers["index"]
    )
    for reader, env in readers.items():
        print("running", reader, flush=True)
        report["modes"][reader] = run("--child", reader, env=env)
        print("running stdio", reader, flush=True)
        report["modes"][f"stdio_{reader}"] = run("--stdio", "--repeats", "5", env=env)
    report["host"]["load_average_at_end"] = list(os.getloadavg())

    modes = report["modes"]
    if modes["load"].get("failed") or any(modes[r].get("failed") for r in readers):
        print(json.dumps(report, indent=2), file=sys.stderr)
        return 1

    def stdio(reader, key):
        return modes[f"stdio_{reader}"].get(key)

    def stdio_warm(reader, label):
        calls = modes[f"stdio_{reader}"].get("calls")
        return calls[label]["warm"]["median"] if calls else None

    sqlite_only = (
        modes["sqlite"]["sqlite_stats"]["fallbacks"] == 0
        and modes["sqlite"]["sqlite_stats"]["served"] > 0
        and modes["sqlite"]["index_stats"]["builds"] == 0
        and modes["index"]["sqlite_stats"]["served"] == 0
    )
    report["summary"] = {
        "rows": manifest["rows"],
        "places": manifest["places"],
        "csv_mib": round(report["store"]["csv_bytes"] / 2**20, 1),
        "sqlite_mib": round(report["store"]["sqlite_bytes"] / 2**20, 1),
        "sqlite_build_seconds_once_per_version": manifest["build_seconds"],
        "sqlite_mode_served_by_sqlite_only": sqlite_only,
        "cold_load_seconds_median": {
            "index_build": modes["load"]["index_build_seconds"]["median"],
            "sqlite_open": modes["load"]["sqlite_open_seconds"]["median"],
        },
        "cold_start_seconds": {
            "in_process": {r: modes[r]["cold_start_seconds"] for r in readers},
            "stdio": {r: stdio(r, "cold_start_seconds") for r in readers},
            "stdio_start_and_list_tools": {
                r: stdio(r, "start_and_list_tools_seconds") for r in readers
            },
            "stdio_failed": {r: bool(stdio(r, "failed")) for r in readers},
        },
        "peak_memory_mib": {r: modes[r]["peak_memory_mib"] for r in readers},
        "peak_memory_after_import_mib": {
            r: modes[r]["peak_memory_after_import_mib"] for r in readers
        },
        "index_memory_estimate_mib": modes["index"]["index_memory_estimate_mib"],
        "per_call_seconds": {
            label: {
                "index_first_call": modes["index"]["calls"][label][
                    "first_call_seconds"
                ],
                "sqlite_first_call": modes["sqlite"]["calls"][label][
                    "first_call_seconds"
                ],
                "index_warm_median": modes["index"]["calls"][label]["warm"]["median"],
                "sqlite_warm_median": modes["sqlite"]["calls"][label]["warm"]["median"],
                "stdio_index_warm_median": stdio_warm("index", label),
                "stdio_sqlite_warm_median": stdio_warm("sqlite", label),
            }
            for label in CALLS
        },
    }
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    return 0 if sqlite_only else 1


if __name__ == "__main__":
    raise SystemExit(main())
