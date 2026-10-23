"""Tests for the GSA MCP data access layer and in-process tool behaviour.

The tools serve the processed 01A-77 records. In the repository checkout the
resolved source is the hash-pinned snapshot under tests/fixtures/mcp (or the
real data/processed file when present); records are served unchanged.
"""

import asyncio
import json
from pathlib import Path

import pytest

from src.mcp import gsa_pilot_data
from src.mcp.gsa_pilot_data import (
    PilotLocationError,
    RecordsSourceError,
    data_source,
    get_area_statistic_record,
    get_pilot_pvout_record,
    list_area_names,
    list_pilot_places,
    load_records,
    resolve_records_path,
)
from src.mcp.server import server

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT / "tests/fixtures/mcp/gsa_pvout_records_snapshot.json"


def _call(name, arguments):
    return asyncio.run(server.call_tool(name, arguments))


# --------------------------------------------------------------------------- #
# Source resolution
# --------------------------------------------------------------------------- #


def test_records_source_is_the_processed_artifact_or_its_snapshot(monkeypatch):
    monkeypatch.delenv("GSA_RECORDS_PATH", raising=False)
    path = resolve_records_path()
    assert path is not None
    assert path.name in {"gsa_pvout_records.json", "gsa_pvout_records_snapshot.json"}
    assert data_source()["kind"] in {"processed_records", "validated_snapshot"}


def test_env_override_wins_and_missing_override_is_a_source_error(
    monkeypatch, tmp_path
):
    missing = tmp_path / "absent.json"
    monkeypatch.setenv("GSA_RECORDS_PATH", str(missing))
    assert resolve_records_path() == missing
    assert data_source()["kind"] == "override"
    with pytest.raises(RecordsSourceError):
        load_records()
    with pytest.raises(RecordsSourceError):
        get_pilot_pvout_record("Fairfax, VA (GMU)")


def test_fallback_order_processed_then_snapshot_then_legacy(monkeypatch, tmp_path):
    monkeypatch.delenv("GSA_RECORDS_PATH", raising=False)
    monkeypatch.setattr(
        gsa_pilot_data, "_PROCESSED_RECORDS_PATH", tmp_path / "none.json"
    )
    assert resolve_records_path() == gsa_pilot_data._SNAPSHOT_RECORDS_PATH
    monkeypatch.setattr(gsa_pilot_data, "_SNAPSHOT_RECORDS_PATH", tmp_path / "no")
    assert resolve_records_path() is None
    assert data_source()["kind"] == "legacy_pilot_csv"
    # Legacy path still works (initial 01A-81 behaviour) but is labelled as such.
    legacy = get_pilot_pvout_record("Fairfax, VA (GMU)")
    assert legacy["record_id"] == "gsa:PVOUT:fairfax-va-gmu:annual"
    assert list_area_names() == []
    with pytest.raises(PilotLocationError):
        get_area_statistic_record("Virginia bounding box")


@pytest.mark.parametrize(
    "contents",
    [
        "{not json",
        "[]",
        json.dumps({"metadata": {}, "records": []}),
        json.dumps({"metadata": {}, "records": [1]}),
        json.dumps({"metadata": {}, "records": [{"value": 0}]}),
    ],
)
def test_malformed_records_are_source_errors_not_records(
    monkeypatch, tmp_path, contents
):
    path = tmp_path / "bad.json"
    path.write_text(contents)
    monkeypatch.setenv("GSA_RECORDS_PATH", str(path))
    with pytest.raises(RecordsSourceError):
        load_records()


# --------------------------------------------------------------------------- #
# Records are served unchanged
# --------------------------------------------------------------------------- #


def test_prepared_places_include_valid_and_nodata_cases():
    places = list_pilot_places()
    assert len(places) == 26
    assert "Fairfax, VA (GMU)" in places
    assert "Reykjavik, Iceland" in places


def test_point_record_is_the_pipeline_record_byte_for_byte():
    snapshot = json.loads(SNAPSHOT.read_text())["records"]
    expected = next(r for r in snapshot if r["record_id"] == "gsa:PVOUT:fairfax-va-gmu")
    served = get_pilot_pvout_record("  fairfax, va (gmu) ")
    assert served == expected
    assert served["value"] == pytest.approx(4.010000228881836)
    assert served["unit"] == "kWh/kWp/day"
    assert served["source_version"] == "v2.2.68"
    assert served["resolution_arcsec"] == 30.0
    assert served["temporal_interpretation"] == "long_term_climatology"
    assert served["variable_name"] == "PV power potential"


def test_reykjavik_nodata_is_null_and_not_fabricated():
    record = get_pilot_pvout_record("Reykjavik, Iceland")
    assert record["status"] == "unavailable"
    assert record["value"] is None
    assert record["reason"] == "masked_in_bounds"


def test_unknown_place_is_not_silently_substituted():
    with pytest.raises(PilotLocationError, match="not in the prepared pilot artifact"):
        get_pilot_pvout_record("Not a prepared place")


def test_area_statistic_is_served_with_counts_and_coverage():
    assert list_area_names() == ["Virginia bounding box"]
    area = get_area_statistic_record("virginia BOUNDING box")
    assert area["record_kind"] == "area_statistic"
    assert area["statistic"] == "mean"
    assert area["weighting"] == "unweighted"
    assert area["n_expected"] == 355212
    assert area["n_valid"] == 345750
    assert area["n_missing"] == 9462
    assert area["coverage"] == pytest.approx(345750 / 355212)
    assert area["completeness"] == "partial"
    assert area["value"] == pytest.approx(3.927606536281169)
    with pytest.raises(PilotLocationError):
        get_area_statistic_record("Nowhere")


# --------------------------------------------------------------------------- #
# In-process tool behaviour
# --------------------------------------------------------------------------- #


def test_mcp_server_registers_bounded_tools_with_closed_schemas():
    tools = asyncio.run(server.list_tools())
    assert {tool.name for tool in tools} == {
        "get_global_solar_atlas_annual_pv_power_potential_at_location",
        "get_global_solar_atlas_annual_pv_power_potential_area_mean",
        "list_available_solar_and_weather_data_sources_and_locations",
        "get_nasa_power_daily_solar_and_weather_at_location",
        "compare_global_solar_atlas_pv_power_potential_between_locations",
        "get_nasa_power_seasonal_cycle_at_location",
        "compare_nasa_power_periods_at_location",
    }
    for tool in tools:
        assert tool.input_schema["additionalProperties"] is False
    # 01A-128: the analysis tools take closed place and parameter lists and
    # whole calendar years as bounded integers.
    by_name = {tool.name: tool for tool in tools}
    for name in (
        "get_nasa_power_seasonal_cycle_at_location",
        "compare_nasa_power_periods_at_location",
    ):
        properties = by_name[name].input_schema["properties"]
        assert properties["place"]["enum"]
        assert properties["parameter"]["enum"]
        years = [key for key in properties if key.endswith("year")]
        assert years
        for key in years:
            assert properties[key]["type"] == "integer"
            assert properties[key]["minimum"] == 2001
            assert properties[key]["maximum"] == 2100


def test_mcp_tool_returns_structured_real_data():
    result = _call(
        "get_global_solar_atlas_annual_pv_power_potential_at_location",
        {"place": "Fairfax, VA (GMU)"},
    )
    content = result.structured_content
    assert result.is_error is False
    assert content["status"] == "available"
    assert content["value"] == pytest.approx(4.010000228881836)
    assert content["record_id"] == "gsa:PVOUT:fairfax-va-gmu"


def test_mcp_area_tool_returns_the_area_record():
    result = _call("get_global_solar_atlas_annual_pv_power_potential_area_mean", {})
    assert result.is_error is False
    assert result.structured_content["record_id"] == "gsa:PVOUT:virginia-bbox:mean"
    assert result.structured_content["n_missing"] == 9462


def test_mcp_tool_rejects_dated_daily_request():
    result = _call(
        "get_global_solar_atlas_annual_pv_power_potential_at_location",
        {
            "place": "Fairfax, VA (GMU)",
            "date": "2026-09-29",
            "temporal_resolution": "daily",
        },
    )
    content = result.structured_content
    assert result.is_error is False
    assert content["status"] == "unsupported"
    assert content["value"] is None
    assert content["reason"] == "temporal_not_available"


@pytest.mark.parametrize(
    "extra_arguments",
    [{"date": "2026-09-29"}, {"temporal_resolution": "daily"}],
)
def test_mcp_tool_rejects_each_temporal_argument(extra_arguments):
    result = _call(
        "get_global_solar_atlas_annual_pv_power_potential_at_location",
        {"place": "Fairfax, VA (GMU)", **extra_arguments},
    )
    content = result.structured_content
    assert result.is_error is False
    assert content["status"] == "unsupported"
    assert content["reason"] == "temporal_not_available"


def test_mcp_tool_returns_invalid_parameter_for_unknown_place():
    result = _call(
        "get_global_solar_atlas_annual_pv_power_potential_at_location",
        {"place": "Not a prepared place"},
    )
    content = result.structured_content
    assert result.is_error is True
    assert content["status"] == "error"
    assert content["value"] is None
    assert content["reason"] == "invalid_parameter"


@pytest.mark.parametrize(
    "arguments",
    [
        {"place": "Fairfax, VA (GMU)", "month": 7},
        {"place": "Fairfax, VA (GMU)", "forecast": True},
        {"place": 123},
        {},
        {"place": "Fairfax, VA (GMU)", "date": 123},
    ],
)
def test_mcp_tool_rejects_unknown_or_invalid_arguments(arguments):
    result = _call(
        "get_global_solar_atlas_annual_pv_power_potential_at_location", arguments
    )
    assert result.is_error is True
    assert result.structured_content["reason"] == "invalid_parameter"
    assert json.loads(result.content[0].text) == result.structured_content


def test_mcp_list_tool_rejects_unknown_filter_and_unknown_tool_is_error():
    assert (
        _call(
            "list_available_solar_and_weather_data_sources_and_locations",
            {"country": "US"},
        ).is_error
        is True
    )
    result = _call("not_a_real_gsa_tool", {})
    assert result.is_error is True
    assert result.structured_content["reason"] == "invalid_parameter"


def test_mcp_tool_returns_data_access_failure(monkeypatch):
    import importlib

    server_module = importlib.import_module("src.mcp.server")

    def fail_to_read(_place):
        raise OSError("simulated read failure")

    monkeypatch.setattr(server_module, "get_pilot_pvout_record", fail_to_read)
    result = asyncio.run(
        server_module.server.call_tool(
            "get_global_solar_atlas_annual_pv_power_potential_at_location",
            {"place": "Fairfax, VA (GMU)"},
        )
    )
    content = result.structured_content
    assert result.is_error is True
    assert content["status"] == "error"
    assert content["reason"] == "data_access_failure"


def test_mcp_tool_reports_missing_records_source_as_data_access_failure(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("GSA_RECORDS_PATH", str(tmp_path / "absent.json"))
    result = _call(
        "get_global_solar_atlas_annual_pv_power_potential_at_location",
        {"place": "Fairfax, VA (GMU)"},
    )
    assert result.is_error is True
    assert result.structured_content["reason"] == "data_access_failure"
    result = _call("get_global_solar_atlas_annual_pv_power_potential_area_mean", {})
    assert result.is_error is True
    assert result.structured_content["reason"] == "data_access_failure"


@pytest.mark.parametrize(
    "arguments",
    [
        {"source": "unknown"},
        {"country": "US"},
    ],
)
def test_source_discovery_rejects_invalid_arguments(arguments):
    """The combined discovery tool enforces its source-filter schema."""
    result = _call(
        "list_available_solar_and_weather_data_sources_and_locations",
        arguments,
    )

    assert result.is_error is True
    assert result.structured_content["status"] == "error"
    assert result.structured_content["reason"] == "invalid_parameter"


def test_place_schema_advertises_canonical_geographies():
    """The location tool advertises the prepared canonical place names."""
    tools = {tool.name: tool for tool in asyncio.run(server.list_tools())}
    tool = tools["get_global_solar_atlas_annual_pv_power_potential_at_location"]
    places = tool.input_schema["properties"]["place"]["enum"]

    assert len(places) == 26
    assert "Fairfax, VA (GMU)" in places
    assert "Reykjavik, Iceland" in places
    assert "Reykjavik" not in places


@pytest.mark.parametrize(
    "place",
    [
        "Reykjavik",
        "Reykjavick",
        "Unknown Place",
    ],
)
def test_place_schema_rejects_noncanonical_names(place):
    """Shortened, misspelled and unknown names fail explicitly."""
    result = _call(
        "get_global_solar_atlas_annual_pv_power_potential_at_location",
        {"place": place},
    )

    assert result.is_error is True
    assert result.structured_content["status"] == "error"
    assert result.structured_content["reason"] == "invalid_parameter"


def test_canonical_reykjavik_preserves_source_nodata():
    """Canonical matching reaches the real unavailable Reykjavik record."""
    result = _call(
        "get_global_solar_atlas_annual_pv_power_potential_at_location",
        {"place": "Reykjavik, Iceland"},
    )

    content = result.structured_content
    assert result.is_error is False
    assert content["status"] == "unavailable"
    assert content["value"] is None
    assert content["reason"] == "masked_in_bounds"


def test_place_schema_refreshes_from_updated_prepared_locations(monkeypatch):
    """Tool discovery reflects prepared-location updates dynamically."""
    import importlib

    server_module = importlib.import_module("src.mcp.server")
    updated_places = ["Existing Place", "Newly Added Place"]

    monkeypatch.setattr(
        server_module,
        "list_pilot_places",
        lambda: updated_places,
    )

    tools = {tool.name: tool for tool in asyncio.run(server_module.server.list_tools())}
    tool = tools["get_global_solar_atlas_annual_pv_power_potential_at_location"]

    assert tool.input_schema["properties"]["place"]["enum"] == updated_places
