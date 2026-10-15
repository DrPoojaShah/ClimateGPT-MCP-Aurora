"""Pairwise long-term GSA PVOUT comparison for task 01A-146."""

from copy import deepcopy
import math

from src.schema.output_record import FIELDS, SCHEMA_VERSION, validate_record

COMPARISON_THRESHOLD = 0.05


class ComparisonInputError(ValueError):
    """Operands cannot support this GSA PVOUT comparison."""


def compare_records(record_a, record_b):
    """Return source records and A minus B without changing either operand."""
    for record in (record_a, record_b):
        try:
            problems = validate_record(record)
        except (TypeError, ValueError, KeyError):
            raise ComparisonInputError("Operand is not a valid output record.")
        if problems:
            raise ComparisonInputError("Operand failed output-record validation.")
        if (
            record["record_kind"] != "point_value"
            or record["source_id"] != "gsa"
            or record["layer"] != "PVOUT"
            or record["unit"] != "kWh/kWp/day"
            or record["temporal_interpretation"] != "long_term_climatology"
            or record["temporal_resolution"] != "long_term"
        ):
            raise ComparisonInputError(
                "Both operands must be long-term annual GSA PVOUT point records."
            )
        if record["status"] not in ("available", "unavailable"):
            raise ComparisonInputError(
                "Operand status must be available or unavailable."
            )
        if record["status"] == "available" and record["value"] < 0:
            raise ComparisonInputError("PVOUT must not be negative.")

    matching_fields = (
        "schema_version",
        "source_version",
        "source_product",
        "dataset_version",
        "unit",
        "data_basis",
        "resolution_arcsec",
        "temporal_interpretation",
        "temporal_resolution",
        "period_start",
        "period_end",
        "period_description",
        "month",
        "time_standard",
        "provisional",
    )
    if any(record_a[field] != record_b[field] for field in matching_fields):
        raise ComparisonInputError(
            "Operands must share source version, dataset, units, time meaning "
            "and spatial basis."
        )
    if record_a["record_id"] == record_b["record_id"]:
        raise ComparisonInputError("Choose two distinct pilot locations.")

    comparison = {field: None for field in FIELDS}
    for field in (
        "source_id",
        "source_version",
        "source_product",
        "dataset_version",
        "layer",
        "unit",
        "resolution_arcsec",
        "temporal_interpretation",
        "temporal_resolution",
        "period_start",
        "period_end",
        "period_description",
        "time_standard",
        "provisional",
    ):
        comparison[field] = record_a[field]
    comparison.update(
        schema_version=SCHEMA_VERSION,
        record_id=(f"comparison:{record_a['record_id']}:minus:{record_b['record_id']}"),
        record_kind="comparison",
        variable_name="PV power potential difference A minus B",
        geometry_type="point",
        data_basis="derived",
        statistic="difference",
        operands=[record_a["record_id"], record_b["record_id"]],
    )

    unavailable = next(
        (r for r in (record_a, record_b) if r["status"] == "unavailable"),
        None,
    )
    relative_difference = None
    if unavailable is not None:
        comparison.update(status="unavailable", reason=unavailable["reason"])
        explanation = (
            "A minus B is unavailable because at least one GSA operand is "
            f"unavailable ({unavailable['reason']}). No value is substituted."
        )
    else:
        difference = record_a["value"] - record_b["value"]
        if not math.isfinite(difference):
            raise ComparisonInputError("The comparison result is not finite.")
        if record_b["value"] != 0:
            relative_difference = abs(difference) / record_b["value"]
        comparison.update(
            status="available",
            value=difference,
            within_uncertainty=(
                relative_difference < COMPARISON_THRESHOLD
                if relative_difference is not None
                else None
            ),
        )
        explanation = (
            f"A minus B = {record_a['value']:.3f} minus {record_b['value']:.3f} "
            f"= {difference:.3f} {comparison['unit']}. "
        )
        if relative_difference is None:
            explanation += (
                "The relative comparison threshold cannot be evaluated "
                "because B is zero."
            )
        else:
            explanation += (
                f"Absolute difference relative to B is "
                f"{100 * relative_difference:.2f}%; "
                f"below the 5% project comparison threshold: "
                f"{comparison['within_uncertainty']}."
            )

    if validate_record(comparison):
        raise ComparisonInputError("Derived record failed output validation.")

    return {
        "records": [deepcopy(record_a), deepcopy(record_b), comparison],
        "direction": "A minus B",
        "comparison_threshold": COMPARISON_THRESHOLD,
        "relative_difference": relative_difference,
        "explanation": explanation,
        "limitations": [
            "Long-term climatology, not observations for a specific year.",
            "Reference PV system potential, not actual installation output.",
            "The 5% threshold is a project comparison rule, not validated "
            "dataset uncertainty or proof of scientific indistinguishability.",
            "Solar-resource comparison only; not a complete siting recommendation.",
        ],
        "source_details_tool": None,
        "source_details": "docs/mcp/01A-82-gsa-tool-description.md",
    }
