#!/usr/bin/env python3
"""Where does the run time go? Campaign 1 vs Campaign 2 (MCP mode).

Reads only the stored evidence (no model calls):
  Campaign 1: docs/evaluation/01A-171/RUN-mcp-*.json and RUN-mcp-*-steps.json
  Campaign 2: docs/evaluation/01A-174/evidence/campaign2/*batch*.json and *batch*-steps.json
Writes docs/evaluation/01A-runtime-analysis/summary.json (and prints a table).

Definitions
  batch time   = sum over batch files of (config.finished_at - config.started_at)
  model time   = sum of latency_seconds over every model request (step_5 rounds)
  other time   = batch time - model time (tool calls, runner overhead; pauses were 0)
  Error runs (step_10_final_response.error set) are excluded, as in the campaign summaries.
Standard library only (Python 3.10+).
"""
import glob, json, os, statistics as st, sys
from datetime import datetime

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
EV = os.path.join(ROOT, "docs/evaluation")
OUT = os.path.join(EV, "01A-runtime-analysis/summary.json")

def fit2(y, x1, x2):
    """Least squares y = a + b1*x1 + b2*x2 by the normal equations (no numpy)."""
    n = len(y)
    cols = [[1.0] * n, x1, x2]
    A = [[sum(ci * cj for ci, cj in zip(cols[i], cols[j])) for j in range(3)] for i in range(3)]
    b = [sum(ci * yi for ci, yi in zip(cols[i], y)) for i in range(3)]
    for i in range(3):                      # Gaussian elimination
        piv = A[i][i]
        for j in range(i, 3): A[i][j] /= piv
        b[i] /= piv
        for k in range(3):
            if k != i:
                f = A[k][i]
                for j in range(i, 3): A[k][j] -= f * A[i][j]
                b[k] -= f * b[i]
    return b  # [a, b1, b2]

def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

def batches(result_glob, steps_glob):
    steps = sorted(glob.glob(os.path.join(EV, steps_glob)))
    res = sorted(f for f in glob.glob(os.path.join(EV, result_glob))
                 if not f.endswith("-steps.json") and "regrade" not in f and "graded" not in f)
    return res, steps

def analyse(name, result_glob, steps_glob):
    res, steps = batches(result_glob, steps_glob)
    batch_s = 0.0
    for f in res:
        c = json.load(open(f))["config"]
        batch_s += (ts(c["finished_at"]) - ts(c["started_at"])).total_seconds()
    lat, prm, cmp_ = [], [], []
    runs = 0
    reqs_per_run = []
    for f in steps:
        for r in json.load(open(f))["records"]:
            if r.get("mode") != "mcp":
                continue
            if (r.get("step_10_final_response") or {}).get("error"):
                continue
            rounds = (r.get("step_5_tool_selection") or {}).get("rounds") or []
            n = 0
            for rd in rounds:
                t = rd.get("tokens") or {}
                if rd.get("latency_seconds") is None or not t.get("prompt_tokens"):
                    continue
                lat.append(rd["latency_seconds"]); prm.append(t["prompt_tokens"]); cmp_.append(t.get("completion_tokens", 0)); n += 1
            runs += 1; reqs_per_run.append(n)
    model_s = sum(lat)
    return {
        "campaign": name, "batch_files": len(res), "runs": runs, "requests": len(lat),
        "batch_time_min": round(batch_s / 60, 1),
        "model_time_min": round(model_s / 60, 1),
        "model_share_of_batch_pct": round(100 * model_s / batch_s, 1),
        "other_time_min": round((batch_s - model_s) / 60, 1),
        "pause_seconds_between_requests": max(json.load(open(f))["config"].get("pause_seconds") or 0 for f in res),
        "requests_per_run_mean": round(st.mean(reqs_per_run), 2),
        "median_latency_s": round(st.median(lat), 2),
        "median_prompt_tokens": int(st.median(prm)),
        "median_completion_tokens": int(st.median(cmp_)),
        "total_completion_tokens": sum(cmp_),
        "corr_latency_vs_prompt": round(st.correlation(lat, prm), 2),
        "corr_latency_vs_completion": round(st.correlation(lat, cmp_), 2),
        "simple_slope_s_per_100_completion_tokens": round(100 * st.linear_regression(cmp_, lat).slope, 2),
        "simple_slope_s_per_1000_prompt_tokens": round(1000 * st.linear_regression(prm, lat).slope, 2),
        "joint_fit_s_per_1000_prompt_tokens": round(1000 * fit2(lat, prm, cmp_)[1], 2),
        "joint_fit_s_per_100_completion_tokens": round(100 * fit2(lat, prm, cmp_)[2], 2),
    }

out = {
    "campaign1": analyse("Campaign 1", "01A-171/RUN-mcp-*.json", "01A-171/RUN-mcp-*-steps.json"),
    "campaign2": analyse("Campaign 2", "01A-174/evidence/campaign2/*batch*.json", "01A-174/evidence/campaign2/*batch*-steps.json"),
}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w") as _fh:
    json.dump(out, _fh, indent=2)
    _fh.write("\n")
for k, v in out.items():
    print(k, json.dumps(v))
