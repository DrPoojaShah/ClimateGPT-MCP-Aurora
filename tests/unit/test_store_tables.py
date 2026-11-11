"""Tests for the GSA, places and manifest tables of the SQLite store (draft card)."""

import asyncio
import copy
import csv
import hashlib
import json
import shutil
import sqlite3

import pytest

import src.mcp.gsa_pilot_data as gsa
import src.mcp.nasa_power_data as nasa
import src.mcp.nasa_power_index as nindex
import src.mcp.nasa_power_sqlite as nsqlite
import src.mcp.store_tables as tables
from tests.unit.test_nasa_power_analysis import PLACE, build_store

GSA_TOOLS = {
    "get_global_solar_atlas_annual_pv_power_potential_at_location": [
        {"place": "Richmond, VA"},
        {"place": "  richmond, va "},
        {"place": "Atlantis"},
        {"place": "Richmond, VA", "date": "2020-01-01"},
    ],
    "get_global_solar_atlas_annual_pv_power_potential_area_mean": [
        {"area_name": "Virginia bounding box"},
        {"area_name": " VIRGINIA BOUNDING BOX"},
        {"area_name": "Nowhere"},
    ],
    "compare_global_solar_atlas_pv_power_potential_between_locations": [
        {"places": ["Richmond, VA", "Norfolk, VA"]},
        {"places": ["Richmond, VA", "Richmond, VA"]},
        {"places": ["Richmond, VA", "Atlantis"]},
    ],
    "list_available_solar_and_weather_data_sources_and_locations": [
        {},
        {"source": "global_solar_atlas"},
        {"source": "nasa_power"},
    ],
}


@pytest.fixture(autouse=True)
def fresh(monkeypatch, tmp_path):
    for name in (
        nindex.INDEX_ENV,
        nindex.RESULT_CACHE_ENV,
        nsqlite.SQLITE_ENV,
        gsa.RECORDS_PATH_ENV,
        gsa.PLACES_PATH_ENV,
        "NASA_POWER_PLACES",
        "NASA_POWER_STORE",
    ):
        monkeypatch.delenv(name, raising=False)
    nindex.clear_index()
    nindex.RESULT_CACHE.clear()
    nsqlite.close_sqlite()
    yield
    nindex.clear_index()
    nindex.RESULT_CACHE.clear()
    nsqlite.close_sqlite()
    for path in tmp_path.iterdir():  # CI runs on a small temporary disk
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            path.unlink()


@pytest.fixture
def store(tmp_path, monkeypatch):
    """A published NASA POWER store that the server reads (NASA_POWER_STORE)."""
    path = build_store(tmp_path)
    monkeypatch.setenv("NASA_POWER_STORE", str(path))
    return path


def _build(store, **kwargs):
    pointer = nasa.load_pointer(store)
    return nsqlite.build_sqlite(
        store / pointer["data_path"], pointer["dataset_version"], **kwargs
    )


def _sqlite_file(store):
    return nsqlite.sqlite_path(store / nasa.load_pointer(store)["data_path"])


def _on(monkeypatch):
    monkeypatch.setenv(nsqlite.SQLITE_ENV, "on")
    for name in gsa.FILE_READS:
        gsa.FILE_READS[name] = 0


def _file_reads():
    return sum(gsa.FILE_READS.values())


def _call(name, arguments):
    from src.mcp.server import server

    result = asyncio.run(server.call_tool(name, arguments))
    return (
        bool(result.is_error),
        json.dumps(result.structured_content, sort_keys=True),
        [getattr(item, "text", None) for item in result.content],
    )


def _all_gsa_answers():
    return {
        (name, json.dumps(arguments)): _call(name, arguments)
        for name, calls in GSA_TOOLS.items()
        for arguments in calls
    }


# ------------------------------------------------------------------- builder


def test_the_file_holds_every_dataset_with_counts_and_checksums(store):
    manifest = _build(store)
    connection = sqlite3.connect(_sqlite_file(store))
    names = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    assert {
        "nasa_power_daily",
        "places",
        "gsa_records",
        "gsa_pilot_values",
        "provenance_manifests",
        "store_meta",
    } <= names
    assert set(manifest["tables"]) == set(tables.all_tables(nsqlite.TABLE))
    for name, recorded in manifest["tables"].items():
        count = connection.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
        assert recorded["rows"] == count
        assert len(recorded["sha256"]) == 64
        assert tables.table_checksum(connection, name) == recorded

    records = gsa.load_records()
    assert manifest["tables"]["gsa_records"]["rows"] == len(records)
    stored = [
        json.loads(text)
        for (text,) in connection.execute(
            "SELECT record_json FROM gsa_records ORDER BY record_number"
        )
    ]
    assert stored == records
    assert json.dumps(stored) == json.dumps(records)  # same types, same key order

    with gsa._DEFAULT_DATA_PATH.open(newline="", encoding="utf-8") as handle:
        values = list(csv.reader(handle))
    assert manifest["tables"]["gsa_pilot_values"]["rows"] == len(values) - 1
    assert [
        list(row[1:])
        for row in connection.execute(
            "SELECT * FROM gsa_pilot_values ORDER BY row_number"
        )
    ] == values[1:]

    for name, path in (
        ("gsa_manifest", gsa._MANIFEST_PATH),
        ("processed_manifest", tables._PROCESSED_MANIFEST),
    ):
        content, digest = connection.execute(
            "SELECT content, sha256 FROM provenance_manifests WHERE name = ?", (name,)
        ).fetchone()
        assert content.encode("utf-8") == path.read_bytes()
        assert digest == hashlib.sha256(path.read_bytes()).hexdigest()

    for name, entry in manifest["sources"].items():
        assert entry["stored"] is True, name
        path = tables.default_sources()[name]
        assert entry["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        assert entry["bytes"] == path.stat().st_size
    meta = dict(connection.execute("SELECT key, value FROM store_meta"))
    assert json.loads(meta["tables"]) == manifest["tables"]
    assert json.loads(meta["sources"]) == manifest["sources"]
    connection.close()


def test_one_shared_places_table_joins_both_sources(store):
    _build(store)
    connection = sqlite3.connect(_sqlite_file(store))
    rows = {
        row[0]: row[1:]
        for row in connection.execute(
            "SELECT place, place_key, nasa_power_rows, nasa_roster_order, "
            "gsa_roster_order, gsa_record_number, query_lat, query_lon FROM places"
        )
    }
    roster = gsa._pilot_places()
    assert [name for name, *_ in roster] == [
        name
        for name, row in sorted(rows.items(), key=lambda item: item[1][3] or 0)
        if row[3] is not None
    ]
    # A place in both rosters is one row; the test store's own places are there too.
    richmond = rows["Richmond, VA"]
    assert richmond[0] == "richmond, va"
    assert richmond[2] == 1 and richmond[3] == 1 and richmond[4] is not None
    assert (float(richmond[5]), float(richmond[6])) == roster[0][1:]
    assert rows[PLACE][1] == 1
    record = json.loads(
        connection.execute(
            "SELECT record_json FROM gsa_records WHERE record_number = ?",
            (richmond[4],),
        ).fetchone()[0]
    )
    assert (record["query_lat"], record["query_lon"]) == roster[0][1:]
    indexes = {row[1] for row in connection.execute("PRAGMA index_list(places)")} | {
        row[1] for row in connection.execute("PRAGMA index_list(gsa_records)")
    }
    assert {"places_place_key", "gsa_records_kind_area"} <= indexes
    plan = " ".join(
        row[3]
        for row in connection.execute(
            "EXPLAIN QUERY PLAN SELECT r.record_json FROM places p JOIN gsa_records r "
            "ON r.record_number = p.gsa_record_number WHERE p.place_key = ?",
            ("x",),
        )
    )
    assert "places_place_key" in plan
    connection.close()


def test_verify_checks_every_table_and_source(store, tmp_path):
    _build(store)
    pointer = nasa.load_pointer(store)
    data_path = store / pointer["data_path"]
    report = nsqlite.verify_sqlite(data_path, pointer["dataset_version"])
    assert report["ok"] is True
    assert report["checks"]["table_checksums"] is True
    assert report["checks"]["stored_sources_current"] is True
    assert all(table["as_recorded"] for table in report["tables"].values())

    # A changed table is found.
    path = _sqlite_file(store)
    connection = sqlite3.connect(path)
    connection.execute("UPDATE places SET preset = 'changed' WHERE place = ?", (PLACE,))
    connection.commit()
    connection.close()
    report = nsqlite.verify_sqlite(data_path, pointer["dataset_version"])
    assert report["ok"] is False
    assert report["tables"]["places"]["as_recorded"] is False
    assert report["tables"]["gsa_records"]["as_recorded"] is True


def test_verify_reports_a_source_file_that_changed(store, tmp_path, monkeypatch):
    roster = tmp_path / "roster.csv"
    roster.write_bytes(gsa._PILOT_PLACES_PATH.read_bytes())
    monkeypatch.setenv(gsa.PLACES_PATH_ENV, str(roster))
    _build(store)
    pointer = nasa.load_pointer(store)
    roster.write_text(roster.read_text() + '"New Place",x,1.0,2.0\n')
    report = nsqlite.verify_sqlite(
        store / pointer["data_path"], pointer["dataset_version"]
    )
    assert report["checks"]["stored_sources_current"] is False
    assert report["sources"]["gsa_places"]["same_as_current_file"] is False
    assert report["sources"]["gsa_records"]["same_as_current_file"] is True


# -------------------------------------------------------------------- reading


def test_gsa_tools_answer_the_same_from_sqlite_without_reading_files(
    store, monkeypatch
):
    before = _all_gsa_answers()
    assert _file_reads() > 0
    _build(store)
    _on(monkeypatch)
    after = _all_gsa_answers()
    assert after == before
    assert _file_reads() == 0
    stats = nsqlite.sqlite_stats()
    assert stats["fallbacks"] == 0
    assert stats["served_by"]["gsa"] > 0


def test_lookups_return_the_same_objects_as_the_file_readers(store, monkeypatch):
    files = {
        "places": gsa.list_pilot_places(),
        "areas": gsa.list_area_names(),
        "records": [gsa.get_pilot_pvout_record(p) for p in gsa.list_pilot_places()],
        "area": gsa.get_area_statistic_record("virginia BOUNDING box "),
    }
    _build(store)
    _on(monkeypatch)
    found = {
        "places": gsa.list_pilot_places(),
        "areas": gsa.list_area_names(),
        "records": [gsa.get_pilot_pvout_record(p) for p in gsa.list_pilot_places()],
        "area": gsa.get_area_statistic_record("virginia BOUNDING box "),
    }
    assert json.dumps(found) == json.dumps(files)
    assert _file_reads() == 0
    for lookup, argument in (
        (gsa.get_pilot_pvout_record, "Atlantis"),
        (gsa.get_area_statistic_record, "Nowhere"),
    ):
        with pytest.raises(gsa.PilotLocationError) as from_sqlite:
            lookup(argument)
        monkeypatch.setenv(nsqlite.SQLITE_ENV, "off")
        with pytest.raises(gsa.PilotLocationError) as from_files:
            lookup(argument)
        monkeypatch.setenv(nsqlite.SQLITE_ENV, "on")
        assert str(from_sqlite.value) == str(from_files.value)
    # A returned record is the caller's own copy.
    record = gsa.get_pilot_pvout_record("Richmond, VA")
    record["value"] = -1
    assert gsa.get_pilot_pvout_record("Richmond, VA")["value"] != -1


def test_tool_list_is_the_same_from_sqlite(store, monkeypatch):
    from src.mcp.server import server

    def listed():
        return json.dumps(
            [tool.model_dump(mode="json") for tool in asyncio.run(server.list_tools())],
            sort_keys=True,
        )

    before = listed()
    _build(store)
    _on(monkeypatch)
    assert listed() == before
    assert _file_reads() == 0
    assert nsqlite.sqlite_stats()["fallbacks"] == 0


def test_setting_off_and_index_off_use_the_file_readers(store, monkeypatch):
    _build(store)
    gsa.list_pilot_places()
    assert nsqlite.sqlite_stats()["served"] == 0
    _on(monkeypatch)
    monkeypatch.setenv(nindex.INDEX_ENV, "off")
    gsa.list_pilot_places()
    assert nsqlite.sqlite_stats()["served"] == 0
    assert _file_reads() > 0


def test_no_sqlite_file_or_no_store_falls_back(store, monkeypatch, tmp_path):
    expected = gsa.get_pilot_pvout_record("Richmond, VA")
    _on(monkeypatch)
    assert gsa.get_pilot_pvout_record("Richmond, VA") == expected  # not built
    assert nsqlite.sqlite_stats()["fallbacks"] > 0
    monkeypatch.setenv("NASA_POWER_STORE", str(tmp_path / "missing"))
    assert gsa.get_pilot_pvout_record("Richmond, VA") == expected
    assert nsqlite.sqlite_stats()["served"] == 0
    assert "no published store" in nsqlite.sqlite_stats()["reasons"]


def test_a_changed_records_file_is_not_answered_from_sqlite(
    store, monkeypatch, tmp_path
):
    records_path = tmp_path / "records.json"
    payload = json.loads(gsa._SNAPSHOT_RECORDS_PATH.read_text())
    records_path.write_text(json.dumps(payload))
    monkeypatch.setenv(gsa.RECORDS_PATH_ENV, str(records_path))
    manifest = _build(store)
    assert manifest["sources"]["gsa_records"]["file"] == "records.json"
    _on(monkeypatch)
    assert gsa.get_pilot_pvout_record("Richmond, VA")["value"] == pytest.approx(
        4.136000156402588
    )
    assert _file_reads() == 0

    # Same size, other content: the stored copy must not answer.
    changed = copy.deepcopy(payload)
    changed["records"][0]["value"] = 5.136000156402588
    records_path.write_text(json.dumps(changed))
    assert records_path.stat().st_size == manifest["sources"]["gsa_records"]["bytes"]
    assert gsa.get_pilot_pvout_record("Richmond, VA")["value"] == 5.136000156402588
    assert _file_reads() > 0
    stats = nsqlite.sqlite_stats()
    assert stats["reasons"] == {"GSA files differ from the ones in the SQLite file": 1}
    assert stats["open_files"] == 1  # the NASA POWER rows are still served

    # Another records file (override removed): also the file readers.
    monkeypatch.delenv(gsa.RECORDS_PATH_ENV)
    assert gsa.get_pilot_pvout_record("Richmond, VA")["value"] == pytest.approx(
        4.136000156402588
    )
    assert nsqlite.sqlite_stats()["served_by"].get("gsa") == 1


def test_a_changed_roster_is_not_answered_from_sqlite(store, monkeypatch, tmp_path):
    roster = tmp_path / "roster.csv"
    roster.write_bytes(gsa._PILOT_PLACES_PATH.read_bytes())
    monkeypatch.setenv(gsa.PLACES_PATH_ENV, str(roster))
    _build(store)
    _on(monkeypatch)
    names = gsa.list_pilot_places()
    assert _file_reads() == 0
    lines = roster.read_text().splitlines(keepends=True)
    roster.write_text(lines[0] + "".join(lines[2:]))  # drop the first place
    assert gsa.list_pilot_places() == names[1:]
    assert _file_reads() > 0
    # Area lookups do not use the roster and stay on SQLite.
    before = _file_reads()
    assert gsa.list_area_names() == ["Virginia bounding box"]
    assert _file_reads() == before


def test_sources_the_file_readers_refuse_are_left_out(store, monkeypatch, tmp_path):
    records_path = tmp_path / "records.json"
    payload = json.loads(gsa._SNAPSHOT_RECORDS_PATH.read_text())
    payload["records"][1]["query_lat"] = payload["records"][0]["query_lat"]
    payload["records"][1]["query_lon"] = payload["records"][0]["query_lon"]
    records_path.write_text(json.dumps(payload))
    monkeypatch.setenv(gsa.RECORDS_PATH_ENV, str(records_path))
    manifest = _build(store)
    assert manifest["sources"]["gsa_records"]["stored"] is False
    assert "Duplicate point record" in manifest["sources"]["gsa_records"]["reason"]
    assert manifest["sources"]["gsa_places"]["stored"] is False
    assert manifest["tables"]["gsa_records"]["rows"] == 0
    monkeypatch.setenv(nsqlite.SQLITE_ENV, "off")
    files = _call(
        "get_global_solar_atlas_annual_pv_power_potential_at_location",
        {"place": "Richmond, VA"},
    )
    _on(monkeypatch)
    assert (
        _call(
            "get_global_solar_atlas_annual_pv_power_potential_at_location",
            {"place": "Richmond, VA"},
        )
        == files
    )
    assert files[0] is True  # the file reader's own data_access_failure


def test_missing_and_invalid_source_files_are_recorded(store, tmp_path, monkeypatch):
    monkeypatch.setenv(gsa.RECORDS_PATH_ENV, str(tmp_path / "absent.json"))
    roster = tmp_path / "roster.csv"
    roster.write_text("place,query_lat,query_lon\nA,not-a-number,2\n")
    manifest = _build(
        store, sources={"gsa_places": roster, "gsa_pilot_values": tmp_path / "no.csv"}
    )
    sources = manifest["sources"]
    assert sources["gsa_records"]["stored"] is False
    assert sources["gsa_records"]["reason"] == "the file could not be read"
    assert sources["gsa_places"]["stored"] is False
    assert sources["gsa_pilot_values"]["stored"] is False
    assert sources["nasa_places"]["stored"] is True
    assert manifest["tables"]["gsa_pilot_values"]["rows"] == 0
    pointer = nasa.load_pointer(store)
    report = nsqlite.verify_sqlite(
        store / pointer["data_path"], pointer["dataset_version"]
    )
    assert report["checks"]["table_checksums"] is True


def test_duplicate_roster_names_are_left_to_the_file_reader(
    store, tmp_path, monkeypatch
):
    roster = tmp_path / "roster.csv"
    text = gsa._PILOT_PLACES_PATH.read_text()
    roster.write_text(text + text.splitlines()[1] + "\n")
    monkeypatch.setenv(gsa.PLACES_PATH_ENV, str(roster))
    files = gsa.list_pilot_places()
    assert files.count("Richmond, VA") == 2
    manifest = _build(store)
    assert manifest["sources"]["gsa_places"]["stored"] is False
    _on(monkeypatch)
    assert gsa.list_pilot_places() == files


# ------------------------------------------------------ legacy pilot CSV source


@pytest.fixture
def legacy(monkeypatch, tmp_path):
    """No records JSON anywhere: the tools serve the legacy pilot CSV."""
    monkeypatch.setattr(gsa, "_PROCESSED_RECORDS_PATH", tmp_path / "none-1.json")
    monkeypatch.setattr(gsa, "_SNAPSHOT_RECORDS_PATH", tmp_path / "none-2.json")
    assert gsa.resolve_records_path() is None


def test_legacy_pilot_values_answer_the_same_from_sqlite(store, legacy, monkeypatch):
    files = {
        "places": gsa.list_pilot_places(),
        "records": [gsa.get_pilot_pvout_record(p) for p in gsa.list_pilot_places()],
        "areas": gsa.list_area_names(),
    }
    with pytest.raises(gsa.PilotLocationError) as from_files:
        gsa.get_pilot_pvout_record("Atlantis")
    manifest = _build(store)
    assert manifest["sources"]["gsa_records"]["stored"] is False
    assert manifest["sources"]["gsa_pilot_values"]["stored"] is True
    _on(monkeypatch)
    found = {
        "places": gsa.list_pilot_places(),
        "records": [gsa.get_pilot_pvout_record(p) for p in gsa.list_pilot_places()],
        "areas": gsa.list_area_names(),
    }
    assert json.dumps(found) == json.dumps(files)
    assert gsa.FILE_READS["pilot_values"] == 0 and gsa.FILE_READS["manifest"] == 0
    with pytest.raises(gsa.PilotLocationError) as from_sqlite:
        gsa.get_pilot_pvout_record("Atlantis")
    assert str(from_sqlite.value) == str(from_files.value)


def test_another_legacy_csv_is_read_from_its_file(store, legacy, monkeypatch, tmp_path):
    _build(store)
    _on(monkeypatch)
    other = tmp_path / "other.csv"
    lines = gsa._DEFAULT_DATA_PATH.read_text().splitlines(keepends=True)
    other.write_text("".join(lines[:3]))
    assert len(gsa.list_pilot_places(other)) == 2
    assert gsa.FILE_READS["pilot_values"] == 1


def test_stored_content_that_cannot_be_used_is_left_to_the_file_reader(
    store, legacy, monkeypatch
):
    files = gsa.get_pilot_pvout_record("Richmond, VA")
    _build(store)
    connection = sqlite3.connect(_sqlite_file(store))
    connection.execute(
        "UPDATE provenance_manifests SET content = '{}' WHERE name = 'gsa_manifest'"
    )
    connection.commit()
    connection.close()
    _on(monkeypatch)
    assert gsa.get_pilot_pvout_record("Richmond, VA") == files
    assert nsqlite.sqlite_stats()["reasons"] == {"GSA tables could not be used": 1}
    assert gsa.list_area_names() == []
    assert "no GSA records file is served" in nsqlite.sqlite_stats()["reasons"]


# ------------------------------------------------------------ NASA POWER roster


def test_nasa_roster_comes_from_the_shared_places_table(store, monkeypatch, tmp_path):
    # The roster is used when no store is named, so name it by its default.
    monkeypatch.delenv("NASA_POWER_STORE")
    monkeypatch.setattr(nasa, "DEFAULT_STORE", store)
    roster = tmp_path / "nasa-roster.csv"
    roster.write_bytes(nasa.DEFAULT_PLACES.read_bytes())
    monkeypatch.setenv("NASA_POWER_PLACES", str(roster))
    files = nasa.list_places()
    _build(store)
    _on(monkeypatch)
    assert nasa.list_places() == files
    assert nsqlite.sqlite_stats()["served_by"] == {"places": 1}
    roster.write_text(roster.read_text() + '"Somewhere New",x,1.0,2.0\n')
    assert nasa.list_places() == files + ["Somewhere New"]
    assert nsqlite.sqlite_stats()["served_by"] == {"places": 1}


def test_a_version_1_file_is_not_used(store, monkeypatch):
    _build(store)
    path = _sqlite_file(store)
    connection = sqlite3.connect(path)
    connection.execute(
        "UPDATE store_meta SET value = '\"1\"' WHERE key = 'schema_version'"
    )
    connection.commit()
    connection.close()
    expected = gsa.list_pilot_places()
    _on(monkeypatch)
    assert gsa.list_pilot_places() == expected
    assert nsqlite.sqlite_stats()["reasons"] == {"unknown SQLite store layout": 1}


# ----------------------------------------------------------- replay material


def test_replay_reads_stored_calls_of_every_tool(tmp_path):
    from scripts.evaluation import replay_nasa_sqlite as replay

    evidence = tmp_path / "evidence.json"
    evidence.write_text(
        json.dumps(
            {
                "results": [
                    {
                        "tool": "get_global_solar_atlas_annual_pv_power_potential_"
                        "at_location",
                        "arguments": {"place": "Richmond, VA"},
                        "observed": {"is_error": False},
                    },
                    {"tool": {"verdict": "n/a"}, "tool_calls": []},
                    {
                        "tool_calls": [
                            {
                                "name": "get_nasa_power_seasonal_cycle_at_location",
                                "arguments": {"place": "x"},
                                "mcp_is_error": True,
                                "mcp_result": {"reason": "invalid_parameter"},
                            },
                            {"name": "requested_but_not_executed", "arguments": {}},
                        ]
                    },
                ]
            }
        )
    )
    calls = replay.stored_tool_calls(evidence)
    assert [call["name"] for call in calls] == [
        "get_global_solar_atlas_annual_pv_power_potential_at_location",
        "get_nasa_power_seasonal_cycle_at_location",
    ]
    assert [replay.family(call["name"]) for call in calls] == [
        "global_solar_atlas",
        "nasa_power",
    ]
    assert (
        replay.family("list_available_solar_and_weather_data_sources_and_locations")
        == "discovery"
    )
    (tmp_path / "not-json.json").write_text("{")
    assert replay.stored_tool_calls(tmp_path / "not-json.json") == []
    files = replay.evidence_files()
    relative = [path.relative_to(replay.ROOT).as_posix() for path in files]
    assert relative[: len(replay.DEFAULT_EVIDENCE)] == list(replay.DEFAULT_EVIDENCE)
    assert len(relative) == len(set(relative)) > len(replay.DEFAULT_EVIDENCE)
    assert not any(name.startswith(replay.OWN_EVIDENCE) for name in relative)


def test_benchmark_calls_cover_every_tool_family():
    from scripts.evaluation import nasa_sqlite_benchmark as benchmark
    from src.mcp.server import server

    offered = {tool.name for tool in asyncio.run(server.list_tools())}
    called = {
        name
        for calls in benchmark.FAMILIES.values()
        for name, _ in calls.values()
        if name != benchmark.LIST_TOOLS
    }
    assert called == offered
    for calls in benchmark.FAMILIES.values():
        for name, arguments in calls.values():
            if name != benchmark.LIST_TOOLS and "nasa" not in name:
                assert not asyncio.run(server.call_tool(name, arguments)).is_error
