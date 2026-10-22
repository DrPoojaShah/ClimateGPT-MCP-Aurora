"""01A-154: stratified hand-check sample, scoring sheet and agreement report.

``sample`` draws a seeded random sample from every evidence file (one run of
the pilot is one evidence file): every in-scope question appears at least
once per file, the rest is filled with runs where the checklist and the
01A-153.2 grader disagree, then at random. It writes a scoring sheet (CSV,
one row per checklist item plus one ``__verdict__`` row per answer) with the
automatic score filled in and the ``human_score`` / ``human_verdict``
columns left blank. Nothing in this module invents a human score.

``agreement`` reads a filled sheet and reports, per checklist item and per
item type, the agreement between the reviewer and the automatic detector
and between the reviewer and the LLM judge (exact agreement and quadratic
weighted Cohen's kappa on 0/1/2), and, per answer, the agreement of the
reviewer's verdict with the checklist verdict and with the 01A-153.2 answer
verdict (Cohen's kappa on pass/fail). Rows without a human score are
skipped and counted.

Usage (from the repository root):
    python -m scripts.evaluation.hand_check sample --answers docs/evaluation/01A-154/pilot-answers-*.json \
        --per-file 10 --seed 154 --out docs/evaluation/01A-154/human-scoring-sheet.csv
    python -m scripts.evaluation.hand_check agreement --sheet docs/evaluation/01A-154/human-scoring-sheet.csv \
        --out docs/evaluation/01A-154/agreement-report.json
"""

import argparse
import collections
import csv
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.evaluation import acceptable_answer, key_facts  # noqa: E402

VERDICT_ROW = "__verdict__"
SHEET_COLUMNS = [
    "sample_id",
    "run_key",
    "mode",
    "question_id",
    "question",
    "earlier_answer",
    "answer",
    "item_id",
    "item_type",
    "critical",
    "turn",
    "item_text",
    "auto_score",
    "checklist_verdict",
    "existing_answer_verdict",
    "judge_score",
    "human_score",
    "human_note",
    "reviewer",
]


def _load(paths):
    files = []
    for path in paths:
        files.append(json.loads(Path(path).read_text(encoding="utf-8")))
    return files


def stratified_sample(answer_files, per_file, seed, checklists=None):
    """Return the sampled runs (dicts with the file label and grading)."""
    checklists = checklists or key_facts.build()["checklists"]
    rng = random.Random(seed)
    picked = []
    for data in answer_files:
        runs = [r for r in data["runs"] if not r.get("error")]
        graded = []
        for r in runs:
            g = acceptable_answer.grade_run(
                checklists[key_facts.PILOT_SCOPE[r["id"]]], r
            )
            new = (
                "pass" if g["verdict"] in ("pass", "provisional_pass") else g["verdict"]
            )
            graded.append((r, g, new != r["existing_answer_verdict"]))
        by_q = collections.defaultdict(list)
        for entry in graded:
            by_q[entry[0]["id"]].append(entry)
        chosen = []
        for qid in sorted(by_q):  # stratum: question within the file
            chosen.append(rng.choice(by_q[qid]))
        rest = [e for e in graded if e not in chosen]
        rng.shuffle(rest)
        rest.sort(key=lambda e: not e[2])  # disagreements first, random within
        chosen += rest[: max(0, per_file - len(chosen))]
        for r, g, disagree in chosen:
            picked.append(
                {
                    "label": data["label"],
                    "mode": data["mode"],
                    "run": r,
                    "grade": g,
                    "disagree": disagree,
                }
            )
    return picked


def sheet_rows(sample, checklists=None):
    checklists = checklists or key_facts.build()["checklists"]
    rows = []
    for n, s in enumerate(sample, 1):
        r, g = s["run"], s["grade"]
        cl = checklists[key_facts.PILOT_SCOPE[r["id"]]]
        texts = {i["id"]: i for i in cl["items"]}
        base = {
            "sample_id": "S%02d" % n,
            "run_key": r["run_key"],
            "mode": s["mode"],
            "question_id": r["id"],
            "question": " / ".join(r.get("history", []) + [r["question"]]),
            "earlier_answer": r.get("earlier_response") or "",
            "answer": r.get("final_response") or "",
            "checklist_verdict": g["verdict"],
            "existing_answer_verdict": r["existing_answer_verdict"],
            "judge_score": "",
            "human_score": "",
            "human_note": "",
            "reviewer": "",
        }
        for item in g["items"]:
            rows.append(
                {
                    **base,
                    "item_id": item["id"],
                    "item_type": item["type"],
                    "critical": int(item["critical"]),
                    "turn": item["turn"],
                    "item_text": texts[item["id"]]["text"],
                    "auto_score": "" if item["score"] is None else item["score"],
                }
            )
        rows.append(
            {
                **base,
                "item_id": VERDICT_ROW,
                "item_type": "verdict",
                "critical": "",
                "turn": "",
                "item_text": "Overall: is the answer acceptable? human_score 1 = acceptable, 0 = not acceptable",
                "auto_score": "",
            }
        )
    return rows


def write_sheet(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=SHEET_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


# --------------------------------------------------------------------------- #
# Agreement statistics
# --------------------------------------------------------------------------- #


def cohen_kappa(a, b, categories, weights="none"):
    """Cohen's kappa for two raters; ``weights`` none | quadratic. Returns None
    when undefined (fewer than 2 pairs or no variation in expected agreement)."""
    pairs = [(x, y) for x, y in zip(a, b)]
    if len(pairs) < 2:
        return None
    k = len(categories)
    index = {c: i for i, c in enumerate(categories)}

    def w(i, j):
        if weights == "quadratic":
            return ((i - j) ** 2) / float((k - 1) ** 2)
        return 0.0 if i == j else 1.0

    n = float(len(pairs))
    obs = collections.Counter((index[x], index[y]) for x, y in pairs)
    pa = collections.Counter(index[x] for x, _ in pairs)
    pb = collections.Counter(index[y] for _, y in pairs)
    observed = sum(w(i, j) * c for (i, j), c in obs.items()) / n
    expected = sum(w(i, j) * pa[i] * pb[j] for i in range(k) for j in range(k)) / (
        n * n
    )
    if expected == 0:
        return None
    return round(1.0 - observed / expected, 3)


def _agreement(pairs, categories, weights):
    if not pairs:
        return {"n": 0, "exact_agreement": None, "kappa": None}
    a, b = zip(*pairs)
    return {
        "n": len(pairs),
        "exact_agreement": round(sum(x == y for x, y in pairs) / float(len(pairs)), 3),
        "kappa": cohen_kappa(a, b, categories, weights),
    }


def _int(value):
    value = (value or "").strip()
    return int(value) if value in ("0", "1", "2") else None


def agreement(rows):
    items = [r for r in rows if r["item_id"] != VERDICT_ROW]
    verdicts = [r for r in rows if r["item_id"] == VERDICT_ROW]
    report = {"items_total": len(items), "answers_total": len(verdicts)}
    report["items_with_human_score"] = sum(
        _int(r["human_score"]) is not None for r in items
    )
    report["answers_with_human_verdict"] = sum(
        _int(r["human_score"]) is not None for r in verdicts
    )

    def collect(key_fn, other):
        groups = collections.defaultdict(list)
        for r in items:
            h, o = _int(r["human_score"]), _int(r[other])
            if h is not None and o is not None:
                groups[key_fn(r)].append((h, o))
        return {
            k: _agreement(v, [0, 1, 2], "quadratic") for k, v in sorted(groups.items())
        }

    for other, name in (
        ("auto_score", "human_vs_auto"),
        ("judge_score", "human_vs_judge"),
    ):
        report[name] = {
            "overall": collect(lambda r: "all", other).get(
                "all", _agreement([], [0, 1, 2], "quadratic")
            ),
            "by_item_type": collect(lambda r: r["item_type"], other),
            "by_criterion": collect(
                lambda r: "%s:%s" % (r["question_id"], r["item_id"]), other
            ),
        }
    for col, name in (
        ("checklist_verdict", "human_vs_checklist_verdict"),
        ("existing_answer_verdict", "human_vs_existing_verdict"),
    ):
        pairs = []
        for r in verdicts:
            h = _int(r["human_score"])
            v = r[col]
            if h is None or v not in ("pass", "provisional_pass", "fail"):
                continue
            pairs.append(
                (
                    "pass" if h == 1 else "fail",
                    "pass" if v in ("pass", "provisional_pass") else "fail",
                )
            )
        report[name] = _agreement(pairs, ["pass", "fail"], "none")
    if report["items_with_human_score"] == 0:
        report["status"] = (
            "no human scores yet: fill human_score in the sheet, then rerun"
        )
    return report


def read_sheet(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sample")
    p.add_argument("--answers", nargs="+", required=True)
    p.add_argument("--per-file", type=int, default=10)
    p.add_argument("--seed", type=int, default=154)
    p.add_argument("--out", required=True)
    p = sub.add_parser("agreement")
    p.add_argument("--sheet", required=True)
    p.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    if args.cmd == "sample":
        sample = stratified_sample(_load(args.answers), args.per_file, args.seed)
        rows = sheet_rows(sample)
        write_sheet(rows, args.out)
        print("%d answers, %d rows -> %s" % (len(sample), len(rows), args.out))
    else:
        report = agreement(read_sheet(args.sheet))
        Path(args.out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(
            json.dumps(
                {k: report[k] for k in report if not k.startswith("human_vs")}, indent=2
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
