"""NASA POWER tool call time, cold and warm, and index memory (01A-219).

Offline: calls the team MCP server's NASA POWER tools against the published
store and sends no model request. Each mode runs in a fresh Python process so
that its memory and cold start are measured on their own:

* ``old``: ``NASA_POWER_INDEX=off``, the reader used before 01A-219 (every call
  scans the whole CSV);
* ``index``: the in-memory index; the first call is the cold call (it builds
  the index of the current version), later calls are warm;
* ``cache``: index plus ``NASA_POWER_RESULT_CACHE``; the index is warmed with
  another call, then each benchmark call is made once with a cold result cache
  and repeated as a cache hit;
* ``stdio``: the server started over stdio exactly as the runner starts it
  (``open_mcp_session``), with the time of each ``call_tool`` round trip, cold
  and warm.

In-process modes call ``server.call_tool`` (schema validation included). Peak
memory is the process high-water mark (``VmHWM`` on Linux, ``ru_maxrss``
elsewhere); the index's own size is estimated by ``StoreIndex.memory_bytes``.
The cold load is also timed alone (``StoreIndex.build``).

Usage::

    NASA_POWER_STORE=/srv/team-aurora/data/nasa_power_sprint3 \\
        python -m scripts.evaluation.nasa_index_benchmark --out OUT.json
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import os
import platform
import resource
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CALLS = {
    "daily_31_days_1_parameter": (
        "get_nasa_power_daily_solar_and_weather_at_location",
        {
            "place": "Fairfax, VA (GMU)",
            "parameters": ["solar_irradiance_all_sky"],
            "start_date": "2024-07-01",
            "end_date": "2024-07-31",
        },
    ),
    "daily_7_days_3_parameters": (
        "get_nasa_power_daily_solar_and_weather_at_location",
        {
            "place": "Berlin, Germany",
            "parameters": [
                "air_temperature_mean",
                "precipitation",
                "cloud_amount",
            ],
            "start_date": "2023-01-01",
            "end_date": "2023-01-07",
        },
    ),
    "seasonal_cycle_10_years": (
        "get_nasa_power_seasonal_cycle_at_location",
        {
            "place": "Reykjavik, Iceland",
            "parameter": "cloud_amount",
            "start_year": 2011,
            "end_year": 2020,
        },
    ),
    "seasonal_cycle_24_years": (
        "get_nasa_power_seasonal_cycle_at_location",
        {
            "place": "Phoenix, US",
            "parameter": "solar_irradiance_all_sky",
            "start_year": 2001,
            "end_year": 2024,
        },
    ),
    "period_comparison_2x10_years": (
        "compare_nasa_power_periods_at_location",
        {
            "place": "Nairobi, Kenya",
            "parameter": "air_temperature_mean",
            "period_1_start_year": 2001,
            "period_1_end_year": 2010,
            "period_2_start_year": 2015,
            "period_2_end_year": 2024,
        },
    ),
}
WARMUP_CALL = (
    "get_nasa_power_daily_solar_and_weather_at_location",
    {
        "place": "Madrid, Spain",
        "parameters": ["air_temperature_mean"],
        "start_date": "2020-01-01",
        "end_date": "2020-01-02",
    },
)


def peak_memory_mib() -> float:
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmHWM:"):
                return round(int(line.split()[1]) / 1024, 1)
    except OSError:
        pass
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # ru_maxrss is in bytes on macOS and in KiB elsewhere
    return round(peak / (2**20 if sys.platform == "darwin" else 1024), 1)


def _stats(times: list[float]) -> dict:
    ordered = sorted(times)
    return {
        "n": len(times),
        "median": round(statistics.median(times), 4),
        "p90": round(ordered[int(0.9 * (len(ordered) - 1))], 4),
        "min": round(ordered[0], 4),
        "max": round(ordered[-1], 4),
    }


def _call(server, name, arguments):
    started = time.perf_counter()
    result = asyncio.run(server.call_tool(name, arguments))
    elapsed = time.perf_counter() - started
    if result.is_error:
        raise SystemExit("benchmark call failed: %s %s" % (name, arguments))
    return elapsed


def child(mode: str, repeats: int) -> dict:
    import src.mcp.nasa_power_index as nindex

    os.environ[nindex.INDEX_ENV] = "off" if mode == "old" else "on"
    if mode == "cache":
        os.environ[nindex.RESULT_CACHE_ENV] = "64"
    else:
        os.environ.pop(nindex.RESULT_CACHE_ENV, None)
    started = time.perf_counter()
    from src.mcp.nasa_power_data import load_pointer, resolve_store
    from src.mcp.server import server

    import_seconds = time.perf_counter() - started
    memory_after_import = peak_memory_mib()
    store = resolve_store()
    pointer = load_pointer(store)
    out = {
        "mode": mode,
        "import_seconds": round(import_seconds, 3),
        "peak_memory_after_import_mib": memory_after_import,
        "store": {
            "dataset_version": pointer["dataset_version"],
            "rows": pointer.get("rows"),
            "bytes": (store / pointer["data_path"]).stat().st_size,
        },
        "calls": {},
    }

    if mode == "old":
        for label, (name, arguments) in CALLS.items():
            out["calls"][label] = _stats(
                [_call(server, name, arguments) for _ in range(repeats)]
            )
    elif mode == "index":
        first = True
        for label, (name, arguments) in CALLS.items():
            cold = _call(server, name, arguments)
            warm = [_call(server, name, arguments) for _ in range(20)]
            out["calls"][label] = {
                "first_call_seconds": round(cold, 4),
                "includes_index_build": first,
                "warm": _stats(warm),
            }
            first = False
        index = nindex.get_index(
            store / pointer["data_path"], pointer["dataset_version"]
        )
        out["index_memory_estimate_mib"] = round(index.memory_bytes() / 2**20, 1)
        out["index_rows"] = index.rows
        out["index_stats"] = nindex.index_stats()
    elif mode == "cache":
        _call(server, *WARMUP_CALL)  # build the index first
        for label, (name, arguments) in CALLS.items():
            cold_result_cache = _call(server, name, arguments)
            hits = [_call(server, name, arguments) for _ in range(20)]
            out["calls"][label] = {
                "cold_result_cache_seconds": round(cold_result_cache, 4),
                "cache_hit": _stats(hits),
            }
        out["result_cache"] = {
            "hits": nindex.RESULT_CACHE.hits,
            "misses": nindex.RESULT_CACHE.misses,
            "entries": len(nindex.RESULT_CACHE),
        }
    elif mode == "build":
        data_path = store / pointer["data_path"]
        builds = []
        for _ in range(repeats):
            started = time.perf_counter()
            index = nindex.StoreIndex.build(data_path)
            builds.append(time.perf_counter() - started)
            del index
        out["cold_load_seconds"] = _stats(builds)
    out["peak_memory_mib"] = peak_memory_mib()
    return out


async def _stdio(repeats: int) -> dict:
    from scripts.integration.climategpt_mcp_nl import open_mcp_session

    out = {"calls": {}}
    started = time.perf_counter()
    async with open_mcp_session() as client:
        await client.list_tools()
        out["start_and_list_tools_seconds"] = round(time.perf_counter() - started, 3)
        first = True
        for label, (name, arguments) in CALLS.items():
            times = []
            for _ in range(1 + repeats):
                started = time.perf_counter()
                result = await client.call_tool(name, arguments)
                times.append(time.perf_counter() - started)
                if result.is_error:
                    raise SystemExit("stdio call failed: %s" % label)
            out["calls"][label] = {
                "first_call_seconds": round(times[0], 4),
                "includes_index_build": first
                and os.environ.get("NASA_POWER_INDEX", "on") != "off",
                "warm": _stats(times[1:]),
            }
            first = False
    return out


def _git(*args):
    try:
        return subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--child", choices=("old", "index", "cache", "build"))
    parser.add_argument("--stdio", action="store_true")
    args = parser.parse_args(argv)

    if args.child:
        print(json.dumps(child(args.child, args.repeats)))
        return 0
    if args.stdio:
        print(json.dumps(asyncio.run(_stdio(args.repeats))))
        return 0

    def run(*extra, env=None):
        completed = subprocess.run(
            [sys.executable, "-m", "scripts.evaluation.nasa_index_benchmark", *extra],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env={**os.environ, **(env or {})},
            check=True,
        )
        return json.loads(completed.stdout.strip().splitlines()[-1])

    report = {
        "task": "01A-219",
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
        "repeats_old_reader": args.repeats,
        "modes": {},
    }
    for mode in ("build", "old", "index", "cache"):
        print("running", mode, flush=True)
        report["modes"][mode] = run("--child", mode, "--repeats", str(args.repeats))
    print("running stdio (index)", flush=True)
    report["modes"]["stdio_index"] = run("--stdio", "--repeats", "5")
    print("running stdio (old reader)", flush=True)
    report["modes"]["stdio_old"] = run(
        "--stdio", "--repeats", "2", env={"NASA_POWER_INDEX": "off"}
    )
    report["host"]["load_average_at_end"] = list(os.getloadavg())

    old = report["modes"]["old"]["calls"]
    index = report["modes"]["index"]["calls"]
    report["summary"] = {
        "store_rows": report["modes"]["index"]["store"]["rows"],
        "cold_load_seconds_median": report["modes"]["build"]["cold_load_seconds"][
            "median"
        ],
        "peak_memory_mib": {
            mode: report["modes"][mode]["peak_memory_mib"]
            for mode in ("old", "index", "cache", "build")
        },
        "index_memory_estimate_mib": report["modes"]["index"][
            "index_memory_estimate_mib"
        ],
        "per_call_seconds": {
            label: {
                "old_reader_median": old[label]["median"],
                "index_cold_first_call": index[label]["first_call_seconds"],
                "index_warm_median": index[label]["warm"]["median"],
                "result_cache_hit_median": report["modes"]["cache"]["calls"][label][
                    "cache_hit"
                ]["median"],
                "stdio_old_median": report["modes"]["stdio_old"]["calls"][label][
                    "warm"
                ]["median"],
                "stdio_index_warm_median": report["modes"]["stdio_index"]["calls"][
                    label
                ]["warm"]["median"],
            }
            for label in CALLS
        },
    }
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
