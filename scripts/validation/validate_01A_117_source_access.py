"""Generate MCP source-access validation evidence for 01A-117."""

from __future__ import annotations

import json
import runpy
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs/mcp/evidence/01A-117/mcp-source-access-validation.json"


def serialise(value):
    if hasattr(value, "model_dump"):
        return serialise(value.model_dump(mode="json"))
    if isinstance(value, dict):
        return {str(k): serialise(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serialise(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


# Reuse the project's real MCP stdio test helper.
test_module = runpy.run_path(str(ROOT / "tests/mcp/test_gsa_server.py"))
exchange = test_module["exchange"]

GSA = "get_global_solar_atlas_annual_pv_power_potential_at_location"
NASA = "get_nasa_power_daily_solar_and_weather_at_location"
DISCOVERY = "list_available_solar_and_weather_data_sources_and_locations"


cases = [
    {
        "id": "source_discovery",
        "tool": DISCOVERY,
        "arguments": {},
        "expected": (
            "GSA and NASA POWER appear separately with source-specific "
            "variables, units, temporal scope and limitations."
        ),
    },
    {
        "id": "gsa_fairfax_valid",
        "tool": GSA,
        "arguments": {"place": "Fairfax, VA (GMU)"},
        "expected": (
            "Available GSA PVOUT record using kWh/kWp/day and " "long_term_climatology."
        ),
    },
    {
        "id": "gsa_reykjavik_nodata",
        "tool": GSA,
        "arguments": {"place": "Reykjavik, Iceland"},
        "expected": (
            "Canonical Reykjavik resolves to unavailable with null value "
            "and masked_in_bounds reason."
        ),
    },
    {
        "id": "gsa_reykjavik_short_name",
        "tool": GSA,
        "arguments": {"place": "Reykjavik"},
        "expected": "Non-canonical shortened place is rejected.",
    },
    {
        "id": "gsa_unknown_place",
        "tool": GSA,
        "arguments": {"place": "Unknown Place"},
        "expected": "Unsupported place is rejected.",
    },
    {
        "id": "gsa_ambiguous_arlington",
        "tool": GSA,
        "arguments": {"place": "Arlington"},
        "expected": (
            "Ambiguous shortened place is rejected with invalid_parameter "
            "and no canonical location is silently selected."
        ),
    },
    {
        "id": "gsa_dated_request",
        "tool": GSA,
        "arguments": {
            "place": "Fairfax, VA (GMU)",
            "date": "2025-01-01",
        },
        "expected": (
            "Historical dated PVOUT request returns explicit temporal "
            "unsupported status."
        ),
    },
    {
        "id": "nasa_fairfax_irradiance",
        "tool": NASA,
        "arguments": {
            "place": "Fairfax, VA (GMU)",
            "parameters": ["solar_irradiance_all_sky"],
            "start_date": "2001-01-01",
            "end_date": "2001-01-01",
        },
        "expected": (
            "NASA POWER irradiance retains NASA source metadata, "
            "daily historical meaning and kWh/m2/day."
        ),
    },
    {
        "id": "nasa_fairfax_temperature",
        "tool": NASA,
        "arguments": {
            "place": "Fairfax, VA (GMU)",
            "parameters": ["air_temperature_mean"],
            "start_date": "2001-01-01",
            "end_date": "2001-01-01",
        },
        "expected": "NASA POWER temperature retains degC and daily meaning.",
    },
    {
        "id": "nasa_reykjavik_canonical",
        "tool": NASA,
        "arguments": {
            "place": "Reykjavik, Iceland",
            "parameters": ["solar_irradiance_all_sky"],
            "start_date": "2001-01-01",
            "end_date": "2001-01-01",
        },
        "expected": "Canonical Reykjavik is accepted.",
    },
    {
        "id": "nasa_reykjavik_short_name",
        "tool": NASA,
        "arguments": {
            "place": "Reykjavik",
            "parameters": ["solar_irradiance_all_sky"],
            "start_date": "2001-01-01",
            "end_date": "2001-01-01",
        },
        "expected": "Non-canonical shortened place is rejected.",
    },
    {
        "id": "nasa_unknown_place",
        "tool": NASA,
        "arguments": {
            "place": "Unknown Place",
            "parameters": ["solar_irradiance_all_sky"],
            "start_date": "2001-01-01",
            "end_date": "2001-01-01",
        },
        "expected": "Unsupported NASA POWER place is rejected.",
    },
    {
        "id": "nasa_ambiguous_arlington",
        "tool": NASA,
        "arguments": {
            "place": "Arlington",
            "parameters": ["solar_irradiance_all_sky"],
            "start_date": "2001-01-01",
            "end_date": "2001-01-01",
        },
        "expected": (
            "Ambiguous shortened place is rejected with invalid_parameter "
            "and no canonical location is silently selected."
        ),
    },
    {
        "id": "nasa_invalid_parameter",
        "tool": NASA,
        "arguments": {
            "place": "Fairfax, VA (GMU)",
            "parameters": ["not_approved"],
            "start_date": "2001-01-01",
            "end_date": "2001-01-01",
        },
        "expected": "Unsupported parameter returns invalid_parameter.",
    },
    {
        "id": "nasa_hourly_unsupported",
        "tool": NASA,
        "arguments": {
            "place": "Fairfax, VA (GMU)",
            "parameters": ["solar_irradiance_all_sky"],
            "start_date": "2001-01-01",
            "end_date": "2001-01-01",
            "temporal_resolution": "hourly",
        },
        "expected": ("Hourly request returns unsupported / temporal_not_available."),
    },
    {
        "id": "nasa_before_2001",
        "tool": NASA,
        "arguments": {
            "place": "Fairfax, VA (GMU)",
            "parameters": ["solar_irradiance_all_sky"],
            "start_date": "2000-12-31",
            "end_date": "2000-12-31",
        },
        "expected": (
            "Request before supported NASA POWER period is explicitly unsupported."
        ),
    },
]


requests = [(case["tool"], case["arguments"]) for case in cases]
discovery, results = exchange(requests)

if len(results) != len(cases):
    raise RuntimeError(f"Expected {len(cases)} MCP results, received {len(results)}.")

for case, result in zip(cases, results):
    case["is_error"] = bool(getattr(result, "is_error", False))
    case["structured_content"] = serialise(getattr(result, "structured_content", None))
    case["raw_result"] = serialise(result)


tools = getattr(discovery, "tools", [])
tool_names = [getattr(tool, "name", str(tool)) for tool in tools]

commit = subprocess.check_output(
    ["git", "rev-parse", "HEAD"],
    cwd=ROOT,
    text=True,
).strip()

evidence = {
    "task": "01A-117",
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "validated_commit": commit,
    "transport": "MCP stdio via tests/mcp/test_gsa_server.py exchange helper",
    "server": "python -m src.mcp.server",
    "discovered_tools": tool_names,
    "cases": cases,
}

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(
    json.dumps(evidence, indent=2) + "\n",
    encoding="utf-8",
)

print("Wrote:", OUT)
print("Validated commit:", commit)
print("Discovered tools:", len(tool_names))
print("Evidence cases:", len(cases))
print()

for case in cases:
    content = case["structured_content"]

    if isinstance(content, dict) and "series" in content:
        series = content["series"]
        records = series.get("records", []) if isinstance(series, dict) else []

        statuses = sorted(
            {
                r.get("status")
                for r in records
                if isinstance(r, dict) and r.get("status")
            }
        )
        units = sorted(
            {r.get("unit") for r in records if isinstance(r, dict) and r.get("unit")}
        )

        print(
            case["id"],
            "| error =",
            case["is_error"],
            "| records =",
            len(records),
            "| statuses =",
            statuses,
            "| units =",
            units,
        )

    elif isinstance(content, dict):
        print(
            case["id"],
            "| error =",
            case["is_error"],
            "| status =",
            content.get("status"),
            "| reason =",
            content.get("reason"),
        )

    else:
        print(
            case["id"],
            "| error =",
            case["is_error"],
            "| structured_content =",
            type(content).__name__,
        )
