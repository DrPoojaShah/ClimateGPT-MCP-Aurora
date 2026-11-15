"""01A-172: grade an evaluation campaign offline and build its first results table.

Campaign evidence (the runner's ``--out`` files, baseline and MCP, one file
per batch) is graded again without sending any request:

* ``grade``: every run gets an answer, a tool and an overall verdict. The
  answer verdict comes from the key-facts checklist (01A-154, scored 0/1/2
  per item) where the question has one, and from the runner's grader
  (its version is recorded in the graded file) otherwise. The tool verdict
  is the runner's (MCP mode only).
  Endpoint errors keep the verdict ``error``: they are recorded against their
  question and left out of pass rates, never counted as model failures. A run
  is flagged for a person when the runner flags it, when checklist items are
  still waiting for a human score, or when the checklist and the runner
  disagree on the answer.
* ``review-sheet`` / ``apply-review``: a CSV with every flagged run and blank
  ``human_answer_verdict``, ``human_tool_verdict``, ``human_note`` and
  ``reviewer`` columns; the filled sheet is merged back and every flagged run
  must have a verdict, a note and a reviewer.
  A sheet may carry the optional column ``verdict_drafted_by`` (value
  ``model``) for verdicts a language model drafted and the reviewer checked:
  the verdict is kept, the final source of the run is ``human_model_drafted``
  instead of ``human``, and the run is counted apart from the runs a person
  scored and left out of the spot-check agreement.
* ``sample`` / ``agreement``: a seeded random sample stratified by category
  and difficulty (at least 30 answers, at least 3 per category, at least one
  per category-difficulty pair), written without the mode, the tools or any
  automatic verdict so it is scored blind. The key that links each sample row
  to its run is a separate file. ``agreement`` compares the blind verdicts
  with the automatic answer verdicts (exact agreement and Cohen's kappa;
  01A-137 section 8.4 requires 90 %).
* ``table``: pass rates by mode, category, difficulty, persona and
  application family, with the change from baseline to MCP, as Markdown and
  CSV (01A-137 section 10).
* ``apply-ai`` / ``spot-check`` / ``spot-agreement``: the answers of the
  flagged runs can also be graded by two AI graders that see only the review
  sheet. Where both agree, that verdict becomes the answer verdict of a run
  no person reviewed; a run on which they disagree needs a person. The tool
  verdict is never taken from an AI grader. ``spot-check`` draws a seeded
  sample of the agreed runs for each reviewer, and ``spot-agreement``
  compares the reviewers' verdicts on that sample with the agreed AI verdict.
* ``check``: the 01A-172 exit criteria that can be checked from the files.

Nothing in this module invents a human verdict.

Usage (from the repository root):
    D=docs/evaluation/01A-172
    python -m scripts.evaluation.campaign_grading grade \\
        --evidence docs/evaluation/01A-171/campaign1-baseline-<day>.json \\
                   docs/evaluation/01A-171/campaign1-mcp-<day>.json \\
        --out $D/campaign1-graded.json
    python -m scripts.evaluation.campaign_grading review-sheet \\
        --graded $D/campaign1-graded.json --out $D/campaign1-flagged-review.csv
    python -m scripts.evaluation.campaign_grading sample \\
        --graded $D/campaign1-graded.json --seed 172 \\
        --out $D/campaign1-blind-sample.csv --key $D/campaign1-blind-sample-key.json
    # people fill both sheets, then:
    python -m scripts.evaluation.campaign_grading apply-review \\
        --graded $D/campaign1-graded.json --sheet $D/campaign1-flagged-review.csv
    python -m scripts.evaluation.campaign_grading agreement \\
        --graded $D/campaign1-graded.json --sheet $D/campaign1-blind-sample.csv \\
        --key $D/campaign1-blind-sample-key.json --out $D/campaign1-agreement.json
    python -m scripts.evaluation.campaign_grading table \\
        --graded $D/campaign1-graded.json --agreement $D/campaign1-agreement.json \\
        --out $D/campaign1-results
    python -m scripts.evaluation.campaign_grading check \\
        --graded $D/campaign1-graded.json --agreement $D/campaign1-agreement.json
"""

import argparse
import collections
import csv
import hashlib
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.evaluation import acceptable_answer, bank_cases, hand_check  # noqa: E402
from scripts.evaluation import key_facts  # noqa: E402
from scripts.integration import climategpt_mcp_nl as runner  # noqa: E402

GRADING_VERSION = "01A-172.5"
# A review-sheet verdict that a language model drafted and the reviewer
# checked is marked in the optional sheet column ``verdict_drafted_by``
# (value ``model``). Such a run keeps its verdict but gets its own final
# source, and it is left out of the spot-check agreement.
DRAFTED_COLUMN = "verdict_drafted_by"
DRAFTED_VALUES = ("model",)
SOURCE_HUMAN = "human"
SOURCE_MODEL_DRAFTED = "human_model_drafted"
MIN_SAMPLE = 30
MIN_PER_CATEGORY = 3
SAMPLE_FRACTION = 0.0  # 01A-173 adds the larger second review
AGREEMENT_TARGET = 0.90
ONE_RUN = "n/a (one run per question)"
MODE_ORDER = (runner.MODE_BASELINE, runner.MODE_MCP)
VERDICTS = ("pass", "fail")

# Flags added here; the runner's own flags are kept as they are.
FLAG_PENDING = "checklist_items_need_human_score"
FLAG_DISAGREE = "checklist_and_runner_disagree"

REVIEW_COLUMNS = [
    "run_key",
    "mode",
    "question_id",
    "trial",
    "category",
    "difficulty",
    "persona",
    "question",
    "evaluation_criteria",
    "expected_answer",
    "earlier_answer",
    "answer",
    "tools_called",
    "auto_answer_verdict",
    "answer_graded_by",
    "checklist_score",
    "checklist_pending_items",
    "runner_answer_verdict",
    "auto_tool_verdict",
    "auto_verdict",
    "reasons",
    "flags",
    "output_limit_reached",
    "human_answer_verdict",
    "human_tool_verdict",
    "human_note",
    "reviewer",
]
SAMPLE_COLUMNS = [
    "sample_id",
    "question_id",
    "category",
    "difficulty",
    "question",
    "evaluation_criteria",
    "expected_answer",
    "earlier_answer",
    "answer",
    "human_verdict",
    "human_note",
    "reviewer",
]


# --------------------------------------------------------------------------- #
# Inputs
# --------------------------------------------------------------------------- #


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _rel(path):
    path = Path(path).resolve()
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def load_cases(bank_path):
    """Grader cases by ID: the runner's built-in cases plus the bank's."""
    cases = dict(runner.ALL_CASES)
    if bank_path:
        cases.update({q["id"]: q for q in bank_cases.load_bank(ROOT / bank_path)})
    return cases


def load_bank_rows(bank_path):
    if not bank_path or not (ROOT / bank_path).is_file():
        return {}
    with (ROOT / bank_path).open(newline="", encoding="utf-8") as handle:
        return {row["bank_id"]: row for row in csv.DictReader(handle)}


def checklist_for(question_id, checklists):
    key = key_facts.PILOT_SCOPE.get(question_id, question_id)
    return checklists.get(key)


# --------------------------------------------------------------------------- #
# Grading
# --------------------------------------------------------------------------- #


def _runner_record(stored):
    """The record the runner's regrade() builds from a stored result."""
    record = {
        "id": stored["id"],
        "repeat": stored.get("repeat", 1),
        "tool_calls": [
            {
                **call,
                "name": runner.LEGACY_TOOL_NAMES.get(call["name"], call["name"]),
            }
            for call in stored.get("tool_calls", [])
        ],
        "final_response": stored.get("final_response"),
        "unexpected_tool_calls": stored.get("unexpected_tool_calls"),
    }
    failure = stored.get("failure")
    if stored.get("error") or failure in runner.TRANSPORT_OUTCOMES:
        record["error"] = stored.get("error") or failure
    elif failure:
        record["failure"] = failure
    return record


def _binary(verdict):
    return "pass" if verdict in ("pass", "provisional_pass") else verdict


def grade_run(stored, case, mode, checklist=None):
    """Grade one stored run. Returns the automatic verdicts and flags."""
    record = _runner_record(stored)
    graded = runner.grade(case, record, mode)
    earlier = "\n\n".join(
        t.get("final_response") or "" for t in stored.get("earlier_turns") or []
    )
    out = {
        "error": record.get("error"),
        "earlier_response": earlier,
        "runner_answer": {
            "verdict": graded["answer"]["verdict"],
            "reasons": graded["answer"].get("reasons", []),
            "checks": graded["answer"].get("checks", {}),
        },
        "checklist": None,
        "answer_graded_by": "runner_%s" % runner.GRADER_VERSION,
        "answer_verdict": graded["answer"]["verdict"],
        "tool_verdict": graded["tool"]["verdict"],
        "tool_reasons": graded["tool"].get("reasons", []),
        "flags": list(graded["review_flags"]),
    }
    if checklist is not None and not record.get("error"):
        result = acceptable_answer.grade_run(
            checklist,
            {
                "final_response": stored.get("final_response"),
                "earlier_response": earlier,
                "existing_checks": graded["answer"].get("checks", {}),
            },
        )
        out["checklist"] = {
            "verdict": result["verdict"],
            "score": result.get("score"),
            "max_score": result.get("max_score"),
            "ratio": result.get("ratio"),
            "reasons": result.get("reasons", []),
            "pending_items": result.get("pending_items", []),
            "items": {i["id"]: i["score"] for i in result.get("items", [])},
        }
        out["answer_graded_by"] = "key_facts_checklist_%s" % (
            acceptable_answer.GRADER_VERSION
        )
        out["answer_verdict"] = _binary(result["verdict"])
        if result["verdict"] == "provisional_pass":
            out["flags"].append(FLAG_PENDING)
        if out["answer_verdict"] != graded["answer"]["verdict"]:
            out["flags"].append(FLAG_DISAGREE)
    if record.get("error"):
        out["verdict"] = "error"
    else:
        passed = out["answer_verdict"] == "pass" and out["tool_verdict"] in (
            "pass",
            "n/a",
        )
        out["verdict"] = "pass" if passed else "fail"
    if out["answer_verdict"] == "pass" and out["tool_verdict"] == "fail":
        if "answer_pass_but_tool_fail" not in out["flags"]:
            out["flags"].append("answer_pass_but_tool_fail")
    return out


def output_limit_reached(stored):
    """True when any model response of the run stopped at the output-token limit.

    The runner records each response's ``finish_reason``; ``length`` means the
    answer was cut off at the allowance (2,048 tokens on the endpoint), so the
    final answer may be incomplete. The verdict is not changed; the run is only
    marked, so the review and the diagnosis can see it.
    """
    requests = stored.get("requests") or []
    return any((r or {}).get("finish_reason") == "length" for r in requests)


def final_answer_cut(stored):
    """True when the response holding the graded final answer was cut.

    The final answer comes from the last model response of the run. A run can
    reach the limit in an earlier turn and still end with a complete answer,
    so this is checked separately from ``output_limit_reached``.
    """
    requests = stored.get("requests") or []
    return bool(requests) and (requests[-1] or {}).get("finish_reason") == "length"


def _label(path, used):
    label = Path(path).stem
    n = 2
    while label in used:
        label = "%s-%d" % (Path(path).stem, n)
        n += 1
    used.add(label)
    return label


def parse_repeat_offsets(items):
    """``FILE=N`` pairs -> {file stem: N}. ``FILE`` is the evidence file name."""
    offsets = {}
    for item in items or ():
        name, sep, value = str(item).rpartition("=")
        if not sep or not name or not value.lstrip("-").isdigit() or int(value) < 0:
            raise ValueError("--repeat-offset needs FILE=N with N >= 0: %s" % item)
        offsets[Path(name).stem] = int(value)
    return offsets


def _without_resumed_errors(runs):
    """Take out an error run whose repeat was completed in another file.

    A batch that stopped on an endpoint error is resumed into a new evidence
    file, so the same run can be stored twice: once with the error and once
    completed. The error run is taken out and listed. Completed runs are never
    taken out: a rerun of a repeat that has no error keeps its own trial number.
    """
    completed = {}
    for run in runs:
        if not run["error"]:
            completed.setdefault((run["mode"], run["id"], run["repeat"]), run)
    kept, superseded = [], []
    for run in runs:
        done = completed.get((run["mode"], run["id"], run["repeat"]))
        if run["error"] and done is not None:
            superseded.append(
                {
                    "run_key": run["run_key"],
                    "mode": run["mode"],
                    "id": run["id"],
                    "repeat": run["repeat"],
                    "error": run["error"],
                    "replaced_by": done["run_key"],
                }
            )
        else:
            kept.append(run)
    return kept, superseded


def grade_evidence(paths, checklists=None, cases=None, repeat_offsets=None):
    """Grade every run of every evidence file (one file per mode and batch).

    ``repeat_offsets`` maps an evidence file (its name without ``.json``) to
    the number added to its repeat numbers. It is for a batch resumed with
    fewer repeats, whose file numbers its repeats from 1 again: resumed with
    ``--repeats 2`` after repeat 1 was complete, its repeats 1 and 2 are really
    repeats 2 and 3, so its offset is 1.
    """
    checklists = checklists or key_facts.build()["checklists"]
    repeat_offsets = dict(repeat_offsets or {})
    unknown = set(repeat_offsets) - {Path(p).stem for p in paths}
    if unknown:
        raise ValueError("repeat offset for a file that is not graded: %s" % unknown)
    inputs, runs, used = [], [], set()
    bank_paths = set()
    for path in paths:
        evidence = json.loads(Path(path).read_text(encoding="utf-8"))
        config = evidence.get("config", {})
        mode = config.get("mode", runner.MODE_MCP)
        bank = config.get("question_bank")
        bank_paths.add(bank)
        file_cases = cases if cases is not None else load_cases(bank)
        label = _label(path, used)
        offset = repeat_offsets.get(Path(path).stem, 0)
        seen = set()
        for stored in evidence["results"]:
            key = (stored["id"], stored.get("repeat", 1) + offset)
            if key in seen:
                raise ValueError("%s: %s repeat %d appears twice" % ((path,) + key))
            seen.add(key)
            case = file_cases[stored["id"]]
            graded = grade_run(
                stored, case, mode, checklist_for(stored["id"], checklists)
            )
            runs.append(
                {
                    "run_key": "%s:%s:%s:r%d" % ((mode, label) + key),
                    "mode": mode,
                    "evidence": label,
                    "id": stored["id"],
                    "repeat": key[1],
                    "trial": None,
                    "category": case.get("category") or stored.get("category"),
                    "difficulty": case.get("difficulty"),
                    "persona": case.get("persona"),
                    "application_family": case.get("application_family"),
                    "expected_status": case.get("expected_status"),
                    "question": stored.get("question") or case.get("question"),
                    "history": stored.get("history") or case.get("history") or [],
                    "final_response": stored.get("final_response"),
                    "tool_calls": [c["name"] for c in stored.get("tool_calls") or []],
                    "output_limit_reached": output_limit_reached(stored),
                    "final_answer_cut": final_answer_cut(stored),
                    **graded,
                    "human": None,
                }
            )
        inputs.append(
            {
                "label": label,
                "path": _rel(path),
                "sha256": sha256_file(path),
                "mode": mode,
                "commit": config.get("commit"),
                "grader_version_in_file": config.get("grader", {}).get("version"),
                "question_bank": bank,
                "repeats": config.get("repeats"),
                "runs": len(evidence["results"]),
                "aborted": evidence.get("execution", {}).get("aborted"),
                **({"repeat_offset": offset} if offset else {}),
            }
        )
    runs, superseded = _without_resumed_errors(runs)
    trials = collections.Counter()
    for run in runs:
        trials[(run["mode"], run["id"])] += 1
        run["trial"] = trials[(run["mode"], run["id"])]
        run["final"] = _final(run)
    return {
        "grading_version": GRADING_VERSION,
        "runner_grader_version": runner.GRADER_VERSION,
        "checklist_version": key_facts.CHECKLIST_VERSION,
        "checklist_grader_version": acceptable_answer.GRADER_VERSION,
        "pass_ratio": acceptable_answer.PASS_RATIO,
        "question_banks": sorted(b for b in bank_paths if b),
        "inputs": inputs,
        **({"superseded_error_runs": superseded} if superseded else {}),
        "review": {"sheet": None, "reviewed": 0, "flagged": _flagged_count(runs)},
        "output_limit": {
            "finish_reason": "length",
            "runs": [r["run_key"] for r in runs if r["output_limit_reached"]],
            "final_answer_cut": [r["run_key"] for r in runs if r["final_answer_cut"]],
        },
        "runs": runs,
    }


def _flagged_count(runs):
    return sum(bool(r["flags"]) for r in runs)


def _final(run):
    """Verdicts after human review (the automatic ones where none was given)."""
    if run["verdict"] == "error":
        return {
            "answer": "error",
            "tool": "error",
            "verdict": "error",
            "source": "automatic",
        }
    human = run.get("human") or {}
    ai = run.get("ai") or {}
    source = "automatic"
    answer = run["answer_verdict"]
    if human:
        answer = human.get("answer_verdict") or answer
        source = SOURCE_MODEL_DRAFTED if human.get("drafted_by") else SOURCE_HUMAN
    elif ai.get("agreed"):
        # Two AI graders agree and no person reviewed the run: their verdict
        # replaces the automatic answer verdict. It never touches the tool.
        answer, source = ai["answer_verdict"], "ai_agreed"
    tool = run["tool_verdict"]
    if tool != "n/a" and human.get("tool_verdict"):
        tool = human["tool_verdict"]
    passed = answer == "pass" and tool in ("pass", "n/a")
    return {
        "answer": answer,
        "tool": tool,
        "verdict": "pass" if passed else "fail",
        "source": source,
    }


# --------------------------------------------------------------------------- #
# Flagged-run review
# --------------------------------------------------------------------------- #


def _expected(run, bank_rows):
    row = bank_rows.get(run["id"]) or {}
    return row.get("evaluation_criteria", ""), row.get("expected_answer", "")


def _limit_label(run):
    """Review-sheet value: which response of the run hit the output limit."""
    if run.get("final_answer_cut"):
        return "final answer"
    if run.get("output_limit_reached"):
        return "earlier turn"
    return ""


def review_rows(graded, bank_rows=None):
    if bank_rows is None:
        bank_rows = {}
        for bank in graded.get("question_banks", []):
            bank_rows.update(load_bank_rows(bank))
    rows = []
    for run in graded["runs"]:
        if not run["flags"]:
            continue
        criteria, expected = _expected(run, bank_rows)
        cl = run.get("checklist") or {}
        human = run.get("human") or {}
        rows.append(
            {
                "run_key": run["run_key"],
                "mode": run["mode"],
                "question_id": run["id"],
                "trial": run["trial"],
                "category": run["category"],
                "difficulty": run["difficulty"],
                "persona": run["persona"],
                "question": " / ".join(list(run["history"]) + [run["question"]]),
                "evaluation_criteria": criteria,
                "expected_answer": expected,
                "earlier_answer": run["earlier_response"],
                "answer": run["final_response"] or "",
                "tools_called": ", ".join(run["tool_calls"]),
                "auto_answer_verdict": run["answer_verdict"],
                "answer_graded_by": run["answer_graded_by"],
                "checklist_score": (
                    "%s/%s" % (cl["score"], cl["max_score"]) if cl else ""
                ),
                "checklist_pending_items": ", ".join(cl.get("pending_items", [])),
                "runner_answer_verdict": run["runner_answer"]["verdict"],
                "auto_tool_verdict": run["tool_verdict"],
                "auto_verdict": run["verdict"],
                "reasons": "; ".join(
                    run["runner_answer"]["reasons"]
                    + (cl.get("reasons") or [])
                    + run["tool_reasons"]
                ),
                "flags": ", ".join(run["flags"]),
                "output_limit_reached": _limit_label(run),
                "human_answer_verdict": human.get("answer_verdict", ""),
                "human_tool_verdict": human.get("tool_verdict", ""),
                "human_note": human.get("note", ""),
                "reviewer": human.get("reviewer", ""),
            }
        )
    # Repeats of one question and mode sit together, baseline before MCP.
    order = {m: n for n, m in enumerate(MODE_ORDER)}
    rows.sort(key=lambda r: (r["question_id"], order.get(r["mode"], 9), r["trial"]))
    return rows


def write_csv(rows, path, columns):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _clean(value):
    return (value or "").strip().lower()


def apply_review(graded, sheet_rows, sheet_path=None):
    """Merge a filled review sheet. Returns (graded, problems)."""
    by_key = {r["run_key"]: r for r in graded["runs"]}
    problems = []
    for row in sheet_rows:
        run = by_key.get(row["run_key"])
        if run is None:
            problems.append("%s: not in the graded file" % row["run_key"])
            continue
        answer = _clean(row.get("human_answer_verdict"))
        tool = _clean(row.get("human_tool_verdict"))
        note = (row.get("human_note") or "").strip()
        reviewer = (row.get("reviewer") or "").strip()
        drafted = _clean(row.get(DRAFTED_COLUMN))
        if not (answer or tool or note or reviewer):
            continue  # not reviewed yet
        if drafted and drafted not in DRAFTED_VALUES:
            problems.append(
                "%s: %s must be blank or one of %s"
                % (run["run_key"], DRAFTED_COLUMN, ", ".join(DRAFTED_VALUES))
            )
            continue
        if answer not in VERDICTS:
            problems.append(
                "%s: human_answer_verdict must be pass or fail" % run["run_key"]
            )
            continue
        if tool and (tool not in VERDICTS or run["tool_verdict"] == "n/a"):
            problems.append(
                "%s: human_tool_verdict must be blank, or pass/fail in MCP mode"
                % run["run_key"]
            )
            continue
        if not note or not reviewer:
            problems.append("%s: a note and a reviewer are required" % run["run_key"])
            continue
        run["human"] = {
            "answer_verdict": answer,
            "tool_verdict": tool or None,
            "note": note,
            "reviewer": reviewer,
        }
        if drafted:
            run["human"]["drafted_by"] = drafted
    _refresh_review(graded, _rel(sheet_path) if sheet_path else None)
    return graded, problems


def _model_drafted(run):
    """True when the run's review-sheet verdict was drafted by a model."""
    return bool((run.get("human") or {}).get("drafted_by"))


def _refresh_review(graded, sheet=None):
    """Recompute the final verdicts and the review counts of a graded file."""
    for run in graded["runs"]:
        run["final"] = _final(run)
    flagged = [r for r in graded["runs"] if r["flags"]]
    reviewed = [r for r in flagged if r.get("human")]
    old = graded.get("review") or {}
    graded["review"] = {
        "sheet": sheet if sheet is not None else old.get("sheet"),
        "flagged": len(flagged),
        "reviewed": len(reviewed),
        "not_reviewed": [r["run_key"] for r in flagged if not r.get("human")],
        "changed_by_review": [
            r["run_key"] for r in reviewed if r["final"]["verdict"] != r["verdict"]
        ],
        "reviewers": sorted({r["human"]["reviewer"] for r in reviewed}),
    }
    drafted = [r["run_key"] for r in reviewed if _model_drafted(r)]
    if drafted:
        # verdicts a model drafted and the reviewer checked: counted apart
        graded["review"]["scored_by_person"] = len(reviewed) - len(drafted)
        graded["review"]["model_drafted"] = drafted
    if graded.get("ai_review"):
        graded["review"]["ai_agreed"] = sum(
            r["final"]["source"] == "ai_agreed" for r in flagged
        )
        graded["review"]["open"] = [
            r["run_key"] for r in flagged if r["final"]["source"] == "automatic"
        ]
    return graded


# --------------------------------------------------------------------------- #
# AI graders: agreed verdicts, spot-check of the agreed runs
# --------------------------------------------------------------------------- #

AI_KEY_COLUMN = "run_key"
SPOT_COLUMNS = [
    "run_key",
    "part",
    "mode",
    "question_id",
    "repeat",
    "ai_answer_verdict",
    "seed",
]


def ai_table(map_rows, results):
    """Join the AI graders' result files into one row per run.

    ``map_rows`` has ``run_id`` and ``run_key`` (the graders saw only the
    opaque ``run_id``). ``results`` is a list of (grader name, rows) with
    ``run_id`` and ``ai_verdict``. Every run of the map needs one verdict from
    every grader. Rows are ordered by run_key.
    """
    key_of = {r["run_id"]: r["run_key"] for r in map_rows}
    if len(set(key_of.values())) != len(map_rows):
        raise ValueError("the id map repeats a run_id or a run_key")
    table = {key: {AI_KEY_COLUMN: key} for key in key_of.values()}
    for name, rows in results:
        ids = [r["run_id"] for r in rows]
        if sorted(ids) != sorted(key_of):
            raise ValueError("%s: its run ids are not those of the id map" % name)
        for row in rows:
            table[key_of[row["run_id"]]][name] = _clean(row.get("ai_verdict"))
    return [table[key] for key in sorted(table)]


def apply_ai(graded, rows, source=None):
    """Record the answer verdicts of two or more AI graders.

    ``rows`` has a ``run_key`` column and one column per grader holding
    ``pass`` or ``fail``. Only flagged runs can carry AI verdicts. The whole
    table is checked first: with a problem nothing is recorded.
    Returns (graded, problems).
    """
    by_key = {r["run_key"]: r for r in graded["runs"]}
    graders = [c for c in (rows[0].keys() if rows else []) if c != AI_KEY_COLUMN]
    problems, parsed, seen = [], {}, set()
    if len(graders) < 2:
        problems.append("at least two grader columns are needed besides run_key")
    for row in rows:
        key = row.get(AI_KEY_COLUMN)
        run = by_key.get(key)
        if run is None:
            problems.append("%s: not in the graded file" % key)
        elif key in seen:
            problems.append("%s: listed twice" % key)
        elif not run["flags"]:
            problems.append("%s: not a flagged run" % key)
        elif run["verdict"] == "error":
            problems.append("%s: an endpoint error has no answer to grade" % key)
        else:
            verdicts = {g: _clean(row.get(g)) for g in graders}
            bad = sorted(g for g, v in verdicts.items() if v not in VERDICTS)
            if bad:
                problems.append("%s: %s must be pass or fail" % (key, ", ".join(bad)))
            else:
                parsed[key] = verdicts
        seen.add(key)
    if problems:
        return graded, problems
    for run in graded["runs"]:
        run.pop("ai", None)
    for key, verdicts in parsed.items():
        agreed = len(set(verdicts.values())) == 1
        by_key[key]["ai"] = {
            "verdicts": verdicts,
            "agreed": agreed,
            "answer_verdict": next(iter(verdicts.values())) if agreed else None,
        }
    flagged = [r for r in graded["runs"] if r["flags"]]
    graded["ai_review"] = {
        "source": _rel(source) if source else None,
        "applied_with": GRADING_VERSION,
        "graders": graders,
        "graded": len(parsed),
        "agreed": sum(r["ai"]["agreed"] for r in flagged if r.get("ai")),
        "disagreed": [
            r["run_key"] for r in flagged if r.get("ai") and not r["ai"]["agreed"]
        ],
        "flagged_without_ai_verdict": [
            r["run_key"] for r in flagged if not r.get("ai")
        ],
    }
    _refresh_review(graded)
    return graded, []


def spot_check(graded, parts, seed, per_part):
    """A seeded sample of the AI-agreed runs for each part of the review.

    ``parts`` maps run_key to the part whose reviewer may review the run (a
    reviewer's part holds no question they wrote, so no replacement is needed).
    Each part's sample is spread over mode and agreed verdict: every stratum
    that has runs gets at least one, the rest in proportion to its size.
    """
    rng = random.Random(seed)
    strata = collections.defaultdict(list)
    for run in graded["runs"]:
        ai = run.get("ai") or {}
        part = parts.get(run["run_key"])
        if ai.get("agreed") and part not in (None, ""):
            strata[(str(part), run["mode"], ai["answer_verdict"])].append(run)
    rows = []
    for part in sorted({k[0] for k in strata}):
        mine = {k: v for k, v in strata.items() if k[0] == part}
        sizes = {k: len(v) for k, v in mine.items()}
        total = min(per_part, sum(sizes.values()))
        take = {k: 1 for k in sizes} if total >= len(sizes) else {}
        left = total - sum(take.values())
        room = {k: sizes[k] - take.get(k, 0) for k in sizes}
        share = {
            k: left * room[k] / float(sum(room.values()) or 1) for k in sorted(room)
        }
        for k in sorted(room):
            take[k] = take.get(k, 0) + min(room[k], int(share[k]))
        # largest remainders, ties in a fixed order
        order = sorted(room, key=lambda k: (-(share[k] - int(share[k])), k))
        while sum(take.values()) < total:
            for k in order:
                if sum(take.values()) < total and take[k] < sizes[k]:
                    take[k] += 1
        for k in sorted(mine):
            pool = sorted(mine[k], key=lambda r: r["run_key"])
            for run in rng.sample(pool, take[k]):
                rows.append(
                    {
                        "run_key": run["run_key"],
                        "part": part,
                        "mode": run["mode"],
                        "question_id": run["id"],
                        "repeat": run["repeat"],
                        "ai_answer_verdict": run["ai"]["answer_verdict"],
                        "seed": seed,
                    }
                )
    order = {m: n for n, m in enumerate(MODE_ORDER)}
    rows.sort(
        key=lambda r: (
            r["part"],
            r["question_id"],
            order.get(r["mode"], 9),
            r["repeat"],
        )
    )
    return rows


def spot_agreement(graded, spot_rows):
    """Reviewers' answer verdicts on the spot-check runs against the AI-agreed one."""
    by_key = {r["run_key"]: r for r in graded["runs"]}
    pairs, disagreements, unscored = [], [], []
    by_part = collections.defaultdict(list)
    drafted_pairs, drafted_differ = [], []
    drafted_by_part = collections.defaultdict(list)
    for row in spot_rows:
        run = by_key[row["run_key"]]
        human = (run.get("human") or {}).get("answer_verdict")
        ai = (run.get("ai") or {}).get("answer_verdict")
        if human not in VERDICTS or ai not in VERDICTS:
            unscored.append(row["run_key"])
            continue
        if _model_drafted(run):
            # not an independent human check: reported apart, never in the
            # overall agreement or the target
            drafted_pairs.append((human, ai))
            drafted_by_part[str(row["part"])].append((human, ai))
            if human != ai:
                drafted_differ.append(row["run_key"])
            continue
        pairs.append((human, ai))
        by_part[str(row["part"])].append((human, ai))
        if human != ai:
            disagreements.append(
                {
                    "run_key": row["run_key"],
                    "part": str(row["part"]),
                    "human": human,
                    "ai_agreed": ai,
                    "reviewer": run["human"].get("reviewer"),
                    "note": run["human"].get("note"),
                }
            )
    overall = hand_check._agreement(pairs, list(VERDICTS), "none")
    model_drafted = None
    if drafted_pairs:
        model_drafted = {
            "scored": len(drafted_pairs),
            "agreement": hand_check._agreement(drafted_pairs, list(VERDICTS), "none"),
            "by_part": {
                p: hand_check._agreement(v, list(VERDICTS), "none")
                for p, v in sorted(drafted_by_part.items())
            },
            "disagreements": drafted_differ,
            "note": "verdicts drafted by a model and checked by the reviewer; "
            "not in the overall agreement or the target",
        }
    return {
        "listed": len(spot_rows),
        "scored": len(pairs),
        "model_drafted": model_drafted,
        "unscored": unscored,
        "overall": overall,
        "by_part": {
            p: hand_check._agreement(v, list(VERDICTS), "none")
            for p, v in sorted(by_part.items())
        },
        "target": AGREEMENT_TARGET,
        "meets_target": (
            overall["exact_agreement"] is not None
            and overall["exact_agreement"] >= AGREEMENT_TARGET
        ),
        "disagreements": disagreements,
    }


# --------------------------------------------------------------------------- #
# Blind stratified sample
# --------------------------------------------------------------------------- #


def _allocate(strata, total, rng):
    """Sample size per stratum: one each, then at least MIN_PER_CATEGORY per
    category, then the rest in proportion to stratum size."""
    sizes = {k: len(v) for k, v in strata.items()}
    take = {k: 1 for k in strata}
    by_cat = collections.defaultdict(list)
    for k in strata:
        by_cat[k[0]].append(k)
    for keys in by_cat.values():
        while sum(take[k] for k in keys) < MIN_PER_CATEGORY:
            room = [k for k in keys if take[k] < sizes[k]]
            if not room:
                break
            take[max(room, key=lambda k: (sizes[k] - take[k], rng.random()))] += 1
    left = total - sum(take.values())
    while left > 0:
        room = [k for k in strata if take[k] < sizes[k]]
        if not room:
            break
        pop = float(sum(sizes[k] for k in room))
        # largest shortfall against the proportional share goes first
        k = max(room, key=lambda k: (total * sizes[k] / pop - take[k], rng.random()))
        take[k] += 1
        left -= 1
    return take


def bank_pairs(graded):
    """Every category x difficulty pair that has a question in the bank(s)."""
    pairs = set()
    for bank in graded.get("question_banks", []):
        for row in load_bank_rows(bank).values():
            pairs.add((row.get("category_id") or "?", row.get("difficulty") or "?"))
    return pairs


def blind_sample(
    graded, seed, minimum=MIN_SAMPLE, fraction=SAMPLE_FRACTION, all_pairs=None
):
    """Seeded sample of scored runs, stratified by category x difficulty.
    Within a stratum, questions are taken in turn so one question is not
    sampled twice before every question of the stratum appears once."""
    rng = random.Random(seed)
    scored = [r for r in graded["runs"] if r["verdict"] != "error"]
    total = min(len(scored), max(minimum, math.ceil(fraction * len(scored))))
    strata = collections.defaultdict(list)
    for run in scored:
        strata[(run["category"] or "?", run["difficulty"] or "?")].append(run)
    take = _allocate(strata, total, rng)
    picked = []
    for key in sorted(strata):
        by_q = collections.defaultdict(list)
        for run in strata[key]:
            by_q[run["id"]].append(run)
        queues = []
        for qid in sorted(by_q):
            runs = list(by_q[qid])
            rng.shuffle(runs)
            queues.append(runs)
        rng.shuffle(queues)
        chosen = []
        while len(chosen) < take[key]:
            for queue in queues:
                if queue and len(chosen) < take[key]:
                    chosen.append(queue.pop())
        picked.extend(chosen)
    rng.shuffle(picked)  # sheet order says nothing about mode or stratum
    return {
        "seed": seed,
        "size": len(picked),
        "scored_runs": len(scored),
        "rule": "max(%d, ceil(%.2f x scored runs)); >= %d per category; >= 1 "
        "per category-difficulty pair; rest proportional"
        % (
            minimum,
            fraction,
            MIN_PER_CATEGORY,
        ),
        "strata": {"%s/%s" % k: take[k] for k in sorted(take)},
        # Pairs that exist in the bank but have no scored run in the evidence
        # (not in the sample, or every run an error) cannot be sampled.
        "pairs_not_reachable": sorted(
            "%s/%s" % k for k in set(all_pairs or ()) - set(strata)
        ),
        "samples": [
            {"sample_id": "S%03d" % n, "run_key": r["run_key"]}
            for n, r in enumerate(picked, 1)
        ],
    }


def sample_rows(graded, key, bank_rows=None):
    if bank_rows is None:
        bank_rows = {}
        for bank in graded.get("question_banks", []):
            bank_rows.update(load_bank_rows(bank))
    by_key = {r["run_key"]: r for r in graded["runs"]}
    rows = []
    for s in key["samples"]:
        run = by_key[s["run_key"]]
        criteria, expected = _expected(run, bank_rows)
        rows.append(
            {
                "sample_id": s["sample_id"],
                "question_id": run["id"],
                "category": run["category"],
                "difficulty": run["difficulty"],
                "question": " / ".join(list(run["history"]) + [run["question"]]),
                "evaluation_criteria": criteria,
                "expected_answer": expected,
                "earlier_answer": run["earlier_response"],
                "answer": run["final_response"] or "",
                "human_verdict": "",
                "human_note": "",
                "reviewer": "",
            }
        )
    return rows


def agreement(graded, sheet_rows, key):
    """Blind human verdicts against the automatic answer verdicts."""
    by_key = {r["run_key"]: r for r in graded["runs"]}
    run_of = {s["sample_id"]: s["run_key"] for s in key["samples"]}
    pairs, disagreements, unscored = [], [], []
    ai_pairs, ai_disagreements = [], []
    by_cat = collections.defaultdict(list)
    for row in sheet_rows:
        human = _clean(row.get("human_verdict"))
        run = by_key[run_of[row["sample_id"]]]
        if human not in VERDICTS:
            unscored.append(row["sample_id"])
            continue
        auto = run["answer_verdict"]
        ai = (run.get("ai") or {}).get("answer_verdict")
        if ai in VERDICTS:
            ai_pairs.append((human, ai))
            if human != ai:
                ai_disagreements.append(
                    {"sample_id": row["sample_id"], "run_key": run["run_key"]}
                )
        pairs.append((human, auto))
        by_cat[run["category"]].append((human, auto))
        if human != auto:
            disagreements.append(
                {
                    "sample_id": row["sample_id"],
                    "run_key": run["run_key"],
                    "human": human,
                    "automatic": auto,
                    "graded_by": run["answer_graded_by"],
                    "note": (row.get("human_note") or "").strip(),
                }
            )
    overall = hand_check._agreement(pairs, list(VERDICTS), "none")
    reviewers = sorted({(r.get("reviewer") or "").strip() for r in sheet_rows} - {""})
    against_ai = {}
    if graded.get("ai_review"):
        # the sampled runs that carry a verdict both AI graders agree on
        against_ai = {
            "against_ai_agreed": dict(
                hand_check._agreement(ai_pairs, list(VERDICTS), "none"),
                disagreements=ai_disagreements,
            )
        }
    return {
        **against_ai,
        "seed": key["seed"],
        "sample_size": len(key["samples"]),
        "scored": len(pairs),
        "unscored": unscored,
        "reviewers": reviewers,
        "overall": overall,
        "by_category": {
            c: hand_check._agreement(v, list(VERDICTS), "none")
            for c, v in sorted(by_cat.items())
        },
        "target": AGREEMENT_TARGET,
        "meets_target": (
            overall["exact_agreement"] is not None
            and overall["exact_agreement"] >= AGREEMENT_TARGET
        ),
        "disagreements": disagreements,
    }


# --------------------------------------------------------------------------- #
# Results table
# --------------------------------------------------------------------------- #

DIMENSIONS = (
    ("category", "Category"),
    ("difficulty", "Difficulty"),
    ("persona", "Persona"),
    ("application_family", "Application family"),
)


def _rate(passes, scored):
    return round(passes / float(scored), 3) if scored else None


def _pct(rate):
    return "–" if rate is None else "%.1f %%" % (100 * rate)


def _counts(runs):
    scored = [r for r in runs if r["final"]["verdict"] != "error"]
    mcp = [r for r in scored if r["final"]["tool"] != "n/a"]
    passes = sum(r["final"]["verdict"] == "pass" for r in scored)
    return {
        "runs": len(runs),
        "scored": len(scored),
        "errors_excluded": len(runs) - len(scored),
        "pass": passes,
        "pass_rate": _rate(passes, len(scored)),
        "answer_pass": sum(r["final"]["answer"] == "pass" for r in scored),
        "tool_pass": (sum(r["final"]["tool"] == "pass" for r in mcp) if mcp else None),
    }


def _majority(runs):
    scored = [r["final"]["verdict"] for r in runs if r["final"]["verdict"] != "error"]
    if not scored:
        return "error"
    passes = scored.count("pass")
    if passes * 2 > len(scored):
        return "pass"
    if passes * 2 < len(scored):
        return "fail"
    return "split"


def results(graded):
    runs = graded["runs"]
    modes = [m for m in MODE_ORDER if any(r["mode"] == m for r in runs)]
    modes += sorted({r["mode"] for r in runs} - set(modes))
    by_mode = {m: [r for r in runs if r["mode"] == m] for m in modes}
    summary = {}
    for mode, mode_runs in by_mode.items():
        c = _counts(mode_runs)
        per_trial = collections.defaultdict(list)
        per_q = collections.defaultdict(list)
        for r in mode_runs:
            per_trial[r["trial"]].append(r)
            per_q[r["id"]].append(r)
        trial_rates = [
            _counts(v)["pass_rate"]
            for _, v in sorted(per_trial.items())
            if _counts(v)["scored"]
        ]
        consistent = [
            len({r["final"]["verdict"] for r in v if r["final"]["verdict"] != "error"})
            <= 1
            for v in per_q.values()
        ]
        expected_decline = [
            r for r in mode_runs if r["expected_status"] not in (None, "", "available")
        ]
        c.update(
            {
                "questions": len(per_q),
                "pass_rate_by_trial": trial_rates,
                "consistent_questions": sum(consistent),
                "flagged": sum(bool(r["flags"]) for r in mode_runs),
                "human_reviewed": sum(
                    bool(r.get("human")) and not _model_drafted(r) for r in mode_runs
                ),
                "model_drafted": sum(_model_drafted(r) for r in mode_runs),
                "final_source": dict(
                    collections.Counter(r["final"]["source"] for r in mode_runs)
                ),
                "flagged_final_source": dict(
                    collections.Counter(
                        r["final"]["source"] for r in mode_runs if r["flags"]
                    )
                ),
                "changed_by_review": sum(
                    r["final"]["verdict"] != r["verdict"] for r in mode_runs
                ),
                "expected_decline": _counts(expected_decline),
                "majority": {q: _majority(v) for q, v in sorted(per_q.items())},
            }
        )
        summary[mode] = c
    groups = {}
    for field, _ in DIMENSIONS:
        values = sorted({r[field] or "unassigned" for r in runs})
        groups[field] = {
            v: {
                m: _counts([r for r in by_mode[m] if (r[field] or "unassigned") == v])
                for m in modes
            }
            for v in values
        }
    change = None
    if runner.MODE_BASELINE in summary and runner.MODE_MCP in summary:
        base = summary[runner.MODE_BASELINE]["majority"]
        mcp = summary[runner.MODE_MCP]["majority"]
        category = {r["id"]: r["category"] for r in runs}
        rows, by_cat = [], collections.defaultdict(collections.Counter)
        for qid in sorted(set(base) | set(mcp)):
            b, m = base.get(qid, "not run"), mcp.get(qid, "not run")
            if b == "fail" and m == "pass":
                kind = "improved"
            elif b == "pass" and m == "fail":
                kind = "regressed"
            elif b == m and b in VERDICTS:
                kind = "unchanged"
            else:
                kind = "not comparable"
            rows.append({"id": qid, "baseline": b, "mcp": m, "change": kind})
            by_cat[category.get(qid)][kind] += 1
        change = {
            "per_question": rows,
            "by_category": {k: dict(v) for k, v in sorted(by_cat.items())},
            "totals": dict(collections.Counter(r["change"] for r in rows)),
        }
    errors = [
        {"run_key": r["run_key"], "id": r["id"], "error": r["error"]}
        for r in runs
        if r["verdict"] == "error"
    ]
    return {
        "modes": modes,
        "summary": summary,
        "groups": groups,
        "change": change,
        "errors": errors,
    }


def _cell(c):
    if not c or not c["runs"]:
        return "–"
    text = "%d/%d (%s)" % (c["pass"], c["scored"], _pct(c["pass_rate"]))
    if c["errors_excluded"]:
        text += " +%d err" % c["errors_excluded"]
    return text


def _delta(cells):
    b, m = cells.get(runner.MODE_BASELINE), cells.get(runner.MODE_MCP)
    if not b or not m or b["pass_rate"] is None or m["pass_rate"] is None:
        return "–"
    return "%+.1f pts" % (100 * (m["pass_rate"] - b["pass_rate"]))


def _ids(runs, mode):
    return ", ".join(sorted({r["id"] for r in runs if r["mode"] == mode}))


def _output_limit_lines(runs, modes):
    """Table lines on runs that hit the output-token limit (01A-172 review)."""
    limited = [r for r in runs if r.get("output_limit_reached")]
    cut = [r for r in limited if r.get("final_answer_cut")]
    earlier = [r for r in limited if not r.get("final_answer_cut")]
    lines = [
        "",
        "Runs with a response cut at the output-token limit"
        " (`finish_reason` `length`): %d%s."
        % (
            len(limited),
            "".join(
                "; %s: %s" % (m, _ids(limited, m))
                for m in modes
                if any(r["mode"] == m for r in limited)
            ),
        ),
    ]
    if earlier:
        lines.append(
            "Of these, %d had only an earlier turn cut and a complete final"
            " answer (%s)."
            % (
                len(earlier),
                "; ".join(
                    "%s: %s" % (m, _ids(earlier, m))
                    for m in modes
                    if any(r["mode"] == m for r in earlier)
                ),
            )
        )
    if cut:
        lines.append(
            "In %d runs the final answer itself was cut. A failure there shows"
            " truncation, not wrong content. Pass rate without them: %s."
            % (
                len(cut),
                "; ".join(
                    "%s %d of %d"
                    % ((m,) + _passes_without(runs, m, {r["run_key"] for r in cut}))
                    for m in modes
                    if any(r["mode"] == m for r in cut)
                ),
            )
        )
    return lines


def _passes_without(runs, mode, excluded):
    scored = [
        r
        for r in runs
        if r["mode"] == mode
        and r["run_key"] not in excluded
        and r["final"]["verdict"] != "error"
    ]
    return sum(r["final"]["verdict"] == "pass" for r in scored), len(scored)


def table_markdown(graded, res, agreement_report=None, title=None, note=None):
    modes = res["modes"]
    s = res["summary"]
    lines = ["# %s" % (title or "Evaluation results"), ""]
    if note:
        lines += ["> %s" % note, ""]
    lines += [
        "Graded offline by `scripts/evaluation/campaign_grading.py` (%s): answers "
        "by the key-facts checklist %s where the question has one, otherwise by "
        "the runner grader %s; tool checks by the runner (MCP only). A run "
        "passes when its answer passes and, in MCP mode, its tool check "
        "passes. Endpoint errors are listed and left out of every rate."
        % (
            graded["grading_version"],
            graded["checklist_version"],
            graded["runner_grader_version"],
        ),
        "",
        "## Inputs",
        "",
        "| Evidence | Mode | Commit | Runs | sha256 |",
        "|---|---|---|---|---|",
    ]
    for i in graded["inputs"]:
        lines.append(
            "| `%s` | %s | `%s` | %d | `%s…` |"
            % (
                i["path"],
                i["mode"],
                (i["commit"] or "?")[:12],
                i["runs"],
                i["sha256"][:12],
            )
        )
    lines += _output_limit_lines(graded["runs"], modes)
    review = graded["review"]
    lines += [
        "",
        "Human review of flagged runs: %d of %d reviewed%s."
        % (
            review.get("reviewed", 0),
            review.get("flagged", 0),
            (
                "; reviewers %s" % ", ".join(review["reviewers"])
                if review.get("reviewers")
                else ""
            ),
        ),
    ]
    if review.get("model_drafted"):
        lines.append(
            "Of these, %d were scored by a person and %d were drafted by a model "
            "and checked by the reviewer (final source `%s`); the model-drafted "
            "ones are not part of the spot-check agreement."
            % (
                review.get("scored_by_person", 0),
                len(review["model_drafted"]),
                SOURCE_MODEL_DRAFTED,
            )
        )
    ai_review = graded.get("ai_review")
    if ai_review:
        lines.append(
            "AI graders (%s) on the answers of %d flagged runs: they agree on %d "
            "and disagree on %d. An agreed AI verdict replaces the automatic "
            "answer verdict of a flagged run that no person reviewed (%d runs); "
            "the tool verdict stays automatic. Flagged runs with neither a human "
            "nor an agreed AI verdict: %d."
            % (
                ", ".join(ai_review["graders"]),
                ai_review["graded"],
                ai_review["agreed"],
                len(ai_review["disagreed"]),
                review.get("ai_agreed", 0),
                len(review.get("open", [])),
            )
        )
    if agreement_report:
        o = agreement_report["overall"]
        lines.append(
            "Blind sample (seed %s): %d of %d answers scored; agreement with the "
            "automatic answer verdict %s, Cohen's kappa %s (target %s)."
            % (
                agreement_report["seed"],
                agreement_report["scored"],
                agreement_report["sample_size"],
                _pct(o["exact_agreement"]),
                "–" if o["kappa"] is None else o["kappa"],
                _pct(agreement_report["target"]),
            )
        )
    lines += ["", "## Summary", ""]
    head = "| | " + " | ".join(m.upper() if m == "mcp" else m.title() for m in modes)
    both = len(modes) == 2
    lines += [head + (" | Change |" if both else " |")]
    lines += ["|---" * (len(modes) + 1 + both) + "|"]

    def row(label, values, change=""):
        cells = " | ".join(values)
        lines.append("| %s | %s%s |" % (label, cells, (" | " + change) if both else ""))

    row("Questions", [str(s[m]["questions"]) for m in modes])
    row(
        "Runs (scored + errors)",
        [
            "%d (%d + %d)" % (s[m]["runs"], s[m]["scored"], s[m]["errors_excluded"])
            for m in modes
        ],
    )
    row(
        "Pass rate",
        [_cell(s[m]) for m in modes],
        _delta({m: s[m] for m in modes}),
    )
    row(
        "Pass rate by repeat (spread)",
        [
            (
                "%s – %s" % (_pct(min(t)), _pct(max(t)))
                if len(t := s[m]["pass_rate_by_trial"]) > 1
                else (ONE_RUN if t else "–")
            )
            for m in modes
        ],
    )
    row(
        "Answer pass",
        [
            "%d/%d (%s)"
            % (
                s[m]["answer_pass"],
                s[m]["scored"],
                _pct(_rate(s[m]["answer_pass"], s[m]["scored"])),
            )
            for m in modes
        ],
    )
    row(
        "Tool pass",
        [
            (
                "n/a"
                if s[m]["tool_pass"] is None
                else "%d/%d (%s)"
                % (
                    s[m]["tool_pass"],
                    s[m]["scored"],
                    _pct(_rate(s[m]["tool_pass"], s[m]["scored"])),
                )
            )
            for m in modes
        ],
    )
    row(
        "Expected declines passed",
        [_cell(s[m]["expected_decline"]) for m in modes],
    )
    row(
        "Same verdict in every repeat",
        [
            (
                "%d/%d" % (s[m]["consistent_questions"], s[m]["questions"])
                if len(s[m]["pass_rate_by_trial"]) > 1
                else ONE_RUN
            )
            for m in modes
        ],
    )
    drafted_any = any(s[m].get("model_drafted") for m in modes)
    row(
        "Flagged / human-reviewed / changed by review",
        [
            "%d / %d / %d"
            % (s[m]["flagged"], s[m]["human_reviewed"], s[m]["changed_by_review"])
            for m in modes
        ],
    )
    if drafted_any:
        row(
            "Model-drafted and checked by the reviewer (not in human-reviewed)",
            ["%d" % s[m]["model_drafted"] for m in modes],
        )
    if graded.get("ai_review"):
        sources = [SOURCE_HUMAN, "ai_agreed", "automatic"]
        label = "Final verdict from: human / AI-agreed / automatic"
        if drafted_any:
            sources.insert(1, SOURCE_MODEL_DRAFTED)
            label = "Final verdict from: human / model-drafted / AI-agreed / automatic"
        row(
            label,
            [
                " / ".join("%d" % s[m]["final_source"].get(k, 0) for k in sources)
                for m in modes
            ],
        )
    for field, name in DIMENSIONS:
        lines += ["", "## Pass rate by %s" % name.lower(), ""]
        lines.append(
            "| %s | " % name
            + " | ".join(m.upper() if m == "mcp" else m.title() for m in modes)
            + (" | Change |" if both else " |")
        )
        lines.append("|---" * (len(modes) + 1 + both) + "|")
        for value, cells in res["groups"][field].items():
            lines.append(
                "| %s | %s%s |"
                % (
                    value,
                    " | ".join(_cell(cells[m]) for m in modes),
                    (" | " + _delta(cells)) if both else "",
                )
            )
    if res["change"]:
        ch = res["change"]
        kinds = ("improved", "unchanged", "regressed", "not comparable")
        lines += [
            "",
            "## Change from baseline to MCP (majority verdict of each question)",
            "",
            "| Category | " + " | ".join(k.capitalize() for k in kinds) + " |",
            "|---" * (len(kinds) + 1) + "|",
        ]
        for cat, counts in ch["by_category"].items():
            lines.append(
                "| %s | %s |" % (cat, " | ".join(str(counts.get(k, 0)) for k in kinds))
            )
        lines.append(
            "| **All** | %s |"
            % " | ".join("**%d**" % ch["totals"].get(k, 0) for k in kinds)
        )
        regressed = [r["id"] for r in ch["per_question"] if r["change"] == "regressed"]
        lines += ["", "Regressed questions: %s." % (", ".join(regressed) or "none")]
    lines += ["", "## Errors excluded from the rates", ""]
    if res["errors"]:
        lines += ["| Run | Error |", "|---|---|"]
        lines += ["| `%s` | %s |" % (e["run_key"], e["error"]) for e in res["errors"]]
    else:
        lines.append("None.")
    lines += [
        "",
        "Cells show passes / scored runs (pass rate); `+n err` counts runs that "
        "ended in an endpoint error. Category, difficulty, persona and "
        "application family come from the question bank and the persona "
        "index. Group rates rest on few questions and are indicative only.",
        "",
    ]
    return "\n".join(lines)


def table_rows(res):
    rows = []
    for mode in res["modes"]:
        rows.append(
            {
                "dimension": "all",
                "group": "all",
                "mode": mode,
                **_flat(res["summary"][mode]),
            }
        )
    for field, _ in DIMENSIONS:
        for value, cells in res["groups"][field].items():
            for mode in res["modes"]:
                rows.append(
                    {
                        "dimension": field,
                        "group": value,
                        "mode": mode,
                        **_flat(cells[mode]),
                    }
                )
    return rows


TABLE_COLUMNS = [
    "dimension",
    "group",
    "mode",
    "runs",
    "scored",
    "errors_excluded",
    "pass",
    "pass_rate",
    "answer_pass",
    "tool_pass",
]


def _flat(c):
    return {k: ("" if c.get(k) is None else c.get(k)) for k in TABLE_COLUMNS[3:]}


# --------------------------------------------------------------------------- #
# Exit-criteria check
# --------------------------------------------------------------------------- #


def check(graded, agreement_report=None, spot_report=None):
    runs = graded["runs"]
    missing = [
        r["run_key"]
        for r in runs
        if not (r.get("answer_verdict") and r.get("tool_verdict") and r.get("verdict"))
    ]
    flagged = [r for r in runs if r["flags"]]
    unreviewed = [
        r["run_key"]
        for r in flagged
        if not (
            r.get("human") and r["human"].get("note") and r["human"].get("reviewer")
        )
    ]
    blind = (agreement_report or {}).get("scored", 0)
    repeats = collections.defaultdict(list)
    for r in runs:
        repeats[(r["mode"], r["id"])].append(r["repeat"])
    most = max((len(v) for v in repeats.values()), default=0)
    uneven = sorted(
        "%s %s: repeats %s" % (mode, question, sorted(v))
        for (mode, question), v in repeats.items()
        if sorted(v) != list(range(1, most + 1))
    )
    items = [
        ("every run has answer, tool and overall verdicts", not missing, missing),
    ]
    if graded.get("ai_review"):
        # sampling plan: people decide where the AI graders disagree and
        # spot-check where they agree
        undecided = [
            r["run_key"] for r in flagged if r["final"]["source"] == "automatic"
        ]
        split = [
            r["run_key"]
            for r in flagged
            if r.get("ai") and not r["ai"]["agreed"] and not r.get("human")
        ]
        spot = spot_report or {}
        drafted_split = sum(
            _model_drafted(r) for r in flagged if r.get("ai") and not r["ai"]["agreed"]
        )
        drafted_spot = (spot.get("model_drafted") or {}).get("scored", 0)
        items += [
            (
                "every flagged run has a human verdict or a verdict both AI "
                "graders agree on",
                not undecided,
                undecided,
            ),
            (
                "every run the AI graders disagree on has a human verdict"
                + (
                    " (%d of them model-drafted and checked by the reviewer)"
                    % drafted_split
                    if drafted_split
                    else ""
                ),
                not split,
                split,
            ),
            (
                "every spot-check run has a human verdict"
                + (
                    " (%d of them model-drafted, left out of the agreement)"
                    % drafted_spot
                    if drafted_spot
                    else ""
                ),
                bool(spot) and not spot.get("unscored"),
                spot.get("unscored", "no spot-check report"),
            ),
            (
                "spot-check: human and agreed AI verdict agree in >= %d %%"
                % (100 * AGREEMENT_TARGET),
                bool(spot.get("meets_target")),
                spot.get("overall"),
            ),
        ]
    else:
        items.append(
            (
                "every flagged run has a human verdict and a note",
                not unreviewed,
                unreviewed,
            )
        )
    items += [
        (
            "at least %d blind-scored sample answers" % MIN_SAMPLE,
            blind >= MIN_SAMPLE,
            "%d scored" % blind,
        ),
        (
            "reviewer-grader agreement >= %d %%" % (100 * AGREEMENT_TARGET),
            bool((agreement_report or {}).get("meets_target")),
            (agreement_report or {}).get("overall"),
        ),
        (
            "every question has each of its %d repeats exactly once per mode" % most,
            not uneven,
            uneven,
        ),
    ]
    return [
        {"criterion": name, "met": bool(ok), "detail": detail}
        for name, ok, detail in items
    ]


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def _write_json(data, path):
    Path(path).write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("grade")
    p.add_argument("--evidence", nargs="+", required=True)
    p.add_argument(
        "--repeat-offset",
        action="append",
        default=[],
        metavar="FILE=N",
        help="add N to the repeat numbers of one evidence file: a batch resumed "
        "with fewer repeats numbers them from 1 again (repeatable)",
    )
    p.add_argument("--out", required=True)
    p = sub.add_parser("review-sheet")
    p.add_argument("--graded", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("apply-review")
    p.add_argument("--graded", required=True)
    p.add_argument("--sheet", required=True)
    p = sub.add_parser("ai-table")
    p.add_argument("--map", required=True, help="CSV with run_id and run_key")
    p.add_argument(
        "--results",
        nargs="+",
        required=True,
        metavar="NAME=FILE",
        help="one CSV per AI grader with run_id and ai_verdict",
    )
    p.add_argument("--out", required=True)
    p = sub.add_parser("apply-ai")
    p.add_argument("--graded", required=True)
    p.add_argument(
        "--verdicts",
        required=True,
        help="CSV with run_key and one pass/fail column per AI grader",
    )
    p = sub.add_parser("spot-check")
    p.add_argument("--graded", required=True)
    p.add_argument("--parts", required=True, help="CSV with run_key and part")
    p.add_argument("--seed", type=int, default=172)
    p.add_argument("--per-part", type=int, default=15)
    p.add_argument("--out", required=True)
    p = sub.add_parser("spot-agreement")
    p.add_argument("--graded", required=True)
    p.add_argument("--list", required=True, help="the spot-check list")
    p.add_argument("--out", required=True)
    p = sub.add_parser("sample")
    p.add_argument("--graded", required=True)
    p.add_argument("--seed", type=int, default=172)
    p.add_argument("--min", type=int, default=MIN_SAMPLE)
    p.add_argument(
        "--fraction",
        type=float,
        default=SAMPLE_FRACTION,
        help="sample at least this share of the scored runs (default 0: 30 answers)",
    )
    p.add_argument("--out", required=True)
    p.add_argument("--key", required=True)
    p = sub.add_parser("agreement")
    p.add_argument("--graded", required=True)
    p.add_argument("--sheet", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("table")
    p.add_argument("--graded", required=True)
    p.add_argument("--agreement")
    p.add_argument("--title")
    p.add_argument("--note")
    p.add_argument("--out", required=True, help="path without extension")
    p = sub.add_parser("check")
    p.add_argument("--graded", required=True)
    p.add_argument("--agreement")
    p.add_argument("--spot-agreement")
    args = parser.parse_args(argv)

    if args.cmd == "grade":
        try:
            offsets = parse_repeat_offsets(args.repeat_offset)
        except ValueError as error:
            parser.error(str(error))
        graded = grade_evidence(args.evidence, repeat_offsets=offsets)
        _write_json(graded, args.out)
        for old in graded.get("superseded_error_runs", []):
            print(
                "left out: %s (%s), completed as %s"
                % (old["run_key"], old["error"], old["replaced_by"])
            )
        for mode, c in results(graded)["summary"].items():
            print(
                "%s: %d runs, %d pass, %d errors, %d flagged"
                % (mode, c["runs"], c["pass"], c["errors_excluded"], c["flagged"])
            )
        print(
            "%d runs with a response cut at the output-token limit"
            " (%d final answers cut)"
            % (
                len(graded["output_limit"]["runs"]),
                len(graded["output_limit"]["final_answer_cut"]),
            )
        )
        print("-> %s" % args.out)
    elif args.cmd == "review-sheet":
        rows = review_rows(_read_json(args.graded))
        write_csv(rows, args.out, REVIEW_COLUMNS)
        print("%d flagged runs -> %s" % (len(rows), args.out))
    elif args.cmd == "apply-review":
        graded, problems = apply_review(
            _read_json(args.graded), read_csv(args.sheet), args.sheet
        )
        _write_json(graded, args.graded)
        for problem in problems:
            print("problem: " + problem)
        r = graded["review"]
        print("%d of %d flagged runs reviewed" % (r["reviewed"], r["flagged"]))
        return 1 if problems else 0
    elif args.cmd == "ai-table":
        named = [item.partition("=") for item in args.results]
        if any(not name or not path for name, _, path in named):
            parser.error("--results needs NAME=FILE")
        try:
            rows = ai_table(
                read_csv(args.map), [(n, read_csv(path)) for n, _, path in named]
            )
        except ValueError as error:
            parser.error(str(error))
        names = [n for n, _, _ in named]
        write_csv(rows, args.out, [AI_KEY_COLUMN] + names)
        same = sum(len({r[n] for n in names}) == 1 for r in rows)
        print(
            "%d runs: %s; all graders agree on %d -> %s"
            % (
                len(rows),
                ", ".join(
                    "%s %d pass" % (n, sum(r[n] == "pass" for r in rows)) for n in names
                ),
                same,
                args.out,
            )
        )
    elif args.cmd == "apply-ai":
        graded, problems = apply_ai(
            _read_json(args.graded), read_csv(args.verdicts), args.verdicts
        )
        for problem in problems:
            print("problem: " + problem)
        if problems:
            return 1
        _write_json(graded, args.graded)
        a, r = graded["ai_review"], graded["review"]
        print(
            "%d flagged runs with AI verdicts (%s): %d agreed, %d disagreed"
            % (a["graded"], ", ".join(a["graders"]), a["agreed"], len(a["disagreed"]))
        )
        print(
            "final answer verdict of flagged runs: %d human, %d AI-agreed, %d open"
            % (r["reviewed"], r["ai_agreed"], len(r["open"]))
        )
    elif args.cmd == "spot-check":
        graded = _read_json(args.graded)
        parts = {r["run_key"]: r["part"] for r in read_csv(args.parts)}
        rows = spot_check(graded, parts, args.seed, args.per_part)
        write_csv(rows, args.out, SPOT_COLUMNS)
        count = collections.Counter(
            (r["part"], r["mode"], r["ai_answer_verdict"]) for r in rows
        )
        for (part, mode, verdict), n in sorted(count.items()):
            print("part %s: %s %s %d" % (part, mode, verdict, n))
        print("%d runs (seed %d) -> %s" % (len(rows), args.seed, args.out))
    elif args.cmd == "spot-agreement":
        report = spot_agreement(_read_json(args.graded), read_csv(args.list))
        _write_json(report, args.out)
        print(json.dumps({k: report[k] for k in ("scored", "overall", "meets_target")}))
    elif args.cmd == "sample":
        graded = _read_json(args.graded)
        key = blind_sample(
            graded, args.seed, args.min, args.fraction, bank_pairs(graded)
        )
        key["graded"] = _rel(args.graded)
        key["graded_sha256"] = sha256_file(args.graded)
        write_csv(sample_rows(graded, key), args.out, SAMPLE_COLUMNS)
        _write_json(key, args.key)
        print("%d answers (seed %d) -> %s" % (key["size"], args.seed, args.out))
        if key["pairs_not_reachable"]:
            print("not reachable: " + ", ".join(key["pairs_not_reachable"]))
    elif args.cmd == "agreement":
        report = agreement(
            _read_json(args.graded), read_csv(args.sheet), _read_json(args.key)
        )
        _write_json(report, args.out)
        print(json.dumps({k: report[k] for k in ("scored", "overall", "meets_target")}))
    elif args.cmd == "table":
        graded = _read_json(args.graded)
        report = _read_json(args.agreement) if args.agreement else None
        res = results(graded)
        out = Path(args.out)
        out.with_suffix(".md").write_text(
            table_markdown(graded, res, report, args.title, args.note),
            encoding="utf-8",
        )
        write_csv(table_rows(res), out.with_suffix(".csv"), TABLE_COLUMNS)
        print("-> %s.md, %s.csv" % (out, out))
    else:
        report = _read_json(args.agreement) if args.agreement else None
        spot = _read_json(args.spot_agreement) if args.spot_agreement else None
        items = check(_read_json(args.graded), report, spot)
        for item in items:
            print("[%s] %s" % ("x" if item["met"] else " ", item["criterion"]))
        return 0 if all(i["met"] for i in items) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
