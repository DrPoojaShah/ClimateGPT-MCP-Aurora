"""Card 01A-182: results of Campaign 1 from the FINAL verdicts in graded.json.

Usage: python3 analyse_campaign1_182.py <graded.json> <sample.csv> <out.md> [<before-sample graded.json>]

Reads run["final"] (answer, tool, verdict, source), which is the human-reviewed
verdict: a review-sheet verdict where a person (or a checked model draft) decided, the
verdict both AI graders agree on where no sheet holds the run, otherwise the automatic verdict.
Each of the 831 runs per mode is counted once. Writes one Markdown file.
"""
import collections
import csv
import json
import math
import random
import sys

graded_path, sample_path, out_path = sys.argv[1:4]
before_path = sys.argv[4] if len(sys.argv) > 4 else None
data = json.load(open(graded_path, encoding="utf8"))
runs = data["runs"]
sample = {r["bank_id"] for r in csv.DictReader(open(sample_path, encoding="utf8"))}
MODES = ("baseline", "mcp")
by_mode = {m: [r for r in runs if r["mode"] == m] for m in MODES}
out = []


def w(line=""):
    out.append(line)


def rate(rs, field="verdict"):
    rs = list(rs)
    n = len(rs)
    p = sum(1 for r in rs if r["final"][field] == "pass")
    return "%d/%d (%.1f%%)" % (p, n, 100.0 * p / n) if n else "-"


w("# Campaign 1 results from the final verdicts (card 01A-182)")
w()
w("Source: `%s`; grading version %s. Verdict used: `final`: the verdict of a review sheet where a person (or a model draft checked by the reviewer) decided, the verdict on which both AI graders agree where no sheet holds the run (638 runs; it replaces only the answer verdict), and otherwise the automatic verdict."
  % (graded_path, data.get("grading_version")))
w()
w("## Sanity check: what the final verdicts rest on")
w()
w("| Mode | Runs | Final from a person | Final from a model draft checked by a person (part 1) | Final from the two AI graders (both agree) | Final automatic | Not decided |")
w("|---|---:|---:|---:|---:|---:|---:|")


def source_kind(r):
    src = r["final"].get("source", "?")
    if src.startswith("human_model"):
        return "model-drafted"
    if src == "human":
        return "person"
    if src in ("ai", "ai-agreed", "ai_agreed"):
        return "ai"
    return src


for m in MODES:
    c = collections.Counter(source_kind(r) for r in by_mode[m])
    undecided = sum(1 for r in by_mode[m] if r["final"]["verdict"] not in ("pass", "fail"))
    w("| %s | %d | %d | %d | %d | %d | %d |" % (
        m, len(by_mode[m]), c.get("person", 0), c.get("model-drafted", 0), c.get("ai", 0), c.get("automatic", 0), undecided))
w()
w("Runs of part 1 carry the final source `human_model_drafted` in graded.json: a language model drafted the verdict and the reviewer checked it, so they are counted apart from the runs a person scored.")
w()
w("(Source values found: %s)" % sorted({r["final"].get("source", "?") for r in runs}))
w()
if not any(source_kind(r) == "person" for r in runs):
    w("**WARNING: no final verdict comes from a person. These are automatic verdicts: do not quote them as results.**")
    w()

def question_majority(rs):
    per = collections.defaultdict(list)
    for r in rs:
        per[r["id"]].append(r["final"]["verdict"] == "pass")
    return per


def cluster_interval(rs, resamples=2000, seed=172):
    """95% interval of the run pass rate, resampling QUESTIONS (the three repeats of a question stay together)."""
    per = question_majority(rs)
    ids = sorted(per)
    rng = random.Random(seed)
    rates = []
    for _ in range(resamples):
        pick = [ids[rng.randrange(len(ids))] for _ in ids]
        total = sum(len(per[i]) for i in pick)
        rates.append(100.0 * sum(sum(per[i]) for i in pick) / total)
    rates.sort()
    return rates[int(0.025 * resamples)], rates[int(0.975 * resamples) - 1]


w("## Overall (277 questions x 3 repeats per mode)")
w()
w("The interval resamples the 277 questions (their three repeats stay together), because the repeats of one question mostly agree; counting the 831 runs as independent would give a narrower interval than the real uncertainty.")
w()
w("| Mode | Overall pass | Answer pass | Tool pass (MCP only) | Questions passing by majority of repeats | 95% interval of the overall pass rate (resampling questions) |")
w("|---|---|---|---|---|---|")
for m in MODES:
    rs = by_mode[m]
    per = question_majority(rs)
    maj_n = sum(1 for v in per.values() if sum(v) * 2 > len(v))
    lo, hi = cluster_interval(rs)
    tool = rate([r for r in rs if r["final"]["tool"] in ("pass", "fail")], "tool") if m == "mcp" else "n/a"
    w("| %s | %s | %s | %s | %d of %d (%.1f%%) | %.1f%% to %.1f%% |" % (m, rate(rs), rate(rs, "answer"), tool, maj_n, len(per), 100.0 * maj_n / len(per), lo, hi))
w()

for attr, title in (("category", "Category"), ("difficulty", "Difficulty"), ("persona", "Persona")):
    w("## By %s" % title.lower())
    w()
    w("| %s | Baseline | MCP | Gain (points) |" % title)
    w("|---|---|---|---:|")
    keys = sorted({r[attr] for r in runs})
    for k in keys:
        b = [r for r in by_mode["baseline"] if r[attr] == k]
        mc = [r for r in by_mode["mcp"] if r[attr] == k]
        if not b and not mc:
            continue
        pb = sum(1 for r in b if r["final"]["verdict"] == "pass") / len(b) if b else float("nan")
        pm = sum(1 for r in mc if r["final"]["verdict"] == "pass") / len(mc) if mc else float("nan")
        w("| %s | %s | %s | %+.1f |" % (k, rate(b), rate(mc), 100 * (pm - pb)))
    w()

w("## Spread across the three repeats (overall, answer and tool pass rate)")
w()
w("| Mode | Measure | Repeat 1 | Repeat 2 | Repeat 3 | Range (points) |")
w("|---|---|---|---|---|---:|")
for m in MODES:
    for field, label in (("verdict", "overall"), ("answer", "answer"), ("tool", "tool")):
        if field == "tool" and m != "mcp":
            continue
        cells, vals = [], []
        for k in (1, 2, 3):
            rs = [r for r in by_mode[m] if r["repeat"] == k and (field != "tool" or r["final"]["tool"] in ("pass", "fail"))]
            cells.append(rate(rs, field))
            vals.append(100.0 * sum(1 for r in rs if r["final"][field] == "pass") / len(rs) if rs else float("nan"))
        w("| %s | %s | %s | %.1f |" % (m, label, " | ".join(cells), max(vals) - min(vals)))
w()

w("## Consistency per question (three repeats)")
w()
w("| Mode | All pass | Mixed | All fail | Questions |")
w("|---|---:|---:|---:|---:|")
per_q = {m: collections.defaultdict(list) for m in MODES}
for m in MODES:
    for r in by_mode[m]:
        per_q[m][r["id"]].append(r["final"]["verdict"] == "pass")
    c = collections.Counter("all pass" if all(v) else ("all fail" if not any(v) else "mixed") for v in per_q[m].values())
    w("| %s | %d | %d | %d | %d |" % (m, c["all pass"], c["mixed"], c["all fail"], len(per_q[m])))
w()


def maj(m, i):
    v = per_q[m].get(i, [])
    return sum(v) * 2 > len(v)


def mcnemar(ids):
    b = sum(1 for i in ids if maj("baseline", i) and not maj("mcp", i))
    c = sum(1 for i in ids if maj("mcp", i) and not maj("baseline", i))
    n = b + c
    k = min(b, c)
    p = min(1.0, 2 * sum(math.comb(n, j) for j in range(k + 1)) / 2 ** n) if n else 1.0
    return b, c, p


w("## Paired test, baseline against MCP (exact McNemar, majority of three repeats per question)")
w()
w("| Questions | Baseline passes only | MCP passes only | p-value |")
w("|---|---:|---:|---:|")
for label, ids in (("all 277", sorted(per_q["mcp"])), ("the 102 paired", sorted(sample & set(per_q["mcp"])))):
    b, c, p = mcnemar(ids)
    w("| %s | %d | %d | %.3g |" % (label, b, c, p))
w()

if before_path:
    before = json.load(open(before_path, encoding="utf8"))["runs"]
    w("## Before and after on the same 102 questions (accuracy)")
    w()
    w("The before sample has one repeat of each question (102 runs per mode); Campaign 1 has three (306 runs per mode). The question bank changed in four rows between the freezes (B016, B017, B024, B025).")
    w()
    w("| Mode | Measure | Before sample (102 runs) | Campaign 1, same 102 questions (306 runs) |")
    w("|---|---|---|---|")
    for m in MODES:
        b = [r for r in before if r["mode"] == m and r["id"] in sample]
        a_ = [r for r in by_mode[m] if r["id"] in sample]
        w("| %s | overall pass | %s | %s |" % (m, rate(b), rate(a_)))
        w("| %s | answer pass | %s | %s |" % (m, rate(b, "answer"), rate(a_, "answer")))
        if m == "mcp":
            w("| mcp | tool pass | %s | %s |" % (rate([r for r in b if r["final"]["tool"] in ("pass", "fail")], "tool"), rate([r for r in a_ if r["final"]["tool"] in ("pass", "fail")], "tool")))
    w()
    w("Like for like: the automatic verdicts on both sides (the before sample has no review applied to its graded file yet, so this is the comparison that does not mix grading methods).")
    w()
    w("| Mode | Measure | Before sample, automatic (102 runs) | Campaign 1, same 102 questions, automatic (306 runs) |")
    w("|---|---|---|---|")

    def rate_auto(rs, field):
        rs = list(rs)
        p = sum(1 for r in rs if r[field] == "pass")
        return "%d/%d (%.1f%%)" % (p, len(rs), 100.0 * p / len(rs)) if rs else "-"

    for m in MODES:
        b = [r for r in before if r["mode"] == m and r["id"] in sample]
        a_ = [r for r in by_mode[m] if r["id"] in sample]
        w("| %s | overall pass | %s | %s |" % (m, rate_auto(b, "verdict"), rate_auto(a_, "verdict")))
        if m == "mcp":
            w("| mcp | tool pass | %s | %s |" % (rate_auto([r for r in b if r["tool_verdict"] in ("pass", "fail")], "tool_verdict"), rate_auto([r for r in a_ if r["tool_verdict"] in ("pass", "fail")], "tool_verdict")))
    w()

w("## Errors, declining, and cut answers")
w()
w("| Mode | Endpoint errors | Cut at the 2,048-token limit | Final answer cut | Pass rate without runs whose final answer was cut |")
w("|---|---:|---:|---:|---|")
for m in MODES:
    rs = by_mode[m]
    err = sum(1 for r in rs if r.get("error"))
    cut = sum(1 for r in rs if r.get("output_limit_reached"))
    fc = sum(1 for r in rs if r.get("final_answer_cut"))
    w("| %s | %d | %d | %d | %s |" % (m, err, cut, fc, rate([r for r in rs if not r.get("final_answer_cut")])))
w()
w("Questions whose expected answer is a refusal (expected status `unsupported`): pass rate means the model declined correctly.")
w()
w("| Mode | Pass rate on refusal questions | Pass rate on answerable questions |")
w("|---|---|---|")
for m in MODES:
    rs = by_mode[m]
    un = [r for r in rs if r.get("expected_status") == "unsupported"]
    an = [r for r in rs if r.get("expected_status") != "unsupported"]
    w("| %s | %s | %s |" % (m, rate(un), rate(an)))
w()

open(out_path, "w", encoding="utf8").write("\n".join(out) + "\n")
print("wrote", out_path)
