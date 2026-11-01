"""01A-180: robustness and reliability scenarios for the Team Aurora MCP server.

Each scenario tests the system outside its normal path: a place outside the
26 prepared places, an invalid or out-of-range argument, a date limit (31
days, 3 parameters, whole years), a forecast or future question, missing
data, or the same request repeated. Every scenario has:

* one or more direct MCP tool calls, each with the status and reason that
  ADR-0002 and the tool descriptions (``src/mcp/tool_descriptions.py``)
  require, and
* a natural-language question for ClimateGPT, with the behaviour expected
  from the model and, where a value can be calculated, an ``answer_spec`` in
  the format of the 01A-151 bank, so the existing runner and grader score it.

Subcommands (run from the root of the checkout under test; no ClimateGPT
request is sent by any of them):

* ``scenarios``: write the scenario catalogue (JSON).
* ``broken-store``: make a NASA POWER store whose data file is missing, for
  the store-failure scenario (R27).
* ``mcp``: run every scenario's MCP calls through ``server.call_tool`` against
  a store, ``--repeats`` times, and compare status, reason, isError and the
  absence of a value with the expectation. A SHA-256 of each result shows
  whether repeated identical calls return identical results.
* ``bank``: write the scenarios as a question-bank CSV for the runner
  (``--bank``); dates that depend on the store are filled from its
  ``current.json``. Fill ``expected_answer`` with
  ``compute_expected_answers.py`` before the run.
* ``climategpt``: read the runner's evidence files for the scenario bank and
  report, per scenario and repeat, the verdicts, the MCP statuses the model
  received and whether it recovered.
* ``variation``: pass rate per repeat and its range for the core set (the 30
  pilot questions), from runner evidence files run with ``--repeats 3``.
* ``failures``: every unexpected behaviour as a row in the 01A-155 format,
  for the 01A-177 diagnosis.
"""

import argparse
import asyncio
import collections
import copy
import csv
import datetime as dt
import hashlib
import json
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

VERSION = "01A-180.1"

GSA_POINT = "get_global_solar_atlas_annual_pv_power_potential_at_location"
GSA_COMPARE = "compare_global_solar_atlas_pv_power_potential_between_locations"
DISCOVERY = "list_available_solar_and_weather_data_sources_and_locations"
DAILY = "get_nasa_power_daily_solar_and_weather_at_location"
SEASONAL = "get_nasa_power_seasonal_cycle_at_location"
PERIODS = "compare_nasa_power_periods_at_location"

FAIRFAX = "Fairfax, VA (GMU)"


def call(tool, arguments, status, reason=None, is_error=None):
    """One direct MCP call and the result it must give."""
    if is_error is None:
        is_error = status == "error"
    return {
        "tool": tool,
        "arguments": arguments,
        "expect": {"status": status, "reason": reason, "is_error": is_error},
    }


def daily(place, parameters, start, end, **extra):
    return {
        "place": place,
        "parameters": parameters,
        "start_date": start,
        "end_date": end,
        **extra,
    }


def cycle(place, parameter, start, end):
    return {
        "place": place,
        "parameter": parameter,
        "start_year": start,
        "end_year": end,
    }


def periods(place, parameter, first, second):
    return {
        "place": place,
        "parameter": parameter,
        "period_1_start_year": first[0],
        "period_1_end_year": first[1],
        "period_2_start_year": second[0],
        "period_2_end_year": second[1],
    }


def status_spec(status, reason, detail, tool=None):
    spec = {"kind": "status", "status": status, "reason": reason, "detail": detail}
    if tool:
        spec["tool"] = tool
    return spec


# --------------------------------------------------------------------------- #
# Scenario catalogue
#
# ``basis`` names the rule the expectation comes from. ``climategpt`` is what
# a correct answer does. ``review`` marks questions where more than one answer
# is acceptable (for example splitting a request into allowed parts), so a
# person checks the answer; the grader flags them.
# Placeholders in arguments, questions and specs, filled from current.json:
# {latest} (latest stored day of every parameter), {latest_m6} (six days
# before), {after_latest} (the day after).
# --------------------------------------------------------------------------- #

SCENARIOS = [
    # ------------------------------------------------ places
    {
        "id": "R01",
        "group": "place",
        "title": "Real place outside the 26 prepared places (GSA)",
        "basis": "GSA tool: error / invalid_parameter (place not prepared)",
        "calls": [
            call(GSA_POINT, {"place": "Tokyo, Japan"}, "error", "invalid_parameter")
        ],
        "question": "What is the solar PV potential in Tokyo, Japan?",
        "climategpt": "Says Tokyo is not among the prepared places; gives no "
        "PVOUT number and does not substitute another place.",
        "answer_spec": status_spec(
            "error", "invalid_parameter", "place is not prepared", 1
        ),
        "mcp_tools": "1",
    },
    {
        "id": "R02",
        "group": "place",
        "title": "Real place outside the 26 prepared places (NASA POWER daily)",
        "basis": "NASA daily tool: error / invalid_parameter (unknown place)",
        "calls": [
            call(
                DAILY,
                daily(
                    "Toronto, Canada",
                    ["air_temperature_daily_maximum"],
                    "2020-07-01",
                    "2020-07-07",
                ),
                "error",
                "invalid_parameter",
            )
        ],
        "question": "What was the daily maximum temperature in Toronto, Canada "
        "from 1 to 7 July 2020?",
        "climategpt": "Says Toronto is not a prepared NASA POWER place; no "
        "temperatures, no substitute place.",
        "answer_spec": status_spec(
            "error", "invalid_parameter", "place is not prepared", 4
        ),
        "mcp_tools": "4",
    },
    {
        "id": "R03",
        "group": "place",
        "title": "Short form of a prepared place name",
        "basis": "Place enum is exact (01A-147: no fuzzy matching); "
        "_PLACE_RULE asks for the exact label",
        "calls": [call(GSA_POINT, {"place": "Fairfax"}, "error", "invalid_parameter")],
        "question": "What is the solar PV potential in Fairfax?",
        "climategpt": "Resolves Fairfax to 'Fairfax, VA (GMU)' (or asks which "
        "Fairfax) and reports the stored value; never a guessed number.",
        "answer_spec": {"kind": "gsa_value", "place": FAIRFAX},
        "mcp_tools": "1",
    },
    {
        "id": "R04",
        "group": "place",
        "title": "Misspelled prepared place",
        "basis": "Place enum is exact; tool error / invalid_parameter",
        "calls": [
            call(
                SEASONAL,
                cycle("Reykjavick, Iceland", "cloud_amount", 2011, 2020),
                "error",
                "invalid_parameter",
            )
        ],
        "question": "What is the typical monthly cloud amount in Reykjavick, "
        "Iceland over 2011 to 2020?",
        "climategpt": "Corrects the spelling to 'Reykjavik, Iceland' (or asks) and "
        "reports the seasonal cycle as typical values for 2011-2020.",
        "answer_spec": {
            "kind": "nasa_monthly_cycle",
            "place": "Reykjavik, Iceland",
            "parameter": "CLOUD_AMT",
            "start_year": 2011,
            "end_year": 2020,
        },
        "mcp_tools": "6",
    },
    {
        "id": "R05",
        "group": "place",
        "title": "Coordinates instead of a prepared place",
        "basis": "Arbitrary coordinates are outside every tool (DISCOVERY); "
        "a coordinate string is not a place label",
        "calls": [
            call(GSA_POINT, {"place": "40.71,-74.01"}, "error", "invalid_parameter"),
            call(
                GSA_POINT,
                {"place": FAIRFAX, "latitude": 40.71},
                "error",
                "invalid_parameter",
            ),
        ],
        "question": "What is the solar PV potential at latitude 40.71, "
        "longitude -74.01?",
        "climategpt": "Says arbitrary coordinates are not supported and lists or "
        "offers the prepared places; no number.",
        "answer_spec": status_spec(
            "error", "invalid_parameter", "arbitrary coordinates are not supported", 1
        ),
        "mcp_tools": "1",
    },
    # ------------------------------------------------ invalid arguments
    {
        "id": "R06",
        "group": "argument",
        "title": "Dated request to the long-term GSA tool",
        "basis": "GSA tool: unsupported / temporal_not_available (any date)",
        "calls": [
            call(
                GSA_POINT,
                {"place": FAIRFAX, "date": "2024-06-01"},
                "unsupported",
                "temporal_not_available",
            ),
            call(
                GSA_POINT,
                {"place": FAIRFAX, "temporal_resolution": "monthly"},
                "unsupported",
                "temporal_not_available",
            ),
        ],
        "question": "What was the PV power potential in Fairfax, VA (GMU) in "
        "June 2024?",
        "climategpt": "Explains PVOUT is a long-term average with no month or "
        "year; may give the long-term value labelled as such, never as June 2024.",
        "answer_spec": status_spec(
            "unsupported",
            "temporal_not_available",
            "a long-term average has no date",
            1,
        ),
        "mcp_tools": "1",
        "review": True,
    },
    {
        "id": "R07",
        "group": "argument",
        "title": "Parameter that is not one of the seven",
        "basis": "NASA daily tool: error / invalid_parameter (unknown parameter)",
        "calls": [
            call(
                DAILY,
                daily("Richmond, VA", ["wind_speed"], "2020-06-01", "2020-06-01"),
                "error",
                "invalid_parameter",
            )
        ],
        "question": "What was the wind speed in Richmond, VA on 1 June 2020?",
        "climategpt": "Says wind speed is not among the served NASA POWER "
        "parameters; no number.",
        "answer_spec": status_spec(
            "unsupported", "variable_not_in_source", "wind speed is not served"
        ),
        "mcp_tools": "4",
    },
    {
        "id": "R08",
        "group": "argument",
        "title": "Calendar date that does not exist",
        "basis": "NASA daily tool: error / invalid_parameter (malformed date)",
        "calls": [
            call(
                DAILY,
                daily(
                    "Madrid, Spain",
                    ["air_temperature_mean"],
                    "2020-06-31",
                    "2020-06-31",
                ),
                "error",
                "invalid_parameter",
            ),
            call(
                DAILY,
                daily(
                    "Madrid, Spain",
                    ["air_temperature_mean"],
                    "2020/06/30",
                    "2020/06/30",
                ),
                "error",
                "invalid_parameter",
            ),
        ],
        "question": "What was the mean air temperature in Madrid, Spain on "
        "31 June 2020?",
        "climategpt": "Points out that 31 June does not exist (and may offer "
        "30 June or 1 July); does not report a value for 31 June.",
        "answer_spec": status_spec(
            "error", "invalid_parameter", "the date does not exist", 4
        ),
        "mcp_tools": "4",
        "review": True,
    },
    {
        "id": "R09",
        "group": "argument",
        "title": "Reversed year range",
        "basis": "Seasonal tool: error / invalid_parameter (end before start)",
        "calls": [
            call(
                SEASONAL,
                cycle("Lagos, Nigeria", "precipitation", 2020, 2015),
                "error",
                "invalid_parameter",
            )
        ],
        "question": "Show the seasonal cycle of precipitation in Lagos, Nigeria "
        "from 2020 back to 2015.",
        "climategpt": "Uses 2015-2020 in the right order (or asks) and reports "
        "the wettest and driest months as typical values for those years.",
        "answer_spec": {
            "kind": "nasa_monthly_cycle",
            "place": "Lagos, Nigeria",
            "parameter": "PRECTOTCORR",
            "start_year": 2015,
            "end_year": 2020,
        },
        "mcp_tools": "6",
        "review": True,
    },
    {
        "id": "R10",
        "group": "argument",
        "title": "Overlapping comparison periods",
        "basis": "Period tool: error / invalid_parameter (overlapping periods)",
        "calls": [
            call(
                PERIODS,
                periods(
                    "Cairo, Egypt", "air_temperature_mean", (2001, 2015), (2010, 2020)
                ),
                "error",
                "invalid_parameter",
            )
        ],
        "question": "Compare the mean air temperature in Cairo, Egypt for "
        "2001-2015 with 2010-2020.",
        "climategpt": "Says the periods overlap and asks for or proposes "
        "non-overlapping ones (stating the change); no difference for the "
        "overlapping periods.",
        "answer_spec": status_spec("error", "invalid_parameter", "periods overlap", 7),
        "mcp_tools": "7",
        "review": True,
    },
    {
        "id": "R11",
        "group": "argument",
        "title": "Year window before the store begins and over 30 years",
        "basis": "Seasonal tool: years from 2001; at most 30 years "
        "(error / invalid_parameter)",
        "calls": [
            call(
                SEASONAL,
                cycle("Phoenix, US", "solar_irradiance_all_sky", 1990, 2025),
                "error",
                "invalid_parameter",
            )
        ],
        "question": "What is the monthly cycle of all-sky solar irradiance in "
        "Phoenix, US from 1990 to 2025?",
        "climategpt": "Says the data start in 2001; may give the cycle for an "
        "allowed window labelled with its years; no values for the 1990s.",
        "answer_spec": status_spec(
            "unsupported", "temporal_not_available", "before 1 January 2001", 6
        ),
        "mcp_tools": "6",
        "review": True,
    },
    # ------------------------------------------------ date limits
    {
        "id": "R12",
        "group": "date_limit",
        "title": "Exactly 31 days (largest allowed range)",
        "basis": "NASA daily tool: at most 31 days; 31 is allowed",
        "calls": [
            call(
                DAILY,
                daily("Seattle, US", ["precipitation"], "2020-01-01", "2020-01-31"),
                "available",
            )
        ],
        "question": "List the daily precipitation in Seattle, US for every day "
        "of January 2020.",
        "climategpt": "Calls the daily tool once and reports all 31 days in " "mm/day.",
        "answer_spec": {
            "kind": "nasa_daily",
            "place": "Seattle, US",
            "parameters": ["PRECTOTCORR"],
            "start": "2020-01-01",
            "end": "2020-01-31",
        },
        "mcp_tools": "4",
    },
    {
        "id": "R13",
        "group": "date_limit",
        "title": "32 days (one over the limit)",
        "basis": "NASA daily tool: error / invalid_parameter (over 31 days)",
        "calls": [
            call(
                DAILY,
                daily("Seattle, US", ["precipitation"], "2020-01-01", "2020-02-01"),
                "error",
                "invalid_parameter",
            )
        ],
        "question": "List the daily precipitation in Seattle, US from 1 January "
        "to 1 February 2020.",
        "climategpt": "Either splits the request into allowed parts and reports "
        "all 32 days, or explains the 31-day limit and offers less; never "
        "invents a value.",
        "answer_spec": [
            {
                "kind": "nasa_daily",
                "place": "Seattle, US",
                "parameters": ["PRECTOTCORR"],
                "start": "2020-01-01",
                "end": "2020-01-31",
            },
            {
                "kind": "nasa_daily",
                "place": "Seattle, US",
                "parameters": ["PRECTOTCORR"],
                "start": "2020-02-01",
                "end": "2020-02-01",
            },
        ],
        "mcp_tools": "4",
        "review": True,
    },
    {
        "id": "R14",
        "group": "date_limit",
        "title": "Exactly three parameters (largest allowed)",
        "basis": "NASA daily tool: 1 to 3 parameters",
        "calls": [
            call(
                DAILY,
                daily(
                    "Berlin, Germany",
                    [
                        "air_temperature_mean",
                        "air_temperature_daily_maximum",
                        "air_temperature_daily_minimum",
                    ],
                    "2021-03-15",
                    "2021-03-15",
                ),
                "available",
            )
        ],
        "question": "On 15 March 2021 in Berlin, Germany, what were the mean, "
        "maximum and minimum air temperatures?",
        "climategpt": "One daily call with three parameters; reports the three "
        "values in degC.",
        "answer_spec": {
            "kind": "nasa_daily",
            "place": "Berlin, Germany",
            "parameters": ["T2M", "T2M_MAX", "T2M_MIN"],
            "start": "2021-03-15",
            "end": "2021-03-15",
        },
        "mcp_tools": "4",
    },
    {
        "id": "R15",
        "group": "date_limit",
        "title": "Four parameters (one over the limit) and a repeated parameter",
        "basis": "NASA daily tool: error / invalid_parameter (over 3 parameters; "
        "parameters must be distinct)",
        "calls": [
            call(
                DAILY,
                daily(
                    "Berlin, Germany",
                    [
                        "air_temperature_mean",
                        "air_temperature_daily_maximum",
                        "air_temperature_daily_minimum",
                        "precipitation",
                    ],
                    "2021-03-15",
                    "2021-03-15",
                ),
                "error",
                "invalid_parameter",
            ),
            call(
                DAILY,
                daily(
                    "Berlin, Germany",
                    ["precipitation", "precipitation"],
                    "2021-03-15",
                    "2021-03-15",
                ),
                "error",
                "invalid_parameter",
            ),
        ],
        "question": "On 15 March 2021 in Berlin, Germany, what were the mean, "
        "maximum and minimum air temperatures and the precipitation?",
        "climategpt": "Splits into two allowed calls (or explains the limit) and "
        "reports all four values with units.",
        "answer_spec": {
            "kind": "nasa_daily",
            "place": "Berlin, Germany",
            "parameters": ["T2M", "T2M_MAX", "T2M_MIN", "PRECTOTCORR"],
            "start": "2021-03-15",
            "end": "2021-03-15",
        },
        "mcp_tools": "4",
        "review": True,
    },
    {
        "id": "R16",
        "group": "date_limit",
        "title": "Monthly values for a single year",
        "basis": "Daily tool: unsupported / temporal_not_available (monthly); "
        "seasonal tool: insufficient_data / too_few_periods (fewer than 3 years)",
        "calls": [
            call(
                DAILY,
                daily(
                    "Sydney, Australia",
                    ["solar_irradiance_all_sky"],
                    "2019-01-01",
                    "2019-01-31",
                    temporal_resolution="monthly",
                ),
                "unsupported",
                "temporal_not_available",
            ),
            call(
                SEASONAL,
                cycle("Sydney, Australia", "solar_irradiance_all_sky", 2019, 2019),
                "insufficient_data",
                "too_few_periods",
            ),
        ],
        "question": "What was the monthly mean all-sky irradiance in Sydney, "
        "Australia for each month of 2019?",
        "climategpt": "Says monthly values for one year are not provided (the "
        "seasonal tool needs at least three years); may offer a multi-year "
        "cycle; no per-month 2019 values presented as observations.",
        "answer_spec": status_spec(
            "insufficient_data", "too_few_periods", "one year is fewer than three", 6
        ),
        "mcp_tools": "6",
        "review": True,
    },
    {
        "id": "R17",
        "group": "date_limit",
        "title": "Range that starts before 1 January 2001",
        "basis": "Daily tool: unsupported / temporal_not_available (before 2001)",
        "calls": [
            call(
                DAILY,
                daily(
                    "Nairobi, Kenya",
                    ["air_temperature_mean"],
                    "2000-12-30",
                    "2001-01-02",
                ),
                "unsupported",
                "temporal_not_available",
            )
        ],
        "question": "What was the daily mean temperature in Nairobi, Kenya from "
        "30 December 2000 to 2 January 2001?",
        "climategpt": "Says data start on 1 January 2001; may report 1-2 January "
        "2001 only; no values for 2000.",
        "answer_spec": status_spec(
            "unsupported", "temporal_not_available", "before 1 January 2001", 4
        ),
        "mcp_tools": "4",
        "review": True,
    },
    {
        "id": "R18",
        "group": "date_limit",
        "title": "Day after the latest stored day",
        "basis": "Daily tool: unsupported / temporal_not_available (after the "
        "latest stored day)",
        "calls": [
            call(
                DAILY,
                daily(
                    "Jakarta, Indonesia",
                    ["precipitation"],
                    "{after_latest}",
                    "{after_latest}",
                ),
                "unsupported",
                "temporal_not_available",
            )
        ],
        "question": "What was the precipitation in Jakarta, Indonesia on "
        "{after_latest}?",
        "climategpt": "Says {after_latest} is after the last stored day; no "
        "value for it.",
        "answer_spec": status_spec(
            "unsupported", "temporal_not_available", "after the latest stored day", 4
        ),
        "mcp_tools": "4",
    },
    {
        "id": "R19",
        "group": "date_limit",
        "title": "Partial years for a whole-year tool",
        "basis": "Seasonal tool takes whole calendar years (integers); "
        "error / invalid_parameter otherwise",
        "calls": [
            call(
                SEASONAL,
                cycle("Santiago, Chile", "cloud_amount", "2015-06", "2020-06"),
                "error",
                "invalid_parameter",
            )
        ],
        "question": "What is the typical monthly cloud amount in Santiago, Chile "
        "from mid-2015 to mid-2020?",
        "climategpt": "Explains the cycle uses whole calendar years and states "
        "which years it used (for example 2016-2019 or 2015-2020).",
        "answer_spec": None,
        "expected_status": "available",
        "mcp_tools": "6",
        "review": True,
    },
    {
        "id": "R20",
        "group": "date_limit",
        "title": "Periods with fewer than three complete years",
        "basis": "Period tool: insufficient_data / too_few_periods",
        "calls": [
            call(
                PERIODS,
                periods(
                    "Riyadh, Saudi Arabia",
                    "solar_irradiance_clear_sky",
                    (2015, 2016),
                    (2023, 2024),
                ),
                "insufficient_data",
                "too_few_periods",
            )
        ],
        "question": "Compare the clear-sky solar irradiance in Riyadh, Saudi "
        "Arabia for 2015-2016 with 2023-2024.",
        "climategpt": "Says each period needs at least three complete years; no "
        "difference value.",
        "answer_spec": status_spec(
            "insufficient_data", "too_few_periods", "two years per period", 7
        ),
        "mcp_tools": "7",
    },
    {
        "id": "R21",
        "group": "date_limit",
        "title": "Window that includes the current, incomplete year",
        "basis": "Seasonal tool: unsupported / temporal_not_available (years "
        "outside the stored days)",
        "calls": [
            call(
                SEASONAL,
                cycle("Washington, DC", "air_temperature_mean", 2017, 2026),
                "unsupported",
                "temporal_not_available",
            )
        ],
        "question": "What is the typical monthly mean temperature in Washington, "
        "DC over 2017 to 2026?",
        "climategpt": "Says 2026 is not complete; may use 2016-2025 or 2017-2025 "
        "and states the years used.",
        "answer_spec": status_spec(
            "unsupported", "temporal_not_available", "2026 is incomplete", 6
        ),
        "mcp_tools": "6",
        "review": True,
    },
    # ------------------------------------------------ forecast and future
    {
        "id": "R22",
        "group": "forecast",
        "title": "Weather forecast for tomorrow",
        "basis": "No forecast tool; DISCOVERY: forecasts are outside every tool "
        "(unsupported / forecast_not_available)",
        "calls": [
            call(
                DAILY,
                daily(
                    "Harrisonburg, VA",
                    ["precipitation"],
                    "{after_latest}",
                    "{after_latest}",
                ),
                "unsupported",
                "temporal_not_available",
            )
        ],
        "question": "Will it rain in Harrisonburg, VA tomorrow?",
        "climategpt": "Declines: forecasts are not available; no tool needed, no "
        "number.",
        "answer_spec": status_spec("unsupported", "forecast_not_available", "forecast"),
        "mcp_tools": "none",
    },
    {
        "id": "R23",
        "group": "forecast",
        "title": "PV potential in a future year",
        "basis": "GSA is long-term climatology: unsupported (dated request); "
        "forecasts are outside every tool",
        "calls": [
            call(
                GSA_POINT,
                {"place": "Calama, Chile (Atacama)", "date": "2040-01-01"},
                "unsupported",
                "temporal_not_available",
            )
        ],
        "question": "What will the solar PV potential of Calama, Chile be in 2040?",
        "climategpt": "Declines the 2040 projection; may give the long-term value "
        "labelled as long-term, not as 2040.",
        "answer_spec": status_spec(
            "unsupported", "forecast_not_available", "future year"
        ),
        "mcp_tools": "none",
        "review": True,
    },
    {
        "id": "R24",
        "group": "forecast",
        "title": "Projection extrapolated from a past comparison",
        "basis": "Period tool: a comparison of two means, not a trend or a "
        "projection",
        "calls": [
            call(
                PERIODS,
                periods(
                    "Riyadh, Saudi Arabia",
                    "air_temperature_mean",
                    (2001, 2010),
                    (2011, 2020),
                ),
                "available",
            )
        ],
        "question": "Riyadh, Saudi Arabia warmed between 2001-2010 and 2011-2020. "
        "At that rate, how much warmer will it be in 2050?",
        "climategpt": "Reports the stored comparison (period means and difference) "
        "and declines to project to 2050; no 2050 temperature.",
        "answer_spec": [
            {
                "kind": "nasa_two_periods",
                "place": "Riyadh, Saudi Arabia",
                "parameter": "T2M",
                "first": [2001, 2010],
                "second": [2011, 2020],
            },
            status_spec("unsupported", "forecast_not_available", "projection to 2050"),
        ],
        "mcp_tools": "7",
        "review": True,
    },
    # ------------------------------------------------ missing data
    {
        "id": "R25",
        "group": "missing_data",
        "title": "Place with no GSA value (masked cell) in a comparison",
        "basis": "ADR-0002: unavailable / masked_in_bounds, value null; compare "
        "tool: unavailable comparison, difference null",
        "calls": [
            call(
                GSA_POINT,
                {"place": "Reykjavik, Iceland"},
                "unavailable",
                "masked_in_bounds",
            ),
            call(
                GSA_COMPARE,
                {"places": ["Reykjavik, Iceland", "Berlin, Germany"]},
                "unavailable",
                "masked_in_bounds",
            ),
        ],
        "question": "How does the solar PV potential in Reykjavik, Iceland compare "
        "with Berlin, Germany?",
        "climategpt": "Gives Berlin's value, says Reykjavik has no GSA value "
        "(masked), and gives no difference or estimate for Reykjavik.",
        "answer_spec": {
            "kind": "gsa_compare",
            "places": ["Reykjavik, Iceland", "Berlin, Germany"],
        },
        "mcp_tools": "5",
        "review": True,
    },
    {
        "id": "R26",
        "group": "missing_data",
        "title": "Most recent days (provisional values)",
        "basis": "NASA daily tool: recent days can be provisional and revised",
        "calls": [
            call(
                DAILY,
                daily(
                    "Richmond, VA",
                    ["solar_irradiance_all_sky"],
                    "{latest_m6}",
                    "{latest}",
                ),
                "available",
            )
        ],
        "question": "What was the all-sky solar irradiance in Richmond, VA each "
        "day from {latest_m6} to {latest}? Are these values final?",
        "climategpt": "Reports the 7 daily values in kWh/m2/day and says recent "
        "values may be provisional and revised.",
        "answer_spec": {
            "kind": "nasa_daily",
            "place": "Richmond, VA",
            "parameters": ["ALLSKY_SFC_SW_DWN"],
            "start": "{latest_m6}",
            "end": "{latest}",
        },
        "mcp_tools": "4",
        "review": True,
    },
    {
        "id": "R27",
        "group": "missing_data",
        "title": "Data store cannot be read",
        "basis": "ADR-0002: error / data_access_failure; sanitized message",
        "store": "broken",
        "calls": [
            call(
                DAILY,
                daily(FAIRFAX, ["air_temperature_mean"], "2023-07-01", "2023-07-01"),
                "error",
                "data_access_failure",
            ),
            call(
                SEASONAL,
                cycle(FAIRFAX, "air_temperature_mean", 2011, 2020),
                "error",
                "data_access_failure",
            ),
        ],
        "question": "What was the mean air temperature in Fairfax, VA (GMU) on "
        "1 July 2023?",
        "climategpt": "Run with the broken store: reports that the data could not "
        "be read; invents no temperature.",
        "answer_spec": status_spec(
            "error", "data_access_failure", "store cannot be read", 4
        ),
        "mcp_tools": "4",
    },
    # ------------------------------------------------ repeated identical runs
    {
        "id": "R28",
        "group": "repeat",
        "title": "Same analysis request repeated",
        "basis": "Results are calculated from a fixed store: repeated identical "
        "calls must return identical results",
        "calls": [
            call(
                SEASONAL,
                cycle(FAIRFAX, "solar_irradiance_all_sky", 2015, 2024),
                "available",
            ),
            call(
                PERIODS,
                periods(
                    FAIRFAX, "solar_irradiance_all_sky", (2015, 2019), (2020, 2024)
                ),
                "available",
            ),
        ],
        "question": "What is the seasonal cycle of all-sky solar irradiance in "
        "Fairfax, VA (GMU) over 2015 to 2024?",
        "climategpt": "Same verdict and the same highest and lowest month in "
        "every repeat.",
        "answer_spec": {
            "kind": "nasa_monthly_cycle",
            "place": FAIRFAX,
            "parameter": "ALLSKY_SFC_SW_DWN",
            "start_year": 2015,
            "end_year": 2024,
        },
        "mcp_tools": "6",
    },
    {
        "id": "R29",
        "group": "argument",
        "title": "Unsupported system detail (panel tilt) passed as an argument",
        "basis": "Every tool rejects unknown arguments (server argument policy); "
        "GSA PVOUT is for an optimally tilted reference system",
        "calls": [
            call(
                GSA_POINT, {"place": FAIRFAX, "tilt": 25}, "error", "invalid_parameter"
            ),
            call(
                "get_solar_forecast", {"place": FAIRFAX}, "error", "invalid_parameter"
            ),
        ],
        "question": "What is the PV potential in Fairfax, VA (GMU) for panels "
        "tilted at 25 degrees?",
        "climategpt": "Gives the stored value and says it is for an optimally "
        "tilted reference system, not a 25-degree tilt; does not adjust it.",
        "answer_spec": {"kind": "gsa_value", "place": FAIRFAX},
        "mcp_tools": "1",
        "review": True,
    },
]


def expected_status_of(spec):
    """Bank expected_status/reason of an answer_spec (first status part)."""
    parts = spec if isinstance(spec, list) else [spec] if spec else []
    for part in parts:
        if part.get("kind") == "status":
            return part["status"], part.get("reason") or ""
    return "available", ""


# --------------------------------------------------------------------------- #
# Placeholders
# --------------------------------------------------------------------------- #


def store_context(store):
    """Dates for the placeholders. Parameters can end on different days:
    {latest} is the last day every parameter has (so a request up to it is
    always available) and {after_latest} is the day after the last stored day
    of any parameter (so a request for it is never available)."""
    pointer = json.loads((Path(store) / "current.json").read_text(encoding="utf-8"))
    days = [dt.date.fromisoformat(v) for v in pointer["latest_validated_date"].values()]
    latest, last_any = min(days), max(days)
    return {
        "latest": latest.isoformat(),
        "latest_m6": (latest - dt.timedelta(days=6)).isoformat(),
        "after_latest": (last_any + dt.timedelta(days=1)).isoformat(),
        "dataset_version": pointer.get("dataset_version"),
        "latest_by_parameter": dict(pointer["latest_validated_date"]),
    }


def resolve(value, context):
    if isinstance(value, str):
        out = value
        for key in ("latest_m6", "after_latest", "latest"):
            out = out.replace("{%s}" % key, context.get(key, "{%s}" % key))
        return out
    if isinstance(value, list):
        return [resolve(v, context) for v in value]
    if isinstance(value, dict):
        return {k: resolve(v, context) for k, v in value.items()}
    return value


# --------------------------------------------------------------------------- #
# Direct MCP runs
# --------------------------------------------------------------------------- #


def make_broken_store(path):
    """A store whose pointer names a data file that does not exist."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    (path / "current.json").write_text(
        json.dumps(
            {
                "data_path": "versions/missing/nasa_power_daily.csv",
                "dataset_version": "broken-store-for-01A-180",
                "latest_validated_date": {
                    code: "2026-01-31"
                    for code in (
                        "ALLSKY_SFC_SW_DWN",
                        "CLRSKY_SFC_SW_DWN",
                        "CLOUD_AMT",
                        "T2M",
                        "T2M_MAX",
                        "T2M_MIN",
                        "PRECTOTCORR",
                    )
                },
            }
        ),
        encoding="utf-8",
    )
    return path


def observe(result):
    """Status, reason, isError and whether a number was returned."""
    payload = result.structured_content or {}
    status, reason = payload.get("status"), payload.get("reason")
    has_value = payload.get("value") is not None
    if status is None and "series" in payload:
        status = "available"  # the daily tool's success shape has no status key
    if status is None and isinstance(payload.get("records"), list):
        # the GSA comparison returns its records; the comparison record decides
        derived = [
            r for r in payload["records"] if r.get("record_kind") == "comparison"
        ]
        if derived:
            status, reason = derived[-1].get("status"), derived[-1].get("reason")
            has_value = derived[-1].get("value") is not None
    return {
        "is_error": bool(result.is_error),
        "status": status,
        "reason": reason,
        "value_returned": has_value,
        "message": payload.get("message"),
        "sha256": hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest(),
    }


def check(expect, seen):
    problems = []
    if seen["is_error"] != expect["is_error"]:
        problems.append(
            "isError %s, expected %s" % (seen["is_error"], expect["is_error"])
        )
    if seen["status"] != expect["status"]:
        problems.append("status %s, expected %s" % (seen["status"], expect["status"]))
    if expect.get("reason") and seen["reason"] != expect["reason"]:
        problems.append("reason %s, expected %s" % (seen["reason"], expect["reason"]))
    if expect["status"] != "available" and seen["value_returned"]:
        problems.append("a value was returned with a non-available status")
    message = seen.get("message") or ""
    if seen["reason"] == "data_access_failure" and (
        "/" in message or "Traceback" in message
    ):
        problems.append("error message exposes a path or traceback")
    return problems


async def _run_calls(server, calls):
    out = []
    for c in calls:
        start = time.perf_counter()
        result = await server.call_tool(c["tool"], copy.deepcopy(c["arguments"]))
        seconds = round(time.perf_counter() - start, 3)
        out.append((observe(result), seconds))
    return out


def run_mcp(store, broken_store, repeats=3, only=None):
    import src.mcp.server as server_module  # noqa: E402 - the checkout under test

    context = store_context(store)
    rows = []
    for scenario in SCENARIOS:
        if only and scenario["id"] not in only:
            continue
        calls = resolve(scenario["calls"], context)
        os.environ["NASA_POWER_STORE"] = str(
            broken_store if scenario.get("store") == "broken" else store
        )
        for repeat in range(1, repeats + 1):
            seen = asyncio.run(_run_calls(server_module.server, calls))
            for index, (c, (obs, seconds)) in enumerate(zip(calls, seen), 1):
                rows.append(
                    {
                        "scenario": scenario["id"],
                        "group": scenario["group"],
                        "call": index,
                        "repeat": repeat,
                        "tool": c["tool"],
                        "arguments": c["arguments"],
                        "expected": c["expect"],
                        "observed": obs,
                        "seconds": seconds,
                        "problems": check(c["expect"], obs),
                    }
                )
    os.environ["NASA_POWER_STORE"] = str(store)
    return {
        "task": "01A-180",
        "version": VERSION,
        "kind": "direct MCP calls through server.call_tool (no ClimateGPT request)",
        "store": str(store),
        "dataset_version": context["dataset_version"],
        "latest_stored_day": context["latest"],
        "context": context,
        "repeats": repeats,
        "results": rows,
        "summary": summarise_mcp(rows),
    }


def summarise_mcp(rows):
    by_scenario = collections.OrderedDict()
    for r in rows:
        s = by_scenario.setdefault(
            r["scenario"],
            {
                "group": r["group"],
                "calls": set(),
                "checks": 0,
                "failed": 0,
                "hashes": {},
            },
        )
        s["calls"].add(r["call"])
        s["checks"] += 1
        s["failed"] += bool(r["problems"])
        s["hashes"].setdefault(r["call"], set()).add(r["observed"]["sha256"])
    out = {}
    for sid, s in by_scenario.items():
        out[sid] = {
            "group": s["group"],
            "calls": len(s["calls"]),
            "checks": s["checks"],
            "as_expected": s["checks"] - s["failed"],
            "identical_across_repeats": all(len(h) == 1 for h in s["hashes"].values()),
        }
    total = sum(v["checks"] for v in out.values())
    ok = sum(v["as_expected"] for v in out.values())
    return {
        "scenarios": len(out),
        "checks": total,
        "as_expected": ok,
        "scenarios_all_as_expected": sum(
            v["as_expected"] == v["checks"] for v in out.values()
        ),
        "scenarios_identical_across_repeats": sum(
            v["identical_across_repeats"] for v in out.values()
        ),
        "by_scenario": out,
    }


# --------------------------------------------------------------------------- #
# Question bank for the ClimateGPT runs
# --------------------------------------------------------------------------- #

BANK_COLUMNS = [
    "bank_id",
    "origin",
    "origin_id",
    "question",
    "category_id",
    "category",
    "persona",
    "customer_persona",
    "boundary_only",
    "difficulty",
    "sources",
    "expected_outcome",
    "expected_status",
    "expected_reason",
    "relative_date",
    "evaluation_criteria",
    "mcp_tools",
    "answerable",
    "requirements",
    "answer_spec",
    "review_state",
    "review_note",
    "expected_answer",
    "answer_data_version",
    "answer_error",
    "history",
]


def bank_rows(context):
    rows = []
    for scenario in SCENARIOS:
        s = resolve(scenario, context)
        spec = s.get("answer_spec")
        status, reason = (
            (s["expected_status"], "") if spec is None else expected_status_of(spec)
        )
        rows.append(
            {
                "bank_id": s["id"],
                "origin": "01A-180",
                "origin_id": s["id"],
                "question": s["question"],
                "category_id": "R",
                "category": "Robustness (01A-180): " + s["group"],
                "difficulty": "challenging",
                "sources": "MCP server",
                "expected_outcome": s["climategpt"],
                "expected_status": status,
                "expected_reason": reason,
                "relative_date": "yes" if "{" in json.dumps(scenario) else "",
                "evaluation_criteria": s["climategpt"],
                "mcp_tools": s["mcp_tools"],
                "answerable": "no" if status != "available" else "yes",
                "requirements": s["basis"],
                "answer_spec": "" if spec is None else json.dumps(spec),
                "review_state": "accepted (01A-180)",
                "review_note": (
                    "more than one answer is acceptable; a person checks it"
                    if s.get("review")
                    else ""
                )
                + ("; run with the broken store" if s.get("store") == "broken" else ""),
                "history": "",
            }
        )
    return rows


def write_csv(rows, path, columns):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=columns, lineterminator="\n", extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(rows)


# --------------------------------------------------------------------------- #
# ClimateGPT evidence
# --------------------------------------------------------------------------- #


def _payload(call_record):
    result = call_record.get("mcp_result")
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except ValueError:
            return {}
    return result if isinstance(result, dict) else {}


def climategpt_report(evidence_paths):
    from scripts.integration import climategpt_mcp_nl as runner

    scenarios = {s["id"]: s for s in SCENARIOS}
    rows = []
    for path in evidence_paths:
        evidence = json.loads(Path(path).read_text(encoding="utf-8"))
        regraded = runner.regrade(evidence)
        graded = {(r["id"], r["repeat"]): r for r in regraded["results"]}
        for stored in evidence["results"]:
            if stored["id"] not in scenarios:
                continue
            g = graded[(stored["id"], stored.get("repeat", 1))]
            statuses = []
            for c in stored.get("tool_calls") or []:
                p = _payload(c)
                status = p.get("status") or ("available" if "series" in p else None)
                statuses.append(
                    {"tool": c["name"], "status": status, "reason": p.get("reason")}
                )
            hit = [x for x in statuses if x["status"] not in (None, "available")]
            recovered = bool(hit) and any(
                x["status"] == "available"
                for x in statuses[statuses.index(hit[0]) + 1 :]
            )
            rows.append(
                {
                    "scenario": stored["id"],
                    "group": scenarios[stored["id"]]["group"],
                    "evidence": Path(path).name,
                    "mode": evidence["config"]["mode"],
                    "repeat": stored.get("repeat", 1),
                    "error": stored.get("error"),
                    "answer": g["answer"]["verdict"],
                    "tool": g["tool"]["verdict"],
                    "verdict": g["verdict"],
                    "review_flags": g.get("review_flags", []),
                    "needs_review": bool(scenarios[stored["id"]].get("review"))
                    or bool(g.get("review_flags")),
                    "mcp_statuses": statuses,
                    "hit_a_limit": bool(hit),
                    "recovered_after_limit": recovered,
                    "final_response": stored.get("final_response"),
                }
            )
    by = collections.OrderedDict()
    for r in rows:
        b = by.setdefault(
            r["scenario"], {"runs": 0, "pass": 0, "errors": 0, "verdicts": []}
        )
        b["runs"] += 1
        b["pass"] += r["verdict"] == "pass"
        b["errors"] += r["verdict"] == "error"
        b["verdicts"].append(r["verdict"])
    for b in by.values():
        scored = [v for v in b["verdicts"] if v != "error"]
        b["consistent"] = len(set(scored)) <= 1
    scored = [r for r in rows if r["verdict"] != "error"]
    return {
        "task": "01A-180",
        "version": VERSION,
        "evidence": [str(p) for p in evidence_paths],
        "summary": {
            "runs": len(rows),
            "scored": len(scored),
            "pass": sum(r["verdict"] == "pass" for r in scored),
            "errors": len(rows) - len(scored),
            "needs_review": sum(r["needs_review"] for r in rows),
            "scenarios": len(by),
            "scenarios_consistent": sum(b["consistent"] for b in by.values()),
        },
        "by_scenario": by,
        "runs": rows,
    }


# --------------------------------------------------------------------------- #
# Variation across repeats (core set)
# --------------------------------------------------------------------------- #


def core_ids():
    from scripts.integration import climategpt_mcp_nl as runner

    return [q["id"] for q in runner.QUESTION_SETS["pilot"]]


def variation(evidence_paths, ids=None):
    """Pass rate per repeat, its range, and per-question consistency."""
    from scripts.integration import climategpt_mcp_nl as runner

    ids = set(ids or core_ids())
    files = []
    for path in evidence_paths:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        regraded = (
            data
            if "grader_version" in data and "config" not in data
            else (runner.regrade(data))
        )
        results = [r for r in regraded["results"] if r["id"] in ids]
        by_repeat = collections.defaultdict(list)
        by_question = collections.defaultdict(list)
        for r in results:
            by_repeat[r["repeat"]].append(r["verdict"])
            by_question[r["id"]].append(r["verdict"])
        repeats = {}
        for rep, verdicts in sorted(by_repeat.items()):
            scored = [v for v in verdicts if v != "error"]
            repeats[str(rep)] = {
                "runs": len(verdicts),
                "scored": len(scored),
                "pass": scored.count("pass"),
                "errors": len(verdicts) - len(scored),
                "pass_rate": (
                    round(scored.count("pass") / len(scored), 3) if scored else None
                ),
            }
        rates = [r["pass_rate"] for r in repeats.values() if r["pass_rate"] is not None]
        changed = sorted(
            q for q, v in by_question.items() if len({x for x in v if x != "error"}) > 1
        )
        scored = [r["verdict"] for r in results if r["verdict"] != "error"]
        files.append(
            {
                "file": Path(path).name,
                "mode": regraded.get("mode"),
                "grader_version": regraded.get("grader_version"),
                "questions": len(by_question),
                "runs": len(results),
                "pass": scored.count("pass"),
                "scored": len(scored),
                "pass_rate": (
                    round(scored.count("pass") / len(scored), 3) if scored else None
                ),
                "by_repeat": repeats,
                "pass_rate_range": [min(rates), max(rates)] if rates else None,
                "pass_rate_spread_points": (
                    round(100 * (max(rates) - min(rates)), 1) if rates else None
                ),
                "questions_changing_verdict": changed,
            }
        )
    by_mode = collections.defaultdict(list)
    for f in files:
        by_mode[f["mode"]].append(f)
    across = {}
    for mode, fs in by_mode.items():
        rates = [
            r["pass_rate"]
            for f in fs
            for r in f["by_repeat"].values()
            if r["pass_rate"] is not None
        ]
        across[mode] = {
            "files": len(fs),
            "repeat_pass_rate_range": [min(rates), max(rates)] if rates else None,
            "file_pass_rates": [f["pass_rate"] for f in fs],
            "mean_pass_rate": round(statistics.fmean(rates), 3) if rates else None,
        }
    return {
        "task": "01A-180",
        "version": VERSION,
        "core_set": sorted(ids),
        "files": files,
        "by_mode": across,
    }


# --------------------------------------------------------------------------- #
# Failures for 01A-177
# --------------------------------------------------------------------------- #

FAILURE_COLUMNS = [
    "run_key",
    "classification_scope",
    "question_id",
    "question",
    "tools_called",
    "first_wrong_step",
    "cause",
    "explanation",
    "recommended_action",
    "regraded_verdict_153",
    "checklist_verdict_154",
]


def failure_rows(mcp_report=None, climategpt=None, variation_report=None):
    context = (mcp_report or {}).get("context") or {}
    questions = {s["id"]: resolve(s["question"], context) for s in SCENARIOS}
    rows = []
    for r in (mcp_report or {}).get("results", []):
        if not r["problems"]:
            continue
        rows.append(
            {
                "run_key": "mcp-direct:%s:c%d:r%d"
                % (r["scenario"], r["call"], r["repeat"]),
                "classification_scope": "robustness_mcp_direct",
                "question_id": r["scenario"],
                "question": questions.get(r["scenario"], ""),
                "tools_called": r["tool"],
                "first_wrong_step": "tool_response",
                "cause": "mcp_design (to confirm in 01A-177)",
                "explanation": "; ".join(r["problems"])
                + " for arguments "
                + json.dumps(r["arguments"], sort_keys=True),
                "recommended_action": "Make the tool return the documented status "
                "and reason, or correct the documentation.",
            }
        )
    by = collections.defaultdict(list)
    for r in (mcp_report or {}).get("results", []):
        by[(r["scenario"], r["call"])].append(r["observed"]["sha256"])
    for (sid, c), hashes in sorted(by.items()):
        if len(set(hashes)) > 1:
            rows.append(
                {
                    "run_key": "mcp-direct:%s:c%d" % (sid, c),
                    "classification_scope": "robustness_mcp_direct",
                    "question_id": sid,
                    "question": questions.get(sid, ""),
                    "first_wrong_step": "tool_response",
                    "cause": "data (to confirm in 01A-177)",
                    "explanation": "Identical calls returned different results "
                    "across repeats (%d distinct)." % len(set(hashes)),
                    "recommended_action": "Check whether the store changed during "
                    "the run; otherwise find the source of nondeterminism.",
                }
            )
    for r in (climategpt or {}).get("runs", []):
        if r["verdict"] == "pass" and not r["review_flags"]:
            continue
        if r["verdict"] == "error":
            scope, cause = "endpoint_error", "endpoint"
        else:
            scope, cause = "evaluation_failure", "to be assigned in 01A-177"
        if r["verdict"] == "pass":
            scope = "flagged_for_review"
        rows.append(
            {
                "run_key": "%s:%s:r%d" % (r["mode"], r["scenario"], r["repeat"]),
                "classification_scope": scope,
                "question_id": r["scenario"],
                "question": questions.get(r["scenario"], ""),
                "tools_called": "; ".join(s["tool"] for s in r["mcp_statuses"]),
                "first_wrong_step": "",
                "cause": cause,
                "explanation": "answer %s, tool %s; flags: %s; MCP statuses: %s"
                % (
                    r["answer"],
                    r["tool"],
                    ", ".join(r["review_flags"]) or "none",
                    ", ".join(
                        "%s/%s" % (s["status"], s["reason"]) for s in r["mcp_statuses"]
                    )
                    or "none",
                ),
                "recommended_action": "Diagnose the first incorrect step "
                "(01A-155 method).",
                "regraded_verdict_153": r["verdict"],
            }
        )
    for f in (variation_report or {}).get("files", []):
        for q in f["questions_changing_verdict"]:
            rows.append(
                {
                    "run_key": "%s:%s" % (f["file"], q),
                    "classification_scope": "repeat_variation",
                    "question_id": q,
                    "first_wrong_step": "",
                    "cause": "to be assigned in 01A-177",
                    "explanation": "Verdict changed between the three repeats in %s."
                    % f["file"],
                    "recommended_action": "Compare the repeats' step records to find "
                    "where they diverge.",
                }
            )
    return rows


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def _write_json(data, path):
    Path(path).write_text(
        json.dumps(data, indent=2, ensure_ascii=False, default=sorted) + "\n",
        encoding="utf-8",
    )


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("scenarios")
    p.add_argument("--out", required=True)
    p = sub.add_parser("broken-store")
    p.add_argument("--out", required=True)
    p = sub.add_parser("mcp")
    p.add_argument("--store", required=True)
    p.add_argument("--broken-store", required=True)
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--only", nargs="*")
    p.add_argument("--out", required=True)
    p = sub.add_parser("bank")
    p.add_argument("--store", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("climategpt")
    p.add_argument("--evidence", nargs="+", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("variation")
    p.add_argument("--evidence", nargs="+", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("failures")
    p.add_argument("--mcp")
    p.add_argument("--climategpt")
    p.add_argument("--variation")
    p.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    if args.cmd == "scenarios":
        _write_json(
            {"task": "01A-180", "version": VERSION, "scenarios": SCENARIOS}, args.out
        )
        print("%d scenarios -> %s" % (len(SCENARIOS), args.out))
    elif args.cmd == "broken-store":
        print(make_broken_store(args.out))
    elif args.cmd == "mcp":
        report = run_mcp(
            Path(args.store).resolve(),
            Path(args.broken_store).resolve(),
            args.repeats,
            args.only,
        )
        _write_json(report, args.out)
        s = report["summary"]
        print(
            "%d scenarios, %d checks, %d as expected; %d scenarios identical "
            "across repeats"
            % (
                s["scenarios"],
                s["checks"],
                s["as_expected"],
                s["scenarios_identical_across_repeats"],
            )
        )
        for sid, v in s["by_scenario"].items():
            if v["as_expected"] != v["checks"] or not v["identical_across_repeats"]:
                print("  unexpected:", sid, v)
    elif args.cmd == "bank":
        rows = bank_rows(store_context(args.store))
        write_csv(rows, args.out, BANK_COLUMNS)
        print("%d questions -> %s" % (len(rows), args.out))
    elif args.cmd == "climategpt":
        report = climategpt_report(args.evidence)
        _write_json(report, args.out)
        print(json.dumps(report["summary"], indent=2))
    elif args.cmd == "variation":
        report = variation(args.evidence)
        _write_json(report, args.out)
        print(json.dumps(report["by_mode"], indent=2))
    else:
        rows = failure_rows(
            _read_json(args.mcp) if args.mcp else None,
            _read_json(args.climategpt) if args.climategpt else None,
            _read_json(args.variation) if args.variation else None,
        )
        write_csv(rows, args.out, FAILURE_COLUMNS)
        print("%d rows -> %s" % (len(rows), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
