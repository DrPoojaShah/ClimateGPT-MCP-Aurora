"""Token profile of every ClimateGPT request, split by component (01A-215).

Reads step files written by scripts/integration/climategpt_mcp_nl.py with --steps-out
(they keep the full context of every run and the usage of every model request).
It never reads expected answers and sends no request.

Components of one request: tool schemas (per tool), template and wrappers, system
prompt, earlier turns, the current question, the model's tool calls, tool results (per
tool), earlier tool results.

Tool schemas are counted as the model's chat template writes them: one line per tool,
``json.dumps`` default separators, without ``additionalProperties`` (the step file keeps
that key in ``tools_sent``, but it is not in the prompt the server counts: 5 tokens per
tool).

Counting method:
  calibrated (default): the server-reported prompt tokens of the request are shared out
      over the components in proportion to their characters. Totals are exact; the split
      is an estimate.
  tokenizer: pass --tokenizer path/to/tokenizer.json (needs the "tokenizers" package).
      Every component is counted directly. Whatever the server counted beyond the
      components (the template's own text and the role wrappers) is reported as
      "template and wrappers". With --chat-template path/to/tokenizer_config.json the
      whole prompt is also rendered with the model's template and compared with the
      server's count (needs jinja2).

  python3 -m scripts.evaluation.token_profile --steps A-steps.json B-steps.json --out OUT_DIR
"""

import argparse
import collections
import csv
import glob
import json
import os
import statistics

COMPONENTS = [
    "tool schemas",
    "system prompt",
    "earlier turns",
    "question",
    "tool calls",
    "tool results",
    "earlier tool results",
    "template and wrappers",
]
MESSAGE_COMPONENTS = (
    "earlier turns",
    "question",
    "tool calls",
    "earlier tool results",
    "tool results",
)
KINDS = (
    "single turn, no tool call",
    "single turn, one tool call",
    "single turn, two or more tool calls",
    "multi-turn",
)


def pct(values, p):
    if not values:
        return 0
    v = sorted(values)
    k = (len(v) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def med(values):
    return statistics.median(values) if values else 0


def jtext(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def without_additional_properties(x):
    """The tool schemas as the server's prompt has them (no additionalProperties)."""
    if isinstance(x, dict):
        return {
            k: without_additional_properties(v)
            for k, v in x.items()
            if k != "additionalProperties"
        }
    if isinstance(x, list):
        return [without_additional_properties(v) for v in x]
    return x


def schema_text(tool):
    """One tool as the chat template writes it."""
    return json.dumps(without_additional_properties(tool), ensure_ascii=False)


def tool_name(tool):
    return (tool.get("function") or tool).get("name", "?")


def load_tokenizer(path):
    if not path:
        return None
    from tokenizers import Tokenizer

    tk = Tokenizer.from_file(path)
    return lambda text: len(tk.encode(text).ids)


def load_template(path):
    """Render the model's chat template (tokenizer_config.json) over a request."""
    import jinja2

    template = json.load(open(path, encoding="utf-8"))["chat_template"]
    env = jinja2.Environment(extensions=["jinja2.ext.loopcontrols"])
    env.filters["tojson"] = lambda x, **k: json.dumps(x, ensure_ascii=False)

    def fail(message):
        raise ValueError(message)

    env.globals["raise_exception"] = fail
    tpl = env.from_string(template)

    def render(msgs, tools):
        out = []
        for m in msgs:
            m = dict(m)
            if m.get("tool_calls"):
                calls = json.loads(json.dumps(m["tool_calls"]))
                for c in calls:
                    a = c["function"].get("arguments")
                    if isinstance(a, str):
                        c["function"]["arguments"] = json.loads(a or "{}")
                m["tool_calls"] = calls
            if m.get("content") is None:
                m["content"] = ""
            out.append(m)
        return tpl.render(
            messages=out,
            tools=without_additional_properties(tools) or None,
            add_generation_prompt=True,
        )

    return render


def round_ends(msgs, n_rounds):
    """Index of the message at which the context of each model request ends.

    Each recorded round produced one assistant message: the context of round j is
    everything before it. A multi-turn question has rounds in every turn; assistant
    messages that come earlier were supplied as history and have no round. When the
    final answer was not recorded (fewer assistant messages than rounds), the context
    of the last round is the whole recorded context.
    """
    assistants = [i for i, m in enumerate(msgs) if m["role"] == "assistant"]
    if n_rounds and len(assistants) >= n_rounds:
        assistants = assistants[-n_rounds:]
    return [
        assistants[j] if j < len(assistants) else len(msgs) for j in range(n_rounds)
    ]


def memory_of(run):
    """01A-221: the request-view settings of a run, or None when the memory was off."""
    setting = run.get("conversation_memory_01A_221") or {}
    if setting.get("mode") != "ledger":
        return None
    from scripts.integration.conversation_memory import MemoryConfig

    names = MemoryConfig.__dataclass_fields__
    return MemoryConfig(**{k: v for k, v in setting.items() if k in names})


def requests_of(record, tools_sent, memory=None):
    """Yield one dict per model request, with the input parts of that request.

    ``parts`` maps a component to a list of (tool name, text, message index, tool call
    id) of the messages in that component. With ``memory`` (a 01A-221 run) the request
    is the bounded view built from the recorded audit log: the fact ledger is then part
    of the system prompt, and the message index is the index in the audit log.
    """
    msgs = record["context"]["messages"]
    rounds = record["step_5_tool_selection"].get("rounds", [])
    ends = round_ends(msgs, len(rounds))
    names = {}
    for m in msgs:
        for c in m.get("tool_calls") or []:
            names[c["id"]] = c["function"]["name"]
    for j, rd in enumerate(rounds):
        end = ends[j]
        sent, origin = msgs[:end], list(range(end))
        if memory is not None:
            from scripts.integration.conversation_memory import build_view

            view = build_view(sent, memory)
            sent = view.messages
            origin = [-1 if x is None else x for x in view.source_index]
        last_user = max(i for i, m in enumerate(sent) if m["role"] == "user")
        part = collections.defaultdict(list)
        for i, m in enumerate(sent):
            role = m["role"]
            text = m.get("content") or ""
            calls = jtext(m["tool_calls"]) if m.get("tool_calls") else ""
            cid = m.get("tool_call_id")
            name = names.get(cid, "?")
            at = origin[i]
            if role == "system":
                part["system prompt"].append(("", text, at, None))
            elif i < last_user:
                if role == "tool":
                    part["earlier tool results"].append((name, text, at, cid))
                else:
                    part["earlier turns"].append(("", text + calls, at, None))
            elif role == "user":
                part["question"].append(("", text, at, None))
            elif role == "assistant":
                part["tool calls"].append(("", text + calls, at, None))
            elif role == "tool":
                part["tool results"].append((name, text, at, cid))
        tk = rd.get("tokens") or {}
        yield {
            "round": rd["round"],
            "last_user": last_user,
            "parts": part,
            "prompt_tokens": tk.get("prompt_tokens"),
            "completion_tokens": tk.get("completion_tokens"),
            "latency": rd.get("latency_seconds"),
            "http_status": rd.get("http_status"),
            "end": end,
            "prev_end": ends[j - 1] if j else 0,
            "msgs": sent,
        }


def question_kind(record, n_tool_calls):
    """Multi-turn, or single turn by the number of tool calls the model made."""
    users = sum(m["role"] == "user" for m in record["context"]["messages"])
    if users > 1:
        return KINDS[3]
    return KINDS[min(n_tool_calls, 2)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tokenizer", default=None)
    ap.add_argument(
        "--chat-template",
        default=None,
        help="tokenizer_config.json; compares the rendered prompt with the server's "
        "count (needs --tokenizer and jinja2)",
    )
    ap.add_argument(
        "--window",
        type=int,
        default=65536,
        help="context window, input and output together",
    )
    a = ap.parse_args()
    count = load_tokenizer(a.tokenizer)
    render = load_template(a.chat_template) if (a.chat_template and count) else None
    method = (
        "tokenizer"
        if count
        else "calibrated (server prompt tokens shared out by characters)"
    )

    def size_of(text):
        return count(text) if count else len(text)

    files = []
    for pat in a.steps:
        files += sorted(glob.glob(pat))
    rows = []
    schema_tok = collections.defaultdict(list)  # (mode, tool) -> tokens per request
    request_sums = collections.defaultdict(list)  # (mode, tool) -> tokens per request
    per_result = {}  # (file, question, repeat, call id) -> (mode, tool, tokens)
    in_requests = collections.Counter()  # (mode, tool) -> results carried by requests
    skipped = 0
    runs = collections.defaultdict(list)
    dup_requests = 0
    carry = collections.defaultdict(lambda: [0.0, 0.0, 0.0])
    for f in files:
        d = json.load(open(f, encoding="utf-8"))
        run = d["run"]
        mode = run.get("mode", "?")
        tools = run.get("tools_sent") or []
        max_tokens = (run.get("request_settings") or {}).get("max_tokens")
        tool_sizes = {tool_name(t): size_of(schema_text(t)) for t in tools}
        schema_total = size_of("".join("\n" + schema_text(t) for t in tools))
        for rec in d["records"]:
            try:
                ctx = rec["context"]
                assert ctx.get("recorded", True) and ctx.get("messages")
                reqs = list(requests_of(rec, tools, memory_of(run)))
            except Exception:
                skipped += 1
                continue
            run_lat = rec["step_10_final_response"].get("total_latency_seconds")
            rounds = rec["step_5_tool_selection"].get("rounds", [])
            runs[mode].append(
                {
                    "q": rec["question_id"],
                    "n": len(reqs),
                    "lat": run_lat,
                    "calls": sum(len(r.get("calls", [])) for r in rounds),
                }
            )
            kind = question_kind(rec, sum(len(r.get("calls", [])) for r in rounds))
            for rq in reqs:
                ptok = rq["prompt_tokens"]
                if ptok is None:
                    continue
                # character (or exact token) size of each component
                size = {"tool schemas": schema_total}
                res_by_tool = collections.Counter()
                bucket = {"resent": 0, "new": 0}
                carried = []  # results in this request: (key, tool, size)
                for comp in ("system prompt",) + MESSAGE_COMPONENTS:
                    tot = 0
                    for name, text, idx, cid in rq["parts"].get(comp, []):
                        n = size_of(text)
                        tot += n
                        if comp == "tool results":
                            res_by_tool[name] += n
                            in_requests[(mode, name)] += 1
                        if comp in MESSAGE_COMPONENTS:
                            bucket["resent" if idx < rq["prev_end"] else "new"] += n
                        if cid and comp in ("tool results", "earlier tool results"):
                            key = (f, rec["question_id"], rec.get("repeat"), cid)
                            carried.append((key, name, n))
                    size[comp] = tot
                if count:
                    tok = dict(size)
                    tok["template and wrappers"] = max(ptok - sum(size.values()), 0)
                    scale = 1.0
                else:
                    scale = ptok / max(sum(size.values()), 1)
                    tok = {k: v * scale for k, v in size.items()}
                    tok["template and wrappers"] = 0.0
                for name, n in tool_sizes.items():
                    schema_tok[(mode, name)].append(n * scale)
                for key, name, n in carried:
                    per_result.setdefault(key, (mode, name, n * scale))
                for name, n in res_by_tool.items():
                    request_sums[(mode, name)].append(n * scale)
                # the same tool result twice inside one request
                texts = [t[1] for t in rq["parts"].get("tool results", [])]
                if len(texts) != len(set(texts)):
                    dup_requests += 1
                # fixed text, earlier messages resent, messages new in this request
                fixed = (
                    tok["tool schemas"]
                    + tok["system prompt"]
                    + tok["template and wrappers"]
                )
                carry[mode][0] += fixed
                carry[mode][1] += bucket["resent"] * scale
                carry[mode][2] += bucket["new"] * scale
                tdiff = None
                if render:
                    try:
                        tdiff = count(render(rq["msgs"], tools)) - ptok
                    except ValueError:
                        tdiff = None
                rows.append(
                    {
                        "file": os.path.basename(f),
                        "mode": mode,
                        "kind": kind,
                        "template_diff": tdiff,
                        "question_id": rec["question_id"],
                        "repeat": rec.get("repeat"),
                        "request": rq["round"],
                        "prompt_tokens": ptok,
                        "max_tokens": max_tokens,
                        "completion_tokens": rq["completion_tokens"],
                        "latency_s": rq["latency"],
                        **{k: round(v, 1) for k, v in tok.items()},
                    }
                )
    os.makedirs(a.out, exist_ok=True)
    fields = (
        ["file", "mode", "kind", "question_id", "repeat", "request"]
        + ["prompt_tokens", "completion_tokens", "max_tokens", "latency_s"]
        + COMPONENTS
        + ["template_diff"]
    )
    with open(
        os.path.join(a.out, "requests.csv"), "w", newline="", encoding="utf-8"
    ) as fh:
        w = csv.DictWriter(
            fh, fieldnames=fields, extrasaction="ignore", lineterminator="\n"
        )
        w.writeheader()
        w.writerows(rows)

    md = [
        "# Token profile\n",
        f"Method: {method}. Requests: {len(rows)}. Step files: {len(files)}. "
        f"Runs skipped (no recorded context): {skipped}.\n",
    ]
    if not count:
        md.insert(
            1,
            "Calibrated method: the prompt totals are the server's; per-tool, per-result and "
            "per-component sizes are estimates (characters scaled to the server's total for "
            "each request). On the before sample tool results read about 11-22 % low at the "
            "median, schemas up to 23 % high, and single results 25 % low to 40 % high. "
            "Use --tokenizer for exact sizes and for reduction estimates.\n",
        )
    for mode in sorted({r["mode"] for r in rows}):
        R = [r for r in rows if r["mode"] == mode]
        P = [r["prompt_tokens"] for r in R]
        over = [sum(p > t for p in P) for t in (5000, 8000, 10000)]
        md += [
            f"\n## Mode: {mode}\n",
            f"Requests {len(R)}; prompt tokens median {med(P):.0f}, p90 {pct(P, 90):.0f}, "
            f"max {max(P)}; over 5,000: {over[0]} ({100 * over[0] / len(P):.0f} %), "
            f"over 8,000: {over[1]}, over 10,000: {over[2]}.\n",
            "| Component | Median tokens | p95 | Share of all prompt tokens |",
            "|---|---|---|---|",
        ]
        total = sum(P)
        for c in COMPONENTS:
            v = [r[c] for r in R]
            md.append(
                f"| {c} | {med(v):.0f} | {pct(v, 95):.0f} | {100 * sum(v) / total:.1f} % |"
            )
        md += ["", "Growth across the requests of a run (median prompt tokens):", ""]
        for kind in KINDS:
            K = [r for r in R if r["kind"] == kind]
            if not K:
                continue
            byround = collections.defaultdict(list)
            for r in K:
                byround[r["request"]].append(r["prompt_tokens"])
            line = ", ".join(
                f"request {k}: {med(v):.0f} (n={len(v)})"
                for k, v in sorted(byround.items())
            )
            md.append(f"* {kind}: {line}")
        L = [r["latency_s"] for r in R if r["latency_s"] is not None]
        U = runs[mode]
        md += [
            "",
            f"Time per request: median {med(L):.1f} s, p95 {pct(L, 95):.1f} s. "
            f"Runs {len(U)}: requests per run {statistics.mean(x['n'] for x in U):.2f}, "
            f"time per run median {med([x['lat'] for x in U if x['lat']]):.1f} s, "
            f"tool calls per question {statistics.mean(x['calls'] for x in U):.2f}.",
        ]
        cf, cr, cn = carry[mode]
        ct = max(cf + cr + cn, 1)
        md += [
            f"Repeated context: of all prompt tokens, {100 * cf / ct:.1f} % is fixed text "
            "(tool schemas, system prompt, template and wrappers) sent on every request, "
            f"{100 * cr / ct:.1f} % is messages of earlier requests resent (question, earlier "
            "turns, tool calls and results), and "
            f"{100 * cn / ct:.1f} % is messages that are new in that request."
        ]
        mts = {r["max_tokens"] for r in R if r["max_tokens"]}
        if len(mts) == 1:
            mt = mts.pop()
            limit = a.window - mt
            C = [
                r["completion_tokens"] for r in R if r["completion_tokens"] is not None
            ]
            near = sum(limit * 0.9 < p <= limit for p in P)
            md += [
                f"Output allowance: max_tokens {mt:,} per request, so with a {a.window:,}-token "
                f"window (input and output together) a prompt may use at most {limit:,} tokens. "
                f"Largest prompt {max(P):,}, headroom {limit - max(P):,}; requests over the "
                f"prompt limit: {sum(p > limit for p in P)}; within 10 % of it: {near}. "
                f"Completion tokens: median {med(C):.0f}, p95 {pct(C, 95):.0f}, max {max(C)}; "
                f"requests that used the whole allowance: {sum(c >= mt for c in C)}."
            ]
        TD = [r["template_diff"] for r in R if r["template_diff"] is not None]
        if TD:
            md += [
                "Reconciliation with the chat template: the whole prompt rendered with the "
                "model's template and counted by the tokenizer, minus the server's prompt "
                f"tokens, over {len(TD)} requests: median {med(TD):.0f}, min {min(TD)}, "
                f"max {max(TD)}; exact in {sum(d == 0 for d in TD)}, within 1 token in "
                f"{sum(abs(d) <= 1 for d in TD)}."
            ]
        top = sorted(R, key=lambda r: -r["prompt_tokens"])[:20]
        md += [
            "",
            "Top 20 requests by prompt tokens:",
            "",
            "| Question | Request | Prompt tokens |",
            "|---|---|---|",
        ]
        md += [
            f"| {r['question_id']} | {r['request']} | {r['prompt_tokens']} |"
            for r in top
        ]
    md += [
        "\n## Tool schemas (tokens per request, sent every time)\n",
        "Counted as the chat template writes them: default JSON separators, without "
        "`additionalProperties`. The component table adds one newline per tool to this sum.\n",
        "| Mode | Tool | Tokens |",
        "|---|---|---|",
    ]
    for (mode, name), v in sorted(schema_tok.items(), key=lambda kv: -med(kv[1])):
        md.append(f"| {mode} | {name} | {med(v):.0f} |")
    results = collections.defaultdict(list)
    for mode, name, n in per_result.values():
        results[(mode, name)].append(n)
    md += [
        "\n## Tool results, one result at a time (tokens)\n",
        "Every distinct tool call once, however many requests carry its result "
        '("In requests" counts each result once per request that carries it in the '
        "current turn).\n",
        "| Mode | Tool | Calls | In requests | Median | p95 | Max |",
        "|---|---|---|---|---|---|---|",
    ]
    for (mode, name), v in sorted(results.items(), key=lambda kv: -med(kv[1])):
        md.append(
            f"| {mode} | {name} | {len(v)} | {in_requests[(mode, name)]} | "
            f"{med(v):.0f} | {pct(v, 95):.0f} | {max(v):.0f} |"
        )
    md += [
        "\n## Tool results added together per request (tokens)\n",
        "What one request carries from a tool: the sum of its results in that request "
        "(current turn only).\n",
        "| Mode | Tool | Requests | Median | p95 | Max |",
        "|---|---|---|---|---|---|",
    ]
    for (mode, name), v in sorted(request_sums.items(), key=lambda kv: -med(kv[1])):
        md.append(
            f"| {mode} | {name} | {len(v)} | {med(v):.0f} | {pct(v, 95):.0f} | {max(v):.0f} |"
        )
    md += [
        "\n## Repeated content\n",
        f"Requests where the same tool result appears twice in one prompt: {dup_requests}. "
        "By design the whole earlier conversation is resent on every request (the model is "
        "stateless); see the growth lines and the repeated-context line above.",
    ]
    open(os.path.join(a.out, "profile.md"), "w", encoding="utf-8").write(
        "\n".join(md) + "\n"
    )
    print("\n".join(md[:30]))


if __name__ == "__main__":
    main()
