"""01A-156: check the job-specific personas and the expanded question bank.

01A-156 was delivered through two subtasks: the personas and the
question-to-persona mapping (01A-165) and the expansion of the bank to about
250 questions (01A-166). This script checks the combined result against every
01A-156 exit criterion that data can decide, and prints one line per check.

Usage (from the repository root):
    python scripts/validation/check_01A_156_personas_and_bank.py
    python scripts/validation/check_01A_156_personas_and_bank.py --out evidence.json
"""

import argparse
import collections
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BANK = ROOT / "docs/testing/01A-151-question-generation/question_bank.csv"
PERSONAS = ROOT / "docs/testing/01A-165-job-personas/personas.csv"
FIT_161 = ROOT / "docs/testing/01A-165-job-personas/question_persona_fit.csv"
INDEX = (
    ROOT
    / "docs/testing/01A-166-question-bank-expansion/question_persona_application_250.csv"
)

PERSONA_FIELDS = [
    "role",
    "organisation_type",
    "decisions",
    "typical_questions",
    "sources_tools",
    "must_not_be_told",
    "categories",
    "application_family",
    "risk_framing",
]
FAMILIES = {
    "public_policy_planning",
    "climate_risk",
    "agriculture",
    "warehouse_logistics",
    "ev_charging",
    "utility_solar_developer",
    "solar_climate_reference",
    "residential_community_solar",
}
FUTURE = re.compile(
    r"\b20(?:2[7-9]|[3-9]\d)\b|\bwill be\b|\bforecast|\bnext (?:week|month|year|season)",
    re.IGNORECASE,
)
# The 01A-165 rule for expected_decline, plus the evidence-plus-decline wording
# that 01A-166 uses for its partial-answer policy questions (B242-B250).
PARTIAL = re.compile(
    r"qualified|for the part|alone|labelled|evidence that can be answered",
    re.IGNORECASE,
)
HARD_SHARE = (0.10, 0.20)  # about 10-20 % of the bank fully unsupported
FIRST_NEW = 162


def read(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def expected_decline(row):
    if row["expected_status"] != "available" or row["boundary_only"] == "yes":
        return "yes"
    if PARTIAL.search(row["expected_outcome"]) or row["category_id"][:1] == "H":
        return "partial"
    return "no"


def checks():
    bank = read(BANK)
    personas = {p["persona_id"]: p for p in read(PERSONAS)}
    fit = {r["bank_id"]: r for r in read(FIT_161)}
    index = {r["bank_id"]: r for r in read(INDEX)}
    by_id = {r["bank_id"]: r for r in bank}
    new = [r for r in bank if int(r["bank_id"][1:]) >= FIRST_NEW]
    results = []

    def add(name, ok, detail):
        results.append(
            {"check": name, "result": "PASS" if ok else "FAIL", "detail": detail}
        )

    # 1. personas
    names = {pid: p["short_name"].lower() for pid, p in personas.items()}
    policy = [pid for pid, n in names.items() if "policy" in n]
    risk = [pid for pid, n in names.items() if "risk" in n]
    add(
        "at least 6 job-specific personas incl. policy and climate-risk",
        len(personas) >= 6 and policy and risk,
        f"{len(personas)} personas; policy {policy}; climate-risk {risk}",
    )
    empty = [
        f"{pid}.{f}"
        for pid, p in personas.items()
        for f in PERSONA_FIELDS
        if not p[f].strip()
    ]
    add(
        "every persona has role, decisions, questions, tools, limits, categories",
        not empty,
        "all fields filled" if not empty else "empty: " + ", ".join(empty),
    )
    historical = [
        pid
        for pid, p in personas.items()
        if "historical" in p["risk_framing"].lower()
        or "long-term average" in p["risk_framing"].lower()
    ]
    add(
        "risk framing on historical or long-term data for every persona",
        len(historical) == len(personas),
        f"{len(historical)} of {len(personas)}",
    )

    # 2. bank
    ids = [r["bank_id"] for r in bank]
    wording = collections.Counter(r["question"].strip().lower() for r in bank)
    dups = [q for q, c in wording.items() if c > 1]
    add(
        "bank grown toward about 250, unique ids, no repeated wording",
        len(bank) >= 240 and len(set(ids)) == len(ids) and not dups,
        f"{len(bank)} questions, {len(set(ids))} ids, {len(dups)} repeated wordings",
    )
    bad = [
        r["bank_id"]
        for r in new
        if r["review_state"] != "accepted"
        or not r["answer_spec"]
        or not r["expected_answer"]
        or r["answer_error"]
    ]
    add(
        "new questions reviewed and given calculated expected answers",
        not bad,
        f"{len(new)} new; problems: {bad or 'none'}",
    )
    unsupported = sum(r["expected_status"] == "unsupported" for r in bank)
    share = unsupported / len(bank)
    add(
        "about 10-20 % of the bank deliberately unsupported (impossible)",
        HARD_SHARE[0] <= share <= HARD_SHARE[1],
        f"{unsupported}/{len(bank)} = {share:.1%} unsupported; "
        f"{sum(r['expected_status'] != 'available' for r in bank)} not available in all",
    )
    future = [
        r["bank_id"]
        for r in bank
        if FUTURE.search(r["question"])
        and r["expected_status"] == "available"
        and r["boundary_only"] != "yes"
        and not PARTIAL.search(r["expected_outcome"])
    ]
    add(
        "future-risk questions are expected declines",
        not future,
        "all declined or partial" if not future else "answered: " + ", ".join(future),
    )

    # 3. persona and application-family index
    add(
        "index covers exactly the bank",
        set(index) == set(by_id),
        f"{len(index)} index rows, {len(by_id)} bank rows",
    )
    missing = [
        k
        for k, r in index.items()
        if r["best_fit_persona"] not in personas
        or r["application_family"] not in FAMILIES
    ]
    add(
        "every question tagged with a persona and an application family",
        not missing,
        (
            "all bank rows tagged"
            if not missing
            else "missing or unknown: " + ", ".join(missing)
        ),
    )
    changed = [
        k
        for k in fit
        if (fit[k]["best_fit_persona"], fit[k]["application_family"])
        != (index[k]["best_fit_persona"], index[k]["application_family"])
    ]
    add(
        "original 161 rows keep the 01A-165 mapping",
        not changed,
        "unchanged" if not changed else "changed: " + ", ".join(changed),
    )
    status = [
        k for k in index if index[k]["expected_status"] != by_id[k]["expected_status"]
    ]
    add(
        "index expected_status equals the bank",
        not status,
        "equal" if not status else "differs: " + ", ".join(status),
    )
    wrong = [
        k for k in index if index[k]["expected_decline"] != expected_decline(by_id[k])
    ]
    counts = collections.Counter(index[k]["expected_decline"] for k in index)
    add(
        "expected_decline follows the bank's expected_status",
        not wrong,
        f"yes/partial/no = {counts['yes']}/{counts['partial']}/{counts['no']}"
        + ("" if not wrong else "; wrong: " + ", ".join(wrong)),
    )
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, help="write the results as JSON")
    args = parser.parse_args(argv)
    results = checks()
    for r in results:
        print(f"{r['result']}  {r['check']}: {r['detail']}")
    failed = sum(r["result"] == "FAIL" for r in results)
    print(
        f"RESULT: {'PASS' if not failed else 'FAIL'} ({len(results) - failed} of {len(results)} checks)"
    )
    if args.out:
        args.out.write_text(
            json.dumps({"task": "01A-156", "checks": results}, indent=2) + "\n",
            encoding="utf-8",
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
