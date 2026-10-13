"""01A-151: calculate the expected answer of each accepted question from our own data.

An LLM writes the questions, never the answers. The reviewer gives each
accepted question an `answer_spec` (a small JSON object that says which
values to read and what to calculate). This script reads the GSA records and
the NASA POWER store and writes the result into `expected_answer`.

It does not use the code of the MCP tools. GSA values are read from the
records file itself and are cross-checked against the 01A-64 raster
extraction (`data/processed/pilot_pvout_values.csv`).

Kinds of answer_spec:
    {"kind": "status", "status": "unsupported", "reason": "..."}
    {"kind": "gsa_value", "place": "Fairfax, VA (GMU)"}
    {"kind": "gsa_scaled", "place": "...", "factor": 365.25, "unit": "kWh/kWp/year"}
    {"kind": "gsa_compare", "places": ["...", "..."]}
    {"kind": "gsa_difference", "place": "A", "minus": "B"}
    {"kind": "gsa_area_mean", "area": "Virginia bounding box"}
    {"kind": "gsa_minus_area", "places": ["..."], "area": "Virginia bounding box"}
    {"kind": "nasa_daily", "place": "...", "parameters": ["T2M"],
     "start": "2020-01-15", "end": "2020-01-15"}
    {"kind": "nasa_daily_difference", "place": "...", "date": "2021-07-20",
     "parameter": "T2M_MAX", "minus": "T2M_MIN"}
    {"kind": "nasa_window", "place": "...", "parameter": "T2M_MAX",
     "start": "2023-07-01", "end": "2023-07-31", "op": "max", "also": ["T2M"]}
    {"kind": "nasa_count", "place": "...", "parameter": "PRECTOTCORR",
     "start": "2019-06-01", "end": "2019-06-30", "above": 1.0}
    {"kind": "nasa_monthly_cycle", "place": "...", "parameter": "T2M",
     "start_year": 2011, "end_year": 2020}
    {"kind": "nasa_cycle_difference", "start_year": 2011, "end_year": 2020,
     "of": {"place": "A", "parameter": "T2M"},
     "minus": {"place": "B", "parameter": "T2M"}}
    {"kind": "nasa_period_mean", "place": "...", "parameter": "T2M",
     "years": [2011, 2020], "annual_total": false}
    {"kind": "nasa_two_periods", "place": "...", "parameter": "T2M",
     "first": [2001, 2010], "second": [2011, 2020]}

A question with several parts has a list of these objects.

The GSA comparison, the monthly cycle and the period comparison follow
metrics M1, M2 and M3 of 01A-127, with their minimum-data rules.

Usage (from the repository root):
    python scripts/evaluation/compute_expected_answers.py BANK.csv --out BANK.csv
"""

import argparse
import calendar
import collections
import csv
import datetime as dt
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.preprocessing import nasa_power_update as power  # noqa: E402

CONFIG = ROOT / "config/nasa_power_sprint3.json"
GSA_RECORDS = (
    ROOT / "data/processed/gsa_pvout_records.json",
    ROOT / "tests/fixtures/mcp/gsa_pvout_records_snapshot.json",
)
GSA_PLACES = ROOT / "data/processed/pilot_locations.csv"
GSA_EXTRACTION = ROOT / "data/processed/pilot_pvout_values.csv"
WITHIN_UNCERTAINTY = 0.05  # GSA 5 % rule (01A-127 M1)
MIN_YEARS = 3  # valid years per calendar month (M2); complete years per period (M3)
MIN_COVERAGE = 0.8  # share of valid months in a monthly cycle (M2)
DAILY_LIMIT = 31  # ADR-0003 rule 6
NON_NEGATIVE = {"ALLSKY_SFC_SW_DWN", "CLRSKY_SFC_SW_DWN", "CLOUD_AMT", "PRECTOTCORR"}


class SpecError(ValueError):
    """The answer_spec cannot be calculated as written."""


def day(text):
    return dt.datetime.strptime(text, "%Y-%m-%d").date()


class Gsa:
    """The GSA records, read from the records file without the MCP code."""

    def __init__(self, records_path=None, places_path=GSA_PLACES):
        path = records_path or next((p for p in GSA_RECORDS if p.exists()), None)
        if path is None:
            raise SpecError("no GSA records file")
        self.path = Path(path)
        records = json.loads(self.path.read_text(encoding="utf-8"))["records"]
        self.version = records[0]["dataset_version"]
        self.areas = {
            r["area_name"]: r for r in records if r["record_kind"] == "area_statistic"
        }
        by_point = {
            (r["query_lat"], r["query_lon"]): r
            for r in records
            if r["record_kind"] == "point_value"
        }
        self.points = {}
        with open(places_path, newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                key = (float(row["query_lat"]), float(row["query_lon"]))
                if key in by_point:
                    self.points[row["place"]] = by_point[key]

    def point(self, place):
        if place not in self.points:
            raise SpecError(f"place is not in the GSA records: {place}")
        record = self.points[place]
        keys = ("value", "unit", "status", "reason")
        return {"place": place, **{k: record[k] for k in keys}}

    def area(self, name):
        if name not in self.areas:
            raise SpecError(f"area is not in the GSA records: {name}")
        return self.areas[name]

    def cross_check(self, extraction=GSA_EXTRACTION):
        """Places whose record differs from the 01A-64 raster extraction."""
        differing, checked = [], 0
        with open(extraction, newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                if row["place"] not in self.points:
                    continue
                checked += 1
                value = self.points[row["place"]]["value"]
                other = float(row["pvout_annual"]) if row["pvout_annual"] else None
                same = (value is None and (other is None or other != other)) or (
                    value is not None
                    and other is not None
                    and abs(value - other) < 1e-6
                )
                if not same:
                    differing.append(row["place"])
        return checked, differing


class Store:
    """The current NASA POWER dataset version, read once."""

    def __init__(self, path):
        self.path = Path(path)
        self.pointer = power.read_pointer(self.path)
        self.series = None

    def version(self):
        return self.pointer["dataset_version"] if self.pointer else None

    def values(self, place, parameter):
        if self.pointer is None:
            raise SpecError(f"no NASA POWER store at {self.path}")
        if self.series is None:
            self.series = collections.defaultdict(dict)
            for row in power.read_current(self.path):
                key = (row["place"], row["parameter"])
                self.series[key][row["date"]] = row
        if (place, parameter) not in self.series:
            raise SpecError(f"not in the store: {place} / {parameter}")
        return self.series[(place, parameter)]

    def unit(self, place, parameter):
        return next(iter(self.values(place, parameter).values()))["unit"]

    def window(self, place, parameter, start, end):
        rows = self.values(place, parameter)
        first, last = day(start), day(end)
        if last < first:
            raise SpecError("end is before start")
        days = [first + dt.timedelta(n) for n in range((last - first).days + 1)]
        return [(d.isoformat(), rows.get(d.isoformat())) for d in days]

    def monthly(self, place, parameter, year, month):
        """(mean of the valid daily values of one month or None, any provisional)."""
        last = calendar.monthrange(year, month)[1]
        rows = self.window(
            place, parameter, f"{year}-{month:02d}-01", f"{year}-{month:02d}-{last}"
        )
        valid = [r for _, r in rows if r and r["status"] == "available"]
        if not valid:
            return None, False
        mean = statistics.fmean(r["value"] for r in valid)
        return mean, any(r["provisional"] for r in valid)


Data = collections.namedtuple("Data", "gsa store")


# ---------------------------------------------------------
# GSA
# ---------------------------------------------------------


def gsa_value(spec, data):
    return data.gsa.point(spec["place"])


def gsa_scaled(spec, data):
    point = data.gsa.point(spec["place"])
    if point["status"] != "available":
        return point
    return {
        "place": spec["place"],
        "value": point["value"] * spec["factor"],
        "unit": spec["unit"],
        "from_value": point["value"],
        "from_unit": point["unit"],
        "factor": spec["factor"],
        "status": "available",
        "note": "a conversion of the daily value, not a stored value",
    }


def gsa_compare(spec, data):
    points = [data.gsa.point(place) for place in spec["places"]]
    ranked = sorted(
        (p for p in points if p["status"] == "available"),
        key=lambda p: p["value"],
        reverse=True,
    )
    leader = ranked[0]["value"] if ranked else None
    return {
        "unit": points[0]["unit"],
        "ranking": [
            {
                "rank": rank,
                "place": p["place"],
                "value": p["value"],
                "difference_from_leader": p["value"] - leader,
                "within_uncertainty_of_leader": abs(p["value"] - leader) / leader
                < WITHIN_UNCERTAINTY,
            }
            for rank, p in enumerate(ranked, 1)
        ],
        "unavailable": [
            {"place": p["place"], "reason": p["reason"]}
            for p in points
            if p["status"] != "available"
        ],
    }


def gsa_difference(spec, data):
    """A minus B, in the order the question asks (01A-127 M1)."""
    first, second = data.gsa.point(spec["place"]), data.gsa.point(spec["minus"])
    for point in (first, second):
        if point["status"] != "available":
            return {"status": "unavailable", "reason": point["reason"], **point}
    difference = first["value"] - second["value"]
    return {
        "operands": [spec["place"], spec["minus"]],
        "values": [first["value"], second["value"]],
        "difference": difference,
        "relative_difference": difference / second["value"],
        "within_uncertainty": abs(difference) / second["value"] < WITHIN_UNCERTAINTY,
        "unit": first["unit"],
    }


def gsa_area_mean(spec, data):
    record = data.gsa.area(spec["area"])
    keys = ("value", "unit", "status", "statistic", "weighting")
    counts = ("n_expected", "n_valid", "n_missing", "coverage", "completeness")
    return {"area": spec["area"], **{k: record[k] for k in keys + counts}}


def gsa_minus_area(spec, data):
    area = data.gsa.area(spec["area"])
    rows = []
    for place in spec["places"]:
        point = data.gsa.point(place)
        if point["status"] != "available":
            rows.append({"place": place, "status": point["status"]})
            continue
        difference = point["value"] - area["value"]
        rows.append({"place": place, "value": point["value"], "difference": difference})
    return {
        "area": spec["area"],
        "area_mean": area["value"],
        "unit": area["unit"],
        "place_minus_area_mean": rows,
        "note": (
            "a point value and an area mean are different kinds of value; the "
            "5 % rule of M1 is defined for two points and is not applied here"
        ),
    }


# ---------------------------------------------------------
# NASA POWER: daily values
# ---------------------------------------------------------


def entry(date, row):
    if row is None:
        return {"date": date, "value": None, "status": "not_stored"}
    return {
        "date": date,
        "value": row["value"],
        "status": row["status"],
        "provisional": row["provisional"],
    }


def nasa_daily(spec, data):
    span = (day(spec["end"]) - day(spec["start"])).days + 1
    if span > DAILY_LIMIT:
        raise SpecError(f"{span} days is over the limit of {DAILY_LIMIT}")
    result = {"place": spec["place"], "parameters": {}}
    for name in spec["parameters"]:
        rows = data.store.window(spec["place"], name, spec["start"], spec["end"])
        result["parameters"][name] = {
            "unit": data.store.unit(spec["place"], name),
            "values": [entry(date, row) for date, row in rows],
        }
    return result


def one_day(store, place, parameter, date):
    row = store.values(place, parameter).get(date)
    if row is None or row["status"] != "available":
        raise SpecError(f"no valid value: {place} / {parameter} / {date}")
    return row["value"]


def nasa_daily_difference(spec, data):
    place, date = spec["place"], spec["date"]
    first = one_day(data.store, place, spec["parameter"], date)
    second = one_day(data.store, place, spec["minus"], date)
    return {
        "place": place,
        "date": date,
        "operands": [spec["parameter"], spec["minus"]],
        "values": [first, second],
        "difference": first - second,
        "unit": data.store.unit(place, spec["parameter"]),
    }


def valid_days(spec, store):
    rows = store.window(spec["place"], spec["parameter"], spec["start"], spec["end"])
    if len(rows) > DAILY_LIMIT:
        raise SpecError(f"{len(rows)} days is over the limit of {DAILY_LIMIT}")
    valid = [(d, r) for d, r in rows if r and r["status"] == "available"]
    if not valid:
        raise SpecError("no valid value in the window")
    return rows, valid


def nasa_window(spec, data):
    """Highest, lowest or mean of the daily values of a window of up to 31 days."""
    rows, valid = valid_days(spec, data.store)
    values = [r["value"] for _, r in valid]
    result = {
        "place": spec["place"],
        "parameter": spec["parameter"],
        "op": spec["op"],
        "unit": data.store.unit(spec["place"], spec["parameter"]),
        "n_valid": len(valid),
        "n_expected": len(rows),
    }
    if spec["op"] == "mean":
        result["value"] = statistics.fmean(values)
        return result
    best = max(values) if spec["op"] == "max" else min(values)
    dates = [d for d, r in valid if r["value"] == best]
    result.update(value=best, dates=dates)
    if spec.get("also"):
        result["on_those_dates"] = {
            name: {d: one_day(data.store, spec["place"], name, d) for d in dates}
            for name in spec["also"]
        }
    return result


def nasa_count(spec, data):
    rows, valid = valid_days(spec, data.store)
    return {
        "place": spec["place"],
        "parameter": spec["parameter"],
        "above": spec["above"],
        "unit": data.store.unit(spec["place"], spec["parameter"]),
        "count": sum(r["value"] > spec["above"] for _, r in valid),
        "n_valid": len(valid),
        "n_expected": len(rows),
    }


# ---------------------------------------------------------
# NASA POWER: monthly cycle (M2) and periods (M3)
# ---------------------------------------------------------


def counts(expected, valid):
    coverage = valid / expected if expected else 0.0
    return {
        "n_expected": expected,
        "n_valid": valid,
        "n_missing": expected - valid,
        "coverage": coverage,
        "completeness": "complete" if valid == expected else "partial",
    }


def monthly_cycle(store, place, parameter, start_year, end_year):
    years = range(start_year, end_year + 1)
    means, per_month, provisional = {}, {}, False
    for month in range(1, 13):
        valid = []
        for year in years:
            value, flag = store.monthly(place, parameter, year, month)
            if value is not None:
                valid.append(value)
                provisional = provisional or flag
        per_month[month] = len(valid)
        means[month] = statistics.fmean(valid) if valid else None
    result = {
        "place": place,
        "parameter": parameter,
        "years": [start_year, end_year],
        "valid_years_per_month": per_month,
        **counts(12 * len(years), sum(per_month.values())),
    }
    if min(per_month.values()) < MIN_YEARS:
        return {"status": "insufficient_data", "reason": "too_few_periods", **result}
    if result["coverage"] < MIN_COVERAGE:
        reason = "below_agreed_threshold"
        return {"status": "insufficient_data", "reason": reason, **result}
    high = max(means, key=means.get)
    low = min(means, key=means.get)
    result.update(
        status="available",
        unit=store.unit(place, parameter),
        monthly_means=means,
        highest_month=high,
        highest_value=means[high],
        lowest_month=low,
        lowest_value=means[low],
        seasonal_range=means[high] - means[low],
        mean_of_monthly_means=statistics.fmean(means.values()),
        provisional=provisional,
        method="mean over the years of the monthly mean of valid daily values",
    )
    if parameter in NON_NEGATIVE and means[high]:
        result["seasonal_ratio"] = means[low] / means[high]
    return result


def nasa_monthly_cycle(spec, data):
    return monthly_cycle(
        data.store,
        spec["place"],
        spec["parameter"],
        spec["start_year"],
        spec["end_year"],
    )


def nasa_cycle_difference(spec, data):
    """Month by month, one cycle minus another (two places or two parameters)."""
    cycles = [
        monthly_cycle(
            data.store,
            side["place"],
            side["parameter"],
            spec["start_year"],
            spec["end_year"],
        )
        for side in (spec["of"], spec["minus"])
    ]
    for cycle in cycles:
        if cycle["status"] != "available":
            return cycle
    first, second = (c["monthly_means"] for c in cycles)
    difference = {m: first[m] - second[m] for m in range(1, 13)}
    largest = max(difference, key=difference.get)
    return {
        "of": spec["of"],
        "minus": spec["minus"],
        "years": [spec["start_year"], spec["end_year"]],
        "unit": cycles[0]["unit"],
        "monthly_difference": difference,
        "largest_month": largest,
        "largest_difference": difference[largest],
        "of_monthly_means": first,
        "minus_monthly_means": second,
    }


def annual_mean(store, place, parameter, year):
    """Day-weighted mean of the twelve monthly means; None if a month is missing."""
    total = days = 0
    provisional = False
    for month in range(1, 13):
        value, flag = store.monthly(place, parameter, year, month)
        if value is None:
            return None, False
        length = calendar.monthrange(year, month)[1]
        total += value * length
        days += length
        provisional = provisional or flag
    return total / days, provisional


def period(store, place, parameter, start, end):
    """Complete annual means of a range of years, with the counts of M3."""
    annual, provisional = {}, False
    for year in range(start, end + 1):
        annual[year], flag = annual_mean(store, place, parameter, year)
        provisional = provisional or flag
    complete = {y: v for y, v in annual.items() if v is not None}
    result = {
        "years": [start, end],
        "incomplete_years": [y for y, v in annual.items() if v is None],
        **counts(len(annual), len(complete)),
    }
    if len(complete) < MIN_YEARS:
        result.update(status="insufficient_data", reason="too_few_periods", mean=None)
    else:
        mean = statistics.fmean(complete.values())
        result.update(status="available", mean=mean, provisional=provisional)
    return result, complete


def nasa_period_mean(spec, data):
    place, parameter = spec["place"], spec["parameter"]
    start, end = spec["years"]
    result, complete = period(data.store, place, parameter, start, end)
    result = {"place": place, "parameter": parameter, **result}
    if result["status"] != "available":
        return result
    cycle = monthly_cycle(data.store, place, parameter, start, end)
    result.update(
        unit=data.store.unit(place, parameter),
        method="mean of complete annual means (day-weighted)",
        mean_of_monthly_means=cycle.get("mean_of_monthly_means"),
        route="tool 6 gives the twelve monthly means; their mean is accepted too",
    )
    if spec.get("annual_total"):
        totals = [
            value * (366 if calendar.isleap(year) else 365)
            for year, value in complete.items()
        ]
        result["mean_annual_total"] = statistics.fmean(totals)
        result["annual_total_unit"] = result["unit"].replace("/day", "/year")
    return result


def nasa_two_periods(spec, data):
    place, parameter = spec["place"], spec["parameter"]
    result = {"place": place, "parameter": parameter}
    years = {}
    for label in ("first", "second"):
        result[label], complete = period(data.store, place, parameter, *spec[label])
        if result[label]["status"] != "available":
            return {
                "status": "insufficient_data",
                "reason": "too_few_periods",
                **result,
            }
        years.update(complete)
    first, second = result["first"]["mean"], result["second"]["mean"]
    spread = statistics.stdev(years.values())
    result.update(
        status="available",
        unit=data.store.unit(place, parameter),
        difference_second_minus_first=second - first,
        relative_difference=(second - first) / first,
        year_to_year_sd=spread,
        difference_in_sd_units=abs(second - first) / spread if spread else None,
        provisional=result["first"]["provisional"] or result["second"]["provisional"],
        method="mean of complete annual means; a difference, not a fitted trend",
    )
    return result


def status_only(spec, data):
    return {"status": spec["status"], "reason": spec.get("reason")}


KINDS = {
    "status": status_only,
    "gsa_value": gsa_value,
    "gsa_scaled": gsa_scaled,
    "gsa_compare": gsa_compare,
    "gsa_difference": gsa_difference,
    "gsa_area_mean": gsa_area_mean,
    "gsa_minus_area": gsa_minus_area,
    "nasa_daily": nasa_daily,
    "nasa_daily_difference": nasa_daily_difference,
    "nasa_window": nasa_window,
    "nasa_count": nasa_count,
    "nasa_monthly_cycle": nasa_monthly_cycle,
    "nasa_cycle_difference": nasa_cycle_difference,
    "nasa_period_mean": nasa_period_mean,
    "nasa_two_periods": nasa_two_periods,
}


def rounded(value):
    if isinstance(value, float):
        return round(value, 4)
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    if isinstance(value, list):
        return [rounded(v) for v in value]
    return value


def answer(spec, data):
    """The expected answer of one answer_spec (an object or a list of objects)."""
    parts = spec if isinstance(spec, list) else [spec]
    answers = [KINDS[part["kind"]](part, data) for part in parts]
    return rounded(answers if isinstance(spec, list) else answers[0])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bank", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--store", type=Path)
    parser.add_argument("--gsa-records", type=Path)
    args = parser.parse_args(argv)

    store_path = args.store or ROOT / json.loads(CONFIG.read_text())["store"]
    data = Data(Gsa(args.gsa_records), Store(store_path))
    checked, differing = data.gsa.cross_check()

    with open(args.bank, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        fields = list(reader.fieldnames)
        rows = list(reader)
    for name in ("expected_answer", "answer_data_version", "answer_error"):
        if name not in fields:
            fields.append(name)

    done = failed = skipped = 0
    for row in rows:
        row.update(expected_answer="", answer_data_version="", answer_error="")
        if not row.get("answer_spec", "").strip():
            skipped += 1
            continue
        try:
            spec = json.loads(row["answer_spec"])
            result = answer(spec, data)
        except (SpecError, KeyError, ValueError) as exc:
            row["answer_error"] = f"{type(exc).__name__}: {exc}"
            failed += 1
            continue
        parts = spec if isinstance(spec, list) else [spec]
        kinds = {part["kind"].split("_")[0] for part in parts}
        versions = [data.gsa.version] if "gsa" in kinds else []
        versions += [data.store.version()] if "nasa" in kinds else []
        row["expected_answer"] = json.dumps(result, sort_keys=True)
        row["answer_data_version"] = "; ".join(versions)
        done += 1

    with open(args.out, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"GSA version: {data.gsa.version} ({data.gsa.path.name})")
    agree = checked - len(differing)
    print(f"GSA cross-check with the 01A-64 extraction: {agree} of {checked} agree")
    for place in differing:
        print("GSA DIFFERS:", place)
    print(f"NASA POWER version: {data.store.version()} ({store_path})")
    print(f"calculated: {done}; failed: {failed}; without answer_spec: {skipped}")
    for row in rows:
        if row["answer_error"]:
            print("FAILED:", next(iter(row.values())), row["answer_error"])
    return 1 if failed or differing else 0


if __name__ == "__main__":
    sys.exit(main())
