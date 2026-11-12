"""Every new switch of the SQLite store (01A-228), turned ON inside the test.

``tests/unit/test_default_path_same_as_main.py`` proves the default (nothing
set). These tests set each switch themselves, so the normal ``pytest`` run
covers both sides:

* ``NASA_POWER_SQLITE=on`` (all tools read SQLite): also covered in
  ``test_nasa_power_sqlite.py``, ``test_store_tables.py`` and
  ``test_turned_on_the_output_is_still_the_same_as_main``;
* ``--build-sqlite`` / ``"build_sqlite": true`` (update job);
* ``GSA_PLACES_PATH`` (another GSA place roster);
* the runner's evidence record of the setting.
"""

import asyncio
import json
import shutil

import pytest

import src.mcp.gsa_pilot_data as gsa
import src.mcp.nasa_power_index as nindex
import src.mcp.nasa_power_sqlite as nsqlite
import src.preprocessing.nasa_power_update as npu
from scripts.evaluation import default_path_outputs as outputs
from scripts.integration import climategpt_mcp_nl as runner


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    for name in outputs.SETTINGS:
        monkeypatch.delenv(name, raising=False)
    nindex.clear_index()
    nindex.RESULT_CACHE.clear()
    nsqlite.close_sqlite()
    yield
    nindex.clear_index()
    nsqlite.close_sqlite()
    # The CI sandbox has little temporary space: leave no store behind.
    shutil.rmtree(tmp_path, ignore_errors=True)


# ------------------------------------------------------- NASA_POWER_SQLITE=on


@pytest.mark.parametrize("value", ["on", "1", "true", "yes", " ON "])
def test_every_on_value_serves_all_tool_families_from_sqlite(
    tmp_path, monkeypatch, value
):
    from src.mcp.nasa_power_data import load_pointer
    from src.mcp.server import server
    from tests.unit.test_nasa_power_analysis import PLACE, build_store

    store = build_store(tmp_path)
    pointer = load_pointer(store)
    nsqlite.build_sqlite(store / pointer["data_path"], pointer["dataset_version"])
    monkeypatch.setenv("NASA_POWER_STORE", str(store))
    monkeypatch.setenv(nsqlite.SQLITE_ENV, value)

    for name, arguments in (
        (outputs.GSA_POINT, {"place": "Richmond, VA"}),
        (outputs.SOURCES, {}),
        (
            outputs.NASA_DAILY,
            {
                "place": PLACE,
                "parameters": ["solar_irradiance_all_sky"],
                "start_date": "2016-02-01",
                "end_date": "2016-02-05",
            },
        ),
    ):
        result = asyncio.run(server.call_tool(name, arguments))
        assert not result.is_error, name

    stats = nsqlite.sqlite_stats()
    assert stats["opens"] == 1 and stats["fallbacks"] == 0
    assert stats["served_by"].get("gsa", 0) > 0
    assert stats["served_by"].get("nasa", 0) > 0
    assert nindex.index_stats()["builds"] == 0


# ------------------------------------------------------------- --build-sqlite


def _capture_run(monkeypatch):
    seen = {}

    def run_update(**kwargs):
        seen.update(kwargs)
        return {"run_id": "r0", "outcome": "no_update", "current_version": None}

    monkeypatch.setattr(npu, "run_update", run_update)
    return seen


def test_update_job_flag_and_configuration_turn_the_sqlite_build_on(
    monkeypatch, tmp_path
):
    seen = _capture_run(monkeypatch)

    assert npu.main([]) == 0
    assert seen["build_sqlite"] is False  # the default

    assert npu.main(["--build-sqlite"]) == 0
    assert seen["build_sqlite"] is True

    config = tmp_path / "config.json"
    config.write_text('{"build_sqlite": true}')
    assert npu.main(["--config", str(config)]) == 0
    assert seen["build_sqlite"] is True

    config.write_text('{"build_sqlite": false}')
    assert npu.main(["--config", str(config)]) == 0
    assert seen["build_sqlite"] is False
    assert npu.main(["--config", str(config), "--build-sqlite"]) == 0
    assert seen["build_sqlite"] is True


# ------------------------------------------------------------ GSA_PLACES_PATH


def _roster_without_first_place(tmp_path):
    lines = gsa._PILOT_PLACES_PATH.read_text().splitlines(keepends=True)
    roster = tmp_path / "roster.csv"
    roster.write_text(lines[0] + "".join(lines[2:]))
    return roster


def test_another_gsa_roster_is_read_by_the_file_readers(tmp_path, monkeypatch):
    default = gsa.list_pilot_places()
    assert gsa.pilot_places_path() == gsa._PILOT_PLACES_PATH

    roster = _roster_without_first_place(tmp_path)
    monkeypatch.setenv(gsa.PLACES_PATH_ENV, str(roster))
    assert gsa.pilot_places_path() == roster
    assert gsa.list_pilot_places() == default[1:]
    with pytest.raises(gsa.PilotLocationError):
        gsa.get_pilot_pvout_record(default[0])
    assert nsqlite.sqlite_stats()["opens"] == 0


def test_another_gsa_roster_is_stored_and_served_with_sqlite_on(tmp_path, monkeypatch):
    from src.mcp.nasa_power_data import load_pointer
    from tests.unit.test_nasa_power_analysis import build_store

    default = gsa.list_pilot_places()
    roster = _roster_without_first_place(tmp_path)
    monkeypatch.setenv(gsa.PLACES_PATH_ENV, str(roster))
    store = build_store(tmp_path / "nasa")
    pointer = load_pointer(store)
    nsqlite.build_sqlite(store / pointer["data_path"], pointer["dataset_version"])
    monkeypatch.setenv("NASA_POWER_STORE", str(store))
    monkeypatch.setenv(nsqlite.SQLITE_ENV, "on")
    for counter in gsa.FILE_READS:
        gsa.FILE_READS[counter] = 0

    assert gsa.list_pilot_places() == default[1:]
    assert sum(gsa.FILE_READS.values()) == 0
    assert nsqlite.sqlite_stats()["served_by"].get("gsa", 0) > 0


# ------------------------------------------------------ runner evidence record


def test_runner_records_the_sqlite_setting_only_when_it_is_set(monkeypatch):
    _, args = runner.parse_args(["--out", "x.json"])

    settings = runner.build_config("mcp", args, "s", "f")["mcp_server_settings"]
    assert "NASA_POWER_SQLITE" not in settings

    monkeypatch.setenv("NASA_POWER_SQLITE", "on")
    config = runner.build_config("mcp", args, "s", "f")
    assert config["mcp_server_settings"]["NASA_POWER_SQLITE"] == "on"
    assert runner.server_env()["NASA_POWER_SQLITE"] == "on"
    json.dumps(config)  # still serialisable evidence
