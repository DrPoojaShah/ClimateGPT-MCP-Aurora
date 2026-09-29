"""Real stdio integration; expected values come from the independent raw probe.

No mocks replace the server or SDK. The fault fixture only redirects its manifest
and CSV paths inside a disposable child; the checked-in artifact is never changed.
"""

import asyncio
import copy
import json
import re
import sys
from pathlib import Path

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from src.schema.output_record import FIELDS, validate_record

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = json.loads((ROOT / "docs/validation/01A-78/reference.json").read_text())[
    "references"
]
FAIRFAX = "Fairfax, VA (GMU)"
TOOLS = {"get_gsa_pilot_pvout", "list_gsa_pilot_places"}


def exchange(requests=(), *, fault=None):
    """Bound initialization + all calls + cleanup, with per-request deadlines."""

    async def run():
        async with asyncio.timeout(20):
            args = ["-m", "src.mcp.server"]
            if fault:
                args = [str(ROOT / "tests/fixtures/mcp/gsa_fault_server.py"), fault]
            params = StdioServerParameters(
                command=sys.executable, args=args, cwd=str(ROOT)
            )
            async with Client(params, read_timeout_seconds=5) as client:
                discovery = await client.list_tools()
                results = [
                    await client.call_tool(name, arguments)
                    for name, arguments in requests
                ]
                return discovery, results

    return asyncio.run(run())


def assert_record(record, reference):
    """Independent measurements plus explicit ADR-0002 serialization mapping."""
    assert set(record) == set(FIELDS)
    assert validate_record(record) == []
    assert record["status"] == reference["status"]
    assert record["reason"] == reference["reason"]
    if reference["value"] is None:
        assert record["value"] is None
    else:
        assert type(record["value"]) in (int, float)
        assert record["value"] == pytest.approx(reference["value"], rel=0, abs=1e-6)
    for field in ("query_lat", "query_lon", "cell_lat", "cell_lon"):
        assert record[field] == pytest.approx(reference[field], rel=0, abs=1e-9)
    slug = re.sub(r"[^a-z0-9]+", "-", reference["place"].lower()).strip("-")
    expected = {
        "schema_version": "0.1.0",
        "record_id": f"gsa:PVOUT:{slug}:annual",
        "record_kind": "point_value",
        # Reference uses the extraction vocabulary; ADR-0002 uses these aliases.
        "source_id": "gsa",
        "source_version": reference["source_version"].split()[0],
        "source_product": (
            "World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip"
        ),
        "dataset_version": "gsa-v2.2.68-2026-05-06",
        "layer": "PVOUT",
        "variable_name": "PV power potential, long-term yearly average",
        "unit": reference["unit"],
        "source_unit": reference["unit"],
        "geometry_type": "point",
        "data_basis": "cell_at_point",
        "resolution_arcsec": reference["resolution_arcsec"][0],
        "temporal_interpretation": reference["temporal_interpretation"],
        "temporal_resolution": "long_term",
        "provisional": False,
    }
    assert reference["resolution_arcsec"] == [30.0, 30.0]
    for field, value in expected.items():
        assert record[field] == value, field
    assert record["period_description"] == (
        "All values are long-term averages; there is no time series and no update "
        "schedule. The provider republishes the whole set when the model changes "
        "(current release v2.2.68, files dated 2026-05-06; ELE dated 2025-05-05). "
        "Re-pull only when the download manifest shows newer file dates."
    )
    populated = set(expected) | {
        "value",
        "status",
        "reason",
        "query_lat",
        "query_lon",
        "cell_lat",
        "cell_lon",
        "period_description",
    }
    for field in set(FIELDS) - populated:
        assert record[field] is None, field


def error_text(result, reason="invalid_parameter"):
    assert result.is_error is True
    assert result.structured_content["status"] == "error"
    assert result.structured_content["value"] is None
    assert result.structured_content["reason"] == reason
    assert json.loads(result.content[0].text) == result.structured_content
    return "\n".join(item.text for item in result.content if item.type == "text")


def test_discovery_and_all_26_independent_reference_points():
    assert len(REFERENCE) == 26
    assert len({r["place"] for r in REFERENCE}) == 26
    discovery, results = exchange(
        [("list_gsa_pilot_places", {})]
        + [("get_gsa_pilot_pvout", {"place": r["place"]}) for r in REFERENCE]
    )
    assert {tool.name for tool in discovery.tools} == TOOLS
    listing = results.pop(0)
    assert not listing.is_error
    places = listing.structured_content["result"]
    assert len(places) == 26
    assert set(places) == {r["place"] for r in REFERENCE}
    for reference, result in zip(REFERENCE, results, strict=True):
        assert not result.is_error, reference["place"]
        assert_record(result.structured_content, reference)
        # Text and structured payload must convey the same data to either client.
        assert json.loads(result.content[0].text) == result.structured_content


def test_names_are_case_insensitive_and_trimmed():
    _, results = exchange([("get_gsa_pilot_pvout", {"place": "  FAIRFAX, va (gmu)  "})])
    assert not results[0].is_error
    reference = next(r for r in REFERENCE if r["place"] == FAIRFAX)
    assert_record(results[0].structured_content, reference)


def test_schema_forbids_unsupported_arguments():
    discovery, _ = exchange()
    for tool in discovery.tools:
        assert tool.input_schema["additionalProperties"] is False
    get = next(t for t in discovery.tools if t.name == "get_gsa_pilot_pvout")
    assert get.input_schema["required"] == ["place"]
    assert get.input_schema["properties"]["place"]["type"] == "string"


@pytest.mark.parametrize(
    "arguments",
    [
        {"place": FAIRFAX, "month": 1},
        {"place": FAIRFAX, "forecast": True},
        {"place": FAIRFAX, "lat": 38.83, "lon": -77.30},
        {},
        {"place": None},
        {"place": 123},
        {"place": True},
        {"place": []},
        {"place": {}},
    ],
)
def test_unsupported_or_invalid_arguments_are_errors(arguments):
    _, results = exchange([("get_gsa_pilot_pvout", arguments)])
    assert error_text(results[0])


def test_list_does_not_ignore_filters():
    _, results = exchange([("list_gsa_pilot_places", {"country": "US"})])
    assert error_text(results[0])


@pytest.mark.parametrize("place", ["Atlantis", "", "Fairfax"])
def test_invalid_place_is_distinguishable_from_data_failure(place):
    _, results = exchange([("get_gsa_pilot_pvout", {"place": place})])
    text = error_text(results[0])
    assert "invalid_parameter" in text
    assert "data_access_failure" not in text


@pytest.mark.parametrize("fault", ["missing", "malformed", "shape", "metadata"])
def test_manifest_failure_is_explicit_and_sanitized(fault):
    _, results = exchange([("get_gsa_pilot_pvout", {"place": FAIRFAX})], fault=fault)
    text = error_text(results[0], "data_access_failure")
    assert "data_access_failure" in text
    assert "invalid_parameter" not in text
    assert str(ROOT) not in text
    assert "Traceback" not in text


def test_unknown_tool_is_error():
    _, results = exchange([("not_a_real_gsa_tool", {})])
    assert error_text(results[0])


def test_reference_assertions_reject_wrong_values_metadata_and_imputed_nodata():
    """Negative controls demonstrate the comparator fails on plausible corruption."""
    references = [
        next(r for r in REFERENCE if r["place"] == FAIRFAX),
        next(r for r in REFERENCE if r["place"] == "Reykjavik, Iceland"),
    ]
    _, results = exchange(
        [("get_gsa_pilot_pvout", {"place": r["place"]}) for r in references]
    )
    for field, value in [
        ("value", 0.0),
        ("unit", "kWh/m2/day"),
        ("source_version", "wrong"),
        ("resolution_arcsec", 9.0),
        ("query_lat", 0.0),
        ("temporal_resolution", "daily"),
        ("source_product", "wrong"),
    ]:
        corrupted = copy.deepcopy(results[0].structured_content)
        corrupted[field] = value
        with pytest.raises(AssertionError):
            assert_record(corrupted, references[0])
    imputed = copy.deepcopy(results[1].structured_content)
    imputed.update(value=0.0, status="available", reason=None)
    with pytest.raises(AssertionError):
        assert_record(imputed, references[1])


@pytest.mark.parametrize(
    "fault",
    [
        "csv-missing",
        "csv-empty",
        "csv-header",
        "csv-truncated",
        "csv-quoting",
        "csv-status",
        "csv-nonfinite",
        "csv-masked-value",
        "csv-coordinate",
        "csv-duplicate",
        "csv-unit",
    ],
)
def test_corrupt_csv_is_a_data_failure_for_both_tools(fault):
    _, results = exchange(
        [
            ("get_gsa_pilot_pvout", {"place": FAIRFAX}),
            ("list_gsa_pilot_places", {}),
            ("get_gsa_pilot_pvout", {"place": "Atlantis"}),
        ],
        fault=fault,
    )
    for result in results:
        text = error_text(result, "data_access_failure")
        assert str(ROOT) not in text
        assert "private-source" not in text
        assert "Traceback" not in text


def test_valid_call_after_error_in_same_session():
    _, results = exchange(
        [
            ("get_gsa_pilot_pvout", {"place": FAIRFAX, "date": "2026-09-29"}),
            ("get_gsa_pilot_pvout", {"place": FAIRFAX}),
        ]
    )
    assert_temporal_unsupported(results[0])
    assert_record(
        results[1].structured_content,
        next(r for r in REFERENCE if r["place"] == FAIRFAX),
    )


def assert_temporal_unsupported(result):
    assert result.is_error is False
    payload = result.structured_content
    assert payload["status"] == "unsupported"
    assert payload["reason"] == "temporal_not_available"
    assert payload["value"] is None
    assert json.loads(result.content[0].text) == payload


@pytest.mark.parametrize(
    "temporal",
    [
        {"date": "2026-09-29"},
        {"temporal_resolution": "daily"},
        {"date": "2026-09-29", "temporal_resolution": "daily"},
    ],
)
def test_valid_unsupported_temporal_is_not_a_tool_error(temporal):
    _, results = exchange([("get_gsa_pilot_pvout", {"place": FAIRFAX, **temporal})])
    assert_temporal_unsupported(results[0])


@pytest.mark.parametrize(
    "extra",
    [
        {"date": 123},
        {"temporal_resolution": None},
        {"date": "2026-09-29", "forecast": True},
    ],
)
def test_invalid_temporal_arguments_remain_errors(extra):
    _, results = exchange([("get_gsa_pilot_pvout", {"place": FAIRFAX, **extra})])
    error_text(results[0])
