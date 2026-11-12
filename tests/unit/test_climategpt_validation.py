"""Offline regressions for secret-safe diagnostics and untrusted function calls."""

import http.client
import json
from unittest.mock import patch
import urllib.error

import pytest

from scripts.climategpt_validation.probe import (
    TOOL_NAME,
    request_json,
    run_probe,
    validate_call,
)


def call(**changes):
    result = {
        "id": "call_1",
        "type": "function",
        "function": {"name": TOOL_NAME, "arguments": '{"fixture":"alpha"}'},
    }
    result.update(changes)
    return result


@pytest.mark.parametrize(
    "invalid",
    [
        {"tool_calls": []},
        {"tool_calls": [call(), call()]},
        {"tool_calls": [call(id=None)]},
        {"tool_calls": [call(function={"name": "shell", "arguments": "{}"})]},
        {
            "tool_calls": [
                call(
                    function={
                        "name": TOOL_NAME,
                        "arguments": '{"fixture":"alpha","extra":1}',
                    }
                )
            ]
        },
        {"tool_calls": [call(function={"name": TOOL_NAME, "arguments": "not json"})]},
    ],
)
def test_reject_untrusted_calls(invalid):
    assert validate_call(invalid) is None


@pytest.mark.parametrize(
    "error,outcome",
    [
        (TimeoutError("secret-value"), "timeout"),
        (urllib.error.URLError("secret-value"), "connection_error"),
        # 01A-219 pilot rerun 1: reset after the connection was made
        (ConnectionResetError(104, "secret-value"), "connection_error"),
        (http.client.RemoteDisconnected("secret-value"), "connection_error"),
        (http.client.IncompleteRead(b"secret-value"), "connection_error"),
        (
            urllib.error.HTTPError(
                "https://example.test", 401, "secret-value", {}, None
            ),
            "http_error",
        ),
    ],
)
def test_diagnostics_do_not_leak_errors(error, outcome):
    with patch("urllib.request.urlopen", side_effect=error):
        diagnostic, response = request_json(
            "https://example.test", "secret-value", {}, 1
        )
    assert diagnostic["outcome"] == outcome
    assert response is None
    assert "secret-value" not in json.dumps(diagnostic)


def test_serial_round_trip_and_evidence_allowlist():
    replies = [
        {"content": "READY secret-value", "reasoning_content": "secret-value"},
        {"tool_calls": [call()], "reasoning_content": "secret-value"},
        {"content": "The synthetic value is 17. secret-value"},
    ]
    sent = []

    def transport(url, key, payload, timeout):
        sent.append(payload)
        return {"outcome": "success", "http_status": 200}, {
            "choices": [{"message": replies.pop(0)}]
        }

    result = run_probe(
        "https://example.test", "secret-value", "model", transport=transport
    )
    assert result["authenticated_request_succeeds"]
    assert result["tool_call_verified"]
    assert result["round_trip_verified"]
    assert [x["case"] for x in result["requests"]] == [
        "authenticated_basic",
        "tool_selection_auto",
        "tool_result_round_trip",
    ]
    assert sent[-1]["messages"][-1]["role"] == "tool"
    assert "secret-value" not in json.dumps(result)


def test_stop_after_failed_authentication():
    attempts = []

    def transport(*args):
        attempts.append(args)
        return {"outcome": "http_error", "http_status": 401}, None

    result = run_probe("https://example.test", "key", "model", transport=transport)
    assert not result["authenticated_request_succeeds"]
    assert not result["tool_call_verified"]
    assert len(attempts) == 1


def test_text_answer_does_not_count_as_tool_call():
    def transport(*args):
        return {"outcome": "success", "http_status": 200}, {
            "choices": [{"message": {"content": "17"}}]
        }

    result = run_probe("https://example.test", "key", "model", transport=transport)
    assert not result["tool_call_verified"]
    assert len(result["requests"]) == 2
