"""Tests for the initial real-data GSA MCP implementation."""

import asyncio

import pytest

from src.mcp.gsa_pilot_data import (
    get_pilot_pvout_record,
    list_pilot_places,
)
from src.mcp.server import server


def test_prepared_places_include_valid_and_nodata_cases():
    """The committed pilot artifact exposes both test locations."""
    places = list_pilot_places()

    assert "Fairfax, VA (GMU)" in places
    assert "Reykjavik, Iceland" in places


def test_valid_fairfax_record_has_value_and_required_metadata():
    """A valid real-data row becomes an available ADR-0002 record."""
    record = get_pilot_pvout_record("Fairfax, VA (GMU)")

    assert record["status"] == "available"
    assert record["value"] == pytest.approx(4.010000228881836)
    assert record["unit"] == "kWh/kWp/day"
    assert record["source_id"] == "gsa"
    assert record["source_version"] == "v2.2.68"
    assert record["resolution_arcsec"] == 30.0
    assert record["temporal_interpretation"] == "long_term_climatology"


def test_reykjavik_nodata_is_null_and_not_fabricated():
    """A masked source cell remains explicitly unavailable."""
    record = get_pilot_pvout_record("Reykjavik, Iceland")

    assert record["status"] == "unavailable"
    assert record["value"] is None
    assert record["reason"] == "masked_in_bounds"


def test_unknown_place_is_not_silently_substituted():
    """A location outside the pilot artifact raises an explicit error."""
    with pytest.raises(ValueError, match="not in the prepared pilot artifact"):
        get_pilot_pvout_record("Not a prepared place")


def test_mcp_server_registers_initial_gsa_tools():
    """The MCP server advertises both initial tools."""
    tools = asyncio.run(server.list_tools())
    names = {tool.name for tool in tools}

    assert names == {
        "get_gsa_pilot_pvout",
        "list_gsa_pilot_places",
    }


def test_mcp_tool_returns_structured_real_data():
    """The registered MCP tool returns the real Fairfax record."""
    result = asyncio.run(
        server.call_tool(
            "get_gsa_pilot_pvout",
            {"place": "Fairfax, VA (GMU)"},
        )
    )

    content = result.structured_content
    assert result.is_error is False
    assert content["status"] == "available"
    assert content["value"] == pytest.approx(4.010000228881836)
