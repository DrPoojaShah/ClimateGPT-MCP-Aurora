"""01A-173: second blind review of the 01A-172 sample and three-way agreement.

The sample of 01A-172 is scored again by a second reviewer who sees neither the
automatic grader's verdicts nor the first reviewer's:

* ``sheet``: a blank sheet for the second reviewer, rebuilt from the graded file
  and the sample key, so nothing from the first reviewer's sheet can reach it.
* ``report``: agreement between the two reviewers and between each reviewer and
  the automatic answer verdict (percentage and Cohen's kappa), plus every
  disagreement with its reason, as JSON and Markdown.

Nothing in this module invents a human verdict.

Usage (from the repository root):
    D=docs/evaluation/01A-172
    python -m scripts.evaluation.second_review sheet \\
        --graded $D/campaign1-graded.json --key $D/campaign1-blind-sample-key.json \\
        --out $D/campaign1-blind-sample-second.csv
    # the second reviewer fills the sheet, then:
    python -m scripts.evaluation.second_review report \\
        --graded $D/campaign1-graded.json --key $D/campaign1-blind-sample-key.json \\
        --first $D/campaign1-blind-sample.csv \\
        --second $D/campaign1-blind-sample-second.csv \\
        --out $D/campaign1-second-review-agreement
"""

import argparse
import collections
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.evaluation import campaign_grading as cg  # noqa: E402
from scripts.evaluation import hand_check  # noqa: E402

# Text the reviewers judged: it must be the same on both sheets.
SHARED_COLUMNS = ("question_id", "question", "expected_answer", "answer")
FIRST, SECOND, GRADER = "reviewer_1", "reviewer_2", "grader"
COMPARISONS = ((FIRST, SECOND), (FIRST, GRADER), (SECOND, GRADER))


def blank_sheet(graded, key):
    return cg.sample_rows(graded, key)


def read_sheet(path):
    """A filled sheet. Excel's "CSV UTF-8" starts the file with a byte-order mark."""
    with open(path, newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def _check_same_sample(first_rows, second_rows, key):
    """Refuse sheets that are not the same answers: agreement would mean nothing."""
    expected = sorted(s["sample_id"] for s in key["samples"])
    for name, rows in (("first", first_rows), ("second", second_rows)):
        found = sorted(r["sample_id"] for r in rows)
        if found != expected:
            raise ValueError("%s sheet: sample ids differ from the key" % name)
    second = {r["sample_id"]: r for r in second_rows}
    for row in first_rows:
        for column in SHARED_COLUMNS:
            if row[column] != second[row["sample_id"]][column]:
                raise ValueError(
                    "%s: %s differs between the sheets" % (row["sample_id"], column)
                )


def _reviewers(rows):
    return sorted({(r.get("reviewer") or "").strip() for r in rows} - {""})


def _compare(rows, left, right):
    pairs = [
        (r[left], r[right])
        for r in rows
        if r[left] in cg.VERDICTS and r[right] in cg.VERDICTS
    ]
    out = hand_check._agreement(pairs, list(cg.VERDICTS), "none")
    out["agree"] = sum(a == b for a, b in pairs)
    out["counts"] = {
        "%s_%s" % (a, b): sum(p == (a, b) for p in pairs)
        for a in cg.VERDICTS
        for b in cg.VERDICTS
    }
    return out


def _notes(sheet_row):
    return (sheet_row.get("human_note") or "").strip()


def report(graded, key, first_rows, second_rows):
    _check_same_sample(first_rows, second_rows, key)
    first_names, second_names = _reviewers(first_rows), _reviewers(second_rows)
    shared = sorted(set(first_names) & set(second_names))
    if shared:
        raise ValueError("%s reviewed both sheets" % ", ".join(shared))

    by_key = {r["run_key"]: r for r in graded["runs"]}
    run_of = {s["sample_id"]: by_key[s["run_key"]] for s in key["samples"]}
    first = {r["sample_id"]: r for r in first_rows}
    second = {r["sample_id"]: r for r in second_rows}

    rows, disagreements, missing_reason, not_blind = [], [], [], []
    for sample_id in sorted(run_of):
        run = run_of[sample_id]
        row = {
            FIRST: cg._clean(first[sample_id].get("human_verdict")),
            SECOND: cg._clean(second[sample_id].get("human_verdict")),
            GRADER: run["answer_verdict"],
        }
        rows.append(row)
        # The flagged-run sheet shows automatic verdicts; whoever reviewed this
        # run there has seen them and is not blind on this answer.
        flagged_by = (run.get("human") or {}).get("reviewer")
        if flagged_by and flagged_by in first_names + second_names:
            not_blind.append({"sample_id": sample_id, "reviewer": flagged_by})
        if not (row[FIRST] in cg.VERDICTS and row[SECOND] in cg.VERDICTS):
            continue
        if len(set(row.values())) == 1:
            continue
        item = {
            "sample_id": sample_id,
            "run_key": run["run_key"],
            "question_id": run["id"],
            "category": run["category"],
            "difficulty": run["difficulty"],
            "graded_by": run["answer_graded_by"],
            "grader_reasons": (run.get("checklist") or {}).get("reasons")
            or run["runner_answer"].get("reasons", []),
            "reason_reviewer_1": _notes(first[sample_id]),
            "reason_reviewer_2": _notes(second[sample_id]),
        }
        item.update(row)
        disagreements.append(item)
        if not (item["reason_reviewer_1"] and item["reason_reviewer_2"]):
            missing_reason.append(sample_id)

    comparisons = {"%s_vs_%s" % c: _compare(rows, *c) for c in COMPARISONS}
    unscored = {
        name: [s for s, r in zip(sorted(run_of), rows) if r[name] not in cg.VERDICTS]
        for name in (FIRST, SECOND)
    }
    fully_scored = len(run_of) - len(set(unscored[FIRST] + unscored[SECOND]))
    grader_comparisons = [comparisons["%s_vs_%s" % c] for c in COMPARISONS[1:]]
    return {
        "task": "01A-173",
        "seed": key["seed"],
        "sample_size": len(run_of),
        "scored_by_both": fully_scored,
        "unscored": unscored,
        "reviewers": {FIRST: first_names, SECOND: second_names},
        "graded_by": dict(
            collections.Counter(r["answer_graded_by"] for r in run_of.values())
        ),
        "comparisons": comparisons,
        "grader_target": cg.AGREEMENT_TARGET,
        "grader_meets_target": all(
            c["exact_agreement"] is not None
            and c["exact_agreement"] >= cg.AGREEMENT_TARGET
            for c in grader_comparisons
        ),
        "disagreements": disagreements,
        "disagreements_without_a_reason": missing_reason,
        "reviewed_in_flagged_sheet": not_blind,
        "exit_criteria": [
            {
                "criterion": "same sample of at least %d answers scored by both"
                % cg.MIN_SAMPLE,
                "met": fully_scored >= cg.MIN_SAMPLE and fully_scored == len(run_of),
            },
            {
                "criterion": "a named second reviewer, different from the first",
                "met": bool(first_names and second_names),
            },
            {
                "criterion": "no reviewer saw a sampled run in the flagged sheet",
                "met": not not_blind,
            },
            {
                "criterion": "every disagreement has a reason from both reviewers",
                "met": not missing_reason,
            },
        ],
    }


def _cell(text):
    return " ".join(str(text).split()).replace("|", "\\|") or "(none)"


def _pct(rate):
    return "–" if rate is None else "%.1f %%" % (100 * rate)


def report_markdown(data):
    names = {
        FIRST: "Reviewer 1 (%s)" % ", ".join(data["reviewers"][FIRST] or ["unnamed"]),
        SECOND: "Reviewer 2 (%s)" % ", ".join(data["reviewers"][SECOND] or ["unnamed"]),
        GRADER: "Automatic grader",
    }
    lines = [
        "# 01A-173: Second review agreement",
        "",
        "Sample: %d answers (seed %s), %d scored by both reviewers. Verdicts are "
        "pass or fail on the answer; Cohen's kappa is unweighted."
        % (data["sample_size"], data["seed"], data["scored_by_both"]),
        "",
        "| Comparison | n | Agree | Agreement | κ | pass/pass | pass/fail "
        "| fail/pass | fail/fail |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for left, right in COMPARISONS:
        c = data["comparisons"]["%s_vs_%s" % (left, right)]
        lines.append(
            "| %s vs %s | %d | %d | %s | %s | %d | %d | %d | %d |"
            % (
                names[left],
                names[right],
                c["n"],
                c["agree"],
                _pct(c["exact_agreement"]),
                "undefined" if c["kappa"] is None else c["kappa"],
                c["counts"]["pass_pass"],
                c["counts"]["pass_fail"],
                c["counts"]["fail_pass"],
                c["counts"]["fail_fail"],
            )
        )
    lines += [
        "",
        "Each count column gives the left verdict, then the right verdict. Kappa "
        "falls when nearly every verdict is the same, so read it with the counts.",
        "",
        "Each reviewer against the grader, target %s (01A-137 section 8.4): **%s**."
        % (
            _pct(data["grader_target"]),
            "met" if data["grader_meets_target"] else "not met",
        ),
        "",
        "Automatic verdicts by source: "
        + ", ".join("%s %d" % kv for kv in sorted(data["graded_by"].items()))
        + ".",
        "",
        "## Disagreements (%d)" % len(data["disagreements"]),
        "",
    ]
    if data["disagreements"]:
        lines += [
            "| Sample | Question | R1 | R2 | Grader | R1 reason | R2 reason "
            "| Grader reasons |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for d in data["disagreements"]:
            lines.append(
                "| %s | %s | %s | %s | %s | %s | %s | %s |"
                % (
                    d["sample_id"],
                    d["question_id"],
                    d[FIRST],
                    d[SECOND],
                    d[GRADER],
                    _cell(d["reason_reviewer_1"]),
                    _cell(d["reason_reviewer_2"]),
                    _cell("; ".join(d["grader_reasons"])),
                )
            )
    else:
        lines.append("None.")
    lines += ["", "## Checks from the files", ""]
    lines += [
        "- [%s] %s" % ("x" if c["met"] else " ", c["criterion"])
        for c in data["exit_criteria"]
    ]
    if data["reviewed_in_flagged_sheet"]:
        lines += [
            "",
            "Not blind (reviewed in the flagged sheet): "
            + ", ".join(
                "%s by %s" % (x["sample_id"], x["reviewer"])
                for x in data["reviewed_in_flagged_sheet"]
            )
            + ".",
        ]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sheet")
    p.add_argument("--graded", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("report")
    p.add_argument("--graded", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--first", required=True)
    p.add_argument("--second", required=True)
    p.add_argument("--out", required=True, help="path without extension")
    args = parser.parse_args(argv)

    graded, key = cg._read_json(args.graded), cg._read_json(args.key)
    if args.cmd == "sheet":
        rows = blank_sheet(graded, key)
        cg.write_csv(rows, args.out, cg.SAMPLE_COLUMNS)
        print("%d answers -> %s" % (len(rows), args.out))
        print("sha256 %s" % cg.sha256_file(args.out))
        return 0
    try:
        data = report(graded, key, read_sheet(args.first), read_sheet(args.second))
    except ValueError as error:
        print("refused: %s" % error)
        return 1
    data["first_sheet_sha256"] = cg.sha256_file(args.first)
    data["second_sheet_sha256"] = cg.sha256_file(args.second)
    out = Path(args.out)
    cg._write_json(data, out.with_suffix(".json"))
    out.with_suffix(".md").write_text(report_markdown(data), encoding="utf-8")
    for item in data["exit_criteria"]:
        print("[%s] %s" % ("x" if item["met"] else " ", item["criterion"]))
    print("-> %s.json, %s.md" % (out, out))
    return 0 if all(i["met"] for i in data["exit_criteria"]) else 1


if __name__ == "__main__":
    sys.exit(main())
