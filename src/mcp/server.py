"""Initial Team Aurora MCP server for prepared Global Solar Atlas data."""

from __future__ import annotations

from typing import Any

from mcp.server import MCPServer

from src.mcp.gsa_pilot_data import (
    get_pilot_pvout_record,
    list_pilot_places,
)

server = MCPServer(
    "Team Aurora GSA MCP Server",
    version="0.1.0",
    instructions=(
        "Provides long-term Global Solar Atlas PVOUT climatology from the "
        "committed Team Aurora pilot artifact. It does not provide historical "
        "observations, current generation, or forecasts."
    ),
)


@server.tool()
def get_gsa_pilot_pvout(place: str) -> dict[str, Any]:
    """Return annual long-term PVOUT for a prepared pilot location.

    Use an exact place name from list_gsa_pilot_places. The response includes
    provenance, unit, spatial resolution, and temporal interpretation metadata.
    GSA NoData is returned explicitly as unavailable with a null value.
    """
    return get_pilot_pvout_record(place)


@server.tool()
def list_gsa_pilot_places() -> list[str]:
    """List the locations available in the prepared pilot GSA artifact."""
    return list_pilot_places()


if __name__ == "__main__":
    server.run(transport="stdio")
