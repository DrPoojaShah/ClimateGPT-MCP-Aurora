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
