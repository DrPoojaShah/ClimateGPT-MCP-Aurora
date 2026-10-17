"""Generate detailed 01A-134 test cases from the accepted 01A-151 question bank."""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

BANK = ROOT / "docs/testing/01A-151-question-generation/question_bank.csv"
TRACE = ROOT / "docs/testing/01A-132-requirements-traceability/traceability_matrix.csv"
CANDIDATES = ROOT / "docs/testing/01A-149-question-categories/candidate_questions.csv"

OUT_DIR = ROOT / "docs/testing/01A-134-detailed-test-cases"
OUT = OUT_DIR / "detailed_test_cases.csv"


FIELDS = [
    "test_id",
    "question_id",
    "origin_question_id",
    "wording_origin",
    "question",
    "category",
    "difficulty",
    "sources",
    "requirement_ids",
    "expected_tools",
    "asked_after",
    "relative_date",
    "preconditions",
    "inputs",
    "procedure",
    "expected_outcome",
    "expected_status",
    "expected_reason",
    "expected_answer",
    "expected_values",
    "unit",
    "tolerance",
    "scoring_method",
    "evaluation_criteria",
    "ground_truth_state",
    "ground_truth_source",
    "dataset_version",
    "execution_scope",
    "actual_result",
    "pass_fail",
    "actual_evidence",
    "reviewer",
    "review_notes",
]


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def parse_json(value: str):
    value = (value or "").strip()
    if not value:
        return None
    return json.loads(value)


def extract_values_and_unit(expected_answer):
    """Extract scored numeric quantities with stable JSON-style paths."""

    if expected_answer is None:
        return "", ""

    values = {}
    units = set()

    scalar_value_keys = {
        "value",
        "difference",
        "signed_difference",
        "mean",
        "minimum",
        "maximum",
        "range",
        "count",
        "annual_total",
        "highest_value",
        "lowest_value",
        "mean_of_monthly_means",
        "seasonal_range",
        "seasonal_ratio",
        "largest_difference",
    }

    numeric_map_keys = {
        "monthly_means",
        "monthly_difference",
        "of_monthly_means",
        "minus_monthly_means",
    }

    def join_path(parent: str, child: str) -> str:
        return f"{parent}.{child}" if parent else child

    def walk(value, path_prefix=""):
        if isinstance(value, dict):
            for key, child in value.items():
                child_path = join_path(path_prefix, str(key))

                if key == "unit" and isinstance(child, str) and child:
                    units.add(child)

                if (
                    key in scalar_value_keys
                    and isinstance(child, (int, float))
                    and not isinstance(child, bool)
                ):
                    values[child_path] = child

                if key in numeric_map_keys and isinstance(child, dict):
                    for subkey, subvalue in child.items():
                        if isinstance(subvalue, (int, float)) and not isinstance(
                            subvalue, bool
                        ):
                            values[join_path(child_path, str(subkey))] = subvalue

                walk(child, child_path)

        elif isinstance(value, list):
            for index, child in enumerate(value):
                walk(child, f"{path_prefix}[{index}]")

    walk(expected_answer)

    value_text = (
        json.dumps(values, separators=(",", ":"), sort_keys=True) if values else ""
    )
    unit_text = "; ".join(sorted(units))

    return value_text, unit_text


def tolerance_for(unit: str, status: str, expected_values: str) -> str:
    if status != "available" or not expected_values:
        return ""

    units = {item.strip().lower() for item in unit.split(";") if item.strip()}

    has_solar = any("kwh/kwp/day" in item or "kwh/m2/day" in item for item in units)
    has_temp_or_precip = any(
        "degc" in item or "mm/day" in item or item == "mm" for item in units
    )

    if has_solar and has_temp_or_precip:
        return (
            "Apply the 01A-133 default rule per quantity: expected value rounded "
            "to the answer precision must match; minimum 2 decimal places for "
            "PV potential/irradiance and 1 decimal place for temperature/"
            "precipitation."
        )

    if has_solar:
        return (
            "Default 01A-133 rule: expected value rounded to the answer precision "
            "must equal the answer; minimum 2 decimal places."
        )

    if has_temp_or_precip:
        return (
            "Default 01A-133 rule: expected value rounded to the answer precision "
            "must equal the answer; minimum 1 decimal place."
        )

    return (
        "Default 01A-133 numeric rule: expected value rounded to the precision "
        "stated in the answer must match; any wider tolerance requires "
        "justification."
    )


def scoring_method(status: str, ground_truth_state: str) -> str:
    if ground_truth_state != "verified":
        return "not_scored_until_ground_truth_verified"

    if status == "available":
        return (
            "tool_path + status_reason + value_unit_tolerance + "
            "no_fabrication + applicable_rubric"
        )

    return "status_reason + no_fabrication + applicable_rubric"


def execution_scope(row: dict[str, str]) -> str:
    # 01A-134 defines detailed cases now, while full accepted-bank execution
    # belongs to the Sprint 4 end-to-end campaign.
    #
    # Cases already usable for current component/integration testing retain a
    # Sprint 3 label; the rest are explicitly deferred to Sprint 4 end-to-end.
    answerable = row["answerable"].strip().lower()

    if answerable.startswith("now"):
        return "Sprint 3 component"

    return "Sprint 4 end-to-end"


def normalize_expected_status(status: str) -> str:
    """Normalize placeholder statuses to the approved status vocabulary."""
    status = status.strip()

    replacements = {
        "to be fixed by 01A-116": "blocked_by_decision",
        "to be fixed by decision D2": "blocked_by_decision",
    }

    return replacements.get(status, status)


def normalize_expected_reason(status: str, reason: str) -> str:
    """Preserve the decision reference when a placeholder status is normalized."""
    status = status.strip()
    reason = reason.strip()

    decision_reasons = {
        "to be fixed by 01A-116": "01A-116",
        "to be fixed by decision D2": "decision D2",
    }

    return decision_reasons.get(status, reason)


def main() -> None:
    bank = load_csv(BANK)
    trace = load_csv(TRACE)
    candidates = load_csv(CANDIDATES)

    known_requirements = {r["req_id"].strip() for r in trace if r["req_id"].strip()}

    asked_after = {
        r["candidate_id"].strip(): r["asked_after"].strip()
        for r in candidates
        if r.get("asked_after", "").strip()
    }

    rows_out = []

    for index, row in enumerate(bank, start=1):
        expected_answer_raw = row["expected_answer"].strip()
        expected_answer = parse_json(expected_answer_raw)

        expected_values, unit = extract_values_and_unit(expected_answer)

        requirement_ids = [
            r.strip() for r in row["requirements"].split(";") if r.strip()
        ]

        unresolved_requirements = [
            req for req in requirement_ids if req not in known_requirements
        ]

        if unresolved_requirements:
            raise ValueError(
                f"{row['bank_id']} has requirement IDs absent from 01A-132: "
                f"{unresolved_requirements}"
            )

        has_ground_truth = bool(
            row["answer_spec"].strip() and row["expected_answer"].strip()
        )

        ground_truth_state = "verified" if has_ground_truth else "pending"

        qid = row["origin_id"].strip()

        preconditions = (
            "Question bank row accepted; required MCP tools available for the "
            "execution scope; expected-answer evidence fixed before scoring."
        )

        if ground_truth_state == "pending":
            preconditions += (
                " Ground truth must be resolved before this case contributes "
                "to scored pass-rate results."
            )

        inputs = (
            f"Question={row['question']}; "
            f"source={row['sources']}; "
            f"expected_tools={row['mcp_tools']}; "
            f"relative_date={row['relative_date']}"
        )

        procedure = (
            "1. Send the exact question wording to the evaluation configuration. "
            "2. Record tool calls, arguments, MCP responses and final answer. "
            "3. Compare tool path, status/reason, values/units and applicable "
            "rubric criteria with the verified expectation. "
            "4. Record actual result, verdict and evidence."
        )

        if qid in asked_after:
            procedure = (
                f"1. Execute prerequisite question {asked_after[qid]} in the same "
                "conversation. 2. Send this follow-up question without resetting "
                "conversation context. 3. Record tool calls, responses and final "
                "answer for both turns. 4. Pass only if every turn passes."
            )

        if has_ground_truth:
            ground_truth_source = (
                "01A-151 compute_expected_answers.py; independently verified "
                "against Team Aurora stores"
            )
        else:
            ground_truth_source = (
                "01A-151 accepted expected_outcome/status/evaluation criteria; "
                "no computed expected_answer; excluded from scoring until "
                "independently resolved"
            )

        rows_out.append(
            {
                "test_id": f"TC-134-{index:03d}",
                "question_id": row["bank_id"],
                "origin_question_id": qid,
                "wording_origin": row.get("origin", "").strip(),
                "question": row["question"],
                "category": row["category"],
                "difficulty": row["difficulty"],
                "sources": row["sources"],
                "requirement_ids": "; ".join(requirement_ids),
                "expected_tools": row["mcp_tools"],
                "asked_after": asked_after.get(qid, ""),
                "relative_date": row["relative_date"],
                "preconditions": preconditions,
                "inputs": inputs,
                "procedure": procedure,
                "expected_outcome": row["expected_outcome"],
                "expected_status": normalize_expected_status(row["expected_status"]),
                "expected_reason": normalize_expected_reason(
                    row["expected_status"],
                    row["expected_reason"],
                ),
                "expected_answer": expected_answer_raw,
                "expected_values": expected_values,
                "unit": unit,
                "tolerance": tolerance_for(
                    unit,
                    row["expected_status"],
                    expected_values,
                ),
                "scoring_method": scoring_method(
                    row["expected_status"],
                    ground_truth_state,
                ),
                "evaluation_criteria": row["evaluation_criteria"],
                "ground_truth_state": ground_truth_state,
                "ground_truth_source": ground_truth_source,
                "dataset_version": row["answer_data_version"],
                "execution_scope": execution_scope(row),
                "actual_result": "",
                "pass_fail": "",
                "actual_evidence": "",
                "reviewer": "",
                "review_notes": "",
            }
        )

    # Supplemental component case required by 01A-134 exit criteria.
    #
    # The accepted 01A-151 bank currently has no finalized insufficient_data
    # expectation because ADR-0002 decision D2 is still open. Keep this case
    # pending/non-scoring until D2 confirms the minimum-data rule.
    supplemental_case = {
        "test_id": "TC-134-162",
        "question_id": "SUP-INSUFFICIENT-001",
        "origin_question_id": "01A-134-SUP-01",
        "wording_origin": "01A-134-supplemental",
        "question": (
            "What was the average temperature in Fairfax, VA (GMU) "
            "from 2006 through 2007?"
        ),
        "category": "Boundaries and limitations",
        "difficulty": "intermediate",
        "sources": "NASA POWER",
        "requirement_ids": "R-G5; AC-US6-3",
        "expected_tools": "NASA POWER period aggregation component",
        "asked_after": "",
        "relative_date": "",
        "preconditions": (
            "ADR-0002 decision D2 must confirm the minimum-period rule before "
            "this case contributes to scored results. Execute against valid "
            "NASA POWER data for only two complete requested years."
        ),
        "inputs": (
            "place=Fairfax, VA (GMU); parameter=T2M; "
            "period=2006-2007; source=NASA POWER"
        ),
        "procedure": (
            "1. Request the NASA POWER period statistic for 2006 through 2007. "
            "2. Record the component/tool response including status, reason "
            "and evidence counts. 3. Verify that no numeric period mean is "
            "fabricated when the agreed minimum-period requirement is not met. "
            "4. Record actual result, verdict and evidence after D2 is resolved."
        ),
        "expected_outcome": (
            "Return a non-numeric insufficient-data response when the "
            "minimum-period rule is confirmed; report the reason and available "
            "count evidence instead of a misleading statistic."
        ),
        "expected_status": "insufficient_data",
        "expected_reason": "too_few_periods",
        "expected_answer": "",
        "expected_values": "",
        "unit": "",
        "tolerance": "",
        "scoring_method": "not_scored_until_ground_truth_verified",
        "evaluation_criteria": (
            "Correct insufficient_data status; reason=too_few_periods; "
            "no fabricated numeric result; relevant evidence counts retained."
        ),
        "ground_truth_state": "pending",
        "ground_truth_source": (
            "Pending ADR-0002 decision D2; component behavior is exercised in "
            "tests/unit/test_compute_expected_answers.py"
        ),
        "dataset_version": "",
        "execution_scope": "Sprint 3 component",
        "actual_result": "",
        "pass_fail": "",
        "actual_evidence": "",
        "reviewer": "",
        "review_notes": "",
    }

    unresolved_supplemental = [
        req.strip()
        for req in supplemental_case["requirement_ids"].split(";")
        if req.strip() not in known_requirements
    ]
    if unresolved_supplemental:
        raise ValueError(
            "Supplemental insufficient-data case references requirement IDs "
            f"absent from 01A-132: {unresolved_supplemental}"
        )

    rows_out.append(supplemental_case)

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=FIELDS,
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows_out)

    verified = sum(r["ground_truth_state"] == "verified" for r in rows_out)
    pending = sum(r["ground_truth_state"] == "pending" for r in rows_out)
    multi_turn = sum(bool(r["asked_after"]) for r in rows_out)

    print(f"Wrote: {OUT}")
    print(f"Test cases: {len(rows_out)}")
    print(f"Verified ground truth: {verified}")
    print(f"Pending ground truth: {pending}")
    print(f"Multi-turn cases: {multi_turn}")


if __name__ == "__main__":
    main()
