"""Tests for the evidence-aware NASA POWER analysis (task 01A-128, metrics M2 and M3)."""

import asyncio
import calendar
import csv
import json
import statistics
from datetime import date, timedelta

import pytest

from src.mcp.nasa_power_analysis import (
    MIN_COVERAGE,
    MIN_YEARS_PER_MONTH,
    MIN_YEARS_PER_PERIOD,
    annual_mean,
    load_daily_series,
    monthly_means,
    period_comparison,
    seasonal_cycle,
)
from src.mcp.nasa_power_data import (
    NasaPowerDataError,
    NasaPowerRequestError,
    NasaPowerTemporalError,
)
from src.preprocessing.nasa_power_update import COLUMNS
from src.mcp.tool_result_compaction import (
    SEASONAL_FORMAT_VERSION,
    append_full_result_audit,
    compact_seasonal_cycle,
)
from src.schema.output_record import validate_record

PLACE = "Fairfax, VA (GMU)"
OTHER = "Reykjavik, Iceland"
# monthly base pattern (kWh/m2/day) and a small year-to-year increase
BASE = {
    1: 2.0,
    2: 2.8,
    3: 3.9,
    4: 5.0,
    5: 5.8,
    6: 6.3,
    7: 6.1,
    8: 5.5,
    9: 4.6,
    10: 3.5,
    11: 2.4,
    12: 1.9,
}
TEMP = {k: v * 4 - 2 for k, v in BASE.items()}  # degC, crosses zero in winter
STEP = 0.01
FIRST_YEAR, LAST_YEAR = 2015, 2024


def value_for(parameter, day):
    base = BASE if parameter == "ALLSKY_SFC_SW_DWN" else TEMP
    return round(base[day.month] + STEP * (day.year - FIRST_YEAR), 6)


def _row(
    place, parameter, day, value, status="available", reason="", provisional="false"
):
    return {
        "place": place,
        "query_lat": 38.829,
        "query_lon": -77.307,
        "grid_lat": 38.829,
        "grid_lon": -77.307,
        "parameter": parameter,
        "date": day.isoformat(),
        "value": "" if value is None else value,
        "status": status,
        "reason": reason,
        "unit": "kWh/m2/day" if "SW_DWN" in parameter else "degC",
        "source_unit": "kW-hr/m^2/day" if "SW_DWN" in parameter else "C",
        "community": "RE",
        "api_version": "v2.10.0",
        "sources": "MERRA2;POWER;SYN1DEG",
        "time_standard": "LST",
        "provisional": provisional,
        "retrieved_at": "2026-10-13T19:19:14Z",
    }


def build_store(tmp_path, missing=(), provisional_from=None, latest="2025-06-30"):
    """Write a complete daily store 2015-2024 for two places and two parameters.

    ``missing`` is a set of (parameter, date) pairs stored as unavailable.
    ``provisional_from`` marks every day on or after that date as provisional.
    """
    version = "nasa-power-analysis-test"
    relative = f"versions/{version}/nasa_power_daily.csv"
    data_path = tmp_path / relative
    data_path.parent.mkdir(parents=True)
    rows = []
    day = date(FIRST_YEAR, 1, 1)
    while day <= date(LAST_YEAR, 12, 31):
        for parameter in ("ALLSKY_SFC_SW_DWN", "T2M"):
            provisional = (
                "true" if provisional_from and day >= provisional_from else "false"
            )
            if (parameter, day) in missing:
                rows.append(
                    _row(
                        PLACE,
                        parameter,
                        day,
                        None,
                        "unavailable",
                        "source_fill_value",
                        provisional,
                    )
                )
            else:
                rows.append(
                    _row(
                        PLACE,
                        parameter,
                        day,
                        value_for(parameter, day),
                        provisional=provisional,
                    )
                )
        rows.append(_row(OTHER, "ALLSKY_SFC_SW_DWN", day, 1.0))
        day += timedelta(days=1)
    with data_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    pointer = {
        "data_path": relative,
        "dataset_version": version,
        "latest_validated_date": {
            code: latest
            for code in (
                "ALLSKY_SFC_SW_DWN",
                "CLRSKY_SFC_SW_DWN",
                "CLOUD_AMT",
                "T2M",
                "T2M_MAX",
                "T2M_MIN",
                "PRECTOTCORR",
            )
        },
    }
    (tmp_path / "current.json").write_text(json.dumps(pointer), encoding="utf-8")
    return tmp_path


@pytest.fixture
def store(tmp_path):
    return build_store(tmp_path)


def expected_annual_mean(year, pattern=BASE):
    days = {k: calendar.monthrange(year, k)[1] for k in range(1, 13)}
    total = sum(days.values())
    return (
        sum(days[k] * (pattern[k] + STEP * (year - FIRST_YEAR)) for k in days) / total
    )


# ---------------------------------------------------------------- building blocks


def test_series_reader_returns_every_day_and_a_provenance_template(store):
    series = load_daily_series(PLACE, "solar_irradiance_all_sky", 2015, 2016, store)
    assert len(series["values"]) == 366 + 365
    assert series["code"] == "ALLSKY_SFC_SW_DWN"
    assert series["template"]["source_id"] == "nasa_power"
    assert series["template"]["unit"] == "kWh/m2/day"
    assert series["values"][date(2016, 7, 1)] == pytest.approx(BASE[7] + STEP)


def test_monthly_means_exclude_unavailable_days_and_count_them(tmp_path):
    missing = {("ALLSKY_SFC_SW_DWN", date(2015, 7, d)) for d in (1, 2)}
    store = build_store(tmp_path, missing=missing)
    series = load_daily_series(PLACE, "solar_irradiance_all_sky", 2015, 2015, store)
    months = monthly_means(series["values"])
    july = months[(2015, 7)]
    assert july == {
        "mean": pytest.approx(BASE[7]),
        "n_expected": 31,
        "n_valid": 29,
        "days": 31,
    }
    assert annual_mean(months, 2015) == pytest.approx(expected_annual_mean(2015))


def test_month_below_ninety_percent_valid_days_has_no_mean(tmp_path):
    missing = {("ALLSKY_SFC_SW_DWN", date(2015, 7, d)) for d in range(1, 5)}
    store = build_store(tmp_path, missing=missing)
    series = load_daily_series(PLACE, "solar_irradiance_all_sky", 2015, 2015, store)
    months = monthly_means(series["values"])
    assert months[(2015, 7)]["mean"] is None
    assert months[(2015, 7)]["n_valid"] == 27
    assert annual_mean(months, 2015) is None


# ---------------------------------------------------------------- M2 seasonal cycle


def test_seasonal_cycle_matches_independent_arithmetic(store):
    result = seasonal_cycle(PLACE, "solar_irradiance_all_sky", 2015, 2024, store)
    assert result["status"] == "available"
    assert result["max_month"] == 6 and result["min_month"] == 12
    expected = {k: BASE[k] + STEP * 4.5 for k in BASE}
    for k in range(1, 13):
        assert result["monthly_means"][str(k)] == pytest.approx(expected[k])
    assert result["seasonal_range"] == pytest.approx(expected[6] - expected[12])
    assert result["ratio_min_over_max"] == pytest.approx(expected[12] / expected[6])

    expected_period_mean = sum(
        expected_annual_mean(year) for year in range(FIRST_YEAR, LAST_YEAR + 1)
    ) / (LAST_YEAR - FIRST_YEAR + 1)

    assert result["mean_daily_over_period"] == pytest.approx(expected_period_mean)
    assert result["mean_daily_over_period_n_years"] == 10
    assert "calendar-day-weighted" in result["mean_daily_over_period_method"]

    assert len(result["records"]) == 13
    for record in result["records"]:
        assert validate_record(record) == []
        assert record["record_kind"] == "derived_statistic"
        assert record["data_basis"] == "derived"
        assert record["status"] == "available"
        assert record["provisional"] is False
    july = result["records"][6]
    assert july["month"] == 7 and july["statistic"] == "mean"
    assert july["n_expected"] == 310 and july["n_valid"] == 310
    rng = result["records"][12]
    assert rng["statistic"] == "range" and rng["month"] is None
    assert rng["n_expected"] == 3653 and rng["coverage"] == 1.0
    assert "not observations of any single year" in result["explanation"]


def test_seasonal_cycle_reports_no_ratio_for_temperature(store):
    result = seasonal_cycle(PLACE, "air_temperature_mean", 2015, 2024, store)
    assert result["status"] == "available"
    assert result["ratio_min_over_max"] is None
    assert result["records"][0]["unit"] == "degC"
    assert "arbitrary" in result["explanation"]


def test_seasonal_cycle_with_too_few_valid_years_returns_no_value(tmp_path):
    # July of 2015 and 2016 lose 4 days each: only 2017 keeps a valid July
    missing = {
        ("ALLSKY_SFC_SW_DWN", date(year, 7, d))
        for year in (2015, 2016)
        for d in range(1, 5)
    }
    store = build_store(tmp_path, missing=missing)
    result = seasonal_cycle(PLACE, "solar_irradiance_all_sky", 2015, 2017, store)
    assert result["status"] == "insufficient_data"
    assert result["reason"] == "too_few_periods"
    assert result["seasonal_range"] is None and result["max_month"] is None
    assert result["mean_daily_over_period"] is None
    for record in result["records"]:
        assert validate_record(record) == []
        assert record["value"] is None
        assert record["status"] == "insufficient_data"
    july = result["records"][6]
    assert july["n_valid"] == 93 - 8 and july["n_missing"] == 8
    assert (
        "July" in result["explanation"]
        and f"{MIN_YEARS_PER_MONTH}" in result["explanation"]
    )


def test_seasonal_cycle_below_coverage_threshold_returns_no_value(tmp_path):
    # keep every month valid in at least 3 years, but remove most of a year
    missing = set()
    for year in (2018, 2019, 2020, 2021):
        for k in range(1, 13):
            for d in range(1, calendar.monthrange(year, k)[1] + 1):
                missing.add(("ALLSKY_SFC_SW_DWN", date(year, k, d)))
    store = build_store(tmp_path, missing=missing)
    result = seasonal_cycle(PLACE, "solar_irradiance_all_sky", 2015, 2024, store)
    assert result["status"] == "insufficient_data"
    assert result["reason"] == "below_agreed_threshold"
    coverage = result["records"][12]["coverage"]
    assert coverage < MIN_COVERAGE
    assert result["records"][12]["completeness"] == "partial"


def test_seasonal_cycle_flags_provisional_inputs(tmp_path):
    store = build_store(tmp_path, provisional_from=date(2024, 10, 1))
    result = seasonal_cycle(PLACE, "solar_irradiance_all_sky", 2022, 2024, store)
    assert result["status"] == "available"
    assert all(r["provisional"] is True for r in result["records"])
    assert all(
        r["temporal_interpretation"] == "recent_provisional" for r in result["records"]
    )
    assert "provisional" in result["explanation"]


# ---------------------------------------------------------------- M3 period comparison


def test_period_comparison_matches_independent_arithmetic(store):
    result = period_comparison(
        PLACE, "solar_irradiance_all_sky", (2015, 2019), (2020, 2024), store
    )
    assert result["status"] == "available"
    p1 = statistics.fmean(expected_annual_mean(y) for y in range(2015, 2020))
    p2 = statistics.fmean(expected_annual_mean(y) for y in range(2020, 2025))
    mean_1, mean_2, difference = result["records"]
    assert mean_1["value"] == pytest.approx(p1)
    assert mean_2["value"] == pytest.approx(p2)
    assert difference["value"] == pytest.approx(p2 - p1)
    assert result["relative_difference"] == pytest.approx((p2 - p1) / p1)
    all_years = [expected_annual_mean(y) for y in range(2015, 2025)]
    assert result["interannual_sd_all_years"] == pytest.approx(
        statistics.stdev(all_years)
    )
    assert result["difference_in_sd_units"] == pytest.approx(
        (p2 - p1) / statistics.stdev(all_years)
    )
    for record in result["records"]:
        assert validate_record(record) == []
        assert record["data_basis"] == "derived"
    assert mean_1["record_kind"] == "derived_statistic"
    assert mean_1["weighting"] == "day_weighted_calendar"
    assert mean_1["n_expected"] == 5 and mean_1["n_valid"] == 5
    assert difference["record_kind"] == "comparison"
    assert difference["operands"] == [mean_1["record_id"], mean_2["record_id"]]
    assert difference["within_uncertainty"] is None
    assert result["direction"] == "period 2 minus period 1"
    assert "not a trend" in result["explanation"]
    assert len(result["annual_means"]) == 10


def test_period_comparison_reports_no_percentage_for_temperature(store):
    result = period_comparison(
        PLACE, "air_temperature_mean", (2015, 2019), (2020, 2024), store
    )
    assert result["status"] == "available"
    assert result["relative_difference"] is None
    p1 = statistics.fmean(expected_annual_mean(y, TEMP) for y in range(2015, 2020))
    p2 = statistics.fmean(expected_annual_mean(y, TEMP) for y in range(2020, 2025))
    assert result["records"][2]["value"] == pytest.approx(p2 - p1)
    assert "arbitrary zero" in result["explanation"]


def test_period_with_too_few_complete_years_returns_no_value(tmp_path):
    # July 2016 loses 4 days -> 2016 incomplete -> period 1 has 2 complete years
    missing = {("ALLSKY_SFC_SW_DWN", date(2016, 7, d)) for d in range(1, 5)}
    store = build_store(tmp_path, missing=missing)
    result = period_comparison(
        PLACE, "solar_irradiance_all_sky", (2015, 2017), (2018, 2020), store
    )
    assert result["status"] == "insufficient_data"
    assert result["reason"] == "too_few_periods"
    mean_1, mean_2, difference = result["records"]
    assert mean_1["status"] == "insufficient_data" and mean_1["value"] is None
    assert mean_1["n_valid"] == 2 and mean_1["n_missing"] == 1
    assert mean_2["status"] == "available"
    assert difference["value"] is None
    assert result["annual_means"]["2016"] is None
    for record in result["records"]:
        assert validate_record(record) == []
    assert f"{MIN_YEARS_PER_PERIOD}" in result["explanation"]


def test_period_comparison_flags_provisional_inputs(tmp_path):
    store = build_store(tmp_path, provisional_from=date(2024, 10, 1))
    result = period_comparison(
        PLACE, "solar_irradiance_all_sky", (2015, 2019), (2020, 2024), store
    )
    mean_1, mean_2, difference = result["records"]
    assert mean_1["provisional"] is False
    assert mean_2["provisional"] is True
    assert difference["provisional"] is True


def test_period_comparison_labels_the_temporal_interpretation_of_each_side(tmp_path):
    # 01A-132 R-T6: each operand states its own interpretation
    store = build_store(tmp_path, provisional_from=date(2024, 10, 1))
    result = period_comparison(
        PLACE, "solar_irradiance_all_sky", (2015, 2019), (2020, 2024), store
    )
    mean_1, mean_2, difference = result["records"]
    assert mean_1["temporal_interpretation"] == "historical_dated"
    assert mean_2["temporal_interpretation"] == "recent_provisional"
    assert difference["temporal_interpretation"] == "recent_provisional"
    assert difference["operands"] == [mean_1["record_id"], mean_2["record_id"]]


@pytest.mark.parametrize(
    "parameter, resolution",
    [("solar_irradiance_all_sky", 3600.0), ("air_temperature_mean", 2250.0)],
)
def test_period_records_state_years_method_and_native_resolution(
    store, parameter, resolution
):
    # 01A-132 R-G8, R-W9, AC-US6-2 and the NASA POWER part of R-S3
    result = period_comparison(PLACE, parameter, (2015, 2019), (2020, 2024), store)
    mean_1, mean_2, difference = result["records"]
    assert (mean_1["period_start"], mean_1["period_end"]) == (
        "2015-01-01",
        "2019-12-31",
    )
    assert (mean_2["period_start"], mean_2["period_end"]) == (
        "2020-01-01",
        "2024-12-31",
    )
    assert "complete calendar years 2015-2019" in mean_1["period_description"]
    assert (difference["period_start"], difference["period_end"]) == (
        "2015-01-01",
        "2024-12-31",
    )
    for record in (mean_1, mean_2):
        assert record["statistic"] == "mean"
        assert record["weighting"] == "day_weighted_calendar"
        assert record["n_expected"] == 5
        assert record["n_valid"] == 5 and record["n_missing"] == 0
    for record in result["records"]:
        assert record["source_id"] == "nasa_power"
        assert record["unit"]
        assert record["resolution_arcsec"] == resolution


# ---------------------------------------------------------------- rejected requests


@pytest.mark.parametrize(
    "periods, message",
    [
        (((2015, 2019), (2018, 2024)), "must not overlap"),
        (((2020, 2024), (2015, 2019)), "must not overlap"),
        (((2019, 2015), (2020, 2024)), "end year must not precede"),
    ],
)
def test_overlapping_or_reversed_periods_are_invalid(store, periods, message):
    with pytest.raises(NasaPowerRequestError, match=message):
        period_comparison(PLACE, "solar_irradiance_all_sky", *periods, store)


def test_unknown_place_and_parameter_are_invalid(store):
    with pytest.raises(NasaPowerRequestError, match="Place is not"):
        seasonal_cycle("Atlantis", "solar_irradiance_all_sky", 2015, 2017, store)
    with pytest.raises(NasaPowerRequestError, match="Unsupported"):
        seasonal_cycle(PLACE, "ALLSKY_SFC_SW_DWN", 2015, 2017, store)


def test_years_outside_the_published_availability_are_unsupported(store):
    with pytest.raises(NasaPowerTemporalError):
        seasonal_cycle(PLACE, "solar_irradiance_all_sky", 2000, 2003, store)
    with pytest.raises(NasaPowerTemporalError):
        period_comparison(
            PLACE, "solar_irradiance_all_sky", (2015, 2019), (2020, 2025), store
        )


def test_incomplete_store_is_a_data_error_not_an_estimate(tmp_path):
    store = build_store(tmp_path)
    data_path = store / json.loads((store / "current.json").read_text())["data_path"]
    lines = data_path.read_text(encoding="utf-8").splitlines(keepends=True)
    data_path.write_text(
        "".join(lines[:-1]), encoding="utf-8"
    )  # drop the last stored day
    with pytest.raises(NasaPowerDataError, match="incomplete"):
        seasonal_cycle(OTHER, "solar_irradiance_all_sky", 2015, 2024, store)


def test_duplicated_day_is_a_data_error_even_when_every_day_is_present(tmp_path):
    store = build_store(tmp_path)
    data_path = store / json.loads((store / "current.json").read_text())["data_path"]
    lines = data_path.read_text(encoding="utf-8").splitlines(keepends=True)
    data_path.write_text(
        "".join(lines + [lines[-1]]), encoding="utf-8"
    )  # every day stored, the last one twice
    with pytest.raises(NasaPowerDataError, match="incomplete"):
        seasonal_cycle(OTHER, "solar_irradiance_all_sky", 2015, 2024, store)


# ---------------------------------------------------------------- server tools


def _call(name, arguments):
    import src.mcp.server as server_module

    return asyncio.run(server_module.server.call_tool(name, arguments))


def test_seasonal_cycle_tool_returns_compact_result(store, monkeypatch):
    monkeypatch.setenv("NASA_POWER_STORE", str(store))
    monkeypatch.setenv("TEAM_AURORA_RESULT_FORMAT", "compact-v2")
    result = _call(
        "get_nasa_power_seasonal_cycle_at_location",
        {
            "place": PLACE,
            "parameter": "solar_irradiance_all_sky",
            "start_year": 2015,
            "end_year": 2024,
        },
    )

    assert result.is_error is False
    payload = result.structured_content
    assert json.loads(result.content[0].text) == payload

    # Top-level status is retained for runner/grader compatibility.
    assert payload["status"] == "available"
    assert "reason" not in payload

    # The experimental compact-v2 result has its own format revision.
    assert payload["format_version"] == "01A-216-v1.1r3"
    assert "records" not in payload
    assert len(payload["rows"]) == 12
    assert payload["row_fields"] == ["month", "value"]

    # Required scientific and provenance information remains represented.
    assert payload["summary"]["place"] == PLACE
    assert payload["summary"]["parameter"] == "solar_irradiance_all_sky"
    assert payload["summary"]["years"] == [2015, 2024]

    expected_period_mean = sum(
        expected_annual_mean(year) for year in range(FIRST_YEAR, LAST_YEAR + 1)
    ) / (LAST_YEAR - FIRST_YEAR + 1)

    assert payload["summary"]["mean_daily_over_period"] == pytest.approx(
        expected_period_mean
    )
    assert payload["summary"]["mean_daily_over_period_n_years"] == 10
    assert "calendar-day-weighted" in payload["methods"]["period_mean"]

    assert payload["header"]["source_id"] == "nasa_power"
    assert payload["header"]["data_basis"] == "derived"
    assert payload["header"]["unit"] == "kWh/m2/day"

    _assert_no_none(payload)


def test_period_comparison_tool_returns_validated_records(store, monkeypatch):
    monkeypatch.setenv("NASA_POWER_STORE", str(store))
    result = _call(
        "compare_nasa_power_periods_at_location",
        {
            "place": PLACE,
            "parameter": "air_temperature_mean",
            "period_1_start_year": 2015,
            "period_1_end_year": 2019,
            "period_2_start_year": 2020,
            "period_2_end_year": 2024,
        },
    )
    assert result.is_error is False
    payload = result.structured_content

    assert payload["format_version"] == "01A-216-v1.2r1"
    assert "records" not in payload
    assert payload["status"] == "available"

    assert payload["summary"]["place"] == PLACE
    assert payload["summary"]["parameter"] == "air_temperature_mean"
    assert payload["summary"]["period_1"] == [2015, 2019]
    assert payload["summary"]["period_2"] == [2020, 2024]
    assert payload["summary"]["direction"] == "period 2 minus period 1"

    assert payload["comparison"]["status"] == "available"
    assert "relative_difference" not in payload["comparison"]
    assert "arbitrary zero" in payload["explanation"]

    assert payload["header"]["source_id"] == "nasa_power"
    assert payload["header"]["data_basis"] == "derived"
    assert payload["header"]["unit"] == "degC"

    assert len(payload["period_rows"]) == 2
    assert len(payload["annual_rows"]) == 10
    assert payload["missing_years"] == []

    _assert_no_none(payload)


def test_period_compact_result_preserves_scientific_values(store, monkeypatch):
    monkeypatch.setenv("NASA_POWER_STORE", str(store))

    full = period_comparison(
        PLACE,
        "solar_irradiance_all_sky",
        (2015, 2019),
        (2020, 2024),
        store,
    )

    result = _call(
        "compare_nasa_power_periods_at_location",
        {
            "place": PLACE,
            "parameter": "solar_irradiance_all_sky",
            "period_1_start_year": 2015,
            "period_1_end_year": 2019,
            "period_2_start_year": 2020,
            "period_2_end_year": 2024,
        },
    )

    payload = result.structured_content

    assert payload["period_rows"][0][3] == full["records"][0]["value"]
    assert payload["period_rows"][1][3] == full["records"][1]["value"]
    assert payload["comparison"]["difference"] == full["records"][2]["value"]
    assert payload["comparison"]["relative_difference"] == full["relative_difference"]
    assert (
        payload["comparison"]["interannual_sd_all_years"]
        == full["interannual_sd_all_years"]
    )
    assert (
        payload["comparison"]["difference_in_sd_units"]
        == full["difference_in_sd_units"]
    )

    expected_annual = [
        [int(year), value]
        for year, value in full["annual_means"].items()
        if value is not None
    ]
    expected_missing = [
        int(year) for year, value in full["annual_means"].items() if value is None
    ]

    assert payload["annual_rows"] == expected_annual
    assert payload["missing_years"] == expected_missing
    assert payload["thresholds"] == full["thresholds"]
    assert payload["limitations"] == full["limitations"]
    assert payload["source_details_tool"] == full["source_details_tool"]

    _assert_no_none(payload)


@pytest.mark.parametrize(
    "name, arguments",
    [
        (
            "get_nasa_power_seasonal_cycle_at_location",
            {
                "place": "Atlantis",
                "parameter": "solar_irradiance_all_sky",
                "start_year": 2015,
                "end_year": 2017,
            },
        ),
        (
            "get_nasa_power_seasonal_cycle_at_location",
            {
                "place": PLACE,
                "parameter": "ALLSKY_SFC_SW_DWN",
                "start_year": 2015,
                "end_year": 2017,
            },
        ),
        (
            "get_nasa_power_seasonal_cycle_at_location",
            {
                "place": PLACE,
                "parameter": "solar_irradiance_all_sky",
                "start_year": "2015",
                "end_year": 2017,
            },
        ),
        (
            "compare_nasa_power_periods_at_location",
            {
                "place": PLACE,
                "parameter": "solar_irradiance_all_sky",
                "period_1_start_year": 2015,
                "period_1_end_year": 2019,
                "period_2_start_year": 2018,
                "period_2_end_year": 2024,
            },
        ),
    ],
)
def test_analysis_tools_reject_invalid_arguments(store, monkeypatch, name, arguments):
    monkeypatch.setenv("NASA_POWER_STORE", str(store))
    result = _call(name, arguments)
    assert result.is_error is True
    assert result.structured_content["reason"] == "invalid_parameter"
    assert result.structured_content["value"] is None


def test_analysis_tools_report_unsupported_years_without_a_value(store, monkeypatch):
    monkeypatch.setenv("NASA_POWER_STORE", str(store))
    result = _call(
        "get_nasa_power_seasonal_cycle_at_location",
        {
            "place": PLACE,
            "parameter": "solar_irradiance_all_sky",
            "start_year": 2023,
            "end_year": 2025,
        },
    )
    assert result.is_error is False
    assert result.structured_content["status"] == "unsupported"
    assert result.structured_content["reason"] == "temporal_not_available"
    assert result.structured_content["value"] is None


def test_analysis_tools_sanitize_a_missing_store(tmp_path, monkeypatch):
    monkeypatch.setenv("NASA_POWER_STORE", str(tmp_path / "missing"))
    result = _call(
        "compare_nasa_power_periods_at_location",
        {
            "place": PLACE,
            "parameter": "solar_irradiance_all_sky",
            "period_1_start_year": 2015,
            "period_1_end_year": 2019,
            "period_2_start_year": 2020,
            "period_2_end_year": 2024,
        },
    )
    assert result.is_error is True
    assert result.structured_content["reason"] == "data_access_failure"
    assert "missing" not in result.structured_content["message"]


# ------------------------------------------------------ 01A-216 compaction v1.1


def _assert_no_none(value):
    """The model-facing compact representation must not contain JSON nulls."""
    if isinstance(value, dict):
        for child in value.values():
            _assert_no_none(child)
    elif isinstance(value, list):
        for child in value:
            _assert_no_none(child)
    else:
        assert value is not None


def test_seasonal_compaction_preserves_values_counts_and_provenance(store):
    full = seasonal_cycle(
        PLACE,
        "solar_irradiance_all_sky",
        2015,
        2024,
        store,
    )
    compact = compact_seasonal_cycle(full, experiment=True)
    frozen_format = compact_seasonal_cycle(full)

    assert compact["format_version"] == "01A-216-v1.1r3"
    assert frozen_format["format_version"] == SEASONAL_FORMAT_VERSION
    assert frozen_format["explanation"] == full["explanation"]
    assert "records" not in compact

    monthly = full["records"][:12]
    range_record = full["records"][12]

    # Scientific values are copied exactly; the compact representation does
    # not perform display rounding or recalculate them.
    assert compact["row_fields"] == ["month", "value"]
    assert compact["rows"] == [
        [month, full["monthly_means"][str(month)]] for month in range(1, 13)
    ]

    assert compact["count_fields"] == ["month", "n_expected", "n_valid"]
    assert compact["counts"] == [
        [record["month"], record["n_expected"], record["n_valid"]] for record in monthly
    ]

    header = compact["header"]
    for field in (
        "schema_version",
        "record_kind",
        "source_id",
        "source_version",
        "source_product",
        "dataset_version",
        "layer",
        "unit",
        "geometry_type",
        "resolution_arcsec",
        "data_basis",
        "temporal_interpretation",
        "temporal_resolution",
        "period_start",
        "period_end",
        "time_standard",
        "provisional",
        "weighting",
    ):
        assert header[field] == monthly[0][field]

    summary = compact["summary"]
    assert compact["status"] == full["status"]
    assert "reason" not in compact
    assert summary["place"] == full["place"]
    assert summary["parameter"] == full["parameter"]
    assert summary["years"] == full["years"]
    assert summary["max_month"] == full["max_month"]
    assert summary["min_month"] == full["min_month"]
    assert summary["seasonal_range"] == full["seasonal_range"]
    assert summary["ratio_min_over_max"] == full["ratio_min_over_max"]
    assert summary["n_expected"] == range_record["n_expected"]
    assert summary["n_valid"] == range_record["n_valid"]
    assert summary["n_expected"] - summary["n_valid"] == range_record["n_missing"]
    assert (
        round(summary["n_valid"] / summary["n_expected"], 6) == range_record["coverage"]
    )

    assert compact["exceptions"] == {}
    assert compact["thresholds"] == full["thresholds"]
    assert len(compact["limitations"]) == 1
    assert "missing days are excluded" in compact["limitations"][0]
    assert "not GSA PVOUT" in compact["limitations"][0]
    assert "not observations of any single year" in compact["explanation"]
    assert len(compact["explanation"]) < len(full["explanation"])
    assert "source_details_tool" not in compact

    _assert_no_none(compact)


def test_seasonal_compaction_represents_every_adr_field(store):
    from src.schema.output_record import FIELDS

    full = seasonal_cycle(
        PLACE,
        "solar_irradiance_all_sky",
        2015,
        2024,
        store,
    )
    compact = compact_seasonal_cycle(full)

    represented = (
        set(compact["header"])
        | set(compact["shared_null_fields"])
        | set(compact["row_fields"])
        | set(compact["count_fields"])
        | set(compact["derived_fields"])
    )

    assert set(FIELDS) - represented == set()


def test_seasonal_compaction_omits_inapplicable_temperature_ratio(store):
    full = seasonal_cycle(
        PLACE,
        "air_temperature_mean",
        2015,
        2024,
        store,
    )
    assert full["ratio_min_over_max"] is None

    compact = compact_seasonal_cycle(full, experiment=True)

    assert "ratio_min_over_max" not in compact["summary"]
    assert "No ratio is reported for a temperature" in compact["explanation"]
    _assert_no_none(compact)


def test_seasonal_compaction_uses_exceptions_instead_of_null_values(tmp_path):
    missing = {
        ("ALLSKY_SFC_SW_DWN", date(year, 7, day))
        for year in (2015, 2016)
        for day in range(1, 5)
    }
    store = build_store(tmp_path, missing=missing)

    full = seasonal_cycle(
        PLACE,
        "solar_irradiance_all_sky",
        2015,
        2017,
        store,
    )
    compact = compact_seasonal_cycle(full, experiment=True)

    assert compact["status"] == "insufficient_data"
    assert compact["reason"] == "too_few_periods"

    # Calculated monthly means are not reportable when the overall seasonal
    # result is insufficient_data because the ADR record values are null.
    assert compact["rows"] == []

    # Preserve the authoritative failing month and the original explanation.
    assert compact["failing_months"] == ["July"]
    assert "July" in compact["explanation"]
    assert f"{MIN_YEARS_PER_MONTH}" in compact["explanation"]
    assert "no value is estimated" in compact["explanation"].lower()

    # All months inherit the overall status/reason, so no redundant
    # per-month exception entries are required.
    assert compact["exceptions"] == {}

    # No unavailable value is replaced by zero or JSON null.
    _assert_no_none(compact)


@pytest.mark.parametrize("failure", ["too_few_periods", "below_agreed_threshold"])
def test_experimental_seasonal_explanation_keeps_provisional_notice(tmp_path, failure):
    if failure == "too_few_periods":
        missing = {
            ("ALLSKY_SFC_SW_DWN", date(year, 7, day))
            for year in (2015, 2016)
            for day in range(1, 5)
        }
        store = build_store(
            tmp_path,
            missing=missing,
            provisional_from=date(2017, 10, 1),
        )
        full = seasonal_cycle(
            PLACE,
            "solar_irradiance_all_sky",
            2015,
            2017,
            store,
        )
    else:
        missing = {
            ("ALLSKY_SFC_SW_DWN", date(year, month, day))
            for year in range(2015, 2020)
            for month in range(1, 13)
            for day in range(1, calendar.monthrange(year, month)[1] + 1)
        }
        store = build_store(
            tmp_path,
            missing=missing,
            provisional_from=date(2024, 10, 1),
        )
        full = seasonal_cycle(
            PLACE,
            "solar_irradiance_all_sky",
            2015,
            2024,
            store,
        )

    assert full["status"] == "insufficient_data"
    assert full["reason"] == failure
    compact = compact_seasonal_cycle(full, experiment=True)
    assert "Some input days are provisional" in compact["explanation"]


def test_seasonal_full_result_audit_is_local_and_untouched(store, tmp_path):
    full = seasonal_cycle(
        PLACE,
        "solar_irradiance_all_sky",
        2015,
        2024,
        store,
    )
    compact = compact_seasonal_cycle(full)
    audit_path = tmp_path / "audit" / "full-results.jsonl"

    written = append_full_result_audit(
        "get_nasa_power_seasonal_cycle_at_location",
        {
            "place": PLACE,
            "parameter": "solar_irradiance_all_sky",
            "start_year": 2015,
            "end_year": 2024,
        },
        full,
        environ={"TEAM_AURORA_FULL_RESULT_AUDIT": str(audit_path)},
    )

    assert written == audit_path
    entries = [
        json.loads(line) for line in audit_path.read_text(encoding="utf-8").splitlines()
    ]
    assert len(entries) == 1
    assert entries[0]["tool"] == "get_nasa_power_seasonal_cycle_at_location"
    assert entries[0]["full_result"] == full
    assert len(entries[0]["full_result"]["records"]) == 13

    # The audit copy is never embedded in what will be sent to the model.
    assert "records" not in compact
    assert "full_result" not in compact


def test_seasonal_full_result_audit_is_off_by_default(store, tmp_path):
    full = seasonal_cycle(
        PLACE,
        "solar_irradiance_all_sky",
        2015,
        2024,
        store,
    )
    audit_path = tmp_path / "should-not-exist.jsonl"

    assert (
        append_full_result_audit(
            "get_nasa_power_seasonal_cycle_at_location",
            {},
            full,
            environ={},
        )
        is None
    )
    assert not audit_path.exists()


def test_seasonal_mcp_boundary_sends_compact_and_audits_full(store, monkeypatch):
    import asyncio
    import json

    import src.mcp.server as server_module

    monkeypatch.setenv("TEAM_AURORA_RESULT_FORMAT", "compact-v2")

    full = seasonal_cycle(
        PLACE,
        "solar_irradiance_all_sky",
        2015,
        2024,
        store,
    )

    monkeypatch.setattr(
        server_module,
        "list_nasa_power_places",
        lambda: [PLACE],
    )
    monkeypatch.setattr(
        server_module,
        "list_parameter_names",
        lambda: ["solar_irradiance_all_sky"],
    )
    monkeypatch.setattr(
        server_module,
        "_nasa_cached",
        lambda _tool, _arguments, compute: compute(),
    )
    monkeypatch.setattr(
        server_module,
        "seasonal_cycle",
        lambda *_args, **_kwargs: full,
    )

    audited = []

    def capture_audit(tool, arguments, full_result):
        audited.append((tool, arguments, full_result))

    monkeypatch.setattr(
        server_module,
        "append_full_result_audit",
        capture_audit,
    )

    arguments = {
        "place": PLACE,
        "parameter": "solar_irradiance_all_sky",
        "start_year": 2015,
        "end_year": 2024,
    }

    result = asyncio.run(
        server_module.server.call_tool(
            "get_nasa_power_seasonal_cycle_at_location",
            arguments,
        )
    )

    expected = compact_seasonal_cycle(full, experiment=True)

    assert result.is_error is False
    assert result.structured_content == expected
    assert json.loads(result.content[0].text) == expected

    # ClimateGPT receives only the compact representation.
    assert "records" not in result.structured_content
    assert "full_result" not in result.structured_content

    # Full validated ADR result remains available to local audit.
    assert len(audited) == 1
    assert audited[0][0] == "get_nasa_power_seasonal_cycle_at_location"
    assert audited[0][1] == arguments
    assert audited[0][2] == full
    assert len(audited[0][2]["records"]) == 13
