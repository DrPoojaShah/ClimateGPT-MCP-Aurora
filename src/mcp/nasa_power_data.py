"""Read-only access to the published Sprint 3 NASA POWER daily store."""

from __future__ import annotations

import csv
import json
import os
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, Iterator, Sequence

from src.mcp import nasa_power_index as _index
from src.mcp import nasa_power_sqlite as _sqlite
from src.preprocessing.nasa_power_update import to_output_record
from src.schema.output_record import FIELDS, validate_record

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STORE = ROOT / "data" / "processed" / "nasa_power_sprint3"
DEFAULT_PLACES = ROOT / "data" / "processed" / "pilot_locations.csv"
EARLIEST_DATE = date(2001, 1, 1)
MAX_PARAMETERS = 3
MAX_DAYS = 31

PARAMETER_CODES = {
    "solar_irradiance_all_sky": "ALLSKY_SFC_SW_DWN",
    "solar_irradiance_clear_sky": "CLRSKY_SFC_SW_DWN",
    "cloud_amount": "CLOUD_AMT",
    "air_temperature_mean": "T2M",
    "air_temperature_daily_maximum": "T2M_MAX",
    "air_temperature_daily_minimum": "T2M_MIN",
    "precipitation": "PRECTOTCORR",
}


_VALUE_FIELDS = (
    "date",
    "value",
    "status",
    "reason",
    "provisional",
    "temporal_interpretation",
)
_PER_VALUE_FIELDS = {
    "record_id",
    "value",
    "status",
    "reason",
    "period_start",
    "period_end",
    "provisional",
    "temporal_interpretation",
}
_PER_PARAMETER_FIELDS = {
    "source_product",
    "layer",
    "variable_name",
    "unit",
    "source_unit",
    "resolution_arcsec",
    "uncertainty_class",
}


class NasaPowerDataError(Exception):
    """The published NASA POWER store cannot be read safely."""


class NasaPowerRequestError(ValueError):
    """The requested place, parameter, or date range is invalid."""


class NasaPowerTemporalError(ValueError):
    """The requested temporal coverage is not available."""


def resolve_store() -> Path:
    """Return the configured read-only NASA POWER store."""

    override = os.environ.get("NASA_POWER_STORE")
    return Path(override) if override else DEFAULT_STORE


def load_pointer(store: Path | None = None) -> dict:
    """Load and validate the current published-version pointer."""

    store = store or resolve_store()
    pointer_path = store / "current.json"

    try:
        pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise NasaPowerDataError(
            "The published NASA POWER current pointer could not be read."
        ) from exc

    required = {
        "data_path",
        "dataset_version",
        "latest_validated_date",
    }
    if not isinstance(pointer, dict) or not required.issubset(pointer):
        raise NasaPowerDataError(
            "The published NASA POWER current pointer is malformed."
        )

    data_path = store / pointer["data_path"]
    if not data_path.is_file():
        raise NasaPowerDataError(
            "The published NASA POWER data file could not be read."
        )

    return pointer


def list_parameter_names() -> list[str]:
    """Return the seven approved public NASA POWER parameter names."""

    return list(PARAMETER_CODES)


def list_places(store: Path | None = None) -> list[str]:
    """Return the canonical NASA POWER place names.

    Normal MCP discovery reads the small prepared place roster. An explicitly
    supplied store, or one set with NASA_POWER_STORE, is read from its data
    file instead, which supports isolated tests and independently published
    stores. That file is read once per store version and then served from
    memory (01A-212).
    """

    if store is None and "NASA_POWER_STORE" not in os.environ:
        places_path = Path(os.environ.get("NASA_POWER_PLACES", DEFAULT_PLACES))
        if _index.index_enabled() and _sqlite.sqlite_enabled():
            # Opt-in SQLite store: the roster from its shared places table,
            # if that table was built from this very roster file.
            from src.mcp import store_tables

            names = store_tables.nasa_roster_places(places_path)
            if names is not None:
                return names
        try:
            with places_path.open(newline="", encoding="utf-8") as handle:
                names = [
                    row["place"].strip()
                    for row in csv.DictReader(handle)
                    if row.get("place", "").strip()
                ]
        except (OSError, csv.Error, KeyError) as exc:
            raise NasaPowerDataError(
                "The prepared NASA POWER place roster could not be read."
            ) from exc

        if not names or len(names) != len(set(names)):
            raise NasaPowerDataError(
                "The prepared NASA POWER place roster is malformed."
            )
        return names

    store = store or resolve_store()
    pointer = load_pointer(store)
    data_path = store / pointer["data_path"]
    if _index.index_enabled() and _sqlite.sqlite_enabled():
        # Opt-in SQLite file of this version: the place list without reading
        # the CSV. None (no usable file) falls through to the CSV as before.
        names = _sqlite.places(data_path, pointer["dataset_version"])
        if names is not None:
            return list(names)
    return list(_store_places(data_path))


# Place lists already read from a published data file, keyed by the file's
# path, size and modification time. The server checks the place names on every
# tool call (the advertised schema lists them), so without this cache every
# NASA POWER call re-read the whole store (01A-153 pilot: about 6 s per read on
# the team VM). A new store version is a new data file, and a file changed in
# place has a new size or time, so either one is read again; results are the
# same as reading the file each time.
_PLACE_CACHE: dict[tuple[str, int, int], tuple[str, ...]] = {}
_PLACE_CACHE_LIMIT = 8


def _store_places(data_path: Path) -> tuple[str, ...]:
    """Sorted place names of one published data file, read once per version."""

    try:
        stat = data_path.stat()
    except OSError as exc:
        raise NasaPowerDataError(
            "The published NASA POWER data file could not be read."
        ) from exc

    key = (str(data_path.resolve()), stat.st_size, stat.st_mtime_ns)
    cached = _PLACE_CACHE.get(key)
    if cached is not None:
        return cached

    places = _read_store_places(data_path)
    if len(_PLACE_CACHE) >= _PLACE_CACHE_LIMIT:
        _PLACE_CACHE.clear()
    _PLACE_CACHE[key] = places
    return places


def _read_store_places(data_path: Path) -> tuple[str, ...]:
    """Read every row of one published data file and return its places."""

    places = set()
    try:
        with data_path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                place = row.get("place")
                if place:
                    places.add(place)
    except (OSError, csv.Error) as exc:
        raise NasaPowerDataError(
            "The published NASA POWER data file could not be read."
        ) from exc

    if not places:
        raise NasaPowerDataError("The published NASA POWER store contains no places.")

    return tuple(sorted(places))


def store_rows(
    data_path: Path,
    dataset_version: str,
    place: str,
    codes: Iterable[str],
    first: str,
    last: str,
) -> Iterator[dict[str, str]]:
    """Stored rows of one place and these parameter codes, dated first..last.

    Rows come in file order as ``csv.DictReader`` string dictionaries. By
    default they are served from the in-memory index of this data file version
    (01A-219), built on first use; ``NASA_POWER_INDEX=off``, or a file layout
    the index cannot reproduce exactly, scans the file as before. Read errors
    are raised as OSError, csv.Error or ValueError in both cases.

    With ``NASA_POWER_SQLITE=on`` (off by default) the rows are read from the
    read-only SQLite file built for this version, if there is a usable one;
    otherwise the in-memory index answers as above. ``NASA_POWER_INDEX=off``
    takes precedence and always scans.
    """

    codes = set(codes)
    if _index.index_enabled():
        if _sqlite.sqlite_enabled():
            rows = _sqlite.matching_rows(
                data_path, dataset_version, place, codes, first, last
            )
            if rows is not None:
                return iter(rows)
        index = _index.get_index(data_path, dataset_version)
        if index is not None:
            return iter(index.matching_rows(place, codes, first, last))
    return scan_store_rows(data_path, place, codes, first, last)


def scan_store_rows(
    data_path: Path,
    place: str,
    codes: Iterable[str],
    first: str,
    last: str,
) -> Iterator[dict[str, str]]:
    """The reader used before 01A-219: scan the whole data file for the rows."""

    codes = set(codes)
    with data_path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if (
                row.get("place") == place
                and row.get("parameter") in codes
                and first <= row.get("date", "") <= last
            ):
                yield row


def store_identity(store: Path | None = None) -> tuple:
    """Identity of the current published data file (result-cache key part)."""

    store = store or resolve_store()
    pointer = load_pointer(store)
    try:
        return _index.data_file_identity(
            store / pointer["data_path"], pointer["dataset_version"]
        )
    except OSError as exc:
        raise NasaPowerDataError(
            "The published NASA POWER data file could not be read."
        ) from exc


def _parse_date(value: str, field: str) -> date:
    """Parse only the documented YYYY-MM-DD calendar-date format."""
    if not isinstance(value, str) or re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is None:
        raise NasaPowerRequestError(f"{field} must use YYYY-MM-DD format.")

    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise NasaPowerRequestError(f"{field} must use YYYY-MM-DD format.") from exc


def _typed_row(row: dict[str, str]) -> dict:
    """Convert one stored CSV row to the types expected by ADR-0002."""

    converted = dict(row)

    try:
        for field in ("query_lat", "query_lon", "grid_lat", "grid_lon"):
            converted[field] = float(converted[field])
        converted["value"] = (
            float(converted["value"]) if converted["value"] != "" else None
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise NasaPowerDataError("A published NASA POWER row is malformed.") from exc

    converted["reason"] = converted.get("reason") or None

    provisional = converted.get("provisional")
    if provisional not in {"true", "false"}:
        raise NasaPowerDataError(
            "A published NASA POWER provisional flag is malformed."
        )
    converted["provisional"] = provisional == "true"

    return converted


def get_daily_records(
    place: str,
    parameters: Sequence[str],
    start_date: str,
    end_date: str,
    store: Path | None = None,
) -> dict:
    """Return bounded direct daily records from the published store."""

    store = store or resolve_store()
    pointer = load_pointer(store)

    if not parameters:
        raise NasaPowerRequestError("At least one NASA POWER parameter is required.")
    if len(parameters) > MAX_PARAMETERS:
        raise NasaPowerRequestError(
            f"At most {MAX_PARAMETERS} parameters may be requested per call."
        )
    if len(set(parameters)) != len(parameters):
        raise NasaPowerRequestError("NASA POWER parameters must not be repeated.")

    unknown = [name for name in parameters if name not in PARAMETER_CODES]
    if unknown:
        raise NasaPowerRequestError(f"Unsupported NASA POWER parameter: {unknown[0]}.")

    start = _parse_date(start_date, "start_date")
    end = _parse_date(end_date, "end_date")

    if end < start:
        raise NasaPowerRequestError("end_date must be on or after start_date.")

    requested_days = (end - start).days + 1
    if requested_days > MAX_DAYS:
        raise NasaPowerRequestError(
            f"At most {MAX_DAYS} inclusive daily values may be requested."
        )

    latest_by_code = pointer["latest_validated_date"]
    if not isinstance(latest_by_code, dict):
        raise NasaPowerDataError(
            "The published NASA POWER availability metadata is malformed."
        )

    try:
        requested_latest_dates = [
            _parse_date(
                latest_by_code[PARAMETER_CODES[name]],
                f"latest_validated_date for {name}",
            )
            for name in parameters
        ]
    except KeyError as exc:
        raise NasaPowerDataError(
            "The published NASA POWER availability metadata is incomplete."
        ) from exc

    latest = min(requested_latest_dates)
    if start < EARLIEST_DATE or end > latest:
        raise NasaPowerTemporalError(
            "The requested NASA POWER parameters are jointly available only "
            f"from {EARLIEST_DATE.isoformat()} through {latest.isoformat()}."
        )

    codes = {PARAMETER_CODES[name] for name in parameters}
    data_path = store / pointer["data_path"]
    matched = []

    try:
        for row in store_rows(
            data_path,
            pointer["dataset_version"],
            place,
            codes,
            start_date,
            end_date,
        ):
            matched.append(
                to_output_record(
                    _typed_row(row),
                    pointer["dataset_version"],
                )
            )
    except NasaPowerDataError:
        raise
    except (OSError, csv.Error, KeyError, TypeError, ValueError) as exc:
        raise NasaPowerDataError(
            "The published NASA POWER data file could not be read."
        ) from exc

    if not matched:
        available_places = list_places(store)
        if place not in available_places:
            raise NasaPowerRequestError(
                "Place is not in the published NASA POWER store."
            )
        raise NasaPowerDataError(
            "The published NASA POWER store is missing the requested records."
        )

    # Exactly one record per requested parameter and day: a duplicated day must
    # not stand in for a missing one, even when the row count matches.
    expected_keys = {
        (PARAMETER_CODES[name], (start + timedelta(days=offset)).isoformat())
        for name in parameters
        for offset in range(requested_days)
    }
    found_keys = [(record["layer"], str(record["period_start"])) for record in matched]
    if len(found_keys) != len(set(found_keys)) or set(found_keys) != expected_keys:
        raise NasaPowerDataError(
            "The published NASA POWER store is incomplete for the request."
        )

    order = {PARAMETER_CODES[name]: index for index, name in enumerate(parameters)}
    matched.sort(key=lambda record: (order[record["layer"]], record["period_start"]))

    for record in matched:
        if validate_record(record):
            raise NasaPowerDataError(
                "A published NASA POWER record does not satisfy ADR-0002."
            )

    first = matched[0]
    shared_fields = [
        field
        for field in FIELDS
        if field not in _PER_VALUE_FIELDS and field not in _PER_PARAMETER_FIELDS
    ]
    metadata = {field: first[field] for field in shared_fields}
    metadata["retrieved_at"] = max(
        (
            record["retrieved_at"]
            for record in matched
            if record["retrieved_at"] is not None
        ),
        default=None,
    )

    for field in shared_fields:
        if field == "retrieved_at":
            continue
        if any(record[field] != first[field] for record in matched):
            raise NasaPowerDataError(
                f"Published NASA POWER records disagree on shared field {field}."
            )

    parameter_series = []
    for parameter in parameters:
        code = PARAMETER_CODES[parameter]
        records = [record for record in matched if record["layer"] == code]
        template = records[0]

        for field in _PER_PARAMETER_FIELDS:
            if any(record[field] != template[field] for record in records):
                raise NasaPowerDataError(
                    "Published NASA POWER records disagree on parameter metadata."
                )

        parameter_series.append(
            {
                "parameter": parameter,
                "source_product": template["source_product"],
                "layer": template["layer"],
                "variable_name": template["variable_name"],
                "unit": template["unit"],
                "source_unit": template["source_unit"],
                "resolution_arcsec": template["resolution_arcsec"],
                "uncertainty_class": template["uncertainty_class"],
                "value_fields": list(_VALUE_FIELDS),
                "values": [
                    [
                        record["period_start"],
                        record["value"],
                        record["status"],
                        record["reason"],
                        record["provisional"],
                        record["temporal_interpretation"],
                    ]
                    for record in records
                ],
            }
        )

    place_slug = (
        "".join(character if character.isalnum() else "-" for character in place)
        .strip("-")
        .lower()
    )

    return {
        "dataset_version": pointer["dataset_version"],
        "place": place,
        "start_date": start_date,
        "end_date": end_date,
        "temporal_resolution": "daily",
        "metadata": metadata,
        "derived_fields": {
            "record_id": f"power:{{layer}}:{place_slug}:{{date}}",
            "period_start": "date",
            "period_end": "date",
        },
        "parameter_series": parameter_series,
    }
