"""Compact model-facing MCP results while retaining full local audit evidence.

01A-216 changes only the representation sent to ClimateGPT. Analytical
functions continue to construct and validate their full ADR-0002 records.

The full result can optionally be written to a local JSONL audit file through
TEAM_AURORA_FULL_RESULT_AUDIT. The model-facing payload never includes that
full-record copy.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Mapping

SEASONAL_FORMAT_VERSION = "01A-216-v1.1r2"
SEASONAL_EXPERIMENT_FORMAT_VERSION = "01A-216-v1.1r3"
PERIOD_FORMAT_VERSION = "01A-216-v1.2r1"
GSA_COMPARISON_FORMAT_VERSION = "01A-216-v1.3r1"
GSA_COMPARISON_EXPERIMENT_FORMAT_VERSION = "01A-216-v1.3r2"
FULL_RESULT_AUDIT_ENV = "TEAM_AURORA_FULL_RESULT_AUDIT"
FULL_RESULT_AUDIT_FORMAT = "team-aurora-full-result-audit-v1"


def _without_none(values: Mapping[str, Any]) -> dict[str, Any]:
    """Return a mapping without null-valued fields."""
    return {key: value for key, value in values.items() if value is not None}


def _compact_seasonal_explanation(full_result: dict[str, Any]) -> str:
    """Keep essential qualifications without repeating the numeric summary."""
    original = full_result["explanation"]
    years = full_result.get("years")
    if not isinstance(years, list) or len(years) != 2:
        return original

    period = f"{years[0]}-{years[1]}"
    status = full_result.get("status")

    provisional = any(
        record.get("provisional") for record in full_result.get("records", [])
    )

    if status == "available":
        message = (
            f"Monthly means describe the typical annual cycle over {period}; "
            "they are not observations of any single year."
        )
        if full_result.get("ratio_min_over_max") is None:
            message += (
                " No ratio is reported for a temperature, whose zero is arbitrary."
            )
        if provisional:
            message += (
                " Some input days are provisional and may be revised by the provider."
            )
        return message

    if full_result.get("reason") == "too_few_periods":
        months = full_result.get("failing_months") or []
        threshold = (full_result.get("thresholds") or {}).get("min_years_per_month")
        if months and threshold is not None:
            month_text = ", ".join(months)
            verb = "has" if len(months) == 1 else "have"
            message = (
                f"Seasonal cycle for {period} cannot be reported: {month_text} "
                f"{verb} fewer than {threshold} valid years. Counts are returned; "
                "no value is estimated."
            )
            if provisional:
                message += " Some input days are provisional and may be revised by the provider."
            return message

    ranges = [
        record
        for record in full_result.get("records", [])
        if record.get("month") is None and record.get("statistic") == "range"
    ]
    thresholds = full_result.get("thresholds") or {}
    if len(ranges) == 1:
        record = ranges[0]
        coverage = record.get("coverage")
        threshold = thresholds.get("min_coverage")
        if (
            isinstance(coverage, (int, float))
            and record.get("n_valid") is not None
            and record.get("n_expected") is not None
            and threshold is not None
        ):
            message = (
                f"Seasonal cycle for {period} cannot be reported: only "
                f"{record['n_valid']} of {record['n_expected']} days are available "
                f"(coverage {coverage:.3f}, below {threshold}). No value is estimated."
            )
            if provisional:
                message += " Some input days are provisional and may be revised by the provider."
            return message

    return original


def compact_seasonal_cycle(
    full_result: dict[str, Any], *, experiment: bool = False
) -> dict[str, Any]:
    """Return a compact, reconstructable seasonal-cycle representation.

    seasonal_cycle() has already created and validated 13 ADR-0002 records.
    This function removes repeated metadata only; scientific values are copied
    without rounding or recalculation.
    """
    records = full_result.get("records")
    if not isinstance(records, list) or len(records) != 13:
        raise ValueError("Seasonal-cycle result must contain 13 validated records.")

    monthly = sorted(
        (record for record in records if record.get("month") is not None),
        key=lambda record: record["month"],
    )
    ranges = [
        record
        for record in records
        if record.get("month") is None and record.get("statistic") == "range"
    ]
    if len(monthly) != 12 or len(ranges) != 1:
        raise ValueError(
            "Seasonal-cycle result must contain 12 monthly records and one range record."
        )

    range_record = ranges[0]
    first = monthly[0]

    per_record = {
        "record_id",
        "variable_name",
        "value",
        "status",
        "reason",
        "month",
        "statistic",
        "aggregation_method",
        "n_expected",
        "n_valid",
        "n_missing",
        "coverage",
        "completeness",
    }

    # Shared ADR fields appear once. Fields that are null in every record are
    # named separately so their null semantics are retained without JSON nulls.
    shared = {}
    shared_null_fields = []
    for field in first:
        if field in per_record:
            continue
        values = [record[field] for record in records]
        if all(value is None for value in values):
            shared_null_fields.append(field)
            continue
        if any(value != values[0] for value in values[1:]):
            raise ValueError(f"Seasonal records disagree on shared field {field}.")
        shared[field] = values[0]

    start_year, end_year = full_result["years"]
    place = full_result["place"]
    place_slug = (
        "".join(character if character.isalnum() else "-" for character in place)
        .strip("-")
        .lower()
    )

    summary = _without_none(
        {
            "place": place,
            "parameter": full_result.get("parameter"),
            "years": full_result.get("years"),
            "max_month": full_result.get("max_month"),
            "min_month": full_result.get("min_month"),
            "seasonal_range": full_result.get("seasonal_range"),
            "ratio_min_over_max": full_result.get("ratio_min_over_max"),
            "mean_daily_over_period": full_result.get("mean_daily_over_period"),
            "mean_daily_over_period_n_years": full_result.get(
                "mean_daily_over_period_n_years"
            ),
            "n_expected": range_record.get("n_expected"),
            "n_valid": range_record.get("n_valid"),
        }
    )

    # Only expose monthly values as reportable rows when the seasonal result is
    # available. For insufficient_data the source ADR record values are null,
    # so calculated monthly_means must not be presented to the model as values.
    rows = []
    if full_result["status"] == "available":
        rows = [
            [month, full_result["monthly_means"][str(month)]]
            for month in range(1, 13)
            if full_result["monthly_means"][str(month)] is not None
        ]
    counts = [
        [record["month"], record["n_expected"], record["n_valid"]] for record in monthly
    ]

    # summary.status/reason are the defaults for all 13 records. Only actual
    # deviations need an exception entry.
    exceptions = {}
    for record in monthly:
        if record["status"] != full_result["status"] or record.get(
            "reason"
        ) != full_result.get("reason"):
            exceptions[str(record["month"])] = _without_none(
                {
                    "status": record["status"],
                    "reason": record.get("reason"),
                }
            )

    compact = {
        "status": full_result["status"],
        "summary": summary,
        "format_version": (
            SEASONAL_EXPERIMENT_FORMAT_VERSION
            if experiment
            else SEASONAL_FORMAT_VERSION
        ),
        "header": shared,
        "shared_null_fields": shared_null_fields,
        "row_fields": ["month", "value"],
        "rows": rows,
        "count_fields": ["month", "n_expected", "n_valid"],
        "counts": counts,
        "exceptions": exceptions,
        "failing_months": full_result.get("failing_months", []),
        "methods": {
            "monthly": [
                monthly[0]["statistic"],
                monthly[0]["aggregation_method"],
            ],
            "range": [
                range_record["statistic"],
                range_record["aggregation_method"],
            ],
            "period_mean": full_result["mean_daily_over_period_method"],
        },
        "derived_fields": {
            "record_id": {
                "monthly": (
                    f"power:{first['layer']}:{place_slug}:"
                    f"{start_year}-{end_year}:month-{{month:02d}}"
                ),
                "range": (
                    f"power:{first['layer']}:{place_slug}:"
                    f"{start_year}-{end_year}:seasonal-range"
                ),
            },
            "variable_name": {
                "monthly": (
                    f"{first['layer']} monthly mean, {{month_name}} "
                    f"{start_year}-{end_year} ({place})"
                ),
                "range": (
                    f"{first['layer']} seasonal range of monthly means, "
                    f"{start_year}-{end_year} ({place})"
                ),
            },
            "status": "top-level status unless exceptions overrides a month",
            "reason": (
                "top-level reason unless exceptions overrides a month; "
                "null when status=available"
            ),
            "value": "rows value; seasonal range is summary.seasonal_range; null when unavailable",
            "month": "rows/counts month; seasonal-range record month is null",
            "statistic": "methods monthly/range item 0",
            "aggregation_method": "methods monthly/range item 1",
            "n_missing": "n_expected-n_valid",
            "coverage": "round(n_valid/n_expected,6) if n_expected else 0.0",
            "completeness": (
                "unavailable if n_valid=0; complete if n_valid=n_expected; "
                "otherwise partial"
            ),
        },
        "thresholds": full_result["thresholds"],
        "explanation": (
            _compact_seasonal_explanation(full_result)
            if experiment
            else full_result["explanation"]
        ),
        "rounding": (
            "calculations/JSON use unrounded values; display only: "
            "values/range/period mean/coverage 3dp, ratio 2dp"
        ),
        "limitations": (
            [
                "Mean annual cycle over the stated years, not a single-year "
                "observation; NASA POWER 1-degree estimates, not site measurements; "
                "missing days are excluded, never replaced by zero; irradiance is "
                "not GSA PVOUT."
            ]
            if experiment
            else full_result["limitations"]
        ),
        "source_details_tool": full_result["source_details_tool"],
    }

    if experiment:
        compact["methods"].pop("range", None)
        for key in (
            "shared_null_fields",
            "derived_fields",
            "rounding",
            "source_details_tool",
        ):
            compact.pop(key, None)

    if full_result.get("reason") is not None:
        compact["reason"] = full_result["reason"]

    return compact


def compact_period_comparison(full_result: dict[str, Any]) -> dict[str, Any]:
    """Return a compact, reconstructable NASA POWER period comparison.

    period_comparison() has already created and validated two derived-statistic
    period-mean records and one comparison record. This function changes only
    the model-facing representation: repeated ADR-0002 metadata is shared,
    scientific values are copied without rounding or recalculation, and the
    untouched full result remains available to the opt-in local audit path.
    """
    records = full_result.get("records")
    if not isinstance(records, list) or len(records) != 3:
        raise ValueError(
            "Period-comparison result must contain exactly three validated records."
        )

    means = [
        record
        for record in records
        if record.get("record_kind") == "derived_statistic"
        and record.get("statistic") == "mean"
    ]
    comparisons = [
        record
        for record in records
        if record.get("record_kind") == "comparison"
        and record.get("statistic") == "difference"
    ]

    if len(means) != 2 or len(comparisons) != 1:
        raise ValueError(
            "Period comparison must contain two mean records and one difference record."
        )

    # Keep the original record order for period 1 and period 2.
    period_records = [record for record in records if record in means]
    comparison = comparisons[0]

    period_1 = list(full_result["period_1"])
    period_2 = list(full_result["period_2"])
    periods = [period_1, period_2]

    if len(period_records) != 2:
        raise ValueError("Period comparison must expose two period records.")

    # These ADR fields legitimately differ between the two period records and
    # the comparison record. Every other field must be shared across all three.
    per_record = {
        "record_id",
        "record_kind",
        "variable_name",
        "value",
        "status",
        "reason",
        "temporal_interpretation",
        "period_start",
        "period_end",
        "period_description",
        "provisional",
        "statistic",
        "aggregation_method",
        "weighting",
        "n_expected",
        "n_valid",
        "n_missing",
        "coverage",
        "completeness",
        "operands",
    }

    first = records[0]
    shared = {}
    shared_null_fields = []

    for field in first:
        if field in per_record:
            continue

        values = [record[field] for record in records]

        if all(value is None for value in values):
            shared_null_fields.append(field)
            continue

        if any(value != values[0] for value in values[1:]):
            raise ValueError(
                f"Period-comparison records disagree on shared field {field}."
            )

        shared[field] = values[0]

    place = full_result["place"]
    place_slug = (
        "".join(character if character.isalnum() else "-" for character in place)
        .strip("-")
        .lower()
    )

    period_rows = []
    period_exceptions = {}

    for index, (years, record) in enumerate(
        zip(periods, period_records, strict=True),
        start=1,
    ):
        y1, y2 = years

        period_rows.append(
            [
                index,
                y1,
                y2,
                record["value"],
                record["status"],
                record["temporal_interpretation"],
                record["provisional"],
                record["n_expected"],
                record["n_valid"],
            ]
        )

        if record.get("reason") is not None:
            period_exceptions[str(index)] = {
                "reason": record["reason"],
            }

    comparison_payload = _without_none(
        {
            "difference": comparison.get("value"),
            "status": comparison["status"],
            "reason": comparison.get("reason"),
            "relative_difference": full_result.get("relative_difference"),
            "interannual_sd_all_years": full_result.get("interannual_sd_all_years"),
            "difference_in_sd_units": full_result.get("difference_in_sd_units"),
            "temporal_interpretation": comparison["temporal_interpretation"],
            "provisional": comparison["provisional"],
        }
    )

    annual_means = full_result["annual_means"]
    annual_rows = [
        [int(year), value] for year, value in annual_means.items() if value is not None
    ]
    missing_years = [int(year) for year, value in annual_means.items() if value is None]

    compact = {
        "status": full_result["status"],
        "summary": {
            "place": place,
            "parameter": full_result["parameter"],
            "period_1": period_1,
            "period_2": period_2,
            "direction": full_result["direction"],
        },
        "format_version": PERIOD_FORMAT_VERSION,
        "header": shared,
        "shared_null_fields": shared_null_fields,
        "period_row_fields": [
            "period",
            "start_year",
            "end_year",
            "value",
            "status",
            "temporal_interpretation",
            "provisional",
            "n_expected",
            "n_valid",
        ],
        "period_rows": period_rows,
        "period_exceptions": period_exceptions,
        "comparison": comparison_payload,
        "annual_row_fields": ["year", "mean"],
        "annual_rows": annual_rows,
        "missing_years": missing_years,
        "methods": {
            "period_mean": [
                period_records[0]["statistic"],
                period_records[0]["aggregation_method"],
                period_records[0]["weighting"],
            ],
            "comparison": comparison["statistic"],
        },
        "derived_fields": {
            "record_id": (
                f"period means: power:{first['layer']}:{place_slug}:"
                "{start_year}-{end_year}:mean; comparison: "
                "comparison:{period_2_record_id}:minus:{period_1_record_id}"
            ),
            "record_kind": ("period rows=derived_statistic; comparison=comparison"),
            "variable_name": (
                "period rows={layer} period {period} mean, "
                "{start_year}-{end_year} ({place}); comparison={layer} "
                "period mean difference, period 2 minus period 1 ({place})"
            ),
            "period_dates": (
                "period rows start/end are Jan 1/Dec 31 of row years; "
                "comparison spans period 1 start through period 2 end"
            ),
            "period_description": (
                "period rows=mean of complete calendar years; comparison="
                "period 2 minus period 1"
            ),
            "reason": (
                "period reason is null unless period_exceptions contains it; "
                "comparison reason is omitted when null"
            ),
            "n_missing": "period n_expected-n_valid; comparison is null",
            "coverage": (
                "period round(n_valid/n_expected,6) if n_expected else 0.0; "
                "comparison is null"
            ),
            "completeness": (
                "period unavailable if n_valid=0; complete if "
                "n_valid=n_expected; otherwise partial; comparison is null"
            ),
            "operands": (
                "period rows null; comparison=[period 1 record_id, "
                "period 2 record_id]"
            ),
            "comparison_aggregation_method": "null",
            "comparison_weighting": "null",
            "comparison_counts": "n_expected/n_valid/n_missing/coverage/completeness null",
            "annual_means": (
                "annual_rows contains every non-null original annual mean; "
                "missing_years are the original null annual means"
            ),
        },
        "thresholds": full_result["thresholds"],
        "explanation": full_result["explanation"],
        "rounding": (
            "calculations/JSON use unrounded values; display only: "
            "period means/difference/spread 4dp, percentage 1dp, "
            "difference-in-spread 2dp"
        ),
        "limitations": full_result["limitations"],
        "source_details_tool": full_result["source_details_tool"],
    }

    if full_result.get("reason") is not None:
        compact["reason"] = full_result["reason"]

    return compact


def compact_gsa_comparison(
    full_result: dict[str, Any],
    places: list[str],
    *,
    experiment: bool = False,
) -> dict[str, Any]:
    """Return a compact, reconstructable two-place GSA PVOUT comparison.

    compare_records() has already validated two source point records and one
    derived comparison record. This function changes only the model-facing
    representation. Repeated provenance and temporal metadata are shared once;
    scientific values are copied without recalculation or rounding.
    """
    records = full_result.get("records")
    if not isinstance(records, list) or len(records) != 3:
        raise ValueError(
            "GSA comparison result must contain exactly three validated records."
        )

    if not isinstance(places, list) or len(places) != 2:
        raise ValueError("GSA comparison compaction requires exactly two places.")

    source_records = [
        record for record in records if record.get("record_kind") == "point_value"
    ]
    comparisons = [
        record for record in records if record.get("record_kind") == "comparison"
    ]

    if len(source_records) != 2 or len(comparisons) != 1:
        raise ValueError(
            "GSA comparison must contain two point records and one comparison record."
        )

    a, b = source_records
    comparison = comparisons[0]

    # These fields legitimately differ among A, B and the derived comparison.
    per_record = {
        "schema_version",
        "record_id",
        "record_kind",
        "variable_name",
        "value",
        "source_unit",
        "status",
        "reason",
        "query_lat",
        "query_lon",
        "cell_lat",
        "cell_lon",
        "data_basis",
        "statistic",
        "aggregation_method",
        "weighting",
        "n_expected",
        "n_valid",
        "n_missing",
        "coverage",
        "completeness",
        "operands",
        "within_uncertainty",
    }

    shared = {}
    shared_null_fields = []

    for field in a:
        if field in per_record:
            continue

        values = [record[field] for record in records]

        if all(value is None for value in values):
            shared_null_fields.append(field)
            continue

        if any(value != values[0] for value in values[1:]):
            raise ValueError(
                f"GSA comparison records disagree on shared field {field}."
            )

        shared[field] = values[0]

    rows = []
    values = {}
    operand_metadata = {}
    operand_null_fields = {}
    exceptions = {}

    optional_operand_fields = (
        "query_lat",
        "query_lon",
        "cell_lat",
        "cell_lon",
        "data_basis",
    )

    for label, place, record in (
        ("A", places[0], a),
        ("B", places[1], b),
    ):
        rows.append(
            [
                label,
                place,
                record["record_id"],
                record["schema_version"],
                record["status"],
            ]
        )

        if record.get("value") is not None:
            values[label] = record["value"]

        metadata = {
            field: record[field]
            for field in optional_operand_fields
            if record.get(field) is not None
        }
        if metadata:
            operand_metadata[label] = metadata

        null_fields = [
            field for field in optional_operand_fields if record.get(field) is None
        ]
        if null_fields:
            operand_null_fields[label] = null_fields

        if record.get("reason") is not None:
            exceptions[label] = {"reason": record["reason"]}

    comparison_payload = _without_none(
        {
            "schema_version": comparison["schema_version"],
            "difference": comparison.get("value"),
            "status": comparison["status"],
            "reason": comparison.get("reason"),
            "relative_difference": full_result.get("relative_difference"),
            "within_uncertainty": comparison.get("within_uncertainty"),
        }
    )

    compact = {
        "status": comparison["status"],
        "format_version": (
            GSA_COMPARISON_EXPERIMENT_FORMAT_VERSION
            if experiment
            else GSA_COMPARISON_FORMAT_VERSION
        ),
        "summary": {
            "places": places,
            "direction": full_result["direction"],
        },
        "header": shared,
        "shared_null_fields": shared_null_fields,
        "row_fields": [
            "operand",
            "place",
            "record_id",
            "schema_version",
            "status",
        ],
        "rows": rows,
        "values": values,
        "comparison": comparison_payload,
        "comparison_threshold": full_result["comparison_threshold"],
        "explanation": full_result["explanation"],
        "rounding": (
            "JSON/calculations unrounded; display only: PVOUT/difference 3dp, "
            "relative difference 2dp percent"
        ),
        "limitations": full_result["limitations"],
        "source_details": full_result["source_details"],
    }

    if not experiment:
        compact["operand_metadata"] = operand_metadata

    if not experiment:
        compact["reconstruct"] = {
            "source_fixed": [
                "point_value",
                "PV power potential",
                "source_unit=header.unit",
            ],
            "comparison_fixed": [
                "comparison",
                "PV power potential difference A minus B",
                "derived",
                "difference",
            ],
            "comparison_id": "comparison:{A record_id}:minus:{B record_id}",
            "operands": ["A", "B"],
            "source_null": [
                "statistic",
                "aggregation_method",
                "weighting",
                "n_expected",
                "n_valid",
                "n_missing",
                "coverage",
                "completeness",
                "operands",
                "within_uncertainty",
            ],
            "comparison_null": [
                "source_unit",
                "query_lat",
                "query_lon",
                "cell_lat",
                "cell_lon",
                "aggregation_method",
                "weighting",
                "n_expected",
                "n_valid",
                "n_missing",
                "coverage",
                "completeness",
            ],
            "missing_key_is_null": True,
        }

    if not experiment:
        legacy_order = (
            "status",
            "format_version",
            "summary",
            "header",
            "shared_null_fields",
            "row_fields",
            "rows",
            "values",
            "operand_metadata",
            "comparison",
            "comparison_threshold",
            "explanation",
            "reconstruct",
            "rounding",
            "limitations",
            "source_details",
        )
        compact = {key: compact[key] for key in legacy_order}

    if experiment:
        for key in (
            "shared_null_fields",
            "rounding",
            "source_details",
            "source_details_tool",
        ):
            compact.pop(key, None)

    if operand_null_fields:
        compact["operand_null_fields"] = operand_null_fields

    if exceptions:
        compact["exceptions"] = exceptions

    if full_result.get("source_details_tool") is not None:
        compact["source_details_tool"] = full_result["source_details_tool"]

    return compact


def append_full_result_audit(
    tool: str,
    arguments: dict[str, Any],
    full_result: dict[str, Any],
    environ: Mapping[str, str] | None = None,
) -> Path | None:
    """Append one untouched full result to the configured local JSONL audit.

    Audit logging is opt-in. No path or audit copy is included in the MCP
    response sent to ClimateGPT.
    """
    environ = os.environ if environ is None else environ
    raw_path = environ.get(FULL_RESULT_AUDIT_ENV, "").strip()
    if not raw_path:
        return None

    path = Path(raw_path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)

    entry = {
        "audit_format": FULL_RESULT_AUDIT_FORMAT,
        "tool": tool,
        "arguments": arguments,
        "full_result": full_result,
    }

    with path.open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                entry,
                separators=(",", ":"),
                sort_keys=True,
                ensure_ascii=False,
            )
            + "\n"
        )

    return path
