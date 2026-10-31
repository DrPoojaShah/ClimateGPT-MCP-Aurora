"""01A-211: request-size logging, HTTP error bodies and the 400 replay."""

import asyncio
import http.server
import json
import threading
from pathlib import Path

import pytest

from scripts.climategpt_validation import probe
from scripts.diagnostics import replay_http_400 as replay
from scripts.evaluation import step_records
from scripts.integration import climategpt_mcp_nl as runner
from tests.unit.test_climategpt_mcp_nl import (
    FAKE_KEY,
    FakeClient,
    FakeTransport,
    QUESTIONS,
    completion,
    message,
)
from tests.unit.test_step_records import evidence_for

ROOT = Path(__file__).resolve().parents[2]
REPLAYS = ROOT / "docs/evaluation/01A-211/replays"
PILOT_SYMLINK = ROOT / "docs/evaluation/01A-153/pilot-mcp-2026-10-16-symlink.json"
CASES = {q["id"]: q for q in QUESTIONS}
VLLM_BODY = json.loads((REPLAYS / "P-B056-exact.json").read_text())["error_body"]


class _Handler(http.server.BaseHTTPRequestHandler):
    status = 400
    body = b""

    def do_POST(self):  # noqa: N802 - http.server API
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(self.status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(self.body)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    httpd = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd
    httpd.shutdown()


def url(httpd):
    return "http://127.0.0.1:%d/v1/chat/completions" % httpd.server_port


def test_probe_drops_error_bodies_by_default(server):
    _Handler.body = b'{"error": "secret detail"}'
    diagnostic, response = probe.request_json(url(server), FAKE_KEY, {}, 5)
    assert diagnostic == {"outcome": "http_error", "http_status": 400}
    assert response is None


def test_runner_transport_keeps_the_error_body_without_the_key(server):
    _Handler.body = ('{"error": "bad request from %s"}' % FAKE_KEY).encode()
    diagnostic, _ = runner.request_json(url(server), FAKE_KEY, {}, 5)
    assert diagnostic["http_status"] == 400
    assert diagnostic["error_body"] == '{"error": "bad request from <key>"}'
    assert diagnostic["error_body_truncated"] is False
    assert FAKE_KEY not in json.dumps(diagnostic)


def test_long_error_bodies_are_truncated(server):
    _Handler.body = b"x" * (probe.ERROR_BODY_CHARS + 10)
    diagnostic, _ = runner.request_json(url(server), FAKE_KEY, {}, 5)
    assert len(diagnostic["error_body"]) == probe.ERROR_BODY_CHARS
    assert diagnostic["error_body_truncated"] is True


def test_context_error_reads_the_captured_vllm_body():
    assert runner.context_error(VLLM_BODY) == {
        "error_kind": "context_window_exceeded",
        "context_limit_tokens": 65536,
        "requested_output_tokens": 2048,
        "prompt_tokens_at_least": 63489,
    }
    assert runner.context_error('{"error": "rate limited"}') == {}
    assert runner.context_error(None) == {}


def test_every_request_logs_size_messages_and_usage():
    tool_call = message((runner.AT_LOCATION, '{"place": "Fairfax"}'))["tool_calls"]
    transport = FakeTransport([completion(tool_calls=tool_call), completion("4.01")])
    outcome = asyncio.run(
        runner.run_campaign(
            FAKE_KEY,
            5,
            [CASES["Q01"]],
            pause=0,
            transport=transport,
            mcp_session=FakeClient,
        )
    )
    requests = outcome["records"][0]["requests"]
    assert [r["messages"] for r in requests] == [2, 4]
    for entry, payload in zip(requests, transport.payloads):
        assert entry["request_bytes"] == len(json.dumps(payload).encode())
        assert entry["usage"]["prompt_tokens"] == 10


def test_an_http_400_records_its_body_and_context_numbers():
    error = {"outcome": "http_error", "http_status": 400, "error_body": VLLM_BODY}
    outcome = asyncio.run(
        runner.run_campaign(
            FAKE_KEY,
            5,
            [CASES["Q01"]],
            pause=0,
            transport=FakeTransport([error]),
            mcp_session=FakeClient,
        )
    )
    entry = outcome["records"][0]["requests"][0]
    assert entry["error_body"] == VLLM_BODY
    assert entry["context_limit_tokens"] == 65536
    assert entry["prompt_tokens_at_least"] == 63489
    assert outcome["aborted"]["http_status"] == 400


def run_record(run_id="P-B056", repeat=1):
    evidence = json.loads(PILOT_SYMLINK.read_text())
    return replay.find_run(evidence, run_id, repeat)


def test_replay_rebuilds_the_failed_request():
    record = run_record()
    messages = replay.build_messages(record, "q", [1, 4])
    assert [m["role"] for m in messages] == (
        ["system", "user", "assistant", "tool", "assistant"] + ["tool"] * 4
    )
    assert [c["id"] for c in messages[4]["tool_calls"]] == [
        "call_2",
        "call_3",
        "call_4",
        "call_5",
    ]
    assert json.loads(messages[5]["content"]) == record["tool_calls"][1]["mcp_result"]


def test_replay_checks_rounds_and_trims_or_pads_the_last_round():
    record = run_record()
    with pytest.raises(ValueError):
        replay.build_messages(record, "q", [1, 3])
    trimmed = replay.build_messages(record, "q", [1, 4], keep=2)
    assert sum(m["role"] == "tool" for m in trimmed) == 3
    padded = replay.build_messages(record, "q", [1, 4], keep=1, pad=3)
    assert sum(m["role"] == "tool" for m in padded) == 4


def test_replay_payload_sends_tools_only_when_given():
    messages = [{"role": "user", "content": "q"}]
    assert "tools" not in replay.build_payload(messages)
    payload = replay.build_payload(messages, [{"type": "function"}])
    assert payload["tool_choice"] == "auto"
    assert payload["max_tokens"] == runner.REQUEST_SETTINGS["max_tokens"]


def test_committed_replays_hold_no_key_and_match_the_finding():
    results = {
        p.stem: json.loads(p.read_text()) for p in sorted(REPLAYS.glob("*.json"))
    }
    for name in ("P-B016-exact", "P-B056-exact", "P-B082-exact"):
        assert results[name]["http_status"] == 400, name
        assert runner.context_error(results[name]["error_body"]), name
    assert results["P-B056-no-tools"]["http_status"] == 200
    for record in results.values():
        assert "Bearer" not in json.dumps(record)


def _campaign(responses, sleeps=None):
    transport = FakeTransport(responses)
    sleeps = [] if sleeps is None else sleeps

    async def sleep(seconds):
        sleeps.append(seconds)

    outcome = asyncio.run(
        runner.run_campaign(
            FAKE_KEY,
            5,
            [CASES["Q01"]],
            pause=0,
            transport=transport,
            sleep=sleep,
            mcp_session=FakeClient,
        )
    )
    return outcome, transport


TIMEOUT = {"outcome": "timeout", "http_status": None}


def test_a_timeout_is_retried_once_and_recorded():
    outcome, transport = _campaign([TIMEOUT, completion("4.01")])
    assert outcome["aborted"] is None
    assert outcome["requests_sent"] == 2
    assert transport.payloads[0] == transport.payloads[1]
    [entry] = outcome["records"][0]["requests"]
    assert entry["outcome"] == "success"
    assert entry["timeout_retry"]["request_bytes"] == entry["request_bytes"]
    [timeout] = outcome["timeouts"]
    assert timeout["question"] == "Q01"
    assert timeout["repeat"] == 1
    assert timeout["request_index"] == 0
    assert timeout["request_bytes"] == entry["request_bytes"]
    assert timeout["timed_out_at"] == entry["timeout_retry"]["request_at"]
    assert timeout["retry_outcome"] == "success"
    evidence = evidence_for(outcome)
    assert evidence["execution"]["timeouts_retried"] == outcome["timeouts"]
    steps = step_records.to_step_records(evidence)
    rounds = steps["records"][0]["step_5_tool_selection"]["rounds"]
    assert rounds[0]["timeout_retry"] == entry["timeout_retry"]


def test_a_second_timeout_aborts_the_campaign():
    outcome, _ = _campaign([TIMEOUT, TIMEOUT, completion("4.01")])
    assert outcome["requests_sent"] == 2
    assert outcome["aborted"]["reason"] == "timeout"
    assert outcome["timeouts"][0]["retry_outcome"] == "timeout"


@pytest.mark.parametrize("status", runner.CLIENT_ERROR_STATUSES)
def test_http_400_and_413_are_not_retried(status):
    error = {"outcome": "http_error", "http_status": status, "error_body": "x"}
    outcome, _ = _campaign([error, completion("4.01")])
    assert outcome["requests_sent"] == 1
    assert outcome["aborted"]["http_status"] == status
    assert "timeouts" not in outcome


def test_the_retry_waits_the_cooldown_first():
    sleeps = []
    outcome, _ = _campaign([TIMEOUT, completion("4.01")], sleeps)
    assert sleeps == [runner.RETRY_COOLDOWN_SECONDS] == [120]
    [entry] = outcome["records"][0]["requests"]
    assert entry["timeout_retry"]["cooldown_seconds"] == 120


def test_no_cooldown_without_a_timeout():
    sleeps = []
    outcome, _ = _campaign([completion("4.01")], sleeps)
    assert sleeps == []
    assert "timeout_retry" not in outcome["records"][0]["requests"][0]


@pytest.mark.parametrize("value", ["-1", "nan", "inf"])
def test_retry_cooldown_option_is_validated(value):
    with pytest.raises(SystemExit):
        runner.parse_args(["--out", "x.json", "--retry-cooldown", value])


def test_retry_cooldown_option_defaults_to_120():
    _, args = runner.parse_args(["--out", "x.json"])
    assert args.retry_cooldown == 120
    _, args = runner.parse_args(["--out", "x.json", "--retry-cooldown", "0"])
    assert args.retry_cooldown == 0
