"""Offline tests for the 01A-153 capacity report."""

from scripts.evaluation import pilot_capacity as pc


def _record(category, start, end, requests, answer="pass", tool="pass"):
    return {
        "category": category,
        "started_at": "2026-10-15T20:00:%02d+00:00" % start,
        "finished_at": "2026-10-15T20:00:%02d+00:00" % end,
        "requests": [
            {"http_status": 200, "usage": {"total_tokens": 100}}
            for _ in range(requests)
        ],
        "answer": {"verdict": answer},
        "tool": {"verdict": tool},
        "verdict": "pass" if answer == tool == "pass" else "fail",
    }


BASELINE = {
    "results": [
        _record("A", 0, 4, 1, tool="n/a"),
        _record("H", 6, 12, 1, answer="fail", tool="n/a"),
    ]
}
MCP = {
    "results": [
        _record("A", 20, 30, 3),
        _record("H", 32, 36, 1, tool="fail"),
    ]
}


def test_mode_profile_uses_wall_time_and_requests():
    profile = pc.mode_profile(MCP)
    assert profile["runs"] == 2
    assert profile["requests"] == 4
    assert profile["requests_per_run_mean"] == 2
    assert profile["run_seconds_mean"] == 7
    assert profile["run_seconds_max"] == 10
    assert profile["wall_seconds"] == 16
    assert profile["non_200_responses"] == 0


def test_by_category_counts_both_modes():
    table = pc.by_category(BASELINE, MCP)
    assert table["A"] == {
        "runs": 1,
        "baseline_answer": 1,
        "mcp_answer": 1,
        "mcp_tool": 1,
    }
    assert table["H"] == {
        "runs": 1,
        "baseline_answer": 0,
        "mcp_answer": 1,
        "mcp_tool": 0,
    }


def test_capacity_counts_both_modes_repeats_and_reserve():
    base = {"run_seconds_p90": 6, "requests_per_run_mean": 1}
    mcp = {"run_seconds_p90": 10, "requests_per_run_mean": 2}
    result = pc.capacity(base, mcp, repeats=3, reserve=0.25)
    assert result["seconds_per_question_both_modes"] == 48
    # 6 h * 0.75 = 16,200 s; 16,200 // 48 = 337
    assert result["windows"]["6h"]["questions"] == 337
    assert result["windows"]["6h"]["model_requests"] == 337 * 9
    assert result["windows"]["12h"]["questions"] == 675


def test_apply_regrade_replaces_verdicts_and_keeps_timing():
    evidence = {
        "results": [dict(_record("A", 0, 4, 1, answer="fail"), id="X", repeat=1)]
    }
    regraded = {
        "results": [
            {
                "id": "X",
                "repeat": 1,
                "answer": {"verdict": "pass"},
                "tool": {"verdict": "pass"},
                "verdict": "pass",
            }
        ]
    }
    merged = pc.apply_regrade(evidence, regraded)
    assert merged["results"][0]["answer"]["verdict"] == "pass"
    assert merged["results"][0]["started_at"] == evidence["results"][0]["started_at"]
    assert pc.apply_regrade(evidence, None) is evidence
