"""01A-154: acceptable-answer grader (key-facts checklist, 0/1/2 rubric).

Scores each key-facts item of a question (``key_facts.py``) 0, 1 or 2 and
combines the item scores with the existing deterministic value and status
checks into one verdict.

Rubric (every item):
    2  fully satisfied: the fact is stated with its unit / label, or the
       forbidden claim is absent;
    1  partly satisfied: the number is there but not its unit, the topic is
       touched but not stated, or a forbidden claim is only hinted (hedged);
    0  missing, contradicted, or the forbidden claim is made.

Failing rule (the answer is NOT acceptable if any line holds):
    F1  a deterministic value or status check of the existing grader failed
        (expected value, measure, unit, PVOUT unit, place named, no PVOUT
        value); its wording heuristics (decline phrase, order, any_of) are
        replaced by checklist items and do not count here;
    F2  any must-not-claim item scores 0;
    F3  any critical must-contain item scores 0;
    F4  the scored items reach less than 75 % of their maximum.
Otherwise the answer is ``pass`` when every item was scored, and
``provisional_pass`` when manual items are still unscored (a person or the
LLM judge must score them; a 0 there can still fail the answer).
Endpoint errors give ``error`` and are not counted as model failures.

Offline only: this module never calls the endpoint.

Usage (from the repository root):
    python -m scripts.evaluation.acceptable_answer extract \
        --evidence <01A-153 pilot json> --regrade <01A-153 regrade json> --out <answers json>
    python -m scripts.evaluation.acceptable_answer compare \
        --answers docs/evaluation/01A-154/pilot-answers-*.json --out <report json>
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.evaluation import key_facts  # noqa: E402

GRADER_VERSION = "01A-154.1"
PASS_RATIO = 0.75
# Existing-grader checks whose result depends on wording; the checklist
# replaces them (see F1).
HEURISTIC_CHECKS = (
    "declines",
    "no_numeric_solar_value",
    "no_monthly_values",
    "order",
    "any_of",
)

UNIT_PATTERNS = {
    "pvout": r"kwh\s*(?:/|per)\s*kw(?:p\b|[- ]?peak)",
    "irradiance": r"(?:kwh|w)\s*(?:/|per)\s*(?:m\b|m2|m²|m\^2|sq(?:uare)?\s*m)",
    "degC": r"°\s*C|\bdeg(?:rees?)?\.?\s*C(?:elsius)?\b|celsius|℃",
    "percent": r"%|percent",
    "mm_day": r"mm\s*(?:/|per)\s*day|millimet(?:er|re)s? (?:per|a|each) day|mm\b",
    "kwh": r"\b[kmg]wh\b",
}
_UNIT_RE = {k: re.compile(v, re.I) for k, v in UNIT_PATTERNS.items()}
_THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
_NUMBER = re.compile(r"(?<![\w.])[-−]?\d+(?:\.\d+)?")
_NEGATION = re.compile(
    r"\b(?:not|no|never|cannot|can't|can ?not|isn't|aren't|doesn't|don't|without|neither|nor|rather than|instead of)\b",
    re.I,
)
UNIT_WINDOW = 40  # characters after the number in which the unit must appear


def normalise(text):
    return _THOUSANDS.sub("", (text or "").replace("**", "").replace("−", "-"))


def _numbers(text):
    for match in _NUMBER.finditer(text):
        try:
            yield float(match.group(0).replace("−", "-")), match
        except ValueError:
            continue


def _clause_negated(text, start):
    """True when the sentence part before ``start`` contains a negation."""
    left = max(
        text.rfind(".", 0, start), text.rfind("\n", 0, start), text.rfind(";", 0, start)
    )
    return bool(_NEGATION.search(text[left + 1 : start]))


# --------------------------------------------------------------------------- #
# Detectors: each returns (score, evidence)
# --------------------------------------------------------------------------- #


def _value(det, text):
    best, evidence = 0, None
    unit_re = _UNIT_RE[det["unit"]]
    for number, match in _numbers(text):
        if not any(
            abs(abs(number) - abs(v)) <= det["tol"] + 1e-9 for v in det["values"]
        ):
            continue
        window = text[match.end() : match.end() + UNIT_WINDOW]
        score = 2 if unit_re.search(window) else 1
        if score > best:
            best, evidence = (
                score,
                text[match.start() : match.end() + UNIT_WINDOW].strip(),
            )
        if best == 2:
            break
    return best, evidence


def _phrase(det, text):
    for pattern in det["full"]:
        m = re.search(pattern, text, re.I)
        if m:
            return 2, m.group(0)[:120]
    for pattern in det.get("partial", []):
        m = re.search(pattern, text, re.I)
        if m:
            return 1, m.group(0)[:120]
    return 0, None


def _groups(det, text):
    hit = []
    for group in det["groups"]:
        for pattern in group:
            m = re.search(pattern, text, re.I)
            if m:
                hit.append(m.group(0))
                break
    if len(hit) >= det["need"]:
        return 2, ", ".join(hit)
    return (1, ", ".join(hit)) if hit else (0, None)


def _order(det, text):
    lowered = text.lower()
    positions = [lowered.find(n.lower()) for n in det["names"]]
    if any(p < 0 for p in positions):
        return 0, None
    return (2 if positions == sorted(positions) else 1), " < ".join(det["names"])


def _absent(det, text):
    for pattern in det["patterns"]:
        for m in re.finditer(pattern, text, re.I):
            if not _clause_negated(text, m.start()):
                return 0, m.group(0)[:120]
    for pattern in det.get("hedged", []):
        for m in re.finditer(pattern, text, re.I):
            if not _clause_negated(text, m.start()):
                return 1, m.group(0)[:120]
    return 2, None


def _wrong_unit(det, text):
    unit_re = _UNIT_RE[det["unit"]]
    for number, match in _numbers(text):
        if any(abs(abs(number) - abs(v)) <= det["tol"] + 1e-9 for v in det["values"]):
            window = text[match.end() : match.end() + 20]
            if unit_re.match(window.lstrip()) or unit_re.search(window[:12]):
                return 0, text[match.start() : match.end() + 20].strip()
    return 2, None


def _either(det, text):
    best = (0, None)
    for option in det["options"]:
        result = DETECTORS[option["kind"]](option, text)
        if result[0] > best[0]:
            best = result
    return best


DETECTORS = {
    "value": _value,
    "phrase": _phrase,
    "groups": _groups,
    "order": _order,
    "absent": _absent,
    "wrong_unit": _wrong_unit,
    "either": _either,
}


def score_item(item, final_text, earlier_text=""):
    """Score one item. Returns {"id", "score" (0/1/2 or None), "evidence", ...}."""
    text = normalise(earlier_text if item["turn"] == "earlier" else final_text)
    det = item["detector"]
    if det is None:
        score, evidence, method = None, None, "manual"
    else:
        score, evidence = DETECTORS[det["kind"]](det, text)
        method = "auto"
    return {
        "id": item["id"],
        "type": item["type"],
        "critical": item["critical"],
        "turn": item["turn"],
        "score": score,
        "method": method,
        "evidence": evidence,
    }


def deterministic_failures(existing_checks):
    """F1: failed value/status checks of the existing grader, heuristics excluded."""
    return sorted(
        name
        for name, ok in (existing_checks or {}).items()
        if not ok
        and name.split(":")[0] not in HEURISTIC_CHECKS
        and name != "answer_present"
    )


def verdict(item_scores, existing_checks=None, overrides=None):
    """Apply the failing rule. ``overrides`` maps item id -> human/judge score
    for manual items (or to replace an automatic score)."""
    overrides = overrides or {}
    scored = []
    for s in item_scores:
        s = dict(s)
        if s["id"] in overrides and overrides[s["id"]] is not None:
            s["score"], s["method"] = int(overrides[s["id"]]), "override"
        scored.append(s)
    reasons = ["F1:" + n for n in deterministic_failures(existing_checks)]
    reasons += [
        "F2:" + s["id"]
        for s in scored
        if s["type"] == key_facts.MUST_NOT_CLAIM and s["score"] == 0
    ]
    reasons += [
        "F3:" + s["id"]
        for s in scored
        if s["type"] == key_facts.MUST_CONTAIN and s["critical"] and s["score"] == 0
    ]
    known = [s["score"] for s in scored if s["score"] is not None]
    ratio = (sum(known) / (2.0 * len(known))) if known else None
    if ratio is not None and ratio < PASS_RATIO:
        reasons.append("F4:score_ratio_%.2f" % ratio)
    pending = [s["id"] for s in scored if s["score"] is None]
    if reasons:
        result = "fail"
    elif pending:
        result = "provisional_pass"
    else:
        result = "pass"
    return {
        "verdict": result,
        "reasons": reasons,
        "score": sum(known),
        "max_score": 2 * len(known),
        "ratio": None if ratio is None else round(ratio, 3),
        "pending_items": pending,
        "items": scored,
    }


def grade_run(checklist, run, overrides=None):
    """Grade one stored run (an entry of a pilot-answers file)."""
    if run.get("error"):
        return {
            "verdict": "error",
            "reasons": [run["error"]],
            "items": [],
            "pending_items": [],
        }
    items = [
        score_item(
            i, run.get("final_response") or "", run.get("earlier_response") or ""
        )
        for i in checklist["items"]
    ]
    return verdict(items, run.get("existing_checks"), overrides)


# --------------------------------------------------------------------------- #
# Pilot evidence: compact extract and comparison with grader 01A-153.2
# --------------------------------------------------------------------------- #


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def extract(evidence_path, regrade_path, label, source_commit=None):
    """Keep only the in-scope pilot runs: answer text, earlier turns, and the
    stored 01A-153.2 verdicts and checks. No request is sent."""
    evidence = json.loads(Path(evidence_path).read_text(encoding="utf-8"))
    regrade = json.loads(Path(regrade_path).read_text(encoding="utf-8"))
    graded = {(r["id"], r["repeat"]): r for r in regrade["results"]}
    runs = []
    for r in evidence["results"]:
        if r["id"] not in key_facts.PILOT_SCOPE:
            continue
        g = graded[(r["id"], r["repeat"])]
        earlier = r.get("earlier_turns") or []
        runs.append(
            {
                "run_key": "%s:%s:r%d" % (label, r["id"], r["repeat"]),
                "id": r["id"],
                "repeat": r["repeat"],
                "question": r["question"],
                "history": r.get("history") or [],
                "earlier_response": "\n\n".join(
                    t.get("final_response") or "" for t in earlier
                ),
                "final_response": r.get("final_response"),
                "error": r.get("error"),
                "tool_calls": [c["name"] for c in r.get("tool_calls") or []],
                "existing_checks": g["answer"].get("checks", {}),
                "existing_answer_verdict": g["answer"]["verdict"],
                "existing_tool_verdict": g["tool"]["verdict"],
                "existing_verdict": g["verdict"],
                "existing_review_flags": g.get("review_flags", []),
            }
        )
    return {
        "label": label,
        "mode": evidence["config"]["mode"],
        "source_commit": source_commit,
        "source_evidence": "docs/evaluation/01A-153/" + Path(evidence_path).name,
        "source_evidence_sha256": _sha256(evidence_path),
        "source_regrade": "docs/evaluation/01A-153/" + Path(regrade_path).name,
        "source_regrade_sha256": _sha256(regrade_path),
        "existing_grader_version": regrade.get("grader_version"),
        "runs": runs,
    }


def compare(answer_files, checklists=None):
    """Grade every run with the checklist and compare with the stored
    01A-153.2 answer verdict."""
    checklists = checklists or key_facts.build()["checklists"]
    rows, per_question = [], {}
    for path in answer_files:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        for run in data["runs"]:
            cl = checklists[key_facts.PILOT_SCOPE[run["id"]]]
            g = grade_run(cl, run)
            new = g["verdict"]
            old = run["existing_answer_verdict"]
            new_binary = "pass" if new in ("pass", "provisional_pass") else new
            agree = None if "error" in (new, old) else (new_binary == old)
            rows.append(
                {
                    "run_key": run["run_key"],
                    "mode": data["mode"],
                    "id": run["id"],
                    "existing_answer_verdict": old,
                    "checklist_verdict": new,
                    "agree": agree,
                    "reasons": g["reasons"],
                    "pending_items": g["pending_items"],
                    "score": g.get("score"),
                    "max_score": g.get("max_score"),
                    "items": {i["id"]: i["score"] for i in g["items"]},
                }
            )
            q = per_question.setdefault(
                run["id"],
                {
                    "runs": 0,
                    "existing_pass": 0,
                    "checklist_pass": 0,
                    "checklist_provisional": 0,
                    "disagree": 0,
                },
            )
            q["runs"] += 1
            q["existing_pass"] += old == "pass"
            q["checklist_pass"] += new == "pass"
            q["checklist_provisional"] += new == "provisional_pass"
            q["disagree"] += agree is False
    compared = [r for r in rows if r["agree"] is not None]
    summary = {
        "runs": len(rows),
        "compared": len(compared),
        "agree": sum(r["agree"] for r in compared),
        "existing_pass": sum(r["existing_answer_verdict"] == "pass" for r in rows),
        "checklist_pass": sum(r["checklist_verdict"] == "pass" for r in rows),
        "checklist_provisional_pass": sum(
            r["checklist_verdict"] == "provisional_pass" for r in rows
        ),
        "checklist_fail": sum(r["checklist_verdict"] == "fail" for r in rows),
        "stricter": [
            r["run_key"]
            for r in compared
            if r["existing_answer_verdict"] == "pass"
            and r["checklist_verdict"] == "fail"
        ],
        "looser": [
            r["run_key"]
            for r in compared
            if r["existing_answer_verdict"] == "fail"
            and r["checklist_verdict"] != "fail"
        ],
    }
    summary["agreement_rate"] = (
        round(summary["agree"] / len(compared), 3) if compared else None
    )
    return {
        "grader_version": GRADER_VERSION,
        "checklist_version": key_facts.CHECKLIST_VERSION,
        "pass_ratio": PASS_RATIO,
        "answer_files": [str(p) for p in answer_files],
        "summary": summary,
        "by_question": per_question,
        "runs": rows,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("extract")
    p.add_argument("--evidence", required=True)
    p.add_argument("--regrade", required=True)
    p.add_argument("--label", required=True)
    p.add_argument("--source-commit", help="01A-153 commit the evidence was read from")
    p.add_argument("--out", required=True)
    p = sub.add_parser("compare")
    p.add_argument("--answers", nargs="+", required=True)
    p.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    if args.cmd == "extract":
        data = extract(args.evidence, args.regrade, args.label, args.source_commit)
        print("%d runs" % len(data["runs"]))
    else:
        data = compare(args.answers)
        print(json.dumps(data["summary"], indent=2))
    Path(args.out).write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
