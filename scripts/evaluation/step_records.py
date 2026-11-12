"""01A-210: per-step records of the end-to-end ClimateGPT evaluation.

Turns runner evidence (scripts/integration/climategpt_mcp_nl.py) into the
format of docs/evaluation/01A-210/e2e_step_record_template.json: for every run
the recorded workflow steps 1 (user query), 3 (tools list and count), 5 (tool
selection, parameters and the model's reasoning), 7 (tool response) and 10
(final response), the automatic grade, and an empty human evaluation.

Older evidence files convert too. They have no reasoning, no messages and do
not say which request a tool call came from, so those fields are null and the
record says so (``reasoning_recorded``, ``context.recorded``, ``rounds_grouped``).

The human evaluation goes through a CSV sheet:

    python3 scripts/evaluation/step_records.py convert EVIDENCE --out STEPS
    python3 scripts/evaluation/step_records.py sheet STEPS --out SHEET.csv
    python3 scripts/evaluation/step_records.py merge STEPS SHEET.csv --out NEW

No request is sent. Output files are never overwritten.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

SCHEMA_VERSION = "1.0"
STEPS = (
    "step_1_user_query",
    "step_3_tools_list",
    "step_5_tool_selection",
    "step_7_tool_response",
    "step_10_final_response",
)
VERDICTS = ("pass", "fail", "n/a")
# Extra yes/no judgements asked on top of the step verdict.
STEP_QUESTIONS = {
    "step_5_tool_selection": ("correct_tool", "correct_parameters", "reasoning_sound"),
    "step_10_final_response": ("faithful_to_tool_data", "matches_expected_answer"),
}
SHEET_TEXT_CHARS = 1500


def _expected(case):
    if not case:
        return None
    keys = (
        "tools",
        "no_tool",
        "tool_alternatives",
        "values",
        "measures",
        "names",
        "order",
        "any_of",
        "no_pvout_value",
        "declines",
        "no_value",
        "expected_status",
        "review",
    )
    return {k: case[k] for k in keys if k in case}


def _rounds(result, grouped):
    rounds = []
    for index, request in enumerate(result.get("requests", [])):
        calls = [
            {"tool": c["name"], "arguments": c["arguments"]}
            for c in result.get("tool_calls", [])
            if grouped and c.get("request_index") == index
        ]
        rounds.append(
            {
                "round": index + 1,
                "timestamp": request.get("request_at"),
                "outcome": request.get("outcome"),
                "http_status": request.get("http_status"),
                "finish_reason": request.get("finish_reason"),
                "tool_called": bool(request.get("selected_tool_names") or calls),
                "attempted_tools": request.get("selected_tool_names"),
                "calls": calls if grouped else None,
                "model_reasoning": request.get("reasoning"),
                "latency_seconds": request.get("latency_seconds"),
                "tokens": request.get("usage"),
                "token_budget": request.get("token_budget"),
                "timeout_retry": request.get("timeout_retry"),
            }
        )
        if request.get("conversation_memory") is not None:
            # 01A-221: what the request view of this request kept and left out.
            rounds[-1]["conversation_memory"] = request["conversation_memory"]
    return rounds


def _step_5(result, mode, reasoning_recorded):
    calls = result.get("tool_calls", [])
    grouped = all("request_index" in c for c in calls)
    rounds = _rounds(result, grouped)
    selected = []
    for call in calls:
        if call["name"] not in selected:
            selected.append(call["name"])
    attempted = [n for r in rounds for n in (r["attempted_tools"] or [])]
    no_call_reason = None
    if not calls and not attempted and rounds:
        no_call_reason = rounds[-1]["model_reasoning"]
    step = {
        "applies": mode == "mcp",
        "reasoning_recorded": reasoning_recorded,
        "rounds_grouped": grouped,
        "rounds": rounds,
        "selected_tools": selected,
        "calls": [{"tool": c["name"], "arguments": c["arguments"]} for c in calls],
        "selection_failure": result.get("failure"),
        "no_tool_called_reason": no_call_reason,
    }
    if mode != "mcp" and result.get("unexpected_tool_calls"):
        step["unexpected_tool_calls"] = True
    return step


def _step_7(result):
    responses = []
    for call in result.get("tool_calls", []):
        payload = call.get("mcp_result")
        status = payload.get("status") if isinstance(payload, dict) else None
        responses.append(
            {
                "round": (
                    call["request_index"] + 1 if "request_index" in call else None
                ),
                "tool": call["name"],
                "timestamp": call.get("called_at"),
                "is_error": call.get("mcp_is_error"),
                "status": status,
                "result": payload,
            }
        )
    return responses


def _human_block():
    block = {"reviewer": "", "reviewed_at": ""}
    for step in STEPS:
        block[step] = {"verdict": None, "notes": ""}
        for question in STEP_QUESTIONS.get(step, ()):
            block[step][question] = None
    block["overall"] = {"verdict": None, "failure_step": None, "notes": ""}
    return block


def step_record(result, config, cases=None):
    """One runner result -> one per-step record."""
    mode = config.get("mode", "mcp")
    tools = [t["name"] for t in config.get("tool_names_sent", [])]
    case = (cases or {}).get(result["id"])
    requests = result.get("requests", [])
    last = requests[-1] if requests else {}
    reasoning_recorded = bool(config.get("reasoning_recorded"))
    context = {
        "recorded": "messages" in result,
        "system_prompt_sha256": config.get("system_prompt_sha256"),
        "tools_sent": "run.tools_sent" if config.get("tools_sent") else None,
        "messages": result.get("messages"),
    }
    if result.get("conversation_memory") is not None:
        # 01A-221: `messages` is then the audit log (the full conversation);
        # each request carried the bounded view built from it, with these ledgers.
        context["conversation_memory"] = result["conversation_memory"]
    return {
        "question_id": result["id"],
        "mode": mode,
        "repeat": result.get("repeat", 1),
        "category": result.get("category"),
        "difficulty": (case or {}).get("difficulty"),
        "persona": (case or {}).get("persona"),
        "application_family": (case or {}).get("application_family"),
        "expected": _expected(case),
        "context": context,
        "step_1_user_query": {
            "text": result.get("question"),
            "earlier_turns": result.get("history", []),
            "timestamp": result.get("started_at"),
        },
        "step_3_tools_list": {
            "applies": mode == "mcp",
            "available_count": len(tools),
            "expected_count": EXPECTED_TOOL_COUNT,
            "count_label": "%d/%d" % (len(tools), EXPECTED_TOOL_COUNT),
            "tools": tools,
        },
        "step_5_tool_selection": _step_5(result, mode, reasoning_recorded),
        "step_7_tool_response": _step_7(result),
        "step_10_final_response": {
            "timestamp": result.get("finished_at"),
            "text": result.get("final_response"),
            "truncated": result.get("final_response_truncated"),
            "finish_reason": last.get("finish_reason"),
            "error": result.get("error"),
            "total_model_requests": len(requests),
            "total_latency_seconds": result.get("latency_seconds"),
        },
        "automatic_grade": {
            "answer_verdict": (result.get("answer") or {}).get("verdict"),
            "tool_verdict": (result.get("tool") or {}).get("verdict"),
            "overall_verdict": result.get("verdict"),
            "reasons": result.get("reasons", []),
            "review_flags": result.get("review_flags", []),
        },
        "human_evaluation": _human_block(),
    }


# The tools the Team Aurora MCP server is expected to offer (src/mcp/server.py).
EXPECTED_TOOL_COUNT = 7


def to_step_records(evidence, cases=None):
    """Runner evidence -> the 01A-210 step-record document."""
    config = evidence.get("config", {})
    if cases is None:
        cases = _cases_for(config)
    return {
        "schema_version": SCHEMA_VERSION,
        "description": "End-to-end evaluation record (01A-210). One object per run "
        "in `records`. Steps 1, 3, 5, 7 and 10 come from the runner, and "
        "`context` holds every message as sent (system prompt and tool schemas are "
        "in `run`); reviewers fill only `human_evaluation`."
        + (
            " This run used the 01A-221 conversation memory: `context.messages` is "
            "the full audit log, and each request carried the bounded view "
            "described in `context.conversation_memory` and in the rounds."
            if (config.get("conversation_memory_01A_221") or {}).get("mode") == "ledger"
            else ""
        ),
        "run": {
            "task": config.get("task"),
            "mode": config.get("mode"),
            "started_at": config.get("started_at"),
            "finished_at": config.get("finished_at"),
            "git_commit": config.get("commit"),
            "question_set": config.get("question_set"),
            "question_bank": config.get("question_bank"),
            "model": config.get("model"),
            "endpoint": "%s%s"
            % (config.get("endpoint_host", ""), config.get("endpoint_path", "")),
            "request_settings": config.get("request_settings"),
            "token_gate_01A_220": config.get("token_gate_01A_220"),
            "conversation_memory_01A_221": config.get("conversation_memory_01A_221"),
            "system_prompt": config.get("system_prompt"),
            "tools_sent": config.get("tools_sent"),
            "tool_choice": config.get("tool_choice"),
            "max_tool_rounds": config.get("max_model_requests_per_question"),
            "mcp_server": config.get("mcp_server"),
            "mcp_data_source": config.get("mcp_data_source"),
            "repeats": config.get("repeats"),
            "reasoning_recorded": bool(config.get("reasoning_recorded")),
            "grader_version": (config.get("grader") or {}).get("version"),
            "execution": evidence.get("execution"),
        },
        "records": [
            step_record(result, config, cases) for result in evidence["results"]
        ],
    }


def _cases_for(config):
    from scripts.integration.climategpt_mcp_nl import ALL_CASES, load_bank

    cases = dict(ALL_CASES)
    bank = config.get("question_bank")
    if bank and (ROOT / bank).is_file():
        cases.update({q["id"]: q for q in load_bank(ROOT / bank)})
    return cases


# --------------------------------------------------------------------------- #
# Human scoring sheet
# --------------------------------------------------------------------------- #


def _sheet_columns():
    columns = []
    for step in STEPS:
        columns.append(step + ".verdict")
        columns.extend(step + "." + q for q in STEP_QUESTIONS.get(step, ()))
        columns.append(step + ".notes")
    return columns + ["overall.verdict", "overall.failure_step", "overall.notes"]


CONTEXT_COLUMNS = [
    "record",
    "question_id",
    "mode",
    "repeat",
    "question",
    "tools_available",
    "tools_selected",
    "selection_failure",
    "model_reasoning",
    "tool_errors",
    "final_response",
    "auto_answer",
    "auto_tool",
    "auto_overall",
    "auto_reasons",
    "review_flags",
]


def _short(text):
    text = text or ""
    return text if len(text) <= SHEET_TEXT_CHARS else text[:SHEET_TEXT_CHARS] + "..."


def sheet_rows(document):
    """One sheet row per record; reviewers fill the step columns."""
    rows = []
    for index, rec in enumerate(document["records"]):
        step5 = rec["step_5_tool_selection"]
        reasoning = " | ".join(
            "R%d: %s" % (r["round"], r["model_reasoning"])
            for r in step5["rounds"]
            if r.get("model_reasoning")
        )
        grade = rec["automatic_grade"]
        row = {
            "record": index,
            "question_id": rec["question_id"],
            "mode": rec["mode"],
            "repeat": rec["repeat"],
            "question": rec["step_1_user_query"]["text"],
            "tools_available": rec["step_3_tools_list"]["count_label"],
            "tools_selected": "; ".join(
                "%s %s" % (c["tool"], json.dumps(c["arguments"]))
                for c in step5["calls"]
            ),
            "selection_failure": step5["selection_failure"] or "",
            "model_reasoning": _short(reasoning),
            "tool_errors": sum(
                bool(r["is_error"]) for r in rec["step_7_tool_response"]
            ),
            "final_response": _short(rec["step_10_final_response"]["text"]),
            "auto_answer": grade["answer_verdict"],
            "auto_tool": grade["tool_verdict"],
            "auto_overall": grade["overall_verdict"],
            "auto_reasons": "; ".join(grade["reasons"]),
            "review_flags": "; ".join(grade["review_flags"]),
            "reviewer": "",
            "reviewed_at": "",
        }
        human = rec["human_evaluation"]
        for column in _sheet_columns():
            step, field = column.split(".", 1)
            value = human[step].get(field)
            row[column] = "" if value is None else value
        row["reviewer"] = human.get("reviewer", "")
        row["reviewed_at"] = human.get("reviewed_at", "")
        rows.append(row)
    return rows


def _yes_no(value, where):
    value = value.strip().lower()
    if value == "":
        return None
    if value in ("yes", "y", "true"):
        return True
    if value in ("no", "n", "false"):
        return False
    raise ValueError("%s: expected yes or no, got %r" % (where, value))


def merge_sheet(document, rows):
    """Copy filled sheet rows back into the records' human_evaluation."""
    merged = json.loads(json.dumps(document))
    for row in rows:
        index = int(row["record"])
        rec = merged["records"][index]
        if rec["question_id"] != row["question_id"]:
            raise ValueError("row %d does not match record %d" % (index, index))
        human = rec["human_evaluation"]
        human["reviewer"] = row.get("reviewer", "").strip()
        human["reviewed_at"] = row.get("reviewed_at", "").strip()
        for column in _sheet_columns():
            step, field = column.split(".", 1)
            value = (row.get(column) or "").strip()
            where = "row %d %s" % (index, column)
            if field == "verdict":
                if value and value.lower() not in VERDICTS:
                    raise ValueError("%s: expected pass, fail or n/a" % where)
                human[step][field] = value.lower() or None
            elif field in ("notes",):
                human[step][field] = value
            elif field == "failure_step":
                human[step][field] = value or None
            else:
                human[step][field] = _yes_no(value, where)
    return merged


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _new_file(path):
    path = Path(path)
    if path.exists():
        raise SystemExit("Output file already exists; choose a new path: %s" % path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _write_json(path, data):
    with _new_file(path).open("x", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    convert = sub.add_parser("convert", help="runner evidence -> step records")
    convert.add_argument("evidence", type=Path)
    convert.add_argument("--out", type=Path, required=True)
    sheet = sub.add_parser("sheet", help="step records -> human scoring CSV")
    sheet.add_argument("steps", type=Path)
    sheet.add_argument("--out", type=Path, required=True)
    merge = sub.add_parser("merge", help="filled CSV -> step records")
    merge.add_argument("steps", type=Path)
    merge.add_argument("sheet", type=Path)
    merge.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    if args.command == "convert":
        document = to_step_records(_read_json(args.evidence))
        document["run"]["evidence_file"] = str(args.evidence)
        _write_json(args.out, document)
        print("Step records saved; records=%d" % len(document["records"]))
    elif args.command == "sheet":
        rows = sheet_rows(_read_json(args.steps))
        fields = CONTEXT_COLUMNS + _sheet_columns() + ["reviewer", "reviewed_at"]
        with _new_file(args.out).open("x", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        print("Scoring sheet saved; rows=%d" % len(rows))
    else:
        with args.sheet.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        try:
            document = merge_sheet(_read_json(args.steps), rows)
        except ValueError as error:
            raise SystemExit(str(error))
        _write_json(args.out, document)
        print("Human evaluation merged; rows=%d" % len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
