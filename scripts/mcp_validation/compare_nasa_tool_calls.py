"""01A-212: time MCP tool calls and check their results before and after a change.

``measure`` imports the MCP server from a given checkout (``--repo``), points
it at a NASA POWER store (``--store``, exported as NASA_POWER_STORE as on the
VM) and calls, for every place of the prepared roster:

* get_nasa_power_daily_solar_and_weather_at_location (two parameters, 3 days),
* get_nasa_power_seasonal_cycle_at_location (irradiance, 2016-2025),
* compare_nasa_power_periods_at_location (mean temperature, 2001-2010 vs
  2011-2020),
* get_global_solar_atlas_annual_pv_power_potential_at_location,

plus the discovery tool once, through ``server.call_tool`` (the same path an
MCP request takes inside the server: schema check, then the tool). It records
the time of each call and a SHA-256 of each result (sorted-key JSON). No
ClimateGPT request is sent.

``compare`` reads two ``measure`` files (before and after) and reports
whether every result is identical and the median time per call by tool.

Usage (on the VM; run the script from the new checkout, point --repo at each
checkout in turn so each run imports that checkout's server):
    S=data/processed/nasa_power_sprint3   # the deployment store
    python scripts/mcp_validation/compare_nasa_tool_calls.py measure \\
        --repo ~/wt-before --store ~/team-aurora/$S --out before.json
    python scripts/mcp_validation/compare_nasa_tool_calls.py measure \\
        --repo ~/wt-after --store ~/team-aurora/$S --out after.json
    python scripts/mcp_validation/compare_nasa_tool_calls.py compare \\
        before.json after.json --out comparison.json
"""

import argparse
import asyncio
import csv
import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

DAILY = "get_nasa_power_daily_solar_and_weather_at_location"
SEASONAL = "get_nasa_power_seasonal_cycle_at_location"
PERIODS = "compare_nasa_power_periods_at_location"
GSA = "get_global_solar_atlas_annual_pv_power_potential_at_location"
DISCOVERY = "list_available_solar_and_weather_data_sources_and_locations"


def calls_for(place):
    return [
        (
            DAILY,
            {
                "place": place,
                "parameters": ["solar_irradiance_all_sky", "air_temperature_mean"],
                "start_date": "2020-07-14",
                "end_date": "2020-07-16",
            },
        ),
        (
            SEASONAL,
            {
                "place": place,
                "parameter": "solar_irradiance_all_sky",
                "start_year": 2016,
                "end_year": 2025,
            },
        ),
        (
            PERIODS,
            {
                "place": place,
                "parameter": "air_temperature_mean",
                "period_1_start_year": 2001,
                "period_1_end_year": 2010,
                "period_2_start_year": 2011,
                "period_2_end_year": 2020,
            },
        ),
        (GSA, {"place": place}),
    ]


def digest(payload):
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _git(repo, *args):
    try:
        return subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


async def _run(server, plan):
    rows = []
    for tool, arguments in plan:
        start = time.perf_counter()
        result = await server.call_tool(tool, arguments)
        seconds = time.perf_counter() - start
        payload = result.structured_content
        rows.append(
            {
                "tool": tool,
                "place": arguments.get("place"),
                "seconds": round(seconds, 4),
                "is_error": bool(result.is_error),
                "status": (payload or {}).get("status"),
                "sha256": digest(payload),
                "chars": len(json.dumps(payload, sort_keys=True)),
            }
        )
    return rows


def measure(repo, store, places_file=None, limit=None):
    repo = Path(repo).resolve()
    store = Path(store).resolve()
    os.environ["NASA_POWER_STORE"] = str(store)
    sys.path.insert(0, str(repo))
    import src.mcp.server as server_module  # noqa: E402 - from --repo

    roster = (
        Path(places_file)
        if places_file
        else (repo / "data/processed/pilot_locations.csv")
    )
    with roster.open(newline="", encoding="utf-8") as handle:
        places = [row["place"] for row in csv.DictReader(handle)]
    places = places[:limit] if limit else places
    plan = [(DISCOVERY, {"source": "nasa_power"})]
    for place in places:
        plan += calls_for(place)
    pointer = json.loads((store / "current.json").read_text(encoding="utf-8"))
    started = time.time()
    rows = asyncio.run(_run(server_module.server, plan))
    return {
        "task": "01A-212",
        "repo": str(repo),
        "commit": _git(repo, "rev-parse", "HEAD"),
        "server_module": server_module.__file__,
        "store": str(store),
        "dataset_version": pointer.get("dataset_version"),
        "host": platform.node(),
        "python": platform.python_version(),
        "started_at_epoch": round(started, 1),
        "places": places,
        "calls": rows,
        "summary": summarise(rows),
    }


def summarise(rows):
    by_tool = {}
    for row in rows:
        by_tool.setdefault(row["tool"], []).append(row["seconds"])
    nasa = [r["seconds"] for r in rows if r["tool"] in (DAILY, SEASONAL, PERIODS)]
    return {
        "calls": len(rows),
        "errors": sum(r["is_error"] for r in rows),
        "first_call_seconds": rows[0]["seconds"] if rows else None,
        "nasa_calls_median_seconds": _median(nasa),
        "by_tool": {
            tool: {
                "calls": len(values),
                "median_seconds": _median(values),
                "max_seconds": max(values),
                "total_seconds": round(sum(values), 3),
            }
            for tool, values in sorted(by_tool.items())
        },
    }


def _median(values):
    return round(statistics.median(values), 4) if values else None


def compare(before, after):
    key = lambda r: (r["tool"], r["place"])  # noqa: E731
    b = {key(r): r for r in before["calls"]}
    a = {key(r): r for r in after["calls"]}
    differ = [
        {"tool": k[0], "place": k[1], "before": b[k]["sha256"], "after": a[k]["sha256"]}
        for k in sorted(set(b) & set(a))
        if b[k]["sha256"] != a[k]["sha256"]
    ]
    missing = sorted(set(b) ^ set(a))
    tools = sorted(set(before["summary"]["by_tool"]) | set(after["summary"]["by_tool"]))
    timing = {}
    for tool in tools:
        mb = before["summary"]["by_tool"].get(tool, {}).get("median_seconds")
        ma = after["summary"]["by_tool"].get(tool, {}).get("median_seconds")
        timing[tool] = {
            "median_seconds_before": mb,
            "median_seconds_after": ma,
            "speedup": round(mb / ma, 1) if mb and ma else None,
        }
    return {
        "task": "01A-212",
        "before": {k: before[k] for k in ("commit", "dataset_version", "host")},
        "after": {k: after[k] for k in ("commit", "dataset_version", "host")},
        "same_store_version": before["dataset_version"] == after["dataset_version"],
        "calls_compared": len(set(b) & set(a)),
        "calls_missing_in_one_run": [list(k) for k in missing],
        "results_identical": not differ and not missing,
        "differences": differ,
        "nasa_calls_median_seconds": {
            "before": before["summary"]["nasa_calls_median_seconds"],
            "after": after["summary"]["nasa_calls_median_seconds"],
        },
        "by_tool": timing,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("measure")
    p.add_argument("--repo", required=True, help="checkout whose server is timed")
    p.add_argument("--store", required=True, help="NASA POWER store directory")
    p.add_argument("--places", help="place roster CSV (default: the repo's)")
    p.add_argument("--limit", type=int, help="first N places only (quick check)")
    p.add_argument("--out", required=True)
    p = sub.add_parser("compare")
    p.add_argument("before")
    p.add_argument("after")
    p.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    if args.cmd == "measure":
        data = measure(args.repo, args.store, args.places, args.limit)
        print(json.dumps(data["summary"], indent=2))
    else:
        load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))  # noqa: E731
        data = compare(load(args.before), load(args.after))
        print(
            json.dumps(
                {k: data[k] for k in ("results_identical", "calls_compared")}
                | {"nasa_calls_median_seconds": data["nasa_calls_median_seconds"]},
                indent=2,
            )
        )
    Path(args.out).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
