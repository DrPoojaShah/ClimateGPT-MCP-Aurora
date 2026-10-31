"""Negative and error-path tests outside the MCP transport (task 01A-135).

Covers record-schema combinations, NASA POWER failure handling and ClimateGPT
endpoint/tool-selection failures. NASA and ClimateGPT are replaced by local
fakes injected through the existing ``fetch``/``transport`` parameters and
``urllib.request.urlopen``; no network is used. Case IDs (N-xx) match
docs/testing/01A-135-negative-tests/README.md.
"""

import asyncio
import copy
import json
import math
import urllib.error
import urllib.request
from datetime import date

import pytest

from scripts.integration import climategpt_mcp_nl as nl
from src.preprocessing import nasa_power_update as npu
from src.schema.output_record import validate_record
from tests.unit.test_nasa_power_update import (
    PARAMS,
    START,
    FakePower,
    _http_error,
    _Response,
    data_digest,
    first_load,
    update,
)
from scripts.make_schema_samples import build_records

RECORDS = build_records()

# --------------------------------------------------------------------------- #
# Record schema: invalid status/reason/kind combinations (N-12)
# --------------------------------------------------------------------------- #


def _first(kind, status="available"):
    record = next(
        r for r in RECORDS if r["record_kind"] == kind and r["status"] == status
    )
    return copy.deepcopy(record)


@pytest.mark.parametrize(
    "kind, change, problem",
    [
        ("point_value", {"status": "unsupported", "reason": None}, "reason None"),
        (
            "point_value",
            {"status": "unsupported", "reason": "temporal_not_available"},
            "must have value null",
        ),
        (
            "point_value",
            {"status": "insufficient_data", "reason": "timeout", "value": None},
            "not valid for status insufficient_data",
        ),
        (
            "point_value",
            {"status": "error", "reason": "masked_in_bounds", "value": None},
            "not valid for status error",
        ),
        ("point_value", {"value": math.nan}, "finite numeric value"),
        ("point_value", {"value": True}, "not bool"),
        ("point_value", {"reason": "nonfinite"}, "must not carry a reason"),
        ("point_value", {"query_lat": None}, "needs query_lat"),
        ("point_value", {"record_kind": "forecast"}, "record_kind"),
        ("point_value", {"status": "partial"}, "status='partial'"),
        ("point_value", {"source_id": "era5"}, "source_id"),
        ("point_value", {"surprise": 1}, "unknown field surprise"),
        ("area_statistic", {"n_missing": 0}, "n_valid + n_missing"),
        ("area_statistic", {"coverage": 1.0}, "coverage must equal"),
        ("area_statistic", {"completeness": None}, "needs completeness"),
        ("comparison", {"operands": ["only-one"]}, "exactly two operands"),
        (
            "point_value",
            {"temporal_interpretation": "monthly_climatology", "month": None},
            "needs month",
        ),
    ],
)
def test_n12_invalid_record_combinations_are_rejected(kind, change, problem):
    record = _first(kind)
    record.update(change)
    problems = validate_record(record)
    assert any(problem in p for p in problems), problems


@pytest.mark.parametrize(
    "status, reason",
    [
        ("unsupported", "temporal_not_available"),
        ("insufficient_data", "too_few_periods"),
        ("insufficient_data", "below_agreed_threshold"),
        ("error", "timeout"),
        ("error", "invalid_coordinates"),
        ("unavailable", "outside_bounds"),
    ],
)
def test_n12_every_non_available_status_is_valid_with_null_and_a_reason(status, reason):
    record = _first("point_value")
    record.update(status=status, reason=reason, value=None)
    assert validate_record(record) == []


# --------------------------------------------------------------------------- #
# NASA POWER: timeout, rate limit, failure, provisional, bad input (N-13..N-18)
# --------------------------------------------------------------------------- #


def _no_sleep(monkeypatch):
    monkeypatch.setattr(npu.time, "sleep", lambda seconds: None)


def test_n13_rate_limit_429_is_retried_then_succeeds(monkeypatch):
    attempts = []

    def urlopen(url, timeout):
        attempts.append(url)
        if len(attempts) < 3:
            raise _http_error(429)
        return _Response(b"ok")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    _no_sleep(monkeypatch)
    assert npu.http_fetch("http://x") == (200, b"ok")
    assert len(attempts) == 3


def test_n13_persistent_rate_limit_is_reported_not_raised(monkeypatch):
    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda url, timeout: (_ for _ in ()).throw(_http_error(429)),
    )
    _no_sleep(monkeypatch)
    assert npu.http_fetch("http://x", attempts=2) == (429, b"busy")


def test_n14_timeout_after_bounded_retries_raises_update_error(monkeypatch):
    attempts = []
    pauses = []

    def urlopen(url, timeout):
        attempts.append(timeout)
        raise TimeoutError("timed out")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(npu.time, "sleep", pauses.append)
    with pytest.raises(npu.UpdateError, match="request failed"):
        npu.http_fetch("http://x", timeout=7, attempts=3, pause=2.0)
    assert attempts == [7, 7, 7]  # the configured timeout is passed every time
    assert pauses == [2.0, 4.0]  # linear back-off between attempts only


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
    return FakePower(
        {
            "T2M": date(2026, 9, 27),
            "ALLSKY_SFC_SW_DWN": date(2026, 9, 25),
            "ALLSKY_SFC_SW_DNI": date(2026, 6, 29),
        }
    )


def test_n15_timeout_mid_run_leaves_the_validated_dataset_untouched(
    tmp_path, places, api
):
    first_load(tmp_path, places, api)
    store = tmp_path / "store"
    before = data_digest(store)
    api.published["T2M"] = date(2026, 9, 30)

    def timing_out(url):
        raise npu.UpdateError("request failed: timed out")

    record = update(tmp_path, places, timing_out, date(2026, 10, 3))

    assert record["outcome"] == "failed"
    assert "timed out" in record["reason"]
    assert data_digest(store) == before
    assert not (store / "update.lock").exists()


def test_n16_provisional_sources_are_flagged(tmp_path, places, api):
    first_load(tmp_path, places, api)
    rows = npu.read_current(tmp_path / "store")
    assert rows and all(row["provisional"] for row in rows)


def test_n16_non_provisional_sources_are_not_flagged(tmp_path, places, api):
    api.mutate = lambda payload: payload["header"].update(sources=["MERRA2"])
    first_load(tmp_path, places, api)
    rows = npu.read_current(tmp_path / "store")
    assert rows and not any(row["provisional"] for row in rows)


@pytest.mark.parametrize(
    "lat, lon",
    [("95.0", "-77.3"), ("38.8", "-181"), ("nan", "0"), ("abc", "0"), ("", "0")],
)
def test_n17_invalid_place_coordinates_are_rejected_before_any_request(
    tmp_path, lat, lon
):
    path = tmp_path / "places.csv"
    path.write_text(f"place,preset,query_lat,query_lon\nBad,x,{lat},{lon}\n")
    calls = []
    record = npu.run_update(
        store=tmp_path / "store",
        places_file=path,
        parameters=PARAMS,
        initial_start=START,
        end=date(2026, 9, 30),
        fetch=lambda url: calls.append(url),
        pause=0,
    )
    assert record["outcome"] == "failed"
    assert "coordinates" in record["reason"]
    assert calls == []


def test_n18_duplicate_place_names_are_rejected(tmp_path):
    path = tmp_path / "places.csv"
    path.write_text("place,preset,query_lat,query_lon\nA,x,1,1\nA,x,2,2\n")
    with pytest.raises(npu.UpdateError, match="duplicate place"):
        npu.read_places(path)


def test_n18_update_with_a_corrupt_store_fails_without_publishing(
    tmp_path, places, api
):
    first_load(tmp_path, places, api)
    store = tmp_path / "store"
    pointer = npu.read_pointer(store)
    data = store / pointer["data_path"]
    lines = data.read_text().splitlines()
    data.write_text("\n".join(lines + [lines[1]]) + "\n")  # duplicate a stored row
    api.published["T2M"] = date(2026, 9, 30)

    record = update(tmp_path, places, api, date(2026, 10, 3))

    assert record["outcome"] == "failed"
    assert "duplicate" in record["reason"]
    assert npu.read_pointer(store) == pointer


# --------------------------------------------------------------------------- #
# ClimateGPT: endpoint failure and wrong tool selection (N-19..N-22)
# --------------------------------------------------------------------------- #

CASE = {
    "id": "NEG",
    "question": "What is the typical PVOUT in Fairfax?",
    "tools": [nl.AT_LOCATION],
    "values": [4.01],
}


def scripted(*steps):
    """Fake ClimateGPT transport replaying (diagnostic, response) steps."""
    replies = list(steps)
    sent = []

    def transport(url, key, payload, timeout):
        sent.append(payload)
        return replies.pop(0) if replies else replies_exhausted()

    def replies_exhausted():
        raise AssertionError("runner sent more requests than scripted")

    transport.sent = sent
    return transport


def ok(message):
    return {"outcome": "success", "http_status": 200}, {
        "choices": [{"message": message}]
    }


def tool_call(name, arguments, call_id="c1"):
    return {
        "role": "assistant",
        "tool_calls": [
            {
                "id": call_id,
                "type": "function",
                "function": {"name": name, "arguments": arguments},
            }
        ],
    }


def run(transport, case=CASE):
    _, records = asyncio.run(nl.run_questions("test-key", 5, [case], transport))
    return records[0]


@pytest.mark.parametrize(
    "diagnostic",
    [
        {"outcome": "timeout"},
        {"outcome": "http_error", "http_status": 429},
        {"outcome": "http_error", "http_status": 503},
        {"outcome": "invalid_json"},
        {"outcome": "connection_error"},
    ],
)
def test_n19_endpoint_failure_is_recorded_and_fails_the_question(diagnostic):
    # Since 01A-152 an endpoint failure is an "error" verdict, kept apart from
    # model failures, and it still never counts as a pass. A timeout is resent
    # once (01A-211), so it fails only when the retry times out too.
    steps = [(diagnostic, None)] * (2 if diagnostic["outcome"] == "timeout" else 1)
    record = run(scripted(*steps))
    assert record["error"] == diagnostic["outcome"]
    assert record["verdict"] == "error"
    assert record["reasons"] == [diagnostic["outcome"]]
    assert record["tool_calls"] == []
    assert "test-key" not in json.dumps(record)


@pytest.mark.parametrize(
    "message, failure",
    [
        (tool_call("get_nasa_power_daily", "{}"), "unknown_tool_selected"),
        (tool_call(nl.AT_LOCATION, "{not json"), "invalid_tool_arguments"),
        (tool_call(nl.AT_LOCATION, "[1, 2]"), "invalid_tool_arguments"),
        ({"tool_calls": "oops"}, "malformed_tool_calls"),
    ],
)
def test_n20_wrong_or_malformed_tool_selection_is_not_executed(message, failure):
    record = run(scripted(ok(message)))
    assert record["failure"] == failure
    assert record["tool_calls"] == []  # nothing reached the MCP server
    assert record["verdict"] == "fail"


def test_n21_non_canonical_place_reaches_mcp_as_an_explicit_error():
    record = run(
        scripted(
            ok(tool_call(nl.AT_LOCATION, json.dumps({"place": "Fairfax"}))),
            ok({"role": "assistant", "content": "Fairfax is not available."}),
        )
    )
    assert record["mcp_errors_seen"] == 1
    call = record["tool_calls"][0]
    assert call["mcp_is_error"] is True
    assert call["mcp_result"]["reason"] == "invalid_parameter"
    assert "expected_tool_never_succeeded:" + nl.AT_LOCATION in record["reasons"]


def test_n21_recovery_after_mcp_error_passes():
    record = run(
        scripted(
            ok(tool_call(nl.AT_LOCATION, json.dumps({"place": "Fairfax"}))),
            ok(
                tool_call(
                    nl.AT_LOCATION, json.dumps({"place": "Fairfax, VA (GMU)"}), "c2"
                )
            ),
            ok({"role": "assistant", "content": "Typical PVOUT is 4.01 kWh/kWp."}),
        )
    )
    assert record["mcp_errors_seen"] == 1
    assert record["verdict"] == "pass", record["reasons"]


def test_n22_tool_call_loop_stops_at_max_rounds():
    loop = ok(tool_call(nl.LIST_GEOGRAPHIES, json.dumps({"geography_type": "area"})))
    record = run(scripted(*[loop] * nl.MAX_ROUNDS))
    assert record["failure"] == "max_tool_rounds_exceeded"
    assert len(record["requests"]) == nl.MAX_ROUNDS
    assert record["verdict"] == "fail"


def test_n22_out_of_scope_question_that_calls_a_tool_fails():
    case = {"id": "NEG2", "question": "Forecast next week?", "no_tool": True}
    record = run(
        scripted(
            ok(tool_call(nl.AT_LOCATION, json.dumps({"place": "Fairfax, VA (GMU)"}))),
            ok({"role": "assistant", "content": "Here is a forecast."}),
        ),
        case,
    )
    assert "tool_called_for_out_of_scope_question" in record["reasons"]
