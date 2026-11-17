#!/usr/bin/env python3
"""Profile the single-turn Campaign 2 requests above 8,000 prompt tokens.

Reads the frozen step files in docs/evaluation/01A-174/evidence/campaign2/
(read only) and writes profile_requests.csv, profile_tools.csv, profile_fields.csv
and profile_summary.json in the parent folder.

Token counting has two methods, recorded in profile_summary.json (the character method writes its
files with the suffix _estimate, so the exact files are never overwritten):
  tokenizer  (--tokenizer PATH): every tool message and every field value is
             counted with the campaign tokenizer (tokenizer.json from the pinned
             Qwen3.6-35B-A3B files, `tokenizers` package). Exact.
  characters (default, no tokenizer file): each request's recorded tool_results
             token count is split over messages and fields in proportion to
             characters. An estimate.

Field shares are shares of the tokens of the field values. Keys and punctuation
belong to no field and are reported separately (keys_punctuation_share_pct).
A tool result is counted once for each later request above the limit in the
same run, because each of those requests sends it again.

Run from the repository root with Python 3 and the standard library; the
tokenizer option also needs the `tokenizers` package:
  python3 -I docs/evaluation/01A-token-size-experiment/inputs/profile_requests.py
  python3 -I docs/evaluation/01A-token-size-experiment/inputs/profile_requests.py --tokenizer ~/01A-220-tokenizer/tokenizer.json
"""
import csv, glob, json, os, collections, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(OUT, "..", "..", ".."))
SRC = os.path.join(ROOT, "docs", "evaluation", "01A-174", "evidence", "campaign2")
LIMIT = 8000
KEYS = "(keys and punctuation)"


def groups(messages):
    """Tool messages grouped by the round whose request produced them."""
    out, names, cur = [], {}, None
    for m in messages:
        if m["role"] == "assistant" and m.get("tool_calls"):
            cur = []
            out.append(cur)
            for c in m["tool_calls"]:
                names[c["id"]] = c["function"]["name"]
        elif m["role"] == "tool" and cur is not None:
            cur.append((names.get(m.get("tool_call_id"), "?"), m["content"]))
    return out


def fields(content):
    """(path, compact JSON text) for each top-level field, one level deeper for dicts."""
    try:
        obj = json.loads(content)
    except Exception:
        return [("(not json)", content)]
    res = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, dict) and len(v) > 1:
                for k2, v2 in v.items():
                    res.append((f"{k}.{k2}", json.dumps(v2, separators=(",", ":"))))
            else:
                res.append((k, json.dumps(v, separators=(",", ":"))))
    else:
        res.append(("(root)", json.dumps(obj, separators=(",", ":"))))
    return res


# Proposed classes, decided by reading the field names and sample results.
# needed    = carries a value, unit, period, status, provenance or meaning the answer uses
# repeated  = the same static text appears in every call of a request: keep the meaning once or shorten
# removable = restates other fields or only helps a program rebuild the result, not the answer
# The period stays in every result: in header.period_description for the NASA tools and the GSA
# compare tool. The GSA annual tool is flat (top-level period_description, no header), so there the
# field is classed repeated and compaction keeps it once per request.
REPEATED = ("limitations", "methods", "counts", "rounding", "shared_null_fields", "reason",
            "derived_fields.variable_name", "derived_fields.record_id", "derived_fields.reason", "period_description")
REMOVABLE = ("explanation", "reconstruct", "row_fields", "count_fields", "source_details",
             "source_details_tool", "operand_metadata", "derived_fields.aggregation_method",
             "derived_fields.statistic")


def classify(path):
    for p in REMOVABLE:
        if path == p or path.startswith(p + "."):
            return "removable"
    for p in REPEATED:
        if path == p or path.startswith(p + ".") or (p == "period_description" and path.endswith(".period_description") and not path.startswith("header.")):
            return "repeated"
    return "needed"


def make_counter(tokenizer_path):
    if not tokenizer_path:
        return None
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(tokenizer_path)
    return lambda text: len(tok.encode(text, add_special_tokens=False).ids)


def main(argv):
    tokenizer_path = None
    if "--tokenizer" in argv:
        tokenizer_path = os.path.expanduser(argv[argv.index("--tokenizer") + 1])
    count = make_counter(tokenizer_path)
    method = "tokenizer" if count else "characters"
    suffix = "" if count else "_estimate"
    reqs, tool_tok, field_tok = [], collections.Counter(), collections.defaultdict(float)
    keys_tok = 0.0
    recorded_total = tokenized_total = 0
    field_chars_repeat = collections.defaultdict(int)
    field_seen = collections.defaultdict(int)
    n_single = 0
    for f in sorted(glob.glob(os.path.join(SRC, "*-steps.json"))):
        d = json.load(open(f))
        for r in d["records"]:
            if r["step_1_user_query"].get("earlier_turns"):
                continue
            g = groups(r["context"]["messages"])
            for rd in r["step_5_tool_selection"]["rounds"]:
                n_single += 1
                pt = rd["tokens"]["prompt_tokens"]
                if pt <= LIMIT:
                    continue
                k = rd["round"]
                msgs = [m for grp in g[: k - 1] for m in grp]
                tr_tok = rd["token_budget"]["components"]["tool_results"]
                recorded_total += tr_tok
                tot_chars = sum(len(c) for _, c in msgs) or 1
                scale = tr_tok / tot_chars
                by_tool = collections.Counter()
                seen_vals = collections.Counter()
                for name, c in msgs:
                    for p, v in fields(c):
                        seen_vals[v] += 1
                for name, c in msgs:
                    fl = fields(c)
                    if count:
                        msg_t = count(c)
                        tokenized_total += msg_t
                        ftoks = [count(v) for _, v in fl]
                    else:
                        msg_t = len(c) * scale
                        ftoks = [len(v) * scale for _, v in fl]
                    by_tool[name] += msg_t
                    keys_tok += msg_t - sum(ftoks)
                    for (p, v), ft in zip(fl, ftoks):
                        key = (name, p)
                        field_tok[key] += ft
                        field_seen[key] += 1
                        if len(v) >= 40 and seen_vals[v] > 1:
                            field_chars_repeat[key] += 1
                for t, v in by_tool.items():
                    tool_tok[t] += v
                top = by_tool.most_common(1)[0] if by_tool else ("", 0)
                reqs.append({
                    "run_id": f"{r['question_id']}#{r['repeat']}", "question_id": r["question_id"],
                    "category": r["category"], "round": k, "prompt_tokens": pt,
                    "tool_results_tokens": tr_tok, "tool_messages_before": len(msgs),
                    "over_by": pt - LIMIT, "largest_tool": top[0],
                    "largest_tool_tokens": round(top[1]),
                    "previous_round_tools": ";".join(sorted({n for n, _ in (g[k - 2] if k >= 2 and k - 2 < len(g) else [])})),
                })
    reqs.sort(key=lambda x: -x["prompt_tokens"])
    with open(os.path.join(OUT, "profile_requests" + suffix + ".csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(reqs[0]), lineterminator="\n"); w.writeheader(); w.writerows(reqs)
    tot_f = sum(field_tok.values()) or 1
    rows = []
    for (tool, path), t in sorted(field_tok.items(), key=lambda kv: -kv[1]):
        rep = field_chars_repeat[(tool, path)]
        rows.append({"tool": tool, "field": path, "tokens": round(t), "share_pct": round(100 * t / tot_f, 2),
                     "appearances": field_seen[(tool, path)], "repeated_in_same_request": rep,
                     "class": classify(path), "auto_repeat_flag": bool(rep and rep >= 0.5 * field_seen[(tool, path)])})
    with open(os.path.join(OUT, "profile_fields" + suffix + ".csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    tt = sum(tool_tok.values()) or 1
    trows = [{"tool": t, "tokens": round(v), "share_pct": round(100 * v / tt, 1)} for t, v in tool_tok.most_common()]
    with open(os.path.join(OUT, "profile_tools" + suffix + ".csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(trows[0]), lineterminator="\n"); w.writeheader(); w.writerows(trows)
    cls = collections.Counter()
    for r in rows:
        cls[r["class"]] += r["tokens"]
    over = [r["prompt_tokens"] for r in reqs]
    summ = {
        "source": "docs/evaluation/01A-174/evidence/campaign2/*-steps.json",
        "counting_method": method,
        "single_turn_requests": n_single, "over_limit_requests": len(reqs),
        "share_over_limit_pct": round(100 * len(reqs) / n_single, 1),
        "runs": len({r["run_id"] for r in reqs}), "questions": len({r["question_id"] for r in reqs}),
        "by_category": dict(collections.Counter(r["category"] for r in reqs)),
        "by_round": dict(collections.Counter(r["round"] for r in reqs)),
        "median_prompt_tokens_over_limit": statistics.median(over), "max_prompt_tokens": max(over),
        "mean_prompt_tokens_over_limit": round(statistics.mean(over)),
        "excess_over_limit_tokens": sum(o - LIMIT for o in over),
        "tool_result_tokens_recorded": recorded_total,
        "tool_result_tokens_counted": tokenized_total if count else None,
        "tool_share_pct": {r["tool"]: r["share_pct"] for r in trows},
        "class_share_of_field_tokens_pct": {k: round(100 * v / tot_f, 1) for k, v in cls.most_common()},
        "keys_punctuation_share_pct": round(100 * keys_tok / (tt or 1), 1),
    }
    json.dump(summ, open(os.path.join(OUT, "profile_summary" + suffix + ".json"), "w", encoding="utf-8"), indent=2)
    with open(os.path.join(OUT, "profile_summary" + suffix + ".json"), "a", encoding="utf-8") as fh:
        fh.write("\n")
    print(json.dumps(summ, indent=2)); print()
    for r in trows: print(r)
    print()
    for r in rows[:8]: print(r)


main(sys.argv[1:])
