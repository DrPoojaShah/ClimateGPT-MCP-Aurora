"""Offline tests for the 01A-221 conversation memory. No network, no MCP server."""

import ast
import copy
import inspect
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.evaluation import (
    memory_live_check,
    memory_replay,
    step_records,
    token_profile,
)
from scripts.integration import climategpt_mcp_nl as runner
from scripts.integration import conversation_memory as memory
from scripts.integration.climategpt_mcp_nl import AREA_MEAN, AT_LOCATION, MODE_BASELINE
from tests.unit.test_climategpt_mcp_nl import (
    FAKE_KEY,
    FakeClient,
    FakeTransport,
    completion,
    message,
    run,
)

ROOT = Path(__file__).resolve().parents[2]
DRY_RUN = ROOT / "docs/evaluation/01A-169/dry-run-mcp-2026-10-27-steps.json"
BEFORE_SAMPLE = ROOT / "docs/evaluation/01A-223/01A-223-mcp-20261103-steps.json"
COMPACT = ROOT / "docs/evaluation/01A-216/final-format-all-affected/steps.json"
BANK = ROOT / "docs/testing/01A-151-question-generation/question_bank.csv"
SYSTEM = {"role": "system", "content": "You can call tools."}
LEDGER = memory.MemoryConfig()


def gsa(place_id, value, status="available", reason=None):
    return {
        "record_id": "gsa:PVOUT:" + place_id,
        "record_kind": "point_value",
        "layer": "PVOUT",
        "value": value,
        "unit": "kWh/kWp/day",
        "status": status,
        "reason": reason,
        "period_description": "long-term average; regional window 1994-2025",
        "provisional": False,
        "coverage": None,
    }


def call(call_id, name, arguments):
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": call_id,
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments)},
            }
        ],
    }


def result(call_id, payload):
    return {"role": "tool", "tool_call_id": call_id, "content": json.dumps(payload)}


def three_turns():
    """Madrid, then Berlin, then 'the difference between the two' (B253)."""
    return [
        SYSTEM,
        {
            "role": "user",
            "content": "What is the typical solar PV potential in Madrid?",
        },
        call("a", AT_LOCATION, {"place": "Madrid, Spain"}),
        result("a", gsa("madrid-spain", 4.5320000648498535)),
        {"role": "assistant", "content": "Madrid: about 4.53 kWh/kWp/day."},
        {"role": "user", "content": "And in Berlin?"},
        call("b", AT_LOCATION, {"place": "Berlin, Germany"}),
        result("b", gsa("berlin-germany", 2.931999921798706)),
        {"role": "assistant", "content": "Berlin: about 2.93 kWh/kWp/day."},
        {"role": "user", "content": "What is the difference between the two?"},
    ]


def stored_multi_turn(path):
    document = json.loads(path.read_text(encoding="utf-8"))
    tools = document["run"].get("tools_sent") or []
    for record in document["records"]:
        messages = (record.get("context") or {}).get("messages") or []
        if sum(m["role"] == "user" for m in messages) > 1:
            yield record, tools


# --------------------------------------------------------------------------- #
# The request view
# --------------------------------------------------------------------------- #


def test_first_turn_view_is_the_audit_log_itself():
    audit = [
        SYSTEM,
        {"role": "user", "content": "PV potential in Madrid?"},
        call("a", AT_LOCATION, {"place": "Madrid, Spain"}),
        result("a", gsa("madrid-spain", 4.532)),
    ]
    view = memory.build_view(audit, LEDGER)
    assert view.messages == audit
    assert view.messages is not audit
    assert view.ledger is None
    assert view.source_index == [0, 1, 2, 3]
    assert view.info["earlier_tool_results_not_resent"] == 0


def test_view_is_system_with_ledger_then_dialogue_window_then_current_turn():
    audit = three_turns() + [
        call("c", AT_LOCATION, {"place": "Madrid, Spain"}),
        result("c", gsa("madrid-spain", 4.5320000648498535)),
    ]
    before = copy.deepcopy(audit)
    view = memory.build_view(audit, LEDGER)
    assert audit == before  # the audit log is never changed
    assert [m["role"] for m in view.messages] == [
        "system",
        "user",
        "assistant",
        "user",
        "assistant",
        "tool",
    ]
    system = view.messages[0]["content"]
    assert system.startswith(SYSTEM["content"] + "\n\n" + memory.LEDGER_HEADER)
    # the dialogue window is the last completed turn, word for word
    assert view.messages[1]["content"] == "And in Berlin?"
    assert view.messages[2] == {
        "role": "assistant",
        "content": "Berlin: about 2.93 kWh/kWp/day.",
    }
    # the current turn is unchanged, with its tool call and its result
    assert view.messages[3:] == audit[9:]
    assert view.source_index == [None, 5, 8, 9, 10, 11]
    assert view.info["earlier_tool_results_not_resent"] == 2
    assert view.info["audit_messages"] == 12 and view.info["messages_sent"] == 6


def test_ledger_keeps_both_values_with_places_and_units_for_b253():
    view = memory.build_view(three_turns(), LEDGER)
    text = view.ledger["text"]
    assert (
        "- [turn 1, call_1] Madrid, Spain; PVOUT; long-term average; value: "
        "4.5320000648498535 kWh/kWp/day; status available" in text
    )
    assert (
        "- [turn 2, call_2] Berlin, Germany; PVOUT; long-term average; value: "
        "2.931999921798706 kWh/kWp/day; status available" in text
    )
    # the user's words of the turn before the dialogue window are quoted
    assert (
        '- [turn 1, user] "What is the typical solar PV potential in Madrid?"' in text
    )
    assert [f["evidence"] for f in view.ledger["facts"]] == ["call_1", "call_2"]


def test_earlier_tool_results_are_never_resent():
    audit = three_turns()
    audit[3] = result("a", {**gsa("madrid-spain", 4.532), "marker": "EARLIER_RESULT_1"})
    audit[7] = result(
        "b", {**gsa("berlin-germany", 2.932), "marker": "EARLIER_RESULT_2"}
    )
    audit += [
        call("c", AREA_MEAN, {"area_name": "Virginia bounding box"}),
        result("c", {**gsa("virginia-bbox", 3.93), "marker": "CURRENT_RESULT"}),
    ]
    view = memory.build_view(audit, LEDGER)
    sent = json.dumps(view.messages)
    assert "EARLIER_RESULT_1" not in sent and "EARLIER_RESULT_2" not in sent
    assert "CURRENT_RESULT" in sent  # the current turn keeps its result in full
    assert [m["tool_call_id"] for m in view.messages if m["role"] == "tool"] == ["c"]
    assert memory.unpaired_tool_call_ids(view.messages) == {
        "calls_without_result": [],
        "results_without_call": [],
    }


def test_reasoning_and_earlier_tool_calls_are_not_replayed():
    audit = three_turns()
    audit[2]["reasoning_content"] = "HIDDEN_REASONING"
    audit[4]["reasoning_content"] = "HIDDEN_REASONING"
    audit[8]["reasoning_content"] = "HIDDEN_REASONING"
    view = memory.build_view(audit, LEDGER)
    assert "HIDDEN_REASONING" not in json.dumps(view.messages)
    assert not any(m.get("tool_calls") for m in view.messages)


def test_dialogue_window_size_is_configurable():
    none = memory.build_view(three_turns(), memory.MemoryConfig(dialogue_turns=0))
    assert [m["role"] for m in none.messages] == ["system", "user"]
    assert len(none.ledger["user_turns"]) == 2  # both earlier questions are quoted
    both = memory.build_view(three_turns(), memory.MemoryConfig(dialogue_turns=5))
    assert [m["role"] for m in both.messages] == [
        "system",
        "user",
        "assistant",
        "user",
        "assistant",
        "user",
    ]
    assert both.ledger["user_turns"] == []


def test_long_earlier_answer_is_shortened_and_says_so():
    audit = three_turns()
    audit[8]["content"] = "Berlin is 2.93 kWh/kWp/day. " + "More detail. " * 400
    view = memory.build_view(audit, memory.MemoryConfig(max_answer_chars=200))
    answer = view.messages[2]["content"]
    assert answer.startswith("Berlin is 2.93 kWh/kWp/day.")
    assert "[Earlier answer shortened by the client: first" in answer
    assert len(answer) < 320
    assert view.info["earlier_answers_shortened"] == 1


def test_ledger_limit_drops_the_oldest_facts_and_says_so():
    audit = [SYSTEM]
    for index in range(4):
        audit += [
            {"role": "user", "content": "Place %d?" % index},
            call("c%d" % index, AT_LOCATION, {"place": "Place %d" % index}),
            result("c%d" % index, gsa("place-%d" % index, 4.0 + index)),
            {"role": "assistant", "content": "Answer %d." % index},
        ]
    audit.append({"role": "user", "content": "Which was highest?"})
    view = memory.build_view(audit, memory.MemoryConfig(max_facts=2))
    assert [f["place"] for f in view.ledger["facts"]] == ["Place 2", "Place 3"]
    assert view.ledger["dropped"] == 2
    assert "2 older facts are no longer in this memory" in view.ledger["text"]
    assert view.info["ledger_facts_dropped"] == 2


def test_the_same_fact_from_a_repeated_call_is_kept_once():
    audit = three_turns()[:5]
    audit[4:4] = [
        call("a2", AT_LOCATION, {"place": "Madrid, Spain"}),
        result("a2", gsa("madrid-spain", 4.5320000648498535)),
    ]
    audit.append({"role": "user", "content": "And per year?"})
    view = memory.build_view(audit, LEDGER)
    assert len(view.ledger["facts"]) == 1
    assert view.info["earlier_tool_results_not_resent"] == 2


def test_invalid_settings_are_rejected():
    with pytest.raises(ValueError):
        memory.MemoryConfig(dialogue_turns=-1)
    with pytest.raises(ValueError):
        memory.MemoryConfig(max_facts=0)
    with pytest.raises(ValueError):
        memory.MemoryConfig(max_answer_chars=True)


# --------------------------------------------------------------------------- #
# Facts from tool results
# --------------------------------------------------------------------------- #


def test_status_and_reason_are_kept_when_there_is_no_value():
    unsupported = {
        "status": "unsupported",
        "value": None,
        "reason": "temporal_not_available",
        "message": "GSA pilot PVOUT provides long-term annual climatology only.",
    }
    (fact,) = memory.facts_from_result(
        AT_LOCATION, {"place": "Norfolk, VA"}, json.dumps(unsupported)
    )
    assert fact["place"] == "Norfolk, VA" and fact["value"] is None
    assert fact["status"] == "unsupported"
    assert fact["reason"] == "temporal_not_available"
    masked = gsa("reykjavik-iceland", None, "unavailable", "masked_in_bounds")
    (fact,) = memory.facts_from_result(AT_LOCATION, {"place": "Reykjavik"}, masked)
    assert (fact["value"], fact["status"], fact["reason"]) == (
        None,
        "unavailable",
        "masked_in_bounds",
    )


def test_an_error_result_names_what_was_asked_for():
    """With several calls in one turn the ledger must say which one failed."""
    failed = {"error": {"type": "place_not_found", "message": "no such place"}}
    audit = [
        SYSTEM,
        {"role": "user", "content": "Compare Richmond, Roanoke and Blacksburg."},
        call("a", AT_LOCATION, {"place": "Richmond, VA"}),
        result("a", gsa("richmond-va", 4.136)),
        call("b", AT_LOCATION, {"place": "Roanoke, VA"}),
        result("b", failed),
        call("c", AT_LOCATION, {"place": "Blacksburg, VA"}),
        result("c", gsa("blacksburg-va", 4.092)),
        {"role": "assistant", "content": "Richmond 4.14, Blacksburg 4.09."},
        {"role": "user", "content": "Which one is missing?"},
    ]
    view = memory.build_view(audit, LEDGER)
    richmond, roanoke, blacksburg = view.ledger["facts"]
    assert roanoke["place"] == "Roanoke, VA" and roanoke["value"] is None
    assert (roanoke["status"], roanoke["reason"]) == ("error", "place_not_found")
    assert roanoke["evidence"] == "call_2"
    assert (
        "- [turn 1, call_2] Roanoke, VA; status error (place_not_found); no such place"
        in view.ledger["text"]
    )
    assert richmond["place"] == "Richmond, VA" and blacksburg["value"] == 4.092


def test_error_and_budget_results_keep_parameter_and_period_of_the_call():
    arguments = {
        "place": "Seattle, US",
        "parameters": ["cloud_amount"],
        "start_date": "2016-01-01",
        "end_date": "2025-12-31",
    }
    (fact,) = memory.facts_from_result(
        runner.NASA_DAILY,
        arguments,
        {"error": {"type": "invalid_parameter", "message": "At most 31 values."}},
    )
    assert fact["place"] == "Seattle, US" and fact["parameter"] == "cloud_amount"
    assert fact["period"] == "2016-01-01 to 2025-12-31"
    assert (fact["status"], fact["reason"]) == ("error", "invalid_parameter")
    # the 01A-217 budget message of a tool call that did not run
    budget = runner._budget_response(
        runner.STOP_DUPLICATE_LOOP, "max_duplicate_calls", 2
    )
    (fact,) = memory.facts_from_result(
        "compare_nasa_power_periods_at_location",
        {
            "place": "Cairo, Egypt",
            "parameter": "air_temperature_mean",
            "period_1_start_year": 2001,
            "period_1_end_year": 2010,
            "period_2_start_year": 2011,
            "period_2_end_year": 2020,
        },
        json.dumps(budget),
    )
    assert fact["place"] == "Cairo, Egypt"
    assert fact["parameter"] == "air_temperature_mean"
    assert fact["period"] == "2001-2010 and 2011-2020"
    assert (fact["status"], fact["reason"]) == ("error", "duplicate_loop")
    assert "not executed" in fact["note"]
    # a seasonal call names its years
    (fact,) = memory.facts_from_result(
        "get_nasa_power_seasonal_cycle_at_location",
        {"place": "Jakarta, Indonesia", "start_year": 2015, "end_year": 2020},
        {"status": "unavailable", "value": None, "reason": "insufficient_data"},
    )
    assert (fact["place"], fact["period"]) == ("Jakarta, Indonesia", "2015-2020")
    # an error with no arguments still gives a fact, without a place
    (fact,) = memory.facts_from_result("some_tool", None, {"error": {"type": "x"}})
    assert fact["place"] is None and fact["status"] == "error" and fact["note"] is None


def test_provisional_and_coverage_flags_are_kept():
    record = {
        **gsa("virginia-bbox", 3.9276),
        "record_kind": "area_statistic",
        "area_name": "Virginia bounding box",
        "statistic": "mean",
        "coverage": 0.973362,
        "completeness": "partial",
        "provisional": True,
    }
    (fact,) = memory.facts_from_result(AREA_MEAN, {}, record)
    assert fact["place"] == "Virginia bounding box" and fact["statistic"] == "mean"
    assert fact["provisional"] is True and fact["coverage"] == "0.973362 (partial)"
    line = memory._fact_line({"turn": 1, "evidence": "call_1", **fact})
    assert "; provisional; coverage 0.973362 (partial)" in line


def daily(values, parameter="air_temperature_daily_maximum", layer="T2M_MAX"):
    fields = ["date", "value", "status", "reason", "provisional", "temporal"]
    return {
        "series": {
            "place": "Phoenix, US",
            "start_date": values[0][0],
            "end_date": values[-1][0],
            "parameter_series": [
                {
                    "parameter": parameter,
                    "layer": layer,
                    "unit": "degC",
                    "value_fields": fields,
                    "values": [
                        [date, value, "available", None, False, "historical_dated"]
                        for date, value in values
                    ],
                }
            ],
        }
    }


def test_daily_series_keeps_the_hottest_day_with_its_date_for_b256():
    july = [("2023-07-%02d" % day, 41.0 + (day % 7) * 0.5) for day in range(1, 32)]
    july[25] = ("2023-07-26", 47.49)
    july[30] = ("2023-07-31", 40.51)
    facts = memory.facts_from_result(runner.NASA_DAILY, {}, daily(july))
    assert len(facts) == 2
    highest, lowest = facts
    assert highest["period"] == "2023-07-26" and highest["value"] == 47.49
    assert highest["statistic"] == "highest daily value in 2023-07-01 to 2023-07-31"
    assert highest["unit"] == "degC" and highest["place"] == "Phoenix, US"
    assert lowest["period"] == "2023-07-31" and lowest["value"] == 40.51
    # the other 29 days are dropped, and the ledger says how to get them
    assert "call the tool again for any other day" in highest["note"]


def test_short_daily_series_keeps_every_value():
    facts = memory.facts_from_result(
        runner.NASA_DAILY,
        {},
        daily([("2020-01-15", 23.08)], "air_temperature_mean", "T2M"),
    )
    (fact,) = facts
    assert (fact["period"], fact["value"], fact["statistic"]) == (
        "2020-01-15",
        23.08,
        "daily value",
    )
    assert fact["parameter"] == "air_temperature_mean (T2M)"


def test_compact_comparison_period_and_seasonal_formats():
    comparison = {
        "status": "available",
        "format_version": "01A-216-v1.3",
        "summary": {
            "places": ["Richmond, VA", "Roanoke, VA"],
            "direction": "A minus B",
        },
        "header": {"layer": "PVOUT", "unit": "kWh/kWp/day", "provisional": False},
        "row_fields": ["operand", "place", "record_id", "schema_version", "status"],
        "rows": [
            ["A", "Richmond, VA", "gsa:PVOUT:richmond-va", "0.1.0", "available"],
            ["B", "Roanoke, VA", "gsa:PVOUT:roanoke-va", "0.1.0", "available"],
        ],
        "values": {"A": 4.136, "B": 4.088},
        "comparison": {"difference": 0.048, "status": "available"},
    }
    facts = memory.facts_from_result(runner.COMPARE, {}, comparison)
    assert [(f["place"], f["value"]) for f in facts[:2]] == [
        ("Richmond, VA", 4.136),
        ("Roanoke, VA", 4.088),
    ]
    assert facts[2]["statistic"] == "difference, Richmond, VA minus Roanoke, VA"
    assert facts[2]["value"] == 0.048

    period = {
        "status": "available",
        "format_version": "01A-216-v1.2",
        "summary": {
            "place": "Riyadh, Saudi Arabia",
            "parameter": "air_temperature_mean",
            "period_1": [2001, 2010],
            "period_2": [2011, 2020],
            "direction": "period 2 minus period 1",
        },
        "header": {"layer": "T2M", "unit": "degC"},
        "period_row_fields": [
            "period",
            "start_year",
            "end_year",
            "value",
            "status",
            "temporal_interpretation",
            "provisional",
            "n_expected",
            "n_valid",
        ],
        "period_rows": [
            [1, 2001, 2010, 25.93, "available", "historical_dated", False, 10, 10],
            [2, 2011, 2020, 26.03, "available", "historical_dated", False, 10, 10],
        ],
        "comparison": {"difference": 0.1, "status": "available"},
        "annual_rows": [[2001, 25.0]],
    }
    facts = memory.facts_from_result(
        "compare_nasa_power_periods_at_location", {}, period
    )
    assert [(f["period"], f["value"]) for f in facts] == [
        ("2001-2010", 25.93),
        ("2011-2020", 26.03),
        ("2001-2010 and 2011-2020", 0.1),
    ]
    assert facts[0]["parameter"] == "air_temperature_mean (T2M)"
    assert facts[0]["coverage"] == "10 of 10 years"
    assert "annual means are not kept" in facts[2]["note"]

    seasonal = {
        "status": "available",
        "format_version": "01A-216-v1.1r1",
        "summary": {
            "place": "Fairfax, VA (GMU)",
            "parameter": "solar_irradiance_all_sky",
            "years": [2011, 2020],
            "max_month": 6,
            "min_month": 12,
            "seasonal_range": 4.43,
        },
        "header": {"layer": "ALLSKY_SFC_SW_DWN", "unit": "kWh/m2/day"},
        "row_fields": ["month", "value"],
        "rows": [[month, 2.0 + month / 10] for month in range(1, 13)],
    }
    (fact,) = memory.facts_from_result(
        "get_nasa_power_seasonal_cycle_at_location", {}, seasonal
    )
    assert fact["period"] == "2011-2020" and fact["statistic"] == "monthly means"
    assert fact["value"].startswith("Jan 2.1, Feb 2.2")
    assert fact["value"].endswith("Dec 3.2")
    assert "highest month Jun; lowest month Dec; seasonal range 4.43" in fact["note"]


def test_unknown_results_are_not_guessed():
    for content in ("not json", json.dumps({"sources": [{"source": "gsa"}]}), "{}"):
        (fact,) = memory.facts_from_result("some_tool", {}, content)
        assert fact["value"] is None and fact["status"] == "not_kept"
        assert "call" in fact["note"]


def test_ledger_reads_only_the_audit_log():
    """The builders take the messages and the settings, and nothing else."""
    for function in (memory.build_view, memory.build_ledger):
        names = list(inspect.signature(function).parameters)
        assert names[:2] == ["messages", "config"]
        assert not {"case", "expected", "bank", "record"} & set(names)
    source = inspect.getsource(memory)
    for word in ("expected_answer", "answer_spec", "bank_label", "evaluation_criteria"):
        assert word not in source
    # the module imports nothing of the project: no bank, no grader, no runner
    imported = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module)
    assert imported == {"__future__", "copy", "json", "dataclasses"}


# --------------------------------------------------------------------------- #
# The runner
# --------------------------------------------------------------------------- #


class NamedClient(FakeClient):
    """Returns a different, recognisable result for every tool call."""

    async def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        number = len(self.calls)
        return SimpleNamespace(
            structured_content={
                **gsa("place-%d" % number, 4.0 + number / 100),
                "marker": "TOOL_RESULT_%d" % number,
            },
            content=[],
            is_error=False,
        )


def multi_turn_run(**kwargs):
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
    client = NamedClient()
    outcome = run([case], transport=transport, mcp_session=lambda: client, **kwargs)
    return case, transport, outcome


def test_runner_default_is_off_and_sends_the_whole_conversation():
    _, args = runner.parse_args(["--out", "x.json"])
    assert args.conversation_memory == "off"
    assert runner.memory_from_args(args) is None
    assert runner.memory_config("mcp", args) == {"mode": "off"}
    _, transport, outcome = multi_turn_run()
    last = transport.payloads[-1]["messages"]
    assert [m["role"] for m in last] == [
        "system",
        "user",
        "assistant",
        "tool",
        "assistant",
        "user",
        "assistant",
        "tool",
    ]
    assert "TOOL_RESULT_1" in json.dumps(last)
    (record,) = outcome["records"]
    assert "conversation_memory" not in record
    assert all("conversation_memory" not in r for r in record["requests"])


def test_runner_with_memory_sends_the_view_and_keeps_the_full_audit_log():
    case, transport, outcome = multi_turn_run(memory=LEDGER, record_reasoning=True)
    (record,) = outcome["records"]
    assert record["verdict"] == "pass"
    # first turn: unchanged
    assert [m["role"] for m in transport.payloads[1]["messages"]] == [
        "system",
        "user",
        "assistant",
        "tool",
    ]
    assert transport.payloads[0]["messages"][0]["content"] == runner.SYSTEM_PROMPT
    # second turn: the earlier tool result is not resent, in either request
    for payload in transport.payloads[2:]:
        sent = json.dumps(payload["messages"])
        assert "TOOL_RESULT_1" not in sent
        assert memory.LEDGER_HEADER in payload["messages"][0]["content"]
        assert "4.01 kWh/kWp/day; status available" in payload["messages"][0]["content"]
        assert memory.unpaired_tool_call_ids(payload["messages"]) == {
            "calls_without_result": [],
            "results_without_call": [],
        }
    last = transport.payloads[3]["messages"]
    assert [m["role"] for m in last] == [
        "system",
        "user",
        "assistant",
        "user",
        "assistant",
        "tool",
    ]
    assert last[1]["content"] == case["history"][0]
    assert last[2]["content"] == "Fairfax is 4.01 kWh/kWp/day."
    assert "TOOL_RESULT_2" in last[5]["content"]
    assert "reasoning_content" not in json.dumps(last)
    # the audit log still holds every message, with both raw tool results
    audit = record["messages"]
    assert [m["role"] for m in audit] == [
        "system",
        "user",
        "assistant",
        "tool",
        "assistant",
        "user",
        "assistant",
        "tool",
        "assistant",
    ]
    assert audit[0]["content"] == runner.SYSTEM_PROMPT
    assert "TOOL_RESULT_1" in audit[3]["content"]
    assert "TOOL_RESULT_2" in audit[7]["content"]
    assert [c["mcp_result"]["marker"] for c in record["tool_calls"]] == [
        "TOOL_RESULT_1",
        "TOOL_RESULT_2",
    ]
    # evidence of what each request carried
    infos = [r["conversation_memory"] for r in record["requests"]]
    assert [i["turn"] for i in infos] == [1, 1, 2, 2]
    assert [i["earlier_tool_results_not_resent"] for i in infos] == [0, 0, 1, 1]
    assert [i["audit_messages"] for i in infos] == [2, 4, 6, 8]
    assert [r["messages"] for r in record["requests"]] == [2, 4, 4, 6]
    (ledger,) = record["conversation_memory"]["ledgers"]
    assert ledger["turn"] == 2 and len(ledger["facts"]) == 1
    assert record["conversation_memory"]["mode"] == "ledger"
    assert record["conversation_memory"]["version"] == memory.VERSION


def test_memory_is_not_applied_in_baseline_mode():
    _, args = runner.parse_args(
        ["--out", "x.json", "--mode", "baseline", "--conversation-memory", "ledger"]
    )
    assert runner.memory_config(MODE_BASELINE, args)["mode"] == "off"
    assert runner.memory_config(MODE_BASELINE, args)["requested"] == "ledger"
    assert runner.memory_config("mcp", args) == LEDGER.as_config()


def test_parse_args_checks_the_memory_settings():
    _, args = runner.parse_args(
        [
            "--out",
            "x.json",
            "--conversation-memory",
            "ledger",
            "--memory-dialogue-turns",
            "2",
            "--memory-max-facts",
            "10",
        ]
    )
    config = runner.memory_from_args(args)
    assert (config.dialogue_turns, config.max_facts) == (2, 10)
    for bad in (["--memory-dialogue-turns", "-1"], ["--memory-max-facts", "0"]):
        with pytest.raises(SystemExit):
            runner.parse_args(["--out", "x.json", *bad])


def test_ledger_is_never_built_from_expected_answers_or_bank_labels():
    """Every case field that holds an expected answer or a label is poisoned.

    Reading one before the request leaves raises; none of the values may reach
    a payload, a ledger or the request evidence.
    """
    forbidden = {
        "expected_answer",
        "expected_value",
        "bank_label",
        "review",
        "values",
        "any_of",
        "names",
        "answer_spec",
        "evaluation_criteria",
        "expected_status",
    }
    guard = {"before_transport": True}

    class ProtectedCase(dict):
        def __getitem__(self, key):
            if guard["before_transport"] and key in forbidden:
                raise AssertionError("case field read before transport: %s" % key)
            return super().__getitem__(key)

        def get(self, key, default=None):
            if guard["before_transport"] and key in forbidden:
                raise AssertionError("case field read before transport: %s" % key)
            return super().get(key, default)

    class GuardedTransport(FakeTransport):
        def __call__(self, url, key, payload, timeout):
            guard["before_transport"] = False
            try:
                return super().__call__(url, key, payload, timeout)
            finally:
                guard["before_transport"] = True

    case = ProtectedCase(copy.deepcopy(runner.ALL_CASES["P-T01"]))
    secrets = {name: "SECRET_%s" % name.upper() for name in forbidden}
    for name, secret in secrets.items():
        dict.__setitem__(case, name, secret)
    first = message((AT_LOCATION, json.dumps({"place": "Fairfax, VA (GMU)"})))
    transport = GuardedTransport(
        [
            completion(tool_calls=first["tool_calls"]),
            completion("Fairfax is 4.01 kWh/kWp/day."),
            completion("The Virginia mean is 3.93 kWh/kWp/day."),
        ]
    )
    endpoint = runner.Endpoint(FAKE_KEY, timeout=5, pause=0, transport=transport)
    record, _ = runner.asyncio.run(
        runner._run_mcp_case(
            endpoint,
            NamedClient(),
            [],
            {AT_LOCATION, AREA_MEAN},
            case,
            1,
            True,
            memory=LEDGER,
        )
    )
    assert len(transport.payloads) == 3
    written = json.dumps(
        [transport.payloads, record["conversation_memory"], record["requests"]]
    )
    for secret in secrets.values():
        assert secret not in written
    assert record["conversation_memory"]["ledgers"][0]["facts"]


def test_step_records_carry_the_memory_evidence(tmp_path):
    _, _, outcome = multi_turn_run(memory=LEDGER, record_reasoning=True)
    _, args = runner.parse_args(
        ["--out", str(tmp_path / "e.json"), "--conversation-memory", "ledger"]
    )
    args.steps_out = tmp_path / "s.json"
    args.only = ["P-T01"]
    args.question_set = "all"
    evidence = runner.build_evidence("mcp", args, outcome, "start", "end")
    assert evidence["config"]["conversation_memory_01A_221"] == LEDGER.as_config()
    document = step_records.to_step_records(evidence)
    assert document["run"]["conversation_memory_01A_221"]["mode"] == "ledger"
    assert "full audit log" in document["description"]
    (record,) = document["records"]
    assert record["context"]["conversation_memory"]["ledgers"][0]["turn"] == 2
    rounds = record["step_5_tool_selection"]["rounds"]
    assert [r["conversation_memory"]["turn"] for r in rounds] == [1, 1, 2, 2]
    # the token profile rebuilds the view of each request from the audit log
    config = token_profile.memory_of(document["run"])
    assert config == LEDGER
    requests = list(token_profile.requests_of(record, [], config))
    assert [len(r["msgs"]) for r in requests] == [2, 4, 4, 6]
    assert not requests[3]["parts"].get("earlier tool results")
    assert memory.LEDGER_HEADER in requests[3]["parts"]["system prompt"][0][1]
    plain = list(token_profile.requests_of(record, []))
    assert [len(r["msgs"]) for r in plain] == [2, 4, 6, 8]


# --------------------------------------------------------------------------- #
# The stored multi-turn runs
# --------------------------------------------------------------------------- #


def test_the_bank_has_14_multi_turn_cases_and_each_has_its_needs():
    multi_turn = {c["id"] for c in runner.load_bank(BANK) if c.get("history")}
    assert len(multi_turn) == 14
    assert multi_turn == set(memory_replay.FOLLOW_UP_NEEDS)


@pytest.mark.parametrize(
    "path", [DRY_RUN, BEFORE_SAMPLE, COMPACT], ids=lambda p: p.parent.name
)
def test_stored_requests_never_resend_earlier_results_or_orphan_a_call_id(path):
    requests = 0
    for record, _tools in stored_multi_turn(path):
        messages = record["context"]["messages"]
        rounds = record["step_5_tool_selection"]["rounds"]
        for end in token_profile.round_ends(messages, len(rounds)):
            sent = messages[:end]
            view = memory.build_view(sent, LEDGER)
            current = max(i for i, m in enumerate(sent) if m["role"] == "user")
            for item, origin in zip(view.messages, view.source_index):
                if item["role"] == "tool":
                    assert origin is not None and origin > current
                if item.get("tool_calls"):
                    assert origin > current
            assert memory.unpaired_tool_call_ids(view.messages) == {
                "calls_without_result": [],
                "results_without_call": [],
            }
            earlier = [m for m in sent[:current] if m["role"] == "tool"]
            assert view.info["earlier_tool_results_not_resent"] == len(earlier)
            requests += 1
    assert requests >= 50


@pytest.mark.parametrize("path", [DRY_RUN, BEFORE_SAMPLE], ids=lambda p: p.parent.name)
def test_the_14_stored_conversations_keep_the_facts_the_follow_up_needs(path):
    seen = set()
    for record, _tools in stored_multi_turn(path):
        ledger = memory.build_ledger(record["context"]["messages"], LEDGER)
        for need in memory_replay.FOLLOW_UP_NEEDS[record["question_id"]]:
            assert memory_replay.need_met(need, ledger["facts"]), (
                record["question_id"],
                need,
            )
        seen.add(record["question_id"])
    assert seen == set(memory_replay.FOLLOW_UP_NEEDS)


def test_stored_b253_and_b256_facts():
    records = {r["question_id"]: r for r, _ in stored_multi_turn(BEFORE_SAMPLE)}
    b253 = memory.build_ledger(records["B253"]["context"]["messages"], LEDGER)
    assert [(f["place"], f["value"], f["unit"]) for f in b253["facts"]] == [
        ("Madrid, Spain", 4.5320000648498535, "kWh/kWp/day"),
        ("Berlin, Germany", 2.931999921798706, "kWh/kWp/day"),
    ]
    b256 = memory.build_ledger(records["B256"]["context"]["messages"], LEDGER)
    hottest = b256["facts"][0]
    assert hottest["place"] == "Phoenix, US"
    assert hottest["period"] == "2023-07-26" and hottest["value"] == 47.49
    assert hottest["statistic"].startswith("highest daily value in 2023-07-01")


def test_replay_counts_before_and_after_and_finds_no_problem(tmp_path):
    def count(text):
        return len(text.split())

    def render(messages, tools):
        return " ".join(
            [json.dumps(t) for t in tools]
            + [
                (m.get("content") or "") + json.dumps(m.get("tool_calls") or "")
                for m in messages
            ]
        )

    rows, checks = memory_replay.replay_file(str(DRY_RUN), LEDGER, count, render)
    assert len(checks) == 14 and len(rows) == 59
    assert all(not c["problems"] for c in checks)
    assert all(n["present"] for c in checks for n in c["needs"])
    first_turn = [r for r in rows if not r["follow_up_turn"]]
    assert all(
        r["prompt_tokens_after"] == r["prompt_tokens_before_local"] for r in first_turn
    )
    follow_up = [r for r in rows if r["follow_up_turn"]]
    assert all(
        r["prompt_tokens_after"] < r["prompt_tokens_before_local"] for r in follow_up
    )
    assert max(r["prompt_tokens_server"] for r in rows) == 21361
    lines = memory_replay.summary_lines(rows, checks, "tokenizer", LEDGER)
    text = "\n".join(lines)
    assert "A replay, not a live result" in text and "B256" in text
    # without the tokenizer the result is labelled as an estimate
    assert memory_replay.main(["--steps", str(DRY_RUN), "--out", str(tmp_path)]) == 0
    summary = (tmp_path / "memory-replay-summary.md").read_text(encoding="utf-8")
    assert "ESTIMATE, no tokenizer supplied" in summary
    header = (tmp_path / "memory-replay-requests.csv").read_text().splitlines()[0]
    assert header.split(",") == memory_replay.FIELDS


def test_replay_reports_a_missing_fact():
    facts = [{"place": "Madrid, Spain", "parameter": "PVOUT", "value": None}]
    assert not memory_replay.need_met({"place": "Madrid"}, facts)
    facts[0]["value"] = 4.5
    assert memory_replay.need_met({"place": "Madrid", "parameter": "PVOUT"}, facts)
    assert not memory_replay.need_met({"place": "Berlin"}, facts)
    assert not memory_replay.need_met({"place": "Madrid", "unit": "degC"}, facts)


# --------------------------------------------------------------------------- #
# The comparison of the live check with Campaign 1
# --------------------------------------------------------------------------- #


def evidence_of(tmp_path, outcome, *options):
    _, args = runner.parse_args(["--out", str(tmp_path / "e.json"), *options])
    args.only = ["P-T01"]
    args.question_set = "all"
    return runner.build_evidence("mcp", args, outcome, "start", "end")


def test_live_check_is_compared_with_campaign_1_run_by_run(tmp_path):
    _, _, off = multi_turn_run()
    _, _, on = multi_turn_run(memory=LEDGER)
    campaign = evidence_of(tmp_path, off)
    live = evidence_of(tmp_path, on, "--conversation-memory", "ledger")
    # a second Campaign 1 file holds the same run again, ended by an endpoint error
    resumed = copy.deepcopy(campaign)
    resumed["results"][0]["error"] = "connection_error"
    before = memory_live_check.one_run_per_repeat(
        memory_live_check.graded_runs(resumed) + memory_live_check.graded_runs(campaign)
    )
    after = memory_live_check.graded_runs(live)
    assert len(before) == 1 and before[0]["error"] is None
    assert (before[0]["memory_on"], after[0]["memory_on"]) == (False, True)
    assert after[0]["results_not_resent"] == 1 and after[0]["ledger_facts"] == 1
    (row,) = memory_live_check.compare(before, after)
    assert row["question_id"] == "P-T01" and row["user_turns"] == 2
    assert (row["campaign1_overall_pass"], row["live_overall_pass"]) == (1, 1)
    assert row["overall_change"] == "same"
    assert (row["campaign1_median_requests"], row["live_median_requests"]) == (4, 4)
    # a live run that fails is reported as lower, with its reason
    after[0].update(answer="fail", overall="fail", reasons=["expected value missing"])
    (row,) = memory_live_check.compare(before, after)
    assert row["overall_change"] == "lower"
    text = "\n".join(
        memory_live_check.report([row], before, after, ["c1.json"], ["`live.json`"])
    )
    assert "P-T01 repeat 1: answer fail" in text and "expected value missing" in text
    assert "Questions with a lower overall pass rate than in Campaign 1: P-T01" in text
    # an endpoint error is kept out of the pass counts
    after[0].update(error="timeout", answer=None, tool=None, overall=None)
    (row,) = memory_live_check.compare(before, after)
    assert (row["live_errors"], row["overall_change"]) == (1, "no scored live run")


def test_live_check_tool_writes_its_three_files(tmp_path):
    _, _, off = multi_turn_run()
    _, _, on = multi_turn_run(memory=LEDGER)
    for name, outcome, options in (
        ("c1.json", off, ()),
        ("live.json", on, ("--conversation-memory", "ledger")),
    ):
        (tmp_path / name).write_text(
            json.dumps(evidence_of(tmp_path, outcome, *options)), encoding="utf-8"
        )
    out = tmp_path / "out"
    code = memory_live_check.main(
        [
            "--campaign1",
            str(tmp_path / "c1.json"),
            "--live",
            str(tmp_path / "live.json"),
            "--out",
            str(out),
        ]
    )
    assert code == 0
    section = (out / "live-check-result-section.md").read_text(encoding="utf-8")
    assert "| Overall pass | 1 of 1 | 1 of 1 |" in section
    assert "Runs that carried the memory evidence: 1 of 1." in section
    assert (out / "comparison-with-campaign-1.md").is_file()
    header = (out / "comparison-with-campaign-1.csv").read_text().splitlines()[0]
    assert header.startswith("question_id,user_turns,campaign1_runs")
