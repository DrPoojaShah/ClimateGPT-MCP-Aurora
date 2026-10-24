"""Tests for the 01A-156 persona and question-bank check.

The check must pass the committed data, apply the expected-decline rule the
same way as 01A-165, and fail when the index disagrees with the bank.
"""

import shutil

import pytest

from scripts.validation import check_01A_156_personas_and_bank as check


def row(status="available", outcome="available", category="A", boundary="no"):
    return {
        "expected_status": status,
        "expected_outcome": outcome,
        "category_id": category,
        "boundary_only": boundary,
    }


@pytest.mark.parametrize(
    "kwargs, expected",
    [
        ({}, "no"),
        ({"status": "unsupported", "outcome": "unsupported"}, "yes"),
        ({"status": "to be fixed by decision D2"}, "yes"),
        ({"boundary": "yes"}, "yes"),
        ({"outcome": "available, qualified"}, "partial"),
        (
            {
                "outcome": "available for the evidence that can be answered; unsupported for the policy decision"
            },
            "partial",
        ),
        ({"category": "H"}, "partial"),
    ],
)
def test_expected_decline_rule(kwargs, expected):
    assert check.expected_decline(row(**kwargs)) == expected


def test_committed_data_passes_every_check():
    results = check.checks()
    failed = [r for r in results if r["result"] != "PASS"]
    assert not failed, failed
    assert len(results) == 12


def test_index_that_disagrees_with_the_bank_fails(tmp_path, monkeypatch):
    index = tmp_path / "index.csv"
    shutil.copy(check.INDEX, index)
    text = index.read_text(encoding="utf-8")
    first = next(line for line in text.split("\n") if line.startswith("B001,"))
    head, _decline, status = first.rsplit(",", 2)
    wrong = (
        "yes"
        if check.expected_decline(
            {r["bank_id"]: r for r in check.read(check.BANK)}["B001"]
        )
        != "yes"
        else "no"
    )
    index.write_text(text.replace(first, f"{head},{wrong},{status}"), encoding="utf-8")
    monkeypatch.setattr(check, "INDEX", index)
    results = {r["check"]: r for r in check.checks()}
    decline = results["expected_decline follows the bank's expected_status"]
    assert decline["result"] == "FAIL"
    assert "B001" in decline["detail"]
