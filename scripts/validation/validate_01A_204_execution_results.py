"""Validate 01A-204 remaining detailed-test execution results."""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

RESULTS = ROOT / "docs/evaluation/01A-204/execution_results.csv"
FAILURE_HANDOFF = ROOT / "docs/evaluation/01A-204/01A-177-failure-handoff.csv"
QUESTION_HANDOFF = ROOT / "docs/evaluation/01A-204/01A-179-question-handoff.csv"

EXPECTED_IDS = {
    "TC-134-018",
    "TC-134-020",
    "TC-134-021",
    "TC-134-023",
    "TC-134-024",
    "TC-134-025",
    "TC-134-026",
    "TC-134-031",
    "TC-134-032",
    "TC-134-033",
    "TC-134-034",
    "TC-134-067",
    "TC-134-085",
    "TC-134-090",
    "TC-134-162",
}

ALLOWED_CATEGORIES = {
    "model",
    "grader",
    "MCP design",
    "data",
    "question",
    "capability gap",
}

EXPECTED_01A_177 = {
    "TC-134-021",
    "TC-134-024",
    "TC-134-026",
    "TC-134-032",
    "TC-134-033",
    "TC-134-067",
    "TC-134-085",
}

EXPECTED_01A_179 = {
    "TC-134-018",
    "TC-134-023",
    "TC-134-025",
    "TC-134-031",
}


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def main():
    rows = read_csv(RESULTS)

    assert len(rows) == 15, f"expected 15 execution rows, got {len(rows)}"

    ids = {row["test_id"] for row in rows}
    assert ids == EXPECTED_IDS, (
        f"unexpected test IDs; missing={sorted(EXPECTED_IDS - ids)}, "
        f"extra={sorted(ids - EXPECTED_IDS)}"
    )

    assert len(ids) == len(rows), "duplicate test IDs found"

    for row in rows:
        required = (
            "test_id",
            "question_id",
            "actual_result",
            "pass_fail",
            "actual_evidence",
            "reviewer",
            "review_notes",
        )

        missing = [field for field in required if not row.get(field, "").strip()]
        assert not missing, f"{row['test_id']} missing execution fields: {missing}"

        assert row["pass_fail"] in {
            "pass",
            "fail",
        }, f"{row['test_id']} invalid pass_fail={row['pass_fail']!r}"

        category = row.get("classification", "").strip()
        if category:
            assert (
                category in ALLOWED_CATEGORIES
            ), f"{row['test_id']} invalid classification={category!r}"

        evidence = row["actual_evidence"].split("#", 1)[0]
        assert (
            ROOT / evidence
        ).is_file(), f"{row['test_id']} evidence does not exist: {evidence}"

    passes = {row["test_id"] for row in rows if row["pass_fail"] == "pass"}
    failures = {row["test_id"] for row in rows if row["pass_fail"] == "fail"}

    failure_handoff = read_csv(FAILURE_HANDOFF)
    failure_ids = {row["test_id"] for row in failure_handoff}

    question_handoff = read_csv(QUESTION_HANDOFF)
    question_ids = {row["test_id"] for row in question_handoff}

    assert failure_ids == EXPECTED_01A_177, (
        f"01A-177 mismatch; "
        f"missing={sorted(EXPECTED_01A_177 - failure_ids)}, "
        f"extra={sorted(failure_ids - EXPECTED_01A_177)}"
    )

    assert question_ids == EXPECTED_01A_179, (
        f"01A-179 mismatch; "
        f"missing={sorted(EXPECTED_01A_179 - question_ids)}, "
        f"extra={sorted(question_ids - EXPECTED_01A_179)}"
    )

    for row in failure_handoff:
        assert row["01A_155_category"] in ALLOWED_CATEGORIES
        assert row["01A_155_category"] != "question"

    for row in question_handoff:
        assert row["01A_155_category"] == "question"

    assert len(passes) == 4, f"expected 4 verified cases, got {len(passes)}"
    assert len(failures) == 11, f"expected 11 failing executions, got {len(failures)}"
    assert len(failure_handoff) == 7
    assert len(question_handoff) == 4
    assert failure_ids | question_ids == failures

    print("PASS: 01A-204 execution results validated")
    print(f"Executed: {len(rows)}")
    print(f"Verified: {len(passes)}")
    print(f"Failing executions: {len(failures)}")
    print(f"01A-177 model/system handoff: {len(failure_handoff)}")
    print(f"01A-179 question handoff: {len(question_handoff)}")


if __name__ == "__main__":
    main()
