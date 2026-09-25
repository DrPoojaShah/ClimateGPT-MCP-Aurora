"""Proposed response assertions tested with synthetic data, not a GSA tool.

After schema approval, adapt real MCP results to this proposed test contract and
replace synthetic expectations with independently verified 01A-78 evidence.
"""

from copy import deepcopy
import json
import math
from pathlib import Path

import pytest

CASES = json.loads(
    (Path(__file__).parents[1] / "fixtures/mcp/gsa_response_cases.json").read_text()
)["cases"]


def assert_fields(actual, expected, path="response"):
    """Check required fields without disallowing additional response metadata."""
    if isinstance(expected, dict):
        assert isinstance(actual, dict), path
        for key, value in expected.items():
            assert key in actual, f"{path}.{key} missing"
            assert_fields(actual[key], value, f"{path}.{key}")
    elif isinstance(expected, (float, int)) and not isinstance(expected, bool):
        assert type(actual) in (int, float), path
        assert math.isfinite(actual), path
        assert actual == pytest.approx(expected, rel=0, abs=1e-9), path
    else:
        assert actual == expected, path


def assert_response(actual, case):
    """Proposed semantic contract; expected values come from independent evidence."""
    assert_fields(actual, case["expected"])
    if "n_expected" in actual:
        valid, total, missing = (
            actual[k] for k in ("n_valid", "n_expected", "n_missing")
        )
        assert all(type(v) is int and v >= 0 for v in (valid, total, missing))
        assert valid + missing == total
        assert type(actual["coverage"]) in (int, float)
        assert (
            actual["coverage"] == pytest.approx(valid / total)
            if total
            else actual["coverage"] is None
        )
    if actual["status"] != "available":
        assert (
            actual["value"] is None
        ), "Unavailable/error responses must not be numeric"
        return
    value = actual["value"]
    assert type(value) in (int, float) and math.isfinite(value)
    if case["kind"] == "aggregation":
        valid, total = actual["n_valid"], actual["n_expected"]
        assert type(valid) is int and type(total) is int
        assert 0 < valid <= total
        assert actual["n_missing"] == total - valid
        assert actual["coverage"] == pytest.approx(valid / total)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_proposed_assertions_accept_synthetic_examples(case):
    assert_response(deepcopy(case["expected"]), case)


@pytest.mark.parametrize(
    "case_id,field,value",
    [
        ("point", "value", 999.0),
        ("point", "value", float("nan")),
        ("point", "value", True),
        ("point", "unit", "wrong-unit"),
        ("point", "source_version", "wrong-version"),
        ("point", "resolution_arcsec", 1000),
        ("point", "temporal_interpretation", "current observation"),
        ("comparison", "value", -2.0),
        ("aggregation", "value", 2.0),
        ("aggregation", "n_valid", 3),
        ("aggregation", "coverage", 1.0),
        ("nodata", "value", 0.0),
        ("unsupported_temporal", "status", "available"),
        ("invalid_location", "value", 0.0),
        ("insufficient_aggregation", "value", 3.0),
        ("insufficient_aggregation", "n_valid", True),
        ("insufficient_aggregation", "coverage", 1.0),
        ("current_output", "value", 4.0),
        ("comparison", "operands", ["fixture:B", "fixture:A"]),
    ],
)
def test_proposed_assertions_reject_misleading_results(case_id, field, value):
    case = next(c for c in CASES if c["id"] == case_id)
    response = deepcopy(case["expected"])
    response[field] = value
    with pytest.raises(AssertionError):
        assert_response(response, case)


def test_required_metadata_cannot_be_omitted():
    case = CASES[0]
    response = deepcopy(case["expected"])
    del response["source_version"]
    with pytest.raises(AssertionError, match="source_version missing"):
        assert_response(response, case)


def test_valid_zero_is_distinct_from_unavailable():
    case = deepcopy(CASES[0])
    case["expected"]["value"] = 0.0
    assert_response(deepcopy(case["expected"]), case)


def test_all_missing_aggregate_must_be_unavailable():
    case = {
        "kind": "aggregation",
        "expected": {"status": "unavailable", "value": None},
    }
    assert_response({"status": "unavailable", "value": None}, case)
    with pytest.raises(AssertionError):
        assert_response({"status": "unavailable", "value": 0.0}, case)
