"""Initial Team Aurora MCP server for prepared Global Solar Atlas data."""

from __future__ import annotations

import csv
import json
from mcp.server import MCPServer
from mcp.types import CallToolResult, TextContent

from typing import Any

from src.mcp.gsa_pilot_data import (
    PilotLocationError,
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


def _status_response(
    status: str,
    reason: str,
    message: str,
) -> dict[str, Any]:
    """Return an explicit non-numeric MCP status response."""
    return {
        "status": status,
        "value": None,
        "reason": reason,
        "message": message,
    }


def _error_response(
    reason: str,
    message: str,
) -> CallToolResult:
    """Return a structured MCP tool error with isError set to true."""
    payload = _status_response("error", reason, message)
    return CallToolResult(
        content=[
            TextContent(
                type="text",
                text=json.dumps(payload),
            )
        ],
        structuredContent=payload,
        isError=True,
    )


def _success_response(
    payload: dict[str, Any],
) -> CallToolResult:
    """Return a structured MCP result with isError set to false."""
    return CallToolResult(
        content=[
            TextContent(
                type="text",
                text=json.dumps(payload),
            )
        ],
        structuredContent=payload,
        isError=False,
    )


@server.tool()
def get_gsa_pilot_pvout(
    place: str,
    date: str | None = None,
    temporal_resolution: str = "long_term",
) -> CallToolResult:
    """Return annual long-term PVOUT for a prepared pilot location.

    The tool supports long-term climatology only. Dated and daily requests are
    explicitly unsupported rather than being answered with annual climatology.
    GSA NoData remains unavailable with a null value.
    """
    if date is not None or temporal_resolution != "long_term":
        return _success_response(
            _status_response(
                "unsupported",
                "temporal_not_available",
                (
                    "GSA pilot PVOUT provides long-term annual "
                    "climatology only; "
                    "dated or non-long-term requests are not supported."
                ),
            )
        )

    try:
        return _success_response(get_pilot_pvout_record(place))
    except PilotLocationError as exc:
        return _error_response(
            "invalid_parameter",
            str(exc),
        )
    except (OSError, RuntimeError, KeyError, ValueError, csv.Error):
        return _error_response(
            "data_access_failure",
            "The prepared GSA data or provenance metadata could not be read.",
        )


@server.tool()
def list_gsa_pilot_places() -> list[str]:
    """List the locations available in the prepared pilot GSA artifact."""
    return list_pilot_places()


if __name__ == "__main__":
    server.run(transport="stdio")
