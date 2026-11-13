"""01A-178: check that shortened tool descriptions keep every statement of
what a tool cannot answer.

Exit criterion: "Shortened tool descriptions keep every statement of what the
tool cannot answer (checked by the verifier against the v1 text)." This
module holds that check in two parts:

``INVENTORY``
    Every boundary statement in the metadata v1 descriptions (what a tool
    cannot answer, what its value is not, what must not be estimated or
    claimed), one item per statement. ``v1`` quotes the frozen text word for
    word (a unit test checks it is still there, so the inventory cannot drift
    from v1); ``keep`` lists the phrases a shortened text must still contain.
    The verifier reviews this list once against v1.
``check``
    Compares a set of model-facing texts with the inventory. A tool's text is
    its description plus its parameter descriptions, because the model reads
    both: a statement may move into a parameter description and still count.
    Matching ignores case and runs of whitespace; every ``keep`` phrase of an
    item must be present.

Usage (from the repository root): list the tools over stdio under a setting
and report every missing statement (exit status 1 if any is missing):

    python -m scripts.evaluation.cannot_answer_check
    python -m scripts.evaluation.cannot_answer_check \\
        --env TEAM_AURORA_TOOL_DESCRIPTIONS=short-v1 --out report.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

ROOT = Path(__file__).resolve().parents[2]

GSA_POINT = "get_global_solar_atlas_annual_pv_power_potential_at_location"
GSA_AREA = "get_global_solar_atlas_annual_pv_power_potential_area_mean"
DISCOVERY = "list_available_solar_and_weather_data_sources_and_locations"
NASA_DAILY = "get_nasa_power_daily_solar_and_weather_at_location"
GSA_COMPARE = "compare_global_solar_atlas_pv_power_potential_between_locations"
NASA_SEASONAL = "get_nasa_power_seasonal_cycle_at_location"
NASA_PERIODS = "compare_nasa_power_periods_at_location"


@dataclass(frozen=True)
class Statement:
    id: str
    tool: str
    v1: str
    keep: tuple[str, ...]


def _s(id: str, tool: str, v1: str, *keep: str) -> Statement:
    return Statement(id, tool, v1, keep or (v1,))


INVENTORY: tuple[Statement, ...] = (
    # GSA point value
    _s(
        "P1",
        GSA_POINT,
        "not a value for a specific year or day",
        "specific year or day",
    ),
    _s(
        "P2",
        GSA_POINT,
        "not current or forecast generation",
        "current or forecast generation",
    ),
    _s("P3", GSA_POINT, "not an estimate for a specific roof", "specific roof"),
    _s(
        "P4",
        GSA_POINT,
        "NASA irradiance (kWh/m2/day) is not PVOUT",
        "irradiance",
        "is not PVOUT",
    ),
    _s(
        "P5",
        GSA_POINT,
        "whether a specific roof or site is suitable",
        "roof or site is suitable",
    ),
    _s("P6", GSA_POINT, "whether or where to install"),
    _s(
        "P7",
        GSA_POINT,
        "costs, savings, payback or incentives",
        "costs",
        "savings",
        "payback",
        "incentives",
    ),
    _s("P8", GSA_POINT, "monthly PVOUT"),
    _s("P9", GSA_POINT, "or any forecast", "any forecast"),
    _s(
        "P10",
        GSA_POINT,
        'Do not name one of several places "best" when their values differ by '
        "less than 5 %",
        '"best"',
        "less than 5 %",
    ),
    _s(
        "P11",
        GSA_POINT,
        "say so, do not estimate",
    ),
    _s(
        "P12",
        GSA_POINT,
        "unsupported / temporal_not_available (any date",
        "temporal_not_available",
        "any date",
    ),
    # GSA area mean
    _s("A1", GSA_AREA, "is a rectangle, not the state border", "not the state border"),
    _s(
        "A2",
        GSA_AREA,
        "the value at any single place, roof or site inside the area",
        "single place, roof or site",
    ),
    _s("A3", GSA_AREA, "whether or where to install"),
    _s("A4", GSA_AREA, "costs and savings"),
    _s("A5", GSA_AREA, "report a partial area as partial"),
    # Discovery
    _s("D1", DISCOVERY, "metadata only, never data values", "never data values"),
    _s(
        "D2",
        DISCOVERY,
        "Forecasts, live or current generation, hourly data and arbitrary "
        "coordinates are outside every tool",
        "forecasts",
        "current generation",
        "hourly data",
        "arbitrary coordinates",
        "outside every tool",
    ),
    _s(
        "D3",
        DISCOVERY,
        "say the data is not available, without calling a tool",
        "say the data is not available",
        "without calling a tool",
    ),
    # NASA POWER daily
    _s(
        "N1",
        NASA_DAILY,
        "for 1 to 3 parameters and at most 31 days",
        "1 to 3",
        "31 days",
    ),
    _s("N2", NASA_DAILY, "do not assemble long periods with repeated daily calls"),
    _s("N3", NASA_DAILY, "not ground measurements or forecasts"),
    _s(
        "N4",
        NASA_DAILY,
        "not PV output: never report or compare it as GSA PVOUT",
        "not PV output",
        "never report or compare it as GSA PVOUT",
    ),
    _s(
        "N5",
        NASA_DAILY,
        "hourly or monthly, before 2001-01-01, or after the latest stored day",
        "hourly or monthly",
        "2001-01-01",
        "latest stored day",
    ),
    # GSA comparison
    _s("C1", GSA_COMPARE, "not scientific uncertainty"),
    _s(
        "C2",
        GSA_COMPARE,
        "say the ordering should not be relied on",
        "ordering should not be relied on",
    ),
    _s("C3", GSA_COMPARE, "a ranking of more than two places"),
    _s("C4", GSA_COMPARE, "NASA POWER values"),
    _s("C5", GSA_COMPARE, "a siting or installation recommendation"),
    _s("C6", GSA_COMPARE, "difference null; do not estimate"),
    # NASA POWER seasonal cycle
    _s(
        "S1",
        NASA_SEASONAL,
        "not one year's observations and not a forecast",
        "not one year's observations",
        "not a forecast",
    ),
    _s(
        "S2",
        NASA_SEASONAL,
        "for non-negative parameters only",
        "non-negative parameters only",
    ),
    _s("S3", NASA_SEASONAL, "not GSA PVOUT"),
    _s("S4", NASA_SEASONAL, "value null, do not estimate"),
    _s("S5", NASA_SEASONAL, "(at most 30)", "at most 30"),
    # NASA POWER period comparison
    _s("T1", NASA_PERIODS, "never for temperature"),
    _s(
        "T2",
        NASA_PERIODS,
        "not a trend, not a projection, not a significance test",
        "not a trend",
        "not a projection",
        "not a significance test",
    ),
    _s("T3", NASA_PERIODS, "Periods must not overlap", "must not overlap"),
    _s("T4", NASA_PERIODS, "value null, do not estimate"),
)


def normalise(text: str) -> str:
    return " ".join(text.casefold().split())


def tool_texts(tools: list[Mapping]) -> dict[str, str]:
    """Tool name -> description plus every parameter description."""
    texts = {}
    for tool in tools:
        schema = tool.get("input_schema") or tool.get("inputSchema") or {}
        parts = [tool.get("description") or ""]
        for definition in (schema.get("properties") or {}).values():
            parts.append(definition.get("description") or "")
        texts[tool["name"]] = "\n".join(parts)
    return texts


def check(texts: Mapping[str, str]) -> list[dict]:
    """One row per inventory item: kept, or the phrases that are missing."""
    rows = []
    for item in INVENTORY:
        text = normalise(texts.get(item.tool, ""))
        missing = [phrase for phrase in item.keep if normalise(phrase) not in text]
        rows.append(
            {
                "id": item.id,
                "tool": item.tool,
                "v1": item.v1,
                "kept": not missing and item.tool in texts,
                "missing": missing if item.tool in texts else ["(tool not listed)"],
            }
        )
    return rows


def _list_tools(env: Mapping[str, str]) -> list[dict]:
    from mcp import Client
    from mcp.client.stdio import StdioServerParameters

    async def run():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "src.mcp.server"],
            cwd=str(ROOT),
            env={**os.environ, **env},
        )
        async with Client(params, read_timeout_seconds=30) as client:
            return [
                {
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.input_schema,
                }
                for t in (await client.list_tools()).tools
            ]

    return asyncio.run(run())


SETTING_PREFIX = "TEAM_AURORA_"
NOT_RECORDED = "(value not recorded)"


def reported_settings(env: Mapping[str, str]) -> dict[str, str]:
    """The --env settings as the report shows them: values only for the
    server's model-facing switches (``TEAM_AURORA_*``), so a secret passed
    through ``--env`` never reaches the report."""
    return {
        name: value if name.startswith(SETTING_PREFIX) else NOT_RECORDED
        for name, value in env.items()
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--env",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="server setting to list the tools under (repeatable)",
    )
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    env = {}
    for pair in args.env:
        name, sep, value = pair.partition("=")
        if not sep or not re.fullmatch(r"[A-Z_][A-Z0-9_]*", name):
            parser.error(f"--env takes NAME=VALUE, not {pair!r}")
        env[name] = value
    rows = check(tool_texts(_list_tools(env)))
    lost = [row for row in rows if not row["kept"]]
    report = {
        "settings": reported_settings(env),
        "statements": len(rows),
        "kept": len(rows) - len(lost),
        "missing": lost,
        "kept_ids": [row["id"] for row in rows if row["kept"]],
        "keep_phrases": {item.id: list(item.keep) for item in INVENTORY},
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{report['kept']} of {len(rows)} cannot-answer statements kept")
    for row in lost:
        print(f"  MISSING {row['id']} {row['tool']}: {row['v1']!r} -> {row['missing']}")
    return 1 if lost else 0


if __name__ == "__main__":
    raise SystemExit(main())
