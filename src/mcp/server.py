"""Initial Team Aurora MCP server for prepared Global Solar Atlas data."""

from __future__ import annotations

import csv
import json
import logging
from typing import Any

from jsonschema import ValidationError, validate
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import UnexpectedToolError
from mcp.types import CallToolResult, TextContent

from src.mcp.gsa_pilot_data import (
    get_pilot_pvout_record,
    InvalidPilotPlace,
    list_pilot_places,
)


def _error(reason: str, message: str) -> CallToolResult:
    """Transport errors are envelopes, not fabricated ADR point records."""
    payload = {"status": "error", "reason": reason, "value": None, "message": message}
    return CallToolResult(
        is_error=True,
        structured_content=payload,
        content=[TextContent(type="text", text=json.dumps(payload))],
    )


class GSAServer(MCPServer):
    """Enforce the advertised argument contract before SDK coercion."""

    async def list_tools(self):
        tools = await super().list_tools()
        for tool in tools:
            tool.input_schema = {**tool.input_schema, "additionalProperties": False}
        return tools

    async def call_tool(self, name, arguments, context=None):
        tool = next(
            (tool for tool in await self.list_tools() if tool.name == name), None
        )
        if tool is None:
            return _error("invalid_parameter", "Unknown GSA tool.")
        try:
            validate(arguments, tool.input_schema)
        except ValidationError:
            return _error(
                "invalid_parameter",
                "Arguments must match the advertised tool schema; "
                "dated, daily, current and forecast requests are not supported.",
            )
        try:
            return await super().call_tool(name, arguments, context)
        except UnexpectedToolError as exc:
            # SDK tool execution wraps application exceptions. Inspect their
            # types, never forward the exception text or internal filesystem paths.
            cause = exc
            data_failure = False
            while cause is not None:
                if isinstance(cause, InvalidPilotPlace):
                    return _error(
                        "invalid_parameter",
                        "Place is not in the prepared pilot artifact. "
                        "Use list_gsa_pilot_places for supported names.",
                    )
                if isinstance(
                    cause,
                    (OSError, ValueError, KeyError, TypeError, RuntimeError, csv.Error),
                ):
                    data_failure = True
                cause = cause.__cause__
            if not data_failure:
                raise
            logging.getLogger(__name__).exception("GSA tool data access failed")
            return _error(
                "data_access_failure",
                "Prepared GSA data could not be read or validated.",
            )


server = GSAServer(
    "Team Aurora GSA MCP Server",
    version="0.1.0",
    instructions=(
        "Provides long-term Global Solar Atlas PVOUT climatology from the "
        "committed Team Aurora pilot artifact. It does not provide historical "
        "observations, current generation, or forecasts."
    ),
)


@server.tool()
def get_gsa_pilot_pvout(
    place: str, date: str | None = None, temporal_resolution: str = "long_term"
) -> CallToolResult:
    """Return annual long-term PVOUT for a prepared pilot location.

    Use an exact place name from list_gsa_pilot_places. The response includes
    provenance, unit, spatial resolution, and temporal interpretation metadata.
    GSA NoData is returned explicitly as unavailable with a null value.
    """
    if date is not None or temporal_resolution != "long_term":
        payload = {
            "status": "unsupported",
            "reason": "temporal_not_available",
            "value": None,
            "message": "GSA pilot PVOUT provides long-term annual climatology only; "
            "dated or non-long-term requests are not supported.",
        }
    else:
        payload = get_pilot_pvout_record(place)
    return CallToolResult(
        is_error=False,
        structured_content=payload,
        content=[TextContent(type="text", text=json.dumps(payload))],
    )


@server.tool()
def list_gsa_pilot_places() -> list[str]:
    """List the locations available in the prepared pilot GSA artifact."""
    return list_pilot_places()


if __name__ == "__main__":
    server.run(transport="stdio")
