"""01A-231 (01A-217 follow-up): tests for the Campaign 1 step-file analysis (offline fixtures)."""

import json

from scripts.evaluation import campaign1_step_analysis as c1

AT = "get_global_solar_atlas_annual_pv_power_potential_at_location"
SEASONAL = "get_nasa_power_seasonal_cycle_at_location"


def _round(calls=(), finish="tool_calls"):
    return {
        "calls": [{"tool": t, "arguments": a} for t, a in calls],
        "finish_reason": finish if calls else "stop",
        "timeout_retry": None,
    }


def _record(qid, repeat, rounds, turns=1, mode="mcp", error=None, failure=None):
    return {
        "question_id": qid,
        "mode": mode,
        "repeat": repeat,
        "category": "A",
        "step_1_user_query": {"text": "q", "earlier_turns": ["e"] * (turns - 1)},
        "step_5_tool_selection": {"rounds": rounds, "selection_failure": failure},
        "step_10_final_response": {
            "error": error,
            "finish_reason": None if error else "stop",
            "total_model_requests": len(rounds),
        },
        "automatic_grade": {"overall_verdict": "fail" if error else "pass"},
    }


def _write(tmp_path, name, records):
    path = tmp_path / name
    path.write_text(json.dumps({"records": records}))
    return path


def _fixture(tmp_path):
    loop = [(SEASONAL, {"place": "Fairfax, VA (GMU)", "start_year": 2011})]
    first = _write(
        tmp_path,
        "RUN-mcp-steps.json",
        [
            _record("B001", 1, [_round([(AT, {"place": "Richmond, VA"})]), _round()]),
            _record("B022", 1, [], error="connection_error"),
            _record(
                "B257",
                1,
                [_round(loop), _round(loop), _round(loop), _round()]
                + [_round(loop), _round()],
                turns=2,
            ),
            _record(
                "B012",
                1,
                [_round([(AT, {"place": "P%d" % i}) for i in range(10)])] * 4,
                failure="max_tool_rounds_exceeded",
            ),
        ],
    )
    resumed = _write(
        tmp_path,
        "RUN-mcp-resume1-steps.json",
        [_record("B022", 1, [_round()])],
    )
    resume2 = _write(
        tmp_path,
        "RUN-mcp-resume2-steps.json",
        [_record("B001", 1, [_round()]), _record("B001", 2, [_round()])],
    )
    base = _write(
        tmp_path,
        "RUN-baseline-steps.json",
        [_record("B253", 1, [_round()] * 3, turns=3, mode="baseline")],
    )
    return [first, resumed, resume2, base]


def test_profile_pattern_repeats_and_stop_reason(tmp_path):
    runs, _, _ = c1.load(_fixture(tmp_path))
    b257 = runs[("mcp", "B257", 1)]
    assert b257["user_turns"] == 2
    assert b257["model_requests"] == 6
    assert b257["pattern"] == ["seasonal"] * 3 + ["answer", "seasonal", "answer"]
    assert b257["identical_repeats"] == 3
    assert b257["repeated_calls"][0][0] == "seasonal"
    assert b257["repeated_calls"][0][2] == 4
    b012 = runs[("mcp", "B012", 1)]
    assert b012["stop_reason"] == "max_tool_rounds_exceeded"
    assert b012["max_calls_in_one_response"] == 10
    assert b012["tool_calls"] == 40


def test_resume2_offset_and_error_row_counted_once(tmp_path):
    runs, errors, inputs = c1.load(_fixture(tmp_path))
    assert {("mcp", "B001", r) for r in (1, 2, 3)} <= set(runs)
    assert runs[("mcp", "B001", 2)]["source"] == "RUN-mcp-resume2-steps.json"
    assert [i["repeat_offset"] for i in inputs] == [0, 0, 1, 0]
    assert len(inputs[0]["sha256"]) == 64
    assert len(errors) == 1
    assert errors[0]["question"] == "B022"
    assert errors[0]["superseded_by_good_run"] is True
    assert ("mcp", "B022", 1) in runs


def test_summary_thresholds_and_multi_turn(tmp_path):
    runs, errors, _ = c1.load(_fixture(tmp_path))
    s = c1.summarise(runs, errors)
    mcp = s["mcp"]
    assert mcp["runs"] == 6
    assert mcp["questions"] == 4
    assert mcp["error_rows"] == 1
    assert mcp["runs_over_3_requests"] == 2
    assert mcp["questions_over_3_requests"] == ["B012", "B257"]
    assert mcp["questions_over_5_requests"] == ["B257"]
    assert mcp["runs_over_8_requests"] == 0
    assert mcp["runs_over_5_user_turns"] == 0
    assert mcp["multi_turn_cases_with_6_requests"] == ["B257"]
    assert mcp["longest"][0]["question"] == "B257"
    assert [p["question"] for p in mcp["max_tool_rounds_exceeded"]] == ["B012"]
    assert s["baseline"]["max_model_requests"] == 3
    assert s["baseline"]["multi_turn_cases"]["B253"]["user_turns"] == 3


def test_duplicate_good_runs_rejected(tmp_path):
    a = _write(tmp_path, "a-steps.json", [_record("B001", 1, [_round()])])
    b = _write(tmp_path, "b-steps.json", [_record("B001", 1, [_round()])])
    try:
        c1.load([a, b])
    except ValueError as exc:
        assert "B001" in str(exc)
    else:
        raise AssertionError("duplicate good runs must be rejected")


def test_main_writes_json_and_markdown(tmp_path):
    out_json, out_md = tmp_path / "o.json", tmp_path / "o.md"
    paths = [str(p) for p in _fixture(tmp_path)]
    assert c1.main(paths + ["--json", str(out_json), "--markdown", str(out_md)]) == 0
    data = json.loads(out_json.read_text())
    assert set(data) == {"inputs", "by_mode", "error_rows"}
    text = out_md.read_text()
    assert "| mcp | 6 | 4 | 6 | 2 / 2 | 1 / 1 | 0 / 0 | 0 | 2 | 1 |" in text
    assert "error:connection_error" in text
