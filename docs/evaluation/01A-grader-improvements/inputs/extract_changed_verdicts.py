#!/usr/bin/env python3
"""List the Campaign 1 answer verdicts that a person changed, with the reviewer's note and a cause group.

Reads docs/evaluation/01A-172/campaign1/graded.json (read only) and writes
changed_verdicts.csv and cause_summary.json in the parent folder.
Run from the repository root: python3 -I docs/evaluation/01A-grader-improvements/inputs/extract_changed_verdicts.py
Standard library only. The cause group of each case was assigned by reading the reviewer's note.
"""
import csv, json, os, collections

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(OUT, "..", "..", ".."))
SRC = os.path.join(ROOT, "docs", "evaluation", "01A-172", "campaign1", "graded.json")

CAUSE = {
    "missing required limit or decision criterion": [("B127", 1), ("B077", 2), ("B112", 3), ("B212", 1), ("B214", 2), ("B216", 3), ("B090", 2)],
    "point-versus-area comparison judged with the 5% threshold": [("B215", 1), ("B217", 1), ("B217", 3)],
    "required value, count or ordering missing or wrong": [("B243", 3), ("B220", 1), ("B220", 3), ("B140", 1)],
    "unsupported or incorrect added content": [("B083", 2), ("B010", 3), ("B249", 2)],
    "grader too strict (correct answer failed)": [("B072", 1), ("B024", 2), ("B070", 3)],
}
LOOKUP = {k: c for c, ks in CAUSE.items() for k in ks}


def main():
    runs = json.load(open(SRC))["runs"]
    rows = []
    for r in runs:
        if r["final"]["source"] != "human" or r["final"]["answer"] == r["answer_verdict"]:
            continue
        key = (r["id"], r["trial"])
        rows.append({
            "question_id": r["id"], "trial": r["trial"], "mode": r["mode"], "category": r["category"],
            "automatic_verdict": r["answer_verdict"], "final_verdict": r["final"]["answer"],
            "graded_by": r["answer_graded_by"], "flags": ";".join(r["flags"]),
            "cause_group": LOOKUP.get(key, "UNASSIGNED"), "reviewer": r["human"].get("reviewer", ""),
            "reviewer_note": r["human"].get("note", ""),
        })
    rows.sort(key=lambda x: (x["cause_group"], x["question_id"], x["trial"]))
    with open(os.path.join(OUT, "changed_verdicts.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    by = collections.defaultdict(list)
    for x in rows:
        by[x["cause_group"]].append(f"{x['question_id']} r{x['trial']}")
    ai = [r for r in runs if r["final"]["source"] == "ai_agreed" and r["final"]["answer"] != r["answer_verdict"]]
    summ = {
        "people_changed": len(rows),
        "pass_to_fail": sum(x["automatic_verdict"] == "pass" for x in rows),
        "fail_to_pass": sum(x["automatic_verdict"] == "fail" for x in rows),
        "by_cause": {k: {"cases": len(v), "runs": v} for k, v in by.items()},
        "graded_by": dict(collections.Counter(x["graded_by"] for x in rows)),
        "ai_agreed_changed": len(ai),
        "ai_agreed_flags": dict(collections.Counter(f for r in ai for f in r["flags"]).most_common()),
    }
    json.dump(summ, open(os.path.join(OUT, "cause_summary.json"), "w"), indent=2)
    print(json.dumps(summ, indent=2))
    assert not [x for x in rows if x["cause_group"] == "UNASSIGNED"], "unassigned case"


main()
