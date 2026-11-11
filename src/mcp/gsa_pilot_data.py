"""Serve the processed GSA PVOUT records (01A-77) to the MCP tools.

Data-source resolution order (first that exists wins):

1. ``GSA_RECORDS_PATH`` environment variable (an ADR-0002 records JSON).
2. ``data/processed/gsa_pvout_records.json`` written by the 01A-77 pipeline.
3. ``tests/fixtures/mcp/gsa_pvout_records_snapshot.json`` — a hash-pinned copy
   of the validated 01A-78 release, used offline and in CI where the raw raster
   and ``data/processed`` are absent.
4. The legacy 01A-64 pilot CSV, rebuilt into records as the initial 01A-81
   server did. Kept only so the server still starts if no records JSON exists.

Records from a JSON source are returned unchanged: no relabelling, no
recomputation. Place names are resolved through the pilot roster
(``docs/limitations/evidence/pilot-places.csv``, or the file named by
``GSA_PLACES_PATH``) because the generic schema carries coordinates, not names.

With ``NASA_POWER_SQLITE=on`` (off by default) the four public lookups are
answered from the read-only SQLite store of the current published data version
(``src/mcp/store_tables.py``) when it holds exactly the files named above;
otherwise the file readers below answer, as before. Results are the same.
"""

from __future__ import annotations

import copy
import csv
import json
import os
import re
from pathlib import Path
from typing import Any

from src.schema.output_record import SCHEMA_VERSION, validate_record

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_DATA_PATH = _REPO_ROOT / "data/processed/pilot_pvout_values.csv"
_MANIFEST_PATH = _REPO_ROOT / "docs/provenance/gsa_manifest.json"
_PILOT_PLACES_PATH = _REPO_ROOT / "docs/limitations/evidence/pilot-places.csv"
_PROCESSED_RECORDS_PATH = _REPO_ROOT / "data/processed/gsa_pvout_records.json"
_SNAPSHOT_RECORDS_PATH = (
    _REPO_ROOT / "tests/fixtures/mcp/gsa_pvout_records_snapshot.json"
)
RECORDS_PATH_ENV = "GSA_RECORDS_PATH"
PLACES_PATH_ENV = "GSA_PLACES_PATH"
# How often each file reader ran in this process (replay and benchmark proof
# that a call was answered without them).
FILE_READS = {"records": 0, "places": 0, "pilot_values": 0, "manifest": 0}


_SQLITE_ON = {"1", "on", "true", "yes"}  # as nasa_power_sqlite.sqlite_enabled
_MISS = object()


def pilot_places_path() -> Path:
    """The place roster the GSA tools resolve names with."""
    override = os.environ.get(PLACES_PATH_ENV)
    return Path(override) if override else _PILOT_PLACES_PATH


def _from_sqlite(lookup: str, *arguments):
    """Answer from the SQLite store, or return the miss marker (file readers).

    Off by default: unless ``NASA_POWER_SQLITE`` turns the store on, nothing
    is imported or opened and the file readers below run exactly as before.
    """
    if os.environ.get("NASA_POWER_SQLITE", "").strip().lower() not in _SQLITE_ON:
        return _MISS, _MISS
    from src.mcp import store_tables

    return store_tables.gsa_lookup(lookup, *arguments), store_tables.MISS


class PilotLocationError(ValueError):
    """Raised when a requested place or area is not in the prepared data."""


class RecordsSourceError(RuntimeError):
    """Raised when the processed records source is missing, malformed or invalid."""


# --------------------------------------------------------------------------- #
# Source resolution
# --------------------------------------------------------------------------- #


def resolve_records_path() -> Path | None:
    """Return the records JSON to serve, or None when only the legacy CSV exists."""
    override = os.environ.get(RECORDS_PATH_ENV)
    if override:
        # An explicit override must be honoured even if it does not exist, so a
        # misconfiguration surfaces as data_access_failure, not a silent fallback.
        return Path(override)
    for candidate in (_PROCESSED_RECORDS_PATH, _SNAPSHOT_RECORDS_PATH):
        if candidate.is_file():
            return candidate
    return None


def data_source() -> dict[str, Any]:
    """Describe which artifact the tools are serving (for docs and evidence)."""
    path = resolve_records_path()
    if path is None:
        return {"kind": "legacy_pilot_csv", "path": str(_DEFAULT_DATA_PATH)}
    kind = "processed_records"
    if path == _SNAPSHOT_RECORDS_PATH:
        kind = "validated_snapshot"
    elif os.environ.get(RECORDS_PATH_ENV):
        kind = "override"
    return {"kind": kind, "path": str(path)}


def load_records(path: Path | None = None) -> list[dict[str, Any]]:
    """Load and validate an ADR-0002 records JSON without altering any record."""
    path = resolve_records_path() if path is None else path
    if path is None:
        raise RecordsSourceError("No processed records JSON is available.")
    FILE_READS["records"] += 1
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise RecordsSourceError("Processed records could not be read.") from exc
    except ValueError as exc:
        raise RecordsSourceError("Processed records are not valid JSON.") from exc
    records = payload.get("records") if isinstance(payload, dict) else None
    if not isinstance(records, list) or not records:
        raise RecordsSourceError("Processed records JSON has no records list.")
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise RecordsSourceError(f"Record {index} is not an object.")
        problems = validate_record(record)
        if problems:
            raise RecordsSourceError(
                f"Record {index} failed ADR-0002 validation: " + "; ".join(problems)
            )
    return records


def _pilot_places() -> list[tuple[str, float, float]]:
    """Roster of (place, query_lat, query_lon) used to resolve names."""
    FILE_READS["places"] += 1
    with pilot_places_path().open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    roster = []
    for row in rows:
        try:
            roster.append(
                (row["place"], float(row["query_lat"]), float(row["query_lon"]))
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise RecordsSourceError("Pilot roster is malformed.") from exc
    return roster


def _point_records(records: list[dict[str, Any]]) -> dict[tuple[float, float], dict]:
    points: dict[tuple[float, float], dict[str, Any]] = {}
    for record in records:
        if record.get("record_kind") != "point_value":
            continue
        key = (record["query_lat"], record["query_lon"])
        if key in points:
            raise RecordsSourceError("Duplicate point record at the same coordinates.")
        points[key] = record
    return points


# --------------------------------------------------------------------------- #
# Public lookups
# --------------------------------------------------------------------------- #


def list_pilot_places(data_path: Path = _DEFAULT_DATA_PATH) -> list[str]:
    """Return the place names the tools can serve, in roster order."""
    found, miss = _from_sqlite("places", data_path)
    if found is not miss:
        return found
    if resolve_records_path() is None:
        return [row["place"] for row in load_pilot_rows(data_path)]
    points = _point_records(load_records())
    return [place for place, lat, lon in _pilot_places() if (lat, lon) in points]


def get_pilot_pvout_record(
    place: str,
    data_path: Path = _DEFAULT_DATA_PATH,
) -> dict[str, Any]:
    """Return the annual PVOUT point record for a pilot place, unchanged.

    Matching is case-insensitive and ignores surrounding whitespace but is
    otherwise exact. Unknown places raise PilotLocationError; source problems
    raise RecordsSourceError (or OSError/csv.Error for the legacy CSV).
    """
    found, miss = _from_sqlite("point_record", place, data_path)
    if found is not miss:
        return found
    if resolve_records_path() is None:
        return _legacy_pilot_record(place, data_path)
    normalized = place.strip().casefold()
    points = _point_records(load_records())
    for name, lat, lon in _pilot_places():
        if name.strip().casefold() == normalized and (lat, lon) in points:
            return copy.deepcopy(points[(lat, lon)])
    available = ", ".join(list_pilot_places())
    raise PilotLocationError(
        "Place is not in the prepared pilot artifact. " f"Available places: {available}"
    )


def list_area_names() -> list[str]:
    """Return the area names for which an area statistic record exists."""
    found, miss = _from_sqlite("area_names")
    if found is not miss:
        return found
    if resolve_records_path() is None:
        return []
    return [
        record["area_name"]
        for record in load_records()
        if record.get("record_kind") == "area_statistic" and record.get("area_name")
    ]


def get_area_statistic_record(area_name: str) -> dict[str, Any]:
    """Return the area_statistic record for a named area, unchanged."""
    found, miss = _from_sqlite("area_record", area_name)
    if found is not miss:
        return found
    normalized = area_name.strip().casefold()
    if resolve_records_path() is not None:
        for record in load_records():
            if record.get("record_kind") != "area_statistic":
                continue
            name = record.get("area_name") or ""
            if name.strip().casefold() == normalized:
                return copy.deepcopy(record)
    available = ", ".join(list_area_names()) or "none"
    raise PilotLocationError(
        "Area is not in the prepared processed artifact. "
        f"Available areas: {available}"
    )


# --------------------------------------------------------------------------- #
# Legacy 01A-64 pilot CSV path (fallback only)
# --------------------------------------------------------------------------- #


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
    FILE_READS["manifest"] += 1
    with _MANIFEST_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def load_pilot_rows(
    data_path: Path = _DEFAULT_DATA_PATH,
) -> list[dict[str, str]]:
    """Load the committed real-data pilot PVOUT extract (legacy source)."""
    FILE_READS["pilot_values"] += 1
    with data_path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _legacy_pilot_record(place: str, data_path: Path) -> dict[str, Any]:
    """Rebuild one ADR-0002 record from the 01A-64 CSV (initial 01A-81 logic)."""
    return legacy_record(place, lambda: load_pilot_rows(data_path), _load_manifest)


def legacy_record(place: str, load_rows, load_manifest) -> dict[str, Any]:
    """The legacy record of one place from pilot rows and the GSA manifest.

    ``load_rows`` and ``load_manifest`` supply the CSV rows and the manifest:
    from the files, or from the SQLite store that holds the same content.
    """
    normalized = place.strip().casefold()
    row = next(
        (
            candidate
            for candidate in load_rows()
            if candidate["place"].strip().casefold() == normalized
        ),
        None,
    )
    if row is None:
        available = ", ".join(r["place"] for r in load_rows())
        raise PilotLocationError(
            "Place is not in the prepared pilot artifact. "
            f"Available places: {available}"
        )

    manifest = load_manifest()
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
