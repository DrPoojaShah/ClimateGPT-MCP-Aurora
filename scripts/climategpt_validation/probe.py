"""Opt-in serial ClimateGPT capability probe; never persists raw responses or keys."""

import argparse
import datetime
import fcntl
import http.client
import json
import math
import os
from pathlib import Path
import socket
import time
import urllib.error
import urllib.request

TOOL_NAME = "get_validation_fixture_value"
TOOL = {
    "type": "function",
    "function": {
        "name": TOOL_NAME,
        "description": "Return the synthetic validation value for fixture alpha. No real climate data.",
        "parameters": {
            "type": "object",
            "properties": {"fixture": {"type": "string", "enum": ["alpha"]}},
            "required": ["fixture"],
            "additionalProperties": False,
        },
    },
}


ERROR_BODY_CHARS = 64_000


def request_json(url, key, payload, timeout, error_body=False):
    """Return only allowlisted diagnostics on failure, never exceptions.

    Server bodies are excluded too, unless ``error_body`` is set (01A-211):
    then the body of an HTTP error response is kept, up to ERROR_BODY_CHARS
    characters, with the key removed if the server echoed it.
    """
    started = time.monotonic()
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "User-Agent": "TeamAuroraValidation/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                return {"outcome": "response_too_large"}, None
            result = json.loads(raw)
            return {
                "outcome": "success",
                "http_status": response.status,
                "elapsed_seconds": round(time.monotonic() - started, 3),
            }, result
    except urllib.error.HTTPError as exc:
        diagnostic = {"outcome": "http_error", "http_status": exc.code}
        if error_body:
            try:
                text = exc.read(ERROR_BODY_CHARS + 1).decode("utf-8", "replace")
            except OSError:
                text = ""
            diagnostic["error_body"] = text[:ERROR_BODY_CHARS].replace(key, "<key>")
            diagnostic["error_body_truncated"] = len(text) > ERROR_BODY_CHARS
        return diagnostic, None
    except (TimeoutError, socket.timeout):
        return {"outcome": "timeout"}, None
    except urllib.error.URLError as exc:
        kind = (
            "timeout"
            if isinstance(exc.reason, (TimeoutError, socket.timeout))
            else "connection_error"
        )
        return {"outcome": kind}, None
    except (OSError, http.client.HTTPException):
        # 01A-219: a reset or close after the connection was made (for
        # example ConnectionResetError from getresponse) is not wrapped in
        # URLError; report it like any other connection failure.
        return {"outcome": "connection_error"}, None
    except (ValueError, UnicodeError):
        return {"outcome": "invalid_json"}, None


def message_from(response):
    try:
        message = response["choices"][0]["message"]
        return message if isinstance(message, dict) else {}
    except (KeyError, IndexError, TypeError):
        return {}


def validate_call(message):
    """Execute only the exact synthetic tool and argument; never model-selected code."""
    calls = message.get("tool_calls")
    if not isinstance(calls, list) or len(calls) != 1:
        return None
    call = calls[0]
    if not isinstance(call, dict) or call.get("type") != "function":
        return None
    function = call.get("function")
    if not isinstance(function, dict) or function.get("name") != TOOL_NAME:
        return None
    if not isinstance(call.get("id"), str) or not call["id"]:
        return None
    try:
        args = json.loads(function.get("arguments", ""))
    except (ValueError, TypeError):
        return None
    return call if args == {"fixture": "alpha"} else None


def run_probe(url, key, model, timeout=60, transport=request_json):
    evidence = {
        "observed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "model": model,
        "scope": "API and synthetic function calling; no MCP or real-data integration",
        "timeout_seconds": timeout,
        "concurrency": "serial; local advisory lock; coordinate across team machines",
        "requests": [],
    }

    def send(name, messages, **params):
        diagnostic, response = transport(
            url,
            key,
            {"model": model, "messages": messages, "max_tokens": 1024, **params},
            timeout,
        )
        evidence["requests"].append({"case": name, **diagnostic})
        return message_from(response)

    basic = send(
        "authenticated_basic",
        [{"role": "user", "content": "Reply with exactly READY."}],
    )
    content = basic.get("content")
    evidence["authenticated_request_succeeds"] = (
        evidence["requests"][-1]["outcome"] == "success"
        and isinstance(content, str)
        and bool(content.strip())
    )
    if not evidence["authenticated_request_succeeds"]:
        evidence["tool_call_verified"] = False
        return evidence
    messages = [
        {
            "role": "user",
            "content": "Use get_validation_fixture_value with fixture alpha, then report its numeric value. It is synthetic test data.",
        }
    ]
    tool_message = send(
        "tool_selection_auto", messages, tools=[TOOL], tool_choice="auto"
    )
    call = validate_call(tool_message)
    evidence["tool_call_verified"] = call is not None
    if call is None:
        evidence["tool_failure"] = "No single valid synthetic function call returned"
        return evidence
    evidence["selected_function"] = TOOL_NAME
    evidence["selected_arguments"] = {"fixture": "alpha"}
    # Reconstruct only validated fields, discarding reasoning and other model output.
    messages += [
        {"role": "assistant", "content": None, "tool_calls": [call]},
        {
            "role": "tool",
            "tool_call_id": call["id"],
            "content": '{"value": 17, "synthetic": true}',
        },
    ]
    final = send("tool_result_round_trip", messages, tools=[TOOL], tool_choice="none")
    answer = final.get("content")
    evidence["round_trip_verified"] = (
        evidence["requests"][-1]["outcome"] == "success"
        and isinstance(answer, str)
        and "17" in answer
        and not final.get("tool_calls")
    )
    evidence["synthetic_result"] = {"value": 17, "synthetic": True}
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=60)
    args = parser.parse_args()
    if not math.isfinite(args.timeout) or args.timeout <= 0 or args.timeout > 120:
        parser.error("timeout must be between 0 and 120 seconds")
    key = os.environ.get("CLIMATEGPT_TEAM_A_KEY")
    if not key:
        parser.error("CLIMATEGPT_TEAM_A_KEY is required; no secret was read")
    base = os.environ.get(
        "CLIMATEGPT_BASE_URL", "https://models.climategpt.app/v1"
    ).rstrip("/")
    if base != "https://models.climategpt.app/v1":
        parser.error("Only the authorized ClimateGPT endpoint is permitted")
    model = os.environ.get("CLIMATEGPT_MODEL", "climategpt4-moe36-int4")
    if model != "climategpt4-moe36-int4":
        parser.error("Unexpected model; review configuration before testing")
    lock_dir = Path.home() / ".cache" / "team-aurora"
    lock_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (lock_dir / "climategpt-validation.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("Another local validation probe is running")
        result = run_probe(base + "/chat/completions", key, model, args.timeout)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    print(
        "Evidence saved; authenticated=%s tool_call=%s round_trip=%s"
        % (
            result.get("authenticated_request_succeeds"),
            result.get("tool_call_verified"),
            result.get("round_trip_verified"),
        )
    )
    return 0 if result.get("round_trip_verified") else 1


if __name__ == "__main__":
    raise SystemExit(main())
