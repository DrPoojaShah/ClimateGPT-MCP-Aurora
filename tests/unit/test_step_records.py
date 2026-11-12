"""01A-210: per-step records, reasoning capture, bank loading and scoring sheet."""

import asyncio
import csv
import json
from pathlib import Path

import pytest

from scripts.evaluation import bank_cases, step_records
from scripts.integration import climategpt_mcp_nl as runner
from scripts.integration.climategpt_mcp_nl import (
    AT_LOCATION,
    MODE_BASELINE,
    MODE_MCP,
    QUESTIONS,
    parse_args,
    run_campaign,
)
from tests.unit.test_climategpt_mcp_nl import (
    FAKE_KEY,
    FakeClient,
    FakeTransport,
    completion,
    message,
)

ROOT = Path(__file__).resolve().parents[2]
BANK = ROOT / "docs/testing/01A-151-question-generation/question_bank.csv"
INDEX = (
    ROOT
    / "docs/testing/01A-166-question-bank-expansion/question_persona_application_250.csv"
)
TEMPLATE = ROOT / "docs/evaluation/01A-210/e2e_step_record_template.json"
OLD_EVIDENCE = ROOT / "docs/evaluation/01A-153/pilot-mcp-2026-10-15.json"
CASES = {q["id"]: q for q in QUESTIONS}


def reasoned(content=None, tool_calls=None, reasoning="I chose this."):
    response = completion(content, tool_calls)
    response["choices"][0]["message"]["reasoning_content"] = reasoning
    return response


def mcp_run(responses, record_reasoning, case="Q01"):
    transport = FakeTransport(responses)
    outcome = asyncio.run(
        run_campaign(
            FAKE_KEY,
            5,
            [CASES[case]],
            mode=MODE_MCP,
            pause=0,
            transport=transport,
            mcp_session=FakeClient,
            record_reasoning=record_reasoning,
        )
    )
    return outcome


def evidence_for(outcome, extra=""):
    _, args = parse_args(
        ("--out x.json --only Q01 --pause 0 --steps-out s.json " + extra).split()
    )
    return runner.build_evidence(MODE_MCP, args, outcome, "t0", "t1")


def tool_round():
    tool_call = message((AT_LOCATION, '{"place": "Fairfax"}'))["tool_calls"]
    return reasoned(tool_calls=tool_call, reasoning="GSA tool answers PVOUT.")


def test_reasoning_is_not_stored_without_steps_out():
    outcome = mcp_run([tool_round(), completion("4.01 kWh/kWp/day")], False)
    text = json.dumps(outcome)
    assert "GSA tool answers" not in text and "hidden" not in text
    assert "request_index" not in outcome["records"][0]["tool_calls"][0]


def test_reasoning_and_rounds_are_stored_with_steps_out():
    outcome = mcp_run(
        [tool_round(), reasoned("4.01 kWh/kWp/day", reasoning="Value returned.")],
        True,
    )
    rec = outcome["records"][0]
    assert rec["requests"][0]["reasoning"] == "GSA tool answers PVOUT."
    assert rec["requests"][0]["selected_tool_names"] == [AT_LOCATION]
    assert rec["requests"][1]["selected_tool_names"] == []
    assert rec["tool_calls"][0]["request_index"] == 0


def test_step_record_has_every_recorded_step():
    outcome = mcp_run(
        [tool_round(), reasoned("4.01 kWh/kWp/day", reasoning="Value returned.")],
        True,
    )
    document = step_records.to_step_records(evidence_for(outcome))
    assert document["run"]["reasoning_recorded"] is True
    rec = document["records"][0]
    assert rec["step_1_user_query"]["text"] == CASES["Q01"]["question"]
    assert rec["step_3_tools_list"]["available_count"] == 3
    assert rec["step_3_tools_list"]["count_label"] == "3/7"
    step5 = rec["step_5_tool_selection"]
    assert step5["rounds"][0]["calls"] == [
        {"tool": AT_LOCATION, "arguments": {"place": "Fairfax"}}
    ]
    assert step5["rounds"][0]["model_reasoning"] == "GSA tool answers PVOUT."
    assert step5["selected_tools"] == [AT_LOCATION]
    assert step5["no_tool_called_reason"] is None
    assert rec["step_7_tool_response"][0]["round"] == 1
    assert rec["step_7_tool_response"][0]["is_error"] is False
    assert rec["step_10_final_response"]["text"] == "4.01 kWh/kWp/day"
    assert rec["step_10_final_response"]["total_model_requests"] == 2
    assert rec["automatic_grade"]["overall_verdict"] in ("pass", "fail")
    assert rec["human_evaluation"]["step_5_tool_selection"]["verdict"] is None
    assert FAKE_KEY not in json.dumps(document)


def test_no_tool_reason_comes_from_the_model_reasoning():
    outcome = mcp_run(
        [reasoned("I cannot answer that.", reasoning="No tool covers forecasts.")],
        True,
    )
    rec = step_records.to_step_records(evidence_for(outcome))["records"][0]
    step5 = rec["step_5_tool_selection"]
    assert step5["selected_tools"] == []
    assert step5["no_tool_called_reason"] == "No tool covers forecasts."


def test_wrong_tool_name_is_kept_for_the_reviewer():
    bad = message(("delete_everything", "{}"))["tool_calls"]
    outcome = mcp_run([reasoned(tool_calls=bad, reasoning="Try this.")], True)
    rec = step_records.to_step_records(evidence_for(outcome))["records"][0]
    step5 = rec["step_5_tool_selection"]
    assert step5["selection_failure"] == "unknown_tool_selected"
    assert step5["rounds"][0]["attempted_tools"] == ["delete_everything"]
    assert step5["rounds"][0]["model_reasoning"] == "Try this."


def test_baseline_records_reasoning_and_marks_tool_steps_not_applicable():
    transport = FakeTransport([reasoned("About 4 kWh/kWp/day.", reasoning="Recall.")])
    outcome = asyncio.run(
        run_campaign(
            FAKE_KEY,
            5,
            [CASES["Q01"]],
            mode=MODE_BASELINE,
            pause=0,
            transport=transport,
            mcp_session=lambda: None,
            record_reasoning=True,
        )
    )
    _, args = parse_args(
        "--out x.json --mode baseline --only Q01 --pause 0 --steps-out s.json".split()
    )
    evidence = runner.build_evidence(MODE_BASELINE, args, outcome, "t0", "t1")
    rec = step_records.to_step_records(evidence)["records"][0]
    assert rec["step_3_tools_list"]["applies"] is False
    assert rec["step_5_tool_selection"]["applies"] is False
    assert rec["step_5_tool_selection"]["rounds"][0]["model_reasoning"] == "Recall."


def test_old_evidence_converts_with_reasoning_marked_missing():
    evidence = json.loads(OLD_EVIDENCE.read_text(encoding="utf-8"))
    document = step_records.to_step_records(evidence)
    assert len(document["records"]) == len(evidence["results"])
    assert document["run"]["reasoning_recorded"] is False
    rec = document["records"][0]
    assert rec["step_5_tool_selection"]["rounds_grouped"] in (True, False)
    assert rec["step_5_tool_selection"]["rounds"][0]["model_reasoning"] is None
    assert rec["expected"] is not None
    for rec in document["records"]:
        assert set(step_records.STEPS) <= set(rec)


def test_template_has_the_same_shape_as_converted_records():
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    outcome = mcp_run([tool_round(), completion("4.01 kWh/kWp/day")], True)
    real = step_records.to_step_records(evidence_for(outcome))

    def keys(value, prefix=""):
        out = set()
        if isinstance(value, dict):
            for k, v in value.items():
                out.add(prefix + k)
                if k not in ("result", "expected"):  # vary by tool and question
                    out |= keys(v, prefix + k + ".")
        elif isinstance(value, list) and value:
            out |= keys(value[0], prefix + "[].")
        return out

    assert keys(template["records"][0]) == keys(real["records"][0])
    assert set(template["run"]) == set(real["run"]) | {"evidence_file"}


def test_bank_reads_the_expected_answers_of_the_01A_151_bank():
    cases = {c["id"]: c for c in runner.load_bank(BANK)}
    assert len(cases) == 277
    with BANK.open(encoding="utf-8") as handle:
        specified = {r["bank_id"] for r in csv.DictReader(handle) if r["answer_spec"]}
    assert len(specified) == 263
    graded = ("values", "measures", "any_of", "declines")
    for bank_id in specified:
        assert any(cases[bank_id].get(k) for k in graded), bank_id
    for bank_id in set(cases) - specified:
        assert cases[bank_id]["review"] == bank_cases.NO_SPEC_REVIEW
    b001 = cases["B001"]
    assert b001["values"] == [4.01]
    assert b001["tools"] == [AT_LOCATION]
    assert b001["persona"] == "P8" and b001["category"] == "A"
    assert cases["B003"]["declines"] and cases["B003"]["tools"] == []


def test_bank_cases_match_the_pilot_for_simple_kinds():
    cases = {c["id"]: c for c in runner.load_bank(BANK)}
    for pilot in runner.PILOT_QUESTIONS:
        bank_id = pilot["id"][2:]
        if pilot["id"] in ("P-T01", "P-B071") or "-" in bank_id:
            continue
        case = cases[bank_id]
        if pilot.get("values"):
            assert case["values"] == pilot["values"], bank_id
        for value, _, _ in pilot.get("measures", []):
            assert any(
                abs(m[0] - value) <= 0.01 * max(1, abs(value)) for m in case["measures"]
            ), bank_id


def test_bank_comparison_accepts_tool_1_per_place():
    case = {c["id"]: c for c in runner.load_bank(BANK)}["B004"]
    compare = bank_cases.TOOLS["5"]
    assert case["tools"] == [compare]
    assert case["tool_alternatives"] == {compare: [AT_LOCATION]}
    called = {"tool_calls": [{"name": AT_LOCATION, "mcp_is_error": False}] * 2}
    assert runner.grade_tools(case, called) == ("pass", [])


def test_01A_179_non_numeric_questions_and_tool_alternatives():
    cases = {c["id"]: c for c in runner.load_bank(BANK)}

    b041 = cases["B041"]
    assert "values" not in b041
    assert "measures" not in b041
    assert b041["any_of"] == ["Global Solar Atlas", "GSA"]
    assert bank_cases.TOOLS["3"] in b041["tool_alternatives"][AT_LOCATION]

    b052 = cases["B052"]
    assert "values" not in b052
    assert "measures" not in b052
    assert b052["any_of"] == [
        "unweighted",
        "not area-weighted",
        "not area weighted",
    ]

    compare = bank_cases.TOOLS["5"]
    for bank_id in ("B264", "B269", "B275"):
        case = cases[bank_id]
        assert AT_LOCATION in case["tools"]
        assert compare in case["tool_alternatives"][AT_LOCATION]


def test_bank_gsa_compare_accepts_comparison_tool_when_bank_lists_tool_1():
    case = {c["id"]: c for c in runner.load_bank(BANK)}["B275"]
    compare = bank_cases.TOOLS["5"]

    assert AT_LOCATION in case["tools"]
    assert case["tool_alternatives"][AT_LOCATION] == [compare]

    called = {
        "tool_calls": [
            {"name": compare, "mcp_is_error": False},
            {
                "name": bank_cases.TOOLS["6"],
                "mcp_is_error": False,
            },
        ]
    }
    assert runner.grade_tools(case, called) == ("pass", [])


def test_bank_gsa_minus_area_accepts_comparison_tool_for_point_values():
    case = {c["id"]: c for c in runner.load_bank(BANK)}["B254"]
    compare = bank_cases.TOOLS["5"]
    area = bank_cases.TOOLS["2"]

    assert AT_LOCATION in case["tools"]
    assert area in case["tools"]
    assert case["tool_alternatives"][AT_LOCATION] == [compare]

    called = {
        "tool_calls": [
            {"name": compare, "mcp_is_error": False},
            {"name": area, "mcp_is_error": False},
        ]
    }
    assert runner.grade_tools(case, called) == ("pass", [])


def test_bank_null_value_is_an_unsupported_part():
    row = {
        "bank_id": "X1",
        "question": "q",
        "mcp_tools": "1",
        "answer_spec": '{"kind": "gsa_value", "place": "Mars"}',
        "expected_answer": '{"status": "unsupported", "value": null}',
    }
    case = bank_cases.bank_case(row)
    assert case["declines"] and case["no_pvout_value"] and case["tools"] == []


def test_unit_without_a_pattern_is_checked_by_value_only():
    graded = runner.grade_answer({"measures": [[27, 0, None]]}, "It rained on 27 days.")
    assert graded["verdict"] == "pass"


def test_the_01A_166_index_is_rejected_as_a_bank():
    with pytest.raises(ValueError):
        runner.load_bank(INDEX)


def test_bank_option_selects_bank_questions():
    _, args = parse_args(["--out", "x.json", "--bank", str(BANK), "--only", "B001"])
    cases = runner.cases_for(args)
    assert [c["id"] for c in cases] == ["B001"]
    with pytest.raises(SystemExit):
        parse_args(["--out", "x.json", "--bank", str(BANK), "--only", "Q01"])


def test_regrade_finds_bank_questions():
    case = runner.load_bank(BANK)[0]
    evidence = {
        "config": {"mode": MODE_MCP, "question_bank": str(BANK.relative_to(ROOT))},
        "results": [{"id": case["id"], "tool_calls": [], "final_response": "x"}],
    }
    result = runner.regrade(evidence)
    assert result["results"][0]["id"] == case["id"]


def test_sheet_round_trip_fills_the_human_evaluation(tmp_path):
    outcome = mcp_run([tool_round(), completion("4.01 kWh/kWp/day")], True)
    steps = tmp_path / "steps.json"
    steps.write_text(json.dumps(step_records.to_step_records(evidence_for(outcome))))
    sheet = tmp_path / "sheet.csv"
    assert step_records.main(["sheet", str(steps), "--out", str(sheet)]) == 0
    rows = list(csv.DictReader(sheet.open()))
    assert rows[0]["model_reasoning"].startswith("R1: GSA tool answers PVOUT.")
    rows[0].update(
        {
            "step_5_tool_selection.verdict": "pass",
            "step_5_tool_selection.correct_tool": "yes",
            "step_10_final_response.verdict": "FAIL",
            "overall.verdict": "fail",
            "overall.failure_step": "step_10_final_response",
            "reviewer": "jkope",
        }
    )
    with sheet.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    merged = tmp_path / "merged.json"
    assert (
        step_records.main(["merge", str(steps), str(sheet), "--out", str(merged)]) == 0
    )
    human = json.loads(merged.read_text())["records"][0]["human_evaluation"]
    assert human["reviewer"] == "jkope"
    assert human["step_5_tool_selection"]["correct_tool"] is True
    assert human["step_5_tool_selection"]["correct_parameters"] is None
    assert human["step_10_final_response"]["verdict"] == "fail"
    assert human["overall"]["failure_step"] == "step_10_final_response"


def test_merge_rejects_bad_verdicts_and_never_overwrites(tmp_path):
    document = {
        "records": [
            {"question_id": "Q01", "human_evaluation": step_records._human_block()}
        ]
    }
    row = {"record": "0", "question_id": "Q01", "step_1_user_query.verdict": "maybe"}
    with pytest.raises(ValueError):
        step_records.merge_sheet(document, [row])
    existing = tmp_path / "out.json"
    existing.write_text("{}")
    with pytest.raises(SystemExit):
        step_records._write_json(existing, {})


def test_full_context_is_saved_with_tool_call_ids_replaced():
    outcome = mcp_run([tool_round(), completion("4.01 kWh/kWp/day")], True)
    rec = outcome["records"][0]
    roles = [m["role"] for m in rec["messages"]]
    assert roles == ["system", "user", "assistant", "tool", "assistant"]
    assert rec["messages"][0]["content"] == runner.SYSTEM_PROMPT
    assert rec["messages"][2]["tool_calls"][0]["id"] == "call_1"
    assert rec["messages"][3]["tool_call_id"] == "call_1"
    assert "call_0" not in json.dumps(rec["messages"])
    evidence = evidence_for(outcome)
    assert [t["function"]["name"] for t in evidence["config"]["tools_sent"]] == [
        t["name"] for t in outcome["mcp_tools"]
    ]
    document = step_records.to_step_records(evidence)
    assert document["run"]["tools_sent"] == evidence["config"]["tools_sent"]
    assert document["records"][0]["context"]["messages"] == rec["messages"]


def test_no_context_without_steps_out():
    outcome = mcp_run([tool_round(), completion("4.01 kWh/kWp/day")], False)
    assert "messages" not in outcome["records"][0]
    _, args = parse_args("--out x.json --only Q01 --pause 0".split())
    evidence = runner.build_evidence(MODE_MCP, args, outcome, "t0", "t1")
    assert "tools_sent" not in evidence["config"]


def test_baseline_endpoint_error_still_saves_the_context():
    transport = FakeTransport([{"outcome": "http_error", "http_status": 400}])
    outcome = asyncio.run(
        run_campaign(
            FAKE_KEY,
            5,
            [CASES["Q01"]],
            mode=MODE_BASELINE,
            pause=0,
            transport=transport,
            mcp_session=lambda: None,
            record_reasoning=True,
        )
    )
    rec = outcome["records"][0]
    assert rec["error"] == "http_error"
    assert [m["role"] for m in rec["messages"]] == ["system", "user"]


def test_token_gate_evidence_survives_step_record_conversion():
    outcome = mcp_run(
        [tool_round(), completion("4.01 kWh/kWp/day")],
        True,
    )

    budget = {
        "mode": "log-only",
        "limit": 8000,
        "prompt_tokens_local": 5067,
        "comparison_offset": 0,
        "prompt_tokens_reconciled": 5067,
        "components": {
            "system_prompt": 41,
            "history": 0,
            "question": 22,
            "tool_calls": 0,
            "tool_results": 0,
            "tool_schemas": {},
        },
        "output_allowance": 2048,
        "safety_margin": 128,
        "budget_total": 7243,
        "over_limit": False,
    }
    outcome["records"][0]["requests"][0]["token_budget"] = budget

    evidence = evidence_for(outcome)
    policy = {
        "mode": "log-only",
        "limit": 8000,
        "margin": 128,
        "output_allowance": 2048,
        "comparison_offset": 0,
    }
    evidence["config"]["token_gate_01A_220"] = policy

    document = step_records.to_step_records(evidence)

    assert document["run"]["token_gate_01A_220"] == policy
    assert (
        document["records"][0]["step_5_tool_selection"]["rounds"][0]["token_budget"]
        == budget
    )
