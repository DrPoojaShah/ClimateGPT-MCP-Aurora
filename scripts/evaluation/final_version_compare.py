"""01A-178: compare the core questions before metadata v1 with the final version.

The 01A-178 version selected for Campaign 2 is the default model-facing text on
``main``, which Campaign 1 (01A-171) ran three times on every bank question.
This compares the core pilot questions in the last full MCP pilot before
metadata v1 (01A-153, 15 October 2026) with the same questions in Campaign 1.
Both sides are graded by the same automatic grader (01A-172.4,
``campaign_grading``): the pilot evidence is graded here, Campaign 1 is read
from its committed ``graded.json``. A pilot question ``P-Bnnn`` is bank
question ``Bnnn``. A pair is compared only when the whole conversation is the
same (the earlier user turns and the graded question, ignoring case and
punctuation). Otherwise it is left out with the reason: ``P-T01`` is not in
the bank, and ``P-B047-B048`` asks the B048 follow-up after the B047 question,
while Campaign 1 asks B047 on its own and B048 after a different first turn.

A question passes when most of its scored runs pass (2 of 3). Errors are left
out. No model request is sent.

Usage (from the repository root):
    python -m scripts.evaluation.final_version_compare --out report.json
"""

from __future__ import annotations

import argparse
import collections
import json
import re
from pathlib import Path

from scripts.evaluation import campaign_grading

ROOT = Path(__file__).resolve().parents[2]
BEFORE = "docs/evaluation/01A-153/pilot-mcp-2026-10-15-full.json"
AFTER = "docs/evaluation/01A-172/campaign1/graded.json"


def passes_by_question(runs):
    """Question ID -> list of True/False, one per scored run."""
    out = collections.defaultdict(list)
    for run in runs:
        if run["verdict"] != "error":
            out[run["id"]].append(run["verdict"] == "pass")
    return dict(out)


def _norm(text):
    return re.sub(r"\W+", " ", (text or "").casefold()).strip()


def conversations(runs):
    """Question ID -> (earlier user turns, graded question), normalised."""
    out = {}
    for run in runs:
        out.setdefault(
            run["id"],
            (
                tuple(_norm(turn) for turn in run.get("history") or []),
                _norm(run.get("question")),
            ),
        )
    return out


def bank_id(pilot_id):
    """``P-B078`` -> ``B078``; ``P-B047-B048`` -> ``B047``; others -> None."""
    if not pilot_id.startswith("P-B"):
        return None
    return "B" + pilot_id[3:].split("-")[0]


def majority(values):
    return sum(values) * 2 > len(values)


def compare(before, after, talk_before=None, talk_after=None):
    """Per-question verdicts and the change-log counts.

    ``talk_before`` and ``talk_after`` map a question ID to its conversation
    (see ``conversations``); when given, a pair whose conversations differ is
    left out instead of compared.
    """
    rows, left_out = [], []
    for pilot_id in sorted(before):
        bid = bank_id(pilot_id)
        if bid not in after:
            left_out.append({"pilot_id": pilot_id, "reason": "not in the bank"})
            continue
        if talk_before is not None and talk_before[pilot_id] != talk_after[bid]:
            left_out.append(
                {
                    "pilot_id": pilot_id,
                    "bank_id": bid,
                    "reason": "different conversation (earlier turns or question)",
                }
            )
            continue
        b, a = before[pilot_id], after[bid]
        rows.append(
            {
                "pilot_id": pilot_id,
                "bank_id": bid,
                "before_runs_passed": f"{sum(b)}/{len(b)}",
                "after_runs_passed": f"{sum(a)}/{len(a)}",
                "before": "pass" if majority(b) else "fail",
                "after": "pass" if majority(a) else "fail",
                "passed_every_run_before_failed_one_after": all(b) and not all(a),
            }
        )
    count = collections.Counter(f"{r['before']}_to_{r['after']}" for r in rows)
    return {
        "questions_compared": len(rows),
        "left_out": left_out,
        "fail_to_pass": count["fail_to_pass"],
        "pass_to_fail": count["pass_to_fail"],
        "pass_to_pass": count["pass_to_pass"],
        "fail_to_fail": count["fail_to_fail"],
        "passed_every_run_before_failed_one_after": sum(
            r["passed_every_run_before_failed_one_after"] for r in rows
        ),
        "runs_passed_before": sum(
            int(r["before_runs_passed"].split("/")[0]) for r in rows
        ),
        "runs_passed_after": sum(
            int(r["after_runs_passed"].split("/")[0]) for r in rows
        ),
        "runs_scored_before": sum(
            int(r["before_runs_passed"].split("/")[1]) for r in rows
        ),
        "runs_scored_after": sum(
            int(r["after_runs_passed"].split("/")[1]) for r in rows
        ),
        "questions": rows,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    graded = campaign_grading.grade_evidence([str(ROOT / BEFORE)])
    after = json.loads((ROOT / AFTER).read_text(encoding="utf-8"))
    mcp = [r for r in after["runs"] if r["mode"] == "mcp"]
    report = {
        "before": {
            "evidence": BEFORE,
            "commit": json.loads((ROOT / BEFORE).read_text(encoding="utf-8"))["config"][
                "commit"
            ],
            "grading_version": graded["grading_version"],
        },
        "after": {
            "evidence": AFTER,
            "commit": after["inputs"][0]["commit"],
            "grading_version": after["grading_version"],
        },
        **compare(
            passes_by_question(graded["runs"]),
            passes_by_question(mcp),
            conversations(graded["runs"]),
            conversations(mcp),
        ),
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        f"{report['questions_compared']} questions: "
        f"fail->pass {report['fail_to_pass']}, pass->fail {report['pass_to_fail']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
