"""Real stdio checks of the model-facing tool descriptions (task 01A-115).

The descriptions are what ClimateGPT reads before it calls a tool. These
tests check that every tool and parameter is described, that each
description names its source, unit and temporal meaning, and that the
worked examples in the descriptions return what the descriptions say.
GSA values come from the validated snapshot used by test_gsa_server. The
NASA POWER examples run against a small temporary store, so they do not need
the published store.
"""

import asyncio
import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters

from src.mcp.nasa_power_data import PARAMETER_CODES
from src.preprocessing.nasa_power_update import COLUMNS
from tests.unit.test_nasa_power_mcp_data import _row

ROOT = Path(__file__).resolve().parents[2]
AT_LOCATION = "get_global_solar_atlas_annual_pv_power_potential_at_location"
AREA_MEAN = "get_global_solar_atlas_annual_pv_power_potential_area_mean"
DISCOVERY = "list_available_solar_and_weather_data_sources_and_locations"
NASA_DAILY = "get_nasa_power_daily_solar_and_weather_at_location"
COMPARE = "compare_global_solar_atlas_pv_power_potential_between_locations"
SEASONAL = "get_nasa_power_seasonal_cycle_at_location"
PERIODS = "compare_nasa_power_periods_at_location"

# Words each description must contain: source, unit and temporal meaning.
REQUIRED_TERMS = {
    AT_LOCATION: ["Global Solar Atlas", "kWh/kWp/day", "long-term", "1 kWp"],
    AREA_MEAN: ["Global Solar Atlas", "kWh/kWp/day", "long-term", "NoData"],
    DISCOVERY: ["Global Solar Atlas", "NASA POWER", "licence", "attribution"],
    NASA_DAILY: ["NASA POWER", "31 days", "provisional", "not PV output"],
    COMPARE: ["Global Solar Atlas", "kWh/kWp/day", "long-term", "0.05"],
    SEASONAL: ["NASA POWER", "derived", "insufficient_data", "not a forecast"],
    PERIODS: ["NASA POWER", "period 2 minus period 1", "not a trend", "never"],
}
PLACE_PARAMETERS = [
    (AT_LOCATION, "place"),
    (NASA_DAILY, "place"),
    (COMPARE, "places"),
    (SEASONAL, "place"),
    (PERIODS, "place"),
]


def exchange(requests=(), env=None):
    async def run():
        async with asyncio.timeout(30):
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "src.mcp.server"],
                cwd=str(ROOT),
                env=env,
            )
            async with Client(params, read_timeout_seconds=10) as client:
                tools = {t.name: t for t in (await client.list_tools()).tools}
                results = [await client.call_tool(n, a) for n, a in requests]
                return tools, results

    return asyncio.run(run())


def test_every_tool_and_parameter_is_described():
    tools, _ = exchange()
    assert set(tools) == set(REQUIRED_TERMS)
    for name, tool in tools.items():
        for term in REQUIRED_TERMS[name]:
            assert term in tool.description, (name, term)
        assert "Example" in tool.description, name
        for parameter, schema in tool.input_schema["properties"].items():
            assert schema.get("description", "").strip(), (name, parameter)
    units = tools[NASA_DAILY].input_schema["properties"]["parameters"]
    for unit in ("kWh/m2/day", "%", "degC", "mm/day"):
        assert unit in units["description"], unit


def test_value_tools_state_their_statuses():
    tools, _ = exchange()
    for name in (AT_LOCATION, AREA_MEAN, NASA_DAILY, COMPARE):
        assert "invalid_parameter" in tools[name].description, name
    for name in (AT_LOCATION, NASA_DAILY):
        assert "temporal_not_available" in tools[name].description, name
    for name in (AT_LOCATION, COMPARE):
        assert "unavailable" in tools[name].description, name


def test_place_parameters_explain_exact_labels_and_discovery():
    tools, _ = exchange()
    for name, parameter in PLACE_PARAMETERS:
        schema = tools[name].input_schema["properties"][parameter]
        assert "exact label" in schema["description"].lower(), name
        assert DISCOVERY in schema["description"], name
        labels = schema.get("enum") or schema["items"]["enum"]
        assert "Fairfax, VA (GMU)" in labels and "Madrid, Spain" in labels


def test_discovery_tells_the_model_not_to_call_tools_for_forecasts():
    tools, _ = exchange()
    description = tools[DISCOVERY].description
    assert "Forecasts" in description and "without calling a tool" in description


def test_documented_examples_return_what_the_descriptions_say():
    _, results = exchange(
        [
            (AT_LOCATION, {"place": "Fairfax, VA (GMU)"}),
            (AT_LOCATION, {"place": "Reykjavik, Iceland"}),
            (AT_LOCATION, {"place": "Fairfax, VA (GMU)", "date": "2024-06-01"}),
            (AREA_MEAN, {"area_name": "Virginia bounding box"}),
            (COMPARE, {"places": ["Madrid, Spain", "Nairobi, Kenya"]}),
            (AT_LOCATION, {"place": "Fairfax"}),
        ]
    )
    fairfax, reykjavik, dated, area, compare, short_name = [
        r.structured_content for r in results
    ]
    assert fairfax["status"] == "available" and round(fairfax["value"], 2) == 4.01
    assert reykjavik["status"] == "unavailable" and reykjavik["value"] is None
    assert reykjavik["reason"] == "masked_in_bounds"
    assert dated["status"] == "unsupported"
    assert dated["reason"] == "temporal_not_available"
    assert area["status"] == "available" and round(area["value"], 2) == 3.93
    madrid, nairobi, difference = compare["records"]
    assert (round(madrid["value"], 2), round(nairobi["value"], 2)) == (4.53, 4.24)
    assert round(difference["value"], 2) == 0.29
    assert results[5].is_error and short_name["reason"] == "invalid_parameter"


def _nasa_store(root):
    """Write a one-place store holding the Richmond example of the description."""
    relative = "versions/nasa-power-test/nasa_power_daily.csv"
    data_path = root / relative
    data_path.parent.mkdir(parents=True)
    days = [(date(2026, 7, 1) + timedelta(days=n)).isoformat() for n in range(7)]
    rows = [
        {**_row("Richmond, VA", code, day, value), "query_lat": 37.5407}
        for code, value in (("ALLSKY_SFC_SW_DWN", 6.4), ("T2M", 27.0))
        for day in days
    ]
    with data_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    pointer = {
        "data_path": relative,
        "dataset_version": "nasa-power-test",
        "latest_validated_date": {c: "2026-08-31" for c in PARAMETER_CODES.values()},
    }
    (root / "current.json").write_text(json.dumps(pointer), encoding="utf-8")
    return root


def test_documented_nasa_power_examples_return_what_the_description_says(
    tmp_path,
):
    example = {
        "place": "Richmond, VA",
        "parameters": ["solar_irradiance_all_sky", "air_temperature_mean"],
        "start_date": "2026-07-01",
        "end_date": "2026-07-07",
    }
    _, results = exchange(
        [
            (NASA_DAILY, example),
            (NASA_DAILY, {**example, "temporal_resolution": "monthly"}),
            (NASA_DAILY, {**example, "end_date": "2026-08-31"}),
        ],
        env={"NASA_POWER_STORE": str(_nasa_store(tmp_path))},
    )
    week, monthly, two_months = results
    assert week.is_error is False
    assert len(week.structured_content["series"]["parameter_series"]) == 2
    assert (
        sum(
            len(series["values"])
            for series in week.structured_content["series"]["parameter_series"]
        )
        == 14
    )
    assert monthly.structured_content["status"] == "unsupported"
    assert monthly.structured_content["reason"] == "temporal_not_available"
    assert two_months.is_error is True
    assert two_months.structured_content["reason"] == "invalid_parameter"


def test_gsa_tools_state_what_they_cannot_answer():
    # 01A-178 metadata v1: the decision boundary is in the description.
    tools, _ = exchange()
    for name in (AT_LOCATION, AREA_MEAN, COMPARE):
        assert "Cannot answer:" in tools[name].description, name
    point = tools[AT_LOCATION].description
    for term in ("roof", "install", "forecast", "x N x 365", SEASONAL):
        assert term in point, term


def test_available_gsa_results_carry_plain_limitations():
    # 01A-178 metadata v1: an available value arrives with what it cannot show.
    _, results = exchange(
        [
            (AT_LOCATION, {"place": "Fairfax, VA (GMU)"}),
            (AREA_MEAN, {}),
            (AT_LOCATION, {"place": "Reykjavik, Iceland"}),
        ]
    )
    point, area, nodata = (r.structured_content for r in results)
    point_text = " ".join(point["limitations"])
    for term in ("roof", "grid connection", "cost", "not a forecast"):
        assert term in point_text, term
    # The N kWp formula stays in the description only: in the result it led
    # the model to add an unrequested, miscalculated yearly figure.
    assert "365" not in point_text
    assert "single place, roof or site" in " ".join(area["limitations"])
    assert "limitations" not in nodata
