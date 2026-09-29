"""Compare a merged-schema record with independent annual-PVOUT evidence.

This is a comparison adapter, not the production schema validator or proof that
01A-77 generated a record. Provenance/configuration must be supplied separately.
"""

import math

import numpy as np

SCHEMA_COMMIT = "2e67d5f"

# Native PVOUT samples are float32. This permits sub-micro-unit serialization
# roundoff, not scientific uncertainty or a percentage error allowance.
VALUE_ATOL = 1e-6
METADATA_ATOL = 1e-9


def compare_record(record, reference, provenance, *, atol=VALUE_ATOL):
    """Return discrepancies; never repair or impute a submitted record.

    Provenance contains declared source hashes/version, dataset version and CRS.
    These declarations do not prove the submitted artifact was built from them.
    For areas it also carries bbox and native-cell selection semantics. Field aliases
    are deliberately limited to the documented annual GSA source/version mapping.
    """
    if type(atol) not in (int, float) or not math.isfinite(atol) or atol < 0:
        raise ValueError("atol must be finite and nonnegative")
    errors = []

    def check(container, key, expected, prefix="record"):
        actual = container.get(key)
        if isinstance(actual, np.generic):
            actual = actual.item()
        ok = key in container
        if type(expected) in (int, float):
            ok = ok and type(actual) in (int, float) and math.isfinite(actual)
            if type(expected) is int:
                ok = ok and type(actual) is int and actual == expected
            else:
                ok = ok and math.isclose(
                    actual,
                    expected,
                    rel_tol=0,
                    abs_tol=atol if key == "value" else METADATA_ATOL,
                )
        elif isinstance(expected, bool):
            ok = ok and type(actual) is bool and actual == expected
        else:
            ok = ok and actual == expected
        if not ok:
            errors.append(f"{prefix}.{key}: expected {expected!r}, got {actual!r}")

    if reference["source_id"] != "global_solar_atlas" or not reference[
        "source_version"
    ].startswith("v2.2.68 "):
        raise ValueError("Unmapped source/version; review adapter before comparing")
    resolution = reference["resolution_arcsec"]
    if len(resolution) != 2 or resolution[0] != resolution[1]:
        raise ValueError("Scalar schema cannot represent unequal axis resolution")
    expected = dict(
        source_id="gsa",
        source_version="v2.2.68",
        layer="PVOUT",
        source_product=reference["source_product"],
        unit=reference["unit"],
        resolution_arcsec=resolution[0],
        temporal_interpretation=reference["temporal_interpretation"],
        temporal_resolution="long_term",
        month=None,
        provisional=False,
        period_start=None,
        period_end=None,
        period_description=reference["period_description"],
        status=reference["status"],
        value=reference["value"],
    )
    for key, value in expected.items():
        check(record, key, value)
    for key in (
        "source_archive_sha256",
        "source_raster_sha256",
        "source_version",
        "crs",
    ):
        check(provenance, key, reference[key], "provenance")
    for key in ("dataset_version", "record_id"):
        if not isinstance(record.get(key), str) or not record[key].strip():
            errors.append(f"record.{key}: nonempty identifier required")
    dataset_version = provenance.get("dataset_version")
    if not isinstance(dataset_version, str) or not dataset_version.strip():
        errors.append("provenance.dataset_version: nonempty identifier required")
    else:
        check(record, "dataset_version", dataset_version)
    if "bbox" in reference:
        # Label is the independently documented bbox, not an administrative polygon.
        if "area_name" not in record or record["area_name"] not in (
            None,
            reference["name"],
        ):
            errors.append("record.area_name: expected reference bbox label or null")
        check(record, "data_basis", "area_statistic")
        check(record, "aggregation_method", "mean of valid cells; NoData excluded")
        check(
            record,
            "variable_name",
            "PV power potential, mean over Virginia bounding box",
        )
        check(record, "reason", None if reference["n_valid"] else "no_valid_values")
        check(record, "record_kind", "area_statistic")
        check(record, "geometry_type", "bbox")
        check(record, "statistic", "mean")
        for key in (
            "n_expected",
            "n_valid",
            "n_missing",
            "coverage",
            "weighting",
            "completeness",
        ):
            check(record, key, reference[key])
        for key in ("bbox", "selection"):
            check(provenance, key, reference[key], "provenance")
        try:
            bbox = [float(v) for v in record["area_bbox"].split(",")]
        except (KeyError, ValueError, AttributeError):
            bbox = None
        if bbox != reference["bbox"]:
            errors.append("record.area_bbox: different or invalid boundary")
    else:
        check(record, "data_basis", "cell_at_point")
        check(record, "variable_name", f"PV power potential ({reference['place']})")
        check(record, "record_kind", "point_value")
        check(record, "geometry_type", "point")
        for key in ("query_lat", "query_lon", "cell_lat", "cell_lon", "reason"):
            check(record, key, reference.get(key))
    return errors
