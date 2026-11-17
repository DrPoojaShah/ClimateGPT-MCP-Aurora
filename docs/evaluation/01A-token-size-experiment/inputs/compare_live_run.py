#!/usr/bin/env python3
"""Compare a live run of the compacted tools with the frozen Campaign 2 values for the same runs.

Usage (repository root, standard library only):
  python3 -I docs/evaluation/01A-token-size-experiment/inputs/compare_live_run.py AFTER-steps.json [more steps files]

Before = frozen Campaign 2 step files (read only). After = the new step files.
Runs are matched on (question_id, repeat). The 87 affected runs are read from profile_requests.csv.
Writes comparison.json and comparison_runs.csv next to the plan and prints the threshold check from PLAN.md.
The model is not deterministic: matched runs share a question and repeat number, not the same sampling,
so differences include run-to-run variation. Verdict changes are listed for a person to read.
"""
import csv, datetime as dt, glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(OUT, "..", "..", ".."))
BEFORE = os.path.join(ROOT, "docs", "evaluation", "01A-174", "evidence", "campaign2", "*-steps.json")
LIMIT, TIME_TOL = 8000, 0.05


def ts(x):
    return dt.datetime.fromisoformat(x)


def metrics(r):
    rounds = r["step_5_tool_selection"]["rounds"]
    return {
        "requests": len(rounds),
        "tool_calls": sum(len(x.get("calls") or []) for x in rounds),
        "prompt_tokens": sum(x["tokens"]["prompt_tokens"] for x in rounds),
        "max_prompt": max(x["tokens"]["prompt_tokens"] for x in rounds),
        "over_limit": sum(x["tokens"]["prompt_tokens"] > LIMIT for x in rounds),
        "seconds": (ts(r["step_10_final_response"]["timestamp"]) - ts(r["step_1_user_query"]["timestamp"])).total_seconds(),
    }


def load(paths):
    out = {}
    for f in paths:
        for r in json.load(open(f))["records"]:
            if r["step_1_user_query"].get("earlier_turns"):
                continue
            out[(r["question_id"], int(r["repeat"]))] = metrics(r)
    return out


def main(after_files):
    want = {(x["question_id"], int(x["run_id"].split("#")[1])) for x in csv.DictReader(open(os.path.join(OUT, "profile_requests.csv")))}
    before, after = load(sorted(glob.glob(BEFORE))), load(after_files)
    missing = sorted(want - set(after))
    keys = sorted(want & set(after))
    if not keys:
        sys.exit("No run of the 87 affected runs found in the files given. Check the step files and the question and repeat numbers.")
    tot = lambda d, k: sum(d[x][k] for x in keys)
    res = {"matched_runs": len(keys), "affected_runs_expected": len(want), "missing_from_after": [f"{a} r{b}" for a, b in missing]}
    for k in ("requests", "tool_calls", "prompt_tokens", "seconds", "over_limit"):
        res[k] = {"before": round(tot(before, k), 1), "after": round(tot(after, k), 1)}
    res["max_prompt"] = {"before": max(before[x]["max_prompt"] for x in keys), "after": max(after[x]["max_prompt"] for x in keys)}
    b, a = res["seconds"]["before"], res["seconds"]["after"]
    res["checks"] = {
        "all_87_runs_present": not missing,
        "run_time_within_5pct": a <= b * (1 + TIME_TOL),
        "tool_calls_not_higher": res["tool_calls"]["after"] <= res["tool_calls"]["before"],
        "prompt_tokens_not_higher": res["prompt_tokens"]["after"] <= res["prompt_tokens"]["before"],
        "zero_requests_above_8000": res["over_limit"]["after"] == 0,
    }
    json.dump(res, open(os.path.join(OUT, "comparison.json"), "w"), indent=2)
    with open(os.path.join(OUT, "comparison_runs.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["question_id", "repeat", "requests_before", "requests_after", "tool_calls_before", "tool_calls_after", "prompt_tokens_before", "prompt_tokens_after", "seconds_before", "seconds_after"])
        for k in keys:
            w.writerow([k[0], k[1], before[k]["requests"], after[k]["requests"], before[k]["tool_calls"], after[k]["tool_calls"], before[k]["prompt_tokens"], after[k]["prompt_tokens"], round(before[k]["seconds"], 1), round(after[k]["seconds"], 1)])
    print(json.dumps(res, indent=2))
    return 0 if all(res["checks"].values()) else 1


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
