"""Offline tests for the 01A-121 runner's non-network logic."""

import json

from scripts.integration.climategpt_mcp_nl import (
    AT_LOCATION,
    LIST_GEOGRAPHIES,
    QUESTIONS,
    grade,
    openai_tools,
    parse_calls,
    tool_errors,
)

ALLOWED = {AT_LOCATION, LIST_GEOGRAPHIES}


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


def record(calls=(), answer="", failure=None):
    result = {
        "tool_calls": [
            {"name": name, "arguments": {}, "mcp_is_error": error}
            for name, error in calls
        ],
        "final_response": answer,
    }
    if failure:
        result["failure"] = failure
    return result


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


def test_grade_passes_when_tool_succeeds_and_value_reported():
    case = {"tools": [AT_LOCATION], "values": [4.01]}
    assert grade(case, record([(AT_LOCATION, False)], "About 4.01 kWh")) == (
        "pass",
        [],
    )


def test_grade_requires_a_successful_expected_call():
    case = {"tools": [AT_LOCATION], "values": []}
    verdict, reasons = grade(case, record([(AT_LOCATION, True)], "null"))
    assert verdict == "fail"
    assert reasons == ["expected_tool_never_succeeded:" + AT_LOCATION]


def test_grade_flags_missing_value_and_tool_for_out_of_scope():
    verdict, reasons = grade(
        {"tools": [AT_LOCATION], "values": [4.14]},
        record([(AT_LOCATION, False)], "4.01"),
    )
    assert reasons == ["expected_value_missing:4.14"]
    verdict, reasons = grade({"no_tool": True}, record([(AT_LOCATION, False)], "no"))
    assert reasons == ["tool_called_for_out_of_scope_question"]


def test_grade_reports_transport_failure_first():
    assert grade({"tools": []}, record(failure="timeout")) == ("fail", ["timeout"])


def test_tool_errors_counts_rejected_calls():
    assert tool_errors(record([(AT_LOCATION, True), (AT_LOCATION, False)])) == 1


def test_question_set_is_unique_and_covers_each_tool():
    ids = [q["id"] for q in QUESTIONS]
    assert len(ids) == len(set(ids))
    tools = {tool for q in QUESTIONS for tool in q.get("tools", [])}
    assert len(tools) == 3
    assert sum(bool(q.get("no_tool")) for q in QUESTIONS) >= 2
