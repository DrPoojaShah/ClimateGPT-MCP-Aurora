"""Team Aurora MCP server for prepared solar and weather records.

Argument policy: every tool advertises ``additionalProperties: false`` and the
server validates call arguments against the advertised schema before the tool
runs. Unknown, missing or wrongly typed arguments return an explicit
``invalid_parameter`` error envelope instead of being dropped silently.
"""

from __future__ import annotations

import csv
import json
import os
from typing import Annotated, Any, Literal

from jsonschema import ValidationError, validate
from mcp.server import MCPServer
from mcp.types import CallToolResult, TextContent
from pydantic import Field

from src.mcp import model_facing
from src.mcp import tool_descriptions as describe
from src.mcp.gsa_comparison import ComparisonInputError, compare_records

from src.mcp.gsa_pilot_data import (
    PilotLocationError,
    RecordsSourceError,
    get_area_statistic_record,
    get_pilot_pvout_record,
    list_area_names,
    list_pilot_places,
)
from src.mcp.nasa_power_analysis import period_comparison, seasonal_cycle
from src.mcp.nasa_power_index import RESULT_CACHE
from src.mcp.tool_result_compaction import (
    append_full_result_audit,
    compact_gsa_comparison,
    compact_period_comparison,
    compact_seasonal_cycle,
)
from src.mcp.nasa_power_data import (
    NasaPowerDataError,
    NasaPowerRequestError,
    NasaPowerTemporalError,
    PARAMETER_CODES,
    get_daily_records,
    list_parameter_names,
    list_places as list_nasa_power_places,
    load_pointer as load_nasa_power_pointer,
    resolve_store as resolve_nasa_power_store,
    store_identity as nasa_power_store_identity,
)

_P = describe.PARAMETERS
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
    """Return a structured MCP result with isError set to false.

    The payload is unchanged unless a model-facing variant is selected
    (src/mcp/model_facing.py; off by default).
    """
    payload = model_facing.present_result(payload, model_facing.settings())
    return CallToolResult(
        content=[
            TextContent(
                type="text",
                text=json.dumps(payload, separators=(",", ":")),
            )
        ],
        structuredContent=payload,
        isError=False,
    )


PLACE_CODES_ENV = "TEAM_AURORA_PLACE_CODES"


def place_codes_enabled() -> bool:
    """True only when TEAM_AURORA_PLACE_CODES is "on" (off by default).

    Off: place arguments are the prepared labels only, exactly as before. On:
    a place ID, the label or a common name is accepted and resolved to one
    prepared place, or refused with the matching places
    (src/mcp/place_resolver.py, loaded only when on).
    """

    return os.environ.get(PLACE_CODES_ENV, "").strip().lower() == "on"


class TeamAuroraServer(MCPServer):
    """MCPServer that enforces the advertised argument contract."""

    async def list_tools(self):
        tools = await self._strict_tools()
        if place_codes_enabled():
            from src.mcp import place_resolver

            return place_resolver.advertised_tools(tools)
        return tools

    async def _strict_tools(self):
        """The tools with the prepared labels as the only place values."""

        tools = await super().list_tools()
        chosen = model_facing.settings()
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
                elif tool.name == "get_nasa_power_daily_solar_and_weather_at_location":
                    properties["place"]["enum"] = list_nasa_power_places()
                    parameter_schema = {
                        **properties["parameters"],
                        "minItems": 1,
                        "maxItems": 3,
                        "uniqueItems": True,
                    }
                    parameter_schema["items"] = {
                        **parameter_schema.get("items", {}),
                        "enum": list_parameter_names(),
                    }
                    properties["parameters"] = parameter_schema
                    date_pattern = r"^\d{4}-\d{2}-\d{2}$"
                    properties["start_date"]["pattern"] = date_pattern
                    properties["end_date"]["pattern"] = date_pattern
                elif tool.name in (
                    "get_nasa_power_seasonal_cycle_at_location",
                    "compare_nasa_power_periods_at_location",
                ):
                    properties["place"]["enum"] = list_nasa_power_places()
                    properties["parameter"]["enum"] = list_parameter_names()
                    for name, definition in properties.items():
                        if name.endswith("year"):
                            definition.update(
                                type="integer", minimum=2001, maximum=2100
                            )
                elif tool.name == (
                    "compare_global_solar_atlas_pv_power_potential_between_locations"
                ):
                    properties["places"].update(
                        minItems=2,
                        maxItems=2,
                        uniqueItems=True,
                        items={"type": "string", "enum": list_pilot_places()},
                    )
            except (*_DATA_ERRORS, csv.Error, NasaPowerDataError):
                # Keep discovery operational when a prepared source is
                # unavailable. The called tool returns data_access_failure.
                pass

            schema["properties"] = properties
            # Opt-in description and schema variants; not used by default.
            if not chosen.frozen:
                tool.description = model_facing.tool_description(
                    tool.name, chosen, tool.description
                )
                schema = model_facing.tool_schema(tool.name, schema, chosen)
            tool.input_schema = schema

        return tools

    async def call_tool(self, name, arguments, *args, **kwargs):
        if place_codes_enabled():
            from src.mcp import place_resolver

            arguments, refused = place_resolver.resolve_arguments(arguments)
            if refused is not None:
                return CallToolResult(
                    content=[TextContent(type="text", text=json.dumps(refused))],
                    structuredContent=refused,
                    isError=True,
                )
        tool = next(
            (tool for tool in await self._strict_tools() if tool.name == name), None
        )
        if tool is None:
            return _error_response("invalid_parameter", "Unknown Team Aurora tool.")
        try:
            validate(arguments or {}, tool.input_schema)
        except ValidationError as exc:
            return _error_response(
                "invalid_parameter",
                "Arguments must match the advertised tool schema "
                f"({exc.message}). Unknown arguments are not ignored.",
            )
        return await super().call_tool(name, arguments, *args, **kwargs)


SERVER_VERSION = "0.4.0"
# Part of the optional NASA POWER result-cache key (01A-219): change it when a
# NASA POWER tool's output changes for the same data and arguments.
NASA_TOOL_VERSION = f"{SERVER_VERSION}+01A-219+01A-216-v1.1r2+01A-216-v1.2r1"


def _nasa_cached(tool: str, arguments: dict[str, Any], compute):
    """compute(), memoised when NASA_POWER_RESULT_CACHE is set (off by default).

    Keyed by tool, tool version, the current data file identity and the
    normalised arguments. Only successful results are stored: every exception
    propagates and is mapped exactly as before.
    """
    return RESULT_CACHE.get_or_compute(
        tool, NASA_TOOL_VERSION, arguments, nasa_power_store_identity, compute
    )


server = TeamAuroraServer(
    "Team Aurora Solar and Weather MCP Server",
    version=SERVER_VERSION,
    instructions=(
        "Provides long-term Global Solar Atlas PV power potential and stored "
        "daily NASA POWER solar and weather data for prepared locations, with "
        "two calculated summaries of the stored NASA POWER days (seasonal "
        "cycle and period comparison) that are labelled as derived. "
        "The sources retain separate scientific meanings and units. The "
        "server does not provide forecasts, current generation, arbitrary "
        "coordinates or query-time source API access."
    ),
)


_GSA_DECISION_LIMITS = [
    (
        "Solar resource only: land, grid connection, demand, cost, incentives "
        "and permits are not included, so this value cannot decide whether or "
        "where to install."
    ),
    "Long-term average, not a value for a specific year or day, and not a forecast.",
]
GSA_POINT_LIMITATIONS = [
    (
        "Area-level estimate for the ~1 km grid cell around the place; it "
        "cannot confirm whether a specific roof or site is suitable "
        "(orientation, shading, structure)."
    ),
    *_GSA_DECISION_LIMITS,
]
GSA_POINT_LIMITATIONS_COMPACT = [
    (
        "Area-level PVOUT estimate for the ~1 km grid cell near the place; it "
        "cannot confirm whether a specific roof or site is suitable "
        "(orientation, shading, structure)."
    ),
    (
        "Solar resource only; excludes land, grid connection, demand, cost, "
        "incentives and permits; it cannot decide whether or where to install."
    ),
    "Long-term average, not a specific year or day, and not a forecast.",
]
GSA_AREA_LIMITATIONS = [
    (
        "Mean of the valid ~1 km cells in a rectangular area; it does not "
        "describe any single place, roof or site inside it."
    ),
    *_GSA_DECISION_LIMITS,
]


def _with_limitations(record: dict[str, Any], limitations: list[str]) -> dict:
    """Add plain-sentence limitations to an available record (01A-178)."""
    if record.get("status") != "available":
        return record
    return {**record, "limitations": list(limitations)}


@server.tool(description=describe.GSA_AT_LOCATION)
def get_global_solar_atlas_annual_pv_power_potential_at_location(
    place: Annotated[str, Field(description=_P["gsa_place"])],
    date: Annotated[str | None, Field(description=_P["gsa_date"])] = None,
    temporal_resolution: Annotated[
        str, Field(description=_P["gsa_temporal_resolution"])
    ] = "long_term",
) -> CallToolResult:
    """Return annual long-term PVOUT for a prepared pilot location.

    The tool supports long-term climatology only. Dated and daily requests are
    explicitly unsupported rather than being answered with annual climatology.
    GSA NoData remains unavailable with a null value. Records are served
    from the processed 01A-77 artifact; an available record also carries a
    plain-sentence limitations list (01A-178).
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
        limitations = (
            GSA_POINT_LIMITATIONS_COMPACT
            if model_facing.settings().result_format == model_facing.COMPACT_V2
            else GSA_POINT_LIMITATIONS
        )
        payload = _with_limitations(get_pilot_pvout_record(place), limitations)
        if model_facing.settings().result_format == model_facing.COMPACT_V2:
            payload = model_facing.compact_gsa_annual_result_v2(payload)
        return _success_response(payload)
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


@server.tool(description=describe.GSA_AREA_MEAN)
def get_global_solar_atlas_annual_pv_power_potential_area_mean(
    area_name: Annotated[
        str, Field(description=_P["area_name"])
    ] = "Virginia bounding box",
) -> CallToolResult:
    """Return the area statistic record for a prepared area, with limitations.

    The record carries the statistic, aggregation method, weighting, the
    expected/valid/missing cell counts, cell-count coverage and completeness,
    so a partial aggregate is never presented as a complete one.
    """
    try:
        return _success_response(
            _with_limitations(
                get_area_statistic_record(area_name), GSA_AREA_LIMITATIONS
            )
        )
    except PilotLocationError as exc:
        return _error_response("invalid_parameter", str(exc))
    except _DATA_ERRORS:
        return _error_response(
            "data_access_failure",
            "The prepared GSA processed records could not be read.",
        )


@server.tool(description=describe.DISCOVERY)
def list_available_solar_and_weather_data_sources_and_locations(
    source: Annotated[
        Literal["global_solar_atlas", "nasa_power"] | None,
        Field(description=_P["source"]),
    ] = None,
) -> CallToolResult:
    """Describe available solar/weather sources, locations and limitations.

    This discovery tool returns metadata only. It does not merge or return
    values from Global Solar Atlas and NASA POWER.
    """
    try:
        details = []

        if source in (None, "global_solar_atlas"):
            sample = get_pilot_pvout_record(list_pilot_places()[0])
            details.append(
                {
                    "source": "global_solar_atlas",
                    "source_id": "gsa",
                    "provider": (
                        "Global Solar Atlas 2.0, developed and operated by "
                        "Solargis s.r.o. on behalf of the World Bank Group, "
                        "with funding from ESMAP"
                    ),
                    "dataset_version": sample["dataset_version"],
                    "source_version": sample["source_version"],
                    "locations": list_pilot_places(),
                    "areas": list_area_names(),
                    "parameters": [
                        {
                            "name": "annual_pv_power_potential",
                            "source_code": "PVOUT",
                            "unit": "kWh/kWp/day",
                            "temporal_resolution": "long_term",
                            "resolution_arcsec": 30.0,
                        }
                    ],
                    "period": sample["period_description"],
                    "licence": (
                        "CC BY 4.0 with the mandatory WIPO mediation / "
                        "UNCITRAL arbitration addition stated in the "
                        "Global Solar Atlas Terms of Use"
                    ),
                    "attribution": (
                        "Data obtained from the Global Solar Atlas 2.0, a "
                        "free, web-based application developed and operated "
                        "by the company Solargis s.r.o. on behalf of the "
                        "World Bank Group, utilizing Solargis data, with "
                        "funding provided by the Energy Sector Management "
                        "Assistance Program (ESMAP). For additional "
                        "information: https://globalsolaratlas.info"
                    ),
                    "unsupported_request_types": [
                        "historical dated PVOUT",
                        "daily or hourly PVOUT",
                        "current photovoltaic generation",
                        "forecasts",
                        "arbitrary coordinates",
                        "site-specific roof engineering",
                    ],
                }
            )

        if source in (None, "nasa_power"):
            try:
                pointer = load_nasa_power_pointer(resolve_nasa_power_store())
                latest = pointer["latest_validated_date"]
                units = {
                    "ALLSKY_SFC_SW_DWN": "kWh/m2/day",
                    "CLRSKY_SFC_SW_DWN": "kWh/m2/day",
                    "CLOUD_AMT": "%",
                    "T2M": "degC",
                    "T2M_MAX": "degC",
                    "T2M_MIN": "degC",
                    "PRECTOTCORR": "mm/day",
                }
                resolutions = {
                    "ALLSKY_SFC_SW_DWN": 3600.0,
                    "CLRSKY_SFC_SW_DWN": 3600.0,
                    "CLOUD_AMT": 3600.0,
                    "T2M": 2250.0,
                    "T2M_MAX": 2250.0,
                    "T2M_MIN": 2250.0,
                    "PRECTOTCORR": 2250.0,
                }
                details.append(
                    {
                        "source": "nasa_power",
                        "source_id": "nasa_power",
                        "provider": "NASA Langley Research Center POWER Project",
                        "dataset_version": pointer["dataset_version"],
                        "locations": list_nasa_power_places(),
                        "areas": [],
                        "parameters": [
                            {
                                "name": name,
                                "source_code": code,
                                "unit": units[code],
                                "temporal_resolution": "daily",
                                "resolution_arcsec": resolutions[code],
                                "available_from": "2001-01-01",
                                "available_through": latest[code],
                            }
                            for name, code in PARAMETER_CODES.items()
                        ],
                        "period": (
                            "Daily historical data from 2001-01-01 through each "
                            "parameter's latest validated date"
                        ),
                        "licence": "CC BY 4.0",
                        "attribution": (
                            "Data from the NASA Langley Research Center "
                            "POWER Project."
                        ),
                        "unsupported_request_types": [
                            "hourly values in Sprint 3",
                            "forecasts",
                            "future dates",
                            "dates before 2001-01-01",
                            "arbitrary coordinates",
                            "more than 31 days per direct retrieval",
                            "more than three parameters per direct retrieval",
                        ],
                    }
                )

            except NasaPowerDataError:
                if source == "nasa_power":
                    raise
        return _success_response({"sources": details})
    except PilotLocationError as exc:
        return _error_response("invalid_parameter", str(exc))
    except (*_DATA_ERRORS, csv.Error, NasaPowerDataError):
        return _error_response(
            "data_access_failure",
            "The prepared source metadata could not be read.",
        )


@server.tool(description=describe.NASA_POWER_DAILY)
def get_nasa_power_daily_solar_and_weather_at_location(
    place: Annotated[str, Field(description=_P["nasa_place"])],
    parameters: Annotated[list[str], Field(description=_P["nasa_parameters"])],
    start_date: Annotated[str, Field(description=_P["start_date"])],
    end_date: Annotated[str, Field(description=_P["end_date"])],
    temporal_resolution: Annotated[
        Literal["daily", "hourly", "monthly"],
        Field(description=_P["nasa_temporal_resolution"]),
    ] = "daily",
) -> CallToolResult:
    """Return bounded NASA POWER daily solar and weather values.

    The tool reads only the published Team Aurora NASA POWER store. It returns
    at most 31 inclusive days for one canonical place and one to three approved
    parameters. Hourly and monthly requests are explicitly unsupported.
    """
    if temporal_resolution != "daily":
        return _success_response(
            _status_response(
                "unsupported",
                "temporal_not_available",
                (
                    "The Sprint 3 NASA POWER store provides daily values only. "
                    "Hourly data are out of scope, and monthly values require "
                    "a separately documented calculated-summary tool."
                ),
            )
        )

    try:
        arguments = {
            "place": place,
            "parameters": parameters,
            "start_date": start_date,
            "end_date": end_date,
        }
        series = _nasa_cached(
            "get_nasa_power_daily_solar_and_weather_at_location",
            arguments,
            lambda: get_daily_records(**arguments),
        )
        payload = {
            "series": series,
            "limitations": [
                (
                    "NASA POWER values are dated grid-cell estimates, "
                    "not site measurements or forecasts."
                ),
                (
                    "Recent values may be provisional and may be revised "
                    "by the provider."
                ),
                (
                    "NASA POWER irradiance is not Global Solar Atlas "
                    "photovoltaic power potential and is not numerically "
                    "interchangeable with it."
                ),
            ],
            "source_details_tool": (
                "list_available_solar_and_weather_data_sources_and_locations"
            ),
        }
        if model_facing.settings().result_format == model_facing.COMPACT_V2:
            payload = model_facing.compact_daily_result_v2(payload)
        return _success_response(payload)
    except NasaPowerRequestError as exc:
        return _error_response("invalid_parameter", str(exc))
    except NasaPowerTemporalError as exc:
        return _success_response(
            _status_response(
                "unsupported",
                "temporal_not_available",
                str(exc),
            )
        )
    except NasaPowerDataError:
        return _error_response(
            "data_access_failure",
            "The published NASA POWER data store could not be read.",
        )


@server.tool(description=describe.GSA_COMPARE)
def compare_global_solar_atlas_pv_power_potential_between_locations(
    places: Annotated[list[str], Field(description=_P["places"])],
) -> CallToolResult:
    """Compare annual long-term GSA PVOUT for exactly two distinct pilot places.

    places[0] is A and places[1] is B. Returns both unchanged source records
    and a validated derived A-minus-B record in kWh/kWp/day.
    Unavailable operands produce an unavailable comparison with null value.
    The within_uncertainty field means abs(A-B)/B < 0.05, a project comparison
    threshold, not validated scientific uncertainty. The flag is null when
    B is zero. Dated observations, NASA values and multi-place rankings are
    outside this operation.
    """
    if (
        not isinstance(places, list)
        or len(places) != 2
        or any(not isinstance(place, str) or not place.strip() for place in places)
    ):
        return _error_response(
            "invalid_parameter",
            "Provide exactly two distinct prepared pilot place names.",
        )
    try:
        tool = "compare_global_solar_atlas_pv_power_potential_between_locations"
        arguments = {"places": places}
        record_a = get_pilot_pvout_record(places[0])
        record_b = get_pilot_pvout_record(places[1])
        full_result = compare_records(record_a, record_b)
        append_full_result_audit(tool, arguments, full_result)
        chosen = model_facing.settings()
        payload = compact_gsa_comparison(
            full_result,
            places,
            experiment=chosen.result_format == model_facing.COMPACT_V2,
        )
        return _success_response(payload)
    except (PilotLocationError, ComparisonInputError) as exc:
        return _error_response("invalid_parameter", str(exc))
    except (*_DATA_ERRORS, csv.Error):
        return _error_response(
            "data_access_failure",
            "The prepared GSA data or provenance metadata could not be read.",
        )


def _analysis_limits_response(exc: Exception) -> CallToolResult | None:
    """Map analysis exceptions to the explicit non-numeric envelopes."""
    if isinstance(exc, NasaPowerRequestError):
        return _error_response("invalid_parameter", str(exc))
    if isinstance(exc, NasaPowerTemporalError):
        return _success_response(
            _status_response("unsupported", "temporal_not_available", str(exc))
        )
    if isinstance(exc, NasaPowerDataError):
        return _error_response(
            "data_access_failure",
            "The published NASA POWER data store could not be read.",
        )
    return None


@server.tool(description=describe.NASA_SEASONAL_CYCLE)
def get_nasa_power_seasonal_cycle_at_location(
    place: Annotated[str, Field(description=_P["analysis_place"])],
    parameter: Annotated[str, Field(description=_P["analysis_parameter"])],
    start_year: Annotated[int, Field(description=_P["start_year"])],
    end_year: Annotated[int, Field(description=_P["end_year"])],
) -> CallToolResult:
    """Return the mean annual cycle of one NASA POWER parameter at one place.

    Calculated from the stored daily values over whole calendar years
    start_year..end_year (at most 30): twelve monthly climatological means,
    the highest and lowest month, their range and, for non-negative
    parameters only, the lowest-to-highest ratio. Every value is a derived
    record (data_basis derived) with its counts and coverage; a month needs
    at least three valid years and the window at least 80 % valid days,
    otherwise insufficient_data is returned with no value. Typical values for
    the stated years, not observations of one year, not a forecast.
    """
    try:
        tool = "get_nasa_power_seasonal_cycle_at_location"
        arguments = {
            "place": place,
            "parameter": parameter,
            "start_year": start_year,
            "end_year": end_year,
        }
        full_result = _nasa_cached(
            tool,
            arguments,
            lambda: seasonal_cycle(place, parameter, start_year, end_year),
        )
        append_full_result_audit(tool, arguments, full_result)
        chosen = model_facing.settings()
        payload = compact_seasonal_cycle(
            full_result,
            experiment=chosen.result_format == model_facing.COMPACT_V2,
        )
        return _success_response(payload)
    except (
        NasaPowerRequestError,
        NasaPowerTemporalError,
        NasaPowerDataError,
    ) as exc:
        return _analysis_limits_response(exc)


@server.tool(description=describe.NASA_PERIOD_COMPARE)
def compare_nasa_power_periods_at_location(
    place: Annotated[str, Field(description=_P["analysis_place"])],
    parameter: Annotated[str, Field(description=_P["analysis_parameter"])],
    period_1_start_year: Annotated[int, Field(description=_P["period_1_start_year"])],
    period_1_end_year: Annotated[int, Field(description=_P["period_1_end_year"])],
    period_2_start_year: Annotated[int, Field(description=_P["period_2_start_year"])],
    period_2_end_year: Annotated[int, Field(description=_P["period_2_end_year"])],
) -> CallToolResult:
    """Compare two multi-year periods of one NASA POWER parameter at one place.

    Period 2 minus period 1, from calendar-day-weighted annual means of monthly
    means of the stored daily values; periods are whole calendar years, do not
    overlap, and period 1 comes first. Returns the two period-mean records
    (derived) and one comparison record, with the year-to-year spread over all
    complete years and the difference in units of that spread. A percentage
    change is given for non-negative parameters only, never for temperature.
    Each period needs at least three complete years, otherwise
    insufficient_data with no value. A comparison of two means: not a trend,
    not a projection, not a significance test.
    """
    try:
        tool = "compare_nasa_power_periods_at_location"
        arguments = {
            "place": place,
            "parameter": parameter,
            "period_1": [period_1_start_year, period_1_end_year],
            "period_2": [period_2_start_year, period_2_end_year],
        }
        full_result = _nasa_cached(
            tool,
            arguments,
            lambda: period_comparison(
                place,
                parameter,
                (period_1_start_year, period_1_end_year),
                (period_2_start_year, period_2_end_year),
            ),
        )
        append_full_result_audit(tool, arguments, full_result)
        return _success_response(compact_period_comparison(full_result))
    except (
        NasaPowerRequestError,
        NasaPowerTemporalError,
        NasaPowerDataError,
    ) as exc:
        return _analysis_limits_response(exc)


TRANSPORT_ENV = "MCP_TRANSPORT"


def main(argv=None) -> int:
    """Start the server over stdio (default) or Streamable HTTP (01A-214).

    ``--transport`` wins over the MCP_TRANSPORT environment variable. Without
    either, the server runs over stdio exactly as before.
    """
    import argparse
    import os
    import sys

    parser = argparse.ArgumentParser(
        prog="python -m src.mcp.server",
        description="Run the Team Aurora MCP server.",
    )
    parser.add_argument(
        "--transport",
        choices=("stdio", "http"),
        help=f"stdio (default) or http; overrides {TRANSPORT_ENV}",
    )
    args = parser.parse_args(argv)
    transport = (
        args.transport or os.environ.get(TRANSPORT_ENV, "").strip().lower() or "stdio"
    )

    if transport == "stdio":
        server.run(transport="stdio")
        return 0
    if transport != "http":
        print(f"error: {TRANSPORT_ENV} must be stdio or http", file=sys.stderr)
        return 2

    from src.mcp.http_transport import http_settings, run_http

    try:
        settings = http_settings()
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    run_http(server, settings)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
