"""Read the committed pilot GSA PVOUT artifact and build ADR-0002 records."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any

from src.schema.output_record import SCHEMA_VERSION, validate_record

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_DATA_PATH = _REPO_ROOT / "data/processed/pilot_pvout_values.csv"
_MANIFEST_PATH = _REPO_ROOT / "docs/provenance/gsa_manifest.json"


class PilotLocationError(ValueError):
    """Raised when a requested place is not in the prepared pilot artifact."""


def _optional_float(value: str | None) -> float | None:
    """Convert a CSV value to float while preserving empty values as null."""
    if value is None or value.strip() == "":
        return None
    return float(value)


def _slug(value: str) -> str:
    """Create a stable record-id component from a place name."""
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def _load_manifest() -> dict[str, Any]:
    """Load the committed GSA provenance manifest."""
    with _MANIFEST_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def load_pilot_rows(
    data_path: Path = _DEFAULT_DATA_PATH,
) -> list[dict[str, str]]:
    """Load the committed real-data pilot PVOUT extract."""
    with data_path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def list_pilot_places(
    data_path: Path = _DEFAULT_DATA_PATH,
) -> list[str]:
    """Return the locations currently available in the pilot artifact."""
    return [row["place"] for row in load_pilot_rows(data_path)]


def get_pilot_pvout_record(
    place: str,
    data_path: Path = _DEFAULT_DATA_PATH,
) -> dict[str, Any]:
    """Return one validated ADR-0002 annual PVOUT point-value record.

    Matching is case-insensitive but otherwise exact. The initial tool is
    intentionally limited to locations in the committed pilot artifact.
    """
    normalized = place.strip().casefold()
    row = next(
        (
            candidate
            for candidate in load_pilot_rows(data_path)
            if candidate["place"].strip().casefold() == normalized
        ),
        None,
    )
    if row is None:
        available = ", ".join(list_pilot_places(data_path))
        raise PilotLocationError(
            "Place is not in the prepared pilot artifact. "
            f"Available places: {available}"
        )

    manifest = _load_manifest()
    provider = manifest["provider"]
    product = manifest["layers"]["PVOUT_LTAy"]
    source_version = provider["model_version"].split()[0]
    provider_file_date = product["provider_file_date"]

    source_status = row["status"].strip()
    if source_status == "value":
        status = "available"
        value = _optional_float(row["pvout_annual"])
        reason = None
    elif source_status == "masked_nodata":
        status = "unavailable"
        value = None
        reason = "masked_in_bounds"
    else:
        status = "unavailable"
        value = None
        reason = "nonfinite"

    record: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "record_id": f"gsa:PVOUT:{_slug(row['place'])}:annual",
        "record_kind": "point_value",
        "source_id": "gsa",
        "source_version": source_version,
        "source_product": product["filename"],
        "dataset_version": f"gsa-{source_version}-{provider_file_date}",
        "retrieved_at": None,
        "layer": "PVOUT",
        "variable_name": "PV power potential, long-term yearly average",
        "value": value,
        "unit": product["unit"],
        "source_unit": product["unit"],
        "status": status,
        "reason": reason,
        "geometry_type": "point",
        "query_lat": _optional_float(row["query_lat"]),
        "query_lon": _optional_float(row["query_lon"]),
        "cell_lat": _optional_float(row["cell_lat"]),
        "cell_lon": _optional_float(row["cell_lon"]),
        "area_name": None,
        "area_bbox": None,
        "data_basis": "cell_at_point",
        "resolution_arcsec": 30.0,
        "uncertainty_class": None,
        "temporal_interpretation": "long_term_climatology",
        "temporal_resolution": "long_term",
        "period_start": None,
        "period_end": None,
        "period_description": provider["refresh_note"],
        "month": None,
        "time_standard": None,
        "provisional": False,
        "statistic": None,
        "aggregation_method": None,
        "weighting": None,
        "n_expected": None,
        "n_valid": None,
        "n_missing": None,
        "coverage": None,
        "completeness": None,
        "operands": None,
        "within_uncertainty": None,
    }

    problems = validate_record(record)
    if problems:
        details = "; ".join(problems)
        message = "Prepared GSA record failed ADR-0002 validation: "
        raise RuntimeError(message + details)
    return record
