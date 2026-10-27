"""01A-167: per-step records, reasoning capture, bank loading and scoring sheet."""

import asyncio
import csv
import json
from pathlib import Path

import pytest

from scripts.evaluation import step_records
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
BANK = (
    ROOT
    / "docs/testing/01A-166-question-bank-expansion/question_persona_application_250.csv"
)
TEMPLATE = ROOT / "docs/evaluation/01A-167/e2e_step_record_template.json"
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
                if k != "result":  # the tool's own payload varies by tool
                    out |= keys(v, prefix + k + ".")
        elif isinstance(value, list) and value:
            out |= keys(value[0], prefix + "[].")
        return out

    assert keys(template["records"][0]) == keys(real["records"][0])
    assert set(template["run"]) == set(real["run"]) | {"evidence_file"}


def test_bank_loads_every_question_and_flags_review():
    cases = runner.load_bank(BANK)
    assert len(cases) == 250
    assert len({c["id"] for c in cases}) == 250
    assert all(c["review"] == runner.BANK_REVIEW for c in cases)
    declines = [c for c in cases if c.get("declines")]
    assert declines and all(c["no_value"] for c in declines)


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
