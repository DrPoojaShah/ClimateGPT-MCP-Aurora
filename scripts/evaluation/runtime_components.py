"""Time per MCP run and per component from stored runner evidence (01A-219).

Offline: reads evidence files written by scripts/integration/climategpt_mcp_nl.py
and sends nothing. For each MCP run the time between the run's start and end
is split into

* model: the latency of every model request (``requests[].latency_seconds``);
* pause: the wait before each model request, measured from the previous event
  (run start, model response or tool result) to the request; with the default
  ``--pause 2`` this is the routine 2-second pause;
* tool execution: from the previous event to each tool result
  (``tool_calls[].called_at`` is written when the result arrives, so this needs
  evidence recorded with ``--steps-out``), split into NASA POWER and other
  tools;
* other: the rest of the run (grading, bookkeeping);

plus the gaps between runs. Usage::

    python -m scripts.evaluation.runtime_components EVIDENCE.json [...] --out OUT.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import statistics
from pathlib import Path

NASA_PREFIXES = ("get_nasa_power_", "compare_nasa_power_")


def _t(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value)


def _is_nasa(name: str) -> bool:
    return name.startswith(NASA_PREFIXES)


def run_components(result: dict) -> dict:
    """Seconds per component for one recorded run."""

    start, end = _t(result["started_at"]), _t(result["finished_at"])
    events = []
    for index, request in enumerate(result.get("requests", [])):
        events.append((_t(request["request_at"]), 0, "request", index))
        events.append((_t(request["response_at"]), 1, "response", index))
    calls_timed = True
    for call in result.get("tool_calls", []):
        if not call.get("called_at"):
            calls_timed = False
            continue
        events.append((_t(call["called_at"]), 2, "tool", call["name"]))
    events.sort(key=lambda event: (event[0], event[1]))

    model = sum(r.get("latency_seconds") or 0 for r in result.get("requests", []))
    pause = nasa = gsa = 0.0
    nasa_calls = gsa_calls = 0
    nasa_durations = []
    last = start
    for when, _, kind, detail in events:
        gap = (when - last).total_seconds()
        if kind == "request":
            pause += gap
        elif kind == "tool":
            if _is_nasa(detail):
                nasa += gap
                nasa_calls += 1
                nasa_durations.append(gap)
            else:
                gsa += gap
                gsa_calls += 1
        last = when
    wall = (end - start).total_seconds()
    return {
        "wall": wall,
        "model": model,
        "pause": pause,
        "tool_nasa": nasa,
        "tool_other": gsa,
        "other": wall - model - pause - nasa - gsa,
        "requests": len(result.get("requests", [])),
        "nasa_calls": nasa_calls,
        "other_calls": gsa_calls,
        "nasa_durations": nasa_durations,
        "tool_calls_timed": calls_timed,
    }


def summarise(path: Path) -> dict:
    evidence = json.loads(path.read_text(encoding="utf-8"))
    config = evidence["config"]
    results = evidence["results"]
    runs = [run_components(result) for result in results]
    wall = (_t(config["finished_at"]) - _t(config["started_at"])).total_seconds()
    in_runs = sum(run["wall"] for run in runs)
    totals = {
        key: round(sum(run[key] for run in runs), 1)
        for key in ("model", "pause", "tool_nasa", "tool_other", "other")
    }
    totals["between_runs"] = round(wall - in_runs, 1)
    nasa = [d for run in runs for d in run["nasa_durations"]]
    n = len(runs)
    return {
        "evidence": str(path),
        "commit": config.get("commit"),
        "host": config.get("host", {}).get("os"),
        "mode": config.get("mode"),
        "pause_seconds": config.get("pause_seconds"),
        "runs": n,
        "requests": sum(run["requests"] for run in runs),
        "tool_calls_timed": all(run["tool_calls_timed"] for run in runs),
        "wall_seconds": round(wall, 1),
        "seconds": totals,
        "share_percent": {
            key: round(100 * value / wall, 1) for key, value in totals.items()
        },
        "per_run_seconds": {
            "total": round(wall / n, 2),
            **{key: round(value / n, 2) for key, value in totals.items()},
        },
        "per_run_p90_seconds": round(
            sorted(run["wall"] for run in runs)[int(0.9 * (n - 1))], 2
        ),
        "nasa_calls": len(nasa),
        "nasa_call_seconds": (
            {
                "median": round(statistics.median(nasa), 2),
                "min": round(min(nasa), 2),
                "max": round(max(nasa), 2),
            }
            if nasa
            else None
        ),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("evidence", nargs="+", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = {
        "task": "01A-219",
        "method": __doc__.split("Usage::")[0].strip(),
        "files": [summarise(path) for path in args.evidence],
    }
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    for item in report["files"]:
        per = item["per_run_seconds"]
        print(
            "%s: %d runs, %.1f s/run (model %.1f, pause %.1f, NASA %.1f, other "
            "tools %.2f, other %.2f, between runs %.2f); NASA call median %s s"
            % (
                item["evidence"],
                item["runs"],
                per["total"],
                per["model"],
                per["pause"],
                per["tool_nasa"],
                per["tool_other"],
                per["other"],
                per["between_runs"],
                (item["nasa_call_seconds"] or {}).get("median"),
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
