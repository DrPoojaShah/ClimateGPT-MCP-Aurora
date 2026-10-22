"""01A-153: turn pilot evidence into per-category results and a capacity estimate.

Reads one baseline and one MCP evidence file written by
`scripts.integration.climategpt_mcp_nl` and prints a JSON report. No requests
are sent. The estimate uses measured wall time per question run (model time,
MCP tool time and the pause between requests), so it already reflects the
sequential execution policy of the shared endpoint.

    python -m scripts.evaluation.pilot_capacity \\
        --baseline docs/evaluation/01A-153/pilot-baseline-2026-10-15.json \\
        --mcp docs/evaluation/01A-153/pilot-mcp-2026-10-15-full.json \\
        [--baseline-regrade FILE] [--mcp-regrade FILE]
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import statistics
from pathlib import Path

WINDOWS_HOURS = (6, 12)
DEFAULT_REPEATS = 3
DEFAULT_RESERVE = 0.25  # share of a window kept for reruns and regression checks


def _time(value):
    return datetime.datetime.fromisoformat(value)


def run_seconds(record):
    """Wall time of one question run, from its first request to its last answer."""
    return (_time(record["finished_at"]) - _time(record["started_at"])).total_seconds()


def mode_profile(evidence):
    """Requests, wall time and tokens per question run for one evidence file."""
    records = evidence["results"]
    seconds = [run_seconds(r) for r in records]
    requests = [len(r["requests"]) for r in records]
    tokens = [
        sum(q.get("usage", {}).get("total_tokens", 0) for q in r["requests"])
        for r in records
    ]
    statuses = [q.get("http_status") for r in records for q in r["requests"]]
    first = min(_time(r["started_at"]) for r in records)
    last = max(_time(r["finished_at"]) for r in records)
    return {
        "runs": len(records),
        "requests": sum(requests),
        "requests_per_run_mean": round(statistics.mean(requests), 2),
        "requests_per_run_max": max(requests),
        "run_seconds_mean": round(statistics.mean(seconds), 2),
        "run_seconds_p90": round(_percentile(seconds, 0.9), 2),
        "run_seconds_max": round(max(seconds), 2),
        "tokens_per_run_mean": round(statistics.mean(tokens)),
        "wall_seconds": round((last - first).total_seconds(), 1),
        "non_200_responses": sum(1 for s in statuses if s != 200),
        "errors": sum(1 for r in records if r.get("verdict") == "error"),
        "aborted": evidence.get("execution", {}).get("aborted"),
    }


def _percentile(values, share):
    ordered = sorted(values)
    index = max(0, math.ceil(share * len(ordered)) - 1)
    return ordered[index]


def by_category(baseline, mcp):
    """Answer passes per category for both modes and the MCP tool passes."""
    table = {}
    for mode, evidence in (("baseline", baseline), ("mcp", mcp)):
        for r in evidence["results"]:
            row = table.setdefault(
                r["category"],
                {"runs": 0, "baseline_answer": 0, "mcp_answer": 0, "mcp_tool": 0},
            )
            if mode == "baseline":
                row["runs"] += 1
                row["baseline_answer"] += r["answer"]["verdict"] == "pass"
            else:
                row["mcp_answer"] += r["answer"]["verdict"] == "pass"
                row["mcp_tool"] += r["tool"]["verdict"] == "pass"
    return dict(sorted(table.items()))


def capacity(baseline_profile, mcp_profile, repeats, reserve, safety="p90"):
    """Questions that fit a window when every question runs in both modes.

    A question costs `repeats` baseline runs plus `repeats` MCP runs. The
    p90 run time is used so that slow questions do not overrun the window.
    """
    key = "run_seconds_p90" if safety == "p90" else "run_seconds_mean"
    per_question = repeats * (baseline_profile[key] + mcp_profile[key])
    requests = repeats * (
        baseline_profile["requests_per_run_mean"] + mcp_profile["requests_per_run_mean"]
    )
    result = {
        "repeats": repeats,
        "reserve": reserve,
        "seconds_per_question_both_modes": round(per_question, 1),
        "requests_per_question_both_modes": round(requests, 1),
        "windows": {},
    }
    for hours in WINDOWS_HOURS:
        usable = hours * 3600 * (1 - reserve)
        questions = int(usable // per_question)
        result["windows"]["%dh" % hours] = {
            "questions": questions,
            "model_requests": round(questions * requests),
        }
    return result


def apply_regrade(evidence, regraded):
    """Replace stored verdicts with those of a `--regrade` file (timing kept)."""
    if regraded is None:
        return evidence
    verdicts = {(r["id"], r["repeat"]): r for r in regraded["results"]}
    results = []
    for record in evidence["results"]:
        new = verdicts[(record["id"], record["repeat"])]
        results.append({**record, **{k: new[k] for k in ("answer", "tool", "verdict")}})
    return {**evidence, "results": results}


def report(baseline, mcp, repeats=DEFAULT_REPEATS, reserve=DEFAULT_RESERVE):
    base = mode_profile(baseline)
    tool = mode_profile(mcp)
    return {
        "baseline": base,
        "mcp": tool,
        "by_category": by_category(baseline, mcp),
        "capacity_p90": capacity(base, tool, repeats, reserve, "p90"),
        "capacity_mean": capacity(base, tool, repeats, reserve, "mean"),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--mcp", type=Path, required=True)
    parser.add_argument("--baseline-regrade", type=Path)
    parser.add_argument("--mcp-regrade", type=Path)
    parser.add_argument("--repeats", type=int, default=DEFAULT_REPEATS)
    parser.add_argument("--reserve", type=float, default=DEFAULT_RESERVE)
    args = parser.parse_args(argv)
    if args.repeats < 1 or not 0 <= args.reserve < 1:
        parser.error("repeats must be >= 1 and reserve in [0, 1)")

    def load(path):
        return json.loads(path.read_text(encoding="utf-8")) if path else None

    baseline = apply_regrade(load(args.baseline), load(args.baseline_regrade))
    mcp = apply_regrade(load(args.mcp), load(args.mcp_regrade))
    print(json.dumps(report(baseline, mcp, args.repeats, args.reserve), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
