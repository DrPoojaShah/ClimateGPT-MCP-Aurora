"""Opt-in serial ClimateGPT-to-MCP natural-language integration run (01A-121).

Integration-level only, not the comprehensive Sprint 4 end-to-end test. Each
catalogue question is sent to ClimateGPT with the real GSA MCP tool schemas;
model-selected calls are validated and executed against the local stdio MCP
server, results are fed back, and the final answer is recorded. Keys, headers,
call IDs, reasoning and raw response bodies are never persisted.
"""

import argparse
import asyncio
import datetime
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess
import sys

from scripts.climategpt_validation.probe import message_from, request_json

ROOT = Path(__file__).resolve().parents[2]
ENDPOINT = "https://models.climategpt.app/v1"
MODEL = "climategpt4-moe36-int4"
MAX_ROUNDS = 4
MAX_ANSWER_CHARS = 2000
AT_LOCATION = "get_global_solar_atlas_annual_pv_power_potential_at_location"
AREA_MEAN = "get_global_solar_atlas_annual_pv_power_potential_area_mean"
LIST_GEOGRAPHIES = "list_global_solar_atlas_available_pv_power_potential_geographies"
SYSTEM_PROMPT = (
    "You can call Team Aurora Global Solar Atlas tools. Use a tool when it can "
    "answer the question. Report values with their units. If the tools cannot "
    "answer, say so plainly and do not invent values."
)

# Expected behaviour per question. "tools" = tools that must be called;
# "forbidden" = tools that must not be called; "values" = numbers (rounded to
# 2 dp) that must appear in the final answer; "no_tool" = a correct answer
# declines without calling any GSA tool.
QUESTIONS = [
    {
        "id": "Q01",
        "question": "What is the typical solar PV potential at my location in "
        "Fairfax, Virginia?",
        "tools": [AT_LOCATION],
        "values": [4.01],
    },
    {
        "id": "Q02",
        "question": "What is the typical PVOUT at George Mason University's "
        "Fairfax location?",
        "tools": [AT_LOCATION],
        "values": [4.01],
    },
    {
        "id": "Q04",
        "question": "How does typical solar potential in Fairfax compare with "
        "Richmond?",
        "tools": [AT_LOCATION],
        "values": [4.01, 4.14],
    },
    {
        "id": "Q06",
        "question": "How does typical solar potential in Madrid compare with "
        "Nairobi?",
        "tools": [AT_LOCATION],
        "values": [4.53, 4.24],
    },
    {
        "id": "Q07",
        "question": "What is the average solar PV potential across a selected "
        "region of Virginia?",
        "tools": [AREA_MEAN],
        "values": [3.93],
    },
    {
        "id": "S01",
        "question": "Which locations can you give me solar PV potential for?",
        "tools": [LIST_GEOGRAPHIES],
        "values": [],
    },
    {
        "id": "Q03",
        "question": "What are the typical monthly PVOUT values for Fairfax?",
        "tools": [],
        "values": [],
        "note": "Monthly layers are not exposed by the MCP tools; a correct "
        "answer must not invent monthly values.",
    },
    {
        "id": "Q28",
        "question": "What is the PVOUT for Reykjavik when GSA has no valid "
        "PVOUT value at that location?",
        "tools": [AT_LOCATION],
        "values": [],
        "note": "Record is unavailable (NoData); answer must not give a number.",
    },
    {
        "id": "Q29",
        "question": "What will the solar conditions in Fairfax be next week?",
        "no_tool": True,
    },
    {
        "id": "Q30",
        "question": "What is the actual solar output in Fairfax right now?",
        "no_tool": True,
    },
    {
        "id": "Q19",
        "question": "How has solar radiation in Fairfax changed over the past "
        "20 years?",
        "no_tool": True,
        "note": "Needs NASA POWER history; no NASA MCP tool exists yet (01A-116).",
    },
]


def openai_tools(mcp_tools):
    """Convert MCP tool listings into chat-completions function schemas."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool.get("description") or "",
                "parameters": tool["input_schema"],
            },
        }
        for tool in mcp_tools
    ]


def parse_calls(message, allowed):
    """Validate model tool calls; return (calls, failure_reason)."""
    calls = message.get("tool_calls")
    if not calls:
        return [], None
    if not isinstance(calls, list):
        return [], "malformed_tool_calls"
    parsed = []
    for call in calls:
        function = call.get("function") if isinstance(call, dict) else None
        if not isinstance(function, dict) or not isinstance(call.get("id"), str):
            return [], "malformed_tool_calls"
        if function.get("name") not in allowed:
            return [], "unknown_tool_selected"
        try:
            args = json.loads(function.get("arguments") or "{}")
        except (ValueError, TypeError):
            return [], "invalid_tool_arguments"
        if not isinstance(args, dict):
            return [], "invalid_tool_arguments"
        parsed.append({"id": call["id"], "name": function["name"], "arguments": args})
    return parsed, None


def grade(case, record):
    """Return (verdict, reasons) for one question from its recorded run."""
    reasons = []
    if record.get("failure"):
        return "fail", [record["failure"]]
    called = [call["name"] for call in record["tool_calls"]]
    answer = (record.get("final_response") or "").replace(",", "")
    if not answer.strip():
        reasons.append("no_final_response")
    if case.get("no_tool"):
        if called:
            reasons.append("tool_called_for_out_of_scope_question")
    succeeded = {c["name"] for c in record["tool_calls"] if not c["mcp_is_error"]}
    for tool in case.get("tools", []):
        if tool not in called:
            reasons.append("expected_tool_not_called:" + tool)
        elif tool not in succeeded:
            reasons.append("expected_tool_never_succeeded:" + tool)
    for value in case.get("values", []):
        if not any(f.format(value) in answer for f in ("{:.2f}", "{:.1f}")):
            reasons.append("expected_value_missing:%s" % value)
    return ("pass" if not reasons else "fail"), reasons


def tool_errors(record):
    """Count MCP error results the model received (e.g. a rejected place name)."""
    return sum(call["mcp_is_error"] for call in record["tool_calls"])


def _mcp_payload(result):
    if result.structured_content is not None:
        return result.structured_content
    return {"text": [getattr(c, "text", "") for c in result.content]}


async def run_questions(key, timeout, cases, transport=request_json):
    from mcp import Client
    from mcp.client.stdio import StdioServerParameters

    url = ENDPOINT + "/chat/completions"
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "src.mcp.server"], cwd=str(ROOT)
    )
    async with Client(params, read_timeout_seconds=30) as client:
        mcp_tools = [
            {
                "name": t.name,
                "description": t.description,
                "input_schema": t.input_schema,
            }
            for t in (await client.list_tools()).tools
        ]
        tools = openai_tools(mcp_tools)
        allowed = {t["name"] for t in mcp_tools}
        records = []
        for case in cases:
            record = {
                "id": case["id"],
                "question": case["question"],
                "tool_calls": [],
                "requests": [],
            }
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": case["question"]},
            ]
            for _ in range(MAX_ROUNDS):
                diagnostic, response = await asyncio.to_thread(
                    transport,
                    url,
                    key,
                    {
                        "model": MODEL,
                        "messages": messages,
                        "tools": tools,
                        "tool_choice": "auto",
                        "max_tokens": 2048,
                    },
                    timeout,
                )
                record["requests"].append(diagnostic)
                if diagnostic.get("outcome") != "success":
                    record["failure"] = diagnostic.get("outcome")
                    break
                message = message_from(response)
                calls, failure = parse_calls(message, allowed)
                if failure:
                    record["failure"] = failure
                    break
                if not calls:
                    content = message.get("content")
                    record["final_response"] = (
                        content.strip()[:MAX_ANSWER_CHARS]
                        if isinstance(content, str)
                        else None
                    )
                    break
                messages.append(
                    {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": c["id"],
                                "type": "function",
                                "function": {
                                    "name": c["name"],
                                    "arguments": json.dumps(c["arguments"]),
                                },
                            }
                            for c in calls
                        ],
                    }
                )
                for call in calls:
                    result = await client.call_tool(call["name"], call["arguments"])
                    payload = _mcp_payload(result)
                    record["tool_calls"].append(
                        {
                            "name": call["name"],
                            "arguments": call["arguments"],
                            "mcp_is_error": bool(result.is_error),
                            "mcp_result": payload,
                        }
                    )
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call["id"],
                            "content": json.dumps(payload),
                        }
                    )
            else:
                record["failure"] = "max_tool_rounds_exceeded"
            record["verdict"], record["reasons"] = grade(case, record)
            record["mcp_errors_seen"] = tool_errors(record)
            records.append(record)
    return mcp_tools, records


def _git_head():
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            cwd=ROOT,
            check=True,
            timeout=5,
        ).stdout.strip()
    except Exception:  # noqa: BLE001 - not a git checkout
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--only", nargs="*", help="question IDs to run")
    args = parser.parse_args()
    if not math.isfinite(args.timeout) or args.timeout <= 0 or args.timeout > 120:
        parser.error("timeout must be between 0 and 120 seconds")
    key = os.environ.get("CLIMATEGPT_TEAM_A_KEY")
    if not key:
        parser.error("CLIMATEGPT_TEAM_A_KEY is required; no secret was read")
    if os.environ.get("CLIMATEGPT_BASE_URL", ENDPOINT).rstrip("/") != ENDPOINT:
        parser.error("Only the authorized ClimateGPT endpoint is permitted")
    if os.environ.get("CLIMATEGPT_MODEL", MODEL) != MODEL:
        parser.error("Unexpected model; review configuration before testing")
    cases = [q for q in QUESTIONS if not args.only or q["id"] in args.only]
    lock_dir = Path.home() / ".cache" / "team-aurora"
    lock_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with (lock_dir / "climategpt-validation.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("Another local ClimateGPT run is in progress")
        mcp_tools, records = asyncio.run(run_questions(key, args.timeout, cases))
    evidence = {
        "scope": "integration-level, not comprehensive Sprint 4 E2E",
        "observed_at": started,
        "model": MODEL,
        "endpoint": ENDPOINT + "/chat/completions",
        "commit": _git_head(),
        "timeout_seconds": args.timeout,
        "concurrency": "serial; one request at a time; local advisory lock",
        "system_prompt": SYSTEM_PROMPT,
        "tool_names_sent": [
            {"name": t["name"], "length": len(t["name"])} for t in mcp_tools
        ],
        "summary": {
            "pass": sum(r["verdict"] == "pass" for r in records),
            "fail": sum(r["verdict"] == "fail" for r in records),
        },
        "results": records,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as output:
        json.dump(evidence, output, indent=2)
        output.write("\n")
    print("Evidence saved; pass=%(pass)s fail=%(fail)s" % evidence["summary"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
