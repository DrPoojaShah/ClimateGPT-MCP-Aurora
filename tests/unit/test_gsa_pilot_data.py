"""Tests for the initial real-data GSA MCP implementation."""

import asyncio
import csv
from pathlib import Path

import pytest

from src.mcp.gsa_pilot_data import (
    get_pilot_pvout_record,
    list_pilot_places,
)
from src.mcp.server import server
from src.mcp import gsa_pilot_data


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


@pytest.mark.parametrize("source_status", ["outside_bounds", "unexpected", ""])
def test_unrecognized_source_status_is_a_data_error(tmp_path, source_status):
    row = gsa_pilot_data.load_pilot_rows()[0]
    row["status"] = source_status
    path = tmp_path / "bad.csv"
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=row)
        writer.writeheader()
        writer.writerow(row)
    with pytest.raises(ValueError, match="Unrecognized pilot source status"):
        get_pilot_pvout_record(row["place"], path)


def test_invalid_request_and_broken_manifest_have_distinct_safe_reasons(monkeypatch):
    bad_request = asyncio.run(server.call_tool("get_gsa_pilot_pvout", {"place": "?"}))
    assert bad_request.is_error
    assert bad_request.structured_content["reason"] == "invalid_parameter"

    monkeypatch.setattr(
        gsa_pilot_data,
        "_MANIFEST_PATH",
        Path("/private/missing-manifest"),
    )
    bad_data = asyncio.run(
        server.call_tool("get_gsa_pilot_pvout", {"place": "Fairfax, VA (GMU)"})
    )
    assert bad_data.is_error
    assert bad_data.structured_content["reason"] == "data_access_failure"
    assert "/private" not in bad_data.model_dump_json()


@pytest.mark.parametrize("arguments", [None, 1, True, "Fairfax", []])
def test_scalar_arguments_are_rejected_before_sdk_coercion(arguments):
    result = asyncio.run(server.call_tool("get_gsa_pilot_pvout", arguments))
    assert result.is_error
    assert result.structured_content["reason"] == "invalid_parameter"


def test_valid_zero_is_preserved(tmp_path):
    row = gsa_pilot_data.load_pilot_rows()[0]
    row["pvout_annual"] = "0"
    path = tmp_path / "zero.csv"
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=row)
        writer.writeheader()
        writer.writerow(row)
    record = get_pilot_pvout_record(row["place"], path)
    assert record["status"] == "available"
    assert record["value"] == 0.0
    assert record["reason"] is None


def test_mcp_tool_rejects_dated_daily_request():
    """A dated daily request is not answered with annual climatology."""
    result = asyncio.run(
        server.call_tool(
            "get_gsa_pilot_pvout",
            {
                "place": "Fairfax, VA (GMU)",
                "date": "2026-09-29",
                "temporal_resolution": "daily",
            },
        )
    )

    content = result.structured_content
    assert result.is_error is False
    assert content["status"] == "unsupported"
    assert content["value"] is None
    assert content["reason"] == "temporal_not_available"


def test_mcp_tool_returns_invalid_parameter_for_unknown_place():
    """An unknown pilot place is distinct from a data-access failure."""
    result = asyncio.run(
        server.call_tool(
            "get_gsa_pilot_pvout",
            {"place": "Not a prepared place"},
        )
    )

    content = result.structured_content
    assert result.is_error is True
    assert content["status"] == "error"
    assert content["value"] is None
    assert content["reason"] == "invalid_parameter"


def test_mcp_tool_returns_data_access_failure(monkeypatch):
    """An underlying read failure has its own structured reason."""
    import importlib

    server_module = importlib.import_module("src.mcp.server")

    def fail_to_read(_place):
        raise OSError("simulated read failure")

    monkeypatch.setattr(
        server_module,
        "get_pilot_pvout_record",
        fail_to_read,
    )
    result = asyncio.run(
        server_module.server.call_tool(
            "get_gsa_pilot_pvout",
            {"place": "Fairfax, VA (GMU)"},
        )
    )

    content = result.structured_content
    assert result.is_error is True
    assert content["status"] == "error"
    assert content["value"] is None
    assert content["reason"] == "data_access_failure"


@pytest.mark.parametrize(
    "extra_arguments",
    [
        {"date": "2026-09-29"},
        {"temporal_resolution": "daily"},
    ],
)
def test_mcp_tool_rejects_each_temporal_argument(extra_arguments):
    """Either unsupported temporal argument is rejected independently."""
    arguments = {
        "place": "Fairfax, VA (GMU)",
        **extra_arguments,
    }
    result = asyncio.run(
        server.call_tool(
            "get_gsa_pilot_pvout",
            arguments,
        )
    )

    content = result.structured_content
    assert result.is_error is False
    assert content["status"] == "unsupported"
    assert content["value"] is None
    assert content["reason"] == "temporal_not_available"
