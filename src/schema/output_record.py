"""Generic output record (ADR-0002, task 01A-76).

One record = one value (or one statistic) for one location or area, one layer,
one temporal period, one source and one dataset version. The same record is
written to JSON, CSV, Parquet and GeoJSON; see docs/adr/0002-generic-output-schema.md.

Requirement IDs (R-...) refer to docs/requirements/01A-74-consumer-output-requirements.md.
"""

import math

SCHEMA_VERSION = "0.2.0"

STATUSES = ("available", "unavailable", "unsupported", "insufficient_data", "error")

# Reasons allowed for each non-available status (R-A4). "available" has no reason.
REASONS = {
    "unavailable": (
        "outside_bounds",
        "masked_in_bounds",
        "nonfinite",
        "source_fill_value",
        "no_valid_values",
    ),
    "unsupported": (
        "temporal_not_available",
        "forecast_not_available",
        "variable_not_in_source",
        "site_level_not_supported",
    ),
    "insufficient_data": (
        "too_few_periods",
        "incomplete_inputs",
        "below_agreed_threshold",
    ),
    "error": (
        "invalid_coordinates",
        "invalid_parameter",
        "data_access_failure",
        "timeout",
        "version_not_found",
    ),
}

RECORD_KINDS = ("point_value", "area_statistic", "comparison", "derived_statistic")
SOURCES = ("gsa", "nasa_power")
DATA_BASES = ("cell_at_point", "area_statistic", "grid_cell", "derived")
GEOMETRY_TYPES = ("point", "bbox")
TEMPORAL_INTERPRETATIONS = (
    "long_term_climatology",
    "monthly_climatology",
    "historical_dated",
    "higher_frequency_dated",
    "recent_provisional",
    "current_condition",
    "forecast",
)
TEMPORAL_RESOLUTIONS = ("long_term", "monthly", "daily", "hourly")
TIME_STANDARDS = ("LST", "UTC")
WEIGHTINGS = (
    "unweighted",
    "area_weighted",
    "day_weighted_365_25",
    "day_weighted_calendar",
)
COMPLETENESS = ("complete", "partial", "unavailable")
UNCERTAINTY_CLASSES = ("typical", "elevated")

# name -> (type, nullable). Types: str, int, float, bool, date (YYYY-MM-DD),
# datetime (ISO 8601 UTC), list (list of record ids). Order = CSV/Parquet column order.
FIELDS = {
    # identity
    "schema_version": ("str", False),
    "record_id": ("str", False),
    "record_kind": ("str", False),
    # source and provenance (R-P1..P6)
    "source_id": ("str", False),
    "source_version": ("str", False),
    "source_product": ("str", False),
    "dataset_version": ("str", False),
    "retrieved_at": ("datetime", True),
    # variable, value and status (R-U1..U5, R-A1..A6)
    "layer": ("str", False),
    "variable_name": ("str", False),
    "value": ("float", True),
    "unit": ("str", False),
    "source_unit": ("str", True),
    "status": ("str", False),
    "reason": ("str", True),
    # spatial (R-S1..S8)
    "geometry_type": ("str", False),
    "query_lat": ("float", True),
    "query_lon": ("float", True),
    "cell_lat": ("float", True),
    "cell_lon": ("float", True),
    "area_name": ("str", True),
    "area_bbox": ("str", True),
    "data_basis": ("str", False),
    "resolution_arcsec": ("float", False),
    "uncertainty_class": ("str", True),
    # temporal (R-T1..T7)
    "temporal_interpretation": ("str", False),
    "temporal_resolution": ("str", False),
    "period_start": ("date", True),
    "period_end": ("date", True),
    "period_description": ("str", True),
    "month": ("int", True),
    "time_standard": ("str", True),
    "provisional": ("bool", False),
    # aggregation and comparison (R-G1..G11)
    "statistic": ("str", True),
    "aggregation_method": ("str", True),
    "weighting": ("str", True),
    "n_expected": ("int", True),
    "n_valid": ("int", True),
    "n_missing": ("int", True),
    "coverage": ("float", True),
    "completeness": ("str", True),
    "operands": ("list", True),
    "within_uncertainty": ("bool", True),
}

ENUMS = {
    "record_kind": RECORD_KINDS,
    "source_id": SOURCES,
    "status": STATUSES,
    "geometry_type": GEOMETRY_TYPES,
    "data_basis": DATA_BASES,
    "uncertainty_class": UNCERTAINTY_CLASSES,
    "temporal_interpretation": TEMPORAL_INTERPRETATIONS,
    "temporal_resolution": TEMPORAL_RESOLUTIONS,
    "time_standard": TIME_STANDARDS,
    "weighting": WEIGHTINGS,
    "completeness": COMPLETENESS,
}

_PYTHON_TYPES = {
    "str": str,
    "date": str,
    "datetime": str,
    "int": int,
    "float": (int, float),
    "bool": bool,
    "list": list,
}


def validate_record(record):
    """Return a list of problems with one record; an empty list means valid."""
    problems = []
    missing = [name for name in FIELDS if name not in record]
    extra = [name for name in record if name not in FIELDS]
    problems += [f"missing field {name}" for name in missing]
    problems += [f"unknown field {name}" for name in extra]
    if missing:
        return problems

    for name, (kind, nullable) in FIELDS.items():
        value = record[name]
        if value is None:
            if not nullable:
                problems.append(f"{name} must not be null")
            continue
        expected = _PYTHON_TYPES[kind]
        # bool is a subclass of int; never accept it as a number
        if isinstance(value, bool) and kind != "bool":
            problems.append(f"{name} must be {kind}, not bool")
        elif not isinstance(value, expected):
            problems.append(f"{name} must be {kind}")
        elif name in ENUMS and value not in ENUMS[name]:
            problems.append(f"{name}={value!r} not in {ENUMS[name]}")

    problems += _check_status(record)
    problems += _check_kind(record)
    return problems


def _check_status(record):
    status, value, reason = record["status"], record["value"], record["reason"]
    problems = []
    if status == "available":
        if value is None or isinstance(value, bool) or not math.isfinite(value):
            problems.append("available record needs a finite numeric value")
        if reason is not None:
            problems.append("available record must not carry a reason")
    else:
        # R-A1: never 0, NaN or a substitute value when data are not available
        if value is not None:
            problems.append(f"{status} record must have value null")
        if reason not in REASONS.get(status, ()):
            problems.append(f"reason {reason!r} not valid for status {status}")
    return problems


def _check_kind(record):
    kind = record["record_kind"]
    problems = []
    aggregation_fields = (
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
    )
    if kind == "point_value":
        if record["data_basis"] not in ("cell_at_point", "grid_cell"):
            problems.append("point_value needs data_basis cell_at_point or grid_cell")
        problems += [
            f"point_value must have {name} null"
            for name in aggregation_fields
            if record[name] is not None
        ]
    elif kind == "area_statistic":
        if record["data_basis"] != "area_statistic":
            problems.append("area_statistic needs data_basis area_statistic")
    elif kind == "comparison":
        if record["data_basis"] != "derived":
            problems.append("comparison needs data_basis derived")
        if record["aggregation_method"] is not None:
            problems.append("comparison must have aggregation_method null")
    elif kind == "derived_statistic":
        # 01A-128: one calculated value for one place over a stated period
        # (monthly mean, seasonal range, period mean). The inputs are the
        # source records of that period, named by period_description; the
        # record is not a pairwise comparison, so operands stay null.
        if record["data_basis"] != "derived":
            problems.append("derived_statistic needs data_basis derived")
        if record["geometry_type"] != "point":
            problems.append("derived_statistic needs geometry_type point")
        if record["query_lat"] is None or record["query_lon"] is None:
            problems.append("derived_statistic needs query_lat and query_lon")
        needed = ("statistic", "aggregation_method", "weighting", "n_expected")
        needed += ("n_valid", "n_missing", "coverage", "completeness")
        problems += [
            f"derived_statistic needs {n}" for n in needed if record[n] is None
        ]
        if record["operands"] is not None:
            problems.append("derived_statistic must have operands null")
        if record["within_uncertainty"] is not None:
            problems.append("derived_statistic must have within_uncertainty null")
        if None not in (record["n_expected"], record["n_valid"], record["n_missing"]):
            if record["n_valid"] + record["n_missing"] != record["n_expected"]:
                problems.append("n_valid + n_missing must equal n_expected")
            elif record["n_expected"] and record["coverage"] is not None:
                ratio = record["n_valid"] / record["n_expected"]
                if abs(ratio - record["coverage"]) > 1e-6:
                    problems.append("coverage must equal n_valid / n_expected")
            if record["n_valid"] == 0 and record["status"] == "available":
                problems.append("zero valid inputs cannot be available (R-G4)")

    if kind == "area_statistic":
        needed = ("statistic", "aggregation_method", "weighting", "n_expected")
        needed += ("n_valid", "n_missing", "coverage", "completeness", "area_bbox")
        problems += [f"area_statistic needs {n}" for n in needed if record[n] is None]
        if None not in (record["n_expected"], record["n_valid"], record["n_missing"]):
            if record["n_valid"] + record["n_missing"] != record["n_expected"]:
                problems.append("n_valid + n_missing must equal n_expected")
            elif record["n_expected"] and record["coverage"] is not None:
                ratio = record["n_valid"] / record["n_expected"]
                if abs(ratio - record["coverage"]) > 1e-6:
                    problems.append("coverage must equal n_valid / n_expected")
            if record["n_valid"] == 0 and record["status"] == "available":
                problems.append("zero valid inputs cannot be available (R-G4)")
    elif kind == "comparison":
        if (
            not isinstance(record["operands"], list)
            or len(record["operands"]) != 2
            or any(
                not isinstance(operand, str) or not operand.strip()
                for operand in record["operands"]
            )
        ):
            problems.append("comparison needs exactly two operands")
        if not isinstance(record["statistic"], str) or not record["statistic"].strip():
            problems.append("comparison needs a statistic")
    elif kind == "point_value":
        if record["query_lat"] is None or record["query_lon"] is None:
            problems.append("point_value needs query_lat and query_lon")
    if record["temporal_interpretation"] == "monthly_climatology":
        if record["month"] is None:
            problems.append("monthly_climatology needs month")
    return problems
