"""Show the Aurora MCP server answering real tool calls, for a demonstration.

Starts the team's MCP server as a separate process, connects to it as an MCP
client over stdio, lists the tools it offers and calls them with a few
inputs: a normal place, an area, a place with no data, and a place that is
not stored. Nothing is changed; no key, network or LLM is needed.

Usage (from the repository root, in the MCP environment):
    python -m scripts.mcp_validation.demo
"""

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCATION = "get_global_solar_atlas_annual_pv_power_potential_at_location"
AREA = "get_global_solar_atlas_annual_pv_power_potential_area_mean"
CALLS = [
    ("A normal place", LOCATION, {"place": "Fairfax, VA (GMU)"}),
    ("An area mean", AREA, {"area_name": "Virginia bounding box"}),
    ("A place with no data", LOCATION, {"place": "Reykjavik, Iceland"}),
    ("A place that is not stored", LOCATION, {"place": "Paris"}),
]
SHOWN = ("status", "reason", "value", "unit", "data_basis", "coverage", "message")


def payload(result):
    if result.structured_content is not None:
        return result.structured_content
    return {"text": " ".join(getattr(c, "text", "") for c in result.content)}


def find(data, key):
    """The first value of ``key`` anywhere in a nested result."""
    if isinstance(data, dict):
        if key in data:
            return data[key]
        for value in data.values():
            found = find(value, key)
            if found is not None:
                return found
    if isinstance(data, list):
        for value in data:
            found = find(value, key)
            if found is not None:
                return found
    return None


async def main():
    from mcp import Client
    from mcp.client.stdio import StdioServerParameters

    params = StdioServerParameters(
        command=sys.executable, args=["-m", "src.mcp.server"], cwd=str(ROOT)
    )
    async with Client(params, read_timeout_seconds=30) as client:
        tools = (await client.list_tools()).tools
        print(f"Connected to the Aurora MCP server. Tools offered: {len(tools)}")
        for tool in tools:
            print(f"  - {tool.name}")
        for title, name, arguments in CALLS:
            print(f"\n{title}")
            print(f"  call: {name}")
            print(f"  arguments: {json.dumps(arguments)}")
            try:
                result = await client.call_tool(name, arguments)
            except Exception as exc:  # the server refused the request
                print(f"  refused: {str(exc)[:200]}")
                continue
            data = payload(result)
            print(f"  is_error: {getattr(result, 'is_error', None)}")
            for key in SHOWN:
                value = find(data, key)
                if value is not None:
                    print(f"  {key}: {str(value)[:160]}")


if __name__ == "__main__":
    asyncio.run(main())
