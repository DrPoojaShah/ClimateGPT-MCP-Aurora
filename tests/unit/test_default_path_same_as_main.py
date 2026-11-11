"""The default path (no setting set) gives the same tool output as ``main``.

``tests/fixtures/mcp/default_path_outputs_main.json`` was written on ``main``
by ``scripts/evaluation/default_path_outputs.py`` (its ``generated_from_commit``
names the commit). These tests run the same calls on this checkout and require
byte-identical results, so the SQLite store (draft card) cannot change any
result unless it is turned on.
"""

import json
import shutil
from pathlib import Path

import pytest

import src.mcp.nasa_power_index as nindex
import src.mcp.nasa_power_sqlite as nsqlite
from scripts.evaluation import default_path_outputs as outputs

FIXTURE = Path(__file__).parents[1] / "fixtures/mcp/default_path_outputs_main.json"
MAIN = json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def no_settings(monkeypatch, tmp_path):
    for name in outputs.SETTINGS:
        monkeypatch.delenv(name, raising=False)
    nindex.clear_index()
    nindex.RESULT_CACHE.clear()
    nsqlite.close_sqlite()
    yield
    nindex.clear_index()
    nsqlite.close_sqlite()
    shutil.rmtree(tmp_path, ignore_errors=True)


def _same_as_main(found):
    assert len(found["results"]) == MAIN["calls"] == len(MAIN["results"])
    for ours, theirs in zip(found["results"], MAIN["results"]):
        label = f"{ours['tool']} {ours['arguments']}"
        assert json.dumps(ours) == json.dumps(theirs), label
    assert json.dumps(found["advertised_lists"]) == json.dumps(MAIN["advertised_lists"])


def test_fixture_covers_every_tool_with_results_and_errors():
    from src.mcp.server import server
    import asyncio

    offered = {tool.name for tool in asyncio.run(server.list_tools())}
    assert {result["tool"] for result in MAIN["results"]} == offered
    assert len(MAIN["generated_from_commit"]) == 40
    for tool in offered:
        errors = {r["is_error"] for r in MAIN["results"] if r["tool"] == tool}
        assert False in errors, tool


def test_default_output_is_byte_identical_to_main(tmp_path):
    _same_as_main(outputs.collect(tmp_path))
    assert nsqlite.sqlite_stats()["opens"] == 0
    assert nsqlite.sqlite_stats()["served"] == 0


@pytest.mark.parametrize("value", ["", "off", "0", "false", "no", "sqlite"])
def test_setting_values_that_are_not_on_are_byte_identical_to_main(
    tmp_path, monkeypatch, value
):
    monkeypatch.setenv(nsqlite.SQLITE_ENV, value)
    _same_as_main(outputs.collect(tmp_path))
    assert nsqlite.sqlite_stats()["opens"] == 0


def test_a_built_sqlite_file_is_not_touched_by_default(tmp_path, monkeypatch):
    """Even with a SQLite file beside the data, the default never opens it."""
    from src.mcp.nasa_power_data import load_pointer
    from tests.unit.test_nasa_power_analysis import build_store

    real_build_store = build_store

    def build_store_with_sqlite(parent):
        store = real_build_store(parent)
        pointer = load_pointer(store)
        nsqlite.build_sqlite(store / pointer["data_path"], pointer["dataset_version"])
        return store

    monkeypatch.setattr(
        "tests.unit.test_nasa_power_analysis.build_store", build_store_with_sqlite
    )
    opened = []
    real_open = nsqlite.SqliteStore.open
    monkeypatch.setattr(
        nsqlite.SqliteStore,
        "open",
        classmethod(lambda cls, *a, **k: opened.append(a) or real_open(*a, **k)),
    )
    import src.mcp.store_tables as store_tables

    consulted = []
    for name in ("gsa_lookup", "nasa_roster_places"):
        monkeypatch.setattr(
            store_tables, name, lambda *a, _name=name, **k: consulted.append(_name)
        )
    _same_as_main(outputs.collect(tmp_path))
    assert opened == []
    assert nsqlite.sqlite_stats()["opens"] == 0
    # The GSA lookups and the place roster never asked the SQLite tables.
    assert consulted == []


def test_turned_on_the_output_is_still_the_same_as_main(tmp_path, monkeypatch):
    """With the store on and built, results are identical too (from SQLite)."""
    from src.mcp.nasa_power_data import load_pointer
    from tests.unit.test_nasa_power_analysis import build_store

    real_build_store = build_store

    def build_store_with_sqlite(parent):
        store = real_build_store(parent)
        pointer = load_pointer(store)
        nsqlite.build_sqlite(store / pointer["data_path"], pointer["dataset_version"])
        return store

    monkeypatch.setattr(
        "tests.unit.test_nasa_power_analysis.build_store", build_store_with_sqlite
    )
    monkeypatch.setenv(nsqlite.SQLITE_ENV, "on")
    _same_as_main(outputs.collect(tmp_path))
    stats = nsqlite.sqlite_stats()
    assert (
        stats["served_by"].get("gsa", 0) > 0 and stats["served_by"].get("nasa", 0) > 0
    )
    assert stats["fallbacks"] == 0
    assert nindex.index_stats()["builds"] == 0


def test_runner_evidence_settings_are_unchanged_by_default(monkeypatch):
    """The runner records the new setting only when it is set."""
    import inspect

    from scripts.integration import climategpt_mcp_nl as runner

    source = inspect.getsource(runner.build_config)
    assert 'if "NASA_POWER_SQLITE" in os.environ:' in source
    assert "NASA_POWER_SQLITE" not in runner.server_env({})
