"""TEAM_AURORA_PLACE_CODES through the real server process (stdio).

Each test starts ``python -m src.mcp.server`` as a subprocess with the
setting in its environment and talks to it through the official client, so
the setting is exercised on the path a deployment uses: off (the default)
and on.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

ROOT = Path(__file__).resolve().parents[2]
SETTING = "TEAM_AURORA_PLACE_CODES"
GSA_POINT = "get_global_solar_atlas_annual_pv_power_potential_at_location"
GSA_COMPARE = "compare_global_solar_atlas_pv_power_potential_between_locations"
SOURCES = "list_available_solar_and_weather_data_sources_and_locations"


def exchange(setting, requests=()):
    """Tool list and call results of a server started with ``setting``."""

    env = {k: v for k, v in os.environ.items() if k != SETTING}
    if setting is not None:
        env[SETTING] = setting

    async def run():
        async with asyncio.timeout(30):
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "src.mcp.server"],
                cwd=str(ROOT),
                env=env,
            )
            async with Client(params, read_timeout_seconds=10) as client:
                listed = await client.list_tools()
                results = [
                    await client.call_tool(name, arguments)
                    for name, arguments in requests
                ]
                return listed, results

    return asyncio.run(run())


def schemas(listed):
    return {tool.name: tool.input_schema for tool in listed.tools}


REQUESTS = [
    (GSA_POINT, {"place": "Madrid, Spain"}),
    (GSA_POINT, {"place": "geonames:3117735"}),
    (GSA_POINT, {"place": "Madrid, ES-MD"}),
    (GSA_POINT, {"place": "Washington"}),
    (GSA_POINT, {"place": "Spain"}),
    (GSA_POINT, {"place": "Atlantis"}),
    (GSA_COMPARE, {"places": ["geonames:3117735", "Nairobi"]}),
    (SOURCES, {}),
]


@pytest.mark.parametrize("setting", [None, "off"])
def test_off_the_server_process_accepts_labels_only(setting):
    listed, results = exchange(setting, REQUESTS)
    place = schemas(listed)[GSA_POINT]["properties"]["place"]
    assert len(place["enum"]) == 26 and "Madrid, Spain" in place["enum"]
    label, by_id, by_name, ambiguous, area, unknown, compare, sources = results
    assert label.is_error is False
    assert label.structured_content["value"] is not None
    for refused in (by_id, by_name, ambiguous, area, unknown, compare):
        assert refused.is_error is True
        assert refused.structured_content["reason"] == "invalid_parameter"
        assert "place_error" not in refused.structured_content
    assert sources.is_error is False


def test_on_the_server_process_accepts_ids_and_names_and_refuses_the_rest():
    listed, results = exchange("on", REQUESTS)
    off_listed, off_results = exchange(None, REQUESTS[:1] + REQUESTS[-1:])
    on_schemas, off_schemas = schemas(listed), schemas(off_listed)
    assert "enum" not in on_schemas[GSA_POINT]["properties"]["place"]
    assert "place_id" in on_schemas[GSA_POINT]["properties"]["place"]["description"]
    assert on_schemas[GSA_COMPARE]["properties"]["places"]["items"] == {
        "type": "string"
    }
    assert on_schemas[SOURCES] == off_schemas[SOURCES]
    assert {t.name: t.description for t in listed.tools} == {
        t.name: t.description for t in off_listed.tools
    }

    label, by_id, by_name, ambiguous, area, unknown, compare, sources = results
    # ID, name and label give the same bytes as the label with the setting off.
    expected = json.dumps(off_results[0].structured_content)
    for found in (label, by_id, by_name):
        assert found.is_error is False
        assert json.dumps(found.structured_content) == expected
        assert found.content[0].text == off_results[0].content[0].text
    assert json.dumps(sources.structured_content) == json.dumps(
        off_results[1].structured_content
    )
    assert compare.is_error is False
    assert compare.structured_content["summary"]["places"] == [
        "Madrid, Spain",
        "Nairobi, Kenya",
    ]

    for refused, kind in (
        (ambiguous, "ambiguous"),
        (area, "area_not_a_place"),
        (unknown, "unknown"),
    ):
        assert refused.is_error is True
        content = refused.structured_content
        assert json.loads(refused.content[0].text) == content
        assert (content["status"], content["value"]) == ("error", None)
        assert content["reason"] == "invalid_parameter"
        assert content["place_error"]["kind"] == kind
    matches = ambiguous.structured_content["place_error"]["matches"]
    assert [m.get("place_id") or m["code"] for m in matches[:2]] == [
        "geonames:4140963",
        "US-WA",
    ]
    # Towns of that name elsewhere follow, marked as not prepared.
    assert {m["kind"] for m in matches[2:]} == {"not_prepared"}
    assert area.structured_content["place_error"]["matches"][0]["prepared_places"] == [
        "Madrid, Spain"
    ]
    assert unknown.structured_content["place_error"]["matches"] == []
