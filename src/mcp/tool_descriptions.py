"""Model-facing tool and parameter descriptions (01A-115).

Everything ClimateGPT reads about a tool is kept here so it can be reviewed
in one place. Each tool description states the source, the operation, the
unit and temporal meaning, the result statuses and one example of each kind
of response. Parameter descriptions say what a valid value is and where to
find valid places. Valid place and area names are not repeated here: the
server adds them to the schema as an ``enum`` generated from the prepared
data, so the text and the data cannot drift apart.
"""

DISCOVERY_TOOL = "list_available_solar_and_weather_data_sources_and_locations"

_PLACE_RULE = (
    "Exact label from the allowed values, with state or country (for example "
    "'Madrid, Spain', not 'Madrid'); if the place is ambiguous or not listed, "
    f"call {DISCOVERY_TOOL} instead of substituting another place."
)

GSA_AT_LOCATION = """\
Global Solar Atlas (GSA) PV power potential (PVOUT) at one prepared place, in \
kWh/kWp/day.

The value is the long-term average daily output of a reference 1 kWp fixed, \
optimally tilted crystalline-silicon PV system (a multi-year climatology). It \
is not a value for a specific year or day, not current or forecast \
generation, and not an estimate for a specific roof. For a system of N kWp \
the yearly figure is value x N x 365 kWh: show that calculation. For two \
places use compare_global_solar_atlas_pv_power_potential_between_locations; \
for dated sunlight or weather use \
get_nasa_power_daily_solar_and_weather_at_location; for the months with the \
most sunlight use get_nasa_power_seasonal_cycle_at_location. NASA irradiance \
(kWh/m2/day) is not PVOUT.

Cannot answer: whether a specific roof or site is suitable, whether or where \
to install, costs, savings, payback or incentives, monthly PVOUT, or any \
forecast. Do not name one of several places "best" when their values differ \
by less than 5 %. The result's limitations list says what is missing; pass \
it on.

Status: available (value set); unavailable (value null, for example \
masked_in_bounds = no GSA data there; say so, do not estimate); unsupported / \
temporal_not_available (any date or non-long-term request); error / \
invalid_parameter (place not prepared).

Examples: {"place": "Fairfax, VA (GMU)"} -> available, 4.01 kWh/kWp/day; \
{"place": "Reykjavik, Iceland"} -> unavailable, masked_in_bounds; adding \
"date": "2024-06-01" -> unsupported, temporal_not_available."""

GSA_AREA_MEAN = """\
Global Solar Atlas (GSA) PV power potential (PVOUT) averaged over a prepared \
area, in kWh/kWp/day, with the same long-term meaning as the point tool.

A statistic calculated by Team Aurora, not a stored GSA value: the mean of the \
valid ~1 km cells, NoData excluded. The record gives expected, valid and \
missing cell counts and coverage; report a partial area as partial. The only \
area, 'Virginia bounding box', is a rectangle, not the state border.

Cannot answer: the value at any single place, roof or site inside the area, \
whether or where to install, or costs and savings.

Status: available; error / invalid_parameter (area not prepared).

Example: {"area_name": "Virginia bounding box"} -> available, 3.93 \
kWh/kWp/day, with cell counts and coverage."""

DISCOVERY = """\
List what the Team Aurora tools can answer: metadata only, never data values.

For Global Solar Atlas and NASA POWER it returns the provider, dataset \
version, exact place labels and area names, parameters with units and \
temporal meaning, the available period, licence, required attribution and \
unsupported request types.

Call it when a place name is ambiguous or not accepted, when the user asks \
what is available, or to cite licence and attribution. Forecasts, live or \
current generation, hourly data and arbitrary coordinates are outside every \
tool: say the data is not available, without calling a tool.

Example: {} -> both sources; {"source": "nasa_power"} -> NASA POWER only."""

NASA_POWER_DAILY = """\
NASA POWER daily solar and weather values at one prepared place, for 1 to 3 \
parameters and at most 31 days.

Returns shared ADR-0002 metadata once, then one parameter_series entry per \
requested parameter. Each entry names its layer and unit once and supplies \
value_fields plus compact value rows in that exact field order. The \
derived_fields mapping reconstructs record_id, period_start and period_end \
from each row's layer and date. Use \
get_nasa_power_seasonal_cycle_at_location for typical monthly patterns over \
whole years and compare_nasa_power_periods_at_location for two multi-year \
periods; do not assemble long periods with repeated daily calls.

Values are satellite- and model-based estimates for a coarse grid cell (about \
1 degree for solar, 0.5 x 0.625 degrees for weather), not ground measurements \
or forecasts. Recent days can be provisional (provisional: true) and revised. \
Irradiance is sunlight on a horizontal surface, not PV output: never report \
or compare it as GSA PVOUT.

Status: success (daily records and a limitations list); unsupported / \
temporal_not_available (hourly or monthly, before 2001-01-01, or after the \
latest stored day; the message gives the range); error / invalid_parameter \
(over 31 days or 3 parameters, unknown place or parameter, malformed date).

Examples: {"place": "Richmond, VA", "parameters": ["solar_irradiance_all_sky", \
"air_temperature_mean"], "start_date": "2026-07-01", "end_date": \
"2026-07-07"} -> 14 daily records; "temporal_resolution": "monthly" -> \
unsupported, temporal_not_available; a 2-month range -> invalid_parameter."""

GSA_COMPARE = """\
Compare Global Solar Atlas (GSA) PV power potential (PVOUT) between exactly \
two prepared places, in kWh/kWp/day, long-term climatology.

Returns both stored records (A = places[0], B = places[1]) and a comparison \
calculated by Team Aurora: value = A minus B (positive means A is higher) and \
within_uncertainty, true when |A - B| / B < 0.05. That is a project threshold \
for "about the same", not scientific uncertainty, and null when B is 0. Use \
it instead of calling the point tool twice. When within_uncertainty is true, \
say the ordering should not be relied on.

Cannot answer: a ranking of more than two places, NASA POWER values, or a \
siting or installation recommendation.

Status: available (both values, difference, explanation, limitations); \
unavailable (one place has no GSA value, difference null; do not estimate); \
error / invalid_parameter (not two distinct prepared places).

Example: {"places": ["Madrid, Spain", "Nairobi, Kenya"]} -> Madrid 4.53, \
Nairobi 4.24, value 0.29 kWh/kWp/day."""

NASA_SEASONAL_CYCLE = """\
NASA POWER seasonal cycle at one prepared place: the mean value of one \
parameter for each calendar month over whole years start_year to end_year \
(at most 30), in the parameter's unit.

A statistic calculated by Team Aurora from the stored daily values, not a \
stored NASA POWER value: every record has data_basis derived, with counts and \
coverage. It also returns the highest and lowest month, their range and, for \
non-negative parameters only, the lowest-to-highest ratio. These are typical \
values for the stated years, not one year's observations and not a forecast. \
Irradiance is sunlight on a horizontal surface, not GSA PVOUT.

Status: available (13 derived records and a limitations list); \
insufficient_data / too_few_periods (a month has fewer than 3 valid years or \
the window under 80 % valid days; value null, do not estimate); unsupported / \
temporal_not_available (years outside the stored days); error / \
invalid_parameter (unknown place or parameter, over 30 years, end before start).

Example: {"place": "Fairfax, VA (GMU)", "parameter": \
"solar_irradiance_all_sky", "start_year": 2015, "end_year": 2024} -> highest \
June, lowest December, range 4.378 kWh/m2/day."""

NASA_PERIOD_COMPARE = """\
Compare two multi-year periods of one NASA POWER parameter at one prepared \
place: period 2 minus period 1, in the parameter's unit.

Calculated by Team Aurora from the stored daily values: each period mean is \
a calendar-day-weighted annual mean of monthly means over whole years. \
Returns the two period-mean records and one comparison record (operands, \
direction, unit), the year-to-year spread over all complete years and the \
difference in units of that spread. A percentage is given for non-negative \
parameters only, never for temperature. Periods must not overlap and period \
1 comes first. A comparison of two means: not a trend, not a projection, not \
a significance test.

Status: available; insufficient_data / too_few_periods (a period has fewer \
than 3 complete years; value null, do not estimate); unsupported / \
temporal_not_available (years outside the stored days); error / \
invalid_parameter (unknown place or parameter, overlapping or reversed \
periods, over 30 years).

Examples: Fairfax, VA (GMU), solar_irradiance_all_sky, 2015-2019 vs \
2020-2024 -> 4.127 and 4.169, value +0.042 kWh/m2/day (+1.0 %); 2015-2016 vs \
2023-2024 -> insufficient_data, too_few_periods."""

PARAMETERS = {
    "gsa_place": "One prepared place. " + _PLACE_RULE,
    "gsa_date": "Leave unset; GSA PVOUT has no dated values.",
    "gsa_temporal_resolution": "Leave as 'long_term'.",
    "area_name": "Prepared area name; the only one is 'Virginia bounding box'.",
    "source": ("Optional: 'global_solar_atlas' or 'nasa_power'; unset for both."),
    "nasa_place": "One prepared place. " + _PLACE_RULE,
    "nasa_parameters": (
        "1 to 3 distinct names: solar_irradiance_all_sky and "
        "solar_irradiance_clear_sky (kWh/m2/day), cloud_amount (%), "
        "air_temperature_mean, air_temperature_daily_maximum and "
        "air_temperature_daily_minimum (degC), precipitation (mm/day)."
    ),
    "start_date": "First day, YYYY-MM-DD, inclusive; earliest 2001-01-01.",
    "end_date": (
        "Last day, YYYY-MM-DD, inclusive. The range is at most 31 days and "
        f"ends no later than the latest stored day (see {DISCOVERY_TOOL})."
    ),
    "nasa_temporal_resolution": "Leave as 'daily'.",
    "analysis_place": "One prepared NASA POWER place. " + _PLACE_RULE,
    "analysis_parameter": (
        "One NASA POWER parameter name, as listed for "
        "get_nasa_power_daily_solar_and_weather_at_location."
    ),
    "start_year": "First whole calendar year, inclusive; 2001 or later.",
    "end_year": "Last whole calendar year, inclusive; at most 30 years in total.",
    "period_1_start_year": "First year of period 1, inclusive.",
    "period_1_end_year": "Last year of period 1; period 1 ends before period 2 starts.",
    "period_2_start_year": "First year of period 2, inclusive.",
    "period_2_end_year": "Last year of period 2; each period needs 3 complete years.",
    "places": (
        "Exactly two distinct prepared places, [A, B]; value is A minus B. "
        + _PLACE_RULE
    ),
}


# --------------------------------------------------------------------------- #
# Draft card "Optimise the System Prompt and Tool Schemas" (10 November 2026)
#
# Opt-in variants, selected with src/mcp/model_facing.py. Everything above
# this line is the default wording (01A-178) and is what the server
# advertises unless a setting says otherwise. Nothing below changes it: the
# variants have their own names (SHORT, SHORT_PARAMETERS, QUALIFICATIONS,
# COMPACT_NOTES), and FROZEN only refers to the constants above, so an edit
# of the default wording needs no change here.
# --------------------------------------------------------------------------- #

_GSA_POINT = "get_global_solar_atlas_annual_pv_power_potential_at_location"
_GSA_AREA = "get_global_solar_atlas_annual_pv_power_potential_area_mean"
_NASA_DAILY = "get_nasa_power_daily_solar_and_weather_at_location"
_GSA_COMPARE = "compare_global_solar_atlas_pv_power_potential_between_locations"
_NASA_SEASONAL = "get_nasa_power_seasonal_cycle_at_location"
_NASA_PERIODS = "compare_nasa_power_periods_at_location"

FROZEN = {
    _GSA_POINT: GSA_AT_LOCATION,
    _GSA_AREA: GSA_AREA_MEAN,
    DISCOVERY_TOOL: DISCOVERY,
    _NASA_DAILY: NASA_POWER_DAILY,
    _GSA_COMPARE: GSA_COMPARE,
    _NASA_SEASONAL: NASA_SEASONAL_CYCLE,
    _NASA_PERIODS: NASA_PERIOD_COMPARE,
}

# The default wording each short text was written from: the first 16 hex
# digits of the SHA-256 of the default description (and, under "parameters",
# of the PARAMETERS texts as sorted JSON). Not a copy of the wording. When
# 01A-178 edits a default description the hash no longer matches, and
# `python -m scripts.evaluation.prompt_schema_variants short-drift` names the
# short texts to review. Nothing fails because of it: off, the server sends
# the new default wording; on, it sends the short text as written here.
SHORT_BASIS = {
    _GSA_POINT: "63f721a608b6deff",
    _GSA_AREA: "d78fcb2ca9080886",
    DISCOVERY_TOOL: "5595a59fd960cf03",
    _NASA_DAILY: "3502a7b76774a2a8",
    _GSA_COMPARE: "c958a1d53c55f9fb",
    _NASA_SEASONAL: "ea1379e548d62f20",
    _NASA_PERIODS: "810afa88a0e7c6a4",
    "parameters": "a291d5df691b62be",
}

# short-v1: the same source, operation, unit, temporal meaning, routing,
# "Cannot answer" boundary and statuses, without the worked examples and the
# description of the result layout (the result names its own fields).
SHORT = {
    _GSA_POINT: f"""\
Global Solar Atlas (GSA) PV power potential (PVOUT) at one prepared place, in \
kWh/kWp/day: the long-term average daily output of a reference 1 kWp fixed, \
optimally tilted PV system. Not a specific year or day, not current or \
forecast generation, not a specific roof. For N kWp the yearly figure is \
value x N x 365 kWh: show that calculation. Two places: {_GSA_COMPARE}; \
dated sunlight or weather: {_NASA_DAILY}; months with the most sunlight: \
{_NASA_SEASONAL}. NASA irradiance (kWh/m2/day) is not PVOUT.

Cannot answer: whether a specific roof or site is suitable, whether or where \
to install, costs, savings, payback or incentives, monthly PVOUT, or any \
forecast. Do not name one of several places "best" when their values differ \
by less than 5 %. The result's limitations list says what is missing; pass \
it on.

Status: available; unavailable (value null, for example masked_in_bounds = no \
GSA data there; say so, do not estimate); unsupported / \
temporal_not_available (any date); error / invalid_parameter (place not \
prepared).""",
    _GSA_AREA: """\
Global Solar Atlas (GSA) PV power potential (PVOUT) averaged over a prepared \
area, in kWh/kWp/day, long-term average. Calculated by Team Aurora: the mean \
of the valid ~1 km cells, NoData excluded, with cell counts and coverage; \
report a partial area as partial. The only area, 'Virginia bounding box', is \
a rectangle, not the state border.

Cannot answer: the value at any single place, roof or site inside the area, \
whether or where to install, or costs and savings.

Status: available; error / invalid_parameter (area not prepared).""",
    DISCOVERY_TOOL: """\
List what the Team Aurora tools can answer for Global Solar Atlas and NASA \
POWER: metadata only (dataset version, exact place labels and area names, \
parameters, units, available period, licence, attribution), never data \
values. Call it when a place name is ambiguous or not accepted, when the \
user asks what is available, or to cite licence and attribution. Forecasts, \
live or current generation, hourly data and arbitrary coordinates are \
outside every tool: say the data is not available, without calling a tool.""",
    _NASA_DAILY: f"""\
NASA POWER daily solar and weather values at one prepared place, for 1 to 3 \
parameters and at most 31 days. Typical monthly patterns over whole years: \
{_NASA_SEASONAL}; two multi-year periods: {_NASA_PERIODS}; do not assemble \
long periods with repeated daily calls.

Values are satellite- and model-based estimates for a coarse grid cell (about \
1 degree for solar, 0.5 x 0.625 degrees for weather), not ground measurements \
or forecasts. Recent days can be provisional (provisional: true) and revised. \
Irradiance is sunlight on a horizontal surface, not PV output: never report \
or compare it as GSA PVOUT.

Status: success; unsupported / temporal_not_available (hourly or monthly, \
before 2001-01-01, or after the latest stored day; the message gives the \
range); error / invalid_parameter (over 31 days or 3 parameters, unknown \
place or parameter, malformed date).""",
    _GSA_COMPARE: """\
Compare Global Solar Atlas (GSA) PV power potential (PVOUT) between exactly \
two prepared places, in kWh/kWp/day, long-term climatology. A = places[0], \
B = places[1]; the difference is A minus B (positive means A is higher). \
within_uncertainty is true when |A - B| / B < 0.05: a project threshold for \
"about the same", not scientific uncertainty, and null when B is 0; when it \
is true, say the ordering should not be relied on. Use it instead of calling \
the point tool twice.

Cannot answer: a ranking of more than two places, NASA POWER values, or a \
siting or installation recommendation.

Status: available; unavailable (one place has no GSA value, difference null; \
do not estimate); error / invalid_parameter (not two distinct prepared \
places).""",
    _NASA_SEASONAL: """\
NASA POWER seasonal cycle at one prepared place: the mean of one parameter \
for each calendar month over whole years start_year to end_year (at most \
30), in the parameter's unit, with the highest and lowest month, their range \
and, for non-negative parameters only, the lowest-to-highest ratio. \
Calculated by Team Aurora from the stored daily values (data_basis derived), \
not a stored NASA POWER value. Typical values for the stated years, not one \
year's observations and not a forecast. Irradiance is sunlight on a \
horizontal surface, not GSA PVOUT.

Status: available; insufficient_data / too_few_periods (a month has fewer \
than 3 valid years or the window under 80 % valid days; value null, do not \
estimate); unsupported / temporal_not_available (years outside the stored \
days); error / invalid_parameter (unknown place or parameter, over 30 years, \
end before start).""",
    _NASA_PERIODS: """\
Compare two multi-year periods of one NASA POWER parameter at one prepared \
place: period 2 minus period 1, in the parameter's unit. Calculated by Team \
Aurora from the stored daily values: each period mean is a \
calendar-day-weighted annual mean of monthly means over whole years. Also \
gives the year-to-year spread over all complete years and the difference in \
units of that spread; a percentage for non-negative parameters only, never \
for temperature. Periods must not overlap and period 1 comes first. A \
comparison of two means: not a trend, not a projection, not a significance \
test.

Status: available; insufficient_data / too_few_periods (a period has fewer \
than 3 complete years; value null, do not estimate); unsupported / \
temporal_not_available (years outside the stored days); error / \
invalid_parameter (unknown place or parameter, overlapping or reversed \
periods, over 30 years).""",
}

_SHORT_PLACE_RULE = (
    "Exact label from the allowed values; if ambiguous or not listed, call "
    f"{DISCOVERY_TOOL}, do not substitute another place."
)
SHORT_PARAMETERS = {
    **PARAMETERS,
    "gsa_place": "One prepared place. " + _SHORT_PLACE_RULE,
    "gsa_date": "Leave unset; no dated values.",
    "area_name": "Prepared area name.",
    "source": "Optional; unset for both sources.",
    "nasa_place": "One prepared place. " + _SHORT_PLACE_RULE,
    "nasa_parameters": (
        "1 to 3 distinct names. Units: irradiance kWh/m2/day, cloud_amount %, "
        "temperature degC, precipitation mm/day."
    ),
    "end_date": (
        "Last day, YYYY-MM-DD, inclusive; at most 31 days, no later than the "
        "latest stored day."
    ),
    "analysis_place": "One prepared place. " + _SHORT_PLACE_RULE,
    "analysis_parameter": "One NASA POWER parameter name.",
    "places": "Exactly two distinct prepared places, [A, B]. " + _SHORT_PLACE_RULE,
}

# TEAM_AURORA_RESULT_QUALIFICATIONS=in-description: a successful result no
# longer repeats its fixed limitation sentences. This text is added to the
# tool description instead and holds whatever the description did not already
# say. QUALIFICATION_COVERAGE lists, for every sentence a result used to
# carry, the words of the description that now state it (checked by
# tests/mcp/test_model_facing_variants.py).
QUALIFICATIONS_LEAD = "Also true of every result, which does not repeat it: "
QUALIFICATIONS = {
    _GSA_POINT: (
        "a ~1 km grid-cell estimate, blind to orientation, shading and "
        "structure; solar resource only (land, grid connection, demand and "
        "permits are not included)."
    ),
    _GSA_AREA: (
        "solar resource only (land, grid connection, demand and permits are "
        "not included); not a forecast."
    ),
    _GSA_COMPARE: (
        "reference PV system potential, not actual installation output or a "
        "specific year; the 5% threshold is not validated dataset uncertainty."
    ),
    _NASA_SEASONAL: (
        "1-degree solar grid cell, not site measurements; days unavailable in "
        "the source are excluded, never replaced by zero."
    ),
    _NASA_PERIODS: (
        "1-degree solar grid cell, not site measurements; not an attribution; "
        "the spread pools the complete years of both periods, so a real shift "
        "is part of it; short periods are within year-to-year noise unless "
        "the difference is well above one unit of spread; unavailable days "
        "are excluded, never replaced by zero; irradiance is not GSA PVOUT."
    ),
}
# The frozen descriptions point at the result's limitations list; with the
# qualifications in the description that list is gone, so these words go too.
QUALIFICATION_EDITS = (
    (" The result's limitations list says what is missing; pass it on.", ""),
    (" and a limitations list", ""),
    (", explanation, limitations)", ", explanation)"),
)
# tool -> [(start of the sentence the result carried, words in the description)]
QUALIFICATION_COVERAGE = {
    _GSA_POINT: [
        ("Area-level estimate", ["~1 km grid", "roof", "shading"]),
        ("Solar resource only", ["grid connection", "permits", "where to install"]),
        ("Long-term average", ["long-term average", "specific year or day"]),
    ],
    _GSA_AREA: [
        ("Mean of the valid ~1 km cells", ["valid ~1 km cells", "single place, roof"]),
        ("Solar resource only", ["grid connection", "permits", "where to install"]),
        ("Long-term average", ["long-term", "not a forecast"]),
    ],
    # The daily description already says all three; nothing is added to it.
    _NASA_DAILY: [
        ("NASA POWER values are dated", ["grid cell", "not ground measurements"]),
        ("Recent values may be provisional", ["provisional", "revised"]),
        ("NASA POWER irradiance is not", ["Irradiance", "GSA PVOUT"]),
    ],
    _GSA_COMPARE: [
        ("Long-term climatology", ["long-term climatology", "specific year"]),
        ("Reference PV system potential", ["not actual installation output"]),
        ("The 5% threshold", ["project threshold", "not validated dataset"]),
        ("Solar-resource comparison only", ["installation recommendation"]),
    ],
    _NASA_SEASONAL: [
        ("The range and ratio", ["not one year's observations"]),
        ("NASA POWER values are dated", ["1-degree solar grid", "not site meas"]),
        ("Calculated from stored daily", ["never replaced by zero"]),
        ("NASA POWER irradiance is not", ["Irradiance", "not GSA PVOUT"]),
    ],
    _NASA_PERIODS: [
        ("A difference between two", ["not a trend", "attribution", "significance"]),
        ("The year-to-year spread pools", ["pools the complete years"]),
        ("Short periods are within", ["within year-to-year noise"]),
        ("NASA POWER values are dated", ["1-degree solar grid", "not site meas"]),
        ("Calculated from stored daily", ["never replaced by zero"]),
        ("NASA POWER irradiance is not", ["irradiance is not GSA PVOUT"]),
    ],
}

# TEAM_AURORA_RESULT_FORMAT=compact-v1: what a tool's results no longer
# repeat, said once: the display rounding the 01A-216 results carried in
# their "rounding" field, and how to read the daily rows.
COMPACT_NOTES = {
    _NASA_DAILY: (
        "In a result, constant_fields holds the fields that are the same on "
        "every row."
    ),
    _GSA_COMPARE: (
        "Display values to 3 decimals and the relative difference as a "
        "percentage to 2."
    ),
    _NASA_SEASONAL: "Display values to 3 decimals and the ratio to 2.",
    _NASA_PERIODS: (
        "Display means, difference and spread to 4 decimals and the " "percentage to 1."
    ),
}

# (tool, schema property) -> key of PARAMETERS / SHORT_PARAMETERS.
PARAMETER_KEYS = {
    _GSA_POINT: {
        "place": "gsa_place",
        "date": "gsa_date",
        "temporal_resolution": "gsa_temporal_resolution",
    },
    _GSA_AREA: {"area_name": "area_name"},
    DISCOVERY_TOOL: {"source": "source"},
    _NASA_DAILY: {
        "place": "nasa_place",
        "parameters": "nasa_parameters",
        "start_date": "start_date",
        "end_date": "end_date",
        "temporal_resolution": "nasa_temporal_resolution",
    },
    _GSA_COMPARE: {"places": "places"},
    _NASA_SEASONAL: {
        "place": "analysis_place",
        "parameter": "analysis_parameter",
        "start_year": "start_year",
        "end_year": "end_year",
    },
    _NASA_PERIODS: {
        "place": "analysis_place",
        "parameter": "analysis_parameter",
        "period_1_start_year": "period_1_start_year",
        "period_1_end_year": "period_1_end_year",
        "period_2_start_year": "period_2_start_year",
        "period_2_end_year": "period_2_end_year",
    },
}
