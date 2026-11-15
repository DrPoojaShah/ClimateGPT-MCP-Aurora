"""Standard place codes of the prepared places (stored, not used by any tool).

``data/processed/pilot_locations.csv`` carries, after its four original
columns, the GeoNames and ISO 3166 codes of every prepared place. They are
written by ``scripts/data/build_place_codes.py`` from downloaded GeoNames
files and ``pycountry``; ``docs/provenance/place_codes_manifest.json`` records
the sources.

With the default settings the MCP server does not import this module and the
tools read only the ``place`` column, so tool lists, schemas and results are
unchanged (``tests/unit/test_place_codes_no_effect.py``). The module is where
the codes are read and checked in one agreed way. Two things use it: the
SQLite store builder (``store_tables.py``), which copies the codes into its
``places`` table, and the place resolver, which uses them when
``TEAM_AURORA_PLACE_CODES`` is on.
See ``docs/design/place-codes-and-scaling.md``.
"""

from __future__ import annotations

import csv
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PLACES = ROOT / "data" / "processed" / "pilot_locations.csv"
DEFAULT_AREAS = ROOT / "data" / "processed" / "place_areas.csv"

ROSTER_COLUMNS = ("place", "preset", "query_lat", "query_lon")
CODE_COLUMNS = (
    "place_id",
    "geonames_id",
    "feature_kind",
    "country_iso2",
    "country_iso3",
    "subdivision_iso",
    "admin1_geonames",
    "gazetteer_lat",
    "gazetteer_lon",
    "distance_to_store_point_km",
    "match_note",
)
# Every code column must be filled except this one (a flag, usually empty).
OPTIONAL_COLUMNS = ("match_note",)
FEATURE_KINDS = ("city", "subdivision", "country")
MAX_DISTANCE_KM = 25.0
EARTH_RADIUS_KM = 6371.0088

_PATTERNS = {
    "place_id": re.compile(r"geonames:[1-9][0-9]*"),
    "geonames_id": re.compile(r"[1-9][0-9]*"),
    "country_iso2": re.compile(r"[A-Z]{2}"),
    "country_iso3": re.compile(r"[A-Z]{3}"),
    "subdivision_iso": re.compile(r"[A-Z]{2}-[A-Z0-9]{1,3}"),
    "admin1_geonames": re.compile(r"[A-Z]{2}\.[A-Z0-9]{1,20}"),
}


class PlaceCodesError(ValueError):
    """The place codes are missing or not valid."""


def distance_km(lat_1: float, lon_1: float, lat_2: float, lon_2: float) -> float:
    """Great-circle (haversine) distance between two points, in kilometres."""

    to_radians = math.pi / 180
    half_lat = (lat_2 - lat_1) * to_radians / 2
    half_lon = (lon_2 - lon_1) * to_radians / 2
    chord = (
        math.sin(half_lat) ** 2
        + math.cos(lat_1 * to_radians)
        * math.cos(lat_2 * to_radians)
        * math.sin(half_lon) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(chord))


def read_place_codes(path: Path | None = None) -> list[dict[str, str]]:
    """Every row of the place list, in file order, as text.

    Raises :class:`PlaceCodesError` when a code column is absent.
    """

    path = DEFAULT_PLACES if path is None else Path(path)
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        missing = [name for name in CODE_COLUMNS if name not in header]
        if missing:
            raise PlaceCodesError(
                "The place list has no code column(s): " + ", ".join(missing)
            )
        return [dict(row) for row in reader]


def read_areas(path: Path | None = None) -> list[dict[str, str]]:
    """The countries and subdivisions the places lie in (``place_areas.csv``)."""

    path = DEFAULT_AREAS if path is None else Path(path)
    with path.open(newline="", encoding="utf-8") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def area_problems(rows: list[dict[str, str]], areas: list[dict[str, str]]) -> list[str]:
    """Codes of ``rows`` that are well formed but not the codes of ``areas``.

    ``problems`` checks shapes; this checks meaning. The two country codes of
    a place must be one listed country, and its subdivision code must be a
    listed subdivision of that country with the same GeoNames division.
    """

    countries = {
        (area["country_iso2"], area["country_iso3"])
        for area in areas
        if area["kind"] == "country"
    }
    divisions = {
        (area["code"], area["country_iso2"], area["country_iso3"]): area.get(
            "admin1_geonames"
        )
        for area in areas
        if area["kind"] == "subdivision"
    }
    found = []
    for row in rows:
        name = row.get("place", "?")
        pair = (row.get("country_iso2"), row.get("country_iso3"))
        if pair not in countries:
            found.append(f"{name}: {pair[0]}/{pair[1]} is not a listed country")
        key = (row.get("subdivision_iso"), *pair)
        if key not in divisions:
            found.append(f"{name}: {key[0]} is not a listed subdivision of {pair[1]}")
        elif divisions[key] != row.get("admin1_geonames"):
            found.append(
                f"{name}: {row.get('admin1_geonames')} is not the GeoNames "
                f"division of {key[0]}"
            )
    return found


def problems(rows: list[dict[str, str]], max_km: float = MAX_DISTANCE_KM) -> list[str]:
    """Everything wrong with the codes of ``rows``; an empty list means valid.

    Checks that every code is present and well formed, that the codes of one
    row agree with each other, that IDs are unique, and that the gazetteer
    point is within ``max_km`` of the stored point and the stored distance is
    the distance between the two points.
    """

    found: list[str] = []
    seen: dict[str, str] = {}
    for row in rows:
        name = row.get("place", "?")
        for column in CODE_COLUMNS:
            if column not in OPTIONAL_COLUMNS and not (row.get(column) or "").strip():
                found.append(f"{name}: {column} is empty")
        for column, pattern in _PATTERNS.items():
            value = row.get(column) or ""
            if value and not pattern.fullmatch(value):
                found.append(f"{name}: {column} {value!r} is not well formed")
        geonames_id = row.get("geonames_id") or ""
        if row.get("place_id") != f"geonames:{geonames_id}":
            found.append(f"{name}: place_id does not match geonames_id")
        if geonames_id in seen:
            found.append(f"{name}: geonames_id is also used by {seen[geonames_id]}")
        seen.setdefault(geonames_id, name)
        if row.get("feature_kind") not in FEATURE_KINDS:
            found.append(f"{name}: feature_kind is not one of {FEATURE_KINDS}")
        country = row.get("country_iso2") or ""
        for column, separator in (("subdivision_iso", "-"), ("admin1_geonames", ".")):
            if not (row.get(column) or "").startswith(country + separator):
                found.append(f"{name}: {column} is not in country {country}")
        try:
            query_lat, query_lon = float(row["query_lat"]), float(row["query_lon"])
            lat, lon = float(row["gazetteer_lat"]), float(row["gazetteer_lon"])
            stored = float(row["distance_to_store_point_km"])
        except (KeyError, TypeError, ValueError):
            found.append(f"{name}: coordinates or distance are not numbers")
            continue
        # NaN and infinity fail every comparison below, so refuse them first.
        if not all(math.isfinite(v) for v in (query_lat, query_lon, lat, lon, stored)):
            found.append(f"{name}: coordinates or distance are not finite numbers")
            continue
        if not (-90 <= query_lat <= 90 and -180 <= query_lon <= 180):
            found.append(f"{name}: stored coordinates are out of range")
            continue
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            found.append(f"{name}: gazetteer coordinates are out of range")
            continue
        actual = distance_km(query_lat, query_lon, lat, lon)
        if stored < 0 or abs(stored - actual) > 0.005:
            found.append(f"{name}: stored distance {stored} is not {actual:.2f} km")
        if not actual <= max_km:
            found.append(f"{name}: {actual:.2f} km from the stored point (> {max_km})")
    return found


def has_code_columns(path: Path | None = None) -> bool:
    """True if the place list at ``path`` has at least one code column."""

    path = DEFAULT_PLACES if path is None else Path(path)
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            header = next(csv.reader(handle), [])
    except (OSError, UnicodeError, csv.Error):
        return False
    return any(name in header for name in CODE_COLUMNS)
