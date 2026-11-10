"""Tests for the NASA POWER update workflow (01A-99).

A fake API stands in for NASA POWER, so the tests need no network. It answers
the same URLs the workflow builds and can be told which days each parameter has
been "published" through, or to misbehave in a specific way.
"""

import hashlib
import io
import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

import pytest

from src.preprocessing import nasa_power_update as npu
from src.schema.output_record import validate_record

PARAMS = ["T2M", "ALLSKY_SFC_SW_DWN", "ALLSKY_SFC_SW_DNI"]
START = date(2026, 9, 1)


class FakePower:
    """Deterministic stand-in for the Daily API."""

    def __init__(self, published):
        self.published = dict(published)  # parameter -> last published date
        self.calls = []
        self.status = 200
        self.mutate = None  # function(payload) applied before returning
        self.fail_place = None
        self.offset = 0.0  # added to every value, to simulate a revision

    def value(self, name, day, lat):
        base = {
            "T2M": 15.0,
            "ALLSKY_SFC_SW_DWN": 4.0,
            "ALLSKY_SFC_SW_DNI": 5.0,
            "GWETTOP": 0.5,
        }
        return round(base[name] + day.day / 100 + lat / 1000 + self.offset, 4)

    def __call__(self, url):
        self.calls.append(url)
        query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        lat, lon = float(query["latitude"][0]), float(query["longitude"][0])
        if self.status != 200 or self.fail_place == (lat, lon):
            return 500, b'{"detail": "server error"}'
        start = npu.parse_ymd(query["start"][0])
        end = npu.parse_ymd(query["end"][0])
        names = query["parameters"][0].split(",")
        days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
        payload = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [round(lon, 3), round(lat, 3), 100.0],
            },
            "properties": {
                "parameter": {
                    n: {
                        npu.ymd(d): (
                            self.value(n, d, lat)
                            if d <= self.published[n]
                            else npu.FILL_VALUE
                        )
                        for d in days
                    }
                    for n in names
                }
            },
            "header": {
                "title": "NASA/POWER Source Native Resolution Daily Data",
                "api": {"version": "v2.10.0", "name": "POWER Daily API"},
                "sources": ["FLASHFLUX", "GEOSIT"],
                "fill_value": npu.FILL_VALUE,
                "time_standard": "LST",
                "start": query["start"][0],
                "end": query["end"][0],
            },
            "messages": [],
            "parameters": {n: {"units": npu.PARAMETERS[n][1]} for n in names},
        }
        if self.mutate:
            self.mutate(payload)
        return 200, json.dumps(payload).encode()


@pytest.fixture
def places(tmp_path):
    path = tmp_path / "places.csv"
    path.write_text(
        "place,preset,query_lat,query_lon\n"
        '"Fairfax, VA (GMU)",virginia-cities,38.8304,-77.3078\n'
        '"Reykjavik, Iceland",use-case-cities,64.1466,-21.9426\n'
    )
    return path


@pytest.fixture
def api():
    # like the real API: meteorology is days behind, DNI is months behind
    return FakePower(
        {
            "T2M": date(2026, 9, 27),
            "ALLSKY_SFC_SW_DWN": date(2026, 9, 25),
            "ALLSKY_SFC_SW_DNI": date(2026, 6, 29),
        }
    )


def update(tmp_path, places, api, end, **kwargs):
    kwargs.setdefault("initial_start", None)
    return npu.run_update(
        store=tmp_path / "store",
        places_file=places,
        parameters=PARAMS,
        end=end,
        fetch=api,
        pause=0,
        **kwargs,
    )


def first_load(tmp_path, places, api):
    return update(tmp_path, places, api, date(2026, 9, 30), initial_start=START)


def data_digest(store):
    pointer = npu.read_pointer(store)
    data = (store / pointer["data_path"]).read_bytes()
    return pointer["dataset_version"], hashlib.sha256(data).hexdigest()


def test_first_load_publishes_and_records_latest_validated_dates(tmp_path, places, api):
    record = first_load(tmp_path, places, api)
    store = tmp_path / "store"
    pointer = npu.read_pointer(store)

    assert record["outcome"] == "published"
    assert record["validation_status"] == "passed"
    # per-parameter latest validated date; DNI has nothing published yet
    assert pointer["latest_validated_date"] == {
        "T2M": "2026-09-27",
        "ALLSKY_SFC_SW_DWN": "2026-09-25",
        "ALLSKY_SFC_SW_DNI": None,
    }
    rows = npu.read_current(store)
    assert len(rows) == 2 * (27 + 25)  # two places; no rows past a watermark
    assert all(r["status"] == "available" for r in rows)
    assert pointer["sha256"] == data_digest(store)[1]
    assert record["counts"]["not_yet_published"] == 2 * (3 + 5 + 30)


def test_update_requests_only_the_new_range_and_appends(tmp_path, places, api):
    first_load(tmp_path, places, api)
    store = tmp_path / "store"
    old_version, _ = data_digest(store)

    api.published.update(T2M=date(2026, 9, 30), ALLSKY_SFC_SW_DWN=date(2026, 9, 28))
    api.calls.clear()
    record = update(tmp_path, places, api, date(2026, 10, 3))

    assert record["outcome"] == "published"
    assert record["previous_version"] == old_version
    assert record["counts"]["new"] == 2 * (3 + 3)
    assert record["latest_validated_date_after"]["T2M"] == "2026-09-30"
    rows = npu.read_current(store)
    assert len({npu.key_of(r) for r in rows}) == len(rows) == 2 * (30 + 28)
    # the earlier version is kept, not overwritten
    assert (store / "versions" / old_version / npu.DATA_FILE).exists()
    assert len(api.calls) == 2  # one request per place, built by the workflow


def test_no_update_when_nothing_new_is_published(tmp_path, places, api):
    first_load(tmp_path, places, api)
    store = tmp_path / "store"
    before = data_digest(store)

    record = update(tmp_path, places, api, date(2026, 10, 1))

    assert record["outcome"] == "no_update"
    assert record["counts"]["new"] == 0
    assert data_digest(store) == before
    assert record["current_version"] == before[0]


def test_no_requests_when_already_up_to_date(tmp_path, places, api):
    api.published = {name: date(2026, 9, 30) for name in PARAMS}
    first_load(tmp_path, places, api)
    api.calls.clear()

    record = update(tmp_path, places, api, date(2026, 9, 30))

    assert record["outcome"] == "no_update"
    assert record["reason"] == "already up to date"
    assert api.calls == []


def test_duplicates_are_skipped_not_appended(tmp_path, places, api):
    first_load(tmp_path, places, api)
    store = tmp_path / "store"
    # DNI is still unpublished, so the next run re-requests the same days
    api.published["T2M"] = date(2026, 9, 28)
    record = update(tmp_path, places, api, date(2026, 10, 1))

    assert record["counts"]["new"] == 2
    assert record["counts"]["duplicates_skipped"] == 2 * (27 + 25)
    rows = npu.read_current(store)
    assert len({npu.key_of(r) for r in rows}) == len(rows)


def test_duplicate_observations_in_a_batch_are_rejected():
    row = {"place": "A", "parameter": "T2M", "date": "2026-09-01"}
    row.update(value=1.0, status="available")
    with pytest.raises(npu.UpdateError, match="duplicate observations"):
        npu.merge([], [row, dict(row)], ["T2M"])


def test_http_failure_leaves_the_validated_dataset_untouched(tmp_path, places, api):
    first_load(tmp_path, places, api)
    store = tmp_path / "store"
    before = data_digest(store)
    api.published["T2M"] = date(2026, 9, 30)
    api.status = 500

    record = update(tmp_path, places, api, date(2026, 10, 3))

    assert record["outcome"] == "failed"
    assert record["validation_status"] == "failed"
    assert record["requests"][0]["problems"] == ["HTTP 500"]
    assert data_digest(store) == before
    assert not (store / "staging").exists()
    assert not (store / "update.lock").exists()
    assert len(list((store / "versions").iterdir())) == 1


def test_error_while_writing_leaves_the_validated_dataset_untouched(
    tmp_path, places, api, monkeypatch
):
    first_load(tmp_path, places, api)
    store = tmp_path / "store"
    before = data_digest(store)
    api.published["T2M"] = date(2026, 9, 30)

    def disk_full(path, rows):
        path.write_text("partial")
        raise OSError("No space left on device")

    monkeypatch.setattr(npu, "write_rows", disk_full)
    record = update(tmp_path, places, api, date(2026, 10, 3))

    assert record["outcome"] == "failed"
    assert "No space left" in record["reason"]
    assert data_digest(store) == before
    assert not (store / "staging").exists()
    assert len(list((store / "versions").iterdir())) == 1


def test_incomplete_retrieval_publishes_nothing(tmp_path, places, api):
    """One place failing means no place is updated (all-or-nothing)."""
    first_load(tmp_path, places, api)
    store = tmp_path / "store"
    before = data_digest(store)
    api.published["T2M"] = date(2026, 9, 30)
    api.fail_place = (64.1466, -21.9426)

    record = update(tmp_path, places, api, date(2026, 10, 3))

    assert record["outcome"] == "failed"
    assert [r["validation"] for r in record["requests"]] == ["passed", "failed"]
    assert data_digest(store) == before


def _wrong_unit(p):
    p["parameters"]["T2M"]["units"] = "K"


def _missing_parameter(p):
    del p["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"]


def _missing_day(p):
    series = p["properties"]["parameter"]["T2M"]
    del series[next(iter(series))]


def _wrong_location(p):
    p["geometry"]["coordinates"][1] += 1.0


def _text_value(p):
    series = p["properties"]["parameter"]["T2M"]
    series[next(iter(series))] = "n/a"


def _impossible_value(p):
    series = p["properties"]["parameter"]["T2M"]
    series[next(iter(series))] = 500.0


def _other_fill_value(p):
    p["header"]["fill_value"] = -9999.0


def _no_header(p):
    del p["header"]


@pytest.mark.parametrize(
    "mutate,expected",
    [
        (_wrong_unit, "unit 'K'"),
        (_missing_parameter, "parameter missing"),
        (_missing_day, "dates do not match"),
        (_wrong_location, "is not the requested"),
        (_text_value, "is not a number"),
        (_impossible_value, "outside"),
        (_other_fill_value, "fill_value"),
        (_no_header, "header missing"),
    ],
)
def test_invalid_responses_are_rejected_and_nothing_is_published(
    tmp_path, places, api, mutate, expected
):
    api.mutate = mutate
    record = first_load(tmp_path, places, api)
    store = tmp_path / "store"

    assert record["outcome"] == "failed"
    assert expected in " ".join(record["requests"][0]["problems"])
    assert npu.read_pointer(store) is None
    assert not (store / "versions").exists()


def test_non_json_response_is_rejected(tmp_path, places):
    record = first_load(tmp_path, places, lambda url: (200, b"<html>oops</html>"))
    assert record["outcome"] == "failed"
    assert record["requests"][0]["problems"] == ["response is not JSON"]


def test_fill_values_become_unavailable_never_zero(tmp_path, places, api):
    def gap(payload):
        payload["properties"]["parameter"]["T2M"]["20260910"] = npu.FILL_VALUE

    api.mutate = gap
    first_load(tmp_path, places, api)
    rows = npu.read_current(tmp_path / "store")
    gaps = [r for r in rows if r["parameter"] == "T2M" and r["date"] == "2026-09-10"]

    assert len(gaps) == 2
    for row in gaps:
        assert row["value"] is None
        assert (row["status"], row["reason"]) == ("unavailable", "source_fill_value")


def test_refresh_window_records_provider_revisions(tmp_path, places, api):
    first_load(tmp_path, places, api)
    store = tmp_path / "store"
    api.offset = 0.5  # NASA reprocessed its provisional values

    kept = update(tmp_path, places, api, date(2026, 9, 30))
    assert kept["outcome"] == "no_update"  # validated values are not touched

    revised = update(tmp_path, places, api, date(2026, 9, 30), refresh_days=5)
    assert revised["outcome"] == "published"
    assert revised["counts"]["revised"] == 2 * (5 + 5)
    rows = npu.read_current(store)
    assert len({npu.key_of(r) for r in rows}) == len(rows)


def test_run_record_holds_the_retrieval_metadata(tmp_path, places, api):
    record = first_load(tmp_path, places, api)
    saved = json.loads(
        (tmp_path / "store" / "runs" / f"{record['run_id']}.json").read_text()
    )
    request = saved["requests"][0]

    assert saved["source"]["name"] == "NASA POWER Daily API"
    assert saved["requested_range"] == {"start": "20260901", "end": "20260930"}
    assert saved["validation_status"] == "passed"
    assert request["parameters"] == PARAMS
    assert "community=RE" in request["url"] and "time-standard=LST" in request["url"]
    assert request["retrieved_at"].endswith("Z")
    assert len(request["sha256"]) == 64
    assert request["validation"] == "passed"
    assert request["api_version"] == "v2.10.0"


def test_a_running_update_blocks_a_second_one(tmp_path, places, api):
    store = tmp_path / "store"
    store.mkdir()
    (store / "update.lock").write_text("other run\n")

    record = first_load(tmp_path, places, api)

    assert record["outcome"] == "failed"
    assert "another update is running" in record["reason"]
    assert (store / "update.lock").exists()  # the other run's lock is not removed
    assert api.calls == []


def test_first_run_needs_a_start_date(tmp_path, places, api):
    record = update(tmp_path, places, api, date(2026, 9, 30))
    assert record["outcome"] == "failed"
    assert "--initial-start" in record["reason"]


def test_stored_rows_convert_to_valid_adr_0002_records(tmp_path, places, api):
    def gap(payload):
        payload["properties"]["parameter"]["T2M"]["20260910"] = npu.FILL_VALUE

    api.mutate = gap
    first_load(tmp_path, places, api)
    store = tmp_path / "store"
    version = npu.read_pointer(store)["dataset_version"]

    for row in npu.read_current(store):
        record = npu.to_output_record(row, version)
        assert validate_record(record) == [], record["record_id"]
        assert record["source_id"] == "nasa_power"
        assert record["temporal_interpretation"] == "recent_provisional"


def test_requests_are_split_by_calendar_year():
    chunks = npu.year_chunks(date(2025, 12, 30), date(2026, 1, 2))
    assert chunks == [
        (date(2025, 12, 30), date(2025, 12, 31)),
        (date(2026, 1, 1), date(2026, 1, 2)),
    ]


def test_current_group_is_not_re_requested_while_another_lags(tmp_path, places):
    """RE is current, AG is months behind: only the AG request is repeated."""
    api = FakePower({"T2M": date(2026, 9, 30), "GWETTOP": date(2026, 6, 29)})
    params = ["T2M", "GWETTOP"]
    first = npu.run_update(
        store=tmp_path / "store",
        places_file=places,
        parameters=params,
        end=date(2026, 9, 30),
        initial_start=START,
        fetch=api,
        pause=0,
    )
    assert first["outcome"] == "published"
    assert first["requested_range_by_community"].keys() == {"AG", "RE"}
    api.calls.clear()

    again = npu.run_update(
        store=tmp_path / "store",
        places_file=places,
        parameters=params,
        end=date(2026, 9, 30),
        fetch=api,
        pause=0,
    )

    assert again["outcome"] == "no_update"
    assert list(again["requested_range_by_community"]) == ["AG"]
    assert again["requested_range"] == {"start": "20260901", "end": "20260930"}
    assert len(api.calls) == 2  # one AG request per place, no RE request
    assert all("community=AG" in url for url in api.calls)


def test_revisions_outside_the_refresh_window_are_counted_not_hidden(
    tmp_path, places, api
):
    first_load(tmp_path, places, api)
    store = tmp_path / "store"
    before = data_digest(store)
    api.offset = 0.5  # the provider now reports different values for old days

    record = update(tmp_path, places, api, date(2026, 9, 30))

    assert record["outcome"] == "no_update"
    assert record["counts"]["duplicates_skipped"] == 0
    assert record["counts"]["revision_ignored"] == 2 * (27 + 25)
    keys = record["counts"]["revision_ignored_keys"]
    assert len(keys) == 50 and keys[0][1] in PARAMS
    assert data_digest(store) == before


class _Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _http_error(code):
    return urllib.error.HTTPError("http://x", code, "err", {}, io.BytesIO(b"busy"))


def test_http_fetch_retries_connection_errors_then_succeeds(monkeypatch):
    attempts = []

    def urlopen(url, timeout):
        attempts.append(url)
        if len(attempts) < 3:
            raise urllib.error.URLError("connection reset")
        return _Response(b"ok")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(npu.time, "sleep", lambda seconds: None)

    assert npu.http_fetch("http://x") == (200, b"ok")
    assert len(attempts) == 3


def test_http_fetch_returns_503_after_bounded_retries(monkeypatch):
    attempts = []

    def urlopen(url, timeout):
        attempts.append(url)
        raise _http_error(503)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(npu.time, "sleep", lambda seconds: None)

    assert npu.http_fetch("http://x") == (503, b"busy")
    assert len(attempts) == 3  # retried, then reported rather than raised


def test_http_fetch_does_not_retry_client_errors(monkeypatch):
    attempts = []

    def urlopen(url, timeout):
        attempts.append(url)
        raise _http_error(404)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(npu.time, "sleep", lambda seconds: None)

    assert npu.http_fetch("http://x") == (404, b"busy")
    assert len(attempts) == 1


# ---------------------------------------------------------
# Version-controlled configuration and retention (01A-109)
# ---------------------------------------------------------

SPRINT3_CONFIG = npu.ROOT / "config" / "nasa_power_sprint3.json"
# the bounded set approved in docs/eda/nasa_power/01A-107_bounded_parameter_set.md
APPROVED = {
    "ALLSKY_SFC_SW_DWN",
    "T2M",
    "PRECTOTCORR",
    "CLRSKY_SFC_SW_DWN",
    "CLOUD_AMT",
    "T2M_MAX",
    "T2M_MIN",
}


def test_sprint3_configuration_is_the_approved_decision():
    settings = npu.load_config(SPRINT3_CONFIG)

    assert set(settings["parameters"]) == APPROVED
    # one community means one request per place and year
    assert {npu.PARAMETERS[p][0] for p in settings["parameters"]} == {"RE"}
    assert settings["initial_start"] == date(2001, 1, 1)
    assert settings["keep_versions"] >= 1
    assert settings["store"].is_relative_to(npu.ROOT / "data" / "processed")
    assert settings["store"] != npu.DEFAULT_STORE  # the Sprint 2 store starts in 2026
    assert len(npu.read_places(settings["places"])) == 26


@pytest.mark.parametrize(
    "content,expected",
    [
        ('{"parameter": ["T2M"]}', "unknown configuration keys"),
        ('{"parameters": ["T2M", "NOT_A_PARAMETER"]}', "unknown parameters"),
        ('{"parameters": ["T2M", "T2M"]}', "duplicates"),
        ('{"parameters": []}', "non-empty list"),
        ('{"initial_start": "20010101"}', "not YYYY-MM-DD"),
        ('{"keep_versions": 0}', "1 or more"),
        ('{"store": ""}', "must be a path"),
        ('["T2M"]', "not a JSON object"),
        ("{not json", "cannot read configuration"),
    ],
)
def test_configuration_mistakes_are_rejected(tmp_path, content, expected):
    path = tmp_path / "config.json"
    path.write_text(content)
    with pytest.raises(npu.UpdateError, match=expected):
        npu.load_config(path)


def test_missing_configuration_file_is_an_error(tmp_path):
    with pytest.raises(npu.UpdateError, match="cannot read configuration"):
        npu.load_config(tmp_path / "absent.json")


def _capture_run(monkeypatch):
    seen = {}

    def run_update(**kwargs):
        seen.update(kwargs)
        return {"run_id": "r0", "outcome": "no_update", "current_version": None}

    monkeypatch.setattr(npu, "run_update", run_update)
    return seen


def test_command_line_reads_the_configuration_and_flags_win(monkeypatch, tmp_path):
    seen = _capture_run(monkeypatch)

    assert npu.main(["--config", str(SPRINT3_CONFIG)]) == 0
    assert set(seen["parameters"]) == APPROVED
    assert seen["initial_start"] == date(2001, 1, 1)
    assert seen["store"] == npu.ROOT / "data" / "processed" / "nasa_power_sprint3"
    assert seen["keep_versions"] == 5

    other = tmp_path / "elsewhere"
    arguments = ["--config", str(SPRINT3_CONFIG), "--store", str(other)]
    arguments += ["--parameters", "T2M", "--keep-versions", "2"]
    assert npu.main(arguments) == 0
    assert seen["store"] == other
    assert seen["parameters"] == ["T2M"]
    assert seen["keep_versions"] == 2


def test_command_line_without_a_configuration_keeps_the_defaults(monkeypatch):
    seen = _capture_run(monkeypatch)

    assert npu.main([]) == 0
    assert seen["store"] == npu.DEFAULT_STORE
    assert seen["places_file"] == npu.DEFAULT_PLACES
    assert seen["parameters"] is None  # all fifteen
    assert seen["initial_start"] is None
    assert seen["keep_versions"] is None  # every version is kept


def test_a_bad_configuration_fails_the_command(tmp_path, capsys):
    path = tmp_path / "config.json"
    path.write_text('{"parameters": ["NOT_A_PARAMETER"]}')

    assert npu.main(["--config", str(path)]) == 1
    assert "unknown parameters" in capsys.readouterr().out


def _publish_three_versions(tmp_path, places, api, **kwargs):
    records = [first_load(tmp_path, places, api)]
    for day in (28, 29):
        api.published["T2M"] = date(2026, 9, day)
        records.append(update(tmp_path, places, api, date(2026, 9, 30), **kwargs))
    assert [r["outcome"] for r in records] == ["published"] * 3
    return records


def test_every_version_is_kept_by_default(tmp_path, places, api):
    records = _publish_three_versions(tmp_path, places, api)
    kept = {p.name for p in (tmp_path / "store" / "versions").iterdir()}

    assert kept == {r["new_version"] for r in records}
    assert "versions_removed" not in records[-1]


def test_old_versions_are_pruned_but_never_the_current_one(tmp_path, places, api):
    records = _publish_three_versions(tmp_path, places, api, keep_versions=2)
    store = tmp_path / "store"
    kept = {p.name for p in (store / "versions").iterdir()}
    current = npu.read_pointer(store)["dataset_version"]

    assert kept == {records[1]["new_version"], records[2]["new_version"]}
    assert current == records[2]["new_version"]
    assert records[2]["versions_removed"] == [records[0]["new_version"]]
    assert len(npu.read_current(store)) == records[2]["dataset_rows"]
    # the removal is recorded, so a deleted version can still be accounted for
    run = json.loads((store / "runs" / f"{records[2]['run_id']}.json").read_text())
    assert run["versions_removed"] == [records[0]["new_version"]]


def test_a_failed_run_prunes_nothing(tmp_path, places, api):
    records = _publish_three_versions(tmp_path, places, api)
    store = tmp_path / "store"
    before = {p.name for p in (store / "versions").iterdir()}

    api.status = 500
    api.published["T2M"] = date(2026, 9, 30)
    failed = update(tmp_path, places, api, date(2026, 9, 30), keep_versions=1)

    assert failed["outcome"] == "failed"
    assert {p.name for p in (store / "versions").iterdir()} == before
    assert npu.read_pointer(store)["dataset_version"] == records[-1]["new_version"]


@pytest.mark.parametrize("value", ["-1", "0", "1.5", "many"])
def test_command_line_rejects_a_keep_versions_below_one(
    tmp_path, places, api, capsys, value
):
    _publish_three_versions(tmp_path, places, api)
    store = tmp_path / "store"
    before = {p.name for p in (store / "versions").iterdir()}

    with pytest.raises(SystemExit) as stopped:
        npu.main(["--store", str(store), "--keep-versions", value])

    assert stopped.value.code == 2  # argparse usage error, before any run
    assert "not a whole number >= 1" in capsys.readouterr().err
    assert {p.name for p in (store / "versions").iterdir()} == before
    assert len(before) == 3


@pytest.mark.parametrize("keep", [-1, 0, True, 1.5])
def test_a_keep_versions_below_one_never_deletes_anything(tmp_path, places, api, keep):
    records = _publish_three_versions(tmp_path, places, api)
    store = tmp_path / "store"
    before = {p.name for p in (store / "versions").iterdir()}

    with pytest.raises(ValueError, match="1 or more"):
        npu.prune_versions(store, keep)

    # a run refuses the value before it requests or publishes anything
    api.published["T2M"] = date(2026, 9, 30)
    api.calls.clear()
    with pytest.raises(npu.UpdateError, match="keep_versions"):
        update(tmp_path, places, api, date(2026, 9, 30), keep_versions=keep)

    assert api.calls == []
    assert {p.name for p in (store / "versions").iterdir()} == before
    assert npu.read_pointer(store)["dataset_version"] == records[-1]["new_version"]


def test_command_line_keep_versions_wins_over_the_configuration(monkeypatch):
    seen = _capture_run(monkeypatch)

    assert npu.main(["--config", str(SPRINT3_CONFIG), "--keep-versions", "1"]) == 0
    assert seen["keep_versions"] == 1


def test_a_long_initial_load_can_be_staged_with_end(tmp_path, places, api):
    def observations(store):
        return [
            (r["place"], r["parameter"], r["date"], r["value"], r["status"])
            for r in npu.read_current(store)
        ]

    first_load(tmp_path / "one", places, api)

    staged = tmp_path / "staged"
    stages = [date(2026, 9, 10), date(2026, 9, 20), date(2026, 9, 30)]
    outcomes = [
        update(staged, places, api, end, initial_start=START)["outcome"]
        for end in stages
    ]

    assert outcomes == ["published"] * 3
    assert observations(staged / "store") == observations(tmp_path / "one" / "store")


# --------------------------------------------------------------------------- #
# Optional SQLite file of a published version (draft card after 01A-219)
# --------------------------------------------------------------------------- #


def test_sqlite_file_is_not_built_unless_asked(tmp_path, places, api):
    first_load(tmp_path, places, api)
    store = tmp_path / "store"
    assert not list(store.rglob("*.sqlite*"))


def test_build_sqlite_publishes_the_version_with_its_sqlite_file(tmp_path, places, api):
    from src.mcp import nasa_power_sqlite

    record = update(
        tmp_path, places, api, date(2026, 9, 30), initial_start=START, build_sqlite=True
    )
    store = tmp_path / "store"
    pointer = npu.read_pointer(store)
    data_path = store / pointer["data_path"]
    assert record["outcome"] == "published"

    report = nasa_power_sqlite.verify_sqlite(data_path, pointer["dataset_version"])
    assert report["ok"] is True
    assert report["rows"] == pointer["rows"] == len(npu.read_current(store))
    manifest = json.loads(
        nasa_power_sqlite.manifest_path(
            nasa_power_sqlite.sqlite_path(data_path)
        ).read_text()
    )
    assert manifest["source_csv_sha256"] == pointer["sha256"]
    assert not (store / "staging" / pointer["dataset_version"]).exists()


def test_failed_sqlite_build_publishes_nothing(tmp_path, places, api, monkeypatch):
    from src.mcp import nasa_power_sqlite

    first_load(tmp_path, places, api)
    store = tmp_path / "store"
    before = data_digest(store)

    def fail(*args, **kwargs):
        raise nasa_power_sqlite.SqliteBuildError("disk full")

    monkeypatch.setattr(nasa_power_sqlite, "build_sqlite", fail)
    api.published["T2M"] = date(2026, 9, 30)
    record = update(tmp_path, places, api, date(2026, 10, 3), build_sqlite=True)
    assert record["outcome"] == "failed"
    assert "SQLite" in record["reason"]
    assert data_digest(store) == before
    assert len(list((store / "versions").iterdir())) == 1


def test_build_sqlite_configuration_key(tmp_path):
    config = tmp_path / "config.json"
    config.write_text('{"build_sqlite": true}')
    assert npu.load_config(config)["build_sqlite"] is True
    config.write_text('{"build_sqlite": "yes"}')
    with pytest.raises(npu.UpdateError, match="build_sqlite"):
        npu.load_config(config)
