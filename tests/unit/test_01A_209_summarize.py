"""01A-209: capped runs are counted as incomplete, never as passes."""

import importlib.util
import pathlib

import pytest

PATH = (
    pathlib.Path(__file__).resolve().parents[2] / "docs/evaluation/01A-209/summarize.py"
)
spec = importlib.util.spec_from_file_location("summarize_01a_209", PATH)
summarize = importlib.util.module_from_spec(spec)
spec.loader.exec_module(summarize)


def run(final_response, finishes, verdict="pass"):
    return {
        "id": "B027",
        "repeat": 1,
        "final_response": final_response,
        "answer": {"verdict": verdict},
        "requests": [{"finish_reason": f} for f in finishes],
    }


@pytest.mark.parametrize(
    "final_response, verdict",
    [("Based on the data ...", "pass"), ("", "fail"), (None, "fail")],
)
def test_last_request_at_length_is_capped_even_with_no_answer(final_response, verdict):
    row = summarize.run_metrics("qwen", run(final_response, ["length"], verdict))
    assert row["answer_capped_at_max_tokens"] is True
    assert row["counted_answer_verdict"] == "incomplete"


def test_run_that_finished_normally_is_not_capped():
    row = summarize.run_metrics("qwen", run("Answer.", ["tool_calls", "stop"]))
    assert row["answer_capped_at_max_tokens"] is False
    assert row["counted_answer_verdict"] == "pass"


def test_capped_empty_answer_counts_in_per_case_totals():
    rows = [
        summarize.run_metrics("qwen", run("", ["length"], "fail")),
        summarize.run_metrics("qwen", run("Answer.", ["stop"])),
    ]
    (case,) = summarize.per_case(rows)
    assert case["answers_capped"] == 1
    assert case["answer_pass_counted"] == 1
