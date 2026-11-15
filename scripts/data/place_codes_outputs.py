"""What the MCP server shows and returns, for comparison with ``main``.

Draft card "Adopt a Standard Place-Code Convention". The place list gained
code columns that no tool reads. To prove that nothing the model sees has
changed, this script records:

* ``tool_list``: every tool as the server advertises it (name, description
  and full input schema, with the place lists), read from the repository's
  place list with no NASA POWER store setting;
* ``nasa_roster``: the NASA POWER place names read from the place list;
* ``results``: the result of a fixed set of calls to every tool (values,
  unavailable values and errors) against a small NASA POWER store written for
  the purpose and the repository's Global Solar Atlas files;
* with ``--replay RUN.json``: instead, the result of every tool call stored
  in a runner evidence file, against whatever stores the settings name.

It imports nothing from this branch, so it runs unchanged on ``main``::

    git worktree add /tmp/main-wt origin/main
    cd /tmp/main-wt && PYTHONPATH=. python \\
        <this checkout>/scripts/data/place_codes_outputs.py \\
        --out <this checkout>/tests/fixtures/mcp/place_codes_outputs_main.json

The file holds the SHA-256 of each tool and of each result (``--full FILE``
also writes the outputs themselves). ``tests/unit/test_place_codes_no_effect.py``
and ``test_place_codes_switch.py`` run the same collection on the current
checkout and require the same checksums, which means byte-identical JSON. Regenerate the file from
``main`` only when ``main`` itself changes a tool. No model request is sent.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SETTINGS = (
    "NASA_POWER_STORE",
    "NASA_POWER_PLACES",
    "NASA_POWER_INDEX",
    "NASA_POWER_SQLITE",
    "NASA_POWER_RESULT_CACHE",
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


def calls(place: str, other: str, labels: list[str]) -> list[tuple[str, dict]]:
    """The fixed calls: every prepared label, then values, errors and gaps."""

    fixed = [(GSA_POINT, {"place": label}) for label in labels]
    fixed += [
        (GSA_POINT, {"place": "  phoenix, us "}),
        (GSA_POINT, {"place": "Madrid"}),
        (GSA_POINT, {"place": "geonames:3117735"}),
        (GSA_POINT, {"place": "ESP"}),
        (GSA_POINT, {"place": "Richmond, VA", "date": "2020-06-01"}),
        (GSA_AREA, {"area_name": "Virginia bounding box"}),
        (GSA_AREA, {"area_name": "US-VA"}),
        (GSA_COMPARE, {"places": ["Richmond, VA", "Norfolk, VA"]}),
        (GSA_COMPARE, {"places": ["Nairobi, Kenya", "Berlin, Germany"]}),
        (GSA_COMPARE, {"places": ["Richmond, VA", "Virginia bounding box"]}),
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
                "place": "geonames:4758023",
                "parameters": ["precipitation"],
                "start_date": "2016-01-01",
                "end_date": "2016-01-05",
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
                "place": "Fairfax",
                "parameter": "air_temperature_mean",
                "period_1_start_year": 2015,
                "period_1_end_year": 2015,
                "period_2_start_year": 2016,
                "period_2_end_year": 2016,
            },
        ),
    ]
    return fixed


def _tool_list(server) -> list[dict]:
    return [
        {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.input_schema,
        }
        for tool in asyncio.run(server.list_tools())
    ]


def _call(server, name: str, arguments: dict) -> dict:
    result = asyncio.run(server.call_tool(name, arguments))
    return {
        "tool": name,
        "arguments": arguments,
        "result": json.loads(result.model_dump_json(by_alias=True)),
    }


def collect(store_parent: Path) -> dict:
    """Tool list, roster and fixed-call results of this checkout."""

    from src.mcp.gsa_pilot_data import list_pilot_places
    from src.mcp.nasa_power_data import list_places
    from src.mcp.server import server
    from tests.unit.test_nasa_power_analysis import OTHER, PLACE, build_store

    saved = {name: os.environ.pop(name) for name in SETTINGS if name in os.environ}
    try:
        tool_list = _tool_list(server)
        roster = list_places()
        labels = list_pilot_places()
        os.environ["NASA_POWER_STORE"] = str(build_store(Path(store_parent)))
        results = [
            _call(server, name, arguments)
            for name, arguments in calls(PLACE, OTHER, labels)
        ]
        tool_list_with_store = _tool_list(server)
    finally:
        os.environ.pop("NASA_POWER_STORE", None)
        os.environ.update(saved)
    return {
        "tool_list": tool_list,
        "nasa_roster": roster,
        "results": results,
        "tool_list_with_test_store": tool_list_with_store,
    }


def replay(run_file: Path) -> dict:
    """Result of every tool call stored in a runner evidence file."""

    from src.mcp.server import server

    run = json.loads(Path(run_file).read_text(encoding="utf-8"))
    results = [
        _call(server, call["name"], call["arguments"])
        for item in run["results"]
        for call in item.get("tool_calls") or []
    ]
    return {"run_file": Path(run_file).name, "tool_list": _tool_list(server)} | {
        "results": results
    }


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value).encode("utf-8")).hexdigest()


def summarise(outputs: dict) -> dict:
    """The outputs with every tool and every result replaced by its SHA-256.

    Equal summaries mean byte-identical outputs. The names, arguments and
    error flags stay readable, so a difference names the tool or call.
    """

    return {
        "sha256_of_tool_list": digest(outputs["tool_list"]),
        "sha256_of_results": digest(outputs["results"]),
        "nasa_roster": outputs.get("nasa_roster"),
        "tool_list": [
            {"name": tool["name"], "sha256": digest(tool)}
            for tool in outputs["tool_list"]
        ],
        "tool_list_with_test_store": [
            {"name": tool["name"], "sha256": digest(tool)}
            for tool in outputs.get("tool_list_with_test_store", [])
        ],
        "results": [
            {
                "tool": result["tool"],
                "arguments": result["arguments"],
                "is_error": bool(result["result"]["isError"]),
                "sha256": digest(result),
            }
            for result in outputs["results"]
        ],
    }


def _lines(name: str, items: list) -> str:
    """A JSON list written one item per line."""

    body = ",\n".join("  " + json.dumps(item) for item in items)
    return f' "{name}": [\n{body}\n ]'


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--replay", type=Path, help="runner evidence JSON to replay")
    parser.add_argument("--full", type=Path, help="also write the full outputs here")
    args = parser.parse_args(argv)
    if args.replay:
        outputs = replay(args.replay)
    else:
        with tempfile.TemporaryDirectory() as folder:
            outputs = collect(Path(folder))
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    summary = summarise(outputs)
    head = {
        "description": "SHA-256 of the tool list and of every tool result of the "
        "MCP server. Written by scripts/data/place_codes_outputs.py; --full "
        "writes the outputs themselves.",
        "generated_from_commit": commit,
        "calls": len(outputs["results"]),
        "sha256_of_tool_list": summary["sha256_of_tool_list"],
        "sha256_of_results": summary["sha256_of_results"],
    }
    if args.replay:
        head["run_file"] = outputs["run_file"]
    parts = [f" {json.dumps(key)}: {json.dumps(value)}" for key, value in head.items()]
    if summary["nasa_roster"] is not None:
        parts.append(f' "nasa_roster": {json.dumps(summary["nasa_roster"])}')
    for name in ("tool_list", "tool_list_with_test_store", "results"):
        if summary[name]:
            parts.append(_lines(name, summary[name]))
    args.out.write_text("{\n" + ",\n".join(parts) + "\n}\n", encoding="utf-8")
    if args.full:
        args.full.write_text(
            json.dumps({**head, **outputs}, indent=1) + "\n", encoding="utf-8"
        )
    print(json.dumps(head))
    return 0


if __name__ == "__main__":
    sys.exit(main())
