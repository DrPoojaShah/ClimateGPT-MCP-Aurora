"""01A-217: offline analysis of model requests, user turns and tool-call loops.

Reads stored runner evidence files (the JSON with `results`, not the step
files' derived view; both come from the same runs) and counts, per file and
mode, the runs and questions over 3, 5 and 8 model requests and over 5 user
turns, which runs the proposed limits would stop, and repeated tool calls.

Sends no requests. Usage:

    python -m scripts.evaluation.round_limit_analysis EVIDENCE.json ... \
        --json out.json --markdown out.md
"""

import argparse
import json
from collections import Counter
from pathlib import Path

THRESHOLDS = (3, 5, 8)
TURN_THRESHOLD = 5
PROPOSED = {
    "max_user_turns": 5,
    "max_model_requests_per_turn": 4,
    "max_tool_calls_per_response": 4,
    "max_duplicate_calls": 2,
    "global_max_model_requests": 5,
}
SHORT = {
    "get_global_solar_atlas_annual_pv_power_potential_at_location": "at_location",
    "get_global_solar_atlas_annual_pv_power_potential_area_mean": "area_mean",
    "list_available_solar_and_weather_data_sources_and_locations": "list_sources",
    "list_global_solar_atlas_available_pv_power_potential_geographies": (
        "list_sources"
    ),
    "get_nasa_power_daily_solar_and_weather_at_location": "nasa_daily",
    "compare_global_solar_atlas_pv_power_potential_between_locations": "compare",
}


def short(name):
    return SHORT.get(name, name)


def _key(call):
    return call["name"], json.dumps(call.get("arguments"), sort_keys=True)


def run_profile(result):
    """Counts for one stored run."""
    requests = result.get("requests", [])
    calls = result.get("tool_calls", [])
    turns = len(result.get("history") or []) + 1
    retries = sum("timeout_retry" in r for r in requests)
    per_request = Counter(c.get("request_index") for c in calls)
    per_request.pop(None, None)
    keys = Counter(_key(c) for c in calls)
    by_name = Counter(c["name"] for c in calls)
    pattern = []
    if per_request:
        for index in range(len(requests)):
            names = [short(c["name"]) for c in calls if c.get("request_index") == index]
            pattern.append("+".join(names) if names else "answer")
    else:
        pattern = [short(c["name"]) for c in calls]
    return {
        "question": result["id"],
        "repeat": result.get("repeat"),
        "user_turns": turns,
        "model_requests": len(requests),
        "network_retries": retries,
        "tool_calls": len(calls),
        "max_calls_in_one_response": max(per_request.values(), default=None),
        "identical_repeats": sum(n - 1 for n in keys.values() if n > 1),
        "most_repeated_call": (
            [short(keys.most_common(1)[0][0][0]), keys.most_common(1)[0][1]]
            if keys
            else None
        ),
        "same_tool_many_args": sorted(
            short(n) for n, count in by_name.items() if count >= 3
        ),
        "failure": result.get("failure"),
        "error": result.get("error"),
        "verdict": result.get("verdict"),
        "pattern": pattern,
    }


def would_stop(profile, mode):
    """Which proposed limits this run would have reached (offline estimate)."""
    hits = []
    if profile["user_turns"] > PROPOSED["max_user_turns"]:
        hits.append("max_user_turns>5")
    if mode == "mcp":
        if profile["failure"] == "max_tool_rounds_exceeded":
            hits.append("per_turn_cap_4 (already enforced)")
        cap = PROPOSED["max_tool_calls_per_response"]
        if (profile["max_calls_in_one_response"] or 0) > cap:
            hits.append("tool_calls_per_response>4")
        most = profile["most_repeated_call"]
        if most and most[1] > PROPOSED["max_duplicate_calls"]:
            hits.append("duplicate_call>2")
    if profile["model_requests"] > PROPOSED["global_max_model_requests"]:
        hits.append("global_requests>5 (rejected option)")
    return hits


def analyse(path):
    evidence = json.loads(Path(path).read_text(encoding="utf-8"))
    mode = evidence.get("config", {}).get("mode", "mcp")
    profiles = [run_profile(r) for r in evidence["results"]]
    for p in profiles:
        p["would_stop"] = would_stop(p, mode)
    summary = {
        "file": str(path),
        "mode": mode,
        "runs": len(profiles),
        "questions": len({p["question"] for p in profiles}),
        "multi_turn_runs": sum(p["user_turns"] > 1 for p in profiles),
        "network_retries": sum(p["network_retries"] for p in profiles),
        "max_model_requests": max((p["model_requests"] for p in profiles), default=0),
    }
    for t in THRESHOLDS:
        over = [p for p in profiles if p["model_requests"] > t]
        summary["runs_over_%d_requests" % t] = len(over)
        summary["questions_over_%d_requests" % t] = sorted(
            {p["question"] for p in over}
        )
    over_turns = [p for p in profiles if p["user_turns"] > TURN_THRESHOLD]
    summary["runs_over_5_user_turns"] = len(over_turns)
    summary["questions_over_5_user_turns"] = sorted({p["question"] for p in over_turns})
    longest = sorted(profiles, key=lambda p: (-p["model_requests"], -p["tool_calls"]))[
        :3
    ]
    summary["longest"] = longest
    summary["would_stop"] = [p for p in profiles if p["would_stop"]]
    summary["repeated_calls"] = [p for p in profiles if p["identical_repeats"]]
    return summary


def to_markdown(summaries):
    lines = [
        "| File | Mode | Runs | Questions | Multi-turn runs | Max requests | "
        ">3 req (runs/questions) | >5 | >8 | >5 user turns | Network retries |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in summaries:
        cells = [
            "%d/%d"
            % (s["runs_over_%d_requests" % t], len(s["questions_over_%d_requests" % t]))
            for t in THRESHOLDS
        ]
        lines.append(
            "| `%s` | %s | %d | %d | %d | %d | %s | %s | %s | %d | %d |"
            % (
                s["file"],
                s["mode"],
                s["runs"],
                s["questions"],
                s["multi_turn_runs"],
                s["max_model_requests"],
                *cells,
                s["runs_over_5_user_turns"],
                s["network_retries"],
            )
        )
    lines += ["", "Runs over 5 model requests and runs the proposed limits stop:", ""]
    lines += [
        "| File | Question | Rep | Turns | Requests | Tool calls | Pattern | "
        "Would stop | Result |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for s in summaries:
        rows = {(p["question"], p["repeat"]): p for p in s["would_stop"]}
        for p in s["longest"]:
            if p["model_requests"] > 5:
                rows.setdefault((p["question"], p["repeat"]), p)
        for p in rows.values():
            lines.append(
                "| `%s` | %s | %s | %d | %d | %d | %s | %s | %s |"
                % (
                    Path(s["file"]).name,
                    p["question"],
                    p["repeat"],
                    p["user_turns"],
                    p["model_requests"],
                    p["tool_calls"],
                    " → ".join(p["pattern"]),
                    ", ".join(p["would_stop"]) or "—",
                    p["failure"] or p["error"] or p["verdict"],
                )
            )
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("evidence", nargs="+", type=Path)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args(argv)
    summaries = [analyse(p) for p in args.evidence]
    if args.json:
        args.json.write_text(json.dumps(summaries, indent=2) + "\n")
    text = to_markdown(summaries)
    if args.markdown:
        args.markdown.write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
