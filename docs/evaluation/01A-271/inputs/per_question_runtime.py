#!/usr/bin/env python3
"""Per-question run time: Campaign 1 (baseline, MCP) vs Campaign 2 (MCP).

Reads only stored evidence (read-only, no model calls):
  Campaign 1 steps:  docs/evaluation/01A-171/RUN-{baseline,mcp}-*-steps.json
  Campaign 1 batches: docs/evaluation/01A-171/RUN-*.json (config start/finish)
  Campaign 1 verdicts: docs/evaluation/01A-172/campaign1/graded.json
  Campaign 2 steps/batches: docs/evaluation/01A-174/evidence/campaign2/*batch*
  Campaign 2 verdicts: .../campaign2/01A-174-campaign2-graded-*.json

Writes to docs/evaluation/01A-271/:
  per_question_runtime.csv  one row per question (277)
  summary.json              totals, reconciliation, slowest, biggest changes
  crosscheck_pr172.json     vs PR #172 files on main (01A-runtime-analysis/)

Definitions (per run)
  run time    = step_10_final_response.timestamp - step_1_user_query.timestamp
                (wall clock of the run, as recorded in the steps)
  model time  = sum of latency_seconds over the ClimateGPT requests
  requests    = model requests with a latency and prompt tokens (as 01A-257)
  answer tok  = sum of completion_tokens over the run's requests
  prompt tok  = sum of prompt_tokens; largest prompt = max per request
Runs are paired by question id + repeat. Error runs (the one Campaign 1
connection error, B022 r1) are dropped; the resumed batch supplies the rerun.

Driver split: a per-request least-squares fit
  latency = a + b * prompt_tokens + c * completion_tokens
is computed per campaign/mode. A run's model time is then split into a
"request" part (a per request + b per prompt token) and an "answer" part
(c per completion token). The slowest questions and the biggest
Campaign 1 -> Campaign 2 changes are labelled by which part dominates the
difference. This is an association, not proof of cause.

Standard library only (Python 3.10+). Usage:
  python3 -I docs/evaluation/01A-271/inputs/per_question_runtime.py [ROOT]
      [--compare path/to/per_question_comparison.csv]
"""

import csv
import glob
import json
import os
import statistics as st
import sys
from datetime import datetime

MODES = ("c1_base", "c1_mcp", "c2_mcp")
LABEL = {
    "c1_base": "Campaign 1 baseline",
    "c1_mcp": "Campaign 1 MCP",
    "c2_mcp": "Campaign 2 MCP",
}


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def step_files(ev, mode):
    if mode == "c1_base":
        return sorted(glob.glob(os.path.join(ev, "01A-171/RUN-baseline-*-steps.json")))
    if mode == "c1_mcp":
        return sorted(glob.glob(os.path.join(ev, "01A-171/RUN-mcp-*-steps.json")))
    return sorted(
        glob.glob(os.path.join(ev, "01A-174/evidence/campaign2/*batch*-steps.json"))
    )


def batch_minutes(ev, mode):
    total = 0.0
    for f in step_files(ev, mode):
        c = load(f.replace("-steps.json", ".json"))["config"]
        total += (ts(c["finished_at"]) - ts(c["started_at"])).total_seconds()
    return total / 60


def read_runs(ev, mode):
    """{(qid, repeat): run dict}; also returns the per-request samples."""
    runs, reqs, dropped = {}, [], []
    for f in step_files(ev, mode):
        shift = 1 if f.endswith("-resume2-steps.json") else 0  # repeats 2-3 (RUN-LOG)
        for r in load(f)["records"]:
            key = (r["question_id"], r["repeat"] + shift)
            if (r.get("step_10_final_response") or {}).get("error"):
                dropped.append(f"{key[0]}:r{key[1]}")
                continue
            rounds = (r.get("step_5_tool_selection") or {}).get("rounds") or []
            lat, prm, cmp_ = [], [], []
            for rd in rounds:
                t = rd.get("tokens") or {}
                if rd.get("latency_seconds") is None or not t.get("prompt_tokens"):
                    continue
                lat.append(rd["latency_seconds"])
                prm.append(t["prompt_tokens"])
                cmp_.append(t.get("completion_tokens") or 0)
                reqs.append((rd["latency_seconds"], prm[-1], cmp_[-1]))
            start = ts(r["step_1_user_query"]["timestamp"])
            end = ts(r["step_10_final_response"]["timestamp"])
            if key in runs:
                raise SystemExit(f"duplicate run {mode} {key}")
            runs[key] = {
                "category": r["category"],
                "multi": bool(r["step_1_user_query"].get("earlier_turns")),
                "run_s": (end - start).total_seconds(),
                "model_s": sum(lat),
                "requests": len(lat),
                "prompt": sum(prm),
                "max_prompt": max(prm, default=0),
                "answer": sum(cmp_),
                "auto": (r.get("automatic_grade") or {}).get("overall_verdict"),
            }
    return runs, reqs, dropped


def fit(reqs):
    """Least squares latency = a + b*prompt + c*completion (normal equations)."""
    cols = [[1.0] * len(reqs), [p for _, p, _ in reqs], [c for _, _, c in reqs]]
    y = [lat for lat, _, _ in reqs]
    A = [
        [sum(x * z for x, z in zip(cols[i], cols[j])) for j in range(3)]
        for i in range(3)
    ]
    b = [sum(x * z for x, z in zip(cols[i], y)) for i in range(3)]
    for i in range(3):
        piv = A[i][i]
        A[i] = [v / piv for v in A[i]]
        b[i] /= piv
        for k in range(3):
            if k != i:
                f = A[k][i]
                A[k] = [vk - f * vi for vk, vi in zip(A[k], A[i])]
                b[k] -= f * b[i]
    return {
        "a_s_per_request": b[0],
        "b_s_per_prompt_token": b[1],
        "c_s_per_answer_token": b[2],
    }


def parts(run, coef):
    req = (
        coef["a_s_per_request"] * run["requests"]
        + coef["b_s_per_prompt_token"] * run["prompt"]
    )
    return req, coef["c_s_per_answer_token"] * run["answer"]


def verdicts(path, field):
    """{(mode, qid, repeat): 'pass'|'fail'} from a graded file."""
    out = {}
    for r in load(path)["runs"]:
        v = (
            (r.get("final") or {}).get("verdict")
            if field == "final"
            else r.get("verdict")
        )
        out[(r["mode"], r["id"], r["repeat"])] = v
    return out


def med(xs):
    return st.median(xs) if xs else None


def r1(x):
    return None if x is None else round(x, 1)


def corr(x, y):
    mx, my = st.mean(x), st.mean(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    return sxy / (sxx * syy) ** 0.5


def driver(d_req, d_ans):
    if abs(d_req) >= 2 * abs(d_ans):
        return "requests"
    if abs(d_ans) >= 2 * abs(d_req):
        return "answer length"
    return "both"


def main(argv):
    compare = None
    if "--compare" in argv:
        i = argv.index("--compare")
        compare = argv[i + 1]
        argv = argv[:i] + argv[i + 2 :]  # noqa: E203
    root = argv[1] if len(argv) > 1 else "."
    ev = os.path.join(root, "docs/evaluation")
    out_dir = os.path.join(ev, "01A-271")

    data, coefs, dropped, batch = {}, {}, {}, {}
    for m in MODES:
        data[m], reqs, dropped[m] = read_runs(ev, m)
        coefs[m] = fit(reqs)
        batch[m] = batch_minutes(ev, m)

    g1 = os.path.join(ev, "01A-172/campaign1/graded.json")
    (g2,) = glob.glob(
        os.path.join(ev, "01A-174/evidence/campaign2/01A-174-campaign2-graded-*.json")
    )
    v1f, v1a, v2a = verdicts(g1, "final"), verdicts(g1, "auto"), verdicts(g2, "auto")
    vmap = {
        "c1_base": [("final", v1f, "baseline"), ("auto", v1a, "baseline")],
        "c1_mcp": [("final", v1f, "mcp"), ("auto", v1a, "mcp")],
        "c2_mcp": [("auto", v2a, "mcp")],
    }

    qids = sorted({q for m in MODES for q, _ in data[m]})
    rows, perq = [], {}
    for q in qids:
        row = {"question_id": q}
        info = {}
        for m in MODES:
            rs = [data[m][k] for k in sorted(data[m]) if k[0] == q]
            info[m] = rs
            row.setdefault("category", rs[0]["category"])
            row["turns"] = (
                "multi"
                if any(x["multi"] for m2 in info for x in info[m2])
                else "single"
            )
            row[f"{m}_runs"] = len(rs)
            row[f"{m}_run_s_median"] = r1(med([x["run_s"] for x in rs]))
            row[f"{m}_model_s_median"] = r1(med([x["model_s"] for x in rs]))
            row[f"{m}_requests_median"] = med([x["requests"] for x in rs])
            row[f"{m}_prompt_tokens_median"] = round(med([x["prompt"] for x in rs]))
            row[f"{m}_largest_prompt_tokens"] = max(x["max_prompt"] for x in rs)
            row[f"{m}_answer_tokens_median"] = round(med([x["answer"] for x in rs]))
            for kind, vm, mode in vmap[m]:
                n = sum(
                    1
                    for k in sorted(data[m])
                    if k[0] == q and vm.get((mode, q, k[1])) == "pass"
                )
                row[f"{m}_pass_{kind}"] = f"{n}/{len(rs)}"
        rows.append(row)
        perq[q] = info

    # Driver split per question and campaign
    def split(q, m):
        ps = [parts(x, coefs[m]) for x in perq[q][m]]
        return med([p[0] for p in ps]), med([p[1] for p in ps])

    for row in rows:
        q = row["question_id"]
        for m in MODES:
            rq, an = split(q, m)
            row[f"{m}_request_part_s"] = r1(rq)
            row[f"{m}_answer_part_s"] = r1(an)
        d = row["c2_mcp_model_s_median"] - row["c1_mcp_model_s_median"]
        row["c1_to_c2_model_s_change"] = round(d, 1)
        row["c1_to_c2_run_s_change"] = round(
            row["c2_mcp_run_s_median"] - row["c1_mcp_run_s_median"], 1
        )
        d_rq = row["c2_mcp_request_part_s"] - row["c1_mcp_request_part_s"]
        d_an = row["c2_mcp_answer_part_s"] - row["c1_mcp_answer_part_s"]
        row["c1_to_c2_driver"] = driver(d_rq, d_an)

    os.makedirs(out_dir, exist_ok=True)
    fields = list(rows[0].keys())
    with open(
        os.path.join(out_dir, "per_question_runtime.csv"),
        "w",
        newline="",
        encoding="utf-8",
    ) as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    summary = {
        "definitions": __doc__.split("Definitions (per run)")[1]
        .split("Standard")[0]
        .strip()
    }
    tot = {}
    for m in MODES:
        runs = list(data[m].values())
        tot[m] = {
            "label": LABEL[m],
            "questions": len({q for q, _ in data[m]}),
            "runs": len(runs),
            "dropped_error_runs": dropped[m],
            "requests": sum(x["requests"] for x in runs),
            "batch_time_min": round(batch[m], 1),
            "model_time_min": round(sum(x["model_s"] for x in runs) / 60, 1),
            "answer_tokens_total": sum(x["answer"] for x in runs),
            "median_run_s": r1(med([x["run_s"] for x in runs])),
            "median_model_s": r1(med([x["model_s"] for x in runs])),
            "fit_per_request": {k: round(v, 6) for k, v in coefs[m].items()},
            "corr_question_model_s_vs_answer_tokens": round(
                corr(
                    [r[f"{m}_model_s_median"] for r in rows],
                    [r[f"{m}_answer_tokens_median"] for r in rows],
                ),
                2,
            ),
            "corr_question_model_s_vs_requests": round(
                corr(
                    [r[f"{m}_model_s_median"] for r in rows],
                    [r[f"{m}_requests_median"] for r in rows],
                ),
                2,
            ),
        }
        for kind, _, _ in vmap[m]:
            tot[m][f"pass_{kind}"] = sum(
                int(r[f"{m}_pass_{kind}"].split("/")[0]) for r in rows
            )
    summary["totals"] = tot
    summary["reconcile_01A_257"] = {
        "expected": {
            "c1_mcp": {"model": 109.2, "batch": 111.7},
            "c2_mcp": {"model": 108.1, "batch": 111.4},
        },
        "c1_mcp_ok": tot["c1_mcp"]["model_time_min"] == 109.2
        and tot["c1_mcp"]["batch_time_min"] == 111.7,
        "c2_mcp_ok": tot["c2_mcp"]["model_time_min"] == 108.1
        and tot["c2_mcp"]["batch_time_min"] == 111.4,
    }
    summary["all_277_x3_present"] = all(
        tot[m]["questions"] == 277 and tot[m]["runs"] == 831 for m in MODES
    ) and all(r[f"{m}_runs"] == 3 for r in rows for m in MODES)

    def brief(r, m):
        return {
            "question_id": r["question_id"],
            "category": r["category"],
            "turns": r["turns"],
            "model_s_median": r[f"{m}_model_s_median"],
            "run_s_median": r[f"{m}_run_s_median"],
            "requests_median": r[f"{m}_requests_median"],
            "answer_tokens_median": r[f"{m}_answer_tokens_median"],
            "largest_prompt_tokens": r[f"{m}_largest_prompt_tokens"],
            "request_part_s": r[f"{m}_request_part_s"],
            "answer_part_s": r[f"{m}_answer_part_s"],
        }

    slow = {}
    for m in MODES:
        mrq = med([r[f"{m}_request_part_s"] for r in rows])
        man = med([r[f"{m}_answer_part_s"] for r in rows])
        top = sorted(rows, key=lambda r: (-r[f"{m}_run_s_median"], r["question_id"]))[
            :10
        ]
        slow[m] = []
        for r in top:
            b = brief(r, m)
            b["driver_vs_median_question"] = driver(
                r[f"{m}_request_part_s"] - mrq, r[f"{m}_answer_part_s"] - man
            )
            slow[m].append(b)
        allm = sorted(r[f"{m}_run_s_median"] for r in rows)
        k = max(1, len(allm) // 10)
        slow[m + "_top10pct_share"] = round(sum(allm[-k:]) / sum(allm), 3)
    summary["slowest"] = slow

    ch = sorted(
        rows, key=lambda r: (-abs(r["c1_to_c2_run_s_change"]), r["question_id"])
    )
    summary["biggest_changes_c1_to_c2"] = [
        {
            "question_id": r["question_id"],
            "category": r["category"],
            "turns": r["turns"],
            "c1_model_s": r["c1_mcp_model_s_median"],
            "c2_model_s": r["c2_mcp_model_s_median"],
            "c1_run_s": r["c1_mcp_run_s_median"],
            "c2_run_s": r["c2_mcp_run_s_median"],
            "run_change_s": r["c1_to_c2_run_s_change"],
            "model_change_s": r["c1_to_c2_model_s_change"],
            "c1_requests": r["c1_mcp_requests_median"],
            "c2_requests": r["c2_mcp_requests_median"],
            "c1_answer_tokens": r["c1_mcp_answer_tokens_median"],
            "c2_answer_tokens": r["c2_mcp_answer_tokens_median"],
            "driver": r["c1_to_c2_driver"],
        }
        for r in ch[:15]
    ]
    drv = {}
    for r in rows:
        if abs(r["c1_to_c2_model_s_change"]) >= 2.0:
            drv[r["c1_to_c2_driver"]] = drv.get(r["c1_to_c2_driver"], 0) + 1
    summary["changes_ge_2s_by_driver"] = dict(sorted(drv.items()))
    summary["faster_slower_same_c1_to_c2"] = {
        "faster_by_1s_or_more": sum(
            1 for r in rows if r["c1_to_c2_model_s_change"] <= -1
        ),
        "slower_by_1s_or_more": sum(
            1 for r in rows if r["c1_to_c2_model_s_change"] >= 1
        ),
        "within_1s": sum(1 for r in rows if abs(r["c1_to_c2_model_s_change"]) < 1),
    }
    cats = sorted({r["category"] for r in rows})
    summary["by_category_model_s_median"] = {
        c: {
            m: r1(med([r[f"{m}_model_s_median"] for r in rows if r["category"] == c]))
            for m in MODES
        }
        for c in cats
    }
    summary["by_turns_model_s_median"] = {
        t: {
            m: r1(med([r[f"{m}_model_s_median"] for r in rows if r["turns"] == t]))
            for m in MODES
        }
        | {"questions": sum(1 for r in rows if r["turns"] == t)}
        for t in ("single", "multi")
    }

    if compare:
        summary["crosscheck_pr172"] = crosscheck(rows, compare, out_dir)
    theirs_dir = os.path.join(ev, "01A-runtime-analysis")
    if not compare and os.path.exists(os.path.join(theirs_dir, "per_question.csv")):
        summary["crosscheck_pr172"] = crosscheck(
            rows, os.path.join(theirs_dir, "per_question_comparison.csv"), out_dir
        )
        summary["crosscheck_pr172_means"] = crosscheck_means(
            data, theirs_dir, tot, out_dir
        )

    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, sort_keys=False)
        fh.write("\n")
    for m in MODES:
        t = tot[m]
        print(
            f"{t['label']:22} runs {t['runs']} req {t['requests']} batch {t['batch_time_min']} "
            f"model {t['model_time_min']} min"
        )
    print("reconcile 01A-257:", summary["reconcile_01A_257"])
    print("all 277 x 3 present:", summary["all_277_x3_present"])


def crosscheck(rows, path, out_dir):
    """Compare with PR #172's per_question_comparison.csv (model time, medians)."""
    with open(path, encoding="utf-8") as fh:
        theirs = {r["question_id"]: r for r in csv.DictReader(fh)}
    pairs = [
        ("c1_run_time_s_median", "c1_mcp_model_s_median", 0.051),
        ("c2_run_time_s_median", "c2_mcp_model_s_median", 0.051),
        ("c1_requests_median", "c1_mcp_requests_median", 0),
        ("c2_requests_median", "c2_mcp_requests_median", 0),
        ("c1_max_prompt_tokens_median", None, None),
        ("c1_answer_tokens_median", "c1_mcp_answer_tokens_median", 0.5),
        ("c2_answer_tokens_median", "c2_mcp_answer_tokens_median", 0.5),
        ("c1_pass_final", "c1_mcp_pass_final", None),
        ("c1_pass_automatic", "c1_mcp_pass_auto", None),
        ("c2_pass_automatic", "c2_mcp_pass_auto", None),
        ("category", "category", None),
        ("turns", "turns", None),
    ]
    mine = {r["question_id"]: r for r in rows}
    res = {
        "their_rows": len(theirs),
        "my_rows": len(mine),
        "missing_in_theirs": sorted(set(mine) - set(theirs)),
        "extra_in_theirs": sorted(set(theirs) - set(mine)),
        "columns": {},
    }
    diffs = []
    for tk, mk, tol in pairs:
        if mk is None:
            continue
        n_diff = 0
        for q in sorted(set(mine) & set(theirs)):
            a, b = theirs[q][tk], mine[q][mk]
            if tol is None:
                same = str(a) == str(b)
            else:
                same = abs(float(a) - float(b)) <= tol
            if not same:
                n_diff += 1
                diffs.append(
                    {"question_id": q, "their_column": tk, "theirs": a, "mine": b}
                )
        res["columns"][tk] = {
            "compared": len(set(mine) & set(theirs)),
            "differ": n_diff,
        }
    res["differences"] = diffs
    with open(
        os.path.join(out_dir, "crosscheck_pr172.json"), "w", encoding="utf-8"
    ) as fh:
        json.dump(res, fh, indent=2)
        fh.write("\n")
    return {k: v for k, v in res.items() if k != "differences"} | {
        "difference_count": len(diffs)
    }


def crosscheck_means(data, theirs_dir, tot, out_dir):
    """Compare with #172's per_question.csv (means) and per_question_summary.json."""
    with open(os.path.join(theirs_dir, "per_question.csv"), encoding="utf-8") as fh:
        theirs = {r["question_id"]: r for r in csv.DictReader(fh)}
    names = {"c1_base": "c1_baseline", "c1_mcp": "c1_mcp", "c2_mcp": "c2_mcp"}
    cols = [
        ("model_s_mean", "model_s", 0.051),
        ("requests_mean", "requests", 0.0051),
        ("completion_tokens_mean", "answer", 0.51),
        ("runs", None, 0),
    ]
    diffs, counts = [], {}
    for m in MODES:
        for tk, mk, tol in cols:
            col = f"{names[m]}_{tk}"
            n = 0
            for q in sorted(theirs):
                rs = [v for k, v in data[m].items() if k[0] == q]
                mine = len(rs) if mk is None else st.mean(x[mk] for x in rs)
                if abs(float(theirs[q][col]) - mine) > tol:
                    n += 1
                    diffs.append(
                        {
                            "question_id": q,
                            "column": col,
                            "theirs": theirs[q][col],
                            "mine": round(mine, 3),
                        }
                    )
            counts[col] = {"compared": len(theirs), "differ": n}
    summ = load(os.path.join(theirs_dir, "per_question_summary.json"))
    totals = {
        m: {
            "theirs_model_min": summ[names[m]]["model_time_min_total"],
            "mine_model_min": tot[m]["model_time_min"],
            "theirs_runs": summ[names[m]]["runs"],
            "mine_runs": tot[m]["runs"],
        }
        for m in MODES
    }
    cc = summ.get("comparison_checks", {})
    passes = {
        "c1_pass_final_total": [
            cc.get("c1_pass_final_total"),
            tot["c1_mcp"]["pass_final"],
        ],
        "c1_pass_automatic_total": [
            cc.get("c1_pass_automatic_total"),
            tot["c1_mcp"]["pass_auto"],
        ],
        "c2_pass_automatic_total": [
            cc.get("c2_pass_automatic_total"),
            tot["c2_mcp"]["pass_auto"],
        ],
        "c1_baseline_pass_final_total": [
            cc.get("c1_baseline_pass_final_total"),
            tot["c1_base"]["pass_final"],
        ],
    }
    with open(
        os.path.join(theirs_dir, "per_question_comparison.csv"), encoding="utf-8"
    ) as fh:
        header = next(csv.reader(fh))
    absent = [
        c
        for c in ("change_driver", "c1_baseline_run_time_s_median", "run_time_change_s")
        if c not in header
    ]
    mean_rank = {}
    for m in MODES:
        means = {
            q: st.mean(x["model_s"] for k, x in data[m].items() if k[0] == q)
            for q in theirs
        }
        mean_rank[m] = [
            [q, round(v, 1)]
            for q, v in sorted(means.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
        ]
    res = {
        "per_question_csv": counts,
        "differences": diffs,
        "totals": totals,
        "pass_totals_theirs_vs_mine": passes,
        "comparison_csv_columns_absent_on_main": absent,
        "my_slowest_by_mean_model_s": mean_rank,
    }
    with open(
        os.path.join(out_dir, "crosscheck_pr172_means.json"), "w", encoding="utf-8"
    ) as fh:
        json.dump(res, fh, indent=2)
        fh.write("\n")
    return {k: v for k, v in res.items() if k != "differences"} | {
        "difference_count": len(diffs)
    }


if __name__ == "__main__":
    main(sys.argv)
