"""All MCP tools: current readers against the SQLite store (draft card).

Same method as 01A-219 section 5 (``scripts/evaluation/nasa_index_benchmark.py``):
offline, the team MCP server's tools are called against a published store, and
no model request is sent. Two readers are compared:

* ``current``: the default. NASA POWER tools use the in-memory index (01A-219),
  built by the first NASA POWER call; Global Solar Atlas and discovery tools
  read their files on every call.
* ``sqlite``: ``NASA_POWER_SQLITE=on``. Every tool reads the read-only SQLite
  store of the current version.

Each reader is measured once per tool family, each time in a fresh Python
process, so that a family's cold start and peak memory are its own:

* ``nasa_power``: the five 01A-219 benchmark calls;
* ``global_solar_atlas``: a point value, an area mean and a comparison;
* ``discovery``: the list of sources and locations, and the advertised tool
  list (``list_tools``), which carries the place lists.

The three numbers reported for each reader and family are:

* **cold start**: seconds from a new process to its first answer of that
  family (importing the server plus the first call);
* **warm call time**: the median of 20 repeated calls, for each call;
* **peak memory**: the process high-water mark (``VmHWM`` on Linux,
  ``ru_maxrss`` elsewhere) after all calls of that family.

Two more modes: ``load`` (the cold load on its own, three times:
``StoreIndex.build`` and ``SqliteStore.open``) and ``stdio`` (the server
started over stdio exactly as the runner starts it, for both readers: the time
to start and list the tools, then every call of every family, first and warm).

Run it once against the published store and once against a store scaled to at
least 10 times the places (``scripts/evaluation/scale_nasa_store.py``); the
SQLite file must already be built for both. For a scaled store the scaled GSA
files in its ``gsa`` folder are served (``GSA_RECORDS_PATH``,
``GSA_PLACES_PATH``).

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
from scripts.evaluation.scale_nasa_store import gsa_sources

SQLITE_ENV = "NASA_POWER_SQLITE"
INDEX_ENV = "NASA_POWER_INDEX"
RESULT_CACHE_ENV = "NASA_POWER_RESULT_CACHE"
GSA_ENVS = {"gsa_records": "GSA_RECORDS_PATH", "gsa_places": "GSA_PLACES_PATH"}
WARM_CALLS = 20
LIST_TOOLS = "list_tools"
FAMILIES = {
    "nasa_power": CALLS,
    "global_solar_atlas": {
        "gsa_point_value": (
            "get_global_solar_atlas_annual_pv_power_potential_at_location",
            {"place": "Phoenix, US"},
        ),
        "gsa_area_mean": (
            "get_global_solar_atlas_annual_pv_power_potential_area_mean",
            {"area_name": "Virginia bounding box"},
        ),
        "gsa_comparison": (
            "compare_global_solar_atlas_pv_power_potential_between_locations",
            {"places": ["Nairobi, Kenya", "Berlin, Germany"]},
        ),
    },
    "discovery": {
        "list_sources_and_locations": (
            "list_available_solar_and_weather_data_sources_and_locations",
            {},
        ),
        "list_tools": (LIST_TOOLS, {}),
    },
}
READERS = {
    "current": {INDEX_ENV: "on", SQLITE_ENV: "off"},
    "sqlite": {INDEX_ENV: "on", SQLITE_ENV: "on"},
}


def _timed(server, name: str, arguments: dict) -> float:
    if name == LIST_TOOLS:
        started = time.perf_counter()
        tools = asyncio.run(server.list_tools())
        elapsed = time.perf_counter() - started
        if not tools:
            raise SystemExit("list_tools returned nothing")
        return elapsed
    return _call(server, name, arguments)


def child(mode: str, family: str, repeats: int) -> dict:
    """One reader and family in this (fresh) process; the caller set the environment."""

    process_started = time.perf_counter()
    import src.mcp.gsa_pilot_data as gsa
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
        "family": family,
        "settings": {
            name: os.environ.get(name)
            for name in (INDEX_ENV, SQLITE_ENV, *GSA_ENVS.values())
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
    for label, (name, arguments) in FAMILIES[family].items():
        cold = _timed(server, name, arguments)
        if first:
            out["cold_start_seconds"] = round(time.perf_counter() - process_started, 3)
            out["peak_memory_after_first_call_mib"] = peak_memory_mib()
        warm = [_timed(server, name, arguments) for _ in range(WARM_CALLS)]
        out["calls"][label] = {
            "first_call_seconds": round(cold, 4),
            "first_call_of_the_process": first,
            "warm": _stats(warm),
        }
        first = False
    out["index_stats"] = nindex.index_stats()
    out["sqlite_stats"] = nsqlite.sqlite_stats()
    out["gsa_file_reads"] = dict(gsa.FILE_READS)
    if mode == "current" and family == "nasa_power":
        index = nindex.get_index(data_path, pointer["dataset_version"])
        out["index_memory_estimate_mib"] = round(index.memory_bytes() / 2**20, 1)
    out["peak_memory_mib"] = peak_memory_mib()
    return out


async def _stdio(repeats: int) -> dict:
    from scripts.integration import climategpt_mcp_nl as runner

    # The scaled GSA files reach the server too (benchmark only).
    runner.SERVER_ENV_PASSTHROUGH = (
        *runner.SERVER_ENV_PASSTHROUGH,
        *GSA_ENVS.values(),
    )
    out = {
        "settings": {
            name: os.environ.get(name)
            for name in (INDEX_ENV, SQLITE_ENV, *GSA_ENVS.values())
        },
        "calls": {},
        "cold_start_seconds": {},
    }
    started = time.perf_counter()
    async with runner.open_mcp_session() as client:
        await client.list_tools()
        out["start_and_list_tools_seconds"] = round(time.perf_counter() - started, 3)
        for family, calls in FAMILIES.items():
            first = True
            for label, (name, arguments) in calls.items():
                times = []
                for _ in range(1 + repeats):
                    call_started = time.perf_counter()
                    if name == LIST_TOOLS:
                        await client.list_tools()
                    else:
                        result = await client.call_tool(name, arguments)
                        if result.is_error:
                            raise SystemExit("stdio call failed: %s" % label)
                    times.append(time.perf_counter() - call_started)
                if first:
                    # Start of the server to the first answer of this family
                    # (for families after the first: had it been called first).
                    out["cold_start_seconds"][family] = round(
                        out["start_and_list_tools_seconds"] + times[0], 3
                    )
                out["calls"][label] = {
                    "family": family,
                    "first_call_seconds": round(times[0], 4),
                    "first_call_of_the_family": first,
                    "warm": _stats(times[1:]),
                }
                first = False
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--label", default="published store")
    parser.add_argument("--child", choices=("current", "sqlite", "load"))
    parser.add_argument("--family", choices=tuple(FAMILIES), default="nasa_power")
    parser.add_argument("--stdio", action="store_true")
    args = parser.parse_args(argv)

    if args.child:
        print(json.dumps(child(args.child, args.family, args.repeats)))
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
    scaled_gsa = gsa_sources(store)
    gsa_env = (
        {GSA_ENVS[name]: str(path) for name, path in scaled_gsa.items()}
        if scaled_gsa
        else {}
    )

    def run(*extra, env):
        environment = {**os.environ, **gsa_env, **env}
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

    tables = manifest["tables"]
    report = {
        "task": "draft card: all MCP server data in one indexed SQLite store",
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
            "tables": tables,
            "gsa_source_files": {
                name: manifest["sources"][name]["file"]
                for name in ("gsa_records", "gsa_places")
            },
            "scaled_gsa_files_served": bool(scaled_gsa),
            "csv_bytes": data_path.stat().st_size,
            "sqlite_bytes": sqlite_file.stat().st_size,
            "sqlite_build_seconds_once_per_version": manifest["build_seconds"],
        },
        "warm_calls_per_benchmark_call": WARM_CALLS,
        "modes": {},
    }
    modes = report["modes"]
    print("running load", flush=True)
    modes["load"] = run(
        "--child", "load", "--repeats", str(args.repeats), env=READERS["current"]
    )
    for reader, env in READERS.items():
        for family in FAMILIES:
            print("running", reader, family, flush=True)
            modes[f"{reader}:{family}"] = run(
                "--child", reader, "--family", family, env=env
            )
        print("running stdio", reader, flush=True)
        modes[f"stdio_{reader}"] = run("--stdio", "--repeats", "5", env=env)
    report["host"]["load_average_at_end"] = list(os.getloadavg())

    in_process = [f"{r}:{f}" for r in READERS for f in FAMILIES]
    if modes["load"].get("failed") or any(modes[m].get("failed") for m in in_process):
        print(json.dumps(report, indent=2), file=sys.stderr)
        return 1

    def stdio_warm(reader, label):
        calls = modes[f"stdio_{reader}"].get("calls")
        return calls[label]["warm"]["median"] if calls else None

    def stdio_cold(reader, family):
        return (modes[f"stdio_{reader}"].get("cold_start_seconds") or {}).get(family)

    sqlite_only = all(
        modes[f"sqlite:{family}"]["sqlite_stats"]["fallbacks"] == 0
        and modes[f"sqlite:{family}"]["sqlite_stats"]["served"] > 0
        and modes[f"sqlite:{family}"]["index_stats"]["builds"] == 0
        and sum(modes[f"sqlite:{family}"]["gsa_file_reads"].values()) == 0
        and modes[f"current:{family}"]["sqlite_stats"]["served"] == 0
        for family in FAMILIES
    )
    report["summary"] = {
        "rows": manifest["rows"],
        "places": manifest["places"],
        "gsa_records": tables["gsa_records"]["rows"],
        "csv_mib": round(report["store"]["csv_bytes"] / 2**20, 1),
        "sqlite_mib": round(report["store"]["sqlite_bytes"] / 2**20, 1),
        "sqlite_build_seconds_once_per_version": manifest["build_seconds"],
        "sqlite_mode_served_by_sqlite_only": sqlite_only,
        "cold_load_seconds_median": {
            "index_build": modes["load"]["index_build_seconds"]["median"],
            "sqlite_open": modes["load"]["sqlite_open_seconds"]["median"],
        },
        "index_memory_estimate_mib": modes["current:nasa_power"][
            "index_memory_estimate_mib"
        ],
        "stdio_start_and_list_tools_seconds": {
            r: modes[f"stdio_{r}"].get("start_and_list_tools_seconds") for r in READERS
        },
        "stdio_failed": {r: bool(modes[f"stdio_{r}"].get("failed")) for r in READERS},
        "by_family": {
            family: {
                "cold_start_seconds_in_process": {
                    r: modes[f"{r}:{family}"]["cold_start_seconds"] for r in READERS
                },
                "cold_start_seconds_stdio": {r: stdio_cold(r, family) for r in READERS},
                "peak_memory_mib": {
                    r: modes[f"{r}:{family}"]["peak_memory_mib"] for r in READERS
                },
                "per_call_seconds": {
                    label: {
                        "current_first_call": modes[f"current:{family}"]["calls"][
                            label
                        ]["first_call_seconds"],
                        "sqlite_first_call": modes[f"sqlite:{family}"]["calls"][label][
                            "first_call_seconds"
                        ],
                        "current_warm_median": modes[f"current:{family}"]["calls"][
                            label
                        ]["warm"]["median"],
                        "sqlite_warm_median": modes[f"sqlite:{family}"]["calls"][label][
                            "warm"
                        ]["median"],
                        "stdio_current_warm_median": stdio_warm("current", label),
                        "stdio_sqlite_warm_median": stdio_warm("sqlite", label),
                    }
                    for label in calls
                },
            }
            for family, calls in FAMILIES.items()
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
