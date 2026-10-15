"""Negative and error-path tests for the GSA MCP tools (task 01A-135).

Complements tests/mcp/test_gsa_server.py. Each test starts the real server over
stdio; nothing is mocked. Case IDs (N-xx) match the catalogue in
docs/testing/01A-135-negative-tests/README.md.
"""

import pytest

from tests.mcp.test_gsa_server import (
    FAIRFAX,
    assert_error,
    assert_temporal_unsupported,
    exchange,
    text_equals_structured,
)

AT_LOCATION = "get_global_solar_atlas_annual_pv_power_potential_at_location"
AREA_MEAN = "get_global_solar_atlas_annual_pv_power_potential_area_mean"
LIST = "list_global_solar_atlas_available_pv_power_potential_geographies"


def call(name, arguments):
    _, results = exchange([(name, arguments)])
    return results[0]


# --------------------------------------------------------------------------- #
# Place names (N-01..N-05)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "place", ["Richmond, VA", "Reykjavik, Iceland", "Calama, Chile (Atacama)"]
)
def test_n01_canonical_names_resolve(place):
    result = call(AT_LOCATION, {"place": place})
    assert result.is_error is False
    assert result.structured_content["record_kind"] == "point_value"


@pytest.mark.parametrize(
    "place",
    [
        "Richmond",  # N-02 shortened
        "Reykjavik",
        "Fairfax, VA",
        "fairfax, va (gmu)",  # N-03 case variant: only canonical spelling passes
        " Fairfax, VA (GMU) ",
        "Reykjavick, Iceland",  # N-04 misspelled
        "Richmnd, VA",
        "Tokyo, Japan",  # N-05 real place, not in the prepared artifact
        "Paris, France",
    ],
)
def test_n02_n05_non_canonical_places_are_invalid_and_list_valid_values(place):
    message = assert_error(call(AT_LOCATION, {"place": place}))
    # Recovery: the message names the canonical values the caller can retry with.
    assert "not one of" in message
    assert "Richmond, VA" in message
    assert "data_access_failure" not in message


# --------------------------------------------------------------------------- #
# Invalid coordinates and parameters (N-06..N-08)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "arguments",
    [
        {"place": "38.8304,-77.3078"},
        {"place": "38.8304, -77.3078"},
        {"place": FAIRFAX, "latitude": 95.0},
        {"place": FAIRFAX, "temporal_resolution": 7},
    ],
)
def test_n06_coordinates_and_bad_parameters_are_invalid(arguments):
    assert_error(call(AT_LOCATION, arguments))


@pytest.mark.parametrize("geography_type", ["city", "", "LOCATION", None])
def test_n07_list_rejects_unknown_geography_type(geography_type):
    assert_error(call(LIST, {"geography_type": geography_type}))


@pytest.mark.parametrize("area", ["Virginia", "virginia bounding box", "Iceland", 5])
def test_n08_area_must_be_an_advertised_canonical_area(area):
    assert_error(call(AREA_MEAN, {"area_name": area}))


# --------------------------------------------------------------------------- #
# Temporal and NoData (N-09, N-10)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("resolution", ["monthly", "hourly", "annual", "forecast"])
def test_n09_non_long_term_resolutions_are_unsupported(resolution):
    assert_temporal_unsupported(
        call(AT_LOCATION, {"place": FAIRFAX, "temporal_resolution": resolution})
    )


def test_n09_temporal_check_runs_before_place_lookup():
    # A dated request for a place without data is still "unsupported", never a
    # value and never a NoData record answered as if it were dated.
    assert_temporal_unsupported(
        call(AT_LOCATION, {"place": "Reykjavik, Iceland", "date": "2025-01-01"})
    )


def test_n10_nodata_is_unavailable_not_error_and_not_zero():
    result = call(AT_LOCATION, {"place": "Reykjavik, Iceland"})
    assert result.is_error is False
    record = result.structured_content
    assert record["status"] == "unavailable"
    assert record["reason"] == "masked_in_bounds"
    assert record["value"] is None
    text_equals_structured(result)


# --------------------------------------------------------------------------- #
# Insufficient coverage (N-11)
# --------------------------------------------------------------------------- #


def test_n11_partial_area_coverage_is_disclosed_not_hidden():
    result = call(AREA_MEAN, {"area_name": "Virginia bounding box"})
    assert result.is_error is False
    record = result.structured_content
    assert record["completeness"] == "partial"
    assert 0 < record["coverage"] < 1
    assert record["n_missing"] > 0
    assert record["n_valid"] + record["n_missing"] == record["n_expected"]
