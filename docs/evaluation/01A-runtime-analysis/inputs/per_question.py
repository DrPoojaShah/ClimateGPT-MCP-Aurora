#!/usr/bin/env python3
"""Run time per question for Campaign 1 (without and with MCP tools) and Campaign 2 (MCP).

Reads the stored step files (read only): docs/evaluation/01A-171/RUN-*-steps.json and
docs/evaluation/01A-174/evidence/campaign2/*-steps.json. For each question and mode it adds the
request latencies of each run (model time), averages the repeats and writes per_question.csv and
per_question_summary.json in the parent folder.
The one run that failed with an error (Campaign 1, B022 repeat 1) is dropped; its question was run again in
the resumed batch.
Standard library only. Run from the repository root:
  python3 -I docs/evaluation/01A-runtime-analysis/inputs/per_question.py
"""
import collections, csv, glob, json, os, statistics

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(OUT, "..", "..", ".."))
EV = os.path.join(ROOT, "docs", "evaluation")


def runs(pattern, mode):
    """All runs of the files that matched, without the run that failed with an error.
    The resumed batches of Campaign 1 restart their repeat numbers, so runs are not matched on
    (question, repeat); the one errored row (B022 repeat 1) is simply dropped."""
    out = []
    for f in sorted(glob.glob(os.path.join(EV, pattern))):
        for r in json.load(open(f))["records"]:
            if r["mode"] != mode:
                continue
            rounds = r["step_5_tool_selection"]["rounds"]
            err = any(x.get("outcome") not in ("success", None) for x in rounds) or r["step_10_final_response"].get("error")
            if err:
                continue
            out.append({"q": r["question_id"], "cat": r["category"], "model_s": sum(x["latency_seconds"] or 0 for x in rounds),
                        "requests": len(rounds), "completion": sum((x.get("tokens") or {}).get("completion_tokens") or 0 for x in rounds),
                        "prompt": sum((x.get("tokens") or {}).get("prompt_tokens") or 0 for x in rounds),
                        "max_prompt": max([(x.get("tokens") or {}).get("prompt_tokens") or 0 for x in rounds] or [0])})
    return out


def by_question(best):
    g = collections.defaultdict(list)
    for r in best:
        g[r["q"]].append(r)
    return g


def verdicts(path, key):
    """Pass count per question for the MCP runs of a graded file (key: 'final' or 'verdict')."""
    out = collections.defaultdict(lambda: [0, 0])
    for r in json.load(open(path))["runs"]:
        if r["mode"] != "mcp":
            continue
        v = (r.get("final") or {}).get("verdict") if key == "final" else r.get("verdict")
        out[r["id"]][1] += 1
        out[r["id"]][0] += (v == "pass")
    return out


def baseline_verdicts(path):
    out = collections.defaultdict(lambda: [0, 0])
    for r in json.load(open(path))["runs"]:
        if r["mode"] != "baseline":
            continue
        v = (r.get("final") or {}).get("verdict")
        out[r["id"]][1] += 1
        out[r["id"]][0] += (v == "pass")
    return out


def change_driver(a, b):
    """Why the median run time moved between the campaigns: one rule, applied the same way to every question.
    unchanged: the time moved by less than 1 second. requests: the median number of requests differs by at
    least 1, in the same direction as the time. answer length: the median answer tokens differ by at least 15%,
    in the same direction as the time (and the requests do not explain it). other: neither explains it."""
    dt = b["time"] - a["time"]
    if abs(dt) < 1.0:
        return "unchanged"
    d_req, d_tok = b["req"] - a["req"], b["tok"] - a["tok"]
    if abs(d_req) >= 1 and (d_req > 0) == (dt > 0):
        return "requests"
    if a["tok"] and abs(d_tok) / a["tok"] >= 0.15 and (d_tok > 0) == (dt > 0):
        return "answer length"
    return "other"


def multi_turn_questions(pattern):
    found = set()
    for f in sorted(glob.glob(os.path.join(EV, pattern))):
        for r in json.load(open(f))["records"]:
            if r["step_1_user_query"].get("earlier_turns"):
                found.add(r["question_id"])
    return found


def main():
    sets = {"c1_baseline": runs("01A-171/RUN-baseline-*-steps.json", "baseline"),
            "c1_mcp": runs("01A-171/RUN-mcp-*-steps.json", "mcp"),
            "c2_mcp": runs("01A-174/evidence/campaign2/*-steps.json", "mcp")}
    grouped = {k: by_question(v) for k, v in sets.items()}
    qs = sorted(set().union(*[set(g) for g in grouped.values()]))
    rows = []
    for q in qs:
        row = {"question_id": q, "category": next((r["cat"] for g in grouped.values() if q in g for r in g[q]), "")}
        for k, g in grouped.items():
            rs = g.get(q, [])
            row[f"{k}_runs"] = len(rs)
            row[f"{k}_model_s_mean"] = round(statistics.mean(r["model_s"] for r in rs), 1) if rs else ""
            row[f"{k}_requests_mean"] = round(statistics.mean(r["requests"] for r in rs), 2) if rs else ""
            row[f"{k}_completion_tokens_mean"] = round(statistics.mean(r["completion"] for r in rs)) if rs else ""
        rows.append(row)
    with open(os.path.join(OUT, "per_question.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    summ = {}
    for k, best in sets.items():
        vals = best
        summ[k] = {"runs": len(vals), "model_time_min_total": round(sum(v["model_s"] for v in vals) / 60, 1),
                   "model_s_per_run_median": round(statistics.median(v["model_s"] for v in vals), 1),
                   "by_category_model_s_mean": {c: round(statistics.mean(v["model_s"] for v in vals if v["cat"] == c), 1)
                                                 for c in sorted({v["cat"] for v in vals})}}

    # Question-by-question comparison of Campaign 1 and Campaign 2 (MCP)
    c1g = os.path.join(EV, "01A-172", "campaign1", "graded.json")
    c2g = sorted(glob.glob(os.path.join(EV, "01A-174", "evidence", "campaign2", "*campaign2-graded*.json")))[0]
    p1f, p1a, p2a = verdicts(c1g, "final"), verdicts(c1g, "auto"), verdicts(c2g, "final")
    multi = multi_turn_questions("01A-171/RUN-mcp-*-steps.json") | multi_turn_questions("01A-174/evidence/campaign2/*-steps.json")
    med = lambda rs, k: statistics.median(r[k] for r in rs)
    frac = lambda d, q: f"{d[q][0]}/{d[q][1]}" if q in d else ""
    p1b = baseline_verdicts(c1g)
    comp_rows = []
    for q in qs:
        a, b = grouped["c1_mcp"].get(q, []), grouped["c2_mcp"].get(q, [])
        if not a or not b:
            continue
        base = grouped["c1_baseline"].get(q, [])
        drv = change_driver({"time": med(a, "model_s"), "req": med(a, "requests"), "tok": med(a, "completion")},
                            {"time": med(b, "model_s"), "req": med(b, "requests"), "tok": med(b, "completion")})
        comp_rows.append({
            "question_id": q, "category": a[0]["cat"], "turns": "multi" if q in multi else "single",
            "c1_baseline_run_time_s_median": round(med(base, "model_s"), 1) if base else "",
            "c1_baseline_requests_median": med(base, "requests") if base else "",
            "c1_baseline_answer_tokens_median": round(med(base, "completion")) if base else "",
            "c1_baseline_pass_final": frac(p1b, q),
            "time_change_s": round(med(b, "model_s") - med(a, "model_s"), 1), "change_driver": drv,
            "c1_run_time_s_median": round(med(a, "model_s"), 1), "c2_run_time_s_median": round(med(b, "model_s"), 1),
            "c1_requests_median": med(a, "requests"), "c2_requests_median": med(b, "requests"),
            "c1_max_prompt_tokens_median": round(med(a, "max_prompt")), "c2_max_prompt_tokens_median": round(med(b, "max_prompt")),
            "c1_answer_tokens_median": round(med(a, "completion")), "c2_answer_tokens_median": round(med(b, "completion")),
            "c1_pass_final": frac(p1f, q), "c1_pass_automatic": frac(p1a, q), "c2_pass_automatic": frac(p2a, q)})
    with open(os.path.join(OUT, "per_question_comparison.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(comp_rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(comp_rows)
    tot = lambda d: sum(v[0] for v in d.values())
    summ["comparison_checks"] = {"questions": len(comp_rows), "c1_pass_final_total": tot(p1f), "c1_pass_automatic_total": tot(p1a),
                                  "c2_pass_automatic_total": tot(p2a), "multi_turn_questions": len(multi)}
    with open(os.path.join(OUT, "per_question_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summ, fh, indent=2); fh.write("\n")
    print(json.dumps(summ, indent=2))


main()
