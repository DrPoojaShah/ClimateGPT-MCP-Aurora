"""Tests for the 01A-146 GSA comparison calculation."""

from copy import deepcopy

import pytest

from scripts.make_schema_samples import build_records
from src.mcp.gsa_comparison import ComparisonInputError, compare_records
from src.schema.output_record import validate_record


def records():
    return {r["record_id"]: r for r in build_records()}


def pair():
    data = records()
    return data["gsa:PVOUT:fairfax"], data["gsa:PVOUT:richmond"]


def test_difference_preserves_operands_and_validates_all_records():
    a, b = pair()
    original = deepcopy((a, b))
    result = compare_records(a, b)
    assert (a, b) == original
    assert result["records"][:2] == [a, b]
    comparison = result["records"][2]
    assert comparison["value"] == pytest.approx(-0.126)
    assert comparison["data_basis"] == "derived"
    assert comparison["statistic"] == "difference"
    assert comparison["aggregation_method"] is None
    assert comparison["operands"] == [a["record_id"], b["record_id"]]
    assert comparison["within_uncertainty"] is True
    assert result["direction"] == "A minus B"
    for record in result["records"]:
        assert validate_record(record) == []


def test_reversing_operands_reverses_difference():
    a, b = pair()
    assert compare_records(b, a)["records"][2]["value"] == pytest.approx(0.126)


@pytest.mark.parametrize("position", [0, 1])
def test_unavailable_operand_returns_null_and_preserves_reason(position):
    a, b = pair()
    operands = [a, b]
    operands[position] = records()["gsa:PVOUT:reykjavik"]
    result = compare_records(*operands)
    comparison = result["records"][2]
    assert comparison["status"] == "unavailable"
    assert comparison["reason"] == "masked_in_bounds"
    assert comparison["value"] is None
    assert comparison["within_uncertainty"] is None
    assert result["relative_difference"] is None
    for record in result["records"]:
        assert validate_record(record) == []


@pytest.mark.parametrize(
    "change",
    [
        {"source_id": "nasa_power"},
        {"layer": "GHI"},
        {"unit": "kWh/m2/day"},
        {"dataset_version": "different-release"},
        {"source_version": "different-version"},
        {"source_product": "different-product"},
        {"period_description": "different-period"},
        {"data_basis": "grid_cell"},
        {"resolution_arcsec": 3600},
        {"temporal_interpretation": "historical_dated"},
        {"temporal_resolution": "daily"},
        {"value": -1},
        {"value": float("nan")},
        {"value": True},
    ],
)
def test_incompatible_operands_are_rejected(change):
    a, b = pair()
    b.update(change)
    with pytest.raises(ComparisonInputError):
        compare_records(a, b)


def test_area_operand_is_rejected():
    a, _ = pair()
    area = records()["gsa:PVOUT:virginia-bbox:mean"]
    with pytest.raises(ComparisonInputError):
        compare_records(a, area)


def test_same_location_is_rejected():
    a, _ = pair()
    with pytest.raises(ComparisonInputError):
        compare_records(a, a)


@pytest.mark.parametrize(
    "value_a,value_b,expected",
    [(104, 100, True), (105, 100, False), (106, 100, False), (100, 100, True)],
)
def test_threshold_is_strictly_below_five_percent(value_a, value_b, expected):
    a, b = pair()
    a["value"], b["value"] = value_a, value_b
    comparison = compare_records(a, b)["records"][2]
    assert comparison["within_uncertainty"] is expected


def test_zero_reference_keeps_difference_but_no_relative_flag():
    a, b = pair()
    b["value"] = 0
    result = compare_records(a, b)
    assert result["records"][2]["value"] == a["value"]
    assert result["records"][2]["within_uncertainty"] is None
    assert result["relative_difference"] is None
    assert "B is zero" in result["explanation"]


def test_returned_operand_is_an_independent_copy():
    a, b = pair()
    result = compare_records(a, b)
    result["records"][0]["value"] = 999
    assert a["value"] == 4.010


def test_threshold_is_not_claimed_as_validated_uncertainty():
    a, b = pair()
    result = compare_records(a, b)
    assert any("not validated" in text for text in result["limitations"])
