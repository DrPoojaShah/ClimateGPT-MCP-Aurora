"""Tests for scripts/evaluation/token_profile.py (01A-215): synthetic step files, no network."""

import csv
import json
import re
import subprocess
import sys

from scripts.evaluation import token_profile as tp


def _call(cid, name="t1"):
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": cid,
                "type": "function",
                "function": {"name": name, "arguments": "{}"},
            }
        ],
    }


def _rounds(prompts, calls=1):
    return [
        {
            "round": i + 1,
            "tokens": {"prompt_tokens": p, "completion_tokens": 10},
            "latency_seconds": 1.0,
            "http_status": 200,
            "calls": [{"tool": "t1"}] if i < calls else [],
        }
        for i, p in enumerate(prompts)
    ]


def _record(prompts, msgs=None, qid="B001", calls=1):
    msgs = msgs or [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "q?"},
        _call("c1"),
        {"role": "tool", "tool_call_id": "c1", "content": "x" * 400},
        {"role": "assistant", "content": "answer"},
    ]
    return {
        "question_id": qid,
        "repeat": 1,
        "context": {"recorded": True, "messages": msgs},
        "step_5_tool_selection": {"rounds": _rounds(prompts, calls)},
        "step_10_final_response": {"total_latency_seconds": 2.0},
    }


TOOL = {
    "type": "function",
    "function": {
        "name": "t1",
        "description": "d" * 300,
        "parameters": {
            "type": "object",
            "properties": {"place": {"type": "string"}},
            "additionalProperties": False,
        },
    },
}


def _file(tmp_path, records=None, prompts=(1000, 1500)):
    d = {
        "run": {
            "mode": "mcp",
            "request_settings": {"max_tokens": 100},
            "tools_sent": [TOOL],
        },
        "records": records or [_record(prompts)],
    }
    p = tmp_path / "steps.json"
    p.write_text(json.dumps(d))
    return p


def _profile(tmp_path, *extra, **file_kwargs):
    out = tmp_path / "out"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.evaluation.token_profile",
            "--steps",
            str(_file(tmp_path, **file_kwargs)),
            "--out",
            str(out),
            *extra,
        ],
        check=True,
    )
    return out, (out / "profile.md").read_text()


def _text(item):
    return item[1]


def test_requests_are_split_by_round(tmp_path):
    d = json.loads(_file(tmp_path).read_text())
    reqs = list(tp.requests_of(d["records"][0], d["run"]["tools_sent"]))
    assert [r["round"] for r in reqs] == [1, 2]
    assert (
        reqs[0]["parts"].get("tool results") is None
    )  # request 1 has no tool result yet
    assert (
        len(reqs[1]["parts"]["tool results"]) == 1
    )  # request 2 carries the result of round 1


def test_calibrated_components_add_up_to_server_tokens(tmp_path):
    out, text = _profile(tmp_path)
    rows = list(csv.DictReader(open(out / "requests.csv")))
    assert len(rows) == 2
    for r in rows:
        parts = sum(float(r[c]) for c in tp.COMPONENTS)
        assert (
            abs(parts - float(r["prompt_tokens"])) < 2.0
        )  # shared out over the components
    assert text.startswith("# Token profile")


def test_percentile_and_median():
    assert tp.med([1, 2, 3]) == 2
    assert tp.pct([0, 10], 50) == 5


def test_output_allowance_and_window(tmp_path):
    _, text = _profile(tmp_path, "--window", "1200")
    assert "max_tokens 100 per request" in text
    assert "at most 1,100 tokens" in text
    assert "requests over the prompt limit: 1" in text


def test_schemas_are_written_as_the_template_writes_them():
    text = tp.schema_text(TOOL)
    assert "additionalProperties" not in text  # in tools_sent, not in the prompt
    assert '"type": "function"' in text  # json.dumps default separators
    assert tp.without_additional_properties(TOOL)["function"]["parameters"] == {
        "type": "object",
        "properties": {"place": {"type": "string"}},
    }
    assert "additionalProperties" in json.dumps(TOOL)  # the original is not changed


def _two_turn_messages():
    return [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "first?"},
        _call("c1"),
        {"role": "tool", "tool_call_id": "c1", "content": "x" * 400},
        {"role": "assistant", "content": "answer one"},
        {"role": "user", "content": "second?"},
        _call("c2"),
        {"role": "tool", "tool_call_id": "c2", "content": "y" * 800},
        {"role": "assistant", "content": "answer two"},
    ]


def test_multi_turn_requests_only_carry_the_context_they_were_sent_with():
    record = _record([100, 200, 300, 400], msgs=_two_turn_messages())
    reqs = list(tp.requests_of(record, []))
    assert [r["round"] for r in reqs] == [1, 2, 3, 4]
    assert [r["last_user"] for r in reqs] == [1, 1, 5, 5]

    def size(r, k):
        return sum(len(_text(i)) for i in r["parts"].get(k, []))

    assert size(reqs[0], "tool results") == 0  # the first request has no result yet
    assert size(reqs[1], "tool results") == 400
    assert size(reqs[2], "earlier tool results") == 400
    assert (
        size(reqs[2], "tool results") == 0
    )  # the second turn's result is not there yet
    assert size(reqs[3], "tool results") == 800
    assert size(reqs[3], "earlier tool results") == 400


def test_missing_final_answer_gives_only_the_last_round_the_whole_context():
    msgs = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "q?"},
        _call("c1"),
        {"role": "tool", "tool_call_id": "c1", "content": "x" * 400},
    ]  # no assistant message for the second round: its answer was not recorded
    reqs = list(tp.requests_of(_record([100, 200], msgs=msgs), []))
    assert [r["end"] for r in reqs] == [2, 4]
    assert reqs[0]["parts"].get("tool results") is None  # round 1 has no result yet
    assert len(reqs[1]["parts"]["tool results"]) == 1  # round 2 sees the whole context
    only_round = list(tp.requests_of(_record([100], msgs=msgs[:2]), []))
    assert only_round[0]["end"] == 2  # a single round with no answer: the whole context


def _multi_call_messages():
    return [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "q?"},
        _call("c1"),
        {"role": "tool", "tool_call_id": "c1", "content": "x" * 400},
        _call("c2"),
        {"role": "tool", "tool_call_id": "c2", "content": "y" * 200},
        {"role": "assistant", "content": "answer"},
    ]


def test_repeated_context_adds_up_and_results_count_once(tmp_path):
    record = _record([1000, 1500, 2000], msgs=_multi_call_messages())
    out, text = _profile(tmp_path, records=[record])
    line = next(ln for ln in text.splitlines() if ln.startswith("Repeated context"))
    shares = [float(x) for x in re.findall(r"([\d.]+) %", line)]
    assert len(shares) == 3 and abs(sum(shares) - 100) < 0.2
    assert shares[1] > 0  # earlier messages are resent on requests 2 and 3
    row = next(
        ln
        for ln in text.splitlines()
        if ln.startswith("| mcp | t1 |") and "| 2 |" in ln
    )
    cells = [c.strip() for c in row.strip("|").split("|")]
    assert cells[2] == "2"  # two distinct calls
    assert cells[3] == "3"  # the first result is in request 2 and 3, the second in 3
    rows = list(csv.DictReader(open(out / "requests.csv")))
    assert {r["kind"] for r in rows} == {"single turn, one tool call"}


def _table_row(text, tool_cell, heading):
    section = text.split(heading, 1)[1]
    return next(
        [c.strip() for c in ln.strip("|").split("|")]
        for ln in section.splitlines()
        if ln.startswith(f"| mcp | {tool_cell} |")
    )


def test_calibrated_per_result_sizes_are_scaled_to_tokens(tmp_path):
    out, text = _profile(tmp_path)
    rows = list(csv.DictReader(open(out / "requests.csv")))
    scaled = float(rows[1]["tool results"])  # one 400-character result in request 2
    assert 0 < scaled != 400
    cells = _table_row(text, "t1", "## Tool results, one result at a time")
    assert abs(float(cells[4]) - scaled) <= 1  # median of the single result
    assert "estimates" in text  # the calibrated method says so


def test_calibrated_schema_size_is_the_median_over_requests(tmp_path):
    records = [
        _record([1000, 1500], qid="B001"),
        _record([4000, 9000], qid="B002"),
        _record([1200, 1700], qid="B003"),
    ]
    out, text = _profile(tmp_path, records=records)
    rows = list(csv.DictReader(open(out / "requests.csv")))
    per_request = sorted(float(r["tool schemas"]) for r in rows)
    cells = _table_row(text, "t1", "## Tool schemas")
    middle = tp.med(per_request)  # not the last request's value
    assert abs(float(cells[2]) - middle) <= 0.01 * middle


def test_growth_is_split_by_the_number_of_tool_calls(tmp_path):
    none = _record([100], msgs=[{"role": "user", "content": "q?"}], qid="B1", calls=0)
    msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "q?"}]
    none["context"]["messages"] = msgs
    one = _record([100, 200], qid="B2", calls=1)
    several = _record([100, 200, 300], msgs=_multi_call_messages(), qid="B3", calls=2)
    out, text = _profile(tmp_path, records=[none, one, several])
    rows = list(csv.DictReader(open(out / "requests.csv")))
    assert {r["question_id"]: r["kind"] for r in rows} == {
        "B1": "single turn, no tool call",
        "B2": "single turn, one tool call",
        "B3": "single turn, two or more tool calls",
    }
    assert "* single turn, one tool call: request 1: 100 (n=1), request 2: 200" in text
