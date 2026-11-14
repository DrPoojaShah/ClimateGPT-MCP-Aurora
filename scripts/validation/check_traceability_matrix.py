"""01A-132: check the requirements-to-test traceability matrix against the repository.

Confirms that every 01A-74 requirement appears in the matrix, that every
automated test named in the matrix exists, that test IDs are unique, that each
row uses the agreed vocabulary (test levels from 01A-131), and that all 34
catalogue questions are linked, and that every repository path named in the
evidence column exists. Prints a coverage summary.

Usage (from the repository root):
    python scripts/validation/check_traceability_matrix.py MATRIX.csv
"""

import collections
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REQUIREMENTS = ROOT / "docs/requirements/01A-74-consumer-output-requirements.md"
STATUSES = (
    "existing",
    "executed_recorded",
    "planned_sprint_3",
    "planned_sprint_4",
    "no_test_documented",
)
SPRINTS = ("3", "4", "-")
# the four ISTQB levels adopted in 01A-131, plus the Sprint 3 rehearsal
LEVELS = (
    "Unit",
    "Component integration",
    "System",
    "Acceptance rehearsal",
    "Acceptance",
    "None",
)
QUESTIONS = 34
# repository paths named in the evidence column (01A-203)
EVIDENCE_PATH = re.compile(r"\b(?:docs|tests|scripts|src|data)/[\w./-]*")


def evidence_paths(text):
    return [m.rstrip(".") for m in EVIDENCE_PATH.findall(text)]


def linked_questions(rows):
    linked = set()
    for row in rows:
        text = row["catalogue_questions"]
        if text == "all":
            return set(range(1, QUESTIONS + 1))
        for first, last in re.findall(r"Q(\d\d)(?:-Q(\d\d))?", text):
            linked.update(range(int(first), int(last or first) + 1))
    return linked


def test_functions(path):
    # top-level functions, class methods and async tests
    pattern = r"^\s*(?:async\s+)?def (test_\w+)\("
    return set(re.findall(pattern, path.read_text(), re.M))


def main(argv):
    matrix = Path(argv[1])
    rows = list(csv.DictReader(matrix.open(encoding="utf-8")))
    problems = []

    wanted = set(re.findall(r"\bR-[A-Z]\d+\b", REQUIREMENTS.read_text()))
    present = {row["req_id"] for row in rows}
    for missing in sorted(wanted - present):
        problems.append(f"{missing}: requirement is not in the matrix")

    seen = collections.Counter(r["test_id"] for r in rows if r["test_id"] != "-")
    for test_id, count in seen.items():
        if count > 1:
            problems.append(f"{test_id}: test id is used {count} times")

    cache, automated = {}, set()
    for row in rows:
        label = f"{row['req_id']} {row['test_id']}"
        if row["coverage_status"] not in STATUSES:
            problems.append(f"{label}: unknown status {row['coverage_status']}")
        if row["execution_sprint"] not in SPRINTS:
            problems.append(f"{label}: unknown sprint {row['execution_sprint']}")
        if row["level"] not in LEVELS:
            problems.append(f"{label}: unknown level {row['level']}")
        if row["negative_test"] not in ("yes", "no"):
            problems.append(f"{label}: negative_test must be yes or no")
        if row["partly_covered"] not in ("yes", "no"):
            problems.append(f"{label}: partly_covered must be yes or no")
        if row["partly_covered"] == "yes" and row["coverage_status"] != "existing":
            problems.append(f"{label}: only an existing row can be partly covered")
        nodes = [n for n in row["automated_tests"].split("; ") if n]
        if row["coverage_status"] == "existing" and not nodes:
            problems.append(f"{label}: existing row names no automated test")
        if row["coverage_status"].startswith(("planned", "no_test")) and nodes:
            problems.append(f"{label}: planned row names an automated test")
        for node in nodes:
            file_name, _, function = node.partition("::")
            path = ROOT / file_name
            if not path.is_file():
                problems.append(f"{label}: file not found: {file_name}")
                continue
            if function not in cache.setdefault(path, test_functions(path)):
                problems.append(f"{label}: test not found: {node}")
            automated.add(node)
        for evidence in evidence_paths(row["evidence"]):
            if not (ROOT / evidence).exists():
                problems.append(f"{label}: evidence path not found: {evidence}")

    missing = sorted(set(range(1, QUESTIONS + 1)) - linked_questions(rows))
    if missing:
        problems.append(f"catalogue questions not linked: {missing}")

    by_req = collections.defaultdict(set)
    for row in rows:
        by_req[row["req_id"]].add(row["coverage_status"])

    def best(statuses):
        return next(s for s in STATUSES if s in statuses)

    summary = collections.Counter(best(s) for s in by_req.values())
    rows_by_status = collections.Counter(r["coverage_status"] for r in rows)
    print(f"requirements: {len(by_req)} (01A-74: {len(wanted & present)})")
    print(f"matrix rows: {len(rows)}; distinct automated tests: {len(automated)}")
    for status in STATUSES:
        print(
            f"  {status:20s} requirements: {summary[status]:3d}"
            f"   rows: {rows_by_status[status]:3d}"
        )
    levels = collections.Counter(r["level"] for r in rows)
    print("rows by level:", {level: levels[level] for level in LEVELS})
    negative = sum(r["negative_test"] == "yes" for r in rows)
    print(f"negative tests: {negative}")
    partly = sorted({r["req_id"] for r in rows if r["partly_covered"] == "yes"})
    print(f"requirements with an existing test that covers only part: {len(partly)}")
    print("  " + ", ".join(partly))
    for problem in problems:
        print("PROBLEM:", problem)
    print("RESULT:", "FAIL" if problems else "PASS")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
