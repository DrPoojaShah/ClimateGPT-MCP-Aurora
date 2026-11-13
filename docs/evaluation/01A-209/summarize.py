"""01A-209: per-run and per-case metrics for the cross-model diagnostic.

Reads runner evidence files (ClimateGPT Campaign 1 and the --compare runs) and
writes one row per run: verdicts, tool calls, repeated calls, requests, tokens,
time and cost. Offline; sends nothing.

    python3 docs/evaluation/01A-209/summarize.py --ids B024 B026 \
        --label climategpt=docs/evaluation/01A-171/RUN-mcp-B001-B069.json \
        --label qwen3.6-35b-a3b=docs/evaluation/01A-209/runs/qwen.json \
        --out docs/evaluation/01A-209/metrics
"""

import argparse
import collections
import json
import pathlib
import statistics


def run_metrics(model, result):
    calls = result.get("tool_calls") or []
    keys = [
        (c.get("name"), json.dumps(c.get("arguments"), sort_keys=True)) for c in calls
    ]
    repeated = sum(n - 1 for n in collections.Counter(keys).values() if n > 1)
    requests = result.get("requests") or []
    usage = [r.get("usage") or {} for r in requests]
    costs = [r.get("cost_usd") for r in requests if r.get("cost_usd") is not None]
    final_finish = requests[-1].get("finish_reason") if requests else None
    answer_verdict = (result.get("answer") or {}).get("verdict")
    # A run whose last request stopped at max_tokens is incomplete: it is never
    # counted as a pass here, whatever the automatic grade says. This includes
    # an empty answer (all tokens spent on reasoning, e.g. Qwen B027 r1).
    capped = final_finish == "length"
    return {
        "model": model,
        "id": result.get("id"),
        "repeat": result.get("repeat"),
        "verdict": result.get("verdict"),
        "answer_verdict": answer_verdict,
        "final_finish_reason": final_finish,
        "answer_capped_at_max_tokens": capped,
        "counted_answer_verdict": "incomplete" if capped else answer_verdict,
        "tool_verdict": (result.get("tool") or {}).get("verdict"),
        "error": result.get("error") or result.get("stop_reason"),
        "tool_calls": len(calls),
        "tools": [c.get("name") for c in calls],
        "repeated_identical_calls": repeated,
        "requests": len(requests),
        "providers": sorted({r.get("provider") for r in requests if r.get("provider")}),
        "prompt_tokens": sum(u.get("prompt_tokens") or 0 for u in usage),
        "max_prompt_tokens": max(
            (u.get("prompt_tokens") or 0 for u in usage), default=0
        ),
        "completion_tokens": sum(u.get("completion_tokens") or 0 for u in usage),
        "seconds": result.get("latency_seconds"),
        "cost_usd": round(sum(costs), 6) if costs else None,
        "final_response": result.get("final_response"),
    }


def load(label_paths, ids):
    rows = []
    for spec in label_paths:
        model, _, paths = spec.partition("=")
        for path in paths.split(","):
            data = json.loads(pathlib.Path(path).read_text())
            for result in data.get("results", []):
                if result.get("id") in ids:
                    row = run_metrics(model, result)
                    row["source"] = path
                    rows.append(row)
    return rows


def per_case(rows):
    groups = collections.defaultdict(list)
    for row in rows:
        groups[(row["id"], row["model"])].append(row)
    out = []
    for (qid, model), runs in sorted(groups.items()):
        costs = [r["cost_usd"] for r in runs if r["cost_usd"] is not None]
        out.append(
            {
                "id": qid,
                "model": model,
                "runs": len(runs),
                "answer_pass_automatic": sum(
                    r["answer_verdict"] == "pass" for r in runs
                ),
                "answers_capped": sum(r["answer_capped_at_max_tokens"] for r in runs),
                "answer_pass_counted": sum(
                    r["counted_answer_verdict"] == "pass" for r in runs
                ),
                "tool_pass": sum(r["tool_verdict"] == "pass" for r in runs),
                "median_tool_calls": statistics.median(r["tool_calls"] for r in runs),
                "repeated_identical_calls": sum(
                    r["repeated_identical_calls"] for r in runs
                ),
                "median_prompt_tokens": statistics.median(
                    r["prompt_tokens"] for r in runs
                ),
                "median_completion_tokens": statistics.median(
                    r["completion_tokens"] for r in runs
                ),
                "median_seconds": statistics.median(r["seconds"] or 0 for r in runs),
                "cost_usd": round(sum(costs), 6) if costs else None,
            }
        )
    return out


def cost(value):
    return "—" if value is None else f"{value:.4f}"


def markdown(cases):
    head = (
        "| Case | Model | Runs | Answer pass (counted) | Capped at 2,048 "
        "(incomplete, not counted) | Automatic answer pass | Tool pass "
        "| Median tool calls "
        "| Repeated identical calls | Median prompt tokens "
        "| Median completion tokens | Median s | Cost (USD) |\n"
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n"
    )
    lines = [
        f"| {c['id']} | {c['model']} | {c['runs']} | {c['answer_pass_counted']} "
        f"| {c['answers_capped']} | {c['answer_pass_automatic']} "
        f"| {c['tool_pass']} | {c['median_tool_calls']} "
        f"| {c['repeated_identical_calls']} | {c['median_prompt_tokens']} "
        f"| {c['median_completion_tokens']} | {c['median_seconds']:.1f} "
        f"| {cost(c['cost_usd'])} |"
        for c in cases
    ]
    return head + "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ids", nargs="+", required=True)
    parser.add_argument("--label", action="append", required=True)
    parser.add_argument("--out", required=True, help="output path stem")
    args = parser.parse_args(argv)
    rows = load(args.label, set(args.ids))
    cases = per_case(rows)
    stem = pathlib.Path(args.out)
    stem.with_suffix(".json").write_text(
        json.dumps({"runs": rows, "cases": cases}, indent=2) + "\n"
    )
    stem.with_suffix(".md").write_text(markdown(cases))
    print(markdown(cases))


if __name__ == "__main__":
    main()
