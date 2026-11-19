"""Opt-in model-facing variants (draft card, partner meeting 10 November 2026).

src/mcp/model_facing.py: shorter descriptions and schemas, the fixed
qualifications stated in the tool description instead of every result, and
compact results. The tests run the real server in process against the
validated GSA snapshot and a temporary NASA POWER store, and once over stdio.
"""

import asyncio
import json
import sys
from datetime import date

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

import src.mcp.server as server_module
from src.mcp import model_facing
from src.mcp import tool_descriptions as describe
from src.mcp.nasa_power_index import RESULT_CACHE_ENV
from tests.mcp.test_tool_descriptions import (
    AREA_MEAN,
    AT_LOCATION,
    COMPARE,
    DISCOVERY,
    NASA_DAILY,
    PERIODS,
    PLACE_PARAMETERS,
    REQUIRED_TERMS,
    ROOT,
    SEASONAL,
)
from tests.unit.test_nasa_power_analysis import PLACE, build_store

SHORT = {model_facing.DESCRIPTIONS_ENV: model_facing.SHORT_V1}
MOVED = {model_facing.QUALIFICATIONS_ENV: model_facing.IN_DESCRIPTION}
COMPACT = {model_facing.RESULT_FORMAT_ENV: model_facing.COMPACT_V1}
COMPACT_EXPERIMENT = {model_facing.RESULT_FORMAT_ENV: model_facing.COMPACT_V2}
ALL = {**SHORT, **MOVED, **COMPACT}
VARIANTS = {
    "frozen": {},
    "short": SHORT,
    "moved": MOVED,
    "compact": COMPACT,
    "all": ALL,
}

DAILY_ARGS = {
    "place": PLACE,
    "parameters": ["solar_irradiance_all_sky", "air_temperature_mean"],
    "start_date": "2024-07-01",
    "end_date": "2024-07-05",
}
SEASONAL_ARGS = {
    "place": PLACE,
    "parameter": "solar_irradiance_all_sky",
    "start_year": 2015,
    "end_year": 2024,
}
PERIOD_ARGS = {
    "place": PLACE,
    "parameter": "solar_irradiance_all_sky",
    "period_1_start_year": 2015,
    "period_1_end_year": 2019,
    "period_2_start_year": 2020,
    "period_2_end_year": 2024,
}
# One successful call per tool that returns fixed qualification sentences.
SUCCESSFUL = {
    AT_LOCATION: {"place": "Fairfax, VA (GMU)"},
    AREA_MEAN: {},
    NASA_DAILY: DAILY_ARGS,
    COMPARE: {"places": ["Madrid, Spain", "Nairobi, Kenya"]},
    SEASONAL: SEASONAL_ARGS,
    PERIODS: PERIOD_ARGS,
}


@pytest.fixture(scope="module")
def nasa_store(tmp_path_factory):
    """One temporary NASA POWER store for the whole module (it is 7 MB)."""
    return build_store(
        tmp_path_factory.mktemp("nasa_power"), provisional_from=date(2024, 7, 4)
    )


@pytest.fixture
def server(nasa_store, monkeypatch):
    """call(env, tool, arguments) and tools(env) on the in-process server."""
    monkeypatch.setenv("NASA_POWER_STORE", str(nasa_store))

    def use(env):
        for name in model_facing.ENVIRONMENT:
            monkeypatch.delenv(name, raising=False)
        for name, value in env.items():
            monkeypatch.setenv(name, value)

    def call(env, name, arguments):
        use(env)
        return asyncio.run(server_module.server.call_tool(name, arguments))

    def tools(env):
        use(env)
        return {t.name: t for t in asyncio.run(server_module.server.list_tools())}

    return SimpleServer(call, tools)


class SimpleServer:
    def __init__(self, call, tools):
        self.call = call
        self.tools = tools

    def content(self, env, name, arguments):
        result = self.call(env, name, arguments)
        assert result.is_error is False, result.structured_content
        assert json.loads(result.content[0].text) == result.structured_content
        return result.structured_content


def leaves(value, path=()):
    """Every (path, scalar) of a JSON value."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield from leaves(item, path + (key,))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from leaves(item, path + (index,))
    else:
        yield path, value


def keys_of(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from keys_of(item)
    elif isinstance(value, list):
        for item in value:
            yield from keys_of(item)


# --------------------------------------------------------------------------- #
# Settings and the frozen default
# --------------------------------------------------------------------------- #


def test_settings_default_to_frozen_and_reject_unknown_values():
    assert model_facing.settings({}) == model_facing.Settings()
    assert model_facing.settings({}).frozen
    assert model_facing.settings({name: "  " for name in ALL}).frozen
    chosen = model_facing.settings(ALL)
    assert chosen.as_config() == ALL and not chosen.frozen
    for name in model_facing.ENVIRONMENT:
        with pytest.raises(ValueError, match=name):
            model_facing.settings({name: "shorter"})


def test_frozen_default_is_unchanged(server):
    tools = server.tools({})
    assert {name: t.description for name, t in tools.items()} == describe.FROZEN
    for name, keys in describe.PARAMETER_KEYS.items():
        properties = tools[name].input_schema["properties"]
        assert set(properties) == set(keys), name
        for prop, key in keys.items():
            assert properties[prop]["description"] == describe.PARAMETERS[key]
            assert "title" in properties[prop]
    payload = {"status": "available", "value": 1.0, "limitations": ["x"], "n": None}
    assert model_facing.present_result(payload, model_facing.Settings()) is payload
    frozen = server.content({}, AT_LOCATION, SUCCESSFUL[AT_LOCATION])
    assert frozen["retrieved_at"] is None and len(frozen["limitations"]) == 3


def test_an_unknown_setting_stops_the_server_instead_of_being_ignored(server):
    with pytest.raises(ValueError):
        server.tools({model_facing.RESULT_FORMAT_ENV: "compact-v9"})


# --------------------------------------------------------------------------- #
# Invariant qualifications: from the result to the description
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("name", sorted(SUCCESSFUL))
def test_every_fixed_result_qualification_is_stated_in_the_description(server, name):
    coverage = describe.QUALIFICATION_COVERAGE[name]
    sentences = server.content({}, name, SUCCESSFUL[name])["limitations"]
    # The table lists exactly the sentences the frozen result carries.
    assert len(sentences) == len(coverage), sentences
    for sentence, (start, _) in zip(sentences, coverage):
        assert sentence.startswith(start), sentence

    moved = server.content(MOVED, name, SUCCESSFUL[name])
    assert "limitations" not in moved
    for env in (MOVED, {**MOVED, **SHORT}, ALL):
        text = server.tools(env)[name].description
        assert (describe.QUALIFICATIONS_LEAD in text) == (
            name in describe.QUALIFICATIONS
        )
        assert "limitations list" not in text and "limitations)" not in text
        for start, words in coverage:
            for word in words:
                assert word.lower() in text.lower(), (name, start, word)


def test_descriptions_without_the_move_do_not_claim_it(server):
    for env in ({}, SHORT, COMPACT):
        for name, tool in server.tools(env).items():
            assert describe.QUALIFICATIONS_LEAD not in tool.description, name
    assert "limitations list" in server.tools(SHORT)[AT_LOCATION].description


def test_gsa_annual_compact_v2_is_versioned_and_keeps_unavailable_answer(server):
    frozen = server.content({}, AT_LOCATION, {"place": "Reykjavik, Iceland"})
    compact = server.content(
        COMPACT_EXPERIMENT, AT_LOCATION, {"place": "Reykjavik, Iceland"}
    )
    assert "format_version" not in frozen
    assert compact["format_version"] == (
        model_facing.GSA_ANNUAL_COMPACT_V2_FORMAT_VERSION
    )
    for key in ("status", "reason", "value", "unit"):
        assert compact[key] == frozen[key]
    assert compact["status"] == "unavailable" and compact["value"] is None


def test_experimental_point_limitations_keep_all_fixed_qualifications(server):
    result = server.content(COMPACT_EXPERIMENT, AT_LOCATION, SUCCESSFUL[AT_LOCATION])
    sentences = result["limitations"]
    assert len(sentences) == 3
    assert "~1 km grid cell" in sentences[0]
    assert "roof or site" in sentences[0]
    assert "grid connection" in sentences[1]
    assert "where to install" in sentences[1]
    assert "Long-term average" in sentences[2]
    assert "not a forecast" in sentences[2]


def test_moving_the_qualifications_changes_nothing_else_in_a_result(server):
    for name, arguments in SUCCESSFUL.items():
        frozen = server.content({}, name, arguments)
        moved = server.content(MOVED, name, arguments)
        assert {**moved, "limitations": frozen["limitations"]} == frozen, name


def test_result_specific_caveats_stay_in_the_result(server):
    for env in (MOVED, ALL):
        nodata = server.content(env, AT_LOCATION, {"place": "Reykjavik, Iceland"})
        assert nodata["status"] == "unavailable" and nodata["value"] is None
        assert nodata["reason"] == "masked_in_bounds"
        area = server.content(env, AREA_MEAN, {})
        assert area["completeness"] == "partial" and area["n_missing"] > 0
        dated = {"place": "Fairfax, VA (GMU)", "date": "2024-06-01"}
        unsupported = server.content(env, AT_LOCATION, dated)
        assert unsupported == server.content({}, AT_LOCATION, dated)
        assert unsupported["value"] is None and unsupported["message"]
        seasonal = server.content(env, SEASONAL, SEASONAL_ARGS)
        assert "not observations of any single year" in seasonal["explanation"]
    daily = server.content(MOVED, NASA_DAILY, DAILY_ARGS)
    rows = daily["series"]["parameter_series"][0]["values"]
    assert [row[4] for row in rows] == [False, False, False, True, True]


@pytest.mark.parametrize("env", [SHORT, MOVED, COMPACT, ALL], ids=str)
def test_errors_are_the_same_under_every_variant(server, env):
    for name, arguments in (
        (AT_LOCATION, {"place": "Fairfax"}),
        (AT_LOCATION, {"place": "Fairfax, VA (GMU)", "extra": 1}),
        (NASA_DAILY, {**DAILY_ARGS, "end_date": "2024-09-30"}),
        (COMPARE, {"places": ["Madrid, Spain"]}),
        (PERIODS, {**PERIOD_ARGS, "period_2_start_year": 2018}),
    ):
        frozen = server.call({}, name, arguments)
        variant = server.call(env, name, arguments)
        assert frozen.is_error and variant.is_error, name
        assert variant.structured_content["reason"] == "invalid_parameter"
        if "Arguments must match" not in frozen.structured_content["message"]:
            assert variant.structured_content == frozen.structured_content


# --------------------------------------------------------------------------- #
# Compact results
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("name", sorted(SUCCESSFUL) + [DISCOVERY])
def test_compact_result_has_no_empty_field_or_fixed_note(server, name):
    arguments = SUCCESSFUL.get(name, {})
    frozen = server.content({}, name, arguments)
    compact = server.content(COMPACT, name, arguments)

    def check(value, key=None):
        if isinstance(value, dict):
            assert value, key
            for inner, item in value.items():
                check(item, inner)
        elif isinstance(value, list):
            assert value, key
            for item in value:
                if isinstance(item, dict):
                    check(item, key)
        else:
            assert value is not None or key == "value", key
            assert value != "", key

    check(compact)
    dropped = {
        "shared_null_fields",
        "derived_fields",
        "reconstruct",
        "rounding",
        "source_details",
        "source_details_tool",
        "schema_version",
        "source_unit",
    }
    assert not dropped & set(keys_of(compact)), name
    assert len(json.dumps(compact)) <= len(json.dumps(frozen)), name
    # Without the move the fixed qualifications are still in the result.
    if name in SUCCESSFUL:
        assert compact["limitations"] == frozen["limitations"]


@pytest.mark.parametrize("name", [AT_LOCATION, AREA_MEAN, COMPARE, SEASONAL, PERIODS])
def test_compact_result_keeps_every_value_of_the_frozen_result(server, name):
    frozen = server.content({}, name, SUCCESSFUL[name])
    compact = server.content(COMPACT, name, SUCCESSFUL[name])
    original = dict(leaves(frozen))
    for path, value in leaves(compact):
        assert original[path] == value, path
    removed = {
        path: value
        for path, value in original.items()
        if path not in dict(leaves(compact))
    }
    fixed = model_facing._FIXED_NOTES | model_facing._REPEATED_PROVENANCE
    for path, value in removed.items():
        assert value is None or fixed & set(path), path
    kept = {path[-1] for path in original if not fixed & set(path)}
    for key in ("status", "value", "unit", "dataset_version", "explanation"):
        if key in kept:
            assert key in set(keys_of(compact)), key


@pytest.mark.parametrize(
    "compact_settings",
    [COMPACT, COMPACT_EXPERIMENT],
    ids=["compact-v1", "compact-v2"],
)
def test_compact_daily_rows_rebuild_to_the_frozen_rows(server, compact_settings):
    frozen_payload = server.content({}, NASA_DAILY, DAILY_ARGS)
    frozen = frozen_payload["series"]
    compact_payload = server.content(compact_settings, NASA_DAILY, DAILY_ARGS)
    compact = compact_payload["series"]
    assert compact_payload["limitations"] == frozen_payload["limitations"]
    if compact_settings == COMPACT_EXPERIMENT:
        assert compact_payload["format_version"] == (
            model_facing.DAILY_COMPACT_V2_FORMAT_VERSION
        )
    else:
        assert "format_version" not in compact_payload
    assert compact["source_product"] == (
        frozen["parameter_series"][0]["source_product"]
    )
    for before, after in zip(frozen["parameter_series"], compact["parameter_series"]):
        assert after["value_fields"][:2] == ["date", "value"]
        constant = after.get("constant_fields", {})
        # provisional changes on 4 July in this store, so it stays in the rows.
        assert "provisional" in after["value_fields"]
        assert constant["status"] == "available"
        rebuilt = [
            [
                (
                    row[after["value_fields"].index(field)]
                    if field in after["value_fields"]
                    else constant.get(field)
                )
                for field in before["value_fields"]
            ]
            for row in after["values"]
        ]
        assert rebuilt == before["values"]
        assert (after["parameter"], after["layer"], after["unit"]) == (
            before["parameter"],
            before["layer"],
            before["unit"],
        )
    for key in ("place", "start_date", "end_date", "dataset_version"):
        assert compact[key] == frozen[key]
    assert compact["metadata"]["query_lat"] == frozen["metadata"]["query_lat"]


def test_compaction_does_not_change_a_cached_result(server, monkeypatch):
    monkeypatch.setenv(RESULT_CACHE_ENV, "8")
    before = server.content({}, NASA_DAILY, DAILY_ARGS)
    assert server.content(ALL, NASA_DAILY, DAILY_ARGS) != before
    assert server.content({}, NASA_DAILY, DAILY_ARGS) == before


def test_compact_descriptions_say_how_to_read_the_result(server):
    tools = server.tools(COMPACT)
    assert "constant_fields" in tools[NASA_DAILY].description
    for name in (COMPARE, SEASONAL, PERIODS):
        assert "decimals" in tools[name].description, name
    # A tool whose results need no reading note keeps its description.
    for name in (AT_LOCATION, AREA_MEAN, DISCOVERY):
        assert tools[name].description == describe.FROZEN[name], name


# --------------------------------------------------------------------------- #
# Short descriptions and schemas
# --------------------------------------------------------------------------- #


def test_short_descriptions_are_shorter_and_keep_the_required_content(server):
    frozen, short = server.tools({}), server.tools(SHORT)
    assert set(short) == set(frozen) == set(describe.SHORT)
    for name, tool in short.items():
        assert len(tool.description) < len(frozen[name].description), name
        for term in REQUIRED_TERMS[name]:
            if term == "0.05" or term == "insufficient_data":
                assert term in tool.description, (name, term)
            else:
                assert term.lower() in tool.description.lower(), (name, term)
    for name in (AT_LOCATION, AREA_MEAN, COMPARE):
        assert "Cannot answer:" in short[name].description, name
    for name in (AT_LOCATION, AREA_MEAN, NASA_DAILY, COMPARE, SEASONAL, PERIODS):
        assert "invalid_parameter" in short[name].description, name
    for term in ("roof", "install", "forecast", "x N x 365", SEASONAL):
        assert term in short[AT_LOCATION].description, term
    assert "without calling a tool" in short[DISCOVERY].description


def test_short_schemas_drop_titles_and_keep_every_constraint(server):
    frozen, short = server.tools({}), server.tools(SHORT)

    def constraints(value):
        if isinstance(value, dict):
            return {
                key: constraints(item)
                for key, item in value.items()
                if key not in ("title", "description")
            }
        if isinstance(value, list):
            return [constraints(item) for item in value]
        return value

    for name, tool in short.items():
        schema = tool.input_schema
        assert "title" not in set(keys_of(schema)), name
        assert "title" not in frozen[name].input_schema["properties"], name
        assert constraints(schema) == constraints(frozen[name].input_schema), name
        assert schema["additionalProperties"] is False
        for prop, definition in schema["properties"].items():
            before = frozen[name].input_schema["properties"][prop]["description"]
            assert definition["description"], (name, prop)
            assert len(definition["description"]) <= len(before), (name, prop)
    for name, parameter in PLACE_PARAMETERS:
        text = short[name].input_schema["properties"][parameter]["description"]
        assert "exact label" in text.lower() and DISCOVERY in text, name


def test_short_schema_still_rejects_what_the_frozen_schema_rejects(server):
    unknown = server.call(SHORT, AT_LOCATION, {"place": "Fairfax"})
    assert unknown.is_error
    extra = server.call(SHORT, AREA_MEAN, {"area": "Virginia bounding box"})
    assert extra.is_error
    assert "Unknown arguments are not ignored" in extra.structured_content["message"]
    assert server.content(SHORT, AT_LOCATION, SUCCESSFUL[AT_LOCATION]) == (
        server.content({}, AT_LOCATION, SUCCESSFUL[AT_LOCATION])
    )


# --------------------------------------------------------------------------- #
# Over stdio, as the runner starts the server
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("env", [SHORT, MOVED, COMPACT, ALL], ids=str)
def test_each_switch_on_changes_what_the_model_sees_and_off_restores_it(server, env):
    """Each setting, set in the environment, has an effect; unset, it has none."""

    def seen(chosen):
        tools = server.tools(chosen)
        listed = {n: (t.description, t.input_schema) for n, t in tools.items()}
        result = server.content(chosen, AT_LOCATION, SUCCESSFUL[AT_LOCATION])
        return listed, sorted(result)

    frozen = seen({})
    assert seen(env) != frozen
    assert seen({name: "" for name in env}) == frozen
    assert seen({}) == frozen


def test_settings_reach_a_real_stdio_server():
    from mcp.client.stdio import get_default_environment

    async def run(env):
        async with asyncio.timeout(30):
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "src.mcp.server"],
                cwd=str(ROOT),
                env={**get_default_environment(), **env},
            )
            async with Client(params, read_timeout_seconds=10) as client:
                tools = {t.name: t for t in (await client.list_tools()).tools}
                result = await client.call_tool(
                    AT_LOCATION, {"place": "Fairfax, VA (GMU)"}
                )
                return tools, result.structured_content

    tools, frozen = asyncio.run(run({}))
    assert tools[AT_LOCATION].description == describe.FROZEN[AT_LOCATION]
    assert "limitations" in frozen and "retrieved_at" in frozen

    tools, variant = asyncio.run(run(ALL))
    chosen = model_facing.settings(ALL)
    for name, tool in tools.items():
        assert tool.description == model_facing.tool_description(name, chosen)
    assert "limitations" not in variant and "retrieved_at" not in variant
    assert round(variant["value"], 2) == 4.01 and variant["unit"] == "kWh/kWp/day"
