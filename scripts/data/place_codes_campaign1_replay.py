"""Offline replay of Campaign 1 place-tool calls with TEAM_AURORA_PLACE_CODES
off and on (01A-230 criterion 4, offline part).

Reads every MCP tool call ClimateGPT made in Campaign 1
(``docs/evaluation/01A-171/RUN-mcp-*-steps.json``), keeps the calls with a
place argument, links them to the place-related questions of the question
bank, and calls each one on the local MCP server twice: setting off, then on.
No model or network request is made.

Each distinct call is classified:

- ``same``: on and off give byte-identical results;
- ``now_resolves``: off is an error, on returns data;
- ``now_structured_error``: off returned data or an unstructured error, on
  returns a structured place error (ambiguous / area_not_a_place / unknown);
- ``regression``: anything else (on returns different data, or on fails
  where off succeeded without a structured place error).

Usage: python scripts/data/place_codes_campaign1_replay.py OUT_DIR
"""

import csv
import glob
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "data"))

import place_codes_outputs as outputs  # noqa: E402

ENV = "TEAM_AURORA_PLACE_CODES"
PLACE_KEYS = ("place", "places")
STEPS = sorted(glob.glob(str(ROOT / "docs/evaluation/01A-171/RUN-mcp-*-steps.json")))
BANK = ROOT / "docs/testing/01A-151-question-generation/question_bank.csv"
PLACE_ERRORS = ("ambiguous", "area_not_a_place", "unknown")


def place_questions():
    """Bank IDs whose answer spec or question names a place."""

    found = {}
    with BANK.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            spec = row.get("answer_spec") or ""
            if '"place' in spec:
                found[row["bank_id"]] = row["question"]
    return found


def campaign_calls():
    calls = defaultdict(set)  # (tool, args json) -> question ids
    for path in STEPS:
        for record in json.loads(Path(path).read_text(encoding="utf-8"))["records"]:
            selection = record.get("step_5_tool_selection") or {}
            for rnd in selection.get("rounds") or []:
                for call in rnd.get("calls") or []:
                    args = call.get("arguments") or {}
                    if any(k in args for k in PLACE_KEYS):
                        key = (call["tool"], json.dumps(args, sort_keys=True))
                        calls[key].add(record["question_id"])
    return calls


def _payload(result):
    return result.get("structuredContent") or {}


def is_error(result):
    return bool(result.get("isError")) or _payload(result).get("status") == "error"


def place_error_kind(result):
    kind = (_payload(result).get("place_error") or {}).get("kind")
    return kind if kind in PLACE_ERRORS else None


def run(name, args, value):
    from src.mcp.server import server

    if value is None:
        os.environ.pop(ENV, None)
    else:
        os.environ[ENV] = value
    try:
        return outputs._call(server, name, args)["result"]
    except Exception as error:  # an exception is a finding, not a crash
        return {"isError": True, "exception": f"{type(error).__name__}: {error}"}


def classify(off, on):
    if off == on:
        return "same"
    if is_error(off) and not is_error(on):
        return "now_resolves"
    if is_error(off) and is_error(on) and place_error_kind(on):
        return "now_structured_error"
    return "regression"


def main(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    bank = place_questions()
    calls = campaign_calls()
    rows = []
    for (tool, args_json), qids in sorted(calls.items()):
        args = json.loads(args_json)
        off = run(tool, args, None)
        on = run(tool, args, "on")
        verdict = classify(off, on)
        rows.append(
            {
                "tool": tool,
                "arguments": args,
                "questions": sorted(qids),
                "place_questions_in_bank": sorted(q for q in qids if q in bank),
                "off_error": is_error(off),
                "on_error": is_error(on),
                "on_place_error": place_error_kind(on) if is_error(on) else None,
                "verdict": verdict,
                "off_sha256": outputs.digest(off),
                "on_sha256": outputs.digest(on),
                **({"off": off, "on": on} if verdict != "same" else {}),
            }
        )
    os.environ.pop(ENV, None)
    counts = Counter(r["verdict"] for r in rows)
    strings = Counter()
    for r in rows:
        value = r["arguments"].get("place") or r["arguments"].get("places")
        for s in value if isinstance(value, list) else [value]:
            strings[str(s)] += 1
    summary = {
        "steps_files": [Path(p).name for p in STEPS],
        "distinct_place_calls": len(rows),
        "questions_with_place_calls": len({q for r in rows for q in r["questions"]}),
        "place_questions_in_bank": len(bank),
        "verdicts": dict(counts),
        "distinct_place_strings": dict(sorted(strings.items())),
        "calls_with_data_when_off": sum(1 for r in rows if not r["off_error"]),
        "nasa_power_store": os.environ.get("NASA_POWER_STORE"),
        "nasa_power_sqlite": os.environ.get("NASA_POWER_SQLITE"),
        "llm_requests": 0,
    }
    (out / "campaign1-place-replay.json").write_text(
        json.dumps({"summary": summary, "calls": rows}, indent=1) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {k: v for k, v in summary.items() if k != "distinct_place_strings"},
            indent=1,
        )
    )
    print("place strings:", len(strings))
    return 1 if counts.get("regression") else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
