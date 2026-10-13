"""01A-151: calculate the expected answer of each accepted question from our own data.

An LLM writes the questions, never the answers. The reviewer gives each
accepted question an `answer_spec` (a small JSON object that says which
values to read and what to calculate). This script reads the GSA records and
the NASA POWER store and writes the result into `expected_answer`.

Kinds of answer_spec:
    {"kind": "status", "status": "unsupported", "reason": "..."}
    {"kind": "gsa_value", "place": "Fairfax, VA (GMU)"}
    {"kind": "gsa_scaled", "place": "...", "factor": 365.25, "unit": "kWh/kWp/year"}
    {"kind": "gsa_compare", "places": ["...", "..."]}
    {"kind": "gsa_area_mean", "area": "Virginia"}
    {"kind": "nasa_daily", "place": "...", "parameters": ["T2M"],
     "start": "2020-01-15", "end": "2020-01-15"}
    {"kind": "nasa_extreme", "place": "...", "parameter": "T2M_MAX",
     "start": "2023-07-01", "end": "2023-07-31", "op": "max"}
    {"kind": "nasa_count", "place": "...", "parameter": "PRECTOTCORR",
     "start": "2019-06-01", "end": "2019-06-30", "above": 1.0}
    {"kind": "nasa_monthly_cycle", "place": "...", "parameter": "T2M",
     "start_year": 2011, "end_year": 2020}
    {"kind": "nasa_period_mean", "place": "...", "parameter": "T2M",
     "years": [2011, 2020]}
    {"kind": "nasa_two_periods", "place": "...", "parameter": "T2M",
     "first": [2001, 2010], "second": [2011, 2020]}

A question with several parts has a list of these objects.

The monthly cycle and the two-period comparison follow metrics M2 and M3 of
01A-127. The GSA comparison follows M1 (5 % rule).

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

from src.mcp import gsa_pilot_data  # noqa: E402
from src.preprocessing import nasa_power_update as power  # noqa: E402

CONFIG = ROOT / "config/nasa_power_sprint3.json"
WITHIN_UNCERTAINTY = 0.05  # GSA 5 % rule (01A-127 M1)
MIN_YEARS = 3  # every calendar month needs this many valid years (01A-127 M2)
DAILY_LIMIT = 31  # ADR-0003 rule 6


class SpecError(ValueError):
    """The answer_spec cannot be calculated as written."""


def day(text):
    return dt.datetime.strptime(text, "%Y-%m-%d").date()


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

    def window(self, place, parameter, start, end):
        rows = self.values(place, parameter)
        first, last = day(start), day(end)
        if last < first:
            raise SpecError("end is before start")
        days = [first + dt.timedelta(n) for n in range((last - first).days + 1)]
        return [(d.isoformat(), rows.get(d.isoformat())) for d in days]

    def monthly(self, place, parameter, year, month):
        """Mean of the valid daily values of one month, or None."""
        last = calendar.monthrange(year, month)[1]
        rows = self.window(
            place, parameter, f"{year}-{month:02d}-01", f"{year}-{month:02d}-{last}"
        )
        valid = [r["value"] for _, r in rows if r and r["status"] == "available"]
        return statistics.fmean(valid) if valid else None


def gsa_point(place):
    record = gsa_pilot_data.get_pilot_pvout_record(place)
    return {
        "place": place,
        "value": record["value"],
        "unit": record["unit"],
        "status": record["status"],
        "reason": record["reason"],
    }


def gsa_value(spec, store):
    return gsa_point(spec["place"])


def gsa_scaled(spec, store):
    point = gsa_point(spec["place"])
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


def gsa_compare(spec, store):
    points = [gsa_point(place) for place in spec["places"]]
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


def gsa_area_mean(spec, store):
    record = gsa_pilot_data.get_area_statistic_record(spec["area"])
    keys = ("value", "unit", "status", "statistic", "weighting")
    counts = ("n_expected", "n_valid", "n_missing", "coverage", "completeness")
    return {"area": spec["area"], **{k: record[k] for k in keys + counts}}


def entry(date, row):
    if row is None:
        return {"date": date, "value": None, "status": "not_stored"}
    return {
        "date": date,
        "value": row["value"],
        "status": row["status"],
        "provisional": row["provisional"],
    }


def nasa_daily(spec, store):
    span = (day(spec["end"]) - day(spec["start"])).days + 1
    if span > DAILY_LIMIT:
        raise SpecError(f"{span} days is over the limit of {DAILY_LIMIT}")
    result = {"place": spec["place"], "parameters": {}}
    for name in spec["parameters"]:
        rows = store.window(spec["place"], name, spec["start"], spec["end"])
        unit = next((r["unit"] for _, r in rows if r), None)
        result["parameters"][name] = {
            "unit": unit,
            "values": [entry(date, row) for date, row in rows],
        }
    return result


def valid_days(spec, store):
    rows = store.window(spec["place"], spec["parameter"], spec["start"], spec["end"])
    valid = [(d, r) for d, r in rows if r and r["status"] == "available"]
    if not valid:
        raise SpecError("no valid value in the window")
    return rows, valid


def nasa_extreme(spec, store):
    rows, valid = valid_days(spec, store)
    pick = max if spec["op"] == "max" else min
    best = pick(r["value"] for _, r in valid)
    return {
        "place": spec["place"],
        "parameter": spec["parameter"],
        "op": spec["op"],
        "value": best,
        "unit": valid[0][1]["unit"],
        "dates": [d for d, r in valid if r["value"] == best],
        "n_valid": len(valid),
        "n_expected": len(rows),
    }


def nasa_count(spec, store):
    rows, valid = valid_days(spec, store)
    return {
        "place": spec["place"],
        "parameter": spec["parameter"],
        "above": spec["above"],
        "unit": valid[0][1]["unit"],
        "count": sum(r["value"] > spec["above"] for _, r in valid),
        "n_valid": len(valid),
        "n_expected": len(rows),
    }


def nasa_monthly_cycle(spec, store):
    years = range(spec["start_year"], spec["end_year"] + 1)
    means, counts = {}, {}
    for month in range(1, 13):
        monthly = [
            store.monthly(spec["place"], spec["parameter"], y, month) for y in years
        ]
        valid = [m for m in monthly if m is not None]
        counts[month] = len(valid)
        means[month] = statistics.fmean(valid) if valid else None
    if min(counts.values()) < MIN_YEARS:
        return {
            "status": "insufficient_data",
            "reason": "too_few_periods",
            "valid_years_per_month": counts,
        }
    high = max(means, key=means.get)
    low = min(means, key=means.get)
    unit = next(iter(store.values(spec["place"], spec["parameter"]).values()))["unit"]
    return {
        "place": spec["place"],
        "parameter": spec["parameter"],
        "years": [spec["start_year"], spec["end_year"]],
        "unit": unit,
        "monthly_means": means,
        "highest_month": high,
        "highest_value": means[high],
        "lowest_month": low,
        "lowest_value": means[low],
        "seasonal_range": means[high] - means[low],
        "valid_years_per_month": counts,
        "method": "mean over the years of the monthly mean of valid daily values",
    }


def annual_mean(store, place, parameter, year):
    """Day-weighted mean of the twelve monthly means; None if a month is missing."""
    total = days = 0
    for month in range(1, 13):
        value = store.monthly(place, parameter, year, month)
        if value is None:
            return None
        length = calendar.monthrange(year, month)[1]
        total += value * length
        days += length
    return total / days


def period_mean(store, place, parameter, start, end):
    """Mean of the complete annual means of a range of years, with its counts."""
    annual = {y: annual_mean(store, place, parameter, y) for y in range(start, end + 1)}
    complete = [v for v in annual.values() if v is not None]
    return {
        "years": [start, end],
        "mean": statistics.fmean(complete) if complete else None,
        "complete_years": len(complete),
        "incomplete_years": [y for y, v in annual.items() if v is None],
    }


def nasa_period_mean(spec, store):
    period = period_mean(store, spec["place"], spec["parameter"], *spec["years"])
    if period["mean"] is None:
        return {"status": "insufficient_data", "reason": "too_few_periods", **period}
    unit = next(iter(store.values(spec["place"], spec["parameter"]).values()))["unit"]
    return {
        "place": spec["place"],
        "parameter": spec["parameter"],
        "unit": unit,
        **period,
        "method": "mean of complete annual means",
    }


def nasa_two_periods(spec, store):
    result = {"place": spec["place"], "parameter": spec["parameter"]}
    period_means = []
    for label in ("first", "second"):
        period = period_mean(store, spec["place"], spec["parameter"], *spec[label])
        result[label] = period
        if period["mean"] is None:
            return {
                "status": "insufficient_data",
                "reason": "too_few_periods",
                **result,
            }
        period_means.append(period["mean"])
    unit = next(iter(store.values(spec["place"], spec["parameter"]).values()))["unit"]
    result.update(
        unit=unit,
        difference_second_minus_first=period_means[1] - period_means[0],
        method="mean of complete annual means; a difference, not a fitted trend",
    )
    return result


def status_only(spec, store):
    return {"status": spec["status"], "reason": spec.get("reason")}


KINDS = {
    "status": status_only,
    "gsa_value": gsa_value,
    "gsa_scaled": gsa_scaled,
    "gsa_compare": gsa_compare,
    "gsa_area_mean": gsa_area_mean,
    "nasa_daily": nasa_daily,
    "nasa_extreme": nasa_extreme,
    "nasa_count": nasa_count,
    "nasa_monthly_cycle": nasa_monthly_cycle,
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bank", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--store", type=Path)
    args = parser.parse_args(argv)

    store_path = args.store or ROOT / json.loads(CONFIG.read_text())["store"]
    store = Store(store_path)
    gsa_version = gsa_pilot_data.load_records()[0]["dataset_version"]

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
            parts = spec if isinstance(spec, list) else [spec]
            answers = [KINDS[part["kind"]](part, store) for part in parts]
            answer = answers if isinstance(spec, list) else answers[0]
        except (
            SpecError,
            KeyError,
            ValueError,
            gsa_pilot_data.PilotLocationError,
        ) as exc:
            row["answer_error"] = f"{type(exc).__name__}: {exc}"
            failed += 1
            continue
        kinds = {part["kind"].split("_")[0] for part in parts}
        versions = [gsa_version] if "gsa" in kinds else []
        versions += [store.version()] if "nasa" in kinds else []
        row["expected_answer"] = json.dumps(rounded(answer), sort_keys=True)
        row["answer_data_version"] = "; ".join(versions)
        done += 1

    with open(args.out, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"GSA version: {gsa_version}")
    print(f"NASA POWER version: {store.version()} ({store_path})")
    print(f"calculated: {done}; failed: {failed}; without answer_spec: {skipped}")
    for row in rows:
        if row["answer_error"]:
            print("FAILED:", next(iter(row.values())), row["answer_error"])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
