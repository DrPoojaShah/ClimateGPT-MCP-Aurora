"""01A-231 (01A-217 follow-up): model requests, user turns and repeated tool calls in Campaign 1.

Reads the Campaign 1 step files (01A-210 format, `records`) and counts, per
mode, the runs and distinct questions with more than 3, 5 and 8 model
requests and more than 5 user turns, lists the longest runs with their
tool-call pattern and stop reason, and flags identical repeated calls.

A model request is one entry in `step_5_tool_selection.rounds` (all user
turns of the case). User turns are `len(step_1_user_query.earlier_turns) + 1`.

Repeat numbers: files whose name matches an `--repeat-offset` pattern have
that offset added (Campaign 1 resume2 stored repeats 2 and 3 as 1 and 2).
A (mode, question, repeat) seen twice keeps the run without an error; the
error row is reported separately. Error rows are not counted as runs.

Sends no requests. Usage:

    python -m scripts.evaluation.campaign1_step_analysis STEPS.json ... \
        --json out.json --markdown out.md
"""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from scripts.evaluation.round_limit_analysis import THRESHOLDS, TURN_THRESHOLD
from scripts.evaluation.round_limit_analysis import short as _short

DEFAULT_OFFSETS = ("resume2:1",)
LONGEST = 5
EXTRA_SHORT = {
    "get_nasa_power_seasonal_cycle_at_location": "seasonal",
    "compare_nasa_power_periods_at_location": "periods",
}


def short(name):
    return EXTRA_SHORT.get(name, _short(name))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def repeat_offset(path, offsets):
    name = Path(path).name
    for item in offsets:
        pattern, _, value = item.rpartition(":")
        if pattern and pattern in name:
            return int(value)
    return 0


def _call_key(call):
    return call.get("tool"), json.dumps(call.get("arguments"), sort_keys=True)


def profile(record, source, offset=0):
    """Counts for one step record."""
    step5 = record.get("step_5_tool_selection") or {}
    step10 = record.get("step_10_final_response") or {}
    rounds = step5.get("rounds") or []
    calls = [c for r in rounds for c in (r.get("calls") or [])]
    keys = Counter(_call_key(c) for c in calls)
    repeated = sorted(
        ([short(k[0]), json.loads(k[1]), n] for k, n in keys.items() if n > 1),
        key=lambda x: -x[2],
    )
    pattern = [
        "+".join(short(c.get("tool")) for c in r.get("calls") or []) or "answer"
        for r in rounds
    ]
    error = step10.get("error")
    failure = step5.get("selection_failure")
    if error:
        stop = "error:%s" % error
    elif failure:
        stop = failure
    else:
        stop = step10.get("finish_reason")
    return {
        "source": source,
        "mode": record.get("mode"),
        "question": record["question_id"],
        "repeat": int(record["repeat"]) + offset,
        "stored_repeat": record["repeat"],
        "category": record.get("category"),
        "user_turns": len(
            (record.get("step_1_user_query") or {}).get("earlier_turns") or []
        )
        + 1,
        "model_requests": len(rounds),
        "timeout_retries": sum(bool(r.get("timeout_retry")) for r in rounds),
        "tool_calls": len(calls),
        "max_calls_in_one_response": max(
            (len(r.get("calls") or []) for r in rounds), default=0
        ),
        "identical_repeats": sum(n - 1 for n in keys.values() if n > 1),
        "repeated_calls": repeated,
        "stop_reason": stop,
        "is_error": bool(error) or not rounds,
        "verdict": (record.get("automatic_grade") or {}).get("overall_verdict"),
        "pattern": pattern,
    }


def load(paths, offsets=DEFAULT_OFFSETS):
    """Profiles keyed by (mode, question, repeat); duplicate and error rows."""
    runs, errors, inputs = {}, [], []
    for path in paths:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        offset = repeat_offset(path, offsets)
        inputs.append(
            {
                "path": str(path),
                "sha256": sha256(path),
                "records": len(data["records"]),
                "repeat_offset": offset,
            }
        )
        for record in data["records"]:
            p = profile(record, Path(path).name, offset)
            if p["is_error"]:
                errors.append(p)
                continue
            key = (p["mode"], p["question"], p["repeat"])
            if key in runs:
                raise ValueError("two good runs for %s" % (key,))
            runs[key] = p
    # An error row whose key also has a good run is a retried run, not a loss.
    for e in errors:
        e["superseded_by_good_run"] = (e["mode"], e["question"], e["repeat"]) in runs
    return runs, errors, inputs


def summarise(runs, errors):
    by_mode = defaultdict(list)
    for p in runs.values():
        by_mode[p["mode"]].append(p)
    out = {}
    for mode, profiles in sorted(by_mode.items()):
        s = {
            "runs": len(profiles),
            "questions": len({p["question"] for p in profiles}),
            "error_rows": sum(e["mode"] == mode for e in errors),
            "max_model_requests": max(p["model_requests"] for p in profiles),
            "request_histogram": dict(
                sorted(Counter(p["model_requests"] for p in profiles).items())
            ),
            "timeout_retries": sum(p["timeout_retries"] for p in profiles),
            "stop_reasons": dict(Counter(p["stop_reason"] for p in profiles)),
        }
        for t in THRESHOLDS:
            over = [p for p in profiles if p["model_requests"] > t]
            s["runs_over_%d_requests" % t] = len(over)
            s["questions_over_%d_requests" % t] = sorted({p["question"] for p in over})
        over_turns = [p for p in profiles if p["user_turns"] > TURN_THRESHOLD]
        s["runs_over_5_user_turns"] = len(over_turns)
        s["questions_over_5_user_turns"] = sorted({p["question"] for p in over_turns})
        multi = defaultdict(list)
        for p in profiles:
            if p["user_turns"] > 1:
                multi[p["question"]].append(p)
        s["multi_turn_cases"] = {
            q: {
                "user_turns": max(p["user_turns"] for p in ps),
                "requests_by_repeat": [
                    p["model_requests"] for p in sorted(ps, key=lambda p: p["repeat"])
                ],
            }
            for q, ps in sorted(multi.items())
        }
        s["max_user_turns"] = max(p["user_turns"] for p in profiles)
        s["multi_turn_cases_with_6_requests"] = sorted(
            q for q, v in s["multi_turn_cases"].items() if 6 in v["requests_by_repeat"]
        )
        s["longest"] = sorted(
            profiles,
            key=lambda p: (-p["model_requests"], -p["tool_calls"], p["question"]),
        )[:LONGEST]
        s["max_tool_rounds_exceeded"] = sorted(
            (p for p in profiles if p["stop_reason"] == "max_tool_rounds_exceeded"),
            key=lambda p: (p["question"], p["repeat"]),
        )
        s["repeated_identical_calls"] = sorted(
            (p for p in profiles if p["identical_repeats"]),
            key=lambda p: (-p["identical_repeats"], p["question"], p["repeat"]),
        )
        out[mode] = s
    return out


def _run_row(p):
    rep = ", ".join(
        "%s %s ×%d" % (name, json.dumps(args, sort_keys=True), n)
        for name, args, n in p["repeated_calls"]
    )
    return "| %s | %d | %d | %d | %d | %s | %s | %s | %s |" % (
        p["question"],
        p["repeat"],
        p["user_turns"],
        p["model_requests"],
        p["tool_calls"],
        " → ".join(p["pattern"]),
        p["stop_reason"],
        p["verdict"],
        rep or "—",
    )


RUN_HEADER = [
    "| Question | Repeat | User turns | Requests | Tool calls | Pattern "
    "(one step per model request) | Stop reason | Verdict | Identical repeats |",
    "|---|---|---|---|---|---|---|---|---|",
]


def to_markdown(summary, errors):
    lines = [
        "| Mode | Runs | Questions | Max requests | >3 requests (runs / questions) "
        "| >5 | >8 | >5 user turns | Max user turns | Error rows |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for mode, s in summary.items():
        cells = [
            "%d / %d"
            % (s["runs_over_%d_requests" % t], len(s["questions_over_%d_requests" % t]))
            for t in THRESHOLDS
        ]
        lines.append(
            "| %s | %d | %d | %d | %s | %s | %s | %d | %d | %d |"
            % (
                mode,
                s["runs"],
                s["questions"],
                s["max_model_requests"],
                *cells,
                s["runs_over_5_user_turns"],
                s["max_user_turns"],
                s["error_rows"],
            )
        )
    for mode, s in summary.items():
        lines += ["", "### %s" % mode, ""]
        lines.append(
            "Requests per run: "
            + ", ".join("%s: %d" % kv for kv in s["request_histogram"].items())
        )
        lines.append(
            "Stop reasons: "
            + ", ".join(
                "%s: %d" % kv for kv in sorted(s["stop_reasons"].items(), key=str)
            )
        )
        for t in THRESHOLDS:
            qs = s["questions_over_%d_requests" % t]
            lines.append(
                "- Questions over %d requests (%d): %s"
                % (t, len(qs), ", ".join(qs) or "none")
            )
        lines += ["", "Multi-turn cases (requests per repeat):", ""]
        lines += ["| Case | User turns | Requests (repeats 1, 2, 3) |", "|---|---|---|"]
        for q, v in s["multi_turn_cases"].items():
            lines.append(
                "| %s | %d | %s |"
                % (q, v["user_turns"], ", ".join(map(str, v["requests_by_repeat"])))
            )
        lines += ["", "Longest runs:", ""] + RUN_HEADER
        lines += [_run_row(p) for p in s["longest"]]
        if s["max_tool_rounds_exceeded"]:
            lines += ["", "Runs stopped by the per-turn cap of 4 requests:", ""]
            lines += RUN_HEADER + [_run_row(p) for p in s["max_tool_rounds_exceeded"]]
        if s["repeated_identical_calls"]:
            lines += [
                "",
                "Runs with identical repeated calls (same tool and arguments):",
                "",
            ]
            lines += RUN_HEADER + [_run_row(p) for p in s["repeated_identical_calls"]]
    lines += ["", "Error rows (not counted as runs):", ""]
    lines += [
        "| File | Mode | Question | Repeat | Stop reason | Retried and good |",
        "|---|---|---|---|---|---|",
    ]
    lines += [
        "| `%s` | %s | %s | %d | %s | %s |"
        % (
            e["source"],
            e["mode"],
            e["question"],
            e["repeat"],
            e["stop_reason"],
            "yes" if e["superseded_by_good_run"] else "no",
        )
        for e in errors
    ] or ["| — | — | — | — | none | — |"]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("steps", nargs="+", type=Path)
    parser.add_argument(
        "--repeat-offset",
        action="append",
        help="PATTERN:N adds N to stored repeats of files whose name contains "
        "PATTERN (default resume2:1)",
    )
    parser.add_argument("--json", type=Path)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args(argv)
    runs, errors, inputs = load(args.steps, args.repeat_offset or DEFAULT_OFFSETS)
    summary = summarise(runs, errors)
    text = to_markdown(summary, errors)
    if args.json:
        payload = {"inputs": inputs, "by_mode": summary, "error_rows": errors}
        args.json.write_text(json.dumps(payload, indent=2) + "\n")
    if args.markdown:
        args.markdown.write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
