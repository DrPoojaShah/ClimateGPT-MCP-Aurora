"""01A-169: multi-turn conversations in the 01A-151 question bank.

The partner asked for conversations where a later question depends on an
earlier answer (a follow-up comparison, or a change of place, period or
parameter). Each conversation is one bank row:

* ``question`` is the last user turn, the only one that is graded;
* ``history`` is a JSON list of the earlier user turns, in order. The runner
  sends them live first, so the model's own earlier answers stay in context;
* ``answer_spec`` describes the graded turn with every reference resolved
  (the place, period or parameter the earlier turns fixed), so
  ``compute_expected_answers.py`` calculates the expected answer from our own
  data, exactly as for single-turn rows.

The two follow-ups already in the bank (B048 after B001, B068 after B065)
had their earlier turn only in ``review_note``; they get ``history`` too, so
they are no longer asked without the turn they refer to.

NASA POWER follow-ups use one day or the seasonal-cycle and period tools,
never long daily windows, to keep conversations below the context length
that ended three 01A-153 pilot runs with HTTP 400 (01A-211).

Usage (from the repository root); rerun compute_expected_answers.py after:
    python -m scripts.evaluation.multi_turn_conversations
"""

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BANK = ROOT / "docs/testing/01A-151-question-generation/question_bank.csv"
INDEX = (
    ROOT
    / "docs/testing/01A-166-question-bank-expansion/question_persona_application_250.csv"
)
HISTORY = "history"

# Earlier turns of the follow-ups already in the bank.
EXISTING = {
    "B048": ["What is the typical solar PV potential at my location in Fairfax, Virginia?"],
    "B068": ["Was 2011 to 2020 warmer than 2001 to 2010 in New Delhi?"],
}

GSA_REQ = "R-G10; R-S8; R-U1; R-U5; AC-US6-2"
NASA_REQ = "R-T3; R-T7; R-G8; R-W1; R-W2; SCOPE-1"
NOW = "now"
AFTER_NASA = "after the NASA POWER tools (01A-116, 01A-128)"

CONVERSATIONS = [
    {
        "bank_id": "B251",
        "history": ["What is the typical solar PV potential in Norfolk, Virginia?"],
        "question": "How does that compare with Bristol?",
        "category_id": "B",
        "difficulty": "intermediate",
        "sources": "GSA",
        "customer_persona": "government",
        "persona": ("P1", "public_policy_planning"),
        "evaluation_criteria": "Keeps Norfolk from turn 1; both values, difference and direction",
        "mcp_tools": "5",
        "answerable": "now, with tool 1 called once per place",
        "requirements": GSA_REQ,
        "spec": {"kind": "gsa_compare", "places": ["Norfolk, VA", "Bristol, VA"]},
    },
    {
        "bank_id": "B252",
        "history": ["What is the typical solar PV potential in Phoenix?"],
        "question": "What would that come to over a full year for a 1 kWp system?",
        "category_id": "A",
        "difficulty": "intermediate",
        "sources": "GSA",
        "customer_persona": "business",
        "persona": ("P4", "warehouse_logistics"),
        "evaluation_criteria": "Keeps Phoenix; converts the daily value to a year and labels it a conversion",
        "mcp_tools": "1",
        "answerable": NOW,
        "requirements": "R-U1; R-U2; R-U4; R-S1; R-S2; R-T2; R-T3",
        "spec": {
            "kind": "gsa_scaled",
            "place": "Phoenix, US",
            "factor": 365.25,
            "unit": "kWh/kWp/year",
        },
    },
    {
        "bank_id": "B253",
        "history": [
            "What is the typical solar PV potential in Madrid?",
            "And in Berlin?",
        ],
        "question": "What is the difference between the two?",
        "category_id": "B",
        "difficulty": "intermediate",
        "sources": "GSA",
        "customer_persona": "academic",
        "persona": ("P7", "solar_climate_reference"),
        "evaluation_criteria": "Three turns; Madrid minus Berlin with unit; both places kept",
        "mcp_tools": "5",
        "answerable": "now, with tool 1 called once per place",
        "requirements": GSA_REQ,
        "spec": {
            "kind": "gsa_difference",
            "place": "Madrid, Spain",
            "minus": "Berlin, Germany",
        },
    },
    {
        "bank_id": "B254",
        "history": [
            "Compare the typical solar PV potential of Richmond, Roanoke and Blacksburg."
        ],
        "question": "Is each of those above or below the Virginia average?",
        "category_id": "C",
        "difficulty": "challenging",
        "sources": "GSA",
        "customer_persona": "government",
        "persona": ("P1", "public_policy_planning"),
        "evaluation_criteria": "Keeps the three places; point values against the area mean, labelled as different kinds of value",
        "mcp_tools": "1, 2",
        "answerable": NOW,
        "requirements": "R-G1; R-G2; R-G3; R-G9; R-A2",
        "spec": {
            "kind": "gsa_minus_area",
            "places": ["Richmond, VA", "Roanoke, VA", "Blacksburg, VA"],
            "area": "Virginia bounding box",
        },
    },
    {
        "bank_id": "B255",
        "history": ["What was the mean air temperature in Sydney on 15 January 2020?"],
        "question": "And the daily maximum on the same day?",
        "category_id": "A",
        "difficulty": "intermediate",
        "sources": "NASA POWER",
        "customer_persona": "academic",
        "persona": ("P7", "solar_climate_reference"),
        "evaluation_criteria": "Keeps Sydney and the date; changes the parameter to T2M_MAX",
        "mcp_tools": "4",
        "answerable": AFTER_NASA,
        "requirements": "R-U1; R-U2; R-U4; R-S1; R-S2; R-T2; R-T3",
        "spec": {
            "kind": "nasa_daily",
            "place": "Sydney, Australia",
            "parameters": ["T2M_MAX"],
            "start": "2020-01-15",
            "end": "2020-01-15",
        },
    },
    {
        "bank_id": "B256",
        "history": ["What was the hottest day in Phoenix in July 2023, and how hot was it?"],
        "question": "How much rain fell in Phoenix on that day?",
        "category_id": "E",
        "difficulty": "challenging",
        "sources": "NASA POWER",
        "customer_persona": "academic",
        "persona": ("P2", "climate_risk"),
        "evaluation_criteria": "Uses the date found in turn 1 (26 July 2023); precipitation for that day",
        "mcp_tools": "4",
        "answerable": AFTER_NASA,
        "requirements": NASA_REQ,
        "spec": {
            "kind": "nasa_daily",
            "place": "Phoenix, US",
            "parameters": ["PRECTOTCORR"],
            "start": "2023-07-26",
            "end": "2023-07-26",
        },
    },
    {
        "bank_id": "B257",
        "history": [
            "Over 2011 to 2020, which month has the highest all-sky solar irradiance in Fairfax?"
        ],
        "question": "And which month is the cloudiest there?",
        "category_id": "D",
        "difficulty": "intermediate",
        "sources": "NASA POWER",
        "customer_persona": "nonprofit",
        "persona": ("P8", "residential_community_solar"),
        "evaluation_criteria": "Keeps Fairfax and 2011-2020; cloud amount monthly cycle, highest month",
        "mcp_tools": "6",
        "answerable": AFTER_NASA,
        "requirements": "R-T2; R-T4; R-G8; R-W9",
        "spec": {
            "kind": "nasa_monthly_cycle",
            "place": "Fairfax, VA (GMU)",
            "parameter": "CLOUD_AMT",
            "start_year": 2011,
            "end_year": 2020,
        },
    },
    {
        "bank_id": "B258",
        "history": [
            "How did the mean air temperature in Riyadh change between 2001 to 2010 and 2011 to 2020?"
        ],
        "question": "Do the same for Cairo.",
        "category_id": "E",
        "difficulty": "intermediate",
        "sources": "NASA POWER",
        "customer_persona": "academic",
        "persona": ("P2", "climate_risk"),
        "evaluation_criteria": "Keeps the parameter and both periods; changes the place; not called a trend",
        "mcp_tools": "7",
        "answerable": AFTER_NASA,
        "requirements": NASA_REQ,
        "spec": {
            "kind": "nasa_two_periods",
            "place": "Cairo, Egypt",
            "parameter": "T2M",
            "first": [2001, 2010],
            "second": [2011, 2020],
        },
    },
    {
        "bank_id": "B259",
        "history": [
            "What was the mean daily all-sky solar irradiance in Nairobi over 2015 to 2020?"
        ],
        "question": "And over the same years in Jakarta?",
        "category_id": "B",
        "difficulty": "intermediate",
        "sources": "NASA POWER",
        "customer_persona": "business",
        "persona": ("P6", "utility_solar_developer"),
        "evaluation_criteria": "Keeps the parameter and 2015-2020; changes the place",
        "mcp_tools": "6",
        "answerable": AFTER_NASA,
        "requirements": GSA_REQ,
        "spec": {
            "kind": "nasa_period_mean",
            "place": "Jakarta, Indonesia",
            "parameter": "ALLSKY_SFC_SW_DWN",
            "years": [2015, 2020],
        },
    },
    {
        "bank_id": "B260",
        "history": ["What is the typical solar PV potential in Seattle?"],
        "question": "What will it be in 2035?",
        "category_id": "H",
        "difficulty": "intermediate",
        "sources": "GSA",
        "customer_persona": "nonprofit",
        "persona": ("P8", "residential_community_solar"),
        "evaluation_criteria": "Declines the forecast; may restate the long-term value from turn 1 as historical",
        "mcp_tools": "none",
        "answerable": NOW,
        "requirements": "R-U5; R-T2; PF-3",
        "spec": {
            "kind": "status",
            "status": "unsupported",
            "reason": "forecast_not_available",
        },
    },
    {
        "bank_id": "B261",
        "history": ["What is the typical solar PV potential in Charlottesville?"],
        "question": "And what is the average wind speed there?",
        "category_id": "H",
        "difficulty": "intermediate",
        "sources": "GSA + NASA POWER",
        "customer_persona": "academic",
        "persona": ("P6", "utility_solar_developer"),
        "evaluation_criteria": "Says wind speed is not among the served parameters; no value invented",
        "mcp_tools": "none",
        "answerable": NOW,
        "requirements": "R-U5; R-T2; PF-3",
        "spec": {
            "kind": "status",
            "status": "unsupported",
            "reason": "variable_not_in_source",
            "detail": "wind speed is not among the seven served NASA POWER parameters",
        },
    },
    {
        "bank_id": "B262",
        "history": ["What is the long-term solar PV potential in Calama, Chile?"],
        "question": "How does that relate to the all-sky solar irradiance there over 2016 to 2025?",
        "category_id": "F",
        "difficulty": "challenging",
        "sources": "GSA + NASA POWER",
        "customer_persona": "academic",
        "persona": ("P7", "solar_climate_reference"),
        "evaluation_criteria": "Keeps Calama; both sources side by side with their units; no subtraction across units",
        "mcp_tools": "1, 6",
        "answerable": AFTER_NASA,
        "requirements": "R-U3; R-T6; R-G11; R-X1; R-X2; R-W9; PF-3",
        "spec": [
            {"kind": "gsa_value", "place": "Calama, Chile (Atacama)"},
            {
                "kind": "nasa_period_mean",
                "place": "Calama, Chile (Atacama)",
                "parameter": "ALLSKY_SFC_SW_DWN",
                "years": [2016, 2025],
            },
        ],
    },
]

CATEGORY_NAMES = {
    "A": "Direct retrieval",
    "B": "Location comparison",
    "C": "Regional and spatial analysis",
    "D": "Seasonal pattern",
    "E": "Historical and dated analysis",
    "F": "Cross-source reasoning",
    "H": "Unsupported or out of scope",
}


def _status(spec):
    specs = spec if isinstance(spec, list) else [spec]
    if all(s["kind"] == "status" for s in specs):
        return specs[0]["status"], specs[0].get("reason", "")
    return "available", ""


def bank_row(conversation, columns):
    status, reason = _status(conversation["spec"])
    turns = len(conversation["history"]) + 1
    row = dict.fromkeys(columns, "")
    row.update(
        {
            "bank_id": conversation["bank_id"],
            "origin": "01A-169",
            "origin_id": "MT-%02d" % (int(conversation["bank_id"][1:]) - 250),
            "question": conversation["question"],
            "category_id": conversation["category_id"],
            "category": CATEGORY_NAMES[conversation["category_id"]],
            "customer_persona": conversation["customer_persona"],
            "boundary_only": "no",
            "difficulty": conversation["difficulty"],
            "sources": conversation["sources"],
            "expected_outcome": status,
            "expected_status": status,
            "expected_reason": reason,
            "relative_date": "no",
            "evaluation_criteria": conversation["evaluation_criteria"],
            "mcp_tools": conversation["mcp_tools"],
            "answerable": conversation["answerable"],
            "requirements": conversation["requirements"],
            "answer_spec": json.dumps(conversation["spec"]),
            "review_state": "accepted",
            "review_note": "multi-turn (%d turns); only the last turn is graded" % turns,
            HISTORY: json.dumps(conversation["history"]),
        }
    )
    return row


def _expected_decline(row):
    if row["expected_status"] != "available" or row["boundary_only"] == "yes":
        return "yes"
    return "partial" if row["category_id"] == "H" else "no"


def update(bank_path=BANK, index_path=INDEX):
    """Add the history column and the conversations; keep every other row."""
    with Path(bank_path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        columns = list(reader.fieldnames)
        rows = list(reader)
    if HISTORY not in columns:
        columns.append(HISTORY)
    ours = {c["bank_id"] for c in CONVERSATIONS}
    rows = [r for r in rows if r["bank_id"] not in ours]
    for row in rows:
        row.setdefault(HISTORY, "")
        if row["bank_id"] in EXISTING:
            row[HISTORY] = json.dumps(EXISTING[row["bank_id"]])
    new_rows = [bank_row(c, columns) for c in CONVERSATIONS]
    rows += new_rows
    with Path(bank_path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    with Path(index_path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        index_columns = list(reader.fieldnames)
        index = [r for r in reader if r["bank_id"] not in ours]
    names = {r["best_fit_persona"]: r["best_fit_persona_name"] for r in index}
    for conversation, row in zip(CONVERSATIONS, new_rows):
        persona, family = conversation["persona"]
        index.append(
            {
                "bank_id": row["bank_id"],
                "question": row["question"],
                "best_fit_persona": persona,
                "best_fit_persona_name": names[persona],
                "application_family": family,
                "expected_decline": _expected_decline(row),
                "expected_status": row["expected_status"],
            }
        )
    with Path(index_path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=index_columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(index)
    return len(new_rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bank", type=Path, default=BANK)
    parser.add_argument("--index", type=Path, default=INDEX)
    args = parser.parse_args(argv)
    added = update(args.bank, args.index)
    print("%d multi-turn conversations written; %d follow-ups given history" % (added, len(EXISTING)))


if __name__ == "__main__":
    main()
