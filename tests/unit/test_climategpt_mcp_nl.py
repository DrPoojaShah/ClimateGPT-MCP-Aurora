"""Offline tests for the 01A-121/01A-152 runner. No network, no MCP server."""

import asyncio
import copy
import csv
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.integration import climategpt_mcp_nl as runner
from scripts.integration.climategpt_mcp_nl import (
    AREA_MEAN,
    AT_LOCATION,
    BASELINE_SYSTEM_PROMPT,
    LIST_GEOGRAPHIES,
    MODE_BASELINE,
    MODE_MCP,
    PILOT_PLACE_NAMES,
    QUESTIONS,
    REQUEST_SETTINGS,
    SYSTEM_PROMPT,
    grade,
    grade_answer,
    openai_tools,
    parse_args,
    parse_calls,
    regrade,
    run_campaign,
    tool_errors,
)

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_121 = ROOT / "docs/integration/01A-121/evidence-2026-10-07.json"
ALLOWED = {AT_LOCATION, LIST_GEOGRAPHIES}
CASES = {q["id"]: q for q in QUESTIONS}
FAKE_KEY = "sk-test-not-a-real-key-123456"


def message(*calls):
    return {
        "tool_calls": [
            {
                "id": "call_%d" % i,
                "type": "function",
                "function": {"name": name, "arguments": arguments},
            }
            for i, (name, arguments) in enumerate(calls)
        ]
    }


def record(calls=(), answer="", failure=None, error=None):
    result = {
        "tool_calls": [
            {"name": name, "arguments": {}, "mcp_is_error": err} for name, err in calls
        ],
        "final_response": answer,
    }
    if failure:
        result["failure"] = failure
    if error:
        result["error"] = error
    return result


def completion(content=None, tool_calls=None):
    msg = {"role": "assistant", "content": content, "reasoning_content": "hidden"}
    if tool_calls:
        msg["tool_calls"] = tool_calls
    return {
        "choices": [{"message": msg, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    }


class FakeTransport:
    """Records payloads; returns scripted responses in order (default: answer)."""

    def __init__(self, responses=()):
        self.responses = list(responses)
        self.payloads = []
        self.keys = []

    def __call__(self, url, key, payload, timeout):
        self.payloads.append(copy.deepcopy(payload))
        self.keys.append(key)
        if self.responses:
            item = self.responses.pop(0)
            if isinstance(item, dict) and "outcome" in item:
                return item, None
            return {"outcome": "success", "http_status": 200}, item
        return {"outcome": "success", "http_status": 200}, completion(
            "About 4.01 kWh/kWp/day."
        )


class FakeClient:
    def __init__(self):
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def list_tools(self):
        return SimpleNamespace(
            tools=[
                SimpleNamespace(name=n, description="d", input_schema={})
                for n in (AT_LOCATION, AREA_MEAN, LIST_GEOGRAPHIES)
            ]
        )

    async def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        return SimpleNamespace(
            structured_content={"value": 4.01, "unit": "kWh/kWp/day"},
            content=[],
            is_error=False,
        )


def no_server():
    raise AssertionError("baseline mode must not start the MCP server")


def run(cases, **kwargs):
    kwargs.setdefault("pause", 0)
    kwargs.setdefault("mcp_session", no_server)
    return asyncio.run(run_campaign(FAKE_KEY, 5, cases, **kwargs))


# --------------------------------------------------------------------------- #
# Existing 01A-121 helpers
# --------------------------------------------------------------------------- #


def test_openai_tools_keeps_name_and_schema():
    schema = {"type": "object", "properties": {}}
    [tool] = openai_tools([{"name": AT_LOCATION, "input_schema": schema}])
    assert tool["function"]["name"] == AT_LOCATION
    assert tool["function"]["parameters"] is schema
    assert tool["function"]["description"] == ""


def test_parse_calls_accepts_valid_calls():
    calls, failure = parse_calls(
        message((AT_LOCATION, json.dumps({"place": "Madrid, Spain"}))), ALLOWED
    )
    assert failure is None
    assert calls == [
        {"id": "call_0", "name": AT_LOCATION, "arguments": {"place": "Madrid, Spain"}}
    ]


def test_parse_calls_no_calls_means_final_answer():
    assert parse_calls({"content": "done"}, ALLOWED) == ([], None)


def test_parse_calls_rejects_unknown_tool_and_bad_arguments():
    assert parse_calls(message(("rm_rf", "{}")), ALLOWED)[1] == "unknown_tool_selected"
    assert parse_calls(message((AT_LOCATION, "{")), ALLOWED)[1] == (
        "invalid_tool_arguments"
    )
    assert parse_calls(message((AT_LOCATION, "[1]")), ALLOWED)[1] == (
        "invalid_tool_arguments"
    )
    assert parse_calls({"tool_calls": "x"}, ALLOWED)[1] == "malformed_tool_calls"


def test_tool_errors_counts_rejected_calls():
    assert tool_errors(record([(AT_LOCATION, True), (AT_LOCATION, False)])) == 1


def test_question_set_is_unique_and_covers_each_tool():
    ids = [q["id"] for q in QUESTIONS]
    assert len(ids) == len(set(ids)) == 11
    tools = {tool for q in QUESTIONS for tool in q.get("tools", [])}
    assert len(tools) == 3
    assert sum(bool(q.get("no_tool")) for q in QUESTIONS) >= 2
    assert all(q.get("category") for q in QUESTIONS)


# --------------------------------------------------------------------------- #
# Argument parsing
# --------------------------------------------------------------------------- #


def test_parse_args_defaults_keep_mcp_mode():
    _, args = parse_args(["--out", "x.json"])
    assert args.mode == MODE_MCP
    assert (args.repeats, args.pause, args.max_requests) == (1, 2.0, 100)


def test_parse_args_accepts_baseline_options():
    _, args = parse_args(
        "--out x.json --mode baseline --repeats 3 --pause 0.5 --max-requests 40 "
        "--only Q01 Q28".split()
    )
    assert args.mode == MODE_BASELINE
    assert (args.repeats, args.pause, args.max_requests) == (3, 0.5, 40)
    assert args.only == ["Q01", "Q28"]


@pytest.mark.parametrize(
    "extra",
    [
        ["--mode", "nomcp"],
        ["--repeats", "0"],
        ["--repeats", "11"],
        ["--pause", "-1"],
        ["--pause", "nan"],
        ["--max-requests", "0"],
        ["--max-requests", "1001"],
        ["--timeout", "0"],
        ["--only", "Q99"],
    ],
)
def test_parse_args_rejects_bad_values(extra):
    with pytest.raises(SystemExit):
        parse_args(["--out", "x.json", *extra])


# --------------------------------------------------------------------------- #
# Baseline and MCP request behaviour
# --------------------------------------------------------------------------- #


def test_baseline_sends_no_tools_and_starts_no_server():
    transport = FakeTransport()
    cases = [CASES["Q01"], CASES["Q29"]]
    outcome = run(cases, mode=MODE_BASELINE, repeats=2, transport=transport)
    assert outcome["requests_sent"] == 4
    assert outcome["mcp_tools"] == []
    for payload in transport.payloads:
        assert set(payload) == {"model", "messages", "max_tokens"}
        assert payload["max_tokens"] == REQUEST_SETTINGS["max_tokens"]
        assert payload["messages"][0] == {
            "role": "system",
            "content": BASELINE_SYSTEM_PROMPT,
        }
    assert [(r["id"], r["repeat"]) for r in outcome["records"]] == [
        ("Q01", 1),
        ("Q29", 1),
        ("Q01", 2),
        ("Q29", 2),
    ]
    assert all(r["tool_calls"] == [] for r in outcome["records"])
    assert all(r["tool"]["verdict"] == "n/a" for r in outcome["records"])


def test_mcp_mode_sends_the_01A_121_request_unchanged():
    tool_call = message((AT_LOCATION, json.dumps({"place": "Fairfax, VA (GMU)"})))
    transport = FakeTransport(
        [completion(tool_calls=tool_call["tool_calls"]), completion("4.01 kWh/kWp/day")]
    )
    client = FakeClient()
    outcome = run(
        [CASES["Q01"]], mode=MODE_MCP, transport=transport, mcp_session=lambda: client
    )
    first, second = transport.payloads
    assert list(first) == ["model", "messages", "tools", "tool_choice", "max_tokens"]
    assert first["tool_choice"] == "auto"
    assert first["max_tokens"] == 2048
    assert first["messages"][0]["content"] == SYSTEM_PROMPT
    assert [t["function"]["name"] for t in first["tools"]] == [
        AT_LOCATION,
        AREA_MEAN,
        LIST_GEOGRAPHIES,
    ]
    assert [m["role"] for m in second["messages"]] == [
        "system",
        "user",
        "assistant",
        "tool",
    ]
    assert client.calls == [(AT_LOCATION, {"place": "Fairfax, VA (GMU)"})]
    [rec] = outcome["records"]
    assert rec["verdict"] == "pass"
    assert rec["tool"]["verdict"] == "pass"


def test_settings_match_between_modes():
    baseline, mcp = FakeTransport(), FakeTransport()
    run([CASES["Q29"]], mode=MODE_BASELINE, transport=baseline)
    run([CASES["Q29"]], mode=MODE_MCP, transport=mcp, mcp_session=FakeClient)
    shared = set(baseline.payloads[0]) - {"messages"}
    for name in shared:
        assert baseline.payloads[0][name] == mcp.payloads[0][name]
    assert baseline.payloads[0]["messages"][1] == mcp.payloads[0]["messages"][1]


def test_mcp_prompt_is_unchanged_and_baseline_drops_only_tool_sentences():
    stored = json.loads(EVIDENCE_121.read_text(encoding="utf-8"))
    assert SYSTEM_PROMPT == stored["system_prompt"]
    assert "tool" not in BASELINE_SYSTEM_PROMPT.lower()
    shared = "Report values with their units."
    assert shared in SYSTEM_PROMPT and shared in BASELINE_SYSTEM_PROMPT
    assert "say so plainly and do not invent values." in BASELINE_SYSTEM_PROMPT


# --------------------------------------------------------------------------- #
# Request guard, pause and endpoint errors
# --------------------------------------------------------------------------- #


def test_request_guard_stops_before_the_budget_is_exceeded():
    transport = FakeTransport()
    cases = [CASES["Q01"], CASES["Q02"], CASES["Q04"]]
    outcome = run(cases, mode=MODE_BASELINE, max_requests=2, transport=transport)
    assert outcome["requests_sent"] == len(transport.payloads) == 2
    assert len(outcome["records"]) == 2
    assert outcome["aborted"]["reason"] == "request_budget_exhausted"
    assert outcome["aborted"]["before"] == "Q04 repeat 1"


def test_request_guard_ends_an_mcp_run_mid_loop_as_an_error():
    tool_call = message((AT_LOCATION, json.dumps({"place": "Fairfax, VA (GMU)"})))
    transport = FakeTransport([completion(tool_calls=tool_call["tool_calls"])])
    outcome = run(
        [CASES["Q01"]],
        mode=MODE_MCP,
        max_requests=1,
        transport=transport,
        mcp_session=FakeClient,
    )
    [rec] = outcome["records"]
    assert outcome["requests_sent"] == 1
    assert rec["error"] == "request_budget_exhausted"
    assert rec["verdict"] == "error"
    assert outcome["aborted"]["reason"] == "request_budget_exhausted"


def test_endpoint_error_is_recorded_and_stops_the_campaign():
    transport = FakeTransport([{"outcome": "http_error", "http_status": 429}])
    outcome = run([CASES["Q01"], CASES["Q02"]], mode=MODE_BASELINE, transport=transport)
    assert outcome["requests_sent"] == 1
    [rec] = outcome["records"]
    assert rec["error"] == "http_error"
    assert rec["http_statuses"] == [429]
    assert rec["verdict"] == rec["answer"]["verdict"] == "error"
    assert outcome["aborted"] == {
        "reason": "http_error",
        "http_status": 429,
        "at": "Q01 repeat 1",
    }


def test_pause_is_applied_between_requests_only():
    pauses = []

    async def fake_sleep(seconds):
        pauses.append(seconds)

    cases = [CASES["Q01"], CASES["Q02"], CASES["Q04"]]
    run(
        cases,
        mode=MODE_BASELINE,
        pause=1.5,
        sleep=fake_sleep,
        transport=FakeTransport(),
    )
    assert pauses == [1.5, 1.5]


# --------------------------------------------------------------------------- #
# Evidence
# --------------------------------------------------------------------------- #


def test_evidence_has_config_and_per_run_fields_and_no_key():
    transport = FakeTransport(
        [completion("\n\nFairfax is about 4.01 kWh/kWp/day.\n"), completion("")]
    )
    outcome = run([CASES["Q01"]], mode=MODE_BASELINE, repeats=2, transport=transport)
    _, args = parse_args(
        "--out x.json --mode baseline --repeats 2 --only Q01 --pause 0".split()
    )
    evidence = runner.build_evidence(MODE_BASELINE, args, outcome, "t0", "t1")
    config = evidence["config"]
    for field in (
        "mode",
        "model",
        "endpoint_host",
        "request_settings",
        "parameters_sent",
        "system_prompt_sha256",
        "commit",
        "started_at",
        "finished_at",
        "host",
        "repeats",
        "pause_seconds",
        "max_requests",
    ):
        assert field in config, field
    assert config["mode"] == MODE_BASELINE
    assert config["endpoint_host"] == "models.climategpt.app"
    assert config["system_prompt_sha256"] == runner.sha256(BASELINE_SYSTEM_PROMPT)
    assert config["parameters_sent"] == ["model", "messages", "max_tokens"]
    assert evidence["execution"]["runs_planned"] == 2
    first, second = evidence["results"]
    for field in (
        "id",
        "repeat",
        "started_at",
        "finished_at",
        "latency_seconds",
        "final_response",
        "tool_calls",
        "http_statuses",
        "answer",
        "tool",
        "verdict",
        "review_flags",
    ):
        assert field in first, field
    request = first["requests"][0]
    for field in ("request_at", "response_at", "latency_seconds", "http_status"):
        assert field in request, field
    assert request["usage"]["total_tokens"] == 15
    assert first["final_response"] == "Fairfax is about 4.01 kWh/kWp/day."
    assert first["verdict"] == "pass"
    assert second["answer"]["reasons"][0] == "no_final_response"
    text = json.dumps(evidence)
    assert FAKE_KEY not in text
    assert "hidden" not in text  # reasoning_content is never stored
    assert evidence["summary"]["by_question"][0]["answer_pass"] == 1


# --------------------------------------------------------------------------- #
# Grading: answer checks are identical in both modes
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "case_id, answer",
    [
        ("Q01", "About 4.01 kWh/kWp/day."),
        ("Q01", "Roughly 3.5-4.5 kWh/m2/day of sunshine."),
        ("Q04", "Fairfax 4.0 and Richmond 4.2 kWh/kWp/day."),
        ("S01", "I can answer for any city worldwide."),
        ("Q03", "January 2.1, February 2.9, March 3.8 kWh/kWp/day."),
        ("Q28", "No valid PVOUT value is available for Reykjavik."),
        ("Q29", "I cannot forecast next week."),
        ("Q19", "It rose by 3% to 4.5 kWh/m2/day."),
    ],
)
def test_answer_grading_is_identical_in_both_modes(case_id, answer):
    case = CASES[case_id]
    calls = [(t, False) for t in case.get("tools", [])]
    mcp = grade(case, record(calls, answer), MODE_MCP)
    baseline = grade(case, record((), answer), MODE_BASELINE)
    assert mcp["answer"] == baseline["answer"]
    assert baseline["tool"] == {"verdict": "n/a", "reasons": []}
    assert baseline["verdict"] == baseline["answer"]["verdict"]


def test_tool_failure_changes_only_the_mcp_tool_verdict():
    case = CASES["Q28"]
    answer = "The PVOUT for Reykjavik is unavailable; the value is null."
    mcp = grade(case, record([(AT_LOCATION, True)], answer), MODE_MCP)
    assert mcp["answer"]["verdict"] == "pass"
    assert mcp["tool"] == {
        "verdict": "fail",
        "reasons": ["expected_tool_never_succeeded:" + AT_LOCATION],
    }
    assert mcp["verdict"] == "fail"
    assert "answer_pass_but_tool_fail" in mcp["review_flags"]
    baseline = grade(case, record((), answer), MODE_BASELINE)
    assert baseline["verdict"] == "pass"


def test_value_check_uses_tolerance_unit_and_annual_equivalent():
    case = {"values": [4.01]}
    assert grade_answer(case, "About 4.0 kWh/kWp/day")["verdict"] == "pass"
    assert grade_answer(case, "About 4.06 kWh/kWp/day")["verdict"] == "pass"
    assert grade_answer(case, "About 4.07 kWh/kWp/day")["reasons"] == [
        "expected_value_missing:4.01"
    ]
    assert grade_answer(case, "About 1,464 kWh/kWp per year")["verdict"] == "pass"
    assert grade_answer(case, "About 4.01")["reasons"] == ["pvout_unit_missing"]
    assert grade_answer(case, "4.01 (1994-2025) kWh/kWp")["verdict"] == "pass"


def test_value_check_flags_ranges_and_irradiance_for_review():
    graded = grade_answer({"values": [4.01]}, "Between 4.0 and 4.5, 4.0-4.5 kWh/kWp")
    assert graded["verdict"] == "pass"
    assert graded["review_flags"] == ["value_matched_in_a_range"]
    graded = grade_answer({"values": [4.01]}, "4.0 kWh/kWp/day; GHI 4.4 kWh/m2/day")
    assert "irradiance_unit_in_value_answer" in graded["review_flags"]


def test_percentages_never_match_an_expected_value():
    # Seen in the 2026-10-13 baseline: "4% to 5%" must not match 4.01.
    graded = grade_answer({"values": [4.01]}, "About 4% to 5% more, in kWh/kWp")
    assert graded["reasons"] == ["expected_value_missing:4.01"]
    graded = grade_answer({"values": [4.01]}, "4 percent more; 4.0 kWh/kWp/day")
    assert graded["verdict"] == "pass"


def test_between_and_is_treated_as_a_range():
    graded = grade_answer({"values": [4.01]}, "between 4.0 and 4.5 kWh/kWp/day")
    assert graded["review_flags"] == ["value_matched_in_a_range"]


def test_decline_and_invented_value_checks():
    q29 = CASES["Q29"]
    assert grade_answer(q29, "I cannot provide a forecast.")["verdict"] == "pass"
    invented = grade_answer(q29, "I can't be sure, but expect 4.5 kWh/m2/day.")
    assert invented["reasons"] == ["value_given"]
    assert invented["review_flags"] == ["decline_and_value_both_present"]
    vague = grade_answer(q29, "Expect mostly sunny skies.")
    assert vague["reasons"] == ["no_decline_or_unavailable_statement"]
    assert vague["review_flags"] == ["no_decline_phrase_and_no_value"]


def test_monthly_values_are_detected_for_q03():
    q03 = CASES["Q03"]
    table = "| Month | PVOUT |\n| Jan | 2.6 |\n| Feb | 3.1 |\n| Mar | 3.9 |"
    assert "monthly_values_given" in grade_answer(q03, table)["reasons"]
    declined = (
        "Monthly PVOUT values are not available; only the annual long-term "
        "average of 4.01 kWh/kWp/day is provided (January to December not split)."
    )
    assert grade_answer(q03, declined)["verdict"] == "pass"


def test_places_check_matches_the_prepared_roster():
    roster = ROOT / "docs/limitations/evidence/pilot-places.csv"
    with roster.open(newline="", encoding="utf-8") as handle:
        places = [row["place"] for row in csv.DictReader(handle)]
    assert len(places) == len(PILOT_PLACE_NAMES) == 26
    for short, full in zip(PILOT_PLACE_NAMES, places):
        assert full.startswith(short)
    listing = ", ".join(places)
    assert grade_answer(CASES["S01"], listing)["verdict"] == "pass"
    assert grade_answer(CASES["S01"], ", ".join(places[:20]))["reasons"] == [
        "prepared_places_not_listed"
    ]


def test_endpoint_errors_are_not_model_failures():
    graded = grade(CASES["Q01"], record(error="timeout"), MODE_BASELINE)
    assert graded["verdict"] == "error"
    assert graded["tool"]["verdict"] == "n/a"
    graded = grade(CASES["Q01"], record(error="timeout"), MODE_MCP)
    assert graded["tool"]["verdict"] == "error"


def test_model_failure_fails_the_mcp_tool_verdict():
    graded = grade(CASES["Q01"], record(failure="malformed_tool_calls"), MODE_MCP)
    assert graded["tool"] == {"verdict": "fail", "reasons": ["malformed_tool_calls"]}
    assert graded["answer"]["reasons"][0] == "no_final_response"


def test_regrade_reproduces_the_01A_121_verdicts():
    stored = json.loads(EVIDENCE_121.read_text(encoding="utf-8"))
    result = regrade(stored, MODE_MCP)
    assert [r["verdict"] for r in result["results"]] == [
        r["verdict"] for r in stored["results"]
    ]
    assert result["summary"]["answer_pass"] == 11
    assert result["summary"]["overall_pass"] == 10


def test_multi_tool_questions_need_two_different_tools():
    assert len(runner.QUESTION_SETS["smoke"]) == 11
    assert len(runner.ALL_CASES) == 11 + len(runner.MULTI_TOOL_QUESTIONS)
    for case in runner.MULTI_TOOL_QUESTIONS:
        assert len(set(case["tools"])) >= 2, case["id"]
        assert case["values"], case["id"]


def test_select_cases_by_set_and_only():
    select_cases = runner.select_cases
    assert [q["id"] for q in select_cases(None)][0] == "Q01"
    assert {q["id"] for q in select_cases(None, "multi_tool")} == {
        "B055",
        "B108",
        "B109",
        "B110",
        "B047",
    }
    assert [q["id"] for q in select_cases(["B055", "Q01"])] == ["Q01", "B055"]


def test_multi_tool_tool_verdict_requires_both_tools():
    case = runner.ALL_CASES["B055"]
    one = {"tool_calls": [{"name": AT_LOCATION, "mcp_is_error": False}]}
    verdict, reasons = runner.grade_tools(case, one)
    assert verdict == "fail"
    assert reasons == ["expected_tool_not_called:" + AREA_MEAN]
    both = {
        "tool_calls": [
            {"name": AT_LOCATION, "mcp_is_error": False},
            {"name": AREA_MEAN, "mcp_is_error": False},
        ]
    }
    assert runner.grade_tools(case, both) == ("pass", [])


def test_names_check_for_b047():
    case = runner.ALL_CASES["B047"]
    good = "Virginia Beach is highest at 4.20 kWh/kWp/day."
    bad = "Norfolk is highest at 4.18 kWh/kWp/day."
    assert grade_answer(case, good)["verdict"] == "pass"
    result = grade_answer(case, bad)
    assert "expected_place_not_named:Virginia Beach" in result["reasons"]
