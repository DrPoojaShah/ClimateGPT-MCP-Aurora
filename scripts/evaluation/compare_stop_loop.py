"""01A-216 follow-up: compare B024 stops and loops, control against compact.

Reads two runner result files (``--out`` JSON from
``scripts.integration.climategpt_mcp_nl``) and applies the 10-versus-10
condition of the agreed 01A-216 regression rule
(``docs/evaluation/01A-216/README.md``): if the compact run shows more stops or
loops than the pre-compaction control, that counts as a regression and the
seasonal compact format is changed.

A run counts as a stop or loop when it ends without a final answer
(``no_final_response``). It is a *loop* when the runner stopped it on a limit
(``max_tool_rounds_exceeded`` or a ``stop_reason``), and a *stop* otherwise
(for example ``unknown_tool_selected``). Runs with an endpoint error are not
counted as stops or loops; any endpoint error makes the comparison invalid,
because the rule compares model behaviour, not transport failures.

Offline only: this script never sends a request.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

LOOP_FAILURES = {"max_tool_rounds_exceeded"}


def classify(run: dict[str, Any]) -> str:
    """Return ``error``, ``loop``, ``stop``, ``pass`` or ``fail`` for one run."""
    if run.get("error"):
        return "error"
    answer = run.get("answer") or {}
    reasons = list(answer.get("reasons") or []) + list(run.get("reasons") or [])
    if "no_final_response" in reasons:
        if run.get("stop_reason") or run.get("failure") in LOOP_FAILURES:
            return "loop"
        if "max_tool_rounds_exceeded" in reasons:
            return "loop"
        return "stop"
    return "pass" if answer.get("verdict") == "pass" else "fail"


def summarise(evidence: dict[str, Any], question: str) -> dict[str, Any]:
    runs = [r for r in evidence.get("results", []) if r.get("id") == question]
    counts = {k: 0 for k in ("pass", "fail", "stop", "loop", "error")}
    for run in runs:
        counts[classify(run)] += 1
    config = evidence.get("config", {})
    return {
        "commit": config.get("commit"),
        "tracked_files_clean": config.get("tracked_files_clean"),
        "runs": len(runs),
        **counts,
        "stops_and_loops": counts["stop"] + counts["loop"],
        "endpoint_errors": evidence.get("execution", {}).get("request_errors", 0),
    }


def compare(control: dict, compact: dict, question: str, repeats: int) -> dict:
    a = summarise(control, question)
    b = summarise(compact, question)
    problems = []
    for name, side in (("control", a), ("compact", b)):
        if side["runs"] != repeats:
            problems.append(
                f"{name}: {side['runs']} {question} runs, expected {repeats}"
            )
        if side["error"] or side["endpoint_errors"]:
            problems.append(f"{name}: endpoint errors present")
        if side["tracked_files_clean"] is not True:
            problems.append(f"{name}: worktree not recorded as clean")
    if problems:
        verdict = "invalid"
    elif b["stops_and_loops"] > a["stops_and_loops"]:
        verdict = "regression"
    else:
        verdict = "no_regression"
    return {
        "question": question,
        "rule": "01A-216 agreed regression rule, 10-versus-10 condition: "
        "more stops or loops with the compact format than with the control "
        "counts as a regression",
        "control": a,
        "compact": b,
        "verdict": verdict,
        "problems": problems,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("control", type=Path, help="pre-compaction result JSON")
    parser.add_argument("compact", type=Path, help="compact result JSON")
    parser.add_argument("--question", default="B024")
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--out", type=Path, help="write the comparison JSON here")
    args = parser.parse_args(argv)
    result = compare(
        json.loads(args.control.read_text()),
        json.loads(args.compact.read_text()),
        args.question,
        args.repeats,
    )
    text = json.dumps(result, indent=2) + "\n"
    if args.out:
        args.out.write_text(text)
    sys.stdout.write(text)
    return {"no_regression": 0, "regression": 1}.get(result["verdict"], 2)


if __name__ == "__main__":
    raise SystemExit(main())
