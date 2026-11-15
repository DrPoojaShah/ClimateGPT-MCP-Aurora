"""With the setting off, the place codes change nothing the server returns.

``tests/fixtures/mcp/place_codes_outputs_main.json`` was written on ``main``
by ``scripts/data/place_codes_outputs.py`` (``generated_from_commit`` names
the commit). These tests collect the same things on this checkout, where the
place list carries the code columns, and require byte-identical JSON.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.mcp import place_codes as codes

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "data"))
import place_codes_outputs as outputs  # noqa: E402

FIXTURE = ROOT / "tests/fixtures/mcp/place_codes_outputs_main.json"
MAIN = json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def found(tmp_path_factory):
    assert codes.has_code_columns()  # the codes are in the list being read
    saved = os.environ.pop("TEAM_AURORA_PLACE_CODES", None)  # the default: off
    folder = tmp_path_factory.mktemp("store")
    try:
        return outputs.collect(folder)
    finally:
        shutil.rmtree(folder, ignore_errors=True)  # little space in CI
        if saved is not None:
            os.environ["TEAM_AURORA_PLACE_CODES"] = saved


def test_fixture_was_written_on_main_and_covers_every_tool():
    assert len(MAIN["generated_from_commit"]) == 40
    offered = {tool["name"] for tool in MAIN["tool_list"]}
    assert len(offered) == 7
    assert {result["tool"] for result in MAIN["results"]} == offered
    for tool in offered:
        errors = {r["is_error"] for r in MAIN["results"] if r["tool"] == tool}
        assert False in errors, tool
    # Every prepared label is called, and so are codes used as place names.
    called = [r["arguments"].get("place") for r in MAIN["results"]]
    for row in codes.read_place_codes():
        assert row["place"] in called
    assert "geonames:3117735" in called and "ESP" in called
    # The file holds checksums; equal checksums mean byte-identical JSON.
    for item in (*MAIN["tool_list"], *MAIN["results"]):
        assert len(item["sha256"]) == 64


def test_tool_list_and_schemas_are_byte_identical_to_main(found):
    ours = outputs.summarise(found)
    assert ours["tool_list"] == MAIN["tool_list"]
    assert ours["tool_list_with_test_store"] == MAIN["tool_list_with_test_store"]
    assert ours["sha256_of_tool_list"] == MAIN["sha256_of_tool_list"]


def test_place_lists_are_byte_identical_to_main(found):
    assert json.dumps(found["nasa_roster"]) == json.dumps(MAIN["nasa_roster"])
    assert found["nasa_roster"] == [row["place"] for row in codes.read_place_codes()]


def test_every_stored_call_result_is_byte_identical_to_main(found):
    ours = outputs.summarise(found)["results"]
    assert len(ours) == MAIN["calls"] == len(MAIN["results"])
    for mine, theirs in zip(ours, MAIN["results"]):
        assert mine == theirs, f"{mine['tool']} {mine['arguments']}"
    assert outputs.digest(found["results"]) == MAIN["sha256_of_results"]


def test_the_checksums_notice_a_one_character_change(found):
    """The comparison is by SHA-256, so any changed byte is seen."""

    changed = json.loads(json.dumps(found))
    first = changed["results"][0]["result"]["structuredContent"]
    first["unit"] = first["unit"] + " "
    assert outputs.summarise(changed)["results"][0] != MAIN["results"][0]
    assert outputs.summarise(changed)["results"][1:] == MAIN["results"][1:]


def test_a_code_is_not_accepted_as_a_place(found):
    """With the setting off, the tools still reject IDs and ISO codes."""

    for result in found["results"]:
        place = result["arguments"].get("place")
        if place in ("geonames:3117735", "geonames:4758023", "ESP"):
            assert result["result"]["isError"] is True
            content = result["result"]["structuredContent"]
            assert content["reason"] == "invalid_parameter"


def test_no_result_or_schema_contains_a_code_column(found):
    text = json.dumps([found["tool_list"], found["results"]])
    for column in codes.CODE_COLUMNS:
        assert column not in text, column


def test_code_columns_are_named_only_by_the_codes_and_resolver_modules():
    """No tool, description or data reader names a code column.

    The codes are reached only through ``place_codes.py`` and, when
    TEAM_AURORA_PLACE_CODES is on, ``place_resolver.py``. The server names the
    setting and the resolver module, nothing else. The SQLite store builder
    (``store_tables.py``) takes the column names from the codes module to
    copy them into ``places``; ``tests/unit/test_place_codes_sqlite.py``
    checks that none of its lookups reads them.
    """

    for path in sorted((ROOT / "src").rglob("*.py")):
        if path.name in ("place_codes.py", "place_resolver.py"):
            continue
        text = path.read_text(encoding="utf-8")
        for name in codes.CODE_COLUMNS:
            assert name not in text, f"{path.relative_to(ROOT)} mentions {name}"
        if path.name not in ("server.py", "store_tables.py"):
            assert "place_codes" not in text, path.relative_to(ROOT)
            assert "place_resolver" not in text, path.relative_to(ROOT)


def test_with_the_setting_off_the_server_does_not_load_the_codes_modules():
    script = (
        "import sys, asyncio\n"
        "from src.mcp.server import server\n"
        "asyncio.run(server.list_tools())\n"
        "print([m for m in ('src.mcp.place_codes', 'src.mcp.place_resolver')"
        " if m in sys.modules])\n"
    )
    env = {k: v for k, v in os.environ.items() if k != "TEAM_AURORA_PLACE_CODES"}
    done = subprocess.run(
        [sys.executable, "-c", script],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert done.stdout.strip() == "[]"
