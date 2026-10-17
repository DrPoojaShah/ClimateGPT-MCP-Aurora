"""Validate the generated detailed test cases for 01A-134."""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "docs/testing/01A-134-detailed-test-cases/detailed_test_cases.csv"

REQUIRED_COLUMNS = {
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
}

EXPECTED_CATEGORIES = {
    "Direct retrieval",
    "Location comparison",
    "Regional and spatial analysis",
    "Seasonal pattern",
    "Historical and dated analysis",
    "Cross-source reasoning",
    "Decision support",
    "Boundaries and limitations",
}


def fail(message: str) -> None:
    raise AssertionError(message)


def main() -> None:
    with CASES.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        columns = set(reader.fieldnames or [])

    missing_columns = REQUIRED_COLUMNS - columns
    if missing_columns:
        fail(f"Missing required columns: {sorted(missing_columns)}")

    if len(rows) != 162:
        fail(f"Expected 162 cases, found {len(rows)}")

    if len({r["test_id"] for r in rows}) != 162:
        fail("test_id values are not unique")

    if len({r["question_id"] for r in rows}) != 162:
        fail("question_id values are not unique")

    verified = [r for r in rows if r["ground_truth_state"] == "verified"]
    pending = [r for r in rows if r["ground_truth_state"] == "pending"]

    if len(verified) != 147:
        fail(f"Expected 147 verified cases, found {len(verified)}")

    if len(pending) != 15:
        fail(f"Expected 15 pending cases, found {len(pending)}")

    for row in verified:
        if not row["expected_answer"].strip():
            fail(f"{row['test_id']} verified but missing expected_answer")

        if row["expected_status"] == "available":
            for field in ("expected_values", "unit", "tolerance"):
                if not row[field].strip():
                    fail(
                        f"{row['test_id']} available verified case " f"missing {field}"
                    )

    for row in pending:
        if row["scoring_method"] != "not_scored_until_ground_truth_verified":
            fail(f"{row['test_id']} pending case is incorrectly scoreable")

        if row["expected_answer"].strip():
            fail(
                f"{row['test_id']} pending case must not contain "
                "a ground-truth expected_answer"
            )

    for row in rows:
        if not row["ground_truth_source"].strip():
            fail(f"{row['test_id']} is missing ground-truth provenance")

    result_fields = (
        "actual_result",
        "pass_fail",
        "actual_evidence",
        "reviewer",
        "review_notes",
    )

    for row in rows:
        populated = [field for field in result_fields if row[field].strip()]
        if populated:
            fail(
                f"{row['test_id']} has design-time result fields populated: "
                f"{populated}"
            )

    for row in rows:
        if not row["wording_origin"].strip():
            fail(f"{row['test_id']} is missing wording_origin")

    categories = {r["category"] for r in rows}
    missing_categories = EXPECTED_CATEGORIES - categories
    if missing_categories:
        fail(f"Missing required categories: {sorted(missing_categories)}")

    difficulties = Counter(r["difficulty"] for r in rows)

    for difficulty in ("easy", "intermediate", "challenging"):
        if difficulties[difficulty] == 0:
            fail(f"No {difficulty} cases")

    allowed_statuses = {
        "available",
        "unsupported",
        "unavailable",
        "insufficient_data",
        "error",
        "blocked_by_decision",
    }

    invalid_statuses = sorted(
        {
            r["expected_status"]
            for r in rows
            if r["expected_status"] not in allowed_statuses
        }
    )

    if invalid_statuses:
        fail(
            "Found expected_status values outside the allowed vocabulary: "
            f"{invalid_statuses}"
        )

    statuses = Counter(r["expected_status"] for r in rows)

    for status in (
        "available",
        "unsupported",
        "unavailable",
        "insufficient_data",
        "error",
        "blocked_by_decision",
    ):
        if statuses[status] == 0:
            fail(f"No {status} cases")

    multi_turn = [r for r in rows if r["asked_after"].strip()]

    if len(multi_turn) != 2:
        fail(f"Expected 2 multi-turn cases, found {len(multi_turn)}")

    expected_multiturn = {
        ("N-B06", "Q01"),
        ("N-E07", "N-E04"),
    }

    actual_multiturn = {(r["origin_question_id"], r["asked_after"]) for r in multi_turn}

    if actual_multiturn != expected_multiturn:
        fail("Unexpected multi-turn mapping: " f"{sorted(actual_multiturn)}")

    sprint3 = [r for r in rows if r["execution_scope"] == "Sprint 3 component"]

    sprint4 = [r for r in rows if r["execution_scope"] == "Sprint 4 end-to-end"]

    if len(sprint3) != 69 or len(sprint4) != 93:
        fail(
            "Unexpected execution-scope counts: "
            f"Sprint3={len(sprint3)}, Sprint4={len(sprint4)}"
        )

    print(f"Validated: {CASES}")
    print(f"Total cases: {len(rows)}")
    print(f"Verified ground truth: {len(verified)}")
    print(f"Pending ground truth: {len(pending)}")
    print(f"Sprint 3 component: {len(sprint3)}")
    print(f"Sprint 4 end-to-end: {len(sprint4)}")
    print(f"Multi-turn: {len(multi_turn)}")
    print(f"Categories: {len(categories)}")
    print(f"Difficulties: {dict(difficulties)}")
    print(f"Statuses: {dict(statuses)}")
    print("01A-134 validation: PASS")


if __name__ == "__main__":
    main()
