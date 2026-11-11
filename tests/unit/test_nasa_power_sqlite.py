"""Tests for the read-only SQLite copy of the NASA POWER store (draft card)."""

import asyncio
import csv
import hashlib
import json
import random
import shutil
import sqlite3
from datetime import date

import pytest

import src.mcp.nasa_power_index as nindex
import src.mcp.nasa_power_sqlite as nsqlite
from src.mcp.nasa_power_analysis import period_comparison, seasonal_cycle
from src.mcp.nasa_power_data import (
    NasaPowerDataError,
    NasaPowerRequestError,
    get_daily_records,
    list_places,
    load_pointer,
    scan_store_rows,
    store_rows,
)
from src.preprocessing.nasa_power_update import COLUMNS
from tests.unit.test_nasa_power_analysis import OTHER, PLACE, _row, build_store

ALL_CODES = ("ALLSKY_SFC_SW_DWN", "T2M", "PRECTOTCORR")


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv(nindex.INDEX_ENV, raising=False)
    monkeypatch.delenv(nindex.RESULT_CACHE_ENV, raising=False)
    monkeypatch.delenv(nsqlite.SQLITE_ENV, raising=False)
    nindex.clear_index()
    nindex.RESULT_CACHE.clear()
    nsqlite.close_sqlite()
    yield
    nindex.clear_index()
    nindex.RESULT_CACHE.clear()
    nsqlite.close_sqlite()


@pytest.fixture(autouse=True)
def small_footprint(tmp_path):
    """Remove each test's stores at once: CI runs on a small temporary disk."""
    yield
    for path in tmp_path.iterdir():
        if path.is_dir():
            for folder in [path, *path.rglob("*")]:
                if folder.is_dir():
                    folder.chmod(0o755)
            shutil.rmtree(path, ignore_errors=True)
        else:
            path.unlink()


@pytest.fixture
def store(tmp_path):
    return build_store(tmp_path)


@pytest.fixture
def sqlite_on(monkeypatch):
    monkeypatch.setenv(nsqlite.SQLITE_ENV, "on")


def _data_path(store):
    pointer = load_pointer(store)
    return store / pointer["data_path"], pointer["dataset_version"]


def _build(store, **kwargs):
    data_path, version = _data_path(store)
    return nsqlite.build_sqlite(data_path, version, **kwargs)


def _write_csv(path, rows, fieldnames=COLUMNS):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _publish(store, version, rows, sqlite=True):
    """Publish a new version: a new data file and a switched pointer."""
    relative = f"versions/{version}/nasa_power_daily.csv"
    _write_csv(store / relative, rows)
    if sqlite:
        nsqlite.build_sqlite(store / relative, version)
    pointer = load_pointer(store)
    pointer.update(data_path=relative, dataset_version=version)
    (store / "current.json").write_text(json.dumps(pointer), encoding="utf-8")


def _daily(store, start="2016-02-01", end="2016-02-29", parameters=None):
    return get_daily_records(
        PLACE,
        parameters or ["solar_irradiance_all_sky", "air_temperature_mean"],
        start,
        end,
        store=store,
    )


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ------------------------------------------------------------------- the builder


def test_builder_writes_one_file_per_version_with_counts_and_checksums(store):
    data_path, version = _data_path(store)
    manifest = _build(store)
    sqlite_file = data_path.with_suffix(".sqlite")

    assert sqlite_file == nsqlite.sqlite_path(data_path)
    assert sqlite_file.parent == data_path.parent  # one file in the version folder
    with data_path.open(newline="", encoding="utf-8") as handle:
        csv_rows = sum(1 for _ in csv.DictReader(handle))
    assert manifest["rows"] == csv_rows > 0
    assert manifest["dataset_version"] == version
    assert manifest["source_csv_sha256"] == _sha256(data_path)
    assert manifest["source_csv_bytes"] == data_path.stat().st_size
    assert manifest["sqlite_sha256"] == _sha256(sqlite_file)
    assert manifest["sqlite_bytes"] == sqlite_file.stat().st_size
    assert manifest["places"] == 2 and manifest["parameters"] == 2
    assert manifest["columns"] == list(COLUMNS)
    on_disk = json.loads(nsqlite.manifest_path(sqlite_file).read_text())
    assert on_disk == manifest

    connection = sqlite3.connect(sqlite_file)
    try:
        assert connection.execute(
            "SELECT count(*) FROM nasa_power_daily"
        ).fetchone() == (csv_rows,)
        meta = {
            key: json.loads(value)
            for key, value in connection.execute("SELECT key, value FROM store_meta")
        }
        assert meta["rows"] == csv_rows
        assert meta["source_csv_sha256"] == manifest["source_csv_sha256"]
        assert meta["dataset_version"] == version
        indexed = [
            row[2]
            for row in connection.execute(
                "PRAGMA index_info(nasa_power_daily_place_parameter_date)"
            )
        ]
        assert indexed == ["place", "parameter", "date"]
    finally:
        connection.close()


def test_tool_queries_use_the_place_parameter_date_index(store):
    data_path, version = _data_path(store)
    _build(store)
    opened = nsqlite.SqliteStore.open(nsqlite.sqlite_path(data_path), version)
    try:
        for codes in (1, 3):
            plan = " ".join(opened.query_plan(codes))
            assert "USING INDEX nasa_power_daily_place_parameter_date" in plan
            assert "SCAN" not in plan
    finally:
        opened.close()


def test_builder_checks_the_pointer_row_count_and_checksum(store):
    data_path, version = _data_path(store)
    with pytest.raises(nsqlite.SqliteBuildError, match="rows"):
        nsqlite.build_sqlite(data_path, version, expected_rows=3)
    with pytest.raises(nsqlite.SqliteBuildError, match="SHA-256"):
        nsqlite.build_sqlite(data_path, version, expected_sha256="0" * 64)
    assert not nsqlite.sqlite_path(data_path).exists()
    assert not list(data_path.parent.glob("*.tmp*"))  # nothing half-built is left
    good = nsqlite.build_sqlite(
        data_path,
        version,
        expected_rows=sum(1 for _ in data_path.open()) - 1,
        expected_sha256=_sha256(data_path),
    )
    assert good["rows"] > 0


def test_builder_does_not_replace_a_file_unless_forced(store):
    first = _build(store)
    with pytest.raises(nsqlite.SqliteBuildError, match="already exists"):
        _build(store)
    assert _build(store, overwrite=True)["rows"] == first["rows"]


def test_failed_manifest_write_leaves_the_folder_as_it_was(store, monkeypatch):
    data_path, version = _data_path(store)
    first = _build(store)
    sqlite_file = nsqlite.sqlite_path(data_path)
    before = sorted((p.name, _sha256(p)) for p in data_path.parent.iterdir())
    real_replace = nsqlite.os.replace

    def write_fails(self, *args, **kwargs):
        raise OSError("No space left on device")

    def manifest_rename_fails(source, target):
        if ".tmp-" in str(source) and str(target).endswith(".sqlite.json"):
            raise OSError("rename failed")
        return real_replace(source, target)

    with monkeypatch.context() as patch:  # the manifest cannot be written
        patch.setattr(nsqlite.Path, "write_text", write_fails)
        with pytest.raises(OSError):
            _build(store, overwrite=True)
    after = sorted((p.name, _sha256(p)) for p in data_path.parent.iterdir())
    assert after == before  # the published file and its manifest are untouched
    assert nsqlite.verify_sqlite(data_path, version)["ok"] is True

    with monkeypatch.context() as patch:  # the manifest cannot be renamed
        patch.setattr(nsqlite.os, "replace", manifest_rename_fails)
        with pytest.raises(OSError):
            _build(store, overwrite=True)
    # a failed forced rebuild keeps the previous working pair
    after = sorted((p.name, _sha256(p)) for p in data_path.parent.iterdir())
    assert after == before
    assert nsqlite.verify_sqlite(data_path, version)["ok"] is True

    sqlite_file.unlink()
    nsqlite.manifest_path(sqlite_file).unlink()
    with monkeypatch.context() as patch:  # first build: nothing is left behind
        patch.setattr(nsqlite.os, "replace", manifest_rename_fails)
        with pytest.raises(OSError):
            _build(store)
    assert [p.name for p in data_path.parent.iterdir()] == [data_path.name]
    assert _build(store)["rows"] == first["rows"]


@pytest.mark.parametrize(
    "text",
    [
        "",  # empty file
        "place,parameter,date\nA,T2M,2020-01-01\n",  # no value column
        "place,parameter,date,value,value\nA,T2M,2020-01-01,1,2\n",  # duplicate
        "place,parameter,date,value\nA,T2M,2020-01-01\n",  # short row
        "place,parameter,date,value\nA,T2M,2020-01-01,1,extra\n",  # long row
        "place,Place,parameter,date,value\nA,a,T2M,2020-01-01,1\n",  # case clash
        "place,parameter,date,value,row_number\nA,T2M,2020-01-01,1,9\n",  # reserved
    ],
)
def test_builder_refuses_layouts_it_cannot_reproduce_exactly(tmp_path, text):
    data_path = tmp_path / "nasa_power_daily.csv"
    data_path.write_text(text, encoding="utf-8")
    with pytest.raises(nsqlite.SqliteBuildError):
        nsqlite.build_sqlite(data_path, "v")
    assert list(tmp_path.iterdir()) == [data_path]


def test_verify_compares_every_row_and_detects_a_changed_csv(store):
    data_path, version = _data_path(store)
    _build(store)
    report = nsqlite.verify_sqlite(data_path, version)
    assert report["ok"] is True
    assert report["rows_compared"] == report["rows"]
    assert all(report["checks"].values())

    text = data_path.read_text(encoding="utf-8")
    data_path.write_text(text.replace(",1.0,", ",2.0,", 1), encoding="utf-8")
    report = nsqlite.verify_sqlite(data_path, version)
    assert report["ok"] is False
    assert report["checks"]["csv_sha256"] is False
    assert report["checks"]["rows_identical"] is False


def test_command_line_builds_and_verifies_the_current_version(store, capsys):
    pointer = load_pointer(store)
    data_path, _ = _data_path(store)
    pointer.update(rows=sum(1 for _ in data_path.open()) - 1, sha256=_sha256(data_path))
    (store / "current.json").write_text(json.dumps(pointer), encoding="utf-8")

    assert nsqlite.main(["build", "--store", str(store)]) == 0
    assert json.loads(capsys.readouterr().out)["rows"] == pointer["rows"]
    assert nsqlite.main(["verify", "--store", str(store)]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert nsqlite.main(["build", "--store", str(store)]) == 1  # already there
    assert "already exists" in capsys.readouterr().err
    assert nsqlite.main(["build", "--store", str(store), "--force"]) == 0

    pointer["rows"] += 1
    (store / "current.json").write_text(json.dumps(pointer), encoding="utf-8")
    assert nsqlite.main(["build", "--store", str(store), "--force"]) == 1


# ------------------------------------------------------- same rows, same answers


def test_sqlite_returns_exactly_the_rows_of_the_index_and_the_old_scan(
    store, monkeypatch
):
    data_path, version = _data_path(store)
    _build(store)
    rng = random.Random(2026)
    filters = [
        (PLACE, {"ALLSKY_SFC_SW_DWN", "T2M"}, "2015-01-01", "2024-12-31"),
        (OTHER, {"ALLSKY_SFC_SW_DWN"}, "2020-02-28", "2020-03-01"),
        (OTHER, {"T2M"}, "2015-01-01", "2024-12-31"),  # parameter not stored
        ("Atlantis", {"T2M"}, "2015-01-01", "2015-01-31"),  # place not stored
        (PLACE, {"T2M"}, "2016-01-01", "2015-01-01"),  # empty range
        (PLACE, set(), "2015-01-01", "2024-12-31"),  # no parameter
        (PLACE, {"T2M"}, "", "\U0010ffff"),  # open-ended text bounds
    ]
    for _ in range(40):
        first = date(rng.randint(2014, 2025), rng.randint(1, 12), rng.randint(1, 28))
        last = date(rng.randint(first.year, 2025), rng.randint(1, 12), 28)
        codes = set(rng.sample(ALL_CODES, rng.randint(1, 3)))
        place = rng.choice([PLACE, OTHER, "Atlantis"])
        filters.append((place, codes, first.isoformat(), last.isoformat()))

    for place, codes, first, last in filters:
        indexed = list(store_rows(data_path, version, place, codes, first, last))
        monkeypatch.setenv(nsqlite.SQLITE_ENV, "on")
        from_sqlite = list(store_rows(data_path, version, place, codes, first, last))
        monkeypatch.delenv(nsqlite.SQLITE_ENV)
        scanned = list(scan_store_rows(data_path, place, codes, first, last))
        assert from_sqlite == indexed == scanned
        assert [list(row) for row in from_sqlite] == [list(row) for row in scanned]
        assert all(type(v) is str for row in from_sqlite for v in row.values())
    stats = nsqlite.sqlite_stats()
    assert stats["served"] == len(filters) and stats["fallbacks"] == 0
    assert stats["opens"] == 1


def test_awkward_text_and_file_order_are_kept_exactly(tmp_path, sqlite_on):
    """Unsorted rows, quotes, commas, newlines, non-ASCII, empty and odd values."""
    data_path = tmp_path / "versions" / "v" / "nasa_power_daily.csv"
    fieldnames = ("place", "parameter", "date", "value", 'no"te', "Select")
    places = ["Zürich, CH", 'He said "hi"', "São Paulo", "line\nbreak", " padded "]
    values = ["", "1.50", "001", "1e3", "-0.0", "NaN", " 7 ", "0x1A", "١٢٣"]
    rng = random.Random(7)
    rows = []
    for number in range(600):
        rows.append(
            {
                "place": rng.choice(places),
                "parameter": rng.choice(["T2M", "t2m", "T2M "]),
                "date": "2020-01-%02d" % rng.randint(1, 28),
                "value": rng.choice(values),
                'no"te': rng.choice(["", "a,b", "'; DROP TABLE x;--", "é"]),
                "Select": str(number),
            }
        )
    _write_csv(data_path, rows, fieldnames)
    nsqlite.build_sqlite(data_path, "v")
    assert nsqlite.verify_sqlite(data_path, "v")["checks"]["rows_identical"]

    for place in places + ["zürich, ch", "padded"]:
        for codes in ({"T2M"}, {"t2m", "T2M "}, {"T2M", "t2m", "T2M "}):
            for first, last in (
                ("2020-01-01", "2020-01-28"),
                ("2020-01-10", "2020-01-10"),
            ):
                got = list(store_rows(data_path, "v", place, codes, first, last))
                want = list(scan_store_rows(data_path, place, codes, first, last))
                assert got == want
    assert nsqlite.sqlite_stats()["fallbacks"] == 0


CALLS = [
    lambda s: _daily(s),
    lambda s: _daily(s, "2024-12-01", "2024-12-31", ["air_temperature_mean"]),
    lambda s: seasonal_cycle(PLACE, "solar_irradiance_all_sky", 2015, 2024, s),
    lambda s: seasonal_cycle(PLACE, "air_temperature_mean", 2016, 2020, s),
    lambda s: period_comparison(
        PLACE, "solar_irradiance_all_sky", (2015, 2018), (2020, 2024), s
    ),
    lambda s: period_comparison(
        PLACE, "air_temperature_mean", (2015, 2017), (2018, 2020), s
    ),
]


@pytest.mark.parametrize("call", CALLS)
def test_tool_results_are_identical_from_sqlite_and_from_the_index(
    store, monkeypatch, call
):
    _build(store)
    from_index = call(store)
    assert nsqlite.sqlite_stats()["served"] == 0  # off by default
    monkeypatch.setenv(nsqlite.SQLITE_ENV, "on")
    from_sqlite = call(store)
    stats = nsqlite.sqlite_stats()
    assert stats["served"] >= 1 and stats["fallbacks"] == 0
    assert json.dumps(from_sqlite, sort_keys=True) == json.dumps(
        from_index, sort_keys=True
    )
    assert from_sqlite == from_index


def test_stores_with_missing_and_provisional_days_give_identical_results(
    tmp_path, monkeypatch
):
    missing = {("ALLSKY_SFC_SW_DWN", date(2016, 2, day)) for day in range(3, 20)}
    store = build_store(tmp_path, missing=missing, provisional_from=date(2024, 6, 1))
    _build(store)
    results = []
    for setting in ("off", "on"):
        monkeypatch.setenv(nsqlite.SQLITE_ENV, setting)
        results.append([json.dumps(call(store), sort_keys=True) for call in CALLS])
    assert results[0] == results[1]
    assert nsqlite.sqlite_stats()["fallbacks"] == 0


@pytest.mark.parametrize(
    "call, error",
    [
        (lambda s: _daily(s, parameters=["precipitation"]), NasaPowerDataError),
        (
            lambda s: get_daily_records(
                "Atlantis", ["air_temperature_mean"], "2016-01-01", "2016-01-02", s
            ),
            NasaPowerRequestError,
        ),
        (
            lambda s: seasonal_cycle("Atlantis", "air_temperature_mean", 2016, 2020, s),
            Exception,
        ),
    ],
)
def test_errors_are_identical_from_sqlite_and_from_the_index(
    store, monkeypatch, call, error
):
    _build(store)
    with pytest.raises(error) as from_index:
        call(store)
    monkeypatch.setenv(nsqlite.SQLITE_ENV, "on")
    with pytest.raises(error) as from_sqlite:
        call(store)
    assert type(from_sqlite.value) is type(from_index.value)
    assert str(from_sqlite.value) == str(from_index.value)
    assert nsqlite.sqlite_stats()["served"] >= 1


def test_place_list_comes_from_sqlite_and_matches_the_csv(store, monkeypatch):
    _build(store)
    from_csv = list_places(store)
    monkeypatch.setenv(nsqlite.SQLITE_ENV, "on")
    monkeypatch.setattr(
        "src.mcp.nasa_power_data._store_places",
        lambda path: pytest.fail("the CSV was read for the place list"),
    )
    assert list_places(store) == from_csv == sorted([PLACE, OTHER])


# ------------------------------------------------------------ setting and fallback


@pytest.mark.parametrize(
    "raw, on",
    [
        (None, False),
        ("", False),
        ("off", False),
        ("0", False),
        ("sqlite", False),
        ("on", True),
        ("1", True),
        (" TRUE ", True),
        ("yes", True),
    ],
)
def test_sqlite_is_off_unless_the_setting_turns_it_on(raw, on):
    environ = {} if raw is None else {nsqlite.SQLITE_ENV: raw}
    assert nsqlite.sqlite_enabled(environ) is on


def test_default_setting_never_touches_the_sqlite_file(store):
    _build(store)
    _daily(store)
    assert nsqlite.sqlite_stats() == {
        "opens": 0,
        "served": 0,
        "served_by": {},
        "fallbacks": 0,
        "reasons": {},
        "open_files": 0,
    }
    assert nindex.index_stats()["builds"] == 1


def test_sqlite_setting_does_not_build_the_in_memory_index(store, sqlite_on):
    _build(store)
    for call in CALLS:
        call(store)
    assert nindex.index_stats()["builds"] == 0
    assert nsqlite.sqlite_stats()["opens"] == 1


def test_index_off_switch_still_restores_the_scan(store, monkeypatch, sqlite_on):
    _build(store)
    monkeypatch.setenv(nindex.INDEX_ENV, "off")
    _daily(store)
    assert nsqlite.sqlite_stats()["served"] == 0
    assert nindex.index_stats()["builds"] == 0


def test_missing_sqlite_file_falls_back_to_the_in_memory_index(store, sqlite_on):
    expected = _daily(store)
    stats = nsqlite.sqlite_stats()
    assert stats["served"] == 0 and stats["fallbacks"] >= 1
    assert "no SQLite file for this version" in stats["reasons"]
    assert nindex.index_stats()["builds"] == 1

    _build(store)  # built later: used from the next call, no restart
    assert _daily(store) == expected
    assert nsqlite.sqlite_stats()["served"] == 1


def _fallback_cases():
    def other_version(data_path, version):
        nsqlite.build_sqlite(data_path, "another-version")

    def other_csv(data_path, version):
        nsqlite.build_sqlite(data_path, version)
        with data_path.open("a", newline="", encoding="utf-8") as handle:
            csv.DictWriter(handle, fieldnames=COLUMNS).writerow(
                _row(PLACE, "T2M", date(2030, 1, 1), 1.0)
            )

    def not_a_database(data_path, version):
        nsqlite.sqlite_path(data_path).write_bytes(b"this is not SQLite" * 400)

    def truncated(data_path, version):
        nsqlite.build_sqlite(data_path, version)
        path = nsqlite.sqlite_path(data_path)
        path.write_bytes(path.read_bytes()[:10_000])

    def no_index(data_path, version):
        nsqlite.build_sqlite(data_path, version)
        connection = sqlite3.connect(nsqlite.sqlite_path(data_path))
        connection.execute("DROP INDEX nasa_power_daily_place_parameter_date")
        connection.commit()
        connection.close()

    def other_layout(data_path, version):
        nsqlite.build_sqlite(data_path, version)
        connection = sqlite3.connect(nsqlite.sqlite_path(data_path))
        connection.execute(
            "UPDATE store_meta SET value = '\"99\"' WHERE key = 'schema_version'"
        )
        connection.commit()
        connection.close()

    return [other_version, other_csv, not_a_database, truncated, no_index, other_layout]


@pytest.mark.parametrize("damage", _fallback_cases(), ids=lambda f: f.__name__)
def test_unusable_sqlite_file_falls_back_and_answers_stay_identical(
    store, monkeypatch, damage
):
    data_path, version = _data_path(store)
    damage(data_path, version)
    expected = [json.dumps(call(store), sort_keys=True) for call in CALLS]
    nindex.clear_index()

    monkeypatch.setenv(nsqlite.SQLITE_ENV, "on")
    got = [json.dumps(call(store), sort_keys=True) for call in CALLS]
    assert got == expected
    assert list_places(store) == sorted([PLACE, OTHER])
    stats = nsqlite.sqlite_stats()
    assert stats["served"] == 0 and stats["fallbacks"] >= len(CALLS)
    assert nindex.index_stats()["builds"] == 1  # the in-memory index answered


def test_a_query_error_falls_back_for_that_call(store, monkeypatch, sqlite_on):
    _build(store)
    expected = _daily(store)
    assert nsqlite.sqlite_stats()["served"] == 1

    def broken(self, *args):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(nsqlite.SqliteStore, "matching_rows", broken)
    assert _daily(store) == expected
    stats = nsqlite.sqlite_stats()
    assert stats["reasons"] == {"SQLite query failed": 1}
    assert nindex.index_stats()["builds"] == 1


def test_fallback_is_logged_once_per_file(store, sqlite_on, caplog):
    with caplog.at_level("WARNING", logger="src.mcp.nasa_power_sqlite"):
        for _ in range(4):
            _daily(store)
    messages = [r for r in caplog.records if "SQLite store not used" in r.message]
    assert len(messages) == 1


# ----------------------------------------------------------------------- read-only


def test_the_server_cannot_write_to_the_sqlite_file(store, sqlite_on):
    data_path, version = _data_path(store)
    _build(store)
    sqlite_file = nsqlite.sqlite_path(data_path)
    before = _sha256(sqlite_file)
    for call in CALLS:
        call(store)
    opened = nsqlite.SqliteStore.open(sqlite_file, version)
    try:
        for statement in (
            "DELETE FROM nasa_power_daily",
            "INSERT INTO places VALUES ('x')",
            "CREATE TABLE t (a)",
        ):
            with pytest.raises(sqlite3.OperationalError):
                opened._connection.execute(statement)
    finally:
        opened.close()
    assert _sha256(sqlite_file) == before
    leftovers = {p.name for p in sqlite_file.parent.iterdir()}
    assert leftovers == {
        data_path.name,
        sqlite_file.name,
        sqlite_file.name + ".json",
    }  # no journal, WAL or lock file


def test_sqlite_file_in_a_read_only_folder_is_served(store, sqlite_on):
    data_path, _ = _data_path(store)
    _build(store)
    expected = _daily(store)
    nsqlite.close_sqlite()
    folder = data_path.parent
    nsqlite.sqlite_path(data_path).chmod(0o444)
    folder.chmod(0o555)
    try:
        assert _daily(store) == expected
        assert nsqlite.sqlite_stats()["served"] == 1
    finally:
        folder.chmod(0o755)


# ---------------------------------------------------- new version, no restart


def test_a_new_store_version_is_picked_up_without_a_restart(store, sqlite_on):
    _build(store)
    before = _daily(store, "2016-02-01", "2016-02-03")
    assert before["dataset_version"] == "nasa-power-analysis-test"
    assert before["parameter_series"][0]["values"][0][1] != 99.5

    rows = []
    for day in (date(2016, 2, 1), date(2016, 2, 2), date(2016, 2, 3)):
        rows.append(_row(PLACE, "ALLSKY_SFC_SW_DWN", day, 99.5))
        rows.append(_row(PLACE, "T2M", day, -1.25))
    rows.append(_row("Nairobi, Kenya", "T2M", date(2016, 2, 1), 20.0))
    _publish(store, "nasa-power-analysis-next", rows)

    after = _daily(store, "2016-02-01", "2016-02-03")
    assert after["dataset_version"] == "nasa-power-analysis-next"
    assert [v[1] for v in after["parameter_series"][0]["values"]] == [99.5] * 3
    assert [v[1] for v in after["parameter_series"][1]["values"]] == [-1.25] * 3
    assert list_places(store) == sorted([PLACE, "Nairobi, Kenya"])  # a new place
    stats = nsqlite.sqlite_stats()
    assert stats["opens"] == 2 and stats["fallbacks"] == 0
    assert stats["open_files"] == 1  # the old version's file was closed
    assert nindex.index_stats()["builds"] == 0


def test_a_new_version_without_a_sqlite_file_uses_the_index_until_one_is_built(
    store, sqlite_on
):
    _build(store)
    _daily(store)
    rows = [_row(PLACE, "T2M", date(2016, 2, day), 5.0) for day in (1, 2, 3)]
    _publish(store, "nasa-power-analysis-next", rows, sqlite=False)

    series = _daily(store, "2016-02-01", "2016-02-03", ["air_temperature_mean"])
    assert [v[1] for v in series["parameter_series"][0]["values"]] == [5.0] * 3
    assert nindex.index_stats()["builds"] == 1
    stats = nsqlite.sqlite_stats()
    assert stats["served"] == 1  # only the first version
    assert stats["open_files"] == 0  # the first version's file was closed

    _build(store)
    again = _daily(store, "2016-02-01", "2016-02-03", ["air_temperature_mean"])
    assert again == series
    assert nsqlite.sqlite_stats()["served"] == 2


def test_a_rebuilt_sqlite_file_is_reopened(store, sqlite_on):
    _build(store)
    first = _daily(store)
    _build(store, overwrite=True)
    assert _daily(store) == first
    stats = nsqlite.sqlite_stats()
    assert stats["opens"] == 2 and stats["open_files"] == 1


# -------------------------------------------------------------- through the server


def test_server_tools_give_identical_results_from_sqlite(store, monkeypatch):
    import src.mcp.server as server_module

    _build(store)
    monkeypatch.setenv("NASA_POWER_STORE", str(store))
    calls = [
        (
            "get_nasa_power_daily_solar_and_weather_at_location",
            {
                "place": PLACE,
                "parameters": ["solar_irradiance_all_sky", "air_temperature_mean"],
                "start_date": "2016-02-01",
                "end_date": "2016-02-29",
            },
        ),
        (
            "get_nasa_power_seasonal_cycle_at_location",
            {
                "place": PLACE,
                "parameter": "solar_irradiance_all_sky",
                "start_year": 2015,
                "end_year": 2024,
            },
        ),
        (
            "compare_nasa_power_periods_at_location",
            {
                "place": PLACE,
                "parameter": "air_temperature_mean",
                "period_1_start_year": 2015,
                "period_1_end_year": 2017,
                "period_2_start_year": 2018,
                "period_2_end_year": 2020,
            },
        ),
        (
            "get_nasa_power_seasonal_cycle_at_location",
            {
                "place": PLACE,
                "parameter": "solar_irradiance_all_sky",
                "start_year": 2016,
                "end_year": 2025,
            },
        ),
        (
            "get_nasa_power_daily_solar_and_weather_at_location",
            {
                "place": "Atlantis",
                "parameters": ["air_temperature_mean"],
                "start_date": "2016-02-01",
                "end_date": "2016-02-02",
            },
        ),
    ]

    def run(setting):
        monkeypatch.setenv(nsqlite.SQLITE_ENV, setting)
        out = []
        for name, arguments in calls:
            result = asyncio.run(server_module.server.call_tool(name, arguments))
            out.append(
                (
                    result.is_error,
                    json.dumps(result.structured_content, sort_keys=True),
                    [getattr(c, "text", None) for c in result.content],
                )
            )
        return out

    from_index = run("off")
    assert nsqlite.sqlite_stats()["served"] == 0
    from_sqlite = run("on")
    assert from_sqlite == from_index
    stats = nsqlite.sqlite_stats()
    assert stats["served"] >= 3 and stats["fallbacks"] == 0
    assert [error for error, _, _ in from_sqlite][:3] == [False, False, False]


def test_runner_forwards_and_records_the_sqlite_setting():
    from scripts.integration import climategpt_mcp_nl as runner

    assert runner.server_env({"NASA_POWER_SQLITE": "on"})["NASA_POWER_SQLITE"] == "on"
    assert "NASA_POWER_SQLITE" not in runner.server_env({})


# ------------------------------------------------------------- benchmark material


def test_scaled_store_has_ten_times_the_places_and_identical_original_rows(
    tmp_path, sqlite_on, monkeypatch
):
    import src.mcp.gsa_pilot_data as gsa
    from scripts.evaluation.scale_nasa_store import (
        gsa_sources,
        scale_gsa,
        scale_store,
    )

    store = tmp_path / "source"
    rows = [
        _row(place, parameter, date(2016, month, day), 1.5)
        for place in (PLACE, OTHER)
        for parameter in ("ALLSKY_SFC_SW_DWN", "T2M")
        for month in (1, 6, 12)
        for day in range(1, 29)
    ]
    relative = "versions/small/nasa_power_daily.csv"
    _write_csv(store / relative, rows)
    (store / "current.json").write_text(
        json.dumps(
            {
                "data_path": relative,
                "dataset_version": "small",
                "latest_validated_date": {},
            }
        ),
        encoding="utf-8",
    )
    data_path, version = _data_path(store)
    with data_path.open(newline="", encoding="utf-8") as handle:
        source_rows = sum(1 for _ in csv.DictReader(handle))
    out = tmp_path / "scaled"
    summary = scale_store(store, out, 10, sqlite=True)

    scaled_path, scaled_version = _data_path(out)
    assert scaled_version == f"{version}-x10"
    assert summary["rows"] == 10 * source_rows
    assert summary["places"] == 10 * 2
    assert summary["csv_sha256"] == _sha256(scaled_path)
    # The GSA records and roster are scaled too and are the ones stored.
    scaled_gsa = gsa_sources(out)
    files_places = gsa.list_pilot_places()
    assert summary["gsa_roster_places"] == 10 * len(files_places)
    assert summary["gsa_records"] == 10 * len(gsa.load_records())
    assert nsqlite.verify_sqlite(scaled_path, scaled_version)["ok"] is False
    monkeypatch.setenv(gsa.RECORDS_PATH_ENV, str(scaled_gsa["gsa_records"]))
    monkeypatch.setenv(gsa.PLACES_PATH_ENV, str(scaled_gsa["gsa_places"]))
    assert nsqlite.verify_sqlite(scaled_path, scaled_version)["ok"] is True
    monkeypatch.setenv("NASA_POWER_STORE", str(out))
    monkeypatch.setenv(nsqlite.SQLITE_ENV, "off")
    from_files = (
        gsa.list_pilot_places(),
        gsa.list_area_names(),
        gsa.get_pilot_pvout_record("Richmond, VA [copy 9]"),
        gsa.get_area_statistic_record("Virginia bounding box [copy 3]"),
    )
    monkeypatch.setenv(nsqlite.SQLITE_ENV, "on")
    reads = dict(gsa.FILE_READS)
    from_sqlite = (
        gsa.list_pilot_places(),
        gsa.list_area_names(),
        gsa.get_pilot_pvout_record("Richmond, VA [copy 9]"),
        gsa.get_area_statistic_record("Virginia bounding box [copy 3]"),
    )
    assert json.dumps(from_sqlite) == json.dumps(from_files)
    assert gsa.FILE_READS == reads
    assert len(from_files[0]) == 10 * len(files_places)
    assert from_files[0][: len(files_places)] == files_places
    assert from_files[2]["value"] == gsa.get_pilot_pvout_record("Richmond, VA")["value"]
    with pytest.raises(FileExistsError):
        scale_gsa(out, 10)
    monkeypatch.delenv("NASA_POWER_STORE")
    assert len(list_places(out)) == 20
    assert _data_path(store) == (data_path, version)  # the source is untouched

    pointer_before = (store / "current.json").read_text(encoding="utf-8")
    for existing in (store, out, tmp_path):  # never into an existing folder
        with pytest.raises(FileExistsError):
            scale_store(store, existing, 10)
    assert (store / "current.json").read_text(encoding="utf-8") == pointer_before
    assert sorted(p.name for p in (store / "versions").iterdir()) == ["small"]

    filters = (PLACE, {"ALLSKY_SFC_SW_DWN", "T2M"}, "2016-01-01", "2016-12-31")
    original = list(scan_store_rows(data_path, *filters))
    assert list(store_rows(scaled_path, scaled_version, *filters)) == original
    copy = list(
        store_rows(scaled_path, scaled_version, f"{PLACE} [copy 9]", *filters[1:])
    )
    assert [{**row, "place": PLACE} for row in copy] == original


# ---------------------------------------------- a CSV changed after the build


def test_same_size_csv_change_is_not_served_from_the_old_sqlite_file(store, sqlite_on):
    """Astra round 1 (new scope): a same-size edit must not give stale values."""
    import os

    _build(store)
    data_path, version = _data_path(store)
    before = _daily(store)
    assert nsqlite.sqlite_stats()["fallbacks"] == 0

    text = data_path.read_bytes().decode("utf-8")
    old_stat = data_path.stat()
    lines = text.splitlines(keepends=True)
    at = next(
        number
        for number, line in enumerate(lines)
        if line.startswith(f'"{PLACE}"') or line.startswith(PLACE)
        if ",ALLSKY_SFC_SW_DWN,2016-02-10," in line
    )
    head, value, tail = lines[at].partition(",ALLSKY_SFC_SW_DWN,2016-02-10,")
    digit = tail[0]
    lines[at] = head + value + str((int(digit) + 1) % 10) + tail[1:]
    changed = "".join(lines)
    assert changed != text and len(changed) == len(text)
    data_path.write_bytes(changed.encode("utf-8"))
    os.utime(data_path, ns=(old_stat.st_atime_ns, old_stat.st_mtime_ns + 1_000_000))
    assert data_path.stat().st_size == old_stat.st_size

    after = _daily(store)  # the open store is dropped and the CSV is read
    nindex.clear_index()
    os.environ[nsqlite.SQLITE_ENV] = "off"
    try:
        from_csv = _daily(store)
    finally:
        os.environ[nsqlite.SQLITE_ENV] = "on"
    assert after == from_csv
    assert after != before
    stats = nsqlite.sqlite_stats()
    assert stats["reasons"] == {"data file changed since the SQLite file was built": 1}
    assert stats["open_files"] == 0

    # A new process (nothing cached) refuses the old file as well.
    nsqlite.close_sqlite()
    nindex.clear_index()
    assert _daily(store) == from_csv
    assert nsqlite.sqlite_stats()["served"] == 0
    assert nsqlite.verify_sqlite(data_path, version)["ok"] is False

    # Rebuilt for the changed CSV, it is served again.
    _build(store, overwrite=True)
    nindex.clear_index()
    assert _daily(store) == from_csv
    assert nsqlite.sqlite_stats()["served_by"]["nasa"] > 0
    assert nindex.index_stats()["builds"] == 0


def test_modification_time_is_recorded_and_checked(store, sqlite_on):
    import os

    manifest = _build(store)
    data_path, version = _data_path(store)
    assert manifest["source_csv_mtime_ns"] == data_path.stat().st_mtime_ns
    assert nsqlite.verify_sqlite(data_path, version)["checks"]["csv_modification_time"]
    expected = _daily(store)
    stat = data_path.stat()
    os.utime(data_path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 5_000_000_000))
    assert _daily(store) == expected  # same content, answered by the index
    assert nsqlite.sqlite_stats()["fallbacks"] == 1
    report = nsqlite.verify_sqlite(data_path, version)
    assert report["checks"]["csv_modification_time"] is False
    assert report["checks"]["rows_identical"] is True
