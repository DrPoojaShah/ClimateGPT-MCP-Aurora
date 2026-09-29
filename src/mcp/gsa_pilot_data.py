"""Read the committed pilot GSA PVOUT artifact and build ADR-0002 records."""

from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path
from typing import Any

from src.schema.output_record import SCHEMA_VERSION, validate_record

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_DATA_PATH = _REPO_ROOT / "data/processed/pilot_pvout_values.csv"
_MANIFEST_PATH = _REPO_ROOT / "docs/provenance/gsa_manifest.json"


class PilotLocationError(ValueError):
    """The caller requested a location outside the prepared pilot."""


InvalidPilotPlace = PilotLocationError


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
        manifest = json.load(handle)
    if not isinstance(manifest, dict):
        raise ValueError("Invalid pilot manifest")
    provider = manifest.get("provider")
    layers = manifest.get("layers")
    product = layers.get("PVOUT_LTAy") if isinstance(layers, dict) else None
    for section, fields in (
        (provider, ("model_version", "refresh_note")),
        (product, ("provider_file_date", "filename", "unit")),
    ):
        if not isinstance(section, dict) or any(
            not isinstance(section.get(field), str) or not section[field].strip()
            for field in fields
        ):
            raise ValueError("Invalid pilot manifest metadata")
    if product["unit"] != "kWh/kWp/day":
        raise ValueError("Invalid pilot manifest unit")
    return manifest


def load_pilot_rows(
    data_path: Path | None = None,
) -> list[dict[str, str]]:
    """Load the committed real-data pilot PVOUT extract."""
    path = _DEFAULT_DATA_PATH if data_path is None else data_path
    required = {
        "place",
        "status",
        "pvout_annual",
        "unit",
        "query_lat",
        "query_lon",
        "cell_lat",
        "cell_lon",
    }
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        fields = reader.fieldnames or []
        if not required.issubset(fields) or len(fields) != len(set(fields)):
            raise ValueError("Invalid pilot CSV header")
        rows = list(reader)
    if not rows:
        raise ValueError("Empty pilot CSV")
    names = set()
    for row in rows:
        if None in row or any(value is None for value in row.values()):
            raise ValueError("Invalid pilot CSV row width")
        name = row["place"].strip().casefold()
        if not name or name in names:
            raise ValueError("Missing or duplicate pilot place")
        names.add(name)
        if row["unit"] != "kWh/kWp/day":
            raise ValueError("Invalid pilot unit")
        for field in ("query_lat", "query_lon", "cell_lat", "cell_lon"):
            coordinate = _optional_float(row[field])
            limit = 90 if field.endswith("lat") else 180
            if (
                coordinate is None
                or not math.isfinite(coordinate)
                or abs(coordinate) > limit
            ):
                raise ValueError("Invalid pilot coordinate")
        status = row["status"].strip()
        value = _optional_float(row["pvout_annual"])
        if status == "value":
            if value is None or not math.isfinite(value):
                raise ValueError("Invalid pilot annual value")
        elif status == "masked_nodata":
            if value is not None:
                raise ValueError("Masked pilot value must be empty")
        else:
            raise ValueError("Unrecognized pilot source status")
    return rows


def list_pilot_places(
    data_path: Path | None = None,
) -> list[str]:
    """Return the locations currently available in the pilot artifact."""
    return [row["place"] for row in load_pilot_rows(data_path)]


def get_pilot_pvout_record(
    place: str,
    data_path: Path | None = None,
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
        raise PilotLocationError("Place is not in the prepared pilot artifact. ")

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
        raise ValueError("Unrecognized pilot source status")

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
