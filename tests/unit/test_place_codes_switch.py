"""TEAM_AURORA_PLACE_CODES: off by default, and what the tools do when on.

Off (unset or any value other than "on"): the tool list, schemas,
descriptions and results are byte-identical to ``main``
(``tests/fixtures/mcp/place_codes_outputs_main.json``). On: place arguments
accept a place ID, the label or a common name, and an ambiguous or unknown
name returns a structured error with the matching places and no data.
"""

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.mcp import place_codes
from src.mcp.server import PLACE_CODES_ENV, place_codes_enabled, server

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "data"))
import place_codes_outputs as outputs  # noqa: E402

MAIN = json.loads(
    (ROOT / "tests/fixtures/mcp/place_codes_outputs_main.json").read_text(
        encoding="utf-8"
    )
)
ROWS = place_codes.read_place_codes()
GSA_POINT = outputs.GSA_POINT
GSA_COMPARE = outputs.GSA_COMPARE
NASA_TOOLS = (outputs.NASA_DAILY, outputs.NASA_SEASONAL, outputs.NASA_PERIODS)
PLACE_TOOLS = (GSA_POINT, *NASA_TOOLS)

# Cities whose bare name is also an area (the city or the region).
SAME_NAMED_AS_AN_AREA = {
    "Washington",
    "Lagos",
    "Cairo",
    "Madrid",
    "Beijing",
    "Jakarta",
    "Berlin",  # the ISO 3166-2 name of DE-BE
}
# Other towns of 1,000+ people with a prepared city's name (GeoNames). Read
# here, not through the resolver, so this module does not import it.
with (ROOT / "data" / "processed" / "place_name_clashes.csv").open(
    newline="", encoding="utf-8"
) as _handle:
    CLASHES = list(csv.DictReader(_handle))


def _tools():
    return outputs._tool_list(server)


def _call(name, arguments):
    return outputs._call(server, name, arguments)["result"]


@pytest.fixture(autouse=True)
def no_store_left_behind(tmp_path):
    """The CI sandbox has little temporary space: delete each test's stores."""

    yield
    shutil.rmtree(tmp_path, ignore_errors=True)


@pytest.fixture
def on(monkeypatch):
    for name in outputs.SETTINGS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(PLACE_CODES_ENV, "on")


@pytest.fixture
def off(monkeypatch):
    for name in outputs.SETTINGS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv(PLACE_CODES_ENV, raising=False)


# ---------------------------------------------------------------------- off


def test_off_by_default(monkeypatch):
    monkeypatch.delenv(PLACE_CODES_ENV, raising=False)
    assert place_codes_enabled() is False
    for value in ("", "off", "0", "false", "no", "1", "true", "yes", "codes", "o n"):
        monkeypatch.setenv(PLACE_CODES_ENV, value)
        assert place_codes_enabled() is False, value
    for value in ("on", "ON", " On "):
        monkeypatch.setenv(PLACE_CODES_ENV, value)
        assert place_codes_enabled() is True, value


@pytest.mark.parametrize("value", [None, "", "off", "0", "false", "no", "1", "yes"])
def test_off_is_byte_identical_to_main(monkeypatch, tmp_path, value):
    """Tool list, schemas, descriptions, place list and 47 call results."""

    if value is None:
        monkeypatch.delenv(PLACE_CODES_ENV, raising=False)
    else:
        monkeypatch.setenv(PLACE_CODES_ENV, value)
    found = outputs.summarise(outputs.collect(tmp_path))
    for part in ("tool_list", "tool_list_with_test_store", "nasa_roster", "results"):
        assert found[part] == MAIN[part], part
    assert found["sha256_of_tool_list"] == MAIN["sha256_of_tool_list"]
    assert found["sha256_of_results"] == MAIN["sha256_of_results"]


def test_on_is_seen_by_the_same_comparison(monkeypatch, tmp_path):
    """The comparison is sensitive: with the setting on it does differ."""

    monkeypatch.setenv(PLACE_CODES_ENV, "on")
    found = outputs.summarise(outputs.collect(tmp_path))
    assert found["tool_list"] != MAIN["tool_list"]
    assert found["results"] != MAIN["results"]
    # Only the five tools that take a place differ; the other two are the same.
    changed = {
        ours["name"]
        for ours, theirs in zip(found["tool_list"], MAIN["tool_list"])
        if ours != theirs
    }
    assert changed == {GSA_POINT, GSA_COMPARE, *NASA_TOOLS}


def test_off_after_on_in_one_process_is_unchanged(monkeypatch, off):
    before = json.dumps(_tools())
    assert outputs.digest(_tools()) == MAIN["sha256_of_tool_list"]
    monkeypatch.setenv(PLACE_CODES_ENV, "on")
    assert json.dumps(_tools()) != before
    _call(GSA_POINT, {"place": "Madrid"})
    monkeypatch.delenv(PLACE_CODES_ENV)
    assert json.dumps(_tools()) == before
    refused = _call(GSA_POINT, {"place": "Madrid"})
    assert refused["isError"] is True
    assert "place_error" not in refused["structuredContent"]


def test_off_does_not_load_the_codes_or_resolver_modules():
    script = (
        "import sys, asyncio\n"
        "from src.mcp.server import server\n"
        "asyncio.run(server.list_tools())\n"
        "asyncio.run(server.call_tool("
        "'get_global_solar_atlas_annual_pv_power_potential_at_location',"
        " {'place': 'Madrid'}))\n"
        "print([m for m in ('src.mcp.place_codes', 'src.mcp.place_resolver')"
        " if m in sys.modules])\n"
    )
    for value, expected in ((None, "[]"), ("off", "[]")):
        env = {k: v for k, v in __import__("os").environ.items()}
        env.pop(PLACE_CODES_ENV, None)
        if value is not None:
            env[PLACE_CODES_ENV] = value
        done = subprocess.run(
            [sys.executable, "-c", script],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        assert done.stdout.strip() == expected


# ----------------------------------------------------------------------- on


def test_on_changes_only_the_place_arguments_of_the_schemas(on, monkeypatch):
    advertised = {tool["name"]: tool for tool in _tools()}
    monkeypatch.delenv(PLACE_CODES_ENV)
    strict = {tool["name"]: tool for tool in _tools()}
    assert list(advertised) == list(strict)
    for name, tool in advertised.items():
        assert tool["description"] == strict[name]["description"]
        ours = json.loads(json.dumps(tool["input_schema"]))
        theirs = json.loads(json.dumps(strict[name]["input_schema"]))
        place = ours["properties"].pop("place", None)
        places = ours["properties"].pop("places", None)
        strict_place = theirs["properties"].pop("place", None)
        strict_places = theirs["properties"].pop("places", None)
        assert ours == theirs, name  # every other argument is unchanged
        if name in PLACE_TOOLS:
            assert "enum" not in place and len(strict_place["enum"]) == 26
            assert place["type"] == "string"
            assert "place_id" in place["description"]
        elif name == GSA_COMPARE:
            assert places["items"] == {"type": "string"}
            assert len(strict_places["items"]["enum"]) == 26
            assert (places["minItems"], places["maxItems"]) == (2, 2)
            assert "place_id" in places["description"]
        else:
            assert place is None and places is None


@pytest.mark.parametrize("row", ROWS, ids=[row["place"] for row in ROWS])
def test_on_id_label_and_names_give_the_label_result(on, row):
    """Every place: the ID, the label and name forms return the same bytes."""

    expected = _call(GSA_POINT, {"place": row["place"]})
    assert expected["isError"] is False
    city = row["place"].split(",")[0]
    forms = [
        row["place_id"],
        row["place"].lower(),
        f"{city}, {row['country_iso3']}",
        f"{city}, {row['subdivision_iso']}",
    ]
    towns = [t for t in CLASHES if t["name"] == city.casefold()]
    if city not in SAME_NAMED_AS_AN_AREA and not towns:
        forms.append(city)
    if city in SAME_NAMED_AS_AN_AREA or any(
        t["country_iso2"] == row["country_iso2"] for t in towns
    ):
        # Only the country: also the state, or another town of that country.
        forms = [f for f in forms if not f.endswith(row["country_iso3"])]
    for form in forms:
        assert json.dumps(_call(GSA_POINT, {"place": form})) == json.dumps(
            expected
        ), form


def test_on_label_results_equal_the_off_results(on, monkeypatch):
    """With labels, on and off return the same bytes (all 26 places)."""

    with_on = [_call(GSA_POINT, {"place": row["place"]}) for row in ROWS]
    monkeypatch.delenv(PLACE_CODES_ENV)
    with_off = [_call(GSA_POINT, {"place": row["place"]}) for row in ROWS]
    assert json.dumps(with_on) == json.dumps(with_off)


def test_on_ambiguous_name_returns_the_matches_and_no_data(on):
    result = _call(GSA_POINT, {"place": "Washington"})
    assert result["isError"] is True
    content = result["structuredContent"]
    assert json.loads(result["content"][0]["text"]) == content
    assert (content["status"], content["value"]) == ("error", None)
    assert content["reason"] == "invalid_parameter"
    assert "none was chosen" in content["message"]
    error = content["place_error"]
    assert (error["argument"], error["kind"]) == ("place", "ambiguous")
    assert error["query"] == "Washington"
    # Our city and the state first; towns of that name elsewhere follow.
    assert {m["kind"] for m in error["matches"][2:]} == {"not_prepared"}
    assert error["matches"][:2] == [
        {
            "place": "Washington, DC",
            "place_id": "geonames:4140963",
            "kind": "city",
            "country": "USA",
            "subdivision": "US-DC",
        },
        {
            "name": "Washington",
            "kind": "subdivision",
            "code": "US-WA",
            "prepared_places": ["Seattle, US"],
        },
    ]
    # One of the listed IDs then works.
    assert _call(GSA_POINT, {"place": "geonames:4140963"})["isError"] is False


@pytest.mark.parametrize(
    "query, kind, listed",
    [
        ("Virginia", "area_not_a_place", 10),
        ("US-VA", "area_not_a_place", 10),
        ("Spain", "area_not_a_place", 1),
        ("ESP", "area_not_a_place", 1),
        ("Chile", "area_not_a_place", 2),
        ("Atlantis", "unknown", None),
        ("geonames:999", "unknown", None),
        ("Madrid, Germany", "unknown", None),
    ],
)
@pytest.mark.parametrize("tool", PLACE_TOOLS)
def test_on_areas_and_unknown_names_are_refused_by_every_place_tool(
    on, tool, query, kind, listed
):
    arguments = {
        outputs.GSA_POINT: {},
        outputs.NASA_DAILY: {
            "parameters": ["precipitation"],
            "start_date": "2016-01-01",
            "end_date": "2016-01-05",
        },
        outputs.NASA_SEASONAL: {
            "parameter": "air_temperature_mean",
            "start_year": 2015,
            "end_year": 2016,
        },
        outputs.NASA_PERIODS: {
            "parameter": "air_temperature_mean",
            "period_1_start_year": 2015,
            "period_1_end_year": 2015,
            "period_2_start_year": 2016,
            "period_2_end_year": 2016,
        },
    }[tool]
    result = _call(tool, {"place": query, **arguments})
    assert result["isError"] is True
    content = result["structuredContent"]
    assert content["value"] is None and content["reason"] == "invalid_parameter"
    error = content["place_error"]
    assert (error["kind"], error["query"]) == (kind, query)
    if listed is not None:
        assert len(error["matches"][0]["prepared_places"]) == listed
        assert error["matches"][0]["kind"] in ("country", "subdivision")
    # No record, value or unit of any place is in the refusal.
    assert set(content) == {"status", "value", "reason", "message", "place_error"}


def test_on_comparison_accepts_ids_and_names_and_refuses_ambiguous(on):
    expected = _call(GSA_COMPARE, {"places": ["Madrid, Spain", "Nairobi, Kenya"]})
    assert expected["isError"] is False
    for places in (
        ["geonames:3117735", "geonames:184745"],
        ["Madrid, ES-MD", "Nairobi, KEN"],
        ["madrid, spain", "Nairobi"],
    ):
        assert json.dumps(_call(GSA_COMPARE, {"places": places})) == json.dumps(
            expected
        ), places
    refused = _call(GSA_COMPARE, {"places": ["Madrid, ES-MD", "Washington"]})
    assert refused["isError"] is True
    error = refused["structuredContent"]["place_error"]
    assert (error["argument"], error["kind"]) == ("places[1]", "ambiguous")
    # The same place twice, under two names, is still refused as before.
    same = _call(GSA_COMPARE, {"places": ["Madrid, ES-MD", "geonames:3117735"]})
    assert same["isError"] is True
    assert "place_error" not in same["structuredContent"]
    # An area is not a place for the comparison either.
    area = _call(GSA_COMPARE, {"places": ["Richmond, VA", "Virginia"]})
    assert area["structuredContent"]["place_error"]["kind"] == "area_not_a_place"


def test_on_nasa_tools_accept_ids_and_names(on, monkeypatch, tmp_path):
    from tests.unit.test_nasa_power_analysis import PLACE, build_store

    monkeypatch.setenv("NASA_POWER_STORE", str(build_store(tmp_path)))
    row = next(row for row in ROWS if row["place"] == PLACE)
    calls = [
        (
            outputs.NASA_DAILY,
            {
                "parameters": ["solar_irradiance_all_sky"],
                "start_date": "2016-02-01",
                "end_date": "2016-02-05",
            },
        ),
        (
            outputs.NASA_SEASONAL,
            {
                "parameter": "solar_irradiance_all_sky",
                "start_year": 2015,
                "end_year": 2016,
            },
        ),
        (
            outputs.NASA_PERIODS,
            {
                "parameter": "air_temperature_mean",
                "period_1_start_year": 2015,
                "period_1_end_year": 2015,
                "period_2_start_year": 2016,
                "period_2_end_year": 2016,
            },
        ),
    ]
    for tool, arguments in calls:
        expected = _call(tool, {"place": PLACE, **arguments})
        assert expected["isError"] is False, tool
        for form in (row["place_id"], "Fairfax (GMU)", "Fairfax, Virginia", "GMU"):
            found = _call(tool, {"place": form, **arguments})
            assert json.dumps(found) == json.dumps(expected), (tool, form)


def test_on_other_arguments_are_still_checked(on):
    wrong_type = _call(GSA_POINT, {"place": 5})
    assert wrong_type["isError"] is True
    assert "place_error" not in wrong_type["structuredContent"]
    extra = _call(GSA_POINT, {"place": "Madrid, ES-MD", "unit": "kWh"})
    assert extra["isError"] is True
    assert "Unknown arguments" in extra["structuredContent"]["message"]
    area = _call(outputs.GSA_AREA, {"area_name": "Virginia bounding box"})
    assert area["isError"] is False
    assert _call("no_such_tool", {"place": "Madrid"})["isError"] is True


def test_on_unreadable_codes_are_reported_not_guessed(on, monkeypatch, tmp_path):
    from src.mcp import place_resolver

    monkeypatch.setattr(place_resolver, "DEFAULT_AREAS", tmp_path / "missing.csv")
    place_resolver._LOADED.clear()
    result = _call(GSA_POINT, {"place": "Madrid, ES-MD"})
    place_resolver._LOADED.clear()
    assert result["isError"] is True
    assert result["structuredContent"]["reason"] == "data_access_failure"
    assert result["structuredContent"]["value"] is None


def test_on_together_with_the_sqlite_store(on, monkeypatch, tmp_path):
    """Both settings on: names resolve and the data comes from SQLite."""

    from src.mcp import nasa_power_index as nindex
    from src.mcp import nasa_power_sqlite as nsqlite
    from src.mcp.nasa_power_data import load_pointer
    from tests.unit.test_nasa_power_analysis import PLACE, build_store

    store = build_store(tmp_path)
    pointer = load_pointer(store)
    nsqlite.build_sqlite(store / pointer["data_path"], pointer["dataset_version"])
    monkeypatch.setenv("NASA_POWER_STORE", str(store))
    arguments = {
        "parameter": "solar_irradiance_all_sky",
        "start_year": 2015,
        "end_year": 2016,
    }
    row = next(row for row in ROWS if row["place"] == PLACE)
    try:
        nsqlite.close_sqlite()
        nindex.clear_index()
        files = _call(outputs.NASA_SEASONAL, {"place": PLACE, **arguments})
        monkeypatch.setenv(nsqlite.SQLITE_ENV, "on")
        nsqlite.close_sqlite()
        nindex.clear_index()
        for form in (PLACE, row["place_id"], "Fairfax, Virginia", "GMU"):
            found = _call(outputs.NASA_SEASONAL, {"place": form, **arguments})
            assert json.dumps(found) == json.dumps(files), form
        point = _call(GSA_POINT, {"place": "geonames:3117735"})
        assert point["isError"] is False
        refused = _call(outputs.NASA_SEASONAL, {"place": "Washington", **arguments})
        assert refused["structuredContent"]["place_error"]["kind"] == "ambiguous"
        stats = nsqlite.sqlite_stats()
        assert stats["served"] > 0 and stats["fallbacks"] == 0
    finally:
        nsqlite.close_sqlite()
        nindex.clear_index()
