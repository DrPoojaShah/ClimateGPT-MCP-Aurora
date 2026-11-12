"""Compare the live check of the conversation memory with Campaign 1 (01A-221).

Reads runner evidence files (scripts/integration/climategpt_mcp_nl.py --out):
the Campaign 1 MCP files and the live-check file, which ran the same multi-turn
questions with --conversation-memory ledger. Both are graded again offline with
the grader of this commit, so the two sides use the same rules. For every
multi-turn question it reports the answer, tool and overall passes, the
endpoint errors, the largest prompt, and the requests and tool calls per run.

It sends no request. The automatic verdicts are the first pass only; the human
review of the answers is done by the verifiers.

  python3 -m scripts.evaluation.memory_live_check \\
    --campaign1 C1/RUN-mcp-B001-B069.json C1/RUN-mcp-B001-B069-resume1.json ... \\
    --live docs/evaluation/01A-221/live-check/01A-221-live-mcp.json \\
    --out docs/evaluation/01A-221/live-check
"""

import argparse
import csv
import json
import os
import statistics

from scripts.integration import climategpt_mcp_nl as runner


def load(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def graded_runs(evidence):
    """One dict per stored run, graded with the current grader."""
    verdicts = {
        (r["id"], r["repeat"]): r for r in runner.regrade(evidence, "mcp")["results"]
    }
    runs = []
    for stored in evidence["results"]:
        key = (stored["id"], stored.get("repeat", 1))
        graded = verdicts[key]
        requests = stored.get("requests", [])
        prompts = [
            (r.get("usage") or {}).get("prompt_tokens")
            for r in requests
            if (r.get("usage") or {}).get("prompt_tokens") is not None
        ]
        memory = [
            r["conversation_memory"] for r in requests if "conversation_memory" in r
        ]
        error = stored.get("error")
        runs.append(
            {
                "id": key[0],
                "repeat": key[1],
                "turns": len(stored.get("history") or []) + 1,
                "error": error,
                "answer": None if error else graded["answer"]["verdict"],
                "tool": None if error else graded["tool"]["verdict"],
                "overall": None if error else graded["verdict"],
                "reasons": list(graded["answer"].get("reasons") or [])
                + list(graded["tool"].get("reasons") or []),
                "failure": stored.get("failure"),
                "stop_reason": stored.get("stop_reason"),
                "requests": len(requests),
                "tool_calls": len(stored.get("tool_calls", [])),
                "max_prompt_tokens": max(prompts) if prompts else None,
                "sum_prompt_tokens": sum(prompts) if prompts else None,
                "memory_on": bool(memory),
                "ledger_facts": max(
                    (m.get("ledger_facts", 0) for m in memory), default=0
                ),
                "results_not_resent": max(
                    (m.get("earlier_tool_results_not_resent", 0) for m in memory),
                    default=0,
                ),
            }
        )
    return runs


def one_run_per_repeat(runs):
    """A resumed batch can hold a run twice: keep the one without an error."""
    kept = {}
    for run in runs:
        key = (run["id"], run["repeat"])
        if key not in kept or (kept[key]["error"] and not run["error"]):
            kept[key] = run
    return [kept[key] for key in sorted(kept)]


def _passes(runs, field):
    return sum(r[field] == "pass" for r in runs)


def _median(values):
    values = [v for v in values if v is not None]
    return statistics.median(values) if values else None


def _top(values):
    values = [v for v in values if v is not None]
    return max(values) if values else None


def side(runs):
    scored = [r for r in runs if not r["error"]]
    return {
        "runs": len(runs),
        "errors": len(runs) - len(scored),
        "answer_pass": _passes(scored, "answer"),
        "tool_pass": _passes(scored, "tool"),
        "overall_pass": _passes(scored, "overall"),
        "max_prompt_tokens": _top(r["max_prompt_tokens"] for r in runs),
        "sum_prompt_tokens": sum(r["sum_prompt_tokens"] or 0 for r in runs),
        "median_requests": _median(r["requests"] for r in runs),
        "median_tool_calls": _median(r["tool_calls"] for r in runs),
    }


def compare(campaign_runs, live_runs):
    """Rows per question, for the questions that the live check ran."""
    rows = []
    for question in sorted({r["id"] for r in live_runs}):
        before = [r for r in campaign_runs if r["id"] == question]
        after = [r for r in live_runs if r["id"] == question]
        a, b = side(before), side(after)
        scored_before = a["runs"] - a["errors"]
        scored_after = b["runs"] - b["errors"]
        change = "same"
        if not before:
            change = "not in Campaign 1"
        elif not scored_after:
            change = "no scored live run"
        elif scored_before and b["overall_pass"] / scored_after < (
            a["overall_pass"] / scored_before
        ):
            change = "lower"
        elif scored_before and b["overall_pass"] / scored_after > (
            a["overall_pass"] / scored_before
        ):
            change = "higher"
        rows.append(
            {
                "question_id": question,
                "user_turns": after[0]["turns"],
                **{"campaign1_" + k: v for k, v in a.items()},
                **{"live_" + k: v for k, v in b.items()},
                "overall_change": change,
                "live_ledger_facts": _top(r["ledger_facts"] for r in after),
                "live_results_not_resent": _top(r["results_not_resent"] for r in after),
            }
        )
    return rows


def _num(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return format(value, ",") if isinstance(value, int) else str(value)


def _of(passed, runs, errors):
    return "%d of %d" % (passed, runs - errors)


def total(rows, prefix):
    keys = ("runs", "errors", "answer_pass", "tool_pass", "overall_pass")
    return {k: sum(r[prefix + k] for r in rows) for k in keys}


def result_section(rows, campaign, live, live_runs):
    """The result block for the README of the task (generated, not typed)."""
    a, b = total(rows, "campaign1_"), total(rows, "live_")
    memory_runs = sum(r["memory_on"] for r in live_runs)
    lines = [
        "Live check: %d runs of %d multi-turn questions with the memory on (%s), "
        "compared with the %d Campaign 1 MCP runs of the same questions. Both sides "
        "were graded again offline with the same grader (`%s`). Automatic verdicts "
        "only; the answers are reviewed by the verifiers.\n"
        % (
            b["runs"],
            len(rows),
            "; ".join(live),
            a["runs"],
            runner.GRADER_VERSION,
        ),
        "| | Campaign 1 (memory off) | Live check (memory on) |",
        "|---|---|---|",
        "| Runs | %d | %d |" % (a["runs"], b["runs"]),
        "| Endpoint errors | %d | %d |" % (a["errors"], b["errors"]),
        "| Answer pass | %s | %s |"
        % (
            _of(a["answer_pass"], a["runs"], a["errors"]),
            _of(b["answer_pass"], b["runs"], b["errors"]),
        ),
        "| Tool pass | %s | %s |"
        % (
            _of(a["tool_pass"], a["runs"], a["errors"]),
            _of(b["tool_pass"], b["runs"], b["errors"]),
        ),
        "| Overall pass | %s | %s |"
        % (
            _of(a["overall_pass"], a["runs"], a["errors"]),
            _of(b["overall_pass"], b["runs"], b["errors"]),
        ),
        "| Largest request (prompt tokens) | %s | %s |"
        % (
            _num(_top(r["campaign1_max_prompt_tokens"] for r in rows)),
            _num(_top(r["live_max_prompt_tokens"] for r in rows)),
        ),
        "| All prompt tokens | %s | %s |"
        % (
            _num(sum(r["campaign1_sum_prompt_tokens"] for r in rows)),
            _num(sum(r["live_sum_prompt_tokens"] for r in rows)),
        ),
        "",
    ]
    lower = [r["question_id"] for r in rows if r["overall_change"] == "lower"]
    higher = [r["question_id"] for r in rows if r["overall_change"] == "higher"]
    lines.append(
        "Questions with a lower overall pass rate than in Campaign 1: %s. With a "
        "higher one: %s. Runs that carried the memory evidence: %d of %d."
        % (
            ", ".join(lower) or "none",
            ", ".join(higher) or "none",
            memory_runs,
            len(live_runs),
        )
    )
    return lines


def report(rows, campaign_runs, live_runs, campaign, live):
    lines = [
        "# 01A-221 live check of the multi-turn questions, compared with Campaign 1\n"
    ]
    lines += result_section(rows, campaign, live, live_runs)
    lines += [
        "",
        "Campaign 1 files: %s.\n" % ", ".join("`%s`" % name for name in campaign),
        "## Per question\n",
        "Passes are out of the runs without an endpoint error.\n",
        "| Question | Turns | C1 answer | Live answer | C1 tool | Live tool | "
        "C1 overall | Live overall | Change | C1 largest prompt | Live largest prompt | "
        "C1 requests per run | Live requests per run | C1 tool calls per run | "
        "Live tool calls per run |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:

        def cell(prefix, field):
            return _of(r[prefix + field], r[prefix + "runs"], r[prefix + "errors"])

        lines.append(
            "| %s | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |"
            % (
                r["question_id"],
                r["user_turns"],
                cell("campaign1_", "answer_pass"),
                cell("live_", "answer_pass"),
                cell("campaign1_", "tool_pass"),
                cell("live_", "tool_pass"),
                cell("campaign1_", "overall_pass"),
                cell("live_", "overall_pass"),
                r["overall_change"],
                _num(r["campaign1_max_prompt_tokens"]),
                _num(r["live_max_prompt_tokens"]),
                _num(r["campaign1_median_requests"]),
                _num(r["live_median_requests"]),
                _num(r["campaign1_median_tool_calls"]),
                _num(r["live_median_tool_calls"]),
            )
        )
    lines += ["", "## Live runs that did not pass, or ended with an error\n"]
    failed = [r for r in live_runs if r["error"] or r["overall"] != "pass"]
    if not failed:
        lines.append("None.")
    for r in failed:
        why = r["error"] or "; ".join(r["reasons"]) or r["failure"] or "no reason given"
        lines.append(
            "* %s repeat %d: answer %s, tool %s. %s%s"
            % (
                r["id"],
                r["repeat"],
                r["answer"] or "not scored",
                r["tool"] or "not scored",
                why,
                " (stop: %s)" % r["stop_reason"] if r["stop_reason"] else "",
            )
        )
    lines += ["", "## Campaign 1 runs of the same questions that did not pass\n"]
    wanted = {r["question_id"] for r in rows}
    failed = [
        r
        for r in campaign_runs
        if r["id"] in wanted and (r["error"] or r["overall"] != "pass")
    ]
    if not failed:
        lines.append("None.")
    for r in failed:
        why = r["error"] or "; ".join(r["reasons"]) or r["failure"] or "no reason given"
        lines.append(
            "* %s repeat %d: answer %s, tool %s. %s"
            % (
                r["id"],
                r["repeat"],
                r["answer"] or "not scored",
                r["tool"] or "not scored",
                why,
            )
        )
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--campaign1", nargs="+", required=True)
    parser.add_argument("--live", nargs="+", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    live_runs = []
    for path in args.live:
        live_runs += graded_runs(load(path))
    live_runs = one_run_per_repeat(live_runs)
    wanted = {r["id"] for r in live_runs}
    campaign_runs = []
    for path in args.campaign1:
        evidence = load(path)
        evidence["results"] = [r for r in evidence["results"] if r["id"] in wanted]
        campaign_runs += graded_runs(evidence)
    campaign_runs = one_run_per_repeat(campaign_runs)
    rows = compare(campaign_runs, live_runs)
    names = [os.path.basename(p) for p in args.campaign1]
    live_names = ["`%s`" % os.path.basename(p) for p in args.live]
    os.makedirs(args.out, exist_ok=True)
    with open(
        os.path.join(args.out, "comparison-with-campaign-1.csv"),
        "w",
        newline="",
        encoding="utf-8",
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    with open(
        os.path.join(args.out, "comparison-with-campaign-1.md"), "w", encoding="utf-8"
    ) as handle:
        handle.write(
            "\n".join(report(rows, campaign_runs, live_runs, names, live_names)) + "\n"
        )
    with open(
        os.path.join(args.out, "live-check-result-section.md"), "w", encoding="utf-8"
    ) as handle:
        handle.write(
            "\n".join(result_section(rows, names, live_names, live_runs)) + "\n"
        )
    a, b = total(rows, "campaign1_"), total(rows, "live_")
    print(
        "questions %d; Campaign 1 overall pass %s, errors %d; live overall pass %s, "
        "errors %d; lower than Campaign 1: %s"
        % (
            len(rows),
            _of(a["overall_pass"], a["runs"], a["errors"]),
            a["errors"],
            _of(b["overall_pass"], b["runs"], b["errors"]),
            b["errors"],
            ", ".join(r["question_id"] for r in rows if r["overall_change"] == "lower")
            or "none",
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
