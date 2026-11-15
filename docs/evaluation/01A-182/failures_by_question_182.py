"""Card 01A-182, criterion 8: MCP failures of Campaign 1 by question, with the diagnosis where one exists.

Usage: python3 failures_by_question_182.py <graded.json> <01A-177 failure-diagnoses.csv> <out.md>

A question is listed when at least one of its three MCP repeats has a final verdict of fail. Its
diagnosis comes from two places only: the 01A-177 diagnosis of the before sample (one row per failing
run, causes proposed and still to be confirmed by a person) and the 01A-209 cross-model diagnostic,
which classified five of those cases (the table in docs/evaluation/01A-209/README.md, section
"Classification and handoff to 01A-178"). Every other failing question is listed as not diagnosed.
"""
import collections
import csv
import json
import sys

graded_path, diag_path, out_path = sys.argv[1:4]
runs = [r for r in json.load(open(graded_path, encoding="utf8"))["runs"] if r["mode"] == "mcp"]
diag = {r["question_id"]: r for r in csv.DictReader(open(diag_path, encoding="utf8"))}

# 01A-209: classification of five cases (README of 01A-209, "Classification and handoff to 01A-178")
C209 = {
    "B024": "tool shape (multi-place GSA tool)",
    "B026": "tool shape (multi-place GSA tool)",
    "B027": "tool descriptions (GSA has no monthly values)",
    "B182": "system prompt (policy recommendation)",
    "B246": "system prompt (policy recommendation)",
}
GROUP = {
    "mcp_design": "Context problem",
    "grader": "Grader or question bank",
    "question": "Grader or question bank",
    "model": "ClimateGPT itself",
}

by_q = collections.defaultdict(dict)
meta = {}
for r in runs:
    by_q[r["id"]][r["repeat"]] = r["final"]["verdict"]
    meta[r["id"]] = (r["category"], r["difficulty"])
failing = sorted(q for q, v in by_q.items() if "fail" in v.values())

rows, undiag = [], collections.Counter()
for q in failing:
    v = by_q[q]
    verdicts = " / ".join(v[k] for k in (1, 2, 3))
    cat, dif = meta[q]
    if q in C209:
        group, basis = "Context problem", "01A-209: " + C209[q]
        d = diag.get(q)
        step = d["first_wrong_step"] if d else ""
        cause = d["cause"] if d else ""
        rows.append((q, cat, dif, verdicts, group, basis, step, cause))
    elif q in diag:
        d = diag[q]
        group = GROUP.get(d["cause"], d["cause"])
        rows.append((q, cat, dif, verdicts, group, "01A-177 (before sample)", d["first_wrong_step"], d["cause"]))
    else:
        undiag[cat] += 1
        rows.append((q, cat, dif, verdicts, "Not diagnosed", "-", "", ""))

diagnosed = [r for r in rows if r[4] != "Not diagnosed"]
counts = collections.Counter(r[4] for r in rows)
out = []


def w(line=""):
    out.append(line)


w("# Campaign 1: MCP failures by question (card 01A-182, criterion 8)")
w()
w("Source: `%s` (final verdicts); diagnoses from `docs/evaluation/01A-177/failure-diagnoses.csv` and `docs/evaluation/01A-209/README.md`." % graded_path)
w()
w("A question is listed when at least one of its three MCP repeats failed: **%d of 277 questions**. **%d** have a diagnosis; **%d are not diagnosed**: the full-bank diagnosis (01A-177, part 2) was not done. The causes in 01A-177 are proposed and still to be confirmed by a person; the 01A-209 classes are diagnostic evidence about how models differ and still need a person to confirm them." % (len(failing), len(diagnosed), counts["Not diagnosed"]))
w()
w("| Group | Questions |")
w("|---|---:|")
for g in ("Context problem", "ClimateGPT itself", "Grader or question bank", "Not diagnosed"):
    w("| %s | %d |" % (g, counts[g]))
w("| **All** | **%d** |" % len(rows))
w()
w("Context problem: system prompt, tool descriptions, tool shape or metadata (the 01A-177 cause `mcp_design` and the five 01A-209 cases). ClimateGPT itself: cause `model` in 01A-177 and not classified as context by 01A-209. Grader or question bank: 01A-177 causes `grader` and `question`; two of the questions (B017, B025) were corrected before Campaign 1 (`docs/evaluation/01A-179/README.md`) and still fail in at least one repeat.")
w()
w("## Diagnosed questions")
w()
w("| Question | Category | Difficulty | MCP verdicts (r1 / r2 / r3) | Group | Basis | First wrong step (01A-177) | Cause (01A-177) |")
w("|---|---|---|---|---|---|---|---|")
for r in diagnosed:
    w("| " + " | ".join(r) + " |")
w()
w("## Not diagnosed")
w()
w("%d questions failed at least one MCP repeat and have no recorded diagnosis, by category: %s." % (counts["Not diagnosed"], ", ".join("%s %d" % (c, n) for c, n in sorted(undiag.items()))))
w()
w("| Question | Category | Difficulty | MCP verdicts (r1 / r2 / r3) |")
w("|---|---|---|---|")
for r in rows:
    if r[4] == "Not diagnosed":
        w("| %s | %s | %s | %s |" % r[:4])
open(out_path, "w", encoding="utf8").write("\n".join(out) + "\n")
print("wrote", out_path)
