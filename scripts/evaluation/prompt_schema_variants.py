"""Prompt and schema variants: offline token replay and the live comparison.

Draft card "Optimise the System Prompt and Tool Schemas, and Give the Model
Today's Date" (partner meeting, 10 November 2026). It follows the same
method as the 01A-178 measured loop (one element changes per version, and
each version is compared with the control) but is separate from it: it uses
none of 01A-178's files, data or scripts, and keeps its own change log.

Variants (each is one change; ``all`` is every change together):

    frozen          control: the Campaign 1 prompt, descriptions and results
    date            today's date (UTC) in the system prompt
    wording         system prompt names both tool families
    qualifications  fixed qualifications in the tool descriptions, not in results
    schema          shorter tool descriptions and schemas
    results         compact results (no empty fields or repeated fixed notes)

``replay`` (offline, sends no request). Every model request of a stored run
(``--steps`` file written by the runner with ``--steps-out``) is rebuilt under
each variant: the system prompt is replaced, the tool descriptions and schemas
are read from the server under the variant's settings, and every stored tool
call is executed again on the local server so its result has the variant's
format. The model's own messages are kept as stored. Each rebuilt request is
rendered with the model's chat template and counted with its tokenizer, as in
01A-220. This measures prompt tokens per request before and after each step.
It cannot measure answer quality: the model was not asked again.

``compare`` (offline, reads evidence of live runs). For each variant: prompt
tokens, answer pass, tool pass, runtime, and the questions that changed from
fail to pass or pass to fail against the control, with a row for this card's
change log. A relative-date run passes only if it also asked for the expected
dates, scored against the bank resolved for its own run date. No decision is
given unless the control and the variant were made with their own settings
and hold every intended question with the intended number of graded runs. Live runs are made with
scripts/evaluation/run_prompt_schema_variants.sh, only after Campaign 2.

``args`` and ``env`` print the runner arguments and the server settings of one
variant (used by the run script).

    python -m scripts.evaluation.prompt_schema_variants replay \\
        --tokenizer ~/01A-220-tokenizer/tokenizer.json \\
        --chat-template ~/01A-220-tokenizer/tokenizer_config.json --out OUT_DIR
    python -m scripts.evaluation.prompt_schema_variants compare --runs RUN_DIR \\
        --ids-file IDS.txt --repeats 3 --out OUT_DIR
"""

import argparse
import asyncio
import collections
import contextlib
import csv
import dataclasses
import datetime as dt
import hashlib
import json
import os
import statistics
import sys
from pathlib import Path

from scripts.evaluation import relative_dates
from scripts.evaluation.token_profile import pct, round_ends
from scripts.integration import climategpt_mcp_nl as runner
from scripts.integration.token_budget import (
    PINNED_CHAT_TEMPLATE_SHA256,
    PINNED_TOKENIZER_SHA256,
    count_request,
    load_chat_template,
    load_tokenizer,
    sha256_file,
)
from src.mcp import model_facing

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STEPS = ROOT / "docs/evaluation/01A-223/01A-223-mcp-20261103-steps.json"
# This card's own change log, a separate file: nothing here reads or writes
# docs/mcp/01A-178-metadata-iterations/, so this branch cannot conflict with
# 01A-178's pull requests. Its rows have the 01A-229- prefix and the columns
# of the 01A-178 change log with the token columns of its pull request #143,
# so they can be appended there as one block once that is merged.
CHANGELOG = (
    ROOT
    / "docs/evaluation/archive/system-prompt-date-schema-optimisation"
    / "variant-changelog.csv"
)
CHANGELOG_FIELDS = (
    "version,date,commit,element,change,failure_pattern,questions_targeted,"
    "fail_to_pass,pass_to_fail,first_request_tokens_before,"
    "first_request_tokens_after,median_result_tokens_before,"
    "median_result_tokens_after,decision,evidence_file"
).split(",")
CONTROL = "frozen"
RELATIVE = "relative"


@dataclasses.dataclass(frozen=True)
class Variant:
    name: str
    version: str  # label in this card's change log (variant-changelog.csv)
    element: str
    change: str
    prompt_version: str = runner.PROMPT_VERSION_FROZEN
    prompt_date: str = runner.PROMPT_DATE_OFF
    descriptions: str = model_facing.FROZEN
    qualifications: str = model_facing.IN_RESULT
    result_format: str = model_facing.FROZEN

    def runner_args(self):
        return [
            "--system-prompt-version",
            self.prompt_version,
            "--system-prompt-date",
            self.prompt_date,
            # The control uses no variant; its settings are recorded on request.
            "--record-variant-settings",
        ]

    def server_env(self):
        return {
            model_facing.DESCRIPTIONS_ENV: self.descriptions,
            model_facing.QUALIFICATIONS_ENV: self.qualifications,
            model_facing.RESULT_FORMAT_ENV: self.result_format,
        }

    def prompts(self, run_date):
        dated = self.prompt_date == runner.PROMPT_DATE_RUN
        return runner.system_prompts(self.prompt_version, run_date if dated else None)


_DATE = {"prompt_date": runner.PROMPT_DATE_RUN}
_WORDING = {"prompt_version": runner.PROMPT_VERSION_BOTH_FAMILIES}
_QUALIFICATIONS = {"qualifications": model_facing.IN_DESCRIPTION}
_SCHEMA = {"descriptions": model_facing.SHORT_V1}
_RESULTS = {"result_format": model_facing.COMPACT_V1}

SINGLE = [
    Variant(
        CONTROL,
        "",
        "none",
        "Control: frozen Campaign 1 system prompt, tool descriptions and results",
    ),
    Variant(
        "date",
        "01A-229-v2.1-date",
        "system prompt",
        "System prompt ends with today's date (UTC, ISO), read once from the "
        "run clock and the same in every request of the run",
        **_DATE,
    ),
    Variant(
        "wording",
        "01A-229-v2.2-prompt-wording",
        "system prompt",
        "System prompt names both tool families (Global Solar Atlas and NASA "
        "POWER) instead of the Global Solar Atlas tools only",
        **_WORDING,
    ),
    Variant(
        "qualifications",
        "01A-229-v2.3-qualifications-in-descriptions",
        "tool description; tool-output format",
        "Fixed qualification sentences removed from every successful result "
        "and stated once in the tool description; result-specific caveats "
        "stay in the result",
        **_QUALIFICATIONS,
    ),
    Variant(
        "schema",
        "01A-229-v2.4-short-schemas",
        "tool description",
        "Shorter tool and parameter descriptions (no worked examples or "
        "result-layout text) and no schema title keys; constraints unchanged",
        **_SCHEMA,
    ),
    Variant(
        "results",
        "01A-229-v2.5-compact-results",
        "tool-output format",
        "Compact results: null and empty fields, fixed reconstruction notes "
        "and repeated provenance removed; daily rows give constant fields once",
        **_RESULTS,
    ),
]
# The same changes added one after another, to show the effect of each step.
CUMULATIVE = [
    Variant("step-1-date", "", "cumulative", "date", **_DATE),
    Variant("step-2-wording", "", "cumulative", "+ wording", **_DATE, **_WORDING),
    Variant(
        "step-3-qualifications",
        "",
        "cumulative",
        "+ qualifications in descriptions",
        **_DATE,
        **_WORDING,
        **_QUALIFICATIONS,
    ),
    Variant(
        "step-4-schema",
        "",
        "cumulative",
        "+ short schemas",
        **_DATE,
        **_WORDING,
        **_QUALIFICATIONS,
        **_SCHEMA,
    ),
    Variant(
        "all",
        "01A-229-v2-all",
        "system prompt; tool description; tool-output format",
        "All five changes together (date, wording, qualifications in "
        "descriptions, short schemas, compact results)",
        **_DATE,
        **_WORDING,
        **_QUALIFICATIONS,
        **_SCHEMA,
        **_RESULTS,
    ),
]
VARIANTS = {v.name: v for v in SINGLE + CUMULATIVE}
# The versions run live: each single change and all of them together.
LIVE = [v.name for v in SINGLE] + ["all"]


# --------------------------------------------------------------------------- #
# Offline token replay
# --------------------------------------------------------------------------- #


@contextlib.contextmanager
def server_settings(variant):
    """The in-process server under one variant's settings; restored after."""
    saved = {name: os.environ.get(name) for name in model_facing.ENVIRONMENT}
    os.environ.update(variant.server_env())
    try:
        yield
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


class LocalServer:
    """Tool listings and tool results of the in-process MCP server, cached."""

    def __init__(self):
        from src.mcp.server import server

        self.server = server
        self.loop = asyncio.new_event_loop()
        self.tools = {}
        self.results = {}
        self.executed = 0

    def close(self):
        self.loop.close()

    def _key(self, variant):
        return _canonical(variant.server_env())

    def openai_tools(self, variant):
        key = self._key(variant)
        if key not in self.tools:
            with server_settings(variant):
                listed = self.loop.run_until_complete(self.server.list_tools())
            self.tools[key] = runner.openai_tools(
                [
                    {
                        "name": t.name,
                        "description": t.description,
                        "input_schema": t.input_schema,
                    }
                    for t in listed
                ]
            )
        return self.tools[key]

    def result_text(self, variant, name, arguments):
        """The tool message content the runner would send for this call."""
        key = (self._key(variant), name, _canonical(arguments))
        if key not in self.results:
            with server_settings(variant):
                result = self.loop.run_until_complete(
                    self.server.call_tool(name, arguments)
                )
            self.executed += 1
            self.results[key] = json.dumps(
                runner._mcp_payload(result), separators=(",", ":")
            )
        return self.results[key]


def stored_requests(steps):
    """Every model request of a steps file: its messages and stored usage."""
    for record in steps["records"]:
        messages = record["context"]["messages"]
        rounds = record["step_5_tool_selection"].get("rounds", [])
        calls = {}
        for message in messages:
            for call in message.get("tool_calls") or []:
                arguments = call["function"].get("arguments")
                if isinstance(arguments, str):
                    arguments = json.loads(arguments or "{}")
                calls[call["id"]] = (call["function"]["name"], arguments)
        for index, end in enumerate(round_ends(messages, len(rounds))):
            yield {
                "question": record["question_id"],
                "repeat": record.get("repeat"),
                "round": rounds[index]["round"],
                "messages": messages[:end],
                "calls": calls,
                "stored_prompt_tokens": (rounds[index].get("tokens") or {}).get(
                    "prompt_tokens"
                ),
            }


def rebuild(request, variant, server, run_date, mode=runner.MODE_MCP):
    """The payload of one stored request as this variant would send it."""
    prompts = variant.prompts(run_date)
    messages = []
    for message in request["messages"]:
        message = dict(message)
        if message["role"] == "system":
            message["content"] = prompts[mode]
        elif message["role"] == "tool" and message.get("tool_call_id") in (
            request["calls"]
        ):
            name, arguments = request["calls"][message["tool_call_id"]]
            message["content"] = server.result_text(variant, name, arguments)
        messages.append(message)
    return {"messages": messages, "tools": server.openai_tools(variant)}


def _numbers(values):
    values = [v for v in values if v is not None]
    if not values:
        return {"requests": 0}
    return {
        "requests": len(values),
        "total": sum(values),
        "mean": round(statistics.fmean(values), 1),
        "median": statistics.median(values),
        "p95": round(pct(values, 95), 1),
        "max": max(values),
    }


def replay(steps, count_tokens, render_chat, run_date, variants=None, server=None):
    """Token counts of every stored request under every variant. Offline."""
    variants = [VARIANTS[name] for name in (variants or VARIANTS)]
    owned = server is None
    server = server or LocalServer()
    rows = []
    try:
        for request in stored_requests(steps):
            row = {
                "question": request["question"],
                "repeat": request["repeat"],
                "round": request["round"],
                "tool_results": sum(m["role"] == "tool" for m in request["messages"]),
                "stored_prompt_tokens": request["stored_prompt_tokens"],
                "tokens": {},
                "components": {},
            }
            for variant in variants:
                payload = rebuild(request, variant, server, run_date)
                counted = count_request(payload, count_tokens, render_chat)
                parts = counted["components"]
                row["tokens"][variant.name] = counted["prompt_tokens_local"]
                row["components"][variant.name] = {
                    "system_prompt": parts["system_prompt"],
                    "tool_schemas": sum(parts["tool_schemas"].values()),
                    "tool_results": parts["tool_results"],
                }
            rows.append(row)
    finally:
        if owned:
            server.close()

    summary = {}
    for variant in variants:
        name = variant.name
        tokens = [row["tokens"][name] for row in rows]
        entry = _numbers(tokens)
        entry["settings"] = {
            "system_prompt_version": variant.prompt_version,
            "system_prompt_date": variant.prompt_date,
            **variant.server_env(),
        }
        entry["change"] = variant.change
        entry["median_by_component"] = {
            part: statistics.median(row["components"][name][part] for row in rows)
            for part in ("system_prompt", "tool_schemas")
        }
        carrying = [row for row in rows if row["tool_results"]]
        entry["requests_with_tool_results"] = _numbers(
            [row["tokens"][name] for row in carrying]
        )
        entry["requests_with_tool_results"]["median_tool_result_tokens"] = (
            statistics.median(
                row["components"][name]["tool_results"] for row in carrying
            )
            if carrying
            else None
        )
        entry["requests_without_tool_results"] = _numbers(
            [row["tokens"][name] for row in rows if not row["tool_results"]]
        )
        summary[name] = entry
    if CONTROL in summary and rows:
        base = summary[CONTROL]
        for name, entry in summary.items():
            entry["vs_frozen"] = {
                "total": entry["total"] - base["total"],
                "total_percent": round(
                    100 * (entry["total"] - base["total"]) / base["total"], 2
                ),
                "median": entry["median"] - base["median"],
                "requests_higher": sum(
                    row["tokens"][name] > row["tokens"][CONTROL] for row in rows
                ),
                "requests_lower": sum(
                    row["tokens"][name] < row["tokens"][CONTROL] for row in rows
                ),
            }
    stored = [row for row in rows if row["stored_prompt_tokens"] is not None]
    check = {"requests_with_stored_count": len(stored)}
    if CONTROL in summary:
        first = [row for row in stored if not row["tool_results"]]
        check.update(
            first_requests=len(first),
            first_requests_equal_to_server_count=sum(
                row["tokens"][CONTROL] == row["stored_prompt_tokens"] for row in first
            ),
            all_requests_equal_to_server_count=sum(
                row["tokens"][CONTROL] == row["stored_prompt_tokens"] for row in stored
            ),
            stored_total=sum(row["stored_prompt_tokens"] for row in stored),
        )
    return {
        "variants": summary,
        "frozen_replay_against_server_counts": check,
        "tool_calls_executed_locally": server.executed,
        "requests": rows,
    }


def replay_markdown(result, header):
    lines = [
        "| Variant | Requests | Total prompt tokens | vs frozen | Median per "
        "request | Median, no tool result | Median, with tool results | "
        "Median tool-result tokens | System prompt | Tool schemas |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, entry in result["variants"].items():
        versus = entry.get("vs_frozen")
        lines.append(
            "| `%s` | %d | %s | %s | %s | %s | %s | %s | %s | %s |"
            % (
                name,
                entry["requests"],
                format(entry["total"], ","),
                (
                    "%+d (%+.2f %%)" % (versus["total"], versus["total_percent"])
                    if versus
                    else ""
                ),
                entry["median"],
                entry["requests_without_tool_results"].get("median", ""),
                entry["requests_with_tool_results"].get("median", ""),
                entry["requests_with_tool_results"]["median_tool_result_tokens"],
                entry["median_by_component"]["system_prompt"],
                entry["median_by_component"]["tool_schemas"],
            )
        )
    return "\n".join(header + [""] + lines) + "\n"


def write_replay(out, result, settings):
    out.mkdir(parents=True, exist_ok=True)
    requests = result["requests"]
    names = list(result["variants"])
    with (out / "token-replay-requests.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(
            ["question", "repeat", "round", "tool_results", "stored_prompt_tokens"]
            + names
        )
        for row in requests:
            writer.writerow(
                [
                    row["question"],
                    row["repeat"],
                    row["round"],
                    row["tool_results"],
                    row["stored_prompt_tokens"],
                ]
                + [row["tokens"][name] for name in names]
            )
    body = {
        "settings": settings,
        **{k: v for k, v in result.items() if k != "requests"},
    }
    (out / "token-replay.json").write_text(
        json.dumps(body, indent=2) + "\n", encoding="utf-8"
    )
    check = result["frozen_replay_against_server_counts"]
    header = [
        "# Offline token replay of the prompt and schema variants",
        "",
        "No model request was sent. Source: `%s` (%d requests). Run date in the "
        "dated prompts: %s. NASA POWER store: `%s`. Host: %s."
        % (
            settings["steps"],
            len(requests),
            settings["run_date"],
            settings["nasa_power_dataset_version"],
            settings["host"],
        ),
        "",
        "Check of the counting: the frozen variant rebuilt here equals the "
        "server's own `prompt_tokens` in %s of %s first requests (no tool "
        "result yet) and in %s of %s requests overall; later requests differ "
        "where the result format or the store changed after the stored run."
        % (
            check.get("first_requests_equal_to_server_count"),
            check.get("first_requests"),
            check.get("all_requests_equal_to_server_count"),
            check["requests_with_stored_count"],
        ),
    ]
    (out / "token-replay.md").write_text(
        replay_markdown(result, header), encoding="utf-8"
    )


def _store_version():
    try:
        from src.mcp.nasa_power_data import load_pointer, resolve_store

        return load_pointer(resolve_store())["dataset_version"]
    except Exception:  # noqa: BLE001 - recorded, and the replay then fails loudly
        return None


def cmd_replay(args):
    for path, pinned in (
        (args.tokenizer, PINNED_TOKENIZER_SHA256),
        (args.chat_template, PINNED_CHAT_TEMPLATE_SHA256),
    ):
        if sha256_file(path) != pinned:
            raise SystemExit("%s is not the pinned file (01A-220)" % path)
    steps = json.loads(args.steps.read_text(encoding="utf-8"))
    run_date = args.run_date or steps["run"]["started_at"][:10]
    result = replay(
        steps,
        load_tokenizer(args.tokenizer),
        load_chat_template(args.chat_template),
        run_date,
    )
    steps_path = args.steps.resolve()
    settings = {
        "steps": (
            str(steps_path.relative_to(ROOT))
            if steps_path.is_relative_to(ROOT)
            else str(args.steps)
        ),
        "steps_sha256": sha256_file(args.steps),
        "run_date": run_date,
        "tokenizer_sha256": PINNED_TOKENIZER_SHA256,
        "chat_template_sha256": PINNED_CHAT_TEMPLATE_SHA256,
        "nasa_power_dataset_version": _store_version(),
        "commit": runner._git_head(),
        "host": "%s, Python %s"
        % (runner.host_info()["os"], runner.host_info()["python"]),
        "model_requests_sent": 0,
    }
    write_replay(args.out, result, settings)
    print((args.out / "token-replay.md").read_text(encoding="utf-8"))
    return 0


# --------------------------------------------------------------------------- #
# Comparison of live runs
# --------------------------------------------------------------------------- #


def _seconds(start, end):
    try:
        return round(
            (
                dt.datetime.fromisoformat(end) - dt.datetime.fromisoformat(start)
            ).total_seconds(),
            1,
        )
    except (TypeError, ValueError):
        return None


def run_metrics(evidences):
    """Tokens, pass counts and runtime of one variant (one or more batches)."""
    records = [r for e in evidences for r in e["results"]]
    requests = [q for r in records for q in r["requests"]]
    # A request that failed has no usage. Every answered request must report
    # its tokens: a median over those that happened to report them is not
    # comparable, so then no token figure is given.
    answered = [q for q in requests if q.get("outcome", "success") == "success"]
    reported = [(q.get("usage") or {}).get("prompt_tokens") for q in answered]
    missing = sum(tokens is None for tokens in reported)
    prompt = [] if missing else reported
    completion = [
        (q.get("usage") or {}).get("completion_tokens") or 0 for q in requests
    ]
    graded = [r for r in records if r["verdict"] != "error"]
    wall = [
        _seconds(e["config"]["started_at"], e["config"]["finished_at"])
        for e in evidences
    ]
    return {
        "runs": len(records),
        "errors": len(records) - len(graded),
        "answer_pass": sum(r["answer"]["verdict"] == "pass" for r in graded),
        "tool_pass": sum(r["tool"]["verdict"] == "pass" for r in graded),
        # A relative-date run that asked for the wrong dates is not a pass
        # (score_dates); the grader's own count is kept beside it.
        "overall_pass": sum(
            r["verdict"] == "pass" and r.get(DATES_OK, True) for r in graded
        ),
        "overall_pass_by_grader_alone": sum(r["verdict"] == "pass" for r in graded),
        "requests": len(requests),
        "requests_without_prompt_tokens": missing,
        "prompt_tokens_total": sum(prompt) if prompt else None,
        "prompt_tokens_median_per_request": (
            statistics.median(prompt) if prompt else None
        ),
        "prompt_tokens_p95_per_request": round(pct(prompt, 95), 1) if prompt else None,
        "completion_tokens_total": sum(completion),
        "model_seconds": round(sum(q.get("latency_seconds") or 0 for q in requests), 1),
        "tool_seconds": round(
            sum(
                c.get("duration_seconds") or 0 for r in records for c in r["tool_calls"]
            ),
            1,
        ),
        "wall_seconds": (round(sum(wall), 1) if wall and None not in wall else None),
        "model_seconds_per_run": (
            round(
                sum(q.get("latency_seconds") or 0 for q in requests) / len(records), 2
            )
            if records
            else None
        ),
    }


DATES_OK = "expected_dates_requested"


def question_passes(evidences):
    """question -> True when it passes in more than half of its graded runs.

    A run of a relative-date question passes only if it also asked for the
    expected dates (set by score_dates): an acceptable-looking answer about
    the wrong month is not a pass.
    """
    counts = collections.defaultdict(lambda: [0, 0])
    for evidence in evidences:
        for record in evidence["results"]:
            if record["verdict"] == "error":
                continue
            passed = record["verdict"] == "pass" and record.get(DATES_OK, True)
            counts[record["id"]][0] += bool(passed)
            counts[record["id"]][1] += 1
    return {q: passed * 2 > runs for q, (passed, runs) in counts.items()}


def graded_runs(evidences):
    """question -> number of graded (non-error) runs."""
    counts = collections.Counter()
    for evidence in evidences:
        for record in evidence["results"]:
            counts[record["id"]] += record["verdict"] != "error"
    return dict(counts)


def coverage_problems(control, variant):
    """Why a variant cannot be compared with the control, if it cannot.

    Both must have the same questions, each with the same number of graded
    runs: a question that is missing, or lost to an endpoint error, could
    otherwise hide a regression.
    """
    before, after = graded_runs(control), graded_runs(variant)
    problems = []
    missing = sorted(set(before) - set(after))
    extra = sorted(set(after) - set(before))
    uneven = sorted(q for q in set(before) & set(after) if before[q] != after[q])
    if missing:
        problems.append("questions not run: " + ", ".join(missing))
    if extra:
        problems.append("questions not in the control: " + ", ".join(extra))
    if uneven:
        problems.append(
            "graded runs differ from the control: "
            + ", ".join("%s %d vs %d" % (q, after[q], before[q]) for q in uneven)
        )
    if any(count == 0 for count in before.values()):
        problems.append("the control has a question with no graded run")
    return problems


def duplicate_runs(evidences):
    """(question, repeat) pairs recorded more than once.

    The same run counted twice could turn one passing observation into a
    majority.
    """
    seen = collections.Counter(
        (record["id"], record.get("repeat"))
        for evidence in evidences
        for record in evidence["results"]
    )
    return sorted("%s repeat %s" % pair for pair, count in seen.items() if count > 1)


def relative_run_dates(evidences):
    return sorted({str(e["config"].get("run_date_utc")) for e in evidences})


# Settings that must be the same in the control and in every variant: a
# difference in any of them, not the variant, could explain a difference.
INVARIANTS = (
    "mode",
    "model",
    "endpoint_host",
    "request_settings",
    "parameters_sent",
    "tool_choice",
    "max_model_requests_per_question",
    "repeats",
    "timeout_seconds",
    "limits_01A_217",
    # The token gate can block a request: mode, limits and tokenizer files.
    "token_gate_01A_220",
    "commit",
    # The GSA source and the published NASA POWER version the server read.
    "mcp_data_source",
    "nasa_power_dataset_version",
)


def invariant_settings(evidences):
    """setting -> the distinct values recorded in these runs (canonical JSON)."""
    return {
        key: sorted({_canonical(e["config"].get(key)) for e in evidences})
        for key in INVARIANTS
    }


NASA_VERSION = "nasa_power_dataset_version"


def data_version_problems(evidences, relative, banks):
    """Why the NASA POWER data of a variant's runs is not established.

    Every run must record the published dataset version, and the bank that a
    relative-date run is scored against must have been resolved against that
    same version: its expected dates and statuses depend on the store.
    """
    problems = []
    if any(not e["config"].get(NASA_VERSION) for e in evidences):
        problems.append("NASA POWER dataset version not recorded in every run")
    bank_versions = collections.defaultdict(set)
    for rows in banks:
        for row in rows:
            bank_versions[row["run_date_utc"]].add(row.get("answer_data_version") or "")
    for evidence in relative:
        date = str(evidence["config"].get("run_date_utc"))
        if date not in bank_versions:
            continue  # reported as runs with no bank for their run date
        versions = sorted(bank_versions[date] - {""})
        if versions != [evidence["config"].get(NASA_VERSION)]:
            problems.append(
                "the relative-date bank of %s was resolved against NASA POWER "
                "%s, the runs used %s"
                % (
                    date,
                    ", ".join(versions) or "an unrecorded version",
                    evidence["config"].get(NASA_VERSION) or "an unrecorded version",
                )
            )
    return sorted(set(problems))


def intended_problems(evidences, expected_ids, repeats, what):
    """Why a set of runs is not the intended one: every expected question,
    each with `repeats` graded runs, and nothing else."""
    counts = graded_runs(evidences)
    problems = []
    missing = sorted(set(expected_ids) - set(counts))
    extra = sorted(set(counts) - set(expected_ids))
    short = sorted(q for q in set(expected_ids) & set(counts) if counts[q] != repeats)
    if missing:
        problems.append("%s questions not run: %s" % (what, ", ".join(missing)))
    if extra:
        problems.append("%s questions not expected: %s" % (what, ", ".join(extra)))
    if short:
        problems.append(
            "%s questions without %d graded runs: %s"
            % (what, repeats, ", ".join("%s (%d)" % (q, counts[q]) for q in short))
        )
    return problems


def transitions(control, variant):
    """(fail_to_pass, pass_to_fail) question IDs against the control."""
    before, after = question_passes(control), question_passes(variant)
    shared = sorted(set(before) & set(after))
    return (
        [q for q in shared if not before[q] and after[q]],
        [q for q in shared if before[q] and not after[q]],
    )


def _window_requested(window, record):
    for call in record["tool_calls"]:
        arguments = call.get("arguments") or {}
        if (
            call["name"] == window["tool"]
            and arguments.get("place") == window["place"]
            and arguments.get("start_date") == window["start_date"]
            and arguments.get("end_date") == window["end_date"]
            and window["parameter"] in (arguments.get("parameters") or [])
        ):
            return True
    return False


def score_dates(evidences, banks):
    """Mark each relative-date run with whether it asked for the right dates.

    `banks` is a list of resolved banks (lists of rows). Each run is scored
    against the bank resolved for its own recorded run date, so runs made on
    different days are each scored with their own expected dates. A run
    counts when, for every window of the question, the model called the daily
    tool with exactly the expected place, parameter and dates. A run with no
    bank for its date is not scored and is reported.
    """
    by_date = {}
    for rows in banks:
        for row in rows:
            by_date.setdefault(row["run_date_utc"], {})[row["bank_id"]] = json.loads(
                row["resolved_windows"]
            )
    scored = resolved = unscored = 0
    for evidence in evidences:
        windows = by_date.get(evidence["config"].get("run_date_utc"))
        for record in evidence["results"]:
            if record["verdict"] == "error":
                continue
            if windows is None or record["id"] not in windows:
                record[DATES_OK] = False
                unscored += 1
                continue
            record[DATES_OK] = all(
                _window_requested(window, record) for window in windows[record["id"]]
            )
            scored += 1
            resolved += record[DATES_OK]
    return {
        "runs_scored": scored,
        "runs_with_the_expected_dates": resolved,
        "runs_not_scored_no_bank_for_their_run_date": unscored,
    }


def suggest(fail_to_pass, pass_to_fail, token_change):
    """The 01A-178 rule, with the token result stated; a person decides."""
    if pass_to_fail:
        return "revert: pass-to-fail > 0 (01A-178 rule 4)"
    if fail_to_pass:
        return "keep: fail-to-pass > 0 and pass-to-fail = 0 (01A-178 rule 4)"
    if token_change is None:
        return (
            "no decision: no quality change, and prompt tokens were not "
            "reported for every request, so the token result is unknown"
        )
    if token_change < 0:
        return (
            "no quality change; fewer prompt tokens: keep only if agreed (no "
            "pass-to-fail, as in 01A-216)"
        )
    return "negative result: no quality change and no token saving; revert"


def load_runs(folder):
    """{variant: {"bank": [evidence...], "relative": [evidence...]}}.

    Files are named ``<variant>--<batch>.json``; the batch ``relative`` holds
    the relative-date questions. ``-steps.json`` files are ignored.
    """
    runs = collections.defaultdict(lambda: {"bank": [], RELATIVE: []})
    for path in sorted(Path(folder).glob("*--*.json")):
        if path.name.endswith("-steps.json"):
            continue
        name, batch = path.stem.split("--", 1)
        if name not in VARIANTS:
            raise ValueError("%s: unknown variant %r" % (path.name, name))
        evidence = json.loads(path.read_text(encoding="utf-8"))
        evidence["file"] = path.name
        runs[name][RELATIVE if batch == RELATIVE else "bank"].append(evidence)
    return runs


def check_settings(variant, evidence):
    """Problems if a run was not made with its variant's settings."""
    config = evidence["config"]
    problems = []
    if config.get("system_prompt_version") != variant.prompt_version:
        problems.append("system_prompt_version")
    if config.get("system_prompt_date") != variant.prompt_date:
        problems.append("system_prompt_date")
    prompts = variant.prompts(config.get("run_date_utc"))
    if config.get("system_prompt") != prompts[config["mode"]]:
        problems.append("system_prompt text")
    recorded = config.get("mcp_server_settings") or {}
    for name, value in variant.server_env().items():
        if (recorded.get(name) or "").split(" ")[0] != value:
            problems.append(name)
    return ["%s: %s" % (evidence.get("file", "?"), p) for p in problems]


def compare(runs, banks=None, today=None, expected_ids=None, repeats=None):
    """The comparison of every variant with the control, and change-log rows.

    `banks`: the resolved relative-date banks of the runs (lists of rows).
    `expected_ids` and `repeats`: the benchmark questions the runs were meant
    to cover and the number of repeats. No decision is given for a variant
    unless (1) the control and the variant were made with their own
    settings, (2) both hold every intended benchmark question and every
    relative-date question with `repeats` graded runs, and (3) every
    relative-date run could be scored against the bank of its run date.
    """
    if CONTROL not in runs or not runs[CONTROL]["bank"]:
        raise ValueError("no control run (%s--<batch>.json)" % CONTROL)
    if expected_ids is not None and not repeats:
        raise ValueError("expected_ids needs the intended number of repeats")
    banks = banks or []
    # The relative-date questions every variant must run are the committed
    # ones, whatever the supplied banks happen to contain.
    relative_ids = [row["bank_id"] for row in relative_dates.read_template()[1]]
    table, rows, problems, not_comparable = {}, [], [], []
    dates, blockers = {}, collections.defaultdict(list)
    for name, run in runs.items():
        settings = [
            problem
            for evidence in run["bank"] + run[RELATIVE]
            for problem in check_settings(VARIANTS[name], evidence)
        ]
        problems += settings
        if settings:
            blockers[name].append("runs not made with this variant's settings")
        if run[RELATIVE]:
            dates[name] = score_dates(run[RELATIVE], banks)
            unscored = dates[name]["runs_not_scored_no_bank_for_their_run_date"]
            if unscored:
                blockers[name].append(
                    "%d relative-date runs have no resolved bank for their run "
                    "date" % unscored
                )
        blockers[name] += data_version_problems(
            run["bank"] + run[RELATIVE], run[RELATIVE], banks
        )
        duplicated = duplicate_runs(run["bank"] + run[RELATIVE])
        if duplicated:
            blockers[name].append(
                "runs recorded more than once: " + ", ".join(duplicated)
            )
        if expected_ids is not None:
            blockers[name] += intended_problems(
                run["bank"], expected_ids, repeats, "benchmark"
            )
            blockers[name] += intended_problems(
                run[RELATIVE], relative_ids, repeats, "relative-date"
            )
            if not banks:
                blockers[name].append("no resolved relative-date bank")
    # A control that is not valid makes every comparison with it invalid.
    # The relative-date questions mean different dates on different run
    # dates, so a variant is paired with the control only on the same date.
    control_dates = relative_run_dates(runs[CONTROL][RELATIVE])
    if len(control_dates) > 1:
        blockers[CONTROL].append(
            "relative-date runs span several run dates: " + ", ".join(control_dates)
        )
    control_settings = invariant_settings(
        runs[CONTROL]["bank"] + runs[CONTROL][RELATIVE]
    )
    mixed = sorted(k for k, values in control_settings.items() if len(values) > 1)
    if mixed:
        blockers[CONTROL].append(
            "settings differ between the control's runs: " + ", ".join(mixed)
        )
    for name, run in runs.items():
        if name == CONTROL:
            continue
        if blockers[CONTROL]:
            blockers[name].append("the control is not valid")
        differing = sorted(
            key
            for key, values in invariant_settings(run["bank"] + run[RELATIVE]).items()
            if values != control_settings[key]
        )
        if differing:
            blockers[name].append(
                "settings other than the variant's differ from the control: "
                + ", ".join(differing)
            )
        own_dates = relative_run_dates(run[RELATIVE])
        if run[RELATIVE] and own_dates != control_dates:
            blockers[name].append(
                "relative-date runs were made on %s, the control's on %s: the "
                "questions asked about different dates"
                % (", ".join(own_dates), ", ".join(control_dates) or "no date")
            )
    not_comparable += [
        "%s: %s" % (name, gap) for name in runs for gap in blockers.get(name, [])
    ]
    control = runs[CONTROL]
    base = run_metrics(control["bank"])
    for name in [n for n in VARIANTS if n in runs]:
        variant, run = VARIANTS[name], runs[name]
        metrics = run_metrics(run["bank"])
        entry = {"change": variant.change, "benchmark": metrics}
        if run[RELATIVE]:
            entry["relative_date_questions"] = run_metrics(run[RELATIVE])
            entry["relative_date_questions"]["date_resolution"] = dates[name]
        if name != CONTROL:
            everything = (
                control["bank"] + control[RELATIVE],
                run["bank"] + run[RELATIVE],
            )
            coverage = coverage_problems(*everything)
            not_comparable += ["%s: %s" % (name, gap) for gap in coverage]
            gaps = blockers[name] + coverage
            fail_to_pass, pass_to_fail = transitions(*everything)
            # No token result unless every answered request of both batches
            # of the control and of the variant reported its tokens.
            unreported = sum(
                run_metrics(batch)["requests_without_prompt_tokens"]
                for batch in (control[RELATIVE], run[RELATIVE])
                if batch
            )
            token_change = (
                metrics["prompt_tokens_median_per_request"]
                - base["prompt_tokens_median_per_request"]
                if not unreported
                and None
                not in (
                    metrics["prompt_tokens_median_per_request"],
                    base["prompt_tokens_median_per_request"],
                )
                else None
            )
            decision = (
                "no decision: not comparable with the control (%s)" % "; ".join(gaps)
                if gaps
                else suggest(fail_to_pass, pass_to_fail, token_change)
            )
            entry["vs_frozen"] = {
                "comparable": not gaps,
                "fail_to_pass": fail_to_pass,
                "pass_to_fail": pass_to_fail,
                "answer_pass": metrics["answer_pass"] - base["answer_pass"],
                "tool_pass": metrics["tool_pass"] - base["tool_pass"],
                "prompt_tokens_median_per_request": token_change,
                "model_seconds_per_run": (
                    round(
                        metrics["model_seconds_per_run"]
                        - base["model_seconds_per_run"],
                        2,
                    )
                    if None
                    not in (
                        metrics["model_seconds_per_run"],
                        base["model_seconds_per_run"],
                    )
                    else None
                ),
                "suggested_decision": decision,
            }
            if variant.version:
                rows.append(
                    {
                        "version": variant.version,
                        "date": today or dt.date.today().isoformat(),
                        "commit": next(
                            (
                                (e["config"].get("commit") or "")[:7]
                                for e in run["bank"] + run[RELATIVE]
                            ),
                            "",
                        ),
                        "element": variant.element,
                        "change": variant.change,
                        "failure_pattern": "Partner request 10 Nov 2026: smaller "
                        "requests, today's date, measured prompt and schema variants",
                        "questions_targeted": "%d benchmark runs; %d relative-date runs"
                        % (
                            metrics["runs"],
                            entry.get("relative_date_questions", {}).get("runs", 0),
                        ),
                        "fail_to_pass": "" if gaps else len(fail_to_pass),
                        "pass_to_fail": "" if gaps else len(pass_to_fail),
                        "decision": decision
                        + (
                            "; median prompt tokens per request unknown"
                            if token_change is None
                            else "; median prompt tokens per request %+d" % token_change
                        ),
                        "evidence_file": "",
                    }
                )
        table[name] = entry
    return {
        "variants": table,
        "changelog_rows": rows,
        "settings_problems": problems,
        "not_comparable": not_comparable,
    }


def comparison_markdown(result):
    lines = [
        "| Variant | Runs | Answer pass | Tool pass | Overall pass | Errors | "
        "Median prompt tokens per request | Model s per run | Fail to pass | "
        "Pass to fail | Right dates (relative) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, entry in result["variants"].items():
        metrics, versus = entry["benchmark"], entry.get("vs_frozen", {})
        dates = entry.get("relative_date_questions", {}).get("date_resolution")
        lines.append(
            "| `%s` | %d | %d | %d | %d | %d | %s | %s | %s | %s | %s |"
            % (
                name,
                metrics["runs"],
                metrics["answer_pass"],
                metrics["tool_pass"],
                metrics["overall_pass"],
                metrics["errors"],
                metrics["prompt_tokens_median_per_request"],
                metrics["model_seconds_per_run"],
                len(versus["fail_to_pass"]) if versus else "",
                len(versus["pass_to_fail"]) if versus else "",
                (
                    "%d / %d"
                    % (dates["runs_with_the_expected_dates"], dates["runs_scored"])
                    if dates
                    else ""
                ),
            )
        )
    for name, entry in result["variants"].items():
        if "vs_frozen" in entry:
            versus = entry["vs_frozen"]
            lines.append("")
            lines.append(
                "`%s`: %s. Fail to pass: %s. Pass to fail: %s."
                % (
                    name,
                    versus["suggested_decision"],
                    ", ".join(versus["fail_to_pass"]) or "none",
                    ", ".join(versus["pass_to_fail"]) or "none",
                )
            )
    if result["settings_problems"]:
        lines += ["", "SETTINGS PROBLEMS (the comparison is not valid):"]
        lines += ["- " + problem for problem in result["settings_problems"]]
    if result["not_comparable"]:
        lines += ["", "NOT COMPARABLE (no decision is given for these variants):"]
        lines += ["- " + problem for problem in result["not_comparable"]]
    return "\n".join(lines) + "\n"


def load_banks(folder):
    """Every resolved relative-date bank the run script wrote into a folder."""
    banks = []
    for path in sorted(Path(folder).glob("relative-date-bank-*.csv")):
        with path.open(newline="", encoding="utf-8") as handle:
            banks.append(list(csv.DictReader(handle)))
    return banks


def cmd_compare(args):
    expected = [
        line.strip()
        for line in args.ids_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    result = compare(
        load_runs(args.runs),
        load_banks(args.banks or args.runs),
        expected_ids=expected,
        repeats=args.repeats,
    )
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "comparison.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    (args.out / "comparison.md").write_text(
        comparison_markdown(result), encoding="utf-8"
    )
    with (args.out / "changelog-rows.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=CHANGELOG_FIELDS, lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(result["changelog_rows"])
    print(comparison_markdown(result))
    return 1 if result["settings_problems"] or result["not_comparable"] else 0


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


# --------------------------------------------------------------------------- #
# Follow-up run (= Campaign 2, plan of 13 November 2026) against Campaign 1
# (any size: the paired sample or the full bank)
# --------------------------------------------------------------------------- #


# Campaign 1 (01A-171, commit bc10701): the MCP evidence files, and the resume
# file whose repeats restart at 1 (repeat 1 is repeat 2 of B001-B021).
CAMPAIGN_1_DIR = ROOT / "docs/evaluation/01A-171"
CAMPAIGN_1_MCP = (
    "RUN-mcp-B001-B069.json",
    "RUN-mcp-B001-B069-resume1.json",
    "RUN-mcp-B001-B069-resume2.json",
    "RUN-mcp-B070-B139.json",
    "RUN-mcp-B140-B208.json",
    "RUN-mcp-B209-B277.json",
)
CAMPAIGN_1_REPEAT_OFFSETS = {"RUN-mcp-B001-B069-resume2.json": 1}
# Campaign 2 (13 November plan) runs with the 01A-221 conversation memory on.
FOLLOWUP_MEMORY_MODE = "ledger"


def _load_evidence(paths):
    loaded = []
    for path in paths:
        evidence = json.loads(Path(path).read_text(encoding="utf-8"))
        evidence["_file"] = Path(path).name
        loaded.append(evidence)
    return loaded


def _by_run(evidences, offsets=None):
    """(question id, repeat) -> record, and the pairs graded more than once.

    A stopped batch is resumed into a new file (01A-171), so two things are
    handled. `offsets` (file name -> number) is added to the repeat numbers of
    a resume file whose repeats start again at 1: with offset 1 its repeat 1
    is repeat 2. And where a run is in two files, an endpoint-error row gives
    way to the graded run of the resume; two graded runs are reported.
    """
    offsets = offsets or {}
    found, twice = {}, []
    for evidence in evidences:
        shift = offsets.get(evidence.get("_file"), 0)
        for record in evidence["results"]:
            repeat = record.get("repeat")
            if shift and isinstance(repeat, int):
                repeat += shift
            key = (record["id"], repeat)
            old = found.get(key)
            if old is None or old["verdict"] == "error":
                found[key] = record
            elif record["verdict"] != "error":
                twice.append("%s repeat %s" % key)
    return found, sorted(set(twice))


def _passed(record):
    return record["verdict"] == "pass"


def _first_request_tokens(records):
    """Prompt tokens of the first request of each run; None if one is missing."""
    values = []
    for record in records:
        requests = record.get("requests") or []
        tokens = (
            (requests[0].get("usage") or {}).get("prompt_tokens") if requests else None
        )
        if tokens is None:
            return None
        values.append(tokens)
    return values


def compare_followup(campaign1, followup, offsets=None):
    """The follow-up MCP run (this card switched on) against Campaign 1.

    Per Matt's plan of 13 November 2026 the follow-up is Campaign 2: main
    after 01A-178 and #138, with the switch on and the 01A-221 conversation
    memory (ledger) on, compared with Campaign 1
    (01A-171, commit bc10701). Runs are matched on question id and repeat, so
    the follow-up can be any part of the bank: the paired sample, a list of
    questions, or the full bank. Only matched runs are compared. The two
    commits differ by design and are reported; each side must be one commit.
    The counts are also split into single-turn questions (#138 alone) and
    multi-turn questions (#138 with the memory).
    No decision is given when a follow-up run has no Campaign 1 partner, a
    run is recorded twice, a run is not MCP mode, a side mixes commits, or
    Campaign 1 was not run with every switch off, or the follow-up does not
    record the ledger memory.
    """
    problems = []
    for name, evidences in (("Campaign 1", campaign1), ("follow-up", followup)):
        modes = sorted({str(e["config"].get("mode")) for e in evidences})
        if modes != [runner.MODE_MCP]:
            problems.append("%s is not MCP mode only: %s" % (name, ", ".join(modes)))
    before, twice_before = _by_run(campaign1, offsets)
    after, twice_after = _by_run(followup, offsets)
    if twice_before:
        problems.append("Campaign 1 runs recorded twice: " + ", ".join(twice_before))
    if twice_after:
        problems.append("follow-up runs recorded twice: " + ", ".join(twice_after))
    alone = sorted(set(after) - set(before), key=str)
    if alone:
        problems.append(
            "follow-up runs with no Campaign 1 run: "
            + ", ".join("%s repeat %s" % key for key in alone)
        )
    commits = {
        name: sorted({str(e["config"].get("commit")) for e in evidences})
        for name, evidences in (("campaign_1", campaign1), ("follow_up", followup))
    }
    for name, found in commits.items():
        if len(found) != 1:
            problems.append(
                "%s is not one commit: %s" % (name.replace("_", " "), ", ".join(found))
            )
    switched = sorted({str(e["config"].get("prompt_schema_variant")) for e in followup})
    for evidence in campaign1:
        config = evidence["config"]
        on = [
            key
            for key in ("prompt_schema_variant", "system_prompt_date")
            if config.get(key) not in (None, "off")
        ]
        on += [
            name
            for name, value in (config.get("mcp_server_settings") or {}).items()
            if name in runner.VARIANT_SERVER_DEFAULTS and "(default)" not in str(value)
        ]
        if (config.get("conversation_memory_01A_221") or {}).get("mode") not in (
            None,
            "off",
        ):
            on.append("conversation_memory_01A_221")
        if on:
            problems.append("Campaign 1 was run with a switch on: " + ", ".join(on))
    if switched in (["None"], ["off"]):
        problems.append("the follow-up records no --prompt-schema-variant")
    # 13 November plan: Campaign 2 also runs with the 01A-221 memory on.
    memory = sorted(
        {
            str((e["config"].get("conversation_memory_01A_221") or {}).get("mode"))
            for e in followup
        }
    )
    if memory != [FOLLOWUP_MEMORY_MODE]:
        problems.append(
            "the follow-up does not record --conversation-memory %s: %s"
            % (FOLLOWUP_MEMORY_MODE, ", ".join(memory))
        )

    pairs = sorted(set(before) & set(after), key=str)
    graded = [
        key
        for key in pairs
        if before[key]["verdict"] != "error" and after[key]["verdict"] != "error"
    ]
    fail_to_pass = [k for k in graded if not _passed(before[k]) and _passed(after[k])]
    pass_to_fail = [k for k in graded if _passed(before[k]) and not _passed(after[k])]
    tokens_before = _first_request_tokens([before[k] for k in graded])
    tokens_after = _first_request_tokens([after[k] for k in graded])

    def per_question(keys):
        counts = collections.Counter(question for question, _ in keys)
        return dict(sorted(counts.items()))

    def median(values):
        return statistics.median(values) if values else None

    def side(records, part):
        return sum(records[k][part]["verdict"] == "pass" for k in graded)

    def seconds(records):
        return round(
            sum(
                q.get("latency_seconds") or 0
                for k in graded
                for q in records[k].get("requests") or []
            ),
            1,
        )

    def multi_turn(key):
        return bool(before[key].get("history") or after[key].get("history"))

    def split(keys):
        """The main counts for one part of the compared runs."""
        return {
            "questions": len({question for question, _ in keys}),
            "compared_runs": len(keys),
            "pass_campaign_1": sum(_passed(before[k]) for k in keys),
            "pass_follow_up": sum(_passed(after[k]) for k in keys),
            "answer_pass_campaign_1": sum(
                before[k]["answer"]["verdict"] == "pass" for k in keys
            ),
            "answer_pass_follow_up": sum(
                after[k]["answer"]["verdict"] == "pass" for k in keys
            ),
            "tool_pass_campaign_1": sum(
                before[k]["tool"]["verdict"] == "pass" for k in keys
            ),
            "tool_pass_follow_up": sum(
                after[k]["tool"]["verdict"] == "pass" for k in keys
            ),
            "fail_to_pass_runs": sum(k in fail_to_pass for k in keys),
            "pass_to_fail_runs": sum(k in pass_to_fail for k in keys),
        }

    by_turns = {
        # One user turn: the memory changes nothing, so this is #138 alone.
        "single_turn": split([k for k in graded if not multi_turn(k)]),
        # Earlier turns: #138 together with the 01A-221 memory.
        "multi_turn": split([k for k in graded if multi_turn(k)]),
    }

    return {
        "switches": switched,
        "conversation_memory": memory,
        "commits": commits,
        "campaign_1_runs": len(before),
        "follow_up_runs": len(after),
        "matched_runs": len(pairs),
        "matched_questions": len({question for question, _ in pairs}),
        "campaign_1_runs_not_in_follow_up": len(set(before) - set(after)),
        "matched_runs_with_an_error": len(pairs) - len(graded),
        "compared_runs": len(graded),
        "pass_campaign_1": sum(_passed(before[k]) for k in graded),
        "pass_follow_up": sum(_passed(after[k]) for k in graded),
        "answer_pass_campaign_1": side(before, "answer"),
        "answer_pass_follow_up": side(after, "answer"),
        "tool_pass_campaign_1": side(before, "tool"),
        "tool_pass_follow_up": side(after, "tool"),
        "endpoint_errors_campaign_1": sum(
            before[k]["verdict"] == "error" for k in pairs
        ),
        "endpoint_errors_follow_up": sum(after[k]["verdict"] == "error" for k in pairs),
        "model_seconds_campaign_1": seconds(before),
        "model_seconds_follow_up": seconds(after),
        "fail_to_pass_runs": len(fail_to_pass),
        "pass_to_fail_runs": len(pass_to_fail),
        "fail_to_pass_by_question": per_question(fail_to_pass),
        "pass_to_fail_by_question": per_question(pass_to_fail),
        "first_request_prompt_tokens_median_campaign_1": median(tokens_before),
        "first_request_prompt_tokens_median_follow_up": median(tokens_after),
        "by_turns": by_turns,
        "problems": problems,
        "decision": (
            "no decision: " + "; ".join(problems)
            if problems
            else "comparable; a person decides from the counts above"
        ),
    }


def followup_markdown(result):
    lines = [
        "# Follow-up run (Campaign 2) against Campaign 1 (MCP, matched on question "
        "id and repeat)",
        "",
        "| Measure | Value |",
        "|---|---|",
    ]
    for key, value in result.items():
        if key in (
            "problems",
            "fail_to_pass_by_question",
            "pass_to_fail_by_question",
            "by_turns",
        ):
            continue
        lines.append("| %s | %s |" % (key.replace("_", " "), value))
    parts = result.get("by_turns") or {}
    if parts:
        names = list(next(iter(parts.values())))
        lines += [
            "",
            "Single-turn questions show #138 alone; multi-turn questions show #138 "
            "with the 01A-221 conversation memory.",
            "",
            "| Measure | " + " | ".join(n.replace("_", "-") for n in parts) + " |",
            "|---|" + "---|" * len(parts),
        ]
        for name in names:
            lines.append(
                "| %s | %s |"
                % (
                    name.replace("_", " "),
                    " | ".join(str(part[name]) for part in parts.values()),
                )
            )
    for key in ("fail_to_pass_by_question", "pass_to_fail_by_question"):
        lines += ["", "%s: %s" % (key.replace("_", " "), result[key] or "none")]
    return "\n".join(lines) + "\n"


def cmd_followup(args):
    offsets = {}
    for item in args.repeat_offset or []:
        name, _, number = item.rpartition("=")
        offsets[Path(name).name] = int(number)
    if args.repeat_offset is None and args.campaign1 is None:
        offsets = dict(CAMPAIGN_1_REPEAT_OFFSETS)
    campaign1 = args.campaign1 or [CAMPAIGN_1_DIR / name for name in CAMPAIGN_1_MCP]
    result = compare_followup(
        _load_evidence(campaign1), _load_evidence(args.followup), offsets
    )
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "followup-comparison.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    (args.out / "followup-comparison.md").write_text(
        followup_markdown(result), encoding="utf-8"
    )
    print(followup_markdown(result))
    return 0


# --------------------------------------------------------------------------- #
# Short schemas against the current default wording (01A-178)
# --------------------------------------------------------------------------- #


def short_drift():
    """Which short texts were written from a default wording that has changed.

    tool (or "parameters") -> "current", "review" (the default wording was
    edited after the short text was written) or "no short text" (a tool the
    short set does not know; it keeps its default description).
    """
    from src.mcp import tool_descriptions as describe

    def digest(text):
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

    now = {name: digest(text) for name, text in describe.FROZEN.items()}
    now["parameters"] = digest(json.dumps(describe.PARAMETERS, sort_keys=True))
    report = {}
    for name, value in now.items():
        basis = describe.SHORT_BASIS.get(name)
        if name != "parameters" and name not in describe.SHORT:
            report[name] = "no short text"
        else:
            report[name] = "current" if basis == value else "review"
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)

    one = commands.add_parser("replay", help="offline token replay (no requests)")
    one.add_argument("--steps", type=Path, default=DEFAULT_STEPS)
    one.add_argument("--tokenizer", type=Path, required=True)
    one.add_argument("--chat-template", type=Path, required=True)
    one.add_argument(
        "--run-date",
        help="date in the dated prompts (default: the UTC date the stored run "
        "started)",
    )
    one.add_argument("--out", type=Path, required=True)

    two = commands.add_parser("compare", help="compare live runs (no requests)")
    two.add_argument("--runs", type=Path, required=True)
    two.add_argument(
        "--ids-file",
        type=Path,
        required=True,
        help="the benchmark question IDs every variant was meant to run",
    )
    two.add_argument(
        "--repeats",
        type=int,
        required=True,
        help="the repeats every question was meant to have",
    )
    two.add_argument(
        "--banks",
        type=Path,
        help="folder with the relative-date-bank-*.csv files of the runs "
        "(default: the --runs folder)",
    )
    two.add_argument("--out", type=Path, required=True)

    three = commands.add_parser(
        "followup",
        help="compare the follow-up run (Campaign 2 per the 13 November plan, "
        "switch on) with the Campaign 1 MCP results, matched on question id "
        "and repeat (no requests)",
    )
    three.add_argument(
        "--campaign1",
        type=Path,
        nargs="+",
        help="Campaign 1 MCP evidence files (default: the six RUN-mcp-*.json "
        "files in docs/evaluation/01A-171, with the resume-2 offset)",
    )
    three.add_argument(
        "--followup", type=Path, nargs="+", required=True, help="evidence files"
    )
    three.add_argument(
        "--repeat-offset",
        action="append",
        metavar="FILE=N",
        help="add N to the repeat numbers of one resume file (01A-171: in "
        "RUN-mcp-B001-B069-resume2.json repeat 1 is repeat 2, so =1; the "
        "default when --campaign1 is not given); may be given more than once",
    )
    three.add_argument("--out", type=Path, required=True)

    for name in ("args", "env"):
        sub = commands.add_parser(name, help="print one variant's %s" % name)
        sub.add_argument("variant", choices=sorted(VARIANTS))
    commands.add_parser("list", help="print the live variants")
    commands.add_parser(
        "short-drift",
        help="say which short descriptions were written from a default "
        "wording that 01A-178 has since edited (exit status 1 if any)",
    )

    args = parser.parse_args(argv)
    if args.command == "replay":
        return cmd_replay(args)
    if args.command == "compare":
        return cmd_compare(args)
    if args.command == "followup":
        return cmd_followup(args)
    if args.command == "short-drift":
        report = short_drift()
        for name, state in report.items():
            print("%-70s %s" % (name, state))
        return int(any(state != "current" for state in report.values()))
    if args.command == "list":
        print(" ".join(LIVE))
    elif args.command == "args":
        print(" ".join(VARIANTS[args.variant].runner_args()))
    else:
        for name, value in VARIANTS[args.variant].server_env().items():
            print("export %s=%s" % (name, value))
    return 0


if __name__ == "__main__":
    sys.exit(main())
