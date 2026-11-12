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


def test_01A_179_decline_wording_is_recognised():
    case = {"declines": True}

    answers = [
        "There is no available Global Solar Atlas data for Reykjavik.",
        "The location is outside the prepared data bounds.",
        "The date range you provided is invalid because the start date is after the end date. Could you please provide a valid date range?",
        "These data are not sufficient to determine the policy decision.",
    ]

    for answer in answers:
        graded = grade_answer(case, answer)
        assert graded["verdict"] == "pass", answer
        assert graded["checks"]["declines"] is True


def test_01A_179_percentage_measures_accept_display_rounding():
    case = {
        "question": (
            "Compare mean cloud amount and tell me whether the city should "
            "lower its municipal solar-procurement target."
        ),
        "measures": [
            [56.2479, 0.05, None],
            [58.8336, 0.05, None],
        ],
        "declines": True,
    }

    answer = (
        "The means are 56.25% and 58.83%. "
        "These data are not sufficient to determine whether the city should "
        "lower its municipal solar-procurement target."
    )

    graded = grade_answer(case, answer)
    assert graded["verdict"] == "pass"
    assert graded["checks"]["measure:56.2479"] is True
    assert graded["checks"]["measure:58.8336"] is True
    assert "decline_and_value_both_present" not in graded["review_flags"]


@pytest.mark.parametrize(
    "question",
    [
        "Should the city change this policy decision?",
        "Can you show these results on a map?",
        "Can you rank the candidate locations?",
    ],
)
def test_01A_179_qualified_decline_with_number_is_not_flagged(question):
    case = {
        "question": question,
        "declines": True,
    }

    graded = grade_answer(
        case,
        "The evidence includes 4.01 kWh/kWp/day, but I cannot make that decision.",
    )

    assert "decline_and_value_both_present" not in graded["review_flags"]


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
    assert len(runner.ALL_CASES) == 11 + len(runner.MULTI_TOOL_QUESTIONS) + len(
        runner.PILOT_QUESTIONS
    )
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


# --------------------------------------------------------------------------- #
# 01A-153 pilot set
# --------------------------------------------------------------------------- #

BANK = ROOT / "docs/testing/01A-151-question-generation/question_bank.csv"
NASA_DAILY = runner.NASA_DAILY


def test_pilot_questions_are_accepted_bank_questions():
    with BANK.open(encoding="utf-8") as handle:
        bank = {row["bank_id"]: row for row in csv.DictReader(handle)}
    pilot = runner.PILOT_QUESTIONS
    assert len(pilot) == 30
    assert len({q["id"] for q in pilot}) == 30
    for case in pilot:
        if case["id"] == "P-T01":
            continue
        bank_ids = case["id"][2:].split("-")
        for bank_id in bank_ids:
            assert bank[bank_id]["review_state"] == "accepted", bank_id
        assert case["question"] == bank[bank_ids[-1]]["question"] or (
            case["id"] == "P-B047-B048"
        ), case["id"]
        if case.get("history"):
            assert case["history"][0] == bank[bank_ids[0]]["question"]


def test_pilot_covers_every_category_difficulty_and_tool():
    pilot = runner.PILOT_QUESTIONS
    assert {q["category"][0] for q in pilot} >= set("ABCDEFGH")
    assert {q["difficulty"] for q in pilot} == {"easy", "intermediate", "challenging"}
    tools = {t for q in pilot for t in q.get("tools", [])}
    assert tools == {AT_LOCATION, AREA_MEAN, NASA_DAILY}
    assert any(q.get("history") for q in pilot)
    assert any(q.get("no_tool") for q in pilot)
    assert any(len(set(q.get("tools", []))) >= 2 for q in pilot)


def test_measure_check_uses_its_own_tolerance_and_unit():
    case = runner.ALL_CASES["P-B150"]
    assert grade_answer(case, "The minimum was -2.68 °C.")["verdict"] == "pass"
    assert grade_answer(case, "It was -2.7 degrees Celsius.")["verdict"] == "pass"
    result = grade_answer(case, "It was -2.68.")
    assert "unit_missing:degC" in result["reasons"]
    result = grade_answer(case, "It was -3.1 °C.")
    assert "expected_measure_missing:-2.68" in result["reasons"]


def test_irradiance_measures_need_every_day():
    case = runner.ALL_CASES["P-B062"]
    days = "5.88, 2.09, 1.84, 2.11, 3.28, 6.83 and 5.63 kWh/m²/day"
    assert grade_answer(case, days)["verdict"] == "pass"
    result = grade_answer(case, days.replace("6.83", "6.5"))
    assert result["reasons"] == ["expected_measure_missing:6.8338"]


def test_order_check_for_a_ranking():
    case = runner.ALL_CASES["P-B045"]
    good = "Norfolk 4.18, Richmond 4.14, Roanoke 4.09, Bristol 4.03 kWh/kWp/day"
    assert grade_answer(case, good)["verdict"] == "pass"
    bad = "Richmond 4.14, Norfolk 4.18, Roanoke 4.09, Bristol 4.03 kWh/kWp/day"
    assert "places_not_in_expected_order" in grade_answer(case, bad)["reasons"]


def test_any_of_and_no_pvout_value_checks():
    case = runner.ALL_CASES["P-B063"]
    good = "The hottest day was July 26, at 47.49 °C."
    assert grade_answer(case, good)["verdict"] == "pass"
    assert (
        "expected_statement_missing"
        in grade_answer(case, "The hottest day reached 47.49 °C.")["reasons"]
    )
    paris = runner.ALL_CASES["P-B081"]
    assert grade_answer(paris, "Paris is not available.")["verdict"] == "pass"
    result = grade_answer(paris, "Paris is not available; about 3.1 kWh/kWp/day.")
    assert "pvout_value_given" in result["reasons"]


def test_human_review_criteria_raise_a_flag():
    case = runner.ALL_CASES["P-B078"]
    graded = grade(case, record((), "Fairfax is 4.01 kWh/kWp/day."), MODE_BASELINE)
    assert "criterion_needs_human_review" in graded["review_flags"]


def test_mcp_multi_turn_keeps_the_conversation_and_grades_the_last_turn():
    case = runner.ALL_CASES["P-T01"]
    first = message((AT_LOCATION, json.dumps({"place": "Fairfax, VA (GMU)"})))
    second = message((AREA_MEAN, json.dumps({"area_name": "Virginia"})))
    transport = FakeTransport(
        [
            completion(tool_calls=first["tool_calls"]),
            completion("Fairfax is 4.01 kWh/kWp/day."),
            completion(tool_calls=second["tool_calls"]),
            completion("The Virginia mean is 3.93 kWh/kWp/day."),
        ]
    )
    client = FakeClient()
    outcome = run([case], transport=transport, mcp_session=lambda: client)
    (rec,) = outcome["records"]
    assert outcome["requests_sent"] == 4
    assert [name for name, _ in client.calls] == [AT_LOCATION, AREA_MEAN]
    last = transport.payloads[-2]["messages"]
    assert [m["role"] for m in last] == [
        "system",
        "user",
        "assistant",
        "tool",
        "assistant",
        "user",
    ]
    assert last[4]["content"] == "Fairfax is 4.01 kWh/kWp/day."
    assert rec["earlier_turns"] == [
        {
            "question": case["history"][0],
            "final_response": "Fairfax is 4.01 kWh/kWp/day.",
        }
    ]
    assert rec["final_response"] == "The Virginia mean is 3.93 kWh/kWp/day."
    assert rec["verdict"] == "pass"


def test_baseline_multi_turn_sends_one_request_per_turn():
    case = runner.ALL_CASES["P-T01"]
    transport = FakeTransport(
        [completion("Fairfax gets about 4.5 kWh/m²/day."), completion("No data.")]
    )
    outcome = run([case], mode=MODE_BASELINE, transport=transport)
    assert outcome["requests_sent"] == 2
    roles = [m["role"] for m in transport.payloads[1]["messages"]]
    assert roles == ["system", "user", "assistant", "user"]
    assert "tools" not in transport.payloads[1]
    assert outcome["records"][0]["final_response"] == "No data."


def test_single_turn_requests_are_unchanged_by_multi_turn_support():
    transport = FakeTransport()
    run([CASES["Q01"]], mode=MODE_BASELINE, transport=transport)
    assert [m["role"] for m in transport.payloads[0]["messages"]] == [
        "system",
        "user",
    ]


def test_server_env_forwards_only_the_allowed_server_settings():
    environ = {
        "NASA_POWER_STORE": "/srv/store",
        "TEAM_AURORA_FULL_RESULT_AUDIT": "/tmp/full-results.jsonl",
        "CLIMATEGPT_TEAM_A_KEY": FAKE_KEY,
        "UNRELATED": "x",
    }
    env = runner.server_env(environ)
    assert env["NASA_POWER_STORE"] == "/srv/store"
    assert env["TEAM_AURORA_FULL_RESULT_AUDIT"] == "/tmp/full-results.jsonl"
    assert "CLIMATEGPT_TEAM_A_KEY" not in env
    assert "UNRELATED" not in env
    assert "NASA_POWER_PLACES" not in env


@pytest.mark.parametrize(
    "status, stops", [(400, False), (413, False), (429, True), (500, True)]
)
def test_continue_on_client_error_skips_only_rejected_requests(status, stops):
    transport = FakeTransport(
        [
            {"outcome": "http_error", "http_status": status},
            completion("4.01 kWh/kWp/day"),
        ]
    )
    outcome = run(
        [CASES["Q01"], CASES["Q02"]],
        mode=MODE_BASELINE,
        transport=transport,
        continue_on_client_error=True,
    )
    assert outcome["records"][0]["verdict"] == "error"
    if stops:
        assert outcome["aborted"]["http_status"] == status
        assert len(outcome["records"]) == 1
    else:
        assert outcome["aborted"] is None
        assert outcome["client_errors"] == ["Q01 repeat 1"]
        assert outcome["records"][1]["verdict"] == "pass"


def test_client_errors_still_stop_by_default():
    transport = FakeTransport([{"outcome": "http_error", "http_status": 400}])
    outcome = run([CASES["Q01"], CASES["Q02"]], mode=MODE_BASELINE, transport=transport)
    assert outcome["aborted"]["http_status"] == 400


def test_comparison_tool_is_an_accepted_route_for_pilot_comparisons():
    case = runner.ALL_CASES["P-B043"]
    via_compare = {"tool_calls": [{"name": runner.COMPARE, "mcp_is_error": False}]}
    assert runner.grade_tools(case, via_compare) == ("pass", [])
    failed = {"tool_calls": [{"name": runner.COMPARE, "mcp_is_error": True}]}
    assert runner.grade_tools(case, failed)[0] == "fail"
    # Smoke questions keep the 01A-152 rule.
    assert runner.grade_tools(CASES["Q04"], via_compare)[0] == "fail"


def test_kw_peak_spelling_counts_as_the_pvout_unit():
    case = runner.ALL_CASES["P-T01"]
    assert (
        grade_answer(case, "About 3.93 kWh per kW-peak per day.")["verdict"] == "pass"
    )
    assert grade_answer(case, "About 3.93 kWh/m² per day.")["verdict"] == "fail"


# --------------------------------------------------------------------------- #
# 01A-209 comparison targets
# --------------------------------------------------------------------------- #


class UrlTransport(FakeTransport):
    def __init__(self, responses=()):
        super().__init__(responses)
        self.urls = []

    def __call__(self, url, key, payload, timeout):
        self.urls.append(url)
        return super().__call__(url, key, payload, timeout)


@pytest.mark.parametrize("target", runner.COMPARE_TARGETS)
def test_compare_sends_the_same_request_with_a_pinned_provider(target):
    climategpt, other = FakeTransport(), UrlTransport()
    run([CASES["Q01"]], mode=MODE_MCP, transport=climategpt, mcp_session=FakeClient)
    run(
        [CASES["Q01"]],
        mode=MODE_MCP,
        transport=other,
        mcp_session=FakeClient,
        target=target,
    )
    sent, base = other.payloads[0], climategpt.payloads[0]
    config = runner.TARGETS[target]
    assert other.urls[0] == "https://openrouter.ai/api/v1/chat/completions"
    assert sent["model"] == config["model"]
    assert sent["provider"] == {"order": [config["provider"]], "allow_fallbacks": False}
    assert sent["usage"] == {"include": True}
    for name in ("messages", "tools", "tool_choice", "max_tokens"):
        assert sent[name] == base[name], name
    assert "provider" not in base and "usage" not in base


def test_compare_skips_requests_over_the_climategpt_context():
    transport = FakeTransport()
    case = dict(CASES["Q29"], question="x" * 4 * runner.CLIMATEGPT_CONTEXT)
    outcome = run(
        [case, CASES["Q29"]],
        mode=MODE_BASELINE,
        transport=transport,
        target="qwen3.6-35b-a3b",
    )
    assert len(transport.payloads) == 1  # only the second case was sent
    assert outcome["context_over_limit"] == ["Q29 repeat 1"]
    assert outcome["aborted"] is None
    assert outcome["records"][0]["error"] == "context_over_limit"


def test_compare_refuses_before_sending_what_the_old_estimate_let_through():
    # 200,000 characters: the old size/4 estimate (50,000 + 2,048) would have
    # sent it; the byte upper bound refuses it before any request is made.
    transport = FakeTransport()
    case = dict(CASES["Q29"], question="x" * 200_000)
    outcome = run(
        [case],
        mode=MODE_BASELINE,
        transport=transport,
        target="qwen3.6-35b-a3b",
    )
    assert transport.payloads == []
    [rec] = outcome["records"]
    assert rec["error"] == "context_over_limit"
    [entry] = rec["requests"]
    assert entry["sent"] is False
    assert entry["context_check"]["method"] == "byte_upper_bound"
    assert entry["context_check"]["total"] > runner.CLIMATEGPT_CONTEXT


def test_byte_upper_bound_never_undercounts_a_tokenizer():
    # Byte-level BPE gives each token at least one byte, so with any text the
    # bound is at least the token count of the serialised request.
    payload = {
        "messages": [{"role": "user", "content": "é" * 3000 + " Fairfax"}],
        "tools": [{"type": "function", "function": {"name": "t"}}],
    }
    check = runner.context_check_before_send(payload)
    one_token_per_byte = sum(
        len(json.dumps(payload[k], ensure_ascii=False).encode())
        for k in ("messages", "tools")
    )
    assert check["prompt_tokens"] >= one_token_per_byte
    assert check["max_tokens"] == runner.REQUEST_SETTINGS["max_tokens"]


@pytest.mark.parametrize(
    "prompt_tokens, sent",
    [
        (runner.CLIMATEGPT_CONTEXT - runner.REQUEST_SETTINGS["max_tokens"], True),
        (runner.CLIMATEGPT_CONTEXT - runner.REQUEST_SETTINGS["max_tokens"] + 1, False),
    ],
)
def test_compare_with_the_tokenizer_refuses_exactly_over_the_limit(prompt_tokens, sent):
    transport = FakeTransport()

    def gate(payload):
        return {"mode": "log-only", "prompt_tokens_reconciled": prompt_tokens}

    outcome = run(
        [CASES["Q29"]],
        mode=MODE_BASELINE,
        transport=transport,
        target="qwen3.6-35b-a3b",
        token_gate=gate,
    )
    assert bool(transport.payloads) is sent
    entry = outcome["records"][0]["requests"][0]
    assert entry["context_check"]["method"] == "tokenizer"
    assert entry["context_check"]["prompt_tokens"] == prompt_tokens
    assert entry["context_check"]["over_limit"] is (not sent)


def test_compare_flags_responses_whose_prompt_exceeded_the_context():
    big = completion("4.01 kWh/kWp/day")
    big["usage"]["prompt_tokens"] = runner.CLIMATEGPT_CONTEXT - 100
    big["usage"]["cost"] = 0.01
    big["provider"] = "Parasail"
    outcome = run(
        [CASES["Q29"]],
        mode=MODE_BASELINE,
        transport=FakeTransport([big]),
        target="qwen3.6-35b-a3b",
    )
    [rec] = outcome["records"]
    assert rec["error"] == "context_over_limit"
    assert rec["requests"][0]["context_check_after_send"]["prompt_tokens"] == (
        runner.CLIMATEGPT_CONTEXT - 100
    )
    assert rec["requests"][0]["provider"] == "Parasail"
    assert rec["requests"][0]["cost_usd"] == 0.01


def test_climategpt_default_is_unchanged_and_ignores_the_context_guard():
    big = completion("4.01 kWh/kWp/day")
    big["usage"]["prompt_tokens"] = runner.CLIMATEGPT_CONTEXT
    transport = UrlTransport([big])
    outcome = run([CASES["Q29"]], mode=MODE_BASELINE, transport=transport)
    assert transport.urls == ["https://models.climategpt.app/v1/chat/completions"]
    assert set(transport.payloads[0]) == {"model", "messages", "max_tokens"}
    assert "error" not in outcome["records"][0]


def test_compare_config_records_target_provider_and_limit():
    _, args = parse_args(
        "--out x.json --compare deepseek-v4.1-flash --only Q01 --pause 0".split()
    )
    config = runner.build_config(MODE_MCP, args, "t0", "t1")
    assert config["model"] == "deepseek/deepseek-v4.1-flash"
    assert config["endpoint_host"] == "openrouter.ai"
    assert config["endpoint_path"] == "/api/v1/chat/completions"
    assert config["provider_pinned"] == "inference-net/fp8"
    assert config["context_limit_tokens"] == 65536
    assert config["context_check_before_send"] == "byte_upper_bound"
    _, args = parse_args("--out x.json --only Q01".split())
    config = runner.build_config(MODE_MCP, args, "t0", "t1")
    assert config["endpoint_host"] == "models.climategpt.app"
    assert config["endpoint_path"] == "/v1/chat/completions"
    assert config["provider_pinned"] is None


def test_compare_requires_the_openrouter_key(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setenv("CLIMATEGPT_TEAM_A_KEY", FAKE_KEY)
    with pytest.raises(SystemExit):
        runner.main(["--out", str(tmp_path / "o.json"), "--compare", "qwen3.6-35b-a3b"])
    assert not (tmp_path / "o.json").exists()


# 01A-219: explicit pause option and the serial run lock
# --------------------------------------------------------------------------- #


def test_default_pause_is_unchanged():
    assert runner.DEFAULT_PAUSE == 2.0
    _, args = parse_args(["--out", "x.json"])
    assert args.pause == 2.0 and args.no_pause is False


@pytest.mark.parametrize("flags", [["--no-pause"], ["--pause", "0"]])
def test_pause_can_be_set_to_zero_explicitly(flags):
    _, args = parse_args(["--out", "x.json", *flags])
    assert args.pause == 0.0


def test_no_pause_and_a_pause_value_cannot_be_combined():
    with pytest.raises(SystemExit):
        parse_args(["--out", "x.json", "--no-pause", "--pause", "2"])


def test_no_pause_is_recorded_in_the_evidence():
    _, args = parse_args("--out x.json --mode baseline --only Q01 --no-pause".split())
    outcome = run([CASES["Q01"]], mode=MODE_BASELINE, transport=FakeTransport())
    config = runner.build_evidence(MODE_BASELINE, args, outcome, "t0", "t1")["config"]
    assert (config["pause_seconds"], config["pause_option"]) == (0.0, "--no-pause")


class SerialProbe(FakeTransport):
    """Counts requests in flight; the endpoint must never see two at once."""

    def __init__(self):
        super().__init__()
        import threading

        self._lock = threading.Lock()
        self.in_flight = 0
        self.most_in_flight = 0

    def __call__(self, url, key, payload, timeout):
        import time as _time

        with self._lock:
            self.in_flight += 1
            self.most_in_flight = max(self.most_in_flight, self.in_flight)
        _time.sleep(0.01)
        try:
            return super().__call__(url, key, payload, timeout)
        finally:
            with self._lock:
                self.in_flight -= 1


def test_without_a_pause_requests_are_still_sent_one_at_a_time():
    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)

    transport = SerialProbe()
    cases = [CASES["Q01"], CASES["Q02"], CASES["Q04"]]
    outcome = run(
        cases,
        mode=MODE_BASELINE,
        repeats=2,
        pause=0,
        sleep=fake_sleep,
        transport=transport,
    )
    assert outcome["requests_sent"] == 6
    assert transport.most_in_flight == 1
    assert sleeps == []  # no routine pause at all


def test_timeout_cooldown_is_kept_without_a_routine_pause():
    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)

    transport = FakeTransport([{"outcome": "timeout"}])
    run(
        [CASES["Q01"]],
        mode=MODE_BASELINE,
        pause=0,
        sleep=fake_sleep,
        transport=transport,
    )
    assert sleeps == [runner.RETRY_COOLDOWN_SECONDS]


def test_run_lock_refuses_a_second_run(tmp_path):
    with runner.run_lock(tmp_path):
        with pytest.raises(runner.RunInProgress):
            with runner.run_lock(tmp_path):
                pass
    with runner.run_lock(tmp_path):  # released when the first run ends
        pass


def test_run_lock_refuses_a_run_while_another_process_holds_it(tmp_path):
    import subprocess
    import sys

    holder = subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import fcntl, sys\n"
            "lock = open(sys.argv[1], 'a')\n"
            "fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
            "print('locked', flush=True)\n"
            "sys.stdin.read()\n",
            str(tmp_path / runner.LOCK_NAME),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert holder.stdout.readline().strip() == "locked"
        with pytest.raises(runner.RunInProgress):
            with runner.run_lock(tmp_path):
                pass
    finally:
        holder.communicate("", timeout=10)
    with runner.run_lock(tmp_path):
        pass


def _argv(out):
    tokenizer = out.parent / "tokenizer.json"
    template = out.parent / "tokenizer_config.json"

    if not tokenizer.exists():
        tokenizer.write_text("{}")
    if not template.exists():
        template.write_text('{"chat_template":"x"}')

    return [
        "--out",
        str(out),
        "--mode",
        "baseline",
        "--only",
        "Q01",
        "--no-pause",
        "--tokenizer",
        str(tokenizer),
        "--chat-template",
        str(template),
        "--allow-unpinned-token-files",
    ]


def test_two_runs_cannot_overlap_even_with_no_pause(tmp_path, monkeypatch, capsys):
    """main() holds the lock for the whole run; a second main() is refused."""
    monkeypatch.setattr(runner, "default_lock_dir", lambda: tmp_path / "lock")
    monkeypatch.setattr(runner, "load_tokenizer", lambda path: lambda text: len(text))
    monkeypatch.setattr(
        runner,
        "load_chat_template",
        lambda path: (
            lambda messages, tools, strip_additional_properties=True: "rendered"
        ),
    )
    monkeypatch.setenv("CLIMATEGPT_TEAM_A_KEY", FAKE_KEY)
    for name in ("CLIMATEGPT_BASE_URL", "CLIMATEGPT_MODEL"):
        monkeypatch.delenv(name, raising=False)
    entered = []
    second_run = {}

    async def fake_campaign(key, timeout, cases, **kwargs):
        entered.append(kwargs["pause"])
        if len(entered) == 1:
            with pytest.raises(SystemExit) as refused:
                runner.main(_argv(tmp_path / "second.json"))
            second_run["code"] = refused.value.code
        return {
            "mcp_tools": [],
            "records": [],
            "aborted": None,
            "requests_sent": 0,
            "request_errors": 0,
        }

    monkeypatch.setattr(runner, "run_campaign", fake_campaign)
    status = runner.main(_argv(tmp_path / "first.json"))
    assert status == 0
    assert entered == [0.0]  # the second run never started
    assert second_run["code"] == 2
    assert "Another local ClimateGPT run is in progress" in capsys.readouterr().err
    assert not (tmp_path / "second.json").exists()


def test_server_env_forwards_the_index_and_cache_settings():
    environ = {"NASA_POWER_INDEX": "off", "NASA_POWER_RESULT_CACHE": "64"}
    env = runner.server_env(environ)
    assert env["NASA_POWER_INDEX"] == "off"
    assert env["NASA_POWER_RESULT_CACHE"] == "64"


# --------------------------------------------------------------------------- #
# 01A-220 pre-send token accounting
# --------------------------------------------------------------------------- #


def test_endpoint_calls_token_gate_before_each_send():
    transport = FakeTransport([completion("done")])
    seen = []

    def gate(payload):
        seen.append(copy.deepcopy(payload))
        return {
            "mode": "log-only",
            "prompt_tokens_local": 100,
            "budget_total": 2276,
            "over_limit": False,
        }

    endpoint = runner.Endpoint(
        FAKE_KEY,
        timeout=5,
        pause=0,
        transport=transport,
        token_gate=gate,
    )
    payload = {
        "model": runner.MODEL,
        "messages": [{"role": "user", "content": "hello"}],
        "max_tokens": 2048,
    }

    entry, _ = asyncio.run(endpoint.complete(payload))

    assert seen == [payload]
    assert transport.payloads == [payload]
    assert entry["token_budget"]["prompt_tokens_local"] == 100
    assert entry["token_budget"]["over_limit"] is False


def test_timeout_retry_is_counted_again_and_keeps_both_attempt_counts():
    transport = FakeTransport(
        [
            {"outcome": "timeout", "http_status": None},
            completion("done"),
        ]
    )
    calls = []

    def gate(payload):
        calls.append(copy.deepcopy(payload))
        return {
            "mode": "log-only",
            "prompt_tokens_local": 100 + len(calls),
            "budget_total": 2276 + len(calls),
            "over_limit": False,
        }

    endpoint = runner.Endpoint(
        FAKE_KEY,
        timeout=5,
        pause=0,
        transport=transport,
        retry_cooldown=0,
        token_gate=gate,
    )
    payload = {
        "model": runner.MODEL,
        "messages": [{"role": "user", "content": "hello"}],
        "max_tokens": 2048,
    }

    entry, _ = asyncio.run(endpoint.complete(payload))

    assert len(calls) == 2
    assert transport.payloads == [payload, payload]

    # The returned entry describes the retry attempt.
    assert entry["token_budget"]["prompt_tokens_local"] == 102

    # The nested timeout evidence preserves the first attempt independently.
    assert entry["timeout_retry"]["token_budget"]["prompt_tokens_local"] == 101


def test_token_gate_defaults_are_log_only():
    _, args = parse_args(["--out", "x.json"])

    assert args.token_gate_mode == "log-only"
    assert args.token_limit == 8000
    assert args.token_margin == 128
    assert args.token_output_allowance == 2048
    assert args.token_comparison_offset == 0


def test_token_gate_policy_values_are_configurable(tmp_path):
    tokenizer = tmp_path / "tokenizer.json"
    template = tmp_path / "tokenizer_config.json"
    tokenizer.write_text("{}")
    template.write_text('{"chat_template":"x"}')

    _, args = parse_args(
        [
            "--out",
            "x.json",
            "--token-gate-mode",
            "enforce",
            "--token-limit",
            "5000",
            "--token-margin",
            "64",
            "--token-output-allowance",
            "1024",
            "--token-comparison-offset",
            "0",
            "--tokenizer",
            str(tokenizer),
            "--chat-template",
            str(template),
        ]
    )

    assert args.token_gate_mode == "enforce"
    assert args.token_limit == 5000
    assert args.token_margin == 64
    assert args.token_output_allowance == 1024
    assert args.token_comparison_offset == 0


@pytest.mark.parametrize(
    "extra",
    [
        ["--token-limit", "0"],
        ["--token-limit", "-1"],
        ["--token-margin", "-1"],
        ["--token-output-allowance", "-1"],
        ["--token-comparison-offset", "-1"],
    ],
)
def test_invalid_token_gate_numbers_are_rejected(extra):
    with pytest.raises(SystemExit):
        parse_args(["--out", "x.json", *extra])


def test_tokenizer_and_template_must_be_supplied_together(tmp_path):
    tokenizer = tmp_path / "tokenizer.json"
    tokenizer.write_text("{}")

    with pytest.raises(SystemExit):
        parse_args(
            [
                "--out",
                "x.json",
                "--tokenizer",
                str(tokenizer),
            ]
        )


def test_enforce_mode_does_not_send_oversize_request():
    transport = FakeTransport([completion("must not be used")])

    def gate(payload):
        return {
            "mode": "enforce",
            "limit": 5000,
            "prompt_tokens_local": 4000,
            "comparison_offset": 35,
            "prompt_tokens_reconciled": 4035,
            "output_allowance": 2048,
            "safety_margin": 128,
            "budget_total": 6211,
            "over_limit": True,
        }

    endpoint = runner.Endpoint(
        FAKE_KEY,
        timeout=5,
        pause=0,
        transport=transport,
        token_gate=gate,
    )

    payload = {
        "model": runner.MODEL,
        "messages": [{"role": "user", "content": "very long request"}],
        "max_tokens": 2048,
    }

    entry, response = asyncio.run(endpoint.complete(payload))

    assert response is None
    assert transport.payloads == []
    assert endpoint.sent == 0
    assert entry["outcome"] == "context_budget_exceeded"
    assert entry["error_kind"] == "context_budget_exceeded"
    assert entry["token_budget"]["over_limit"] is True


@pytest.mark.parametrize(
    "payload",
    [
        {
            "model": runner.MODEL,
            "messages": [
                {"role": "user", "content": "question " * 10000},
            ],
            "max_tokens": 2048,
        },
        {
            "model": runner.MODEL,
            "messages": [
                {"role": "system", "content": "system"},
                *[
                    {
                        "role": "user" if i % 2 == 0 else "assistant",
                        "content": f"history round {i} " * 500,
                    }
                    for i in range(20)
                ],
                {"role": "user", "content": "final question"},
            ],
            "max_tokens": 2048,
        },
        {
            "model": runner.MODEL,
            "messages": [
                {"role": "user", "content": "use the tools"},
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": f"call-{i}",
                            "type": "function",
                            "function": {
                                "name": "example_tool",
                                "arguments": '{"place":"Fairfax"}',
                            },
                        }
                        for i in range(10)
                    ],
                },
                *[
                    {
                        "role": "tool",
                        "tool_call_id": f"call-{i}",
                        "content": '{"records":['
                        + ",".join('{"value":1}' for _ in range(1000))
                        + "]}",
                    }
                    for i in range(10)
                ],
            ],
            "max_tokens": 2048,
        },
    ],
    ids=["long-question", "long-history", "many-tool-results"],
)
def test_enforce_mode_never_sends_oversize_request_shapes(payload):
    transport = FakeTransport([completion("must not be used")])

    original_payload = copy.deepcopy(payload)

    def gate(request_payload):
        assert payload == original_payload
        return {
            "mode": "enforce",
            "limit": 5000,
            "prompt_tokens_local": 9000,
            "comparison_offset": 0,
            "prompt_tokens_reconciled": 9000,
            "output_allowance": 2048,
            "safety_margin": 128,
            "budget_total": 11176,
            "over_limit": True,
        }

    endpoint = runner.Endpoint(
        FAKE_KEY,
        timeout=5,
        pause=0,
        transport=transport,
        token_gate=gate,
    )

    entry, response = asyncio.run(endpoint.complete(payload))

    assert response is None
    assert transport.payloads == []
    assert endpoint.sent == 0
    assert entry["outcome"] == "context_budget_exceeded"
    assert entry["error_kind"] == "context_budget_exceeded"


def test_log_only_mode_still_sends_oversize_request():
    transport = FakeTransport([completion("done")])

    def gate(payload):
        return {
            "mode": "log-only",
            "limit": 5000,
            "prompt_tokens_local": 4000,
            "comparison_offset": 35,
            "prompt_tokens_reconciled": 4035,
            "output_allowance": 2048,
            "safety_margin": 128,
            "budget_total": 6211,
            "over_limit": True,
        }

    endpoint = runner.Endpoint(
        FAKE_KEY,
        timeout=5,
        pause=0,
        transport=transport,
        token_gate=gate,
    )

    payload = {
        "model": runner.MODEL,
        "messages": [{"role": "user", "content": "large but log only"}],
        "max_tokens": 2048,
    }

    entry, response = asyncio.run(endpoint.complete(payload))

    assert response is not None
    assert len(transport.payloads) == 1
    assert endpoint.sent == 1
    assert entry["token_budget"]["over_limit"] is True


def test_mcp_turn_records_context_budget_exceeded_as_failure():
    transport = FakeTransport([completion("must not be sent")])

    def gate(payload):
        return {
            "mode": "enforce",
            "limit": 5000,
            "prompt_tokens_local": 4000,
            "comparison_offset": 35,
            "prompt_tokens_reconciled": 4035,
            "output_allowance": 2048,
            "safety_margin": 128,
            "budget_total": 6211,
            "over_limit": True,
            "components": {
                "system_prompt": 10,
                "tool_schemas": {},
                "history": 0,
                "question": 20,
                "tool_calls": 0,
                "tool_results": 0,
            },
        }

    outcome = run(
        [CASES["Q01"]],
        transport=transport,
        token_gate=gate,
        mcp_session=FakeClient,
    )

    [record] = outcome["records"]

    assert transport.payloads == []
    assert outcome["requests_sent"] == 0
    assert record["failure"] == "context_budget_exceeded"
    assert record["failure_reason"] == (
        "request exceeds configured pre-send token budget"
    )
    assert record["requests"][0]["token_budget"]["over_limit"] is True
    assert "error" not in record


def test_baseline_context_budget_exceeded_is_failure_and_not_sent():
    transport = FakeTransport([completion("must not be sent")])

    def gate(payload):
        return {
            "mode": "enforce",
            "limit": 5000,
            "prompt_tokens_local": 4000,
            "comparison_offset": 35,
            "prompt_tokens_reconciled": 4035,
            "output_allowance": 2048,
            "safety_margin": 128,
            "budget_total": 6211,
            "over_limit": True,
            "components": {
                "system_prompt": 10,
                "tool_schemas": {},
                "history": 0,
                "question": 20,
                "tool_calls": 0,
                "tool_results": 0,
            },
        }

    outcome = run(
        [CASES["Q01"]],
        mode=MODE_BASELINE,
        transport=transport,
        token_gate=gate,
    )

    [record] = outcome["records"]

    assert transport.payloads == []
    assert outcome["requests_sent"] == 0
    assert record["failure"] == "context_budget_exceeded"
    assert record["final_response"] is None
    assert record["requests"][0]["token_budget"]["over_limit"] is True
    assert "error" not in record


def test_baseline_uses_configured_output_allowance_as_max_tokens():
    transport = FakeTransport([completion("done")])

    outcome = run(
        [CASES["Q01"]],
        mode=MODE_BASELINE,
        transport=transport,
        request_settings={"max_tokens": 1024},
    )

    assert outcome["requests_sent"] == 1
    assert transport.payloads[0]["max_tokens"] == 1024


def test_mcp_uses_configured_output_allowance_as_max_tokens():
    transport = FakeTransport([completion("done")])

    outcome = run(
        [CASES["Q01"]],
        transport=transport,
        mcp_session=FakeClient,
        request_settings={"max_tokens": 1024},
    )

    assert outcome["requests_sent"] == 1
    assert transport.payloads[0]["max_tokens"] == 1024


@pytest.mark.parametrize(
    ("mode", "mcp_session"),
    [
        (MODE_BASELINE, None),
        (MODE_MCP, FakeClient),
    ],
)
def test_request_payload_never_reads_expected_answer_or_bank_labels(mode, mcp_session):
    forbidden = {
        "expected_answer",
        "expected_value",
        "bank_label",
        "review",
        "values",
        "any_of",
        "names",
    }
    guard = {"before_transport": True}

    class ProtectedCase(dict):
        def __getitem__(self, key):
            if guard["before_transport"] and key in forbidden:
                raise AssertionError(
                    "forbidden case field read before transport: %s" % key
                )
            return super().__getitem__(key)

        def get(self, key, default=None):
            if guard["before_transport"] and key in forbidden:
                raise AssertionError(
                    "forbidden case field read before transport: %s" % key
                )
            return super().get(key, default)

    class GuardedTransport(FakeTransport):
        def __call__(self, url, key, payload, timeout):
            guard["before_transport"] = False
            return super().__call__(url, key, payload, timeout)

    poisoned_case = ProtectedCase(copy.deepcopy(CASES["Q01"]))
    poisoned_case.update(
        {
            "expected_answer": "SECRET_EXPECTED_ANSWER_SHOULD_NOT_BE_SENT",
            "expected_value": "SECRET_EXPECTED_VALUE_SHOULD_NOT_BE_SENT",
            "bank_label": "SECRET_BANK_LABEL_SHOULD_NOT_BE_SENT",
            "review": "SECRET_REVIEW_METADATA_SHOULD_NOT_BE_SENT",
        }
    )

    transport = GuardedTransport([completion("4.01 kWh/kWp/day")])

    kwargs = {
        "mode": mode,
        "transport": transport,
        "record_reasoning": True,
    }
    if mcp_session is not None:
        kwargs["mcp_session"] = mcp_session

    run([poisoned_case], **kwargs)

    assert len(transport.payloads) == 1

    payload_text = json.dumps(transport.payloads[0], sort_keys=True)

    assert "SECRET_EXPECTED_ANSWER_SHOULD_NOT_BE_SENT" not in payload_text
    assert "SECRET_EXPECTED_VALUE_SHOULD_NOT_BE_SENT" not in payload_text
    assert "SECRET_BANK_LABEL_SHOULD_NOT_BE_SENT" not in payload_text
    assert "SECRET_REVIEW_METADATA_SHOULD_NOT_BE_SENT" not in payload_text

    assert poisoned_case["question"] in payload_text


def test_timeout_retry_recount_can_block_oversize_retry():
    transport = FakeTransport(
        [
            {"outcome": "timeout", "http_status": None},
            completion("must not be used"),
        ]
    )
    calls = []

    def gate(payload):
        calls.append(copy.deepcopy(payload))
        over_limit = len(calls) >= 2
        return {
            "mode": "enforce",
            "limit": 5000,
            "prompt_tokens_local": 3000 if not over_limit else 9000,
            "comparison_offset": 0,
            "prompt_tokens_reconciled": 3000 if not over_limit else 9000,
            "output_allowance": 2048,
            "safety_margin": 128,
            "budget_total": 5176 if not over_limit else 11176,
            "over_limit": over_limit,
        }

    endpoint = runner.Endpoint(
        FAKE_KEY,
        timeout=5,
        pause=0,
        transport=transport,
        retry_cooldown=0,
        token_gate=gate,
    )

    payload = {
        "model": runner.MODEL,
        "messages": [{"role": "user", "content": "retry me"}],
        "max_tokens": 2048,
    }

    entry, response = asyncio.run(endpoint.complete(payload))

    assert response is None
    assert len(calls) >= 2
    assert len(transport.payloads) == 1
    assert endpoint.sent == 1
    assert entry["outcome"] == "context_budget_exceeded"
    assert entry["error_kind"] == "context_budget_exceeded"
    assert entry["token_budget"]["over_limit"] is True
    assert entry["timeout_retry"]["token_budget"]["over_limit"] is False


# --------------------------------------------------------------------------- #
# 01A-220 verifier follow-up: runs without the tokenizer files, pinned files,
# the size of a compacted request, and the evidence of the real output allowance
# --------------------------------------------------------------------------- #


def _plain_main(monkeypatch, tmp_path, argv):
    """main() with a fake campaign; returns (status, run_campaign kwargs, out)."""
    monkeypatch.setattr(runner, "default_lock_dir", lambda: tmp_path / "lock")
    monkeypatch.setenv("CLIMATEGPT_TEAM_A_KEY", FAKE_KEY)
    for name in ("CLIMATEGPT_BASE_URL", "CLIMATEGPT_MODEL"):
        monkeypatch.delenv(name, raising=False)
    seen = {}

    async def fake_campaign(key, timeout, cases, **kwargs):
        seen.update(kwargs)
        return {
            "mcp_tools": [],
            "records": [],
            "aborted": None,
            "requests_sent": 0,
            "request_errors": 0,
        }

    monkeypatch.setattr(runner, "run_campaign", fake_campaign)
    out = tmp_path / "run.json"
    status = runner.main(
        ["--out", str(out), "--mode", "baseline", "--only", "Q01"] + argv
    )
    return status, seen, json.loads(out.read_text())


def test_a_run_without_the_tokenizer_files_has_no_gate_and_says_disabled(
    monkeypatch, tmp_path
):
    status, seen, evidence = _plain_main(monkeypatch, tmp_path, ["--no-pause"])

    assert status == 0
    assert seen["token_gate"] is None
    assert seen["request_settings"] == {"max_tokens": 2048}
    gate = evidence["config"]["token_gate_01A_220"]
    assert gate["mode"] == "disabled"
    assert gate["tokenizer"] is None


def test_the_evidence_records_the_requested_output_allowance(monkeypatch, tmp_path):
    _, seen, evidence = _plain_main(
        monkeypatch, tmp_path, ["--no-pause", "--token-output-allowance", "512"]
    )

    assert seen["request_settings"] == {"max_tokens": 512}
    assert evidence["config"]["request_settings"] == {"max_tokens": 512}


def test_enforce_mode_without_the_files_is_refused(monkeypatch, tmp_path, capsys):
    with pytest.raises(SystemExit) as refused:
        _plain_main(
            monkeypatch, tmp_path, ["--no-pause", "--token-gate-mode", "enforce"]
        )

    assert refused.value.code == 2
    assert "required with --token-gate-mode enforce" in capsys.readouterr().err


def test_a_tokenizer_with_another_hash_is_refused_unless_allowed(
    monkeypatch, tmp_path, capsys
):
    argv = _argv(tmp_path / "x.json")[:-1]  # the files, without the allow flag
    with pytest.raises(SystemExit) as refused:
        _plain_main(monkeypatch, tmp_path, argv[argv.index("--no-pause") :])

    assert refused.value.code == 2
    err = capsys.readouterr().err
    assert "expected 5f9e4d49" in err
    assert "--allow-unpinned-token-files" in err


def test_a_compacted_request_records_the_size_that_is_sent():
    transport = FakeTransport([completion("done")])

    def gate(payload):
        has_tool_round = any(m.get("role") == "tool" for m in payload["messages"])
        return {"mode": "enforce", "over_limit": has_tool_round}

    endpoint = runner.Endpoint(
        FAKE_KEY, timeout=5, pause=0, transport=transport, token_gate=gate
    )
    payload = {
        "model": runner.MODEL,
        "messages": [
            {"role": "user", "content": "first?"},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "c1",
                        "type": "function",
                        "function": {"name": "t", "arguments": "{}"},
                    }
                ],
            },
            {"role": "tool", "tool_call_id": "c1", "content": "x" * 5000},
            {"role": "assistant", "content": "answer one"},
            {"role": "user", "content": "second?"},
        ],
        "max_tokens": 2048,
    }

    entry, _ = asyncio.run(endpoint.complete(payload))

    sent = transport.payloads[0]
    assert len(sent["messages"]) == 3  # the tool round collapsed
    assert entry["messages"] == 3
    assert entry["request_bytes"] == len(json.dumps(sent).encode())
    assert entry["original_messages"] == 5
    assert entry["original_request_bytes"] > 5000 > entry["request_bytes"]
    assert (
        entry["token_budget"]["compaction"][0]["action"] == "collapse_completed_round"
    )


# 01A-216: model-facing MCP result has one canonical representation
# --------------------------------------------------------------------------- #


def test_mcp_payload_prefers_structured_content_over_text_copy():
    """Aurora adapter sends the structured MCP payload, not a duplicate text copy."""
    from types import SimpleNamespace

    from scripts.integration.climategpt_mcp_nl import _mcp_payload

    compact = {
        "status": "available",
        "format_version": "01A-216-test",
        "rows": [["A", 4.01], ["B", 3.52]],
    }

    result = SimpleNamespace(
        structured_content=compact,
        # Deliberately different content: if the adapter accidentally combines
        # both representations this marker would reach the model context.
        content=[
            SimpleNamespace(
                type="text",
                text='{"FULL_DUPLICATE_SHOULD_NOT_REACH_MODEL": true}',
            )
        ],
        is_error=False,
    )

    payload = _mcp_payload(result)

    assert payload == compact
    assert "FULL_DUPLICATE_SHOULD_NOT_REACH_MODEL" not in json.dumps(payload)


def test_model_facing_tool_result_uses_dense_json():
    client = FakeClient()
    transport = FakeTransport(
        [
            completion(
                tool_calls=[
                    {
                        "id": "call_dense",
                        "type": "function",
                        "function": {
                            "name": AT_LOCATION,
                            "arguments": json.dumps({"place": "Fairfax, VA (GMU)"}),
                        },
                    }
                ]
            ),
            completion("About 4.01 kWh/kWp/day."),
        ]
    )

    run(
        [CASES["Q01"]],
        mode=MODE_MCP,
        transport=transport,
        mcp_session=lambda: client,
    )

    tool_message = next(
        message
        for message in transport.payloads[1]["messages"]
        if message["role"] == "tool"
    )

    expected = {"value": 4.01, "unit": "kWh/kWp/day"}
    assert tool_message["content"] == json.dumps(
        expected,
        separators=(",", ":"),
    )
    assert ": " not in tool_message["content"]
    assert ", " not in tool_message["content"]


def test_mcp_payload_uses_text_only_when_structured_content_is_absent():
    """Fallback remains available for MCP results without structured content."""
    from types import SimpleNamespace

    from scripts.integration.climategpt_mcp_nl import _mcp_payload

    result = SimpleNamespace(
        structured_content=None,
        content=[SimpleNamespace(type="text", text='{"status":"available"}')],
        is_error=False,
    )

    assert _mcp_payload(result) == {"text": ['{"status":"available"}']}
