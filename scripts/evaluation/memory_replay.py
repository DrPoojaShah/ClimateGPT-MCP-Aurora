"""Offline replay of the conversation memory on stored multi-turn runs (01A-221).

Reads step files written by scripts/integration/climategpt_mcp_nl.py with
--steps-out. For every model request of every stored multi-turn MCP run it
rebuilds two things from the recorded conversation: the request as it was sent
(the whole conversation so far) and the bounded request view of
scripts/integration/conversation_memory.py. It then reports:

* prompt tokens before (as the server counted them) and after (the view,
  rendered with the model's chat template and counted with its tokenizer),
  with the maximum;
* that no earlier turn's tool result is in a view, and that no tool-call ID is
  left without its result or its call;
* for the multi-turn bank cases, whether the facts the follow-up question needs
  are in the ledger.

It sends no request, calls no tool and never reads expected answers: the only
inputs are the recorded messages, the tool schemas and the token usage.

A replay is a projection. It shows what the stored conversations would have
cost with the memory on; it does not show how the model answers with it.

  python3 -m scripts.evaluation.memory_replay \\
    --steps docs/evaluation/01A-169/dry-run-mcp-2026-10-27-steps.json \\
            docs/evaluation/01A-223/01A-223-mcp-20261103-steps.json \\
    --tokenizer ~/01A-220-tokenizer/tokenizer.json \\
    --chat-template ~/01A-220-tokenizer/tokenizer_config.json \\
    --out OUT_DIR

Without the tokenizer files the "after" column is an estimate (the server's
count scaled by the characters of the two requests) and is labelled as one.
"""

import argparse
import csv
import json
import os
import statistics

from scripts.evaluation.token_profile import (
    jtext,
    load_template,
    load_tokenizer,
    round_ends,
    schema_text,
)
from scripts.integration import conversation_memory as memory

# What each follow-up question needs from the earlier turn(s). Written by hand
# from the wording of the 14 conversations (docs/evaluation/01A-169/README.md),
# not from expected answers: a place, a parameter or a period that the user
# refers to with "that", "there", "the two", "the same day" and so on. Every
# entry must match one ledger fact that has a value.
FOLLOW_UP_NEEDS = {
    "B048": [{"place": "Fairfax", "parameter": "PVOUT", "unit": "kWh/kWp/day"}],
    "B068": [
        {"place": "New Delhi", "period": "2001"},
        {"place": "New Delhi", "period": "2011"},
    ],
    "B251": [{"place": "Norfolk", "parameter": "PVOUT", "unit": "kWh/kWp/day"}],
    "B252": [{"place": "Phoenix", "parameter": "PVOUT", "unit": "kWh/kWp/day"}],
    "B253": [
        {"place": "Madrid", "parameter": "PVOUT", "unit": "kWh/kWp/day"},
        {"place": "Berlin", "parameter": "PVOUT", "unit": "kWh/kWp/day"},
    ],
    "B254": [
        {"place": "Richmond", "parameter": "PVOUT", "unit": "kWh/kWp/day"},
        {"place": "Roanoke", "parameter": "PVOUT", "unit": "kWh/kWp/day"},
        {"place": "Blacksburg", "parameter": "PVOUT", "unit": "kWh/kWp/day"},
    ],
    "B255": [{"place": "Sydney", "period": "2020-01-15"}],
    "B256": [{"place": "Phoenix", "period": "2023-07-26", "statistic": "highest"}],
    "B257": [{"place": "Fairfax", "period": "2011-2020"}],
    "B258": [
        {"place": "Riyadh", "parameter": "T2M", "period": "2001"},
        {"place": "Riyadh", "parameter": "T2M", "period": "2011"},
    ],
    "B259": [{"place": "Nairobi", "period": "2015-2020"}],
    "B260": [{"place": "Seattle", "parameter": "PVOUT", "unit": "kWh/kWp/day"}],
    "B261": [{"place": "Charlottesville", "parameter": "PVOUT"}],
    "B262": [{"place": "Calama", "parameter": "PVOUT", "unit": "kWh/kWp/day"}],
}


def need_met(need, facts):
    """True when one fact with a value matches every key of `need`."""
    for fact in facts:
        if fact.get("value") is None:
            continue
        if need.get("unit") and fact.get("unit") != need["unit"]:
            continue
        if all(
            need[key] in str(fact.get(key) or "")
            for key in ("place", "parameter", "period", "statistic")
            if key in need
        ):
            return True
    return False


def need_text(need):
    return ", ".join("%s %s" % (k, v) for k, v in need.items())


def _characters(messages, schemas):
    total = len(schemas)
    for message in messages:
        total += len(message.get("content") or "")
        if message.get("tool_calls"):
            total += len(jtext(message["tool_calls"]))
    return total


def _turn_of(messages):
    return sum(m["role"] == "user" for m in messages)


def replay_record(record, tools, config, count=None, render=None):
    """One stored run -> (rows, checks). `rows` has one dict per model request."""
    messages = record["context"]["messages"]
    rounds = record["step_5_tool_selection"].get("rounds", [])
    schemas = "".join("\n" + schema_text(tool) for tool in tools)
    rows = []
    problems = []
    for index, end in enumerate(round_ends(messages, len(rounds))):
        sent = messages[:end]
        view = memory.build_view(sent, config)
        turn = _turn_of(sent)
        server = (rounds[index].get("tokens") or {}).get("prompt_tokens")
        before_local = after = schema_tokens = result_tokens = ledger_tokens = None
        method = "tokenizer"
        if count and render:
            before_local = count(render(sent, tools))
            after = count(render(view.messages, tools))
            schema_tokens = count(schemas)
            result_tokens = sum(
                count(m.get("content") or "")
                for m in view.messages
                if m["role"] == "tool"
            )
            ledger_tokens = count((view.ledger or {}).get("text") or "")
        elif server is not None:
            method = "estimate"
            after = round(
                server
                * _characters(view.messages, schemas)
                / max(_characters(sent, schemas), 1)
            )
        # earlier turns' tool results must not be in the view
        current = max(i for i, m in enumerate(sent) if m["role"] == "user")
        resent = [
            origin
            for message, origin in zip(view.messages, view.source_index)
            if message["role"] == "tool" and origin is not None and origin < current
        ]
        unpaired = memory.unpaired_tool_call_ids(view.messages)
        if resent:
            problems.append("request %d resends an earlier tool result" % (index + 1))
        if unpaired["calls_without_result"] or unpaired["results_without_call"]:
            problems.append("request %d has an unpaired tool-call ID" % (index + 1))
        rows.append(
            {
                "question_id": record["question_id"],
                "repeat": record.get("repeat"),
                "request": index + 1,
                "turn": turn,
                "follow_up_turn": turn > 1,
                "prompt_tokens_server": server,
                "prompt_tokens_before_local": before_local,
                "prompt_tokens_after": after,
                "after_tool_schemas": schema_tokens,
                "after_current_turn_tool_results": result_tokens,
                "after_ledger": ledger_tokens,
                "first_request_of_turn": sent[-1]["role"] == "user",
                "method": method,
                "audit_messages": len(sent),
                "messages_sent": len(view.messages),
                "earlier_tool_results_not_resent": view.info.get(
                    "earlier_tool_results_not_resent", 0
                ),
                "ledger_facts": view.info.get("ledger_facts", 0),
                "ledger_chars": view.info.get("ledger_chars", 0),
            }
        )
    # the ledger of the last (graded) turn, and what the follow-up needs from it
    last = memory.build_view(messages, config)
    whole = memory.build_ledger(messages, config)  # with every earlier user turn
    needs = FOLLOW_UP_NEEDS.get(record["question_id"])
    checks = {
        "question_id": record["question_id"],
        "repeat": record.get("repeat"),
        "user_turns": _turn_of(messages),
        "ledger_text": (last.ledger or {}).get("text"),
        "facts": len(whole["facts"]),
        "needs": None,
        "problems": problems,
    }
    if needs is not None:
        checks["needs"] = [
            {"need": need_text(need), "present": need_met(need, whole["facts"])}
            for need in needs
        ]
    return rows, checks


def _label(path):
    """The folder and the file name, enough to tell the stored runs apart."""
    path = os.path.normpath(path).replace(os.sep, "/")
    marker = "docs/evaluation/"
    if marker in path:
        return path.split(marker, 1)[1]
    return "/".join(path.split("/")[-2:])


def replay_file(path, config, count=None, render=None):
    document = json.load(open(path, encoding="utf-8"))
    run = document["run"]
    tools = run.get("tools_sent") or []
    rows, checks = [], []
    if run.get("mode") != "mcp":
        return rows, checks
    for record in document["records"]:
        context = record.get("context") or {}
        messages = context.get("messages") or []
        if _turn_of(messages) < 2:
            continue
        record_rows, record_checks = replay_record(record, tools, config, count, render)
        for row in record_rows:
            row["file"] = _label(path)
        record_checks["file"] = _label(path)
        rows += record_rows
        checks.append(record_checks)
    return rows, checks


def _stats(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    return {
        "n": len(values),
        "median": statistics.median(values),
        "max": max(values),
    }


def summary_lines(rows, checks, method, config):
    lines = [
        "# 01A-221 conversation memory: replay on stored multi-turn runs\n",
        "A replay, not a live result: the stored conversations are rebuilt offline "
        "and the request view of each stored request is counted. No request was "
        "sent and no tool was called.\n",
        "Counting method for the view: %s. Memory version %s; dialogue window %d "
        "completed turn(s); at most %d facts.\n"
        % (
            (
                "the model's chat template and tokenizer (the pinned 01A-220 files)"
                if method == "tokenizer"
                else "ESTIMATE, no tokenizer supplied (the server's count scaled by "
                "the characters of the two requests)"
            ),
            memory.VERSION,
            config.dialogue_turns,
            config.max_facts,
        ),
    ]
    files = sorted({row["file"] for row in rows})
    lines += [
        "## Prompt tokens before and after\n",
        "| Stored run | Requests | Before: max | After: max | Before: median | "
        "After: median |",
        "|---|---|---|---|---|---|",
    ]

    def table_row(label, selected):
        before = _stats([r["prompt_tokens_server"] for r in selected])
        after = _stats([r["prompt_tokens_after"] for r in selected])
        if not before or not after:
            return "| %s | 0 | | | | |" % label
        return "| %s | %d | %s | %s | %s | %s |" % (
            label,
            before["n"],
            format(before["max"], ","),
            format(after["max"], ","),
            format(round(before["median"]), ","),
            format(round(after["median"]), ","),
        )

    for name in files:
        selected = [r for r in rows if r["file"] == name]
        lines.append(table_row("`%s`, all requests" % name, selected))
        follow = [r for r in selected if r["follow_up_turn"]]
        lines.append(table_row("`%s`, follow-up turns only" % name, follow))
        lines.append(
            table_row(
                "`%s`, first request of a follow-up turn" % name,
                [r for r in follow if r["first_request_of_turn"]],
            )
        )
    lines += [
        "",
        "The first turn of a conversation is not changed by the memory (there is "
        "nothing to remember yet), so its requests cost the same before and after. "
        "The memory acts on the follow-up turns.\n",
    ]
    largest = max(
        (r for r in rows if r["prompt_tokens_after"] is not None),
        key=lambda r: r["prompt_tokens_after"],
        default=None,
    )
    if largest and largest["after_tool_schemas"] is not None:
        lines.append(
            "What the largest request after the change is made of (%s, %s, request "
            "%d, %s tokens): tool schemas %s, tool results of the current turn %s, "
            "fact ledger %s. The memory does not shorten the tool schemas or the "
            "current turn's tool results.\n"
            % (
                largest["file"],
                largest["question_id"],
                largest["request"],
                format(largest["prompt_tokens_after"], ","),
                format(largest["after_tool_schemas"], ","),
                format(largest["after_current_turn_tool_results"], ","),
                format(largest["after_ledger"], ","),
            )
        )
    ledger = _stats([r["after_ledger"] for r in rows if r["follow_up_turn"]])
    if ledger:
        lines.append(
            "Size of the fact ledger in the follow-up turns: median %d tokens, "
            "largest %d.\n" % (round(ledger["median"]), ledger["max"])
        )
    exact = [
        r["prompt_tokens_before_local"] - r["prompt_tokens_server"]
        for r in rows
        if r["prompt_tokens_before_local"] is not None
        and r["prompt_tokens_server"] is not None
    ]
    if exact:
        lines.append(
            "Check of the counting: the request as sent, rendered and counted "
            "locally, minus the server's prompt tokens, over %d requests: min %d, "
            "max %d, exact in %d.\n"
            % (len(exact), min(exact), max(exact), sum(d == 0 for d in exact))
        )
    lines += [
        "## Per conversation (largest request)\n",
        "| Stored run | Question | User turns | Requests | Before: max | After: max | "
        "After: max in follow-up turns | Tool results not resent (last request) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for check in checks:
        selected = [
            r
            for r in rows
            if r["file"] == check["file"]
            and r["question_id"] == check["question_id"]
            and r["repeat"] == check["repeat"]
        ]
        before = _stats([r["prompt_tokens_server"] for r in selected])
        after = _stats([r["prompt_tokens_after"] for r in selected])
        follow = _stats(
            [r["prompt_tokens_after"] for r in selected if r["follow_up_turn"]]
        )
        lines.append(
            "| `%s` | %s | %d | %d | %s | %s | %s | %d |"
            % (
                check["file"],
                check["question_id"],
                check["user_turns"],
                len(selected),
                format(before["max"], ",") if before else "",
                format(after["max"], ",") if after else "",
                format(follow["max"], ",") if follow else "",
                selected[-1]["earlier_tool_results_not_resent"] if selected else 0,
            )
        )
    problems = [
        "%s %s: %s" % (c["file"], c["question_id"], p)
        for c in checks
        for p in c["problems"]
    ]
    lines += [
        "",
        "## Checks on every stored request\n",
        "* Requests replayed: %d, in %d stored runs." % (len(rows), len(checks)),
        "* Requests whose view resends an earlier turn's tool result, or leaves a "
        "tool-call ID without its result or its call: %d." % len(problems),
    ]
    lines += ["  * " + p for p in problems]
    lines += [
        "",
        "## Facts needed by the follow-up question\n",
        "What each follow-up needs was written by hand from the wording of the "
        "conversation (`FOLLOW_UP_NEEDS` in `scripts/evaluation/memory_replay.py`), "
        "not from the expected answers. A need is met when one ledger fact with a "
        "value matches it.\n",
        "| Stored run | Question | Facts in the ledger | Needs met | Missing |",
        "|---|---|---|---|---|",
    ]
    for check in checks:
        needs = check["needs"]
        if needs is None:
            lines.append(
                "| `%s` | %s | %d | not a bank multi-turn case | |"
                % (check["file"], check["question_id"], check["facts"])
            )
            continue
        missing = [n["need"] for n in needs if not n["present"]]
        lines.append(
            "| `%s` | %s | %d | %d of %d | %s |"
            % (
                check["file"],
                check["question_id"],
                check["facts"],
                len(needs) - len(missing),
                len(needs),
                "; ".join(missing),
            )
        )
    lines += ["", "## The ledgers of B253 and B256\n"]
    shown = set()
    for check in checks:
        key = (check["file"], check["question_id"])
        if key in shown:
            continue  # one repeat per stored run is enough
        if check["question_id"] in ("B253", "B256") and check["ledger_text"]:
            shown.add(key)
            lines += [
                "`%s`, %s, as sent in the last turn:\n"
                % (check["file"], check["question_id"]),
                "```text",
                check["ledger_text"],
                "```",
                "",
            ]
    return lines


def result_section(rows, checks, method):
    """The short result table for the README of the task (generated, not typed)."""

    def top(selected, key="prompt_tokens_after"):
        values = [r[key] for r in selected if r[key] is not None]
        return format(max(values), ",") if values else ""

    lines = [
        "Counting method for the view: %s.\n"
        % (
            "the pinned 01A-220 tokenizer and chat template"
            if method == "tokenizer"
            else "**estimate, no tokenizer supplied**"
        ),
        "| Stored run | Conversations | Requests | Largest request before | Largest "
        "request after | Follow-up turns: before | Follow-up turns: after | First "
        "request of a follow-up turn: after |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name in sorted({r["file"] for r in rows}):
        selected = [r for r in rows if r["file"] == name]
        follow = [r for r in selected if r["follow_up_turn"]]
        first = [r for r in follow if r["first_request_of_turn"]]
        lines.append(
            "| `%s` | %d | %d | %s | %s | %s | %s | %s |"
            % (
                name,
                sum(c["file"] == name for c in checks),
                len(selected),
                top(selected, "prompt_tokens_server"),
                top(selected),
                top(follow, "prompt_tokens_server"),
                top(follow),
                top(first),
            )
        )
    ledger = _stats([r["after_ledger"] for r in rows if r["follow_up_turn"]])
    schemas = _stats([r["after_tool_schemas"] for r in rows])
    notes = []
    for name in sorted({r["file"] for r in rows}):
        follow = [
            r
            for r in rows
            if r["file"] == name
            and r["follow_up_turn"]
            and r["after_tool_schemas"] is not None
        ]
        first = [r for r in follow if r["first_request_of_turn"]]
        if not follow or not first:
            continue
        top_row = max(follow, key=lambda r: r["prompt_tokens_after"])
        own = [r["prompt_tokens_after"] - r["after_tool_schemas"] for r in first]
        before = sum(r["prompt_tokens_server"] for r in follow)
        after = sum(r["prompt_tokens_after"] for r in follow)
        notes.append(
            "* `%s`: all follow-up requests together go from %s to %s prompt tokens "
            "(%d %% less). The largest follow-up request after the change (%s, %s "
            "tokens) is made of %s tokens of tool schemas, %s of the current turn's "
            "tool results, and %s of everything else. In the first request of a "
            "follow-up turn, everything except the tool schemas is %d tokens at the "
            "median and %s at most."
            % (
                name,
                format(before, ","),
                format(after, ","),
                round(100 * (1 - after / before)),
                top_row["question_id"],
                format(top_row["prompt_tokens_after"], ","),
                format(top_row["after_tool_schemas"], ","),
                format(top_row["after_current_turn_tool_results"], ","),
                format(
                    top_row["prompt_tokens_after"]
                    - top_row["after_tool_schemas"]
                    - top_row["after_current_turn_tool_results"],
                    ",",
                ),
                round(statistics.median(own)),
                format(max(own), ","),
            )
        )
    if notes:
        notes.append("")
    if schemas:
        notes.append(
            "The tool schemas are %s to %s tokens of every request in these runs."
            % (
                format(min(r["after_tool_schemas"] for r in rows), ","),
                format(schemas["max"], ","),
            )
        )
    if ledger:
        notes.append(
            "The fact ledger is %d tokens at the median and %d at most."
            % (round(ledger["median"]), ledger["max"])
        )
    problems = sum(bool(c["problems"]) for c in checks)
    with_needs = [c for c in checks if c["needs"]]
    met = sum(all(n["present"] for n in c["needs"]) for c in with_needs)
    notes.append(
        "Views that resend an earlier tool result or leave a tool-call ID "
        "unpaired: %d of %d requests." % (problems, len(rows))
    )
    notes.append(
        "Stored conversations whose ledger holds every fact the follow-up needs: "
        "%d of %d." % (met, len(with_needs))
    )
    return lines + [""] + notes


FIELDS = [
    "file",
    "question_id",
    "repeat",
    "request",
    "turn",
    "follow_up_turn",
    "prompt_tokens_server",
    "prompt_tokens_before_local",
    "prompt_tokens_after",
    "after_tool_schemas",
    "after_current_turn_tool_results",
    "after_ledger",
    "first_request_of_turn",
    "method",
    "audit_messages",
    "messages_sent",
    "earlier_tool_results_not_resent",
    "ledger_facts",
    "ledger_chars",
]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--steps", nargs="+", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--tokenizer")
    parser.add_argument("--chat-template")
    parser.add_argument(
        "--dialogue-turns", type=int, default=memory.DEFAULT_DIALOGUE_TURNS
    )
    parser.add_argument("--max-facts", type=int, default=memory.DEFAULT_MAX_FACTS)
    args = parser.parse_args(argv)
    if bool(args.tokenizer) != bool(args.chat_template):
        parser.error("--tokenizer and --chat-template must be supplied together")
    count = load_tokenizer(args.tokenizer)
    template = load_template(args.chat_template) if args.chat_template else None
    config = memory.MemoryConfig(
        dialogue_turns=args.dialogue_turns, max_facts=args.max_facts
    )
    rows, checks = [], []
    for path in args.steps:
        file_rows, file_checks = replay_file(path, config, count, template)
        rows += file_rows
        checks += file_checks
    if not rows:
        parser.error("no stored multi-turn MCP run in these step files")
    method = "tokenizer" if count else "estimate"
    os.makedirs(args.out, exist_ok=True)
    with open(
        os.path.join(args.out, "memory-replay-requests.csv"),
        "w",
        newline="",
        encoding="utf-8",
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    lines = summary_lines(rows, checks, method, config)
    while lines and not lines[-1]:
        lines.pop()  # no blank line at the end of the file
    with open(
        os.path.join(args.out, "memory-replay-summary.md"), "w", encoding="utf-8"
    ) as handle:
        handle.write("\n".join(lines) + "\n")
    with open(
        os.path.join(args.out, "memory-replay-result-section.md"),
        "w",
        encoding="utf-8",
    ) as handle:
        handle.write("\n".join(result_section(rows, checks, method)) + "\n")
    unmet = [
        "%s %s" % (c["file"], c["question_id"])
        for c in checks
        if c["needs"] and not all(n["present"] for n in c["needs"])
    ]
    problems = [c for c in checks if c["problems"]]
    after = [r["prompt_tokens_after"] for r in rows if r["prompt_tokens_after"]]
    before = [r["prompt_tokens_server"] for r in rows if r["prompt_tokens_server"]]
    print(
        "replayed %d requests in %d runs (%s); prompt tokens max before %s, after %s; "
        "views with a resent result or an unpaired ID: %d; cases with a missing "
        "fact: %d%s"
        % (
            len(rows),
            len(checks),
            method,
            max(before) if before else "n/a",
            max(after) if after else "n/a",
            len(problems),
            len(unmet),
            " (" + ", ".join(unmet) + ")" if unmet else "",
        )
    )
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
