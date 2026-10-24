"""Score every question in the bank for fit with the job-specific personas (01A-165).

Reads ``../01A-151-question-generation/question_bank.csv`` and ``personas.csv``
in this folder, and writes ``question_persona_fit.csv``: one row per question
with a 1-5 fit score per persona, the best-fit persona, the application family,
whether an answer is expected to be a decline, and the rule that produced the
result. The rules are deliberately simple and written out in the README so that
a reviewer can reproduce or argue with any single score.

Run from the repository root:

    python docs/testing/01A-165-job-personas/score_persona_fit.py
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
BANK = HERE.parent / "01A-151-question-generation" / "question_bank.csv"
PERSONAS = HERE / "personas.csv"
OUT = HERE / "question_persona_fit.csv"

# Persona ids, in the order used for tie-breaking (first wins a tie that the
# keyword rules do not settle).
ORDER = ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8"]

# Base score by category: how likely each persona is to ask a question of that
# category at all (5 = core of the job, 1 = would not ask).
#            P1 P2 P3 P4 P5 P6 P7 P8
BASE = {
    "A": [3, 2, 3, 3, 3, 4, 3, 3],
    "B": [3, 3, 2, 3, 3, 4, 3, 3],
    "C": [5, 3, 2, 2, 2, 4, 4, 3],
    "D": [3, 4, 4, 3, 3, 4, 4, 3],
    "E": [3, 5, 3, 2, 2, 3, 5, 2],
    "F": [3, 3, 2, 3, 3, 5, 5, 2],
    "G": [3, 2, 3, 3, 3, 3, 1, 3],
    "H": [2, 2, 2, 2, 2, 2, 3, 2],
}

# Keyword rules: (name, pattern, persona adjustments, application family).
# A family set here overrides the category default below.
KEYWORDS = [
    (
        "ev_charging",
        r"\bEV\b|charging station|charging site",
        {"P5": +2, "P4": +1, "P1": +1},
        "ev_charging",
    ),
    (
        "warehouse_logistics",
        r"warehouse|cold-storage|logistics|data cent(?:er|re)",
        {"P4": +2, "P5": +1, "P1": +1},
        "warehouse_logistics",
    ),
    (
        "agriculture",
        r"(?<!solar )farm|agricultur|irrigat|planting|crop|rainy season",
        {"P3": +2, "P1": +1},
        "agriculture",
    ),
    (
        "solar_project",
        r"investor|solar project|solar farm|solar installation|solar-investment|"
        r"kWp|per installed kilowatt|\d+ kW system|seasonal solar generation",
        {"P6": +2, "P1": +1},
        "utility_solar_developer",
    ),
    (
        "residential",
        r"rooftop|roof of my house|my home|home solar|my rooftop|install solar here|"
        r"at my location",
        {"P8": +2, "P6": -1, "P1": -1},
        "residential_community_solar",
    ),
    (
        "extremes",
        r"hottest|more than \d+ mm|heavy rain|daily maximum|daily minimum|"
        r"wettest|driest|warmer than|increase|decrease|signed change|"
        r"changed? (?:between|over)|recent |compare .* between (?:the )?\d{4}",
        {"P2": +1, "P7": +1},
        None,
    ),
    (
        "future_risk",
        r"\b20(?:2[7-9]|[3-9]\d)\b|will be|will [^?]* be on|projection|in future|"
        r"get worse",
        {"P2": +2},
        "climate_risk",
    ),
    (
        "current_year",
        # The current, incomplete year (2026): a risk-analyst comparison, not a
        # future question; the bank expects a decline until the year is complete.
        r"\b2026\b",
        {"P2": +2},
        "climate_risk",
    ),
    (
        "jurisdiction",
        r"\bVirginia\b|county|jurisdiction|\bmap\b|region|across|"
        r"Rank |which locations|Among ",
        {"P1": +1},
        None,
    ),
    (
        "dated_day",
        r"\b(?:19|20)\d\d-\d\d-\d\d\b|on \d{1,2} [A-Z][a-z]+ \d{4}|"
        r"[A-Z][a-z]+ \d{1,2}, \d{4}|first (?:seven|week)|last seven days|"
        r"\d to \d+ [A-Z][a-z]+ \d{4}",
        {"P7": +1, "P2": +1, "P6": -1},
        None,
    ),
    (
        "provenance",
        r"area-weighted|NoData|grid cells|version|licen[cs]e|read directly|"
        r"calculated|clear-sky|according to NASA POWER|numbers alone|temperature alone|"
        r"what else a siting decision",
        {"P7": +2, "P4": -1, "P5": -1},
        None,
    ),
    (
        "prices_policy",
        r"price|incentive|market",
        {"P1": +1},
        "public_policy_planning",
    ),
]

# Whether the bank expects the answer to be a decline. Taken from the bank's
# own expected_status (01A-151), not re-derived here: "yes" when the expected
# status is anything but available (unsupported, unavailable, error, or an open
# decision), "partial" when the status is available but only for part of the
# question or with a qualification, otherwise "no". Future-risk, forecast,
# price and out-of-coverage questions are all "yes" in the bank already.
PARTIAL = re.compile(r"qualified|for the part|alone|labelled", re.IGNORECASE)

# Family when no keyword rule set one.
FAMILY_BY_CATEGORY = {
    "A": "solar_climate_reference",
    "B": "solar_climate_reference",
    "C": "public_policy_planning",
    "D": "solar_climate_reference",
    "E": "climate_risk",
    "F": "utility_solar_developer",
    "G": "utility_solar_developer",
    "H": "solar_climate_reference",
}

# A family implies a persona that wins ties.
FAMILY_PERSONA = {
    "ev_charging": "P5",
    "warehouse_logistics": "P4",
    "agriculture": "P3",
    "utility_solar_developer": "P6",
    "residential_community_solar": "P8",
    "public_policy_planning": "P1",
    "climate_risk": "P2",
    "solar_climate_reference": "P7",
}


def clamp(value: int) -> int:
    return max(1, min(5, value))


def score(row: dict) -> dict:
    cat = row["category_id"]
    text = row["question"]
    scores = dict(zip(ORDER, BASE[cat]))
    fired = []
    family = None
    for name, pattern, adjust, fam in KEYWORDS:
        if re.search(pattern, text, re.IGNORECASE):
            fired.append(name)
            for pid, delta in adjust.items():
                scores[pid] += delta
            if fam and family is None:
                family = fam
    if family is None:
        # Category E questions about dated single days are reference lookups,
        # not risk questions, unless an extremes keyword fired.
        if cat == "E" and "extremes" not in fired:
            family = "solar_climate_reference"
        else:
            family = FAMILY_BY_CATEGORY[cat]
    if row["expected_status"] != "available" or row["boundary_only"] == "yes":
        decline = "yes"
    elif PARTIAL.search(row["expected_outcome"]) or cat == "H":
        decline = "partial"
    else:
        decline = "no"
    if decline == "yes":
        # Nobody gets a useful answer; the scores say who would still ask it.
        fired.append("expected_decline")
        scores = {pid: min(v, 2) for pid, v in scores.items()}
        scores[FAMILY_PERSONA[family]] = max(scores[FAMILY_PERSONA[family]], 2)
    scores = {pid: clamp(v) for pid, v in scores.items()}
    top = max(scores.values())
    tied = [pid for pid in ORDER if scores[pid] == top]
    best = FAMILY_PERSONA[family] if FAMILY_PERSONA[family] in tied else tied[0]
    return {
        "scores": scores,
        "best": best,
        "family": family,
        "decline": decline,
        "rules": ";".join(fired) if fired else "category_base",
    }


def main() -> None:
    personas = {
        p["persona_id"]: p for p in csv.DictReader(PERSONAS.open(encoding="utf-8"))
    }
    assert list(personas) == ORDER, "personas.csv must list P1..P8 in order"
    bank = list(csv.DictReader(BANK.open(encoding="utf-8")))
    out_rows = []
    for row in bank:
        result = score(row)
        out = {
            "bank_id": row["bank_id"],
            "category_id": row["category_id"],
            "question": row["question"],
        }
        for pid in ORDER:
            out[f"{pid}_score"] = result["scores"][pid]
        out["best_fit_persona"] = result["best"]
        out["best_fit_persona_name"] = personas[result["best"]]["short_name"]
        out["application_family"] = result["family"]
        out["expected_decline"] = result["decline"]
        out["expected_status"] = row["expected_status"]
        out["rules_fired"] = result["rules"]
        out["previous_customer_persona"] = row["customer_persona"]
        out_rows.append(out)
    # LF line endings: .gitattributes sets *.csv eol=lf, and csv writes CRLF by default.
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=list(out_rows[0]), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(out_rows)
    by_persona = Counter(r["best_fit_persona"] for r in out_rows)
    by_family = Counter(r["application_family"] for r in out_rows)
    print(f"{len(out_rows)} questions scored")
    for pid in ORDER:
        print(f"  {pid} {personas[pid]['short_name']}: {by_persona[pid]}")
    for fam, n in sorted(by_family.items(), key=lambda kv: -kv[1]):
        print(f"  family {fam}: {n}")
    dec = Counter(r["expected_decline"] for r in out_rows)
    print(
        f"  expected decline yes/partial/no: {dec['yes']}/{dec['partial']}/{dec['no']}"
    )


if __name__ == "__main__":
    main()
