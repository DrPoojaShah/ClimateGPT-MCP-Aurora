"""01A-211: replay a pilot conversation that ended in HTTP 400.

Rebuilds the last model request of a stored run from its evidence file (the
pilot stored every tool call with its arguments and full MCP result), sends
it once to the ClimateGPT endpoint, and records what came back: HTTP status,
request size in bytes, number of messages, token usage on success and the
full response body on an HTTP error.

The old evidence does not record which request each tool call came from, so
the caller gives the number of tool calls per round (``--rounds 1,1,12``);
it is checked against the stored calls. ``--keep`` sends only the first N
tool results of the last round, which finds the size at which the error
starts. ``--pad-results`` repeats the last round's results to go beyond the
original size.

One request per invocation; nothing runs in parallel. The key is read from
CLIMATEGPT_TEAM_A_KEY and never written. Output files are never overwritten.

    python3 -m scripts.diagnostics.replay_http_400 \\
        --evidence docs/evaluation/01A-153/pilot-mcp-2026-10-16-symlink.json \\
        --run P-B056 --repeat 1 --rounds 1,4 \\
        --tools tools-c7101dd.json --out replay.json
"""

import argparse
import datetime
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.integration.climategpt_mcp_nl import (  # noqa: E402
    ALL_CASES,
    ENDPOINT,
    MODEL,
    REQUEST_SETTINGS,
    SYSTEM_PROMPT,
)

MAX_BODY_CHARS = 64_000
USER_AGENT = "TeamAuroraValidation/1.0"


def find_run(evidence, run_id, repeat):
    for result in evidence["results"]:
        if result["id"] == run_id and result.get("repeat", 1) == repeat:
            return result
    raise SystemExit("run %s repeat %d not in the evidence file" % (run_id, repeat))


def build_messages(run, question, rounds, keep=None, pad=1, system=SYSTEM_PROMPT):
    """System, user, then per round one assistant tool-call message and its
    tool results. IDs are ordinals (the original IDs were never stored)."""
    calls = run["tool_calls"]
    if sum(rounds) != len(calls):
        raise ValueError(
            "rounds %s add up to %d, the run has %d tool calls"
            % (rounds, sum(rounds), len(calls))
        )
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": question},
    ]
    start = 0
    number = 0
    for index, size in enumerate(rounds):
        chunk = calls[start : start + size]
        start += size
        if index == len(rounds) - 1:
            if keep is not None:
                chunk = chunk[:keep]
            chunk = chunk * pad
        if not chunk:
            continue
        ids = []
        for _ in chunk:
            number += 1
            ids.append("call_%d" % number)
        messages.append(
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": call_id,
                        "type": "function",
                        "function": {
                            "name": call["name"],
                            "arguments": json.dumps(call["arguments"]),
                        },
                    }
                    for call_id, call in zip(ids, chunk)
                ],
            }
        )
        for call_id, call in zip(ids, chunk):
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call_id,
                    "content": json.dumps(call["mcp_result"]),
                }
            )
    return messages


def build_payload(messages, tools=None):
    payload = {"model": MODEL, "messages": messages}
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    payload.update(REQUEST_SETTINGS)
    return payload


def send(payload, key, timeout):
    """One request. Returns a record with status, sizes, usage or error body."""
    data = json.dumps(payload).encode()
    request = urllib.request.Request(
        ENDPOINT + "/chat/completions",
        data=data,
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    record = {
        "request_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "request_bytes": len(data),
        "messages": len(payload["messages"]),
        "tool_results": sum(m["role"] == "tool" for m in payload["messages"]),
        "tools_sent": len(payload.get("tools", [])),
        "max_tokens": payload.get("max_tokens"),
    }
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read(2_000_001))
            record.update(
                {
                    "http_status": response.status,
                    "usage": body.get("usage"),
                    "finish_reason": (body.get("choices") or [{}])[0].get(
                        "finish_reason"
                    ),
                }
            )
    except urllib.error.HTTPError as exc:
        text = exc.read(MAX_BODY_CHARS + 1).decode("utf-8", "replace")
        record.update(
            {
                "http_status": exc.code,
                "error_body": text[:MAX_BODY_CHARS].replace(key, "<key>"),
                "error_body_truncated": len(text) > MAX_BODY_CHARS,
                "response_headers": {
                    k: v
                    for k, v in exc.headers.items()
                    if k.lower() in ("content-type", "server", "x-litellm-version")
                },
            }
        )
    except (TimeoutError, socket.timeout):
        record["outcome"] = "timeout"
    except urllib.error.URLError:
        record["outcome"] = "connection_error"
    record["latency_seconds"] = round(time.monotonic() - started, 3)
    return record


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--run", required=True, help="question ID, e.g. P-B056")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument(
        "--rounds", required=True, help="tool calls per round, e.g. 1,1,12"
    )
    parser.add_argument("--tools", type=Path, help="tool schemas as sent (JSON)")
    parser.add_argument("--keep", type=int, help="first N results of the last round")
    parser.add_argument("--pad-results", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--out", type=Path, required=True)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.out.exists():
        raise SystemExit("Output file already exists; choose a new path")
    key = os.environ.get("CLIMATEGPT_TEAM_A_KEY")
    if not key:
        raise SystemExit("CLIMATEGPT_TEAM_A_KEY is required")
    evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    run = find_run(evidence, args.run, args.repeat)
    rounds = [int(n) for n in args.rounds.split(",")]
    case = ALL_CASES[args.run]
    if case.get("history"):
        raise SystemExit("multi-turn runs are not supported by this replay")
    tools = json.loads(args.tools.read_text()) if args.tools else None
    messages = build_messages(
        run, case["question"], rounds, args.keep, args.pad_results
    )
    record = send(build_payload(messages, tools), key, args.timeout)
    record.update(
        {
            "task": "01A-211",
            "source": {
                "evidence": str(args.evidence),
                "run": args.run,
                "repeat": args.repeat,
                "original_commit": evidence["config"].get("commit"),
            },
            "rounds": rounds,
            "keep": args.keep,
            "pad_results": args.pad_results,
            "tools_file": str(args.tools) if args.tools else None,
        }
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2)
        handle.write("\n")
    print(
        "status=%s bytes=%d messages=%d prompt_tokens=%s"
        % (
            record.get("http_status", record.get("outcome")),
            record["request_bytes"],
            record["messages"],
            (record.get("usage") or {}).get("prompt_tokens"),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
