"""Team Aurora MCP server for the processed Global Solar Atlas PVOUT records.

Argument policy: every tool advertises ``additionalProperties: false`` and the
server validates call arguments against the advertised schema before the tool
runs. Unknown, missing or wrongly typed arguments return an explicit
``invalid_parameter`` error envelope instead of being dropped silently.
"""

from __future__ import annotations

import csv
import json
from typing import Any, Literal

from jsonschema import ValidationError, validate
from mcp.server import MCPServer
from mcp.types import CallToolResult, TextContent

from src.mcp.gsa_pilot_data import (
    PilotLocationError,
    RecordsSourceError,
    get_area_statistic_record,
    get_pilot_pvout_record,
    list_area_names,
    list_pilot_places,
)

_DATA_ERRORS = (RecordsSourceError, OSError, RuntimeError, KeyError, ValueError)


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


class GSAServer(MCPServer):
    """MCPServer that enforces the advertised argument contract."""

    async def list_tools(self):
        tools = await super().list_tools()
        for tool in tools:
            schema = {
                **tool.input_schema,
                "additionalProperties": False,
            }
            properties = {
                name: {**definition}
                for name, definition in schema.get("properties", {}).items()
            }

            try:
                if (
                    tool.name == "get_global_solar_atlas_annual_"
                    "pv_power_potential_at_location"
                ):
                    properties["place"]["enum"] = list_pilot_places()
                elif (
                    tool.name == "get_global_solar_atlas_annual_"
                    "pv_power_potential_area_mean"
                ):
                    properties["area_name"]["enum"] = list_area_names()
            except (*_DATA_ERRORS, csv.Error):
                # Keep discovery operational when the records source is
                # unavailable. The called tool returns data_access_failure.
                pass

            schema["properties"] = properties
            tool.input_schema = schema

        return tools

    async def call_tool(self, name, arguments, *args, **kwargs):
        tool = next(
            (tool for tool in await self.list_tools() if tool.name == name), None
        )
        if tool is None:
            return _error_response("invalid_parameter", "Unknown GSA tool.")
        try:
            validate(arguments or {}, tool.input_schema)
        except ValidationError as exc:
            return _error_response(
                "invalid_parameter",
                "Arguments must match the advertised tool schema "
                f"({exc.message}). Unknown arguments are not ignored.",
            )
        return await super().call_tool(name, arguments, *args, **kwargs)


server = GSAServer(
    "Team Aurora GSA MCP Server",
    version="0.2.0",
    instructions=(
        "Provides long-term Global Solar Atlas PVOUT climatology from the "
        "Team Aurora processed records (task 01A-77): annual point values for "
        "the pilot locations and one area statistic. It does not provide "
        "historical observations, current generation, or forecasts."
    ),
)


@server.tool()
def get_global_solar_atlas_annual_pv_power_potential_at_location(
    place: str,
    date: str | None = None,
    temporal_resolution: str = "long_term",
) -> CallToolResult:
    """Return annual long-term PVOUT for a prepared pilot location.

    The tool supports long-term climatology only. Dated and daily requests are
    explicitly unsupported rather than being answered with annual climatology.
    GSA NoData remains unavailable with a null value. Records are served
    unchanged from the processed 01A-77 artifact.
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
    except (*_DATA_ERRORS, csv.Error):
        return _error_response(
            "data_access_failure",
            "The prepared GSA data or provenance metadata could not be read.",
        )


@server.tool()
def get_global_solar_atlas_annual_pv_power_potential_area_mean(
    area_name: str = "Virginia bounding box",
) -> CallToolResult:
    """Return the area statistic record for a prepared area, unchanged.

    The record carries the statistic, aggregation method, weighting, the
    expected/valid/missing cell counts, cell-count coverage and completeness,
    so a partial aggregate is never presented as a complete one.
    """
    try:
        return _success_response(get_area_statistic_record(area_name))
    except PilotLocationError as exc:
        return _error_response("invalid_parameter", str(exc))
    except _DATA_ERRORS:
        return _error_response(
            "data_access_failure",
            "The prepared GSA processed records could not be read.",
        )


@server.tool()
def list_global_solar_atlas_available_pv_power_potential_geographies(
    geography_type: Literal["location", "area"],
) -> list[str]:
    """List supported location or area names for annual PV power potential.

    ``geography_type="location"`` returns prepared point locations.
    ``geography_type="area"`` returns defined regions with area-mean records.
    """
    if geography_type == "location":
        return list_pilot_places()
    return list_area_names()


if __name__ == "__main__":
    server.run(transport="stdio")
