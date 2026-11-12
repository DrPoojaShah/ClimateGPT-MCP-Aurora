"""01A-171: token and time summary of Campaign 1, offline (no requests sent).

Reads the RUN-*.json result files in docs/evaluation/01A-171/ and the before-sample
request table docs/evaluation/01A-215/before-sample/requests.csv, and writes
token-time-summary.json and token-time-summary.md next to the evidence.

Usage: python3 scripts/evaluation/campaign1_token_time_summary.py [evidence_dir]
"""
from __future__ import annotations

import csv
import glob
import json
import math
import os
import statistics
import sys
from collections import defaultdict
from datetime import datetime

D = sys.argv[1] if len(sys.argv) > 1 else "docs/evaluation/01A-171"
BEFORE = "docs/evaluation/01A-215/before-sample/requests.csv"
LIMIT = 65536


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * p / 100
    f, c = math.floor(k), math.ceil(k)
    return round(xs[f] + (xs[c] - xs[f]) * (k - f), 3)


def stats(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return {"n": 0}
    return {"n": len(xs), "median": pct(xs, 50), "p95": pct(xs, 95), "max": max(xs),
            "mean": round(statistics.fmean(xs), 3)}


def load_runs():
    runs = []
    for f in sorted(glob.glob(os.path.join(D, "RUN-*.json"))):
        if f.endswith("-steps.json"):
            continue
        d = json.load(open(f))
        mode = d["config"]["mode"] if "mode" in d.get("config", {}) else ("mcp" if "-mcp-" in f else "baseline")
        for r in d["results"]:
            runs.append((os.path.basename(f), mode, r))
    return runs


def main():
    runs = load_runs()
    by_mode = defaultdict(lambda: defaultdict(list))
    errors, over_limit = [], []
    per_q_tools = defaultdict(list)
    per_file = defaultdict(lambda: defaultdict(list))
    first_req = defaultdict(dict)
    model_time = defaultdict(dict)
    for fname, mode, r in runs:
        m = by_mode[mode]
        if r.get("verdict") == "error" or not r.get("requests"):
            errors.append({"file": fname, "mode": mode, "question": r["id"], "repeat": r["repeat"],
                           "error": r.get("error")})
            continue
        reqs = [q for q in r["requests"] if q.get("outcome") == "success"]
        for q in r["requests"]:
            u = q.get("usage") or {}
            pt, ct = u.get("prompt_tokens"), u.get("completion_tokens")
            m["prompt_tokens"].append(pt)
            m["completion_tokens"].append(ct)
            m["request_bytes"].append(q.get("request_bytes"))
            m["request_seconds"].append(q.get("latency_seconds"))
            if pt is not None and (pt + (ct or 0)) > LIMIT:
                over_limit.append({"mode": mode, "question": r["id"], "repeat": r["repeat"], "tokens": pt + (ct or 0)})
            if q.get("outcome") != "success":
                errors.append({"file": fname, "mode": mode, "question": r["id"], "repeat": r["repeat"],
                               "error": q.get("outcome"), "http_status": q.get("http_status")})
        mt = sum(q.get("latency_seconds") or 0 for q in r["requests"])
        run_s = round((datetime.fromisoformat(r["finished_at"]) - datetime.fromisoformat(r["started_at"])).total_seconds(), 3)
        m["requests_per_run"].append(len(r["requests"]))
        m["run_seconds"].append(run_s)
        m["model_seconds_per_run"].append(round(mt, 3))
        m["tool_and_overhead_seconds_per_run"].append(round(max(run_s - mt, 0), 3))
        pf = per_file[(fname, mode)]
        pf["run"].append(run_s); pf["model"].append(mt); pf["tool"].append(max(run_s - mt, 0))
        m["tool_calls_per_run"].append(len(r.get("tool_calls") or []))
        per_q_tools[(mode, r["id"])].append(len(r.get("tool_calls") or []))
        if str(r["repeat"]) == "1" and "resume2" not in fname and reqs:
            first_req[mode][r["id"]] = (reqs[0].get("usage") or {}).get("prompt_tokens")
            model_time[mode][r["id"]] = mt

    summary = {}
    for mode, m in sorted(by_mode.items()):
        summary[mode] = {k: stats(v) for k, v in m.items()}
        summary[mode]["tool_calls_per_question_mean_over_repeats"] = stats(
            [statistics.fmean(v) for (mo, _), v in per_q_tools.items() if mo == mode])
        summary[mode]["prompt_tokens_over_5000_share"] = round(
            sum(1 for x in m["prompt_tokens"] if x and x > 5000) / max(len(m["prompt_tokens"]), 1), 3)
        summary[mode]["prompt_tokens_over_10000_share"] = round(
            sum(1 for x in m["prompt_tokens"] if x and x > 10000) / max(len(m["prompt_tokens"]), 1), 3)
        summary[mode]["pause_seconds"] = 0

    # Before sample (01A-223 run, profiled in 01A-215), repeat 1 only, same question ids.
    comparison = {}
    if os.path.exists(BEFORE):
        bt = defaultdict(lambda: defaultdict(list))
        for row in csv.DictReader(open(BEFORE)):
            if row["repeat"] != "1":
                continue
            bt[row["mode"]][row["question_id"]].append(row)
        for mode in ("baseline", "mcp"):
            ids = sorted(set(bt[mode]) & set(first_req.get(mode, {})))
            b_first = [int(sorted(bt[mode][i], key=lambda x: int(x["request"]))[0]["prompt_tokens"]) for i in ids]
            b_all = [int(x["prompt_tokens"]) for i in ids for x in bt[mode][i]]
            b_reqs = [len(bt[mode][i]) for i in ids]
            b_time = [sum(float(x["latency_s"]) for x in bt[mode][i]) for i in ids]
            a_first = [first_req[mode][i] for i in ids]
            a_all, a_reqs = [], []
            for fname, mo, r in runs:
                if mo == mode and r["id"] in ids and str(r["repeat"]) == "1" and "resume2" not in fname and r.get("requests") and r.get("verdict") != "error":
                    a_all += [(q.get("usage") or {}).get("prompt_tokens") for q in r["requests"]]
                    a_reqs.append(len(r["requests"]))
            comparison[mode] = {
                "questions": len(ids),
                "first_request_prompt_tokens": {"before": stats(b_first), "campaign1": stats(a_first)},
                "all_requests_prompt_tokens": {"before": stats(b_all), "campaign1": stats(a_all)},
                "requests_per_run": {"before": stats(b_reqs), "campaign1": stats(a_reqs)},
                "model_seconds_per_run": {"before": stats(b_time), "campaign1": stats([model_time[mode][i] for i in ids])},
            }

    out = {"source": "01A-171 Campaign 1 evidence, commit bc10701", "context_limit_tokens": LIMIT,
           "errors": errors, "requests_over_context_limit": over_limit, "per_mode": summary,
           "before_sample_comparison": comparison,
           "per_batch": {f"{f}": {"mode": mo, "runs": len(v["run"]), "run_seconds": stats(v["run"]), "model_seconds_mean": round(statistics.fmean(v["model"]), 3), "tool_and_overhead_seconds_mean": round(statistics.fmean(v["tool"]), 3), "pause_seconds": 0} for (f, mo), v in sorted(per_file.items())}}
    json.dump(out, open(os.path.join(D, "token-time-summary.json"), "w"), indent=2)

    L = ["# Campaign 1 token and time summary", "",
         "Generated offline by `scripts/evaluation/campaign1_token_time_summary.py` from the result files in this folder "
         "(commit `bc10701`). Error rows are excluded from the distributions and listed separately. "
         "Time per run is wall time from `started_at` to `finished_at`; model time is the sum of request latencies; tool and overhead "
         "time is the difference. Pause time is 0 (`--no-pause`). Request counts here are requests **with a response**: the B022 attempt that failed with a connection error is excluded, so MCP shows 1,776 (2,652 in total), while RUN-LOG.md counts requests **sent** (MCP 1,777, 2,653 in total).", "",
         "## Per mode", "",
         "| Measure | Baseline median | Baseline p95 | Baseline max | MCP median | MCP p95 | MCP max |",
         "|---|---|---|---|---|---|---|"]
    rows = [("Prompt tokens per request", "prompt_tokens"), ("Completion tokens per request", "completion_tokens"),
            ("Request size (bytes)", "request_bytes"), ("Requests per run", "requests_per_run"),
            ("Time per run (s)", "run_seconds"), ("Model time per run (s)", "model_seconds_per_run"),
            ("Tool and overhead time per run (s)", "tool_and_overhead_seconds_per_run"),
            ("Tool calls per run", "tool_calls_per_run"),
            ("Tool calls per question (mean of 3 repeats)", "tool_calls_per_question_mean_over_repeats")]
    for label, k in rows:
        b, mc = summary.get("baseline", {}).get(k, {}), summary.get("mcp", {}).get(k, {})
        L.append(f"| {label} | {b.get('median','–')} | {b.get('p95','–')} | {b.get('max','–')} | "
                 f"{mc.get('median','–')} | {mc.get('p95','–')} | {mc.get('max','–')} |")
    L += ["", "| Mode | Requests with a response | Share over 5,000 prompt tokens | Share over 10,000 | Requests over 65,536 tokens |",
          "|---|---|---|---|---|"]
    for mode in ("baseline", "mcp"):
        s = summary.get(mode, {})
        L.append(f"| {mode} | {s['prompt_tokens']['n']} | {s['prompt_tokens_over_5000_share']:.1%} | "
                 f"{s['prompt_tokens_over_10000_share']:.1%} | {sum(1 for o in over_limit if o['mode']==mode)} |")
    L += ["", "## Time per run by batch", "", "| Batch file | Mode | Runs | Median time per run (s) | p95 (s) | Mean model time (s) | Mean tool and overhead time (s) | Pause (s) |", "|---|---|---|---|---|---|---|---|"]
    for f, b in out["per_batch"].items():
        L.append(f"| `{f}` | {b['mode']} | {b['runs']} | {b['run_seconds']['median']} | {b['run_seconds']['p95']} | {b['model_seconds_mean']} | {b['tool_and_overhead_seconds_mean']} | 0 |")
    L += ["", "## Errors", "", "| Mode | File | Question | Repeat | Error |", "|---|---|---|---|---|"]
    L += [f"| {e['mode']} | `{e['file']}` | {e['question']} | {e['repeat']} | {e['error']} |" for e in errors] or ["| – | – | – | – | none |"]
    L += ["", "## Compared with the before sample (same question ids, repeat 1)", "",
          "Before = the 01A-223 run on the first freeze (`7d2da23`), as profiled in "
          "`docs/evaluation/01A-215/before-sample/requests.csv`. Campaign 1 = repeat 1 of the same ids.", "",
          "| Mode | Questions | Measure | Before median | Before p95 | Campaign 1 median | Campaign 1 p95 |",
          "|---|---|---|---|---|---|---|"]
    for mode, c in comparison.items():
        for k, label in (("first_request_prompt_tokens", "Prompt tokens, first request"),
                         ("all_requests_prompt_tokens", "Prompt tokens, all requests"),
                         ("requests_per_run", "Requests per run"),
                         ("model_seconds_per_run", "Model time per run (s)")):
            L.append(f"| {mode} | {c['questions']} | {label} | {c[k]['before'].get('median')} | {c[k]['before'].get('p95')} | "
                     f"{c[k]['campaign1'].get('median')} | {c[k]['campaign1'].get('p95')} |")
    open(os.path.join(D, "token-time-summary.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
