"""01A-223: timing, token and error summary of the two evidence files.

Reads the evidence files only (no requests). Writes requests.csv, runs.csv and
summary.json into the output folder.

Time components per run (wall clock between the run's started_at and
finished_at):
  model  = sum of request latency_seconds (successful attempt; a timed-out
           first attempt is counted separately as timeout time)
  pause  = gap before each request that is not tool time (the runner's 2 s
           pause between requests; the 120 s cooldown before a timeout retry is
           reported apart)
  tool   = MCP tool execution: from the response that asked for the tools to
           the completion time (called_at) of each tool call, in order
  other  = wall - model - pause - tool - timeout (client-side overhead)
"""

import csv
import json
import re
import statistics
import sys
from datetime import datetime
from pathlib import Path

CONTEXT_LIMIT = 65536


def ts(value):
    return datetime.fromisoformat(value)


def secs(a, b):
    return (ts(b) - ts(a)).total_seconds()


def stats(values):
    values = [v for v in values if v is not None]
    if not values:
        return {"count": 0}
    q = sorted(values)
    p90 = q[min(len(q) - 1, int(round(0.9 * (len(q) - 1))))]
    return {
        "count": len(values),
        "sum": round(sum(values), 3),
        "mean": round(statistics.mean(values), 3),
        "median": round(statistics.median(values), 3),
        "p90": round(p90, 3),
        "min": round(min(values), 3),
        "max": round(max(values), 3),
    }


def analyse(path):
    ev = json.loads(Path(path).read_text(encoding="utf-8"))
    cfg = ev["config"]
    mode = cfg["mode"]
    req_rows, run_rows = [], []
    for r in ev["results"]:
        prev_end = ts(r["started_at"])
        model = pause = tool = timeout_time = cooldown = 0.0
        tools_by_req = {}
        for t in r.get("tool_calls", []):
            tools_by_req.setdefault(t.get("request_index"), []).append(t)
        tokens = {"prompt": 0, "completion": 0, "total": 0}
        max_total = 0
        for i, q in enumerate(r["requests"]):
            retry = q.get("timeout_retry")
            if retry:
                # first attempt timed out; then cooldown; then resend
                gap = secs(prev_end.isoformat(), retry["request_at"])
                pause += max(gap, 0)
                timeout_time += retry.get("latency_seconds") or 0
                after_first = retry.get("response_at") or retry["request_at"]
                cooldown += max(secs(after_first, q["request_at"]), 0)
                gap_before = gap
            else:
                gap_before = secs(prev_end.isoformat(), q["request_at"])
                pause += max(gap_before, 0)
            lat = q.get("latency_seconds") or 0
            model += lat
            u = q.get("usage") or {}
            for k in tokens:
                tokens[k] += u.get(k + "_tokens", 0) or 0
            max_total = max(max_total, u.get("total_tokens", 0) or 0)
            end = ts(q["response_at"]) if q.get("response_at") else ts(q["request_at"])
            tsec = 0.0
            for t in tools_by_req.get(i, []):
                if t.get("called_at"):
                    d = (ts(t["called_at"]) - end).total_seconds()
                    tsec += max(d, 0)
                    end = ts(t["called_at"])
            tool += tsec
            prev_end = end
            req_rows.append(
                {
                    "mode": mode,
                    "question": r["id"],
                    "repeat": r["repeat"],
                    "request_index": i,
                    "request_at": q["request_at"],
                    "response_at": q.get("response_at"),
                    "gap_before_seconds": round(gap_before, 3),
                    "model_seconds": lat,
                    "tool_seconds_after": round(tsec, 3),
                    "outcome": q.get("outcome"),
                    "http_status": q.get("http_status"),
                    "finish_reason": q.get("finish_reason"),
                    "prompt_tokens": u.get("prompt_tokens"),
                    "completion_tokens": u.get("completion_tokens"),
                    "total_tokens": u.get("total_tokens"),
                    "over_context_limit": bool(
                        (u.get("total_tokens") or 0) > CONTEXT_LIMIT
                        or q.get("context_limit_tokens")
                    ),
                    "request_bytes": q.get("request_bytes"),
                    "messages": q.get("messages"),
                    "tools_called": ";".join(
                        t["name"] for t in tools_by_req.get(i, [])
                    ),
                    "timeout_retried": bool(retry),
                }
            )
        wall = secs(r["started_at"], r["finished_at"])
        other = wall - model - pause - tool - timeout_time - cooldown
        run_rows.append(
            {
                "mode": mode,
                "question": r["id"],
                "category": r.get("category"),
                "repeat": r["repeat"],
                "user_turns": 1 + len(r.get("history") or []),
                "started_at": r["started_at"],
                "finished_at": r["finished_at"],
                "wall_seconds": round(wall, 3),
                "model_seconds": round(model, 3),
                "pause_seconds": round(pause, 3),
                "tool_seconds": round(tool, 3),
                "timeout_seconds": round(timeout_time + cooldown, 3),
                "other_seconds": round(other, 3),
                "requests": len(r["requests"]),
                "tool_calls": len(r.get("tool_calls", [])),
                "prompt_tokens": tokens["prompt"],
                "completion_tokens": tokens["completion"],
                "total_tokens": tokens["total"],
                "max_request_total_tokens": max_total,
                "http_statuses": ";".join(str(s) for s in r.get("http_statuses", [])),
                "error": r.get("error") or r.get("failure") or "",
                "verdict": (r.get("verdict") or {}).get("overall")
                if isinstance(r.get("verdict"), dict)
                else r.get("verdict"),
                "answer": (r.get("answer") or {}).get("verdict")
                if isinstance(r.get("answer"), dict)
                else r.get("answer"),
                "tool": (r.get("tool") or {}).get("verdict")
                if isinstance(r.get("tool"), dict)
                else r.get("tool"),
            }
        )
    run_wall = secs(cfg["started_at"], cfg["finished_at"])
    reqs_ok = [x for x in req_rows if x["outcome"] == "success"]
    errors = [x for x in req_rows if x["outcome"] != "success"]
    summary = {
        "mode": mode,
        "evidence_file": Path(path).name,
        "started_at": cfg["started_at"],
        "finished_at": cfg["finished_at"],
        "run_wall_seconds": round(run_wall, 3),
        "run_wall_minutes": round(run_wall / 60, 2),
        "questions": len(run_rows),
        "user_turns": sum(x["user_turns"] for x in run_rows),
        "requests_sent": ev["execution"]["requests_sent"],
        "requests_recorded": len(req_rows),
        "requests_successful": len(reqs_ok),
        "tool_calls": sum(x["tool_calls"] for x in run_rows),
        "components_seconds": {
            k: round(sum(x[k + "_seconds"] for x in run_rows), 3)
            for k in ("model", "pause", "tool", "timeout", "other")
        },
        "outside_runs_seconds": round(
            run_wall - sum(x["wall_seconds"] for x in run_rows), 3
        ),
        "seconds_per_run": stats([x["wall_seconds"] for x in run_rows]),
        "seconds_per_request_including_pause_and_tool": round(
            run_wall / max(len(req_rows), 1), 3
        ),
        "model_seconds_per_request": stats([x["model_seconds"] for x in req_rows]),
        "tool_seconds_per_call": stats(
            [x["tool_seconds_after"] for x in req_rows if x["tools_called"]]
        ),
        "tokens_per_request": {
            k: stats([x[k] for x in req_rows])
            for k in ("prompt_tokens", "completion_tokens", "total_tokens")
        },
        "tokens_total": {
            k: sum(x[k] or 0 for x in req_rows)
            for k in ("prompt_tokens", "completion_tokens", "total_tokens")
        },
        "max_request_total_tokens": max(
            [x["total_tokens"] or 0 for x in req_rows] or [0]
        ),
        "requests_over_65536": sum(x["over_context_limit"] for x in req_rows),
        "finish_reasons": {},
        "errors": {
            "request_errors": ev["execution"].get("request_errors"),
            "non_success_requests": [
                {k: x[k] for k in ("question", "request_index", "outcome", "http_status")}
                for x in errors
            ],
            "client_errors_continued": ev["execution"].get("client_errors_continued"),
            "timeouts_retried": ev["execution"].get("timeouts_retried"),
            "runs_with_error_or_failure": [
                {"question": x["question"], "error": x["error"]}
                for x in run_rows
                if x["error"]
            ],
            "aborted": ev["execution"].get("aborted"),
        },
        "runner_summary": {
            k: ev["summary"].get(k)
            for k in ("runs", "answer_pass", "tool_pass", "overall_pass", "errors",
                      "runs_flagged_for_review")
        },
        "runs_planned": ev["execution"].get("runs_planned"),
        "runs_recorded": ev["execution"].get("runs_recorded"),
    }
    for x in req_rows:
        fr = str(x["finish_reason"])
        summary["finish_reasons"][fr] = summary["finish_reasons"].get(fr, 0) + 1
    return summary, req_rows, run_rows


ID_RE = re.compile(r'"(?:id|tool_call_id)":\s*"([^"]*)"')
OK_ID = re.compile(r"^(call_\d+|P?-?[BQ]\d{3}.*|[A-Z]\d{2,3})$")


def scan(paths):
    out = {}
    for p in paths:
        text = Path(p).read_text(encoding="utf-8")
        bad_ids = sorted({m for m in ID_RE.findall(text) if not OK_ID.match(m)})
        out[Path(p).name] = {
            "non_ordinal_ids": bad_ids[:20],
            "chatcmpl": len(re.findall(r"chatcmpl", text)),
            "bearer": len(re.findall(r"(?i)bearer\s", text)),
            "sk_pattern": len(re.findall(r"\bsk-[A-Za-z0-9]{8,}", text)),
            "authorization": len(re.findall(r"(?i)\"authorization\"", text)),
            "home_path": len(re.findall(r"/home/[a-z]", text)),
        }
    return out


def main():
    out = Path(sys.argv[1])
    files = sys.argv[2:]
    summaries, reqs, runs = [], [], []
    for f in files:
        s, rq, rn = analyse(f)
        summaries.append(s)
        reqs += rq
        runs += rn
    for name, rows in (("requests.csv", reqs), ("runs.csv", runs)):
        with (out / name).open("x", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    result = {"by_mode": summaries}
    with (out / "summary.json").open("x") as fh:
        json.dump(result, fh, indent=2)
        fh.write("\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "--scan":
        print(json.dumps(scan(sys.argv[2:]), indent=1))
    else:
        main()
