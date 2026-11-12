"""Tests for the in-memory NASA POWER store index and result cache (01A-219)."""

import asyncio
import csv
import json
import random
from datetime import date

import pytest

import src.mcp.nasa_power_index as nindex
from src.mcp.nasa_power_analysis import period_comparison, seasonal_cycle
from src.mcp.nasa_power_data import (
    NasaPowerDataError,
    NasaPowerRequestError,
    get_daily_records,
    load_pointer,
    scan_store_rows,
    store_rows,
)
from src.preprocessing.nasa_power_update import COLUMNS
from tests.unit.test_nasa_power_analysis import OTHER, PLACE, _row, build_store

ALL_CODES = ("ALLSKY_SFC_SW_DWN", "T2M", "PRECTOTCORR")


@pytest.fixture(autouse=True)
def fresh_index(monkeypatch):
    monkeypatch.delenv(nindex.INDEX_ENV, raising=False)
    monkeypatch.delenv(nindex.RESULT_CACHE_ENV, raising=False)
    nindex.clear_index()
    nindex.RESULT_CACHE.clear()
    yield
    nindex.clear_index()
    nindex.RESULT_CACHE.clear()


@pytest.fixture
def store(tmp_path):
    return build_store(tmp_path)


def _data_path(store):
    pointer = load_pointer(store)
    return store / pointer["data_path"], pointer["dataset_version"]


def _publish(store, version, rows):
    """Publish a new version: a new data file and a switched pointer."""
    relative = f"versions/{version}/nasa_power_daily.csv"
    path = store / relative
    path.parent.mkdir(parents=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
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


# ------------------------------------------------------- same rows, same answers


def test_index_returns_exactly_the_rows_of_the_old_scan(store):
    data_path, version = _data_path(store)
    rng = random.Random(219)
    filters = [
        (PLACE, {"ALLSKY_SFC_SW_DWN", "T2M"}, "2015-01-01", "2024-12-31"),
        (OTHER, {"ALLSKY_SFC_SW_DWN"}, "2020-02-28", "2020-03-01"),
        (OTHER, {"T2M"}, "2015-01-01", "2024-12-31"),  # parameter not stored
        ("Atlantis", {"T2M"}, "2015-01-01", "2015-01-31"),  # place not stored
        (PLACE, {"T2M"}, "2016-01-01", "2015-01-01"),  # empty range
    ]
    for _ in range(40):
        first = date(rng.randint(2014, 2025), rng.randint(1, 12), rng.randint(1, 28))
        last = date(rng.randint(first.year, 2025), rng.randint(1, 12), 28)
        codes = set(rng.sample(ALL_CODES, rng.randint(1, 3)))
        place = rng.choice([PLACE, OTHER, "Atlantis"])
        filters.append((place, codes, first.isoformat(), last.isoformat()))

    for place, codes, first, last in filters:
        indexed = list(store_rows(data_path, version, place, codes, first, last))
        scanned = list(scan_store_rows(data_path, place, codes, first, last))
        assert indexed == scanned
        assert [list(row) for row in indexed] == [list(row) for row in scanned]
    assert nindex.index_stats()["builds"] == 1


@pytest.mark.parametrize(
    "call",
    [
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
    ],
)
def test_tool_results_are_identical_with_and_without_the_index(
    store, monkeypatch, call
):
    monkeypatch.setenv(nindex.INDEX_ENV, "off")
    old = call(store)
    assert nindex.index_stats()["builds"] == 0
    monkeypatch.delenv(nindex.INDEX_ENV)
    new = call(store)
    assert nindex.index_stats()["builds"] == 1
    assert json.dumps(new, sort_keys=True) == json.dumps(old, sort_keys=True)
    assert new == old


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
    ],
)
def test_errors_are_identical_with_and_without_the_index(
    store, monkeypatch, call, error
):
    monkeypatch.setenv(nindex.INDEX_ENV, "off")
    with pytest.raises(error) as old:
        call(store)
    monkeypatch.delenv(nindex.INDEX_ENV)
    with pytest.raises(error) as new:
        call(store)
    assert str(new.value) == str(old.value)


# ------------------------------------------------------- once per data version


def test_index_is_built_once_and_reused_for_every_call(store):
    for _ in range(5):
        _daily(store)
        seasonal_cycle(PLACE, "solar_irradiance_all_sky", 2015, 2024, store)
    stats = nindex.index_stats()
    assert stats["builds"] == 1
    assert stats["hits"] == 9
    assert stats["cached_versions"] == 1


def test_a_new_store_version_invalidates_the_index(store):
    before = _daily(store, "2016-02-01", "2016-02-03")
    assert before["dataset_version"] == "nasa-power-analysis-test"
    assert before["parameter_series"][0]["values"][0][1] != 99.5

    rows = []
    for day in (date(2016, 2, 1), date(2016, 2, 2), date(2016, 2, 3)):
        rows.append(_row(PLACE, "ALLSKY_SFC_SW_DWN", day, 99.5))
        rows.append(_row(PLACE, "T2M", day, -1.25))
    _publish(store, "nasa-power-analysis-next", rows)

    after = _daily(store, "2016-02-01", "2016-02-03")
    assert after["dataset_version"] == "nasa-power-analysis-next"
    assert [v[1] for v in after["parameter_series"][0]["values"]] == [99.5] * 3
    assert [v[1] for v in after["parameter_series"][1]["values"]] == [-1.25] * 3
    stats = nindex.index_stats()
    assert stats["builds"] == 2
    assert stats["cached_versions"] == 1  # the old version was dropped


def test_a_data_file_changed_in_place_is_indexed_again(store):
    with pytest.raises(NasaPowerRequestError):
        get_daily_records(
            "Nairobi, Kenya",
            ["air_temperature_mean"],
            "2016-01-01",
            "2016-01-01",
            store,
        )
    data_path, _ = _data_path(store)
    with data_path.open("a", newline="", encoding="utf-8") as handle:
        csv.DictWriter(handle, fieldnames=COLUMNS).writerow(
            _row("Nairobi, Kenya", "T2M", date(2016, 1, 1), 20.0)
        )
    series = get_daily_records(
        "Nairobi, Kenya", ["air_temperature_mean"], "2016-01-01", "2016-01-01", store
    )
    assert series["parameter_series"][0]["values"][0][1] == 20.0
    assert nindex.index_stats()["builds"] == 2


def test_index_can_be_turned_off(store, monkeypatch):
    monkeypatch.setenv(nindex.INDEX_ENV, "off")
    _daily(store)
    assert nindex.index_stats()["builds"] == 0


def test_a_read_error_is_raised_and_not_cached(store, monkeypatch):
    real_build = nindex.StoreIndex.build
    calls = []

    def flaky(data_path):
        calls.append(data_path)
        if len(calls) == 1:
            raise OSError("simulated transient read failure")
        return real_build(data_path)

    monkeypatch.setattr(nindex.StoreIndex, "build", staticmethod(flaky))
    with pytest.raises(NasaPowerDataError, match="could not be read"):
        _daily(store)
    assert nindex.index_stats()["cached_versions"] == 0
    assert _daily(store)["dataset_version"] == "nasa-power-analysis-test"
    assert len(calls) == 2


def test_an_irregular_file_falls_back_to_the_old_scan(store, monkeypatch):
    data_path, version = _data_path(store)
    with data_path.open("a", encoding="utf-8") as handle:
        handle.write("short,row\n")  # wrong number of fields
    assert nindex.StoreIndex.build(data_path) is None
    expected = list(
        scan_store_rows(data_path, PLACE, {"T2M"}, "2016-01-01", "2016-01-31")
    )
    assert (
        list(store_rows(data_path, version, PLACE, {"T2M"}, "2016-01-01", "2016-01-31"))
        == expected
    )
    monkeypatch.setenv(nindex.INDEX_ENV, "off")
    old = _daily(store)
    monkeypatch.delenv(nindex.INDEX_ENV)
    assert _daily(store) == old


def test_index_is_compact(store):
    data_path, _ = _data_path(store)
    index = nindex.StoreIndex.build(data_path)
    assert index.rows == 3653 * 3
    assert index.places() == (PLACE, OTHER)
    # small integer codes per row, not one dictionary per row
    assert index.memory_bytes() < 120 * index.rows


# ------------------------------------------------------------- result cache


def _identity(version):
    return lambda: ("v", version)


def test_result_cache_is_off_by_default():
    computed = []
    for _ in range(3):
        nindex.RESULT_CACHE.get_or_compute(
            "tool", "1", {"a": 1}, _identity(1), lambda: computed.append(1) or {}
        )
    assert len(computed) == 3
    assert len(nindex.RESULT_CACHE) == 0


def test_result_cache_hits_return_independent_copies(monkeypatch):
    monkeypatch.setenv(nindex.RESULT_CACHE_ENV, "4")
    cache, computed = nindex.RESULT_CACHE, []

    def compute():
        computed.append(1)
        return {"values": [1.5, 2.5]}

    first = cache.get_or_compute("t", "1", {"b": [1, 2]}, _identity(1), compute)
    first["values"].append("mutated")
    second = cache.get_or_compute("t", "1", {"b": [1, 2]}, _identity(1), compute)
    assert second == {"values": [1.5, 2.5]}
    assert (cache.hits, cache.misses, len(computed)) == (1, 1, 1)


@pytest.mark.parametrize(
    "changed",
    [
        {"tool": "other"},
        {"version": "2"},
        {"identity": _identity(2)},
        {"arguments": {"b": [2, 1]}},  # list order changes the output order
    ],
)
def test_result_cache_key_has_tool_version_data_version_and_arguments(
    monkeypatch, changed
):
    monkeypatch.setenv(nindex.RESULT_CACHE_ENV, "8")
    base = {
        "tool": "t",
        "version": "1",
        "arguments": {"b": [1, 2]},
        "identity": _identity(1),
    }
    computed = []

    def call(spec):
        return nindex.RESULT_CACHE.get_or_compute(
            spec["tool"],
            spec["version"],
            spec["arguments"],
            spec["identity"],
            lambda: computed.append(1) or {},
        )

    call(base)
    call({**base, **changed})
    assert len(computed) == 2


def test_result_cache_normalises_argument_order(monkeypatch):
    monkeypatch.setenv(nindex.RESULT_CACHE_ENV, "8")
    computed = []
    for arguments in ({"a": 1, "b": 2}, {"b": 2, "a": 1}):
        nindex.RESULT_CACHE.get_or_compute(
            "t", "1", arguments, _identity(1), lambda: computed.append(1) or {}
        )
    assert len(computed) == 1


def test_result_cache_never_stores_failures(monkeypatch):
    monkeypatch.setenv(nindex.RESULT_CACHE_ENV, "8")
    attempts = []

    def flaky():
        attempts.append(1)
        if len(attempts) == 1:
            raise NasaPowerDataError("transient")
        return {"ok": True}

    with pytest.raises(NasaPowerDataError):
        nindex.RESULT_CACHE.get_or_compute("t", "1", {}, _identity(1), flaky)
    assert len(nindex.RESULT_CACHE) == 0
    assert nindex.RESULT_CACHE.get_or_compute("t", "1", {}, _identity(1), flaky) == {
        "ok": True
    }
    assert len(attempts) == 2


def test_result_cache_skips_a_result_from_a_version_published_mid_call(monkeypatch):
    monkeypatch.setenv(nindex.RESULT_CACHE_ENV, "8")
    versions = iter([1, 2])
    nindex.RESULT_CACHE.get_or_compute(
        "t", "1", {}, lambda: ("v", next(versions)), lambda: {"x": 1}
    )
    assert len(nindex.RESULT_CACHE) == 0


def test_result_cache_is_bounded(monkeypatch):
    monkeypatch.setenv(nindex.RESULT_CACHE_ENV, "2")
    for n in range(5):
        nindex.RESULT_CACHE.get_or_compute("t", "1", {"n": n}, _identity(1), dict)
    assert len(nindex.RESULT_CACHE) == 2


@pytest.mark.parametrize(
    "raw, size", [("", 0), ("0", 0), ("16", 16), ("-3", 0), ("x", 0), ("99999", 4096)]
)
def test_result_cache_size_setting(raw, size):
    assert nindex.result_cache_size({nindex.RESULT_CACHE_ENV: raw}) == size


def test_server_caches_successes_and_not_errors(store, monkeypatch):
    import src.mcp.server as server_module

    monkeypatch.setenv("NASA_POWER_STORE", str(store))
    monkeypatch.setenv(nindex.RESULT_CACHE_ENV, "16")
    arguments = {
        "place": PLACE,
        "parameter": "solar_irradiance_all_sky",
        "start_year": 2015,
        "end_year": 2024,
    }

    def call(args):
        return asyncio.run(
            server_module.server.call_tool(
                "get_nasa_power_seasonal_cycle_at_location", args
            )
        )

    first, second = call(arguments), call(arguments)
    assert first.is_error is second.is_error is False
    assert first.structured_content == second.structured_content
    assert nindex.RESULT_CACHE.hits == 1

    monkeypatch.setenv(nindex.RESULT_CACHE_ENV, "0")
    assert call(arguments).structured_content == first.structured_content

    monkeypatch.setenv(nindex.RESULT_CACHE_ENV, "16")
    too_long = {**arguments, "start_year": 2016, "end_year": 2025}
    for _ in range(2):
        result = call(too_long)
        assert result.structured_content["reason"] == "temporal_not_available"
    assert len(nindex.RESULT_CACHE) == 1
