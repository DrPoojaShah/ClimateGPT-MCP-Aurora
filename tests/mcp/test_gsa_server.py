"""Real stdio integration tests for the GSA MCP tools (task 01A-83).

No mocks replace the server or the SDK: each test starts ``python -m
src.mcp.server`` as a subprocess and talks to it through the official client.
Expected values come from the 01A-77 records validated under 01A-78
(``tests/fixtures/mcp/gsa_pvout_records_snapshot.json``). The fault fixture
only points the child at a disposable records file; committed data is never
touched. No test skips.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from src.schema.output_record import FIELDS, validate_record

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = json.loads(
    (ROOT / "tests/fixtures/mcp/gsa_pvout_records_snapshot.json").read_text()
)["records"]
ROSTER = {
    (r["query_lat"], r["query_lon"]): r
    for r in SNAPSHOT
    if r["record_kind"] == "point_value"
}
AREA = next(r for r in SNAPSHOT if r["record_kind"] == "area_statistic")
FAIRFAX = "Fairfax, VA (GMU)"
TOOLS = {
    "compare_global_solar_atlas_pv_power_potential_between_locations",
    "get_global_solar_atlas_annual_pv_power_potential_at_location",
    "get_global_solar_atlas_annual_pv_power_potential_area_mean",
    "list_available_solar_and_weather_data_sources_and_locations",
    "get_nasa_power_daily_solar_and_weather_at_location",
    "get_nasa_power_seasonal_cycle_at_location",
    "compare_nasa_power_periods_at_location",
}


def record_of(payload):
    """Split an available GSA payload into its record and limitations (01A-178)."""
    record = dict(payload)
    limitations = record.pop("limitations", None)
    if record["status"] == "available":
        assert limitations and all(isinstance(s, str) for s in limitations)
    else:
        assert limitations is None
    return record


def exchange(requests=(), *, fault=None, result_format=None):
    """Bound initialization + all calls + cleanup, with per-request deadlines."""

    async def run():
        async with asyncio.timeout(30):
            args = ["-m", "src.mcp.server"]
            if fault:
                args = [str(ROOT / "tests/fixtures/mcp/gsa_fault_server.py"), fault]
            env = os.environ.copy() if result_format is not None else None
            if result_format is not None:
                env["TEAM_AURORA_RESULT_FORMAT"] = result_format
            params = StdioServerParameters(
                command=sys.executable, args=args, cwd=str(ROOT), env=env
            )
            async with Client(params, read_timeout_seconds=10) as client:
                discovery = await client.list_tools()
                results = [
                    await client.call_tool(name, arguments)
                    for name, arguments in requests
                ]
                return discovery, results

    return asyncio.run(run())


def text_equals_structured(result):
    assert len(result.content) == 1 and result.content[0].type == "text"
    assert json.loads(result.content[0].text) == result.structured_content


def assert_error(result, reason="invalid_parameter"):
    assert result.is_error is True
    payload = result.structured_content
    assert payload["status"] == "error"
    assert payload["value"] is None
    assert payload["reason"] == reason
    text_equals_structured(result)
    return payload["message"]


def assert_temporal_unsupported(result):
    assert result.is_error is False
    payload = result.structured_content
    assert payload["status"] == "unsupported"
    assert payload["reason"] == "temporal_not_available"
    assert payload["value"] is None
    text_equals_structured(result)


# --------------------------------------------------------------------------- #
# Discovery and the full pilot set
# --------------------------------------------------------------------------- #


def test_success_response_text_uses_dense_json():
    _, results = exchange(
        [
            (
                "get_global_solar_atlas_annual_pv_power_potential_at_location",
                {"place": FAIRFAX},
            )
        ]
    )
    result = results[0]

    assert result.is_error is False
    dense = json.dumps(
        result.structured_content,
        separators=(",", ":"),
    )
    default = json.dumps(result.structured_content)

    assert result.content[0].text == dense
    assert result.content[0].text != default


def test_discovery_advertises_closed_schemas():
    discovery, _ = exchange()
    assert {tool.name for tool in discovery.tools} == TOOLS
    for tool in discovery.tools:
        assert tool.input_schema["additionalProperties"] is False
    get = next(
        t
        for t in discovery.tools
        if t.name == "get_global_solar_atlas_annual_pv_power_potential_at_location"
    )
    assert get.input_schema["required"] == ["place"]
    assert get.input_schema["properties"]["place"]["type"] == "string"
    # 01A-128: the analysis tools advertise closed place and parameter lists
    # and whole calendar years as bounded integers.
    for name in (
        "get_nasa_power_seasonal_cycle_at_location",
        "compare_nasa_power_periods_at_location",
    ):
        tool = next(t for t in discovery.tools if t.name == name)
        properties = tool.input_schema["properties"]
        assert "enum" in properties["place"]
        assert properties["parameter"]["enum"] == [
            "solar_irradiance_all_sky",
            "solar_irradiance_clear_sky",
            "cloud_amount",
            "air_temperature_mean",
            "air_temperature_daily_maximum",
            "air_temperature_daily_minimum",
            "precipitation",
        ]
        years = [n for n in properties if n.endswith("year")]
        assert years and all(
            (properties[n]["type"], properties[n]["minimum"], properties[n]["maximum"])
            == ("integer", 2001, 2100)
            for n in years
        )


def test_all_26_points_are_served_unchanged_from_the_validated_release():
    _, results = exchange(
        [
            (
                "list_available_solar_and_weather_data_sources_and_locations",
                {"source": "global_solar_atlas"},
            )
        ]
    )
    listing = results[0]
    assert not listing.is_error
    places = listing.structured_content["sources"][0]["locations"]
    assert len(places) == 26
    _, results = exchange(
        [
            (
                "get_global_solar_atlas_annual_pv_power_potential_at_location",
                {"place": p},
            )
            for p in places
        ]
    )
    served = 0
    for place, result in zip(places, results, strict=True):
        assert not result.is_error, place
        record = record_of(result.structured_content)
        assert set(record) == set(FIELDS)
        assert validate_record(record) == []
        expected = ROSTER[(record["query_lat"], record["query_lon"])]
        assert record == expected, place
        text_equals_structured(result)
        served += 1
    assert served == 26


def test_valid_location_returns_value_and_required_metadata():
    _, results = exchange(
        [
            (
                "get_global_solar_atlas_annual_pv_power_potential_at_location",
                {"place": "Fairfax, VA (GMU)"},
            )
        ]
    )
    record = results[0].structured_content
    assert results[0].is_error is False
    assert record["status"] == "available" and record["reason"] is None
    assert record["value"] == pytest.approx(4.010000228881836, rel=0, abs=1e-9)
    assert record["unit"] == "kWh/kWp/day"
    assert record["source_id"] == "gsa"
    assert record["source_version"] == "v2.2.68"
    assert record["dataset_version"] == "gsa-v2.2.68-2026-05-06"
    assert record["resolution_arcsec"] == 30.0
    assert record["temporal_interpretation"] == "long_term_climatology"
    assert record["temporal_resolution"] == "long_term"
    assert record["record_id"] == "gsa:PVOUT:fairfax-va-gmu"
    assert record["variable_name"] == "PV power potential"


def test_nodata_is_null_unavailable_with_reason_not_zero():
    _, results = exchange(
        [
            (
                "get_global_solar_atlas_annual_pv_power_potential_at_location",
                {"place": "Reykjavik, Iceland"},
            )
        ]
    )
    record = results[0].structured_content
    assert results[0].is_error is False
    assert record["status"] == "unavailable"
    assert record["reason"] == "masked_in_bounds"
    assert record["value"] is None
    assert record["unit"] == "kWh/kWp/day"
    text_equals_structured(results[0])


# --------------------------------------------------------------------------- #
# Aggregation
# --------------------------------------------------------------------------- #


def test_area_statistic_reports_counts_and_coverage():
    _, results = exchange(
        [
            (
                "list_available_solar_and_weather_data_sources_and_locations",
                {"source": "global_solar_atlas"},
            ),
            ("get_global_solar_atlas_annual_pv_power_potential_area_mean", {}),
        ]
    )
    assert results[0].structured_content["sources"][0]["areas"] == [
        "Virginia bounding box"
    ]
    record = record_of(results[1].structured_content)
    assert results[1].is_error is False
    assert record == AREA
    assert record["statistic"] == "mean"
    assert record["aggregation_method"] == "mean of valid cells; NoData excluded"
    assert record["weighting"] == "unweighted"
    assert record["n_expected"] == 355212
    assert record["n_valid"] == 345750
    assert record["n_missing"] == 9462
    assert record["coverage"] == pytest.approx(345750 / 355212)
    assert record["completeness"] == "partial"
    assert record["value"] == pytest.approx(3.927606536281169, rel=0, abs=1e-9)
    text_equals_structured(results[1])


def test_unknown_area_is_invalid_parameter():
    _, results = exchange(
        [
            (
                "get_global_solar_atlas_annual_pv_power_potential_area_mean",
                {"area_name": "Atlantis"},
            )
        ]
    )
    assert "not one of" in assert_error(results[0])


# --------------------------------------------------------------------------- #
# Unsupported and invalid requests
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "temporal",
    [
        {"date": "2026-09-29"},
        {"temporal_resolution": "daily"},
        {"date": "2026-09-29", "temporal_resolution": "daily"},
    ],
)
def test_temporal_requests_are_unsupported_not_annual_values(temporal):
    _, results = exchange(
        [
            (
                "get_global_solar_atlas_annual_pv_power_potential_at_location",
                {"place": FAIRFAX, **temporal},
            )
        ]
    )
    assert_temporal_unsupported(results[0])


@pytest.mark.parametrize(
    "arguments",
    [
        {"place": FAIRFAX, "month": 7},
        {"place": FAIRFAX, "forecast": True},
        {"place": FAIRFAX, "lat": 38.83, "lon": -77.30},
        {},
        {"place": None},
        {"place": 123},
        {"place": []},
        {"place": FAIRFAX, "date": 123},
        {"place": FAIRFAX, "temporal_resolution": None},
    ],
)
def test_unknown_or_invalid_arguments_are_explicit_errors(arguments):
    _, results = exchange(
        [("get_global_solar_atlas_annual_pv_power_potential_at_location", arguments)]
    )
    message = assert_error(results[0])
    assert "schema" in message


def test_list_tool_does_not_ignore_filters():
    _, results = exchange(
        [
            (
                "list_available_solar_and_weather_data_sources_and_locations",
                {"country": "US"},
            )
        ]
    )
    assert_error(results[0])


@pytest.mark.parametrize("place", ["Atlantis", "", "Fairfax"])
def test_unknown_place_is_distinguishable_from_data_failure(place):
    _, results = exchange(
        [
            (
                "get_global_solar_atlas_annual_pv_power_potential_at_location",
                {"place": place},
            )
        ]
    )
    message = assert_error(results[0])
    assert "not one of" in message
    assert "data_access_failure" not in message


def test_unknown_tool_is_error():
    _, results = exchange([("not_a_real_gsa_tool", {})])
    assert_error(results[0])


@pytest.mark.parametrize(
    "fault", ["missing", "malformed", "shape", "empty", "not-object", "invalid-record"]
)
def test_broken_records_source_is_data_access_failure_and_sanitized(fault):
    _, results = exchange(
        [
            (
                "get_global_solar_atlas_annual_pv_power_potential_at_location",
                {"place": FAIRFAX},
            ),
            ("get_global_solar_atlas_annual_pv_power_potential_area_mean", {}),
        ],
        fault=fault,
    )
    for result in results:
        message = assert_error(result, "data_access_failure")
        assert str(ROOT) not in message
        assert "private-source" not in message
        assert "Traceback" not in message


def test_valid_call_after_errors_in_same_session():
    _, results = exchange(
        [
            (
                "get_global_solar_atlas_annual_pv_power_potential_at_location",
                {"place": FAIRFAX, "month": 7},
            ),
            (
                "get_global_solar_atlas_annual_pv_power_potential_at_location",
                {"place": FAIRFAX, "date": "2026-09-29"},
            ),
            (
                "get_global_solar_atlas_annual_pv_power_potential_at_location",
                {"place": FAIRFAX},
            ),
        ]
    )
    assert_error(results[0])
    assert_temporal_unsupported(results[1])
    assert results[2].structured_content["value"] == pytest.approx(4.010000228881836)


COMPARISON_TOOL = "compare_global_solar_atlas_pv_power_potential_between_locations"


@pytest.mark.parametrize(
    "places",
    [
        ["Fairfax, VA (GMU)", "Richmond, VA"],
        ["Phoenix, US", "Seattle, US"],
        ["Madrid, Spain", "Nairobi, Kenya"],
    ],
)
def test_comparison_mcp_returns_source_records_and_valid_difference(places):
    _, results = exchange(
        [
            (
                "get_global_solar_atlas_annual_pv_power_potential_at_location",
                {"place": places[0]},
            ),
            (
                "get_global_solar_atlas_annual_pv_power_potential_at_location",
                {"place": places[1]},
            ),
            (COMPARISON_TOOL, {"places": places}),
        ],
        result_format="compact-v2",
    )
    result = results[2]
    assert result.is_error is False
    text_equals_structured(result)
    payload = result.structured_content
    a = record_of(results[0].structured_content)
    b = record_of(results[1].structured_content)

    assert payload["format_version"] == "01A-216-v1.3r2"
    assert "records" not in payload

    assert payload["values"]["A"] == pytest.approx(a["value"])
    assert payload["values"]["B"] == pytest.approx(b["value"])
    assert payload["comparison"]["difference"] == pytest.approx(a["value"] - b["value"])
    assert payload["comparison"]["within_uncertainty"] == (
        abs(a["value"] - b["value"]) / b["value"] < 0.05
    )

    assert payload["summary"]["direction"] == "A minus B"
    assert payload["header"]["unit"] == "kWh/kWp/day"
    assert payload["header"]["source_id"] == "gsa"


@pytest.mark.parametrize(
    "places",
    [
        ["Reykjavik, Iceland", "Fairfax, VA (GMU)"],
        ["Fairfax, VA (GMU)", "Reykjavik, Iceland"],
    ],
)
def test_comparison_mcp_preserves_nodata(places):
    _, results = exchange(
        [(COMPARISON_TOOL, {"places": places})], result_format="compact-v2"
    )
    result = results[0]
    assert result.is_error is False
    text_equals_structured(result)
    payload = result.structured_content
    assert payload["format_version"] == "01A-216-v1.3r2"
    assert "records" not in payload
    assert payload["comparison"]["status"] == "unavailable"
    assert payload["comparison"]["reason"] == "masked_in_bounds"
    assert "difference" not in payload["comparison"]
    assert "within_uncertainty" not in payload["comparison"]

    unavailable_operand = "A" if places[0] == "Reykjavik, Iceland" else "B"
    assert unavailable_operand not in payload["values"]
    assert payload["exceptions"][unavailable_operand]["reason"] == "masked_in_bounds"


@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {"places": "Fairfax, VA (GMU)"},
        {"places": []},
        {"places": ["Fairfax, VA (GMU)"]},
        {"places": ["Fairfax, VA (GMU)", "Richmond, VA", "Seattle, US"]},
        {"places": ["Fairfax, VA (GMU)", "Fairfax, VA (GMU)"]},
        {"places": ["Fairfax, VA (GMU)", "Unknown place"]},
        {"places": ["Fairfax, VA (GMU)", 5]},
        {"places": ["Fairfax, VA (GMU)", "Richmond, VA"], "source": "nasa_power"},
        {"places": ["Fairfax, VA (GMU)", "Richmond, VA"], "date": "2024-01-01"},
    ],
)
def test_comparison_mcp_rejects_invalid_requests(arguments):
    _, results = exchange([(COMPARISON_TOOL, arguments)])
    assert_error(results[0])


def test_comparison_discovery_advertises_pairwise_scope():
    discovery, _ = exchange()
    tool = next(t for t in discovery.tools if t.name == COMPARISON_TOOL)
    assert tool.input_schema["additionalProperties"] is False
    places = tool.input_schema["properties"]["places"]
    assert places["minItems"] == places["maxItems"] == 2
    assert places["uniqueItems"] is True
    assert FAIRFAX in places["items"]["enum"]
    assert "Reykjavik, Iceland" in places["items"]["enum"]


@pytest.mark.parametrize(
    "fault", ["missing", "malformed", "shape", "empty", "not-object", "invalid-record"]
)
def test_comparison_source_failure_is_sanitized(fault):
    _, results = exchange(
        [
            (
                COMPARISON_TOOL,
                {"places": ["Fairfax, VA (GMU)", "Richmond, VA"]},
            )
        ],
        fault=fault,
    )
    message = assert_error(results[0], "data_access_failure")
    assert str(ROOT) not in message
    assert "private-source" not in message
    assert "Traceback" not in message
