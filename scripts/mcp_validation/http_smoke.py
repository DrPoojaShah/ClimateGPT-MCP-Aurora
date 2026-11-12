"""Smoke test of the Team Aurora MCP server over HTTP (01A-213).

It talks to a running server (for example the Docker container) over the MCP
Streamable HTTP transport and checks three things:

1. the server lists exactly the seven tools;
2. one sample call of every tool succeeds over HTTP;
3. the same calls over stdio (a server started by this script in the same
   environment) return the same results, error flags and tool schemas.

Usage (inside the harness container the server is ``http://mcp-server:8000/mcp``):

    python -m scripts.mcp_validation.http_smoke --url http://mcp-server:8000/mcp

The sample calls use the same prepared places and NASA POWER store as the
evaluation. Exit code 0 when everything matches, 1 otherwise.
"""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters

ROOT = Path(__file__).resolve().parents[2]

EXPECTED_TOOLS = {
    "compare_global_solar_atlas_pv_power_potential_between_locations",
    "compare_nasa_power_periods_at_location",
    "get_global_solar_atlas_annual_pv_power_potential_area_mean",
    "get_global_solar_atlas_annual_pv_power_potential_at_location",
    "get_nasa_power_daily_solar_and_weather_at_location",
    "get_nasa_power_seasonal_cycle_at_location",
    "list_available_solar_and_weather_data_sources_and_locations",
}

# One call per tool, with the arguments of the question that first used it in
# the before sample (docs/evaluation/01A-223).
SAMPLE_CALLS = [
    (
        "list_available_solar_and_weather_data_sources_and_locations",
        {"source": "global_solar_atlas"},
    ),
    (
        "get_global_solar_atlas_annual_pv_power_potential_at_location",
        {"place": "Fairfax, VA (GMU)"},
    ),
    (
        "get_global_solar_atlas_annual_pv_power_potential_area_mean",
        {"area_name": "Virginia bounding box"},
    ),
    (
        "compare_global_solar_atlas_pv_power_potential_between_locations",
        {"places": ["Harrisonburg, VA", "Virginia Beach, VA"]},
    ),
    (
        "get_nasa_power_seasonal_cycle_at_location",
        {
            "place": "Fairfax, VA (GMU)",
            "parameter": "solar_irradiance_all_sky",
            "start_year": 2015,
            "end_year": 2024,
        },
    ),
    (
        "get_nasa_power_daily_solar_and_weather_at_location",
        {
            "place": "Phoenix, US",
            "parameters": ["solar_irradiance_all_sky"],
            "start_date": "2020-01-01",
            "end_date": "2020-01-31",
        },
    ),
    (
        "compare_nasa_power_periods_at_location",
        {
            "place": "Santiago, Chile",
            "parameter": "precipitation",
            "period_1_start_year": 2001,
            "period_1_end_year": 2010,
            "period_2_start_year": 2011,
            "period_2_end_year": 2020,
        },
    ),
]


def stdio_params():
    env = {k: v for k, v in os.environ.items() if not k.startswith("MCP_HTTP")}
    env.pop("MCP_TRANSPORT", None)
    return StdioServerParameters(
        command=sys.executable, args=["-m", "src.mcp.server"], cwd=str(ROOT), env=env
    )


async def exchange(target, timeout):
    """Discovery plus every sample call, over one client session."""
    async with asyncio.timeout(timeout):
        async with Client(target, read_timeout_seconds=30) as client:
            tools = (await client.list_tools()).tools
            results = [
                await client.call_tool(name, args) for name, args in SAMPLE_CALLS
            ]
    schemas = {t.name: (t.description, t.input_schema) for t in tools}
    answers = [
        (r.is_error, r.structured_content, [c.text for c in r.content]) for r in results
    ]
    return schemas, answers


def short(text, limit=300):
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit] + " ..."


def show_details(http_schemas, stdio_schemas, http_answers, stdio_answers):
    """Say what differs or failed, so a FAIL can be understood from the output alone."""
    print("--- details ---")
    for (name, _), a, b in zip(SAMPLE_CALLS, http_answers, stdio_answers):
        if a[0] or b[0] or a != b:
            print(f"{name}")
            print(f"  HTTP : is_error={a[0]} {short(' '.join(a[2]))}")
            print(f"  stdio: is_error={b[0]} {short(' '.join(b[2]))}")
    for name in sorted(set(http_schemas) | set(stdio_schemas)):
        a, b = http_schemas.get(name), stdio_schemas.get(name)
        if a != b:
            print(f"schema differs for {name}")
            if a is None or b is None:
                print("  listed over only one transport")
                continue
            if a[0] != b[0]:
                print(f"  description HTTP : {short(a[0], 160)}")
                print(f"  description stdio: {short(b[0], 160)}")
            if a[1] != b[1]:
                print(f"  schema HTTP : {short(json.dumps(a[1], sort_keys=True), 200)}")
                print(f"  schema stdio: {short(json.dumps(b[1], sort_keys=True), 200)}")
    print("--- end of details ---")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--url",
        default="http://127.0.0.1:8000/mcp",
        help="MCP endpoint of the running server",
    )
    parser.add_argument(
        "--timeout", type=int, default=180, help="seconds allowed per transport"
    )
    parser.add_argument("--out", help="write the result as JSON to this file")
    args = parser.parse_args(argv)

    http_schemas, http_answers = asyncio.run(exchange(args.url, args.timeout))
    stdio_schemas, stdio_answers = asyncio.run(exchange(stdio_params(), args.timeout))

    names = set(http_schemas)
    checks = [
        (
            "seven tools listed over HTTP",
            names == EXPECTED_TOOLS,
            sorted(names ^ EXPECTED_TOOLS),
        ),
        (
            "every sample call succeeded over HTTP",
            not any(a[0] for a in http_answers),
            [SAMPLE_CALLS[i][0] for i, a in enumerate(http_answers) if a[0]],
        ),
        (
            "tool names, descriptions and schemas equal over HTTP and stdio",
            http_schemas == stdio_schemas,
            [],
        ),
        (
            "every result equal over HTTP and stdio",
            http_answers == stdio_answers,
            [
                SAMPLE_CALLS[i][0]
                for i, (a, b) in enumerate(zip(http_answers, stdio_answers))
                if a != b
            ],
        ),
    ]
    ok = True
    for label, passed, detail in checks:
        print(
            ("PASS  " if passed else "FAIL  ")
            + label
            + (f"  {detail}" if detail and not passed else "")
        )
        ok = ok and passed
    if not ok:
        show_details(http_schemas, stdio_schemas, http_answers, stdio_answers)
    print(f"{len(SAMPLE_CALLS)} sample calls, one per tool; endpoint {args.url}")
    if args.out:
        Path(args.out).write_text(
            json.dumps(
                {
                    "url": args.url,
                    "tools": sorted(names),
                    "passed": ok,
                    "checks": [{"check": c[0], "passed": c[1]} for c in checks],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
