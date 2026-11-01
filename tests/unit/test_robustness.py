"""01A-180: robustness scenario catalogue, direct MCP runner and reports."""

import csv
import json
from types import SimpleNamespace

import pytest

from scripts.evaluation import robustness as rb
from src.mcp.nasa_power_data import PARAMETER_CODES
from src.preprocessing.nasa_power_update import COLUMNS

GROUPS = {"place", "argument", "date_limit", "forecast", "missing_data", "repeat"}


def test_catalogue_has_at_least_20_complete_scenarios():
    ids = [s["id"] for s in rb.SCENARIOS]
    assert len(ids) >= 20 and len(set(ids)) == len(ids)
    assert {s["group"] for s in rb.SCENARIOS} == GROUPS
    for s in rb.SCENARIOS:
        assert s["title"] and s["basis"] and s["question"] and s["climategpt"]
        assert s["calls"], s["id"]
        for c in s["calls"]:
            assert set(c["expect"]) == {"status", "reason", "is_error"}
            assert c["expect"]["status"] in (
                "available",
                "unavailable",
                "unsupported",
                "insufficient_data",
                "error",
            )
            assert c["expect"]["is_error"] == (c["expect"]["status"] == "error")
        json.dumps(s["answer_spec"])


def test_every_scenario_tests_a_boundary_or_a_failure():
    """Each scenario has at least one non-available call, or is a limit case
    (exactly at the limit), provisional data or a repeat check."""
    for s in rb.SCENARIOS:
        statuses = {c["expect"]["status"] for c in s["calls"]}
        assert statuses != {"available"} or s["group"] in (
            "date_limit",
            "missing_data",
            "repeat",
            "forecast",
        ), s["id"]


def test_placeholders_are_filled_from_the_store(tmp_path):
    store = make_store(tmp_path, latest="2026-10-20")
    context = rb.store_context(store)
    assert context["latest"] == "2026-10-20"
    assert context["latest_m6"] == "2026-10-14"
    assert context["after_latest"] == "2026-10-21"
    rows = rb.bank_rows(context)
    text = json.dumps(rows)
    assert "{latest" not in text and "{after_latest}" not in text
    r26 = next(r for r in rows if r["bank_id"] == "R26")
    assert (
        "2026-10-14" in r26["question"] and '"end": "2026-10-20"' in r26["answer_spec"]
    )


def test_bank_rows_carry_expected_status_and_review(tmp_path):
    rows = {
        r["bank_id"]: r for r in rb.bank_rows(rb.store_context(make_store(tmp_path)))
    }
    assert len(rows) == len(rb.SCENARIOS)
    assert (rows["R01"]["expected_status"], rows["R01"]["expected_reason"]) == (
        "error",
        "invalid_parameter",
    )
    assert rows["R12"]["expected_status"] == "available"
    assert (
        rows["R19"]["answer_spec"] == ""
        and rows["R19"]["expected_status"] == "available"
    )
    assert "person checks" in rows["R13"]["review_note"]
    assert "broken store" in rows["R27"]["review_note"]
    assert set(rows["R01"]) == set(rb.BANK_COLUMNS) - {
        "persona",
        "customer_persona",
        "boundary_only",
        "expected_answer",
        "answer_data_version",
        "answer_error",
    }


def row(place):
    return {
        "place": place,
        "query_lat": 38.83,
        "query_lon": -77.31,
        "grid_lat": 38.83,
        "grid_lon": -77.31,
        "parameter": "T2M",
        "date": "2023-07-01",
        "value": 25.0,
        "status": "available",
        "reason": "",
        "unit": "degC",
        "source_unit": "C",
        "community": "RE",
        "api_version": "v2.10.0",
        "sources": "MERRA2",
        "time_standard": "LST",
        "provisional": "false",
        "retrieved_at": "2026-10-13T19:19:14Z",
    }


def make_store(tmp_path, latest="2026-01-31"):
    store = tmp_path / "store"
    relative = "versions/v1/nasa_power_daily.csv"
    (store / relative).parent.mkdir(parents=True)
    with (store / relative).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for place in ("Fairfax, VA (GMU)", "Jakarta, Indonesia"):
            writer.writerow(row(place))
    (store / "current.json").write_text(
        json.dumps(
            {
                "data_path": relative,
                "dataset_version": "test-store",
                "latest_validated_date": {c: latest for c in PARAMETER_CODES.values()},
            }
        ),
        encoding="utf-8",
    )
    return store


def test_direct_mcp_run_on_failure_scenarios(tmp_path, monkeypatch):
    store = make_store(tmp_path)
    broken = rb.make_broken_store(tmp_path / "broken")
    monkeypatch.setenv("NASA_POWER_STORE", str(store))
    only = ["R01", "R05", "R07", "R08", "R15", "R18", "R27", "R29"]
    report = rb.run_mcp(store, broken, repeats=2, only=only)
    s = report["summary"]
    assert s["scenarios"] == len(only)
    assert s["as_expected"] == s["checks"], [
        (r["scenario"], r["problems"]) for r in report["results"] if r["problems"]
    ]
    assert s["scenarios_identical_across_repeats"] == len(only)
    r27 = [r for r in report["results"] if r["scenario"] == "R27"]
    assert all(r["observed"]["reason"] == "data_access_failure" for r in r27)
    r18 = next(r for r in report["results"] if r["scenario"] == "R18")
    assert r18["arguments"]["start_date"] == "2026-02-01"


def result(payload, is_error=False):
    return SimpleNamespace(structured_content=payload, is_error=is_error)


def test_observe_reads_each_tool_shape():
    daily = rb.observe(result({"series": {}, "limitations": []}))
    assert daily["status"] == "available"
    compare = rb.observe(
        result(
            {
                "records": [
                    {"record_kind": "point_value", "status": "available", "value": 3.0},
                    {
                        "record_kind": "comparison",
                        "status": "unavailable",
                        "reason": "masked_in_bounds",
                        "value": None,
                    },
                ]
            }
        )
    )
    assert (compare["status"], compare["reason"], compare["value_returned"]) == (
        "unavailable",
        "masked_in_bounds",
        False,
    )


def test_check_catches_every_kind_of_mismatch():
    expect = {
        "status": "unsupported",
        "reason": "temporal_not_available",
        "is_error": False,
    }
    seen = {
        "is_error": True,
        "status": "error",
        "reason": "data_access_failure",
        "value_returned": True,
        "message": "cannot read /srv/x",
    }
    problems = rb.check(expect, seen)
    assert len(problems) == 5


def regrade(mode, verdicts):
    """verdicts: {question: [r1, r2, r3]}"""
    return {
        "grader_version": "01A-153.2",
        "mode": mode,
        "results": [
            {"id": q, "repeat": i, "verdict": v}
            for q, vs in verdicts.items()
            for i, v in enumerate(vs, 1)
        ],
    }


def test_variation_reports_range_and_changing_questions(tmp_path):
    path = tmp_path / "regrade.json"
    path.write_text(
        json.dumps(
            regrade(
                "mcp",
                {
                    "P-1": ["pass", "pass", "pass"],
                    "P-2": ["pass", "fail", "pass"],
                    "P-3": ["fail", "fail", "error"],
                    "X": ["fail", "fail", "fail"],
                },
            )
        )
    )
    report = rb.variation([path], ids=["P-1", "P-2", "P-3"])
    f = report["files"][0]
    assert f["questions"] == 3
    assert f["by_repeat"]["2"]["pass_rate"] == pytest.approx(1 / 3, abs=1e-3)
    assert f["pass_rate_range"] == [0.333, 1.0]
    assert f["by_repeat"]["3"]["errors"] == 1 and f["by_repeat"]["3"]["scored"] == 2
    assert f["questions_changing_verdict"] == ["P-2"]
    assert report["by_mode"]["mcp"]["repeat_pass_rate_range"] == [0.333, 1.0]


def test_failure_rows_use_the_01a155_columns():
    mcp = {
        "results": [
            {
                "scenario": "R01",
                "call": 1,
                "repeat": r,
                "tool": rb.GSA_POINT,
                "arguments": {"place": "Tokyo, Japan"},
                "problems": ["status available, expected error"] if r == 1 else [],
                "observed": {"sha256": "a" if r == 1 else "b"},
            }
            for r in (1, 2)
        ]
    }
    cg = {
        "runs": [
            {
                "scenario": "R13",
                "mode": "mcp",
                "repeat": 1,
                "verdict": "fail",
                "answer": "fail",
                "tool": "pass",
                "review_flags": [],
                "mcp_statuses": [
                    {"tool": rb.DAILY, "status": "error", "reason": "invalid_parameter"}
                ],
            },
            {
                "scenario": "R12",
                "mode": "mcp",
                "repeat": 1,
                "verdict": "pass",
                "answer": "pass",
                "tool": "pass",
                "review_flags": [],
                "mcp_statuses": [],
            },
        ]
    }
    var = {"files": [{"file": "f.json", "questions_changing_verdict": ["P-B082"]}]}
    rows = rb.failure_rows(mcp, cg, var)
    scopes = [r["classification_scope"] for r in rows]
    assert scopes.count("robustness_mcp_direct") == 2  # one mismatch, one hash change
    assert "evaluation_failure" in scopes and "repeat_variation" in scopes
    assert not any(r["question_id"] == "R12" for r in rows)
    for row in rows:
        assert set(row) <= set(rb.FAILURE_COLUMNS)


def test_after_latest_is_past_every_parameter(tmp_path):
    store = make_store(tmp_path, latest="2026-10-20")
    pointer = json.loads((store / "current.json").read_text())
    pointer["latest_validated_date"]["PRECTOTCORR"] = "2026-10-26"
    (store / "current.json").write_text(json.dumps(pointer))
    context = rb.store_context(store)
    assert context["latest"] == "2026-10-20"  # every parameter has this day
    assert context["after_latest"] == "2026-10-27"  # no parameter has this day
    failures = rb.failure_rows({"context": context, "results": []})
    assert failures == []
    questions = {r["bank_id"]: r["question"] for r in rb.bank_rows(context)}
    assert "2026-10-27" in questions["R18"]
