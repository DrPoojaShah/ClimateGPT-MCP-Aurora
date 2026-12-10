"""Evidence-aware NASA POWER analysis for task 01A-128 (metrics M2 and M3 of 01A-127).

Two calculations on the published daily store, for one place and one parameter:

* seasonal cycle: the mean annual cycle over whole calendar years (M2);
* period comparison: the difference between the means of two periods (M3).

Every number returned is carried by an ADR-0002 record with ``data_basis =
derived`` so that a calculated value can never be mistaken for a stored one.
Rules, thresholds and the explanation wording follow
``docs/analysis/01A-127_analytical_metrics.md``; the record shape follows
``docs/mcp/01A-128-evidence-aware-analysis.md``.
"""

from __future__ import annotations

import calendar
import csv
import math
import statistics
from datetime import date
from pathlib import Path

from src.mcp.nasa_power_data import (
    EARLIEST_DATE,
    PARAMETER_CODES,
    NasaPowerDataError,
    NasaPowerRequestError,
    NasaPowerTemporalError,
    _parse_date,
    _typed_row,
    list_places,
    load_pointer,
    resolve_store,
    store_rows,
)
from src.preprocessing.nasa_power_update import to_output_record
from src.schema.output_record import FIELDS, SCHEMA_VERSION, validate_record

# Proposed D2 thresholds (ADR-0002 follow-up), recorded once here and in 01A-127.
MIN_MONTH_VALID_FRACTION = 0.9  # a calendar month needs 90 % of its days
MIN_YEARS_PER_MONTH = 3  # M2: every calendar month needs 3 valid years
MIN_COVERAGE = 0.8  # M2: valid days over all days in the window
MIN_YEARS_PER_PERIOD = 3  # M3: complete years in each period
MAX_YEARS = 30  # longest window or period accepted by either tool

# Parameters on a ratio scale: a ratio or a percentage change is meaningful.
# Temperatures in degC have an arbitrary zero and get neither.
NON_NEGATIVE_PARAMETERS = frozenset(
    {
        "solar_irradiance_all_sky",
        "solar_irradiance_clear_sky",
        "cloud_amount",
        "precipitation",
    }
)

SOURCE_DETAILS_TOOL = "list_available_solar_and_weather_data_sources_and_locations"

_LIMITATIONS_COMMON = [
    "NASA POWER values are dated grid-cell estimates on a 1-degree solar grid, "
    "not site measurements; the result inherits that limitation.",
    "Calculated from stored daily values only; days that are unavailable in the "
    "source are excluded, never replaced by zero or a substitute.",
    "NASA POWER irradiance is not Global Solar Atlas photovoltaic power "
    "potential and is not numerically interchangeable with it.",
]


# ---------------------------------------------------------------- store access


def _check_parameter(parameter: str) -> str:
    if parameter not in PARAMETER_CODES:
        raise NasaPowerRequestError(f"Unsupported NASA POWER parameter: {parameter}.")
    return PARAMETER_CODES[parameter]


def _check_years(start_year: int, end_year: int, label: str) -> None:
    for value in (start_year, end_year):
        if isinstance(value, bool) or not isinstance(value, int):
            raise NasaPowerRequestError(f"{label} years must be integers.")
    if end_year < start_year:
        raise NasaPowerRequestError(f"{label}: end year must not precede start year.")
    if end_year - start_year + 1 > MAX_YEARS:
        raise NasaPowerRequestError(f"{label}: at most {MAX_YEARS} years per request.")


def _check_availability(
    pointer: dict, code: str, start_year: int, end_year: int, label: str
) -> None:
    latest_by_code = pointer["latest_validated_date"]
    if not isinstance(latest_by_code, dict) or code not in latest_by_code:
        raise NasaPowerDataError(
            "The published NASA POWER availability metadata is incomplete."
        )
    latest = _parse_date(latest_by_code[code], f"latest_validated_date for {code}")
    first = date(start_year, 1, 1)
    last = date(end_year, 12, 31)
    if first < EARLIEST_DATE or last > latest:
        raise NasaPowerTemporalError(
            f"{label} must lie within whole calendar years available for this "
            f"parameter: {EARLIEST_DATE.isoformat()} through {latest.isoformat()}."
        )


def load_daily_series(
    place: str,
    parameter: str,
    start_year: int,
    end_year: int,
    store: Path | None = None,
) -> dict:
    """Read every stored day of one parameter at one place for whole years.

    Internal reader for the analysis tools; it is not exposed as a tool and
    has no 31-day cap. Returns the typed values by date, the provisional
    flags, and one source record used as the provenance template.
    """
    store = store or resolve_store()
    pointer = load_pointer(store)
    code = _check_parameter(parameter)
    _check_years(start_year, end_year, "period")
    _check_availability(pointer, code, start_year, end_year, "period")

    first, last = f"{start_year}-01-01", f"{end_year}-12-31"
    data_path = store / pointer["data_path"]
    values: dict[date, float | None] = {}
    provisional: dict[date, bool] = {}
    template = None
    latest_retrieved = None

    try:
        for row in store_rows(
            data_path, pointer["dataset_version"], place, {code}, first, last
        ):
            typed = _typed_row(row)
            day = date.fromisoformat(typed["date"])
            if day in values:
                # One record per day: a duplicate must not overwrite silently.
                raise NasaPowerDataError(
                    "The published NASA POWER store is incomplete for the request."
                )
            values[day] = typed["value"] if typed["status"] == "available" else None
            provisional[day] = typed["provisional"]
            if template is None:
                template = to_output_record(typed, pointer["dataset_version"])
            retrieved = typed.get("retrieved_at")
            if retrieved and (latest_retrieved is None or retrieved > latest_retrieved):
                latest_retrieved = retrieved
    except NasaPowerDataError:
        raise
    except (OSError, csv.Error, KeyError, TypeError, ValueError) as exc:
        raise NasaPowerDataError(
            "The published NASA POWER data file could not be read."
        ) from exc

    if template is None:
        if place not in list_places(store):
            raise NasaPowerRequestError(
                "Place is not in the published NASA POWER store."
            )
        raise NasaPowerDataError(
            "The published NASA POWER store is missing the requested records."
        )

    expected_days = (date(end_year, 12, 31) - date(start_year, 1, 1)).days + 1
    if len(values) != expected_days:
        raise NasaPowerDataError(
            "The published NASA POWER store is incomplete for the request."
        )

    template["retrieved_at"] = latest_retrieved or template["retrieved_at"]
    return {
        "dataset_version": pointer["dataset_version"],
        "code": code,
        "values": values,
        "provisional": provisional,
        "template": template,
    }


# ---------------------------------------------------------------- calculations


def monthly_means(values: dict[date, float | None]) -> dict[tuple[int, int], dict]:
    """Per (year, month): the mean of valid days, with counts and validity."""
    buckets: dict[tuple[int, int], list[float | None]] = {}
    for day, value in values.items():
        buckets.setdefault((day.year, day.month), []).append(value)
    out = {}
    for (year, month), items in sorted(buckets.items()):
        n_expected = calendar.monthrange(year, month)[1]
        valid = [v for v in items if v is not None]
        valid_enough = len(items) == n_expected and len(valid) >= math.ceil(
            MIN_MONTH_VALID_FRACTION * n_expected
        )
        out[(year, month)] = {
            "mean": statistics.fmean(valid) if valid_enough else None,
            "n_expected": n_expected,
            "n_valid": len(valid),
            "days": n_expected,
        }
    return out


def annual_mean(months: dict[tuple[int, int], dict], year: int) -> float | None:
    """Calendar-day-weighted mean of the 12 monthly means; None if any is missing."""
    parts = []
    for month in range(1, 13):
        entry = months.get((year, month))
        if entry is None or entry["mean"] is None:
            return None
        parts.append((entry["days"], entry["mean"]))
    total_days = sum(days for days, _ in parts)
    return sum(days * mean for days, mean in parts) / total_days


def _completeness(n_valid: int, n_expected: int) -> str:
    if n_valid == 0:
        return "unavailable"
    return "complete" if n_valid == n_expected else "partial"


def _derived_record(
    template: dict,
    record_id: str,
    variable_name: str,
    statistic: str,
    aggregation_method: str,
    weighting: str,
    period_start: str,
    period_end: str,
    period_description: str,
    n_expected: int,
    n_valid: int,
    provisional: bool,
    temporal_resolution: str,
    month: int | None = None,
    value: float | None = None,
    status: str = "available",
    reason: str | None = None,
) -> dict:
    record = {name: None for name in FIELDS}
    for field in (
        "source_id",
        "source_version",
        "source_product",
        "dataset_version",
        "retrieved_at",
        "layer",
        "unit",
        "source_unit",
        "geometry_type",
        "query_lat",
        "query_lon",
        "resolution_arcsec",
        "time_standard",
    ):
        record[field] = template[field]
    record.update(
        schema_version=SCHEMA_VERSION,
        record_id=record_id,
        record_kind="derived_statistic",
        variable_name=variable_name,
        value=value if status == "available" else None,
        status=status,
        reason=reason if status != "available" else None,
        data_basis="derived",
        temporal_interpretation=(
            "recent_provisional" if provisional else "historical_dated"
        ),
        temporal_resolution=temporal_resolution,
        period_start=period_start,
        period_end=period_end,
        period_description=period_description,
        month=month,
        provisional=provisional,
        statistic=statistic,
        aggregation_method=aggregation_method,
        weighting=weighting,
        n_expected=n_expected,
        n_valid=n_valid,
        n_missing=n_expected - n_valid,
        coverage=round(n_valid / n_expected, 6) if n_expected else 0.0,
        completeness=_completeness(n_valid, n_expected),
    )
    return record


def _slug(place: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in place).strip("-").lower()


def _validated(records: list[dict]) -> list[dict]:
    for record in records:
        problems = validate_record(record)
        if problems:
            raise NasaPowerDataError(
                "A derived record failed output validation: " + "; ".join(problems)
            )
    return records


def _source_sentence(template: dict, place: str) -> str:
    return (
        f"NASA POWER ({template['source_product']}, API {template['source_version']}, "
        f"dataset {template['dataset_version']}): {template['layer']} in "
        f"{template['unit']} at {place}, grid-cell values (not site measurements)."
    )


# ---------------------------------------------------------------- M2 seasonal cycle


def seasonal_cycle(
    place: str,
    parameter: str,
    start_year: int,
    end_year: int,
    store: Path | None = None,
) -> dict:
    """Mean annual cycle over whole calendar years (metric M2 of 01A-127)."""
    series = load_daily_series(place, parameter, start_year, end_year, store)
    template, values = series["template"], series["values"]
    months = monthly_means(values)
    years = list(range(start_year, end_year + 1))
    provisional = any(series["provisional"].values())
    period_start, period_end = f"{start_year}-01-01", f"{end_year}-12-31"
    period_description = f"calendar months of {start_year}-{end_year}"
    slug = _slug(place)
    code = series["code"]

    # counts per calendar month and overall
    per_month = {}
    for k in range(1, 13):
        entries = [months[(y, k)] for y in years if (y, k) in months]
        valid_years = [e["mean"] for e in entries if e["mean"] is not None]
        per_month[k] = {
            "n_expected": sum(e["n_expected"] for e in entries),
            "n_valid": sum(e["n_valid"] for e in entries),
            "means": valid_years,
        }
    n_expected_all = sum(m["n_expected"] for m in per_month.values())
    n_valid_all = sum(m["n_valid"] for m in per_month.values())
    coverage = n_valid_all / n_expected_all if n_expected_all else 0.0
    short_months = [
        k for k, m in per_month.items() if len(m["means"]) < MIN_YEARS_PER_MONTH
    ]

    status, reason = "available", None
    if short_months:
        status, reason = "insufficient_data", "too_few_periods"
    elif coverage < MIN_COVERAGE:
        status, reason = "insufficient_data", "below_agreed_threshold"

    # A period-wide mean is useful for questions that ask for the mean daily
    # value over these years rather than the month-by-month seasonal cycle.
    # Match the benchmark / M3 convention: first calculate a calendar-day-
    # weighted mean for each complete year, then average the complete years.
    annual_means = {year: annual_mean(months, year) for year in years}
    complete_annual_means = [
        value for value in annual_means.values() if value is not None
    ]
    mean_daily_over_period = (
        statistics.fmean(complete_annual_means)
        if (
            status == "available" and len(complete_annual_means) >= MIN_YEARS_PER_PERIOD
        )
        else None
    )
    mean_daily_over_period_method = (
        "mean of complete annual means; each annual mean is "
        "calendar-day-weighted from the 12 monthly means"
    )

    climatology = {
        k: (statistics.fmean(m["means"]) if m["means"] else None)
        for k, m in per_month.items()
    }
    month_method = (
        "mean over the years of the monthly mean of valid daily values; "
        f"a month counts only with at least {int(MIN_MONTH_VALID_FRACTION * 100)} % "
        "of its days available"
    )
    records = []
    for k in range(1, 13):
        m = per_month[k]
        month_status, month_reason = status, reason
        if status == "available" and climatology[k] is None:
            month_status, month_reason = "insufficient_data", "too_few_periods"
        records.append(
            _derived_record(
                template,
                record_id=f"power:{code}:{slug}:{start_year}-{end_year}:month-{k:02d}",
                variable_name=(
                    f"{template['layer']} monthly mean, {calendar.month_name[k]} "
                    f"{start_year}-{end_year} ({place})"
                ),
                statistic="mean",
                aggregation_method=month_method,
                weighting="unweighted",
                period_start=period_start,
                period_end=period_end,
                period_description=period_description,
                n_expected=m["n_expected"],
                n_valid=m["n_valid"],
                provisional=provisional,
                temporal_resolution="monthly",
                month=k,
                value=climatology[k],
                status=month_status,
                reason=month_reason,
            )
        )

    max_month = min_month = None
    seasonal_range = ratio = None
    if status == "available":
        max_month = max(climatology, key=climatology.get)
        min_month = min(climatology, key=climatology.get)
        seasonal_range = climatology[max_month] - climatology[min_month]
        if parameter in NON_NEGATIVE_PARAMETERS and climatology[max_month] > 0:
            ratio = climatology[min_month] / climatology[max_month]

    records.append(
        _derived_record(
            template,
            record_id=f"power:{code}:{slug}:{start_year}-{end_year}:seasonal-range",
            variable_name=(
                f"{template['layer']} seasonal range of monthly means, "
                f"{start_year}-{end_year} ({place})"
            ),
            statistic="range",
            aggregation_method=(
                "range = highest minus lowest of the 12 monthly climatological means; "
                + month_method
            ),
            weighting="unweighted",
            period_start=period_start,
            period_end=period_end,
            period_description=period_description,
            n_expected=n_expected_all,
            n_valid=n_valid_all,
            provisional=provisional,
            temporal_resolution="monthly",
            value=seasonal_range,
            status=status,
            reason=reason,
        )
    )
    _validated(records)

    unit = template["unit"]
    if status == "available":
        ratio_text = (
            f"The lowest month is {ratio:.2f} of the highest."
            if ratio is not None
            else "No ratio is reported for a temperature, whose zero is arbitrary."
        )
        explanation = (
            f"{_source_sentence(template, place)} Mean annual cycle over "
            f"{start_year}-{end_year} from {n_valid_all} of {n_expected_all} stored "
            f"days (coverage {coverage:.3f}). Highest month "
            f"{calendar.month_name[max_month]} ({climatology[max_month]:.3f} {unit}), "
            f"lowest month {calendar.month_name[min_month]} "
            f"({climatology[min_month]:.3f} {unit}), range {seasonal_range:.3f} {unit}. "
            f"{ratio_text} These are typical values for the stated years, "
            "not observations of any single year."
        )
    elif reason == "too_few_periods":
        names = ", ".join(calendar.month_name[k] for k in short_months)
        explanation = (
            f"{_source_sentence(template, place)} The seasonal cycle for "
            f"{start_year}-{end_year} cannot be reported: {names} "
            f"{'has' if len(short_months) == 1 else 'have'} fewer than "
            f"{MIN_YEARS_PER_MONTH} valid years. Counts are returned; no value is estimated."
        )
    else:
        explanation = (
            f"{_source_sentence(template, place)} The seasonal cycle for "
            f"{start_year}-{end_year} cannot be reported: only {n_valid_all} of "
            f"{n_expected_all} days are available (coverage {coverage:.3f}, below the "
            f"agreed {MIN_COVERAGE} threshold). No value is estimated."
        )
    if provisional:
        explanation += (
            " Some input days are provisional and may be revised by the provider."
        )

    return {
        "records": records,
        "place": place,
        "parameter": parameter,
        "years": [start_year, end_year],
        "status": status,
        "reason": reason,
        "max_month": max_month,
        "min_month": min_month,
        "seasonal_range": seasonal_range,
        "ratio_min_over_max": ratio,
        "mean_daily_over_period": mean_daily_over_period,
        "mean_daily_over_period_n_years": len(complete_annual_means),
        "mean_daily_over_period_method": mean_daily_over_period_method,
        "monthly_means": {str(k): climatology[k] for k in range(1, 13)},
        "failing_months": [calendar.month_name[k] for k in short_months],
        "thresholds": {
            "min_month_valid_fraction": MIN_MONTH_VALID_FRACTION,
            "min_years_per_month": MIN_YEARS_PER_MONTH,
            "min_coverage": MIN_COVERAGE,
        },
        "explanation": explanation,
        "limitations": [
            "The range and ratio describe the mean annual cycle over the stated "
            "years, not any single year.",
            *_LIMITATIONS_COMMON,
        ],
        "source_details_tool": SOURCE_DETAILS_TOOL,
    }


# ---------------------------------------------------------------- M3 period comparison


def period_comparison(
    place: str,
    parameter: str,
    period_1: tuple[int, int],
    period_2: tuple[int, int],
    store: Path | None = None,
) -> dict:
    """Period 2 minus period 1 from calendar-day-weighted annual means (metric M3)."""
    a1, a2 = period_1
    b1, b2 = period_2
    _check_years(a1, a2, "period_1")
    _check_years(b1, b2, "period_2")
    if not a2 < b1:
        raise NasaPowerRequestError(
            "period_1 must end before period_2 starts; periods must not overlap."
        )

    series = load_daily_series(place, parameter, a1, b2, store)
    template, values = series["template"], series["values"]
    months = monthly_means(values)
    slug = _slug(place)
    code = series["code"]
    unit = template["unit"]

    def period_block(y1, y2, label):
        annual = {y: annual_mean(months, y) for y in range(y1, y2 + 1)}
        complete = [v for v in annual.values() if v is not None]
        provisional = any(
            series["provisional"][d] for d in values if y1 <= d.year <= y2
        )
        n_expected = len(annual)
        n_valid = len(complete)
        status, reason = "available", None
        if n_valid < MIN_YEARS_PER_PERIOD:
            status, reason = "insufficient_data", "too_few_periods"
        mean = statistics.fmean(complete) if status == "available" else None
        record = _derived_record(
            template,
            record_id=f"power:{code}:{slug}:{y1}-{y2}:mean",
            variable_name=f"{template['layer']} {label} mean, {y1}-{y2} ({place})",
            statistic="mean",
            aggregation_method=(
                "annual mean = calendar-day-weighted mean of the 12 monthly means of "
                "valid daily values (a year with any invalid month is excluded); "
                "period mean = mean of complete years"
            ),
            weighting="day_weighted_calendar",
            period_start=f"{y1}-01-01",
            period_end=f"{y2}-12-31",
            period_description=f"mean of complete calendar years {y1}-{y2}",
            n_expected=n_expected,
            n_valid=n_valid,
            provisional=provisional,
            temporal_resolution="daily",
            value=mean,
            status=status,
            reason=reason,
        )
        return {
            "record": record,
            "annual": annual,
            "complete": complete,
            "mean": mean,
            "provisional": provisional,
        }

    p1 = period_block(a1, a2, "period 1")
    p2 = period_block(b1, b2, "period 2")

    comparison = {name: None for name in FIELDS}
    for field in (
        "source_id",
        "source_version",
        "source_product",
        "dataset_version",
        "retrieved_at",
        "layer",
        "unit",
        "source_unit",
        "geometry_type",
        "query_lat",
        "query_lon",
        "resolution_arcsec",
        "time_standard",
    ):
        comparison[field] = template[field]
    provisional = p1["provisional"] or p2["provisional"]
    comparison.update(
        schema_version=SCHEMA_VERSION,
        record_id=(
            f"comparison:{p2['record']['record_id']}:minus:{p1['record']['record_id']}"
        ),
        record_kind="comparison",
        variable_name=(
            f"{template['layer']} period mean difference, {b1}-{b2} minus {a1}-{a2} "
            f"({place})"
        ),
        data_basis="derived",
        temporal_interpretation=(
            "recent_provisional" if provisional else "historical_dated"
        ),
        temporal_resolution="daily",
        period_start=f"{a1}-01-01",
        period_end=f"{b2}-12-31",
        period_description=f"period 2 ({b1}-{b2}) minus period 1 ({a1}-{a2})",
        provisional=provisional,
        statistic="difference",
        aggregation_method=None,
        operands=[p1["record"]["record_id"], p2["record"]["record_id"]],
        within_uncertainty=None,
    )

    relative = sd = sd_units = None
    if p1["mean"] is not None and p2["mean"] is not None:
        difference = p2["mean"] - p1["mean"]
        if not math.isfinite(difference):
            raise NasaPowerDataError("The period comparison result is not finite.")
        all_years = p1["complete"] + p2["complete"]
        sd = statistics.stdev(all_years) if len(all_years) > 1 else None
        if sd:
            sd_units = abs(difference) / sd
        if parameter in NON_NEGATIVE_PARAMETERS and p1["mean"] != 0:
            relative = difference / p1["mean"]
        comparison.update(status="available", value=difference)
        relative_text = (
            f" ({100 * relative:+.1f} %)"
            if relative is not None
            else " (no percentage: temperature in degC has an arbitrary zero)"
        )
        spread_text = (
            f" Year-to-year spread (sample standard deviation over all {len(all_years)} "
            f"complete years of both periods, which includes any shift between them) "
            f"{sd:.4f} {unit}; the difference is {sd_units:.2f} of that spread."
            if sd
            else ""
        )
        explanation = (
            f"{_source_sentence(template, place)} Period 2 ({b1}-{b2}) minus period 1 "
            f"({a1}-{a2}) = {p2['mean']:.4f} minus {p1['mean']:.4f} = {difference:+.4f} "
            f"{unit}{relative_text}, from calendar-day-weighted annual means of monthly "
            f"means; {len(p1['complete'])} of {len(p1['annual'])} and "
            f"{len(p2['complete'])} of {len(p2['annual'])} years complete.{spread_text} "
            "This is a comparison of two means, not a trend, a projection or an "
            "attribution."
        )
    else:
        short = [
            label
            for label, block in (("period 1", p1), ("period 2", p2))
            if block["mean"] is None
        ]
        comparison.update(status="insufficient_data", reason="too_few_periods")
        explanation = (
            f"{_source_sentence(template, place)} The comparison cannot be reported: "
            f"{' and '.join(short)} {'has' if len(short) == 1 else 'have'} fewer than "
            f"{MIN_YEARS_PER_PERIOD} complete calendar years. Counts are returned; "
            "no value is estimated."
        )
    if provisional:
        explanation += (
            " Some input days are provisional and may be revised by the provider."
        )

    records = _validated([p1["record"], p2["record"], comparison])

    return {
        "records": records,
        "direction": "period 2 minus period 1",
        "place": place,
        "parameter": parameter,
        "period_1": [a1, a2],
        "period_2": [b1, b2],
        "status": comparison["status"],
        "reason": comparison["reason"],
        "relative_difference": relative,
        "interannual_sd_all_years": sd,
        "difference_in_sd_units": sd_units,
        "annual_means": {
            str(y): v for block in (p1, p2) for y, v in block["annual"].items()
        },
        "thresholds": {
            "min_month_valid_fraction": MIN_MONTH_VALID_FRACTION,
            "min_years_per_period": MIN_YEARS_PER_PERIOD,
        },
        "explanation": explanation,
        "limitations": [
            "A difference between two period means; not a trend, a projection or "
            "an attribution, and not a significance test.",
            "The year-to-year spread pools the complete years of both periods, so a "
            "real shift between the periods is part of the reported spread.",
            "Short periods are within year-to-year noise unless the difference is "
            "well above one unit of spread.",
            *_LIMITATIONS_COMMON,
        ],
        "source_details_tool": SOURCE_DETAILS_TOOL,
    }
