"""Outputs of every MCP tool on the default path, for comparison with main.

Draft card "Move All MCP Server Data into One Indexed SQLite Store". The new
SQLite store is off by default. To prove that the default path is unchanged,
this script calls every tool of the team MCP server with a fixed set of
arguments (valid calls, errors and unavailable values) against a small NASA
POWER store written for the purpose and the repository's Global Solar Atlas
files, with no setting set, and writes every result: ``isError``, the full
structured content and the text content. It also writes the place and area
lists the tool list advertises.

It imports nothing from this branch, so it runs unchanged on ``main``::

    git worktree add /tmp/main-wt origin/main
    cd /tmp/main-wt && PYTHONPATH=. python \\
        <this checkout>/scripts/evaluation/default_path_outputs.py \\
        --out <this checkout>/tests/fixtures/mcp/default_path_outputs_main.json

``tests/unit/test_default_path_same_as_main.py`` runs the same calls on the
current checkout and requires byte-identical results. Regenerate the file from
``main`` only when ``main`` itself changes a tool's output. No model request is
sent.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SETTINGS = (
    "NASA_POWER_SQLITE",
    "NASA_POWER_INDEX",
    "NASA_POWER_RESULT_CACHE",
    "NASA_POWER_PLACES",
    "GSA_RECORDS_PATH",
    "GSA_PLACES_PATH",
    "TEAM_AURORA_FULL_RESULT_AUDIT",
)
GSA_POINT = "get_global_solar_atlas_annual_pv_power_potential_at_location"
GSA_AREA = "get_global_solar_atlas_annual_pv_power_potential_area_mean"
GSA_COMPARE = "compare_global_solar_atlas_pv_power_potential_between_locations"
SOURCES = "list_available_solar_and_weather_data_sources_and_locations"
NASA_DAILY = "get_nasa_power_daily_solar_and_weather_at_location"
NASA_SEASONAL = "get_nasa_power_seasonal_cycle_at_location"
NASA_PERIODS = "compare_nasa_power_periods_at_location"


def calls(place: str, other: str) -> list[tuple[str, dict]]:
    """The fixed calls; ``place`` and ``other`` are the test store's places."""

    return [
        (GSA_POINT, {"place": "Richmond, VA"}),
        (GSA_POINT, {"place": "Reykjavik, Iceland"}),
        (GSA_POINT, {"place": "  phoenix, us "}),
        (GSA_POINT, {"place": "Atlantis"}),
        (GSA_POINT, {"place": "Richmond, VA", "date": "2020-06-01"}),
        (GSA_AREA, {"area_name": "Virginia bounding box"}),
        (GSA_AREA, {"area_name": "Nowhere"}),
        (GSA_COMPARE, {"places": ["Richmond, VA", "Norfolk, VA"]}),
        (GSA_COMPARE, {"places": ["Nairobi, Kenya", "Berlin, Germany"]}),
        (GSA_COMPARE, {"places": ["Richmond, VA", "Richmond, VA"]}),
        (GSA_COMPARE, {"places": ["Richmond, VA", "Atlantis"]}),
        (GSA_COMPARE, {"places": ["Richmond, VA"]}),
        (SOURCES, {}),
        (SOURCES, {"source": "global_solar_atlas"}),
        (SOURCES, {"source": "nasa_power"}),
        (
            NASA_DAILY,
            {
                "place": place,
                "parameters": ["solar_irradiance_all_sky", "air_temperature_mean"],
                "start_date": "2016-02-01",
                "end_date": "2016-02-29",
            },
        ),
        (
            NASA_DAILY,
            {
                "place": other,
                "parameters": ["precipitation"],
                "start_date": "2015-12-25",
                "end_date": "2016-01-05",
            },
        ),
        (
            NASA_DAILY,
            {
                "place": "Atlantis",
                "parameters": ["precipitation"],
                "start_date": "2016-01-01",
                "end_date": "2016-01-05",
            },
        ),
        (
            NASA_DAILY,
            {
                "place": place,
                "parameters": ["precipitation"],
                "start_date": "1990-01-01",
                "end_date": "1990-01-05",
            },
        ),
        (
            NASA_SEASONAL,
            {
                "place": place,
                "parameter": "solar_irradiance_all_sky",
                "start_year": 2015,
                "end_year": 2016,
            },
        ),
        (
            NASA_SEASONAL,
            {
                "place": other,
                "parameter": "air_temperature_mean",
                "start_year": 2001,
                "end_year": 2024,
            },
        ),
        (
            NASA_PERIODS,
            {
                "place": place,
                "parameter": "air_temperature_mean",
                "period_1_start_year": 2015,
                "period_1_end_year": 2015,
                "period_2_start_year": 2016,
                "period_2_end_year": 2016,
            },
        ),
        (
            NASA_PERIODS,
            {
                "place": place,
                "parameter": "not_a_parameter",
                "period_1_start_year": 2015,
                "period_1_end_year": 2015,
                "period_2_start_year": 2016,
                "period_2_end_year": 2016,
            },
        ),
    ]


def collect(store_parent: Path) -> dict:
    """Run the fixed calls against a new test store under ``store_parent``."""

    from src.mcp.server import server
    from tests.unit.test_nasa_power_analysis import OTHER, PLACE, build_store

    store = build_store(Path(store_parent))
    previous = os.environ.get("NASA_POWER_STORE")
    os.environ["NASA_POWER_STORE"] = str(store)
    try:
        results = []
        for name, arguments in calls(PLACE, OTHER):
            result = asyncio.run(server.call_tool(name, arguments))
            results.append(
                {
                    "tool": name,
                    "arguments": arguments,
                    "is_error": bool(result.is_error),
                    "structured_content": result.structured_content,
                    "text": [getattr(item, "text", None) for item in result.content],
                }
            )
        lists = {}
        for tool in asyncio.run(server.list_tools()):
            for field, definition in tool.input_schema.get("properties", {}).items():
                enum = definition.get("enum") or definition.get("items", {}).get("enum")
                if field in ("place", "places", "area_name") and enum:
                    lists[f"{tool.name}.{field}"] = list(enum)
    finally:
        if previous is None:
            del os.environ["NASA_POWER_STORE"]
        else:
            os.environ["NASA_POWER_STORE"] = previous
    return {"results": results, "advertised_lists": lists}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    for name in SETTINGS:
        os.environ.pop(name, None)
    with tempfile.TemporaryDirectory() as folder:
        outputs = collect(Path(folder))
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    report = {
        "description": "Default-path outputs of every MCP tool (no setting set). "
        "Written by scripts/evaluation/default_path_outputs.py.",
        "generated_from_commit": commit,
        "calls": len(outputs["results"]),
        **outputs,
    }
    args.out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"commit": commit, "calls": report["calls"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
