"""Proposed response assertions tested with synthetic data, not a GSA tool.

Adapt real MCP results to the merged schema and this test contract, and
replace synthetic expectations with independently verified 01A-78 evidence.
"""

from copy import deepcopy
import json
import math
from pathlib import Path

import pytest

from src.schema.output_record import validate_record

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


def assert_counts(actual):
    """Count invariants independent of the still-open minimum coverage policy."""
    keys = ("n_valid", "n_expected", "n_missing", "coverage")
    assert all(k in actual for k in keys), "count metadata missing"
    valid, total, missing = (actual[k] for k in keys[:3])
    assert all(type(v) is int and v >= 0 for v in (valid, total, missing))
    assert valid + missing == total
    if total:
        assert type(actual["coverage"]) in (int, float)
        assert actual["coverage"] == pytest.approx(valid / total)
    else:
        assert actual["coverage"] is None
    if valid == 0:
        assert actual["status"] == "unavailable" and actual["value"] is None


def assert_response(actual, case, operand_records=None):
    """Validate full records plus independently supplied comparison operands."""
    assert_fields(actual, case["expected"])
    # Reject undeclared fields, including numeric estimates hidden beside null value.
    # Required full-schema fields also apply to errors and unavailable responses.
    try:
        problems = validate_record(actual)
    except (TypeError, ValueError) as exc:
        raise AssertionError("malformed schema record") from exc
    assert not problems, problems
    if actual["record_kind"] == "area_statistic":
        assert_counts(actual)
    if actual["status"] != "available":
        assert actual["value"] is None
        return
    assert actual["reason"] is None
    value = actual["value"]
    assert type(value) in (int, float) and math.isfinite(value)
    if case["kind"] == "comparison":
        expected_operands = case["operand_records"]
        assert isinstance(operand_records, list) and len(operand_records) == 2
        for actual_operand, expected in zip(operand_records, expected_operands):
            assert_fields(actual_operand, expected)
        assert actual["operands"] == [r["record_id"] for r in operand_records]
        a, b = (r["value"] for r in operand_records)
        assert value == pytest.approx(a - b)
        if case["id"] == "ev_solar_component":
            assert a > b, "fixture:A has better annual solar potential only"


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_proposed_assertions_accept_synthetic_examples(case):
    assert_response(
        deepcopy(case["expected"]), case, deepcopy(case.get("operand_records"))
    )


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
        assert_response(response, case, deepcopy(case.get("operand_records")))


def test_required_metadata_cannot_be_omitted():
    case = CASES[0]
    response = deepcopy(case["expected"])
    del response["source_version"]
    with pytest.raises(AssertionError, match="source_version missing"):
        assert_response(response, case, deepcopy(case.get("operand_records")))


def test_valid_zero_is_distinct_from_unavailable():
    case = deepcopy(CASES[0])
    case["expected"]["value"] = 0.0
    assert_response(
        deepcopy(case["expected"]), case, deepcopy(case.get("operand_records"))
    )


def test_all_missing_aggregate_must_be_unavailable():
    case = deepcopy(next(c for c in CASES if c["id"] == "aggregation"))
    case["expected"].update(
        status="unavailable",
        value=None,
        reason="no_valid_values",
        n_valid=0,
        n_expected=3,
        n_missing=3,
        coverage=0.0,
        completeness="unavailable",
    )
    assert_response(deepcopy(case["expected"]), case)
    for status, value in [("available", 0.0), ("insufficient_data", None)]:
        response = deepcopy(case["expected"])
        response.update(status=status, value=value)
        with pytest.raises(AssertionError):
            assert_counts(response)


@pytest.mark.parametrize(
    "case_id,field",
    [
        ("nodata", "estimated_value"),
        ("unsupported_temporal", "forecast_pvout"),
        ("current_output", "current_output_kw"),
        ("invalid_location", "nearest_value"),
    ],
)
def test_nonavailable_rejects_hidden_estimates(case_id, field):
    case = next(c for c in CASES if c["id"] == case_id)
    response = deepcopy(case["expected"])
    response[field] = 0.0
    with pytest.raises(AssertionError, match="unknown field"):
        assert_response(response, case)


@pytest.mark.parametrize(
    "case",
    [c for c in CASES if c["expected"]["status"] != "available"],
    ids=lambda c: c["id"],
)
@pytest.mark.parametrize(
    "field",
    [
        "source_id",
        "source_version",
        "temporal_interpretation",
        "unit",
        "resolution_arcsec",
    ],
)
def test_nonavailable_requires_metadata(case, field):
    response = deepcopy(case["expected"])
    del response[field]
    with pytest.raises(AssertionError, match=field):
        assert_response(response, case)


def test_available_cannot_carry_imputation_reason():
    case = CASES[0]
    response = deepcopy(case["expected"])
    response["reason"] = "imputed_from_neighbours"
    with pytest.raises(AssertionError):
        assert_response(response, case)


def test_empty_count_coverage_is_null_and_missing_counts_fail_cleanly():
    response = dict(
        status="unavailable",
        value=None,
        n_valid=0,
        n_expected=0,
        n_missing=0,
        coverage=None,
    )
    assert_counts(response)
    response["coverage"] = 0.0
    with pytest.raises(AssertionError):
        assert_counts(response)
    del response["n_valid"]
    with pytest.raises(AssertionError, match="count metadata missing"):
        assert_counts(response)


@pytest.mark.parametrize("field", ["query_lat", "query_lon"])
def test_point_location_cannot_be_substituted(field):
    case = CASES[0]
    response = deepcopy(case["expected"])
    response[field] += 1
    with pytest.raises(AssertionError):
        assert_response(response, case)


@pytest.mark.parametrize("index", [0, 1])
def test_comparison_checks_both_values_even_if_difference_is_unchanged(index):
    case = next(c for c in CASES if c["id"] == "comparison")
    operands = deepcopy(case["operand_records"])
    operands[index]["value"] += 10
    with pytest.raises(AssertionError):
        assert_response(deepcopy(case["expected"]), case, operands)
