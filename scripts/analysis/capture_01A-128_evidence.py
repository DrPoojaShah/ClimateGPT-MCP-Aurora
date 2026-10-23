"""Capture 01A-128 analysis-tool evidence through the real MCP stdio transport.

Usage (from the repository root):

    python scripts/analysis/capture_01A-128_evidence.py --store /srv/team-aurora/data/nasa_power_sprint3 \
        --out docs/mcp/evidence/01A-128

Runs the two calculated-summary tools for the independently checked example of
01A-127 (Fairfax, all-sky irradiance, 2015-2019 vs 2020-2024; seasonal cycle
2015-2024) plus the temperature form, and writes one JSON file per call with
the request, the raw MCP result and the git commit. Standard library plus the
mcp SDK only; no network beyond the local subprocess.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters

ROOT = Path(__file__).resolve().parents[2]
PLACE = "Fairfax, VA (GMU)"
CALLS = [
    (
        "seasonal-cycle-fairfax-irradiance-2015-2024",
        "get_nasa_power_seasonal_cycle_at_location",
        {
            "place": PLACE,
            "parameter": "solar_irradiance_all_sky",
            "start_year": 2015,
            "end_year": 2024,
        },
    ),
    (
        "seasonal-cycle-fairfax-temperature-2015-2024",
        "get_nasa_power_seasonal_cycle_at_location",
        {
            "place": PLACE,
            "parameter": "air_temperature_mean",
            "start_year": 2015,
            "end_year": 2024,
        },
    ),
    (
        "period-comparison-fairfax-irradiance-2015-2019-vs-2020-2024",
        "compare_nasa_power_periods_at_location",
        {
            "place": PLACE,
            "parameter": "solar_irradiance_all_sky",
            "period_1_start_year": 2015,
            "period_1_end_year": 2019,
            "period_2_start_year": 2020,
            "period_2_end_year": 2024,
        },
    ),
    (
        "period-comparison-fairfax-temperature-2015-2019-vs-2020-2024",
        "compare_nasa_power_periods_at_location",
        {
            "place": PLACE,
            "parameter": "air_temperature_mean",
            "period_1_start_year": 2015,
            "period_1_end_year": 2019,
            "period_2_start_year": 2020,
            "period_2_end_year": 2024,
        },
    ),
    (
        "period-comparison-fairfax-too-few-years",
        "compare_nasa_power_periods_at_location",
        {
            "place": PLACE,
            "parameter": "solar_irradiance_all_sky",
            "period_1_start_year": 2015,
            "period_1_end_year": 2016,
            "period_2_start_year": 2023,
            "period_2_end_year": 2024,
        },
    ),
]


def git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


async def capture(store: Path, out: Path, label: str) -> None:
    env = {**os.environ, "NASA_POWER_STORE": str(store)}
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "src.mcp.server"], cwd=str(ROOT), env=env
    )
    out.mkdir(parents=True, exist_ok=True)
    async with Client(params, read_timeout_seconds=120) as client:
        tools = {tool.name for tool in (await client.list_tools()).tools}
        for name, tool, arguments in CALLS:
            assert tool in tools, tool
            result = await client.call_tool(tool, arguments)
            payload = {
                "task": "01A-128",
                "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "commit": git_commit(),
                "store": label,
                "transport": "stdio",
                "tool": tool,
                "arguments": arguments,
                "is_error": result.is_error,
                "structured_content": result.structured_content,
            }
            (out / f"{name}.json").write_text(
                json.dumps(payload, indent=1) + "\n", encoding="utf-8"
            )
            print(name, "error" if result.is_error else "ok")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", required=True, help="NASA POWER store directory")
    parser.add_argument("--out", default=ROOT / "docs/mcp/evidence/01A-128")
    parser.add_argument(
        "--label",
        default="published store",
        help="how to label the store in the evidence (e.g. 'VM aurora real store')",
    )
    args = parser.parse_args()
    asyncio.run(capture(Path(args.store), Path(args.out), args.label))


if __name__ == "__main__":
    main()
