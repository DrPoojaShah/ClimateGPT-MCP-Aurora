"""Tests for the expected-answer script of the evaluation question bank (01A-151).

The script produces the ground truth of the benchmark, so every kind of
answer is checked here against a value worked out by hand. The NASA POWER
store is built with the fake API of the update-workflow tests and holds
values that are easy to predict:

    T2M          month number + (year - 2001)
    T2M_MAX      T2M + 5
    PRECTOTCORR  2 mm on the first day of a month, 0 on the other days
"""

import calendar
import csv
import json
from datetime import date

import pytest

from scripts.evaluation import compute_expected_answers as cea
from src.preprocessing import nasa_power_update as npu
from tests.unit.test_nasa_power_update import FakePower

PLACE = "Fairfax, VA (GMU)"
PARAMS = ["T2M", "T2M_MAX", "PRECTOTCORR"]
LAST = date(2006, 12, 31)


class SimplePower(FakePower):
    def value(self, name, day, lat):
        temperature = day.month + (day.year - 2001)
        if name == "T2M":
            return float(temperature)
        if name == "T2M_MAX":
            return float(temperature + 5)
        return 2.0 if day.day == 1 else 0.0


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    root = tmp_path_factory.mktemp("power")
    places = root / "places.csv"
    places.write_text(
        "place,preset,query_lat,query_lon\n"
        f'"{PLACE}",virginia-cities,38.8304,-77.3078\n'
    )
    record = npu.run_update(
        store=root / "store",
        places_file=places,
        parameters=PARAMS,
        initial_start=date(2001, 1, 1),
        end=LAST,
        fetch=SimplePower({name: LAST for name in PARAMS}),
        pause=0,
    )
    assert record["outcome"] == "published"
    return cea.Store(root / "store")


@pytest.fixture
def gsa(tmp_path):
    def point(lat, value, status="available", reason=None):
        return {
            "record_kind": "point_value",
            "dataset_version": "gsa-test",
            "query_lat": lat,
            "query_lon": 0.0,
            "value": value,
            "unit": "kWh/kWp/day",
            "status": status,
            "reason": reason,
        }

    area = {
        "record_kind": "area_statistic",
        "dataset_version": "gsa-test",
        "area_name": "Box",
        "value": 4.5,
        "unit": "kWh/kWp/day",
        "status": "available",
        "statistic": "mean",
        "weighting": "unweighted",
        "n_expected": 10,
        "n_valid": 9,
        "n_missing": 1,
        "coverage": 0.9,
        "completeness": "partial",
    }
    records = [
        point(1.0, 4.0),
        point(2.0, 5.0),
        point(3.0, 4.9),
        point(4.0, None, "unavailable", "masked_in_bounds"),
        area,
    ]
    path = tmp_path / "records.json"
    path.write_text(json.dumps({"records": records}))
    places = tmp_path / "places.csv"
    places.write_text(
        "place,preset,query_lat,query_lon\n"
        "Low,x,1.0,0.0\nHigh,x,2.0,0.0\nNear,x,3.0,0.0\nMasked,x,4.0,0.0\n"
    )
    return cea.Gsa(path, places)


def run(spec, gsa=None, store=None):
    return cea.answer(spec, cea.Data(gsa, store))


def weighted_month(year):
    """Day-weighted mean of the month numbers 1 to 12 of one year."""
    days = [calendar.monthrange(year, m)[1] for m in range(1, 13)]
    return sum(m * d for m, d in zip(range(1, 13), days)) / sum(days)


# --- GSA


def test_gsa_value_and_unavailable_place(gsa):
    assert run({"kind": "gsa_value", "place": "Low"}, gsa)["value"] == 4.0
    masked = run({"kind": "gsa_value", "place": "Masked"}, gsa)
    assert (masked["value"], masked["status"]) == (None, "unavailable")
    assert masked["reason"] == "masked_in_bounds"


def test_gsa_scaled_is_a_labelled_conversion(gsa):
    spec = {"kind": "gsa_scaled", "place": "Low", "factor": 365.25, "unit": "x/year"}
    result = run(spec, gsa)
    assert result["value"] == 1461.0
    assert (result["from_value"], result["unit"]) == (4.0, "x/year")


def test_gsa_compare_ranks_and_applies_the_five_percent_rule(gsa):
    places = ["Low", "High", "Near", "Masked"]
    result = run({"kind": "gsa_compare", "places": places}, gsa)
    ranking = result["ranking"]
    assert [r["place"] for r in ranking] == ["High", "Near", "Low"]
    assert [r["difference_from_leader"] for r in ranking] == [0.0, -0.1, -1.0]
    # 0.1 / 5.0 = 2 % is inside the rule; 1.0 / 5.0 = 20 % is not
    assert [r["within_uncertainty_of_leader"] for r in ranking] == [True, True, False]
    assert result["unavailable"] == [{"place": "Masked", "reason": "masked_in_bounds"}]


def test_gsa_difference_keeps_the_order_asked(gsa):
    result = run({"kind": "gsa_difference", "place": "Low", "minus": "High"}, gsa)
    assert result["difference"] == -1.0
    assert result["relative_difference"] == -0.2
    assert result["within_uncertainty"] is False
    reverse = run({"kind": "gsa_difference", "place": "High", "minus": "Low"}, gsa)
    assert reverse["difference"] == 1.0
    assert reverse["relative_difference"] == 0.25


def test_gsa_area_mean_and_place_minus_area(gsa):
    area = run({"kind": "gsa_area_mean", "area": "Box"}, gsa)
    assert (area["value"], area["n_valid"], area["coverage"]) == (4.5, 9, 0.9)
    spec = {"kind": "gsa_minus_area", "places": ["Low", "High"], "area": "Box"}
    rows = run(spec, gsa)["place_minus_area_mean"]
    assert [r["difference"] for r in rows] == [-0.5, 0.5]


def test_unknown_place_or_area_is_an_error(gsa):
    with pytest.raises(cea.SpecError):
        run({"kind": "gsa_value", "place": "Paris"}, gsa)
    with pytest.raises(cea.SpecError):
        run({"kind": "gsa_area_mean", "area": "Texas"}, gsa)


def test_gsa_cross_check_finds_a_differing_value(gsa, tmp_path):
    extraction = tmp_path / "extraction.csv"
    extraction.write_text("place,pvout_annual\nLow,4.0\nHigh,5.5\nMasked,\n")
    assert gsa.cross_check(extraction) == (3, ["High"])


# --- NASA POWER: daily values


def test_nasa_daily_returns_the_stored_values(store):
    spec = {
        "kind": "nasa_daily",
        "place": PLACE,
        "parameters": ["T2M", "PRECTOTCORR"],
        "start": "2002-03-01",
        "end": "2002-03-02",
    }
    result = run(spec, store=store)["parameters"]
    # March 2002: 3 + 1
    assert [v["value"] for v in result["T2M"]["values"]] == [4.0, 4.0]
    assert [v["value"] for v in result["PRECTOTCORR"]["values"]] == [2.0, 0.0]
    assert result["T2M"]["unit"] == "degC"


def test_nasa_daily_refuses_more_than_31_days(store):
    spec = {
        "kind": "nasa_daily",
        "place": PLACE,
        "parameters": ["T2M"],
        "start": "2002-01-01",
        "end": "2002-02-01",
    }
    with pytest.raises(cea.SpecError, match="over the limit"):
        run(spec, store=store)


def test_nasa_daily_difference(store):
    spec = {
        "kind": "nasa_daily_difference",
        "place": PLACE,
        "date": "2003-07-20",
        "parameter": "T2M_MAX",
        "minus": "T2M",
    }
    result = run(spec, store=store)
    # July 2003: 7 + 2 = 9, and the maximum is 5 higher
    assert result["values"] == [14.0, 9.0]
    assert result["difference"] == 5.0


def test_nasa_window_maximum_mean_and_the_other_value_on_that_day(store):
    window = {
        "kind": "nasa_window",
        "place": PLACE,
        "parameter": "PRECTOTCORR",
        "start": "2001-01-25",
        "end": "2001-02-05",
    }
    highest = run({**window, "op": "max", "also": ["T2M"]}, store=store)
    assert (highest["value"], highest["dates"]) == (2.0, ["2001-02-01"])
    assert highest["on_those_dates"] == {"T2M": {"2001-02-01": 2.0}}
    mean = run({**window, "op": "mean"}, store=store)
    # one day with 2 mm in twelve days
    assert mean["value"] == round(2 / 12, 4)
    assert (mean["n_valid"], mean["n_expected"]) == (12, 12)


def test_nasa_count(store):
    spec = {
        "kind": "nasa_count",
        "place": PLACE,
        "parameter": "PRECTOTCORR",
        "start": "2003-06-01",
        "end": "2003-06-30",
        "above": 1.0,
    }
    assert run(spec, store=store)["count"] == 1


# --- NASA POWER: monthly cycle (M2)


def cycle(start, end, parameter="T2M"):
    return {
        "kind": "nasa_monthly_cycle",
        "place": PLACE,
        "parameter": parameter,
        "start_year": start,
        "end_year": end,
    }


def test_monthly_cycle_follows_m2(store):
    result = run(cycle(2001, 2004), store=store)
    # month k over 2001-2004 is k + mean(0, 1, 2, 3) = k + 1.5
    assert result["monthly_means"] == {k: k + 1.5 for k in range(1, 13)}
    assert (result["highest_month"], result["highest_value"]) == (12, 13.5)
    assert (result["lowest_month"], result["lowest_value"]) == (1, 2.5)
    assert result["seasonal_range"] == 11.0
    assert result["mean_of_monthly_means"] == 8.0
    assert (result["n_expected"], result["n_valid"], result["coverage"]) == (
        48,
        48,
        1.0,
    )
    assert "seasonal_ratio" not in result  # not reported for temperature


def test_monthly_cycle_needs_three_valid_years_per_month(store):
    result = run(cycle(2005, 2006), store=store)
    assert (result["status"], result["reason"]) == (
        "insufficient_data",
        "too_few_periods",
    )
    assert result["valid_years_per_month"][1] == 2


def test_monthly_cycle_needs_eighty_percent_coverage(store):
    # 2004-2008: every month has 3 valid years, but only 36 of 60 months
    result = run(cycle(2004, 2008), store=store)
    assert (result["status"], result["reason"]) == (
        "insufficient_data",
        "below_agreed_threshold",
    )
    assert (result["n_expected"], result["n_valid"], result["coverage"]) == (
        60,
        36,
        0.6,
    )


def test_cycle_difference_between_two_parameters(store):
    spec = {
        "kind": "nasa_cycle_difference",
        "start_year": 2001,
        "end_year": 2003,
        "of": {"place": PLACE, "parameter": "T2M_MAX"},
        "minus": {"place": PLACE, "parameter": "T2M"},
    }
    result = run(spec, store=store)
    assert set(result["monthly_difference"].values()) == {5.0}
    assert result["largest_difference"] == 5.0


# --- NASA POWER: periods (M3)


def test_period_mean_is_the_mean_of_complete_annual_means(store):
    spec = {
        "kind": "nasa_period_mean",
        "place": PLACE,
        "parameter": "T2M",
        "years": [2001, 2003],
    }
    result = run(spec, store=store)
    # three non-leap years: day-weighted month number, plus mean(0, 1, 2)
    assert result["mean"] == round(weighted_month(2001) + 1, 4)
    assert result["mean_of_monthly_means"] == 7.5
    assert (result["n_expected"], result["n_valid"], result["incomplete_years"]) == (
        3,
        3,
        [],
    )


def test_period_mean_annual_total(store):
    spec = {
        "kind": "nasa_period_mean",
        "place": PLACE,
        "parameter": "PRECTOTCORR",
        "years": [2001, 2004],
        "annual_total": True,
    }
    result = run(spec, store=store)
    # 2 mm on the first day of each of twelve months
    assert result["mean_annual_total"] == 24.0
    assert result["annual_total_unit"] == "mm/year"


def test_period_needs_three_complete_years(store):
    spec = {
        "kind": "nasa_period_mean",
        "place": PLACE,
        "parameter": "T2M",
        "years": [2006, 2007],
    }
    result = run(spec, store=store)
    assert (result["status"], result["reason"]) == (
        "insufficient_data",
        "too_few_periods",
    )
    assert (result["n_valid"], result["incomplete_years"]) == (1, [2007])


def test_two_periods_difference_follows_m3(store):
    spec = {
        "kind": "nasa_two_periods",
        "place": PLACE,
        "parameter": "T2M",
        "first": [2001, 2003],
        "second": [2004, 2006],
    }
    result = run(spec, store=store)
    first = weighted_month(2001) + 1
    second = (weighted_month(2004) + 3 + weighted_month(2005) + 4 + first + 4) / 3
    assert result["first"]["mean"] == round(first, 4)
    assert result["second"]["mean"] == round(second, 4)
    assert result["difference_second_minus_first"] == round(second - first, 4)
    assert result["status"] == "available"


def test_two_periods_with_a_short_period_is_insufficient(store):
    spec = {
        "kind": "nasa_two_periods",
        "place": PLACE,
        "parameter": "T2M",
        "first": [2001, 2003],
        "second": [2005, 2006],
    }
    result = run(spec, store=store)
    assert (result["status"], result["reason"]) == (
        "insufficient_data",
        "too_few_periods",
    )


# --- the whole bank


def test_main_writes_answers_and_reports_a_bad_spec(store, tmp_path):
    bank = tmp_path / "bank.csv"
    specs = [
        {"kind": "status", "status": "unsupported", "reason": "forecast_not_available"},
        [
            {"kind": "gsa_value", "place": "Richmond, VA"},
            {
                "kind": "nasa_daily",
                "place": PLACE,
                "parameters": ["T2M"],
                "start": "2001-05-01",
                "end": "2001-05-01",
            },
        ],
        {"kind": "gsa_value", "place": "Paris"},
    ]
    with open(bank, "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["bank_id", "answer_spec"])
        for number, spec in enumerate(specs, 1):
            writer.writerow([f"B{number}", json.dumps(spec)])
        writer.writerow(["B4", ""])
    out = tmp_path / "out.csv"

    code = cea.main([str(bank), "--out", str(out), "--store", str(store.path)])

    with open(out, newline="") as handle:
        rows = {r["bank_id"]: r for r in csv.DictReader(handle)}
    assert code == 1  # one spec could not be calculated
    assert json.loads(rows["B1"]["expected_answer"])["status"] == "unsupported"
    both = json.loads(rows["B2"]["expected_answer"])
    assert both[0]["unit"] == "kWh/kWp/day"
    assert both[1]["parameters"]["T2M"]["values"][0]["value"] == 5.0
    assert rows["B2"]["answer_data_version"].count(";") == 1
    assert "SpecError" in rows["B3"]["answer_error"]
    assert rows["B4"]["expected_answer"] == ""
