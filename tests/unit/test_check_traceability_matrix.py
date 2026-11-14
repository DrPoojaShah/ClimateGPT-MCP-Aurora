"""01A-203: the traceability check finds missing evidence paths."""

import csv
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/validation/check_traceability_matrix.py"
MATRIX = ROOT / "docs/testing/01A-132-requirements-traceability/traceability_matrix.csv"

spec = importlib.util.spec_from_file_location("check_traceability_matrix", SCRIPT)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def test_evidence_paths_are_read_from_free_text():
    text = "docs/a/b.json; CI run of tests/unit and tests/mcp; docs/c/ (live run)."
    assert check.evidence_paths(text) == [
        "docs/a/b.json",
        "tests/unit",
        "tests/mcp",
        "docs/c/",
    ]


def test_matrix_on_this_tree_passes():
    assert check.main(["check", str(MATRIX)]) == 0


def test_matrix_has_no_planned_rows():
    rows = list(csv.DictReader(MATRIX.open(encoding="utf-8")))
    assert not [r for r in rows if r["coverage_status"].startswith("planned")]


def test_a_missing_evidence_path_fails(tmp_path, capsys):
    rows = list(csv.DictReader(MATRIX.open(encoding="utf-8")))
    rows[0]["evidence"] = "docs/evaluation/does-not-exist.json"
    broken = tmp_path / "matrix.csv"
    with broken.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    assert check.main(["check", str(broken)]) == 1
    assert "evidence path not found" in capsys.readouterr().out
