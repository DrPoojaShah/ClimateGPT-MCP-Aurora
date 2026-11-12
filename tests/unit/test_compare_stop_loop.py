import json
from pathlib import Path

from scripts.evaluation import compare_stop_loop as csl

ROOT = Path(__file__).resolve().parents[2]
FIVE = ROOT / "docs/evaluation/01A-216/b024-5x-control"


def run(verdict="pass", reasons=(), **extra):
    return {
        "id": "B024",
        "answer": {"verdict": verdict, "reasons": list(reasons)},
        **extra,
    }


def evidence(runs, clean=True, errors=0):
    return {
        "config": {"commit": "abc", "tracked_files_clean": clean},
        "execution": {"request_errors": errors},
        "results": runs,
    }


def test_classify_separates_stops_loops_and_answers():
    assert csl.classify(run()) == "pass"
    assert csl.classify(run("fail", ["no_decline_or_unavailable_statement"])) == "fail"
    assert (
        csl.classify(run("fail", ["no_final_response", "unknown_tool_selected"]))
        == "stop"
    )
    assert (
        csl.classify(run("fail", ["no_final_response"], stop_reason="budget")) == "loop"
    )
    assert (
        csl.classify(
            run("fail", ["no_final_response"], failure="max_tool_rounds_exceeded")
        )
        == "loop"
    )
    assert csl.classify(run("fail", ["no_final_response"], error="http 500")) == "error"


def test_more_compact_stops_or_loops_is_a_regression():
    control = evidence([run()] * 10)
    compact = evidence([run()] * 9 + [run("fail", ["no_final_response"])])
    assert csl.compare(control, compact, "B024", 10)["verdict"] == "regression"


def test_equal_or_fewer_stops_and_loops_is_not_a_regression():
    stop = run("fail", ["no_final_response"])
    control = evidence([run()] * 8 + [stop] * 2)
    compact = evidence([run()] * 8 + [stop] * 2)
    assert csl.compare(control, compact, "B024", 10)["verdict"] == "no_regression"


def test_wrong_answers_are_not_counted_as_stops_or_loops():
    control = evidence([run()] * 10)
    compact = evidence([run()] * 7 + [run("fail", ["value_wrong"])] * 3)
    assert csl.compare(control, compact, "B024", 10)["verdict"] == "no_regression"


def test_missing_runs_dirty_tree_or_endpoint_errors_make_it_invalid():
    full = evidence([run()] * 10)
    assert csl.compare(evidence([run()] * 9), full, "B024", 10)["verdict"] == "invalid"
    assert (
        csl.compare(evidence([run()] * 10, clean=False), full, "B024", 10)["verdict"]
        == "invalid"
    )
    assert (
        csl.compare(full, evidence([run()] * 10, errors=1), "B024", 10)["verdict"]
        == "invalid"
    )


def test_stored_five_repeat_evidence_reproduces_the_earlier_finding():
    control = json.loads((FIVE / "precomp-5x.json").read_text())
    compact = json.loads((FIVE / "compact-5x.json").read_text())
    result = csl.compare(control, compact, "B024", 5)
    assert result["control"]["stops_and_loops"] == 0
    assert result["compact"]["stop"] == 1
    assert result["compact"]["loop"] == 1
    assert result["verdict"] == "regression"
