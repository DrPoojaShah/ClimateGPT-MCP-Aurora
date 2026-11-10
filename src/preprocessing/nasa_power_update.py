"""Keep the local NASA POWER daily dataset up to date (task 01A-99).

The NASA POWER Daily API is the update mechanism. One run:

1. reads the latest validated date of every parameter from the local store;
2. requests the days after it, per pilot place, straight from the API;
3. validates every response (structure, parameters, units, dates, location,
   values, fill values);
4. merges without duplicates (key: place, parameter, date);
5. publishes a new immutable dataset version and switches ``current.json`` to
   it, only if every response passed validation.

Any failure leaves the last validated dataset untouched. Every run, successful
or not, writes a run record with the source, the API parameters, the requested
date range, the retrieval timestamps and the validation status.

Usage:
    python -m src.preprocessing.nasa_power_update --initial-start 20260901
    python -m src.preprocessing.nasa_power_update            # later runs
    python -m src.preprocessing.nasa_power_update --refresh-days 120
    python -m src.preprocessing.nasa_power_update --config config/nasa_power_sprint3.json

See docs/updates/01A-99-nasa-power-data-update-workflow.md and, for the
version-controlled Sprint 3 configuration (task 01A-109),
docs/updates/01A-109-nasa-power-sprint3-configuration.md.
"""

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STORE = ROOT / "data" / "processed" / "nasa_power"
DEFAULT_PLACES = ROOT / "data" / "processed" / "pilot_locations.csv"

API_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
SOURCE_NAME = "NASA POWER Daily API"
TIME_STANDARD = "LST"
FILL_VALUE = -999.0
# Near-real-time products; values from them may be revised by NASA later.
PROVISIONAL_SOURCES = {"FLASHFLUX", "GEOSIT"}
DATA_FILE = "nasa_power_daily.csv"
COORDINATE_TOLERANCE = 0.0015  # the API echoes the point rounded to 3 decimals
CONFIG_KEYS = (
    "description",
    "store",
    "places",
    "initial_start",
    "parameters",
    "keep_versions",
    "build_sqlite",
)

# The 15 parameters selected in task 01A-100 (docs/eda/nasa_power/findings.md,
# section 14). source_unit is what the API returns for that community and is
# checked on every response; unit is the ADR-0002 canonical spelling (a rename,
# never a numeric conversion). resolution_arcsec is the coarser axis of the
# source grid, as a single scalar like the GSA records: 3600 for the 1 degree
# CERES/SYN1deg solar grid; 2250 for the MERRA-2 grid, which is 0.5 degree in
# latitude (1800 arcsec) by 0.625 degree in longitude (2250 arcsec).
# bounds are physical plausibility limits.
PARAMETERS = {
    "ALLSKY_SFC_SW_DWN": ("RE", "kW-hr/m^2/day", "kWh/m2/day", 3600.0, (0, 20)),
    "CLRSKY_SFC_SW_DWN": ("RE", "kW-hr/m^2/day", "kWh/m2/day", 3600.0, (0, 20)),
    "ALLSKY_SFC_SW_DNI": ("RE", "kW-hr/m^2/day", "kWh/m2/day", 3600.0, (0, 25)),
    "ALLSKY_SFC_SW_DIFF": ("RE", "kW-hr/m^2/day", "kWh/m2/day", 3600.0, (0, 20)),
    "ALLSKY_KT": ("RE", "dimensionless", "1", 3600.0, (0, 1.5)),
    "ALLSKY_SFC_PAR_TOT": ("AG", "MJ/m^2/day", "MJ/m2/day", 3600.0, (0, 40)),
    "T2M": ("RE", "C", "degC", 2250.0, (-90, 60)),
    "T2M_MAX": ("RE", "C", "degC", 2250.0, (-90, 65)),
    "T2M_MIN": ("RE", "C", "degC", 2250.0, (-95, 60)),
    "RH2M": ("RE", "%", "%", 2250.0, (0, 100)),
    "PRECTOTCORR": ("RE", "mm/day", "mm/day", 2250.0, (0, 2000)),
    "WS10M": ("RE", "m/s", "m/s", 2250.0, (0, 120)),
    "CLOUD_AMT": ("RE", "%", "%", 3600.0, (0, 100)),
    "GWETTOP": ("AG", "1", "1", 2250.0, (0, 1)),
    "GWETROOT": ("AG", "1", "1", 2250.0, (0, 1)),
}

COLUMNS = (
    "place",
    "query_lat",
    "query_lon",
    "grid_lat",
    "grid_lon",
    "parameter",
    "date",
    "value",
    "status",
    "reason",
    "unit",
    "source_unit",
    "community",
    "api_version",
    "sources",
    "time_standard",
    "provisional",
    "retrieved_at",
)


class UpdateError(Exception):
    """The update cannot be published; the validated dataset stays as it is."""


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ymd(day):
    return day.strftime("%Y%m%d")


def parse_ymd(text):
    return datetime.strptime(text, "%Y%m%d").date()


def positive_int(text):
    """argparse type: a whole number of 1 or more."""
    try:
        number = int(text)
    except ValueError:
        number = 0
    if number < 1:
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number >= 1")
    return number


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def read_places(path):
    with open(path, newline="") as handle:
        rows = list(csv.DictReader(handle))
    places = []
    for r in rows:
        try:
            lat, lon = float(r["query_lat"]), float(r["query_lon"])
        except (KeyError, TypeError, ValueError):
            raise UpdateError(f"place {r.get('place')!r}: coordinates are not numbers")
        # NaN fails both comparisons, so it is rejected here too.
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise UpdateError(
                f"place {r['place']!r}: invalid coordinates ({lat}, {lon})"
            )
        places.append(
            {"place": r["place"].strip(), "lat": round(lat, 4), "lon": round(lon, 4)}
        )
    names = [p["place"] for p in places]
    if len(set(names)) != len(names):
        raise UpdateError("duplicate place names in the places file")
    return places


# ---------------------------------------------------------
# Version-controlled run configuration (01A-109)
# ---------------------------------------------------------


def load_config(path):
    """Read a run configuration file and return keyword settings for a run.

    The file is JSON with any of the keys in CONFIG_KEYS. ``store`` and
    ``places`` are relative to the repository root. Unknown keys, unknown
    parameters and malformed values are errors, so a typing mistake cannot
    silently change which data are collected.
    """
    try:
        config = json.loads(Path(path).read_text())
    except (OSError, ValueError) as exc:
        raise UpdateError(f"cannot read configuration {path}: {exc}") from exc
    if not isinstance(config, dict):
        raise UpdateError(f"configuration {path} is not a JSON object")
    unknown = sorted(set(config) - set(CONFIG_KEYS))
    if unknown:
        raise UpdateError(f"unknown configuration keys {unknown}")

    settings = {}
    for key in ("store", "places"):
        if key in config:
            if not isinstance(config[key], str) or not config[key]:
                raise UpdateError(f"configuration {key} must be a path")
            settings[key] = ROOT / config[key]
    if "initial_start" in config:
        try:
            first_day = datetime.strptime(config["initial_start"], "%Y-%m-%d")
        except (TypeError, ValueError) as exc:
            raise UpdateError("configuration initial_start is not YYYY-MM-DD") from exc
        settings["initial_start"] = first_day.date()
    if "parameters" in config:
        names = config["parameters"]
        if not isinstance(names, list) or not names:
            raise UpdateError("configuration parameters must be a non-empty list")
        bad = [n for n in names if n not in PARAMETERS]
        if bad:
            raise UpdateError(f"unknown parameters {bad}")
        if len(set(names)) != len(names):
            raise UpdateError("configuration parameters contains duplicates")
        settings["parameters"] = names
    if "keep_versions" in config:
        keep = config["keep_versions"]
        if isinstance(keep, bool) or not isinstance(keep, int) or keep < 1:
            raise UpdateError("configuration keep_versions must be 1 or more")
        settings["keep_versions"] = keep
    if "build_sqlite" in config:
        if not isinstance(config["build_sqlite"], bool):
            raise UpdateError("configuration build_sqlite must be true or false")
        settings["build_sqlite"] = config["build_sqlite"]
    return settings


# ---------------------------------------------------------
# Request and retrieval
# ---------------------------------------------------------


def build_url(place, parameters, community, start, end, api_url=API_URL):
    query = {
        "parameters": ",".join(parameters),
        "community": community,
        "longitude": place["lon"],
        "latitude": place["lat"],
        "start": ymd(start),
        "end": ymd(end),
        "format": "JSON",
        "time-standard": TIME_STANDARD,
    }
    return f"{api_url}?{urllib.parse.urlencode(query, safe=',')}"


def http_fetch(url, timeout=120, attempts=3, pause=5.0):
    """Return (http_status, body bytes). Retries timeouts and 5xx/429 only."""
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == attempts:
                return exc.code, exc.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if attempt == attempts:
                raise UpdateError(f"request failed: {exc}") from exc
        time.sleep(pause * attempt)
    raise UpdateError("request failed")


def year_chunks(start, end):
    """Split a range by calendar year, so each response reports its own sources."""
    chunks = []
    while start <= end:
        stop = min(end, date(start.year, 12, 31))
        chunks.append((start, stop))
        start = stop + timedelta(days=1)
    return chunks


# ---------------------------------------------------------
# Validation of one API response
# ---------------------------------------------------------


def validate_response(payload, place, parameters, start, end):
    """Return a list of problems; an empty list means the response is valid."""
    problems = []
    if not isinstance(payload, dict):
        return ["response is not a JSON object"]
    header = payload.get("header")
    values = (payload.get("properties") or {}).get("parameter")
    described = payload.get("parameters")
    geometry = payload.get("geometry") or {}
    if not isinstance(header, dict):
        problems.append("header missing")
    if not isinstance(values, dict):
        problems.append("properties.parameter missing")
    if not isinstance(described, dict):
        problems.append("parameters (units) block missing")
    if problems:
        return problems

    if header.get("fill_value") != FILL_VALUE:
        problems.append(f"fill_value is {header.get('fill_value')!r}, not -999.0")
    if header.get("time_standard") != TIME_STANDARD:
        problems.append(f"time_standard is {header.get('time_standard')!r}")
    if not (header.get("api") or {}).get("version"):
        problems.append("api.version missing")
    if not header.get("sources"):
        problems.append("sources missing")
    if header.get("start") != ymd(start) or header.get("end") != ymd(end):
        problems.append(
            f"header range {header.get('start')}..{header.get('end')} does not "
            f"match the request {ymd(start)}..{ymd(end)}"
        )

    coordinates = geometry.get("coordinates") or []
    if geometry.get("type") != "Point" or len(coordinates) < 2:
        problems.append("geometry is not a point")
    elif (
        abs(coordinates[0] - place["lon"]) > COORDINATE_TOLERANCE
        or abs(coordinates[1] - place["lat"]) > COORDINATE_TOLERANCE
    ):
        problems.append(
            f"returned point {coordinates[:2]} is not the requested "
            f"({place['lon']}, {place['lat']})"
        )

    expected_days = [
        ymd(start + timedelta(days=i)) for i in range((end - start).days + 1)
    ]
    for name in parameters:
        source_unit, bounds = PARAMETERS[name][1], PARAMETERS[name][4]
        if name not in values:
            problems.append(f"{name}: parameter missing from the response")
            continue
        unit = (described.get(name) or {}).get("units")
        if unit != source_unit:
            problems.append(f"{name}: unit {unit!r}, expected {source_unit!r}")
        series = values[name]
        if not isinstance(series, dict) or list(series) != expected_days:
            problems.append(f"{name}: dates do not match the requested days")
            continue
        for day, value in series.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                problems.append(f"{name} {day}: value {value!r} is not a number")
            elif not math.isfinite(value):
                problems.append(f"{name} {day}: value is not finite")
            elif value != FILL_VALUE and not bounds[0] <= value <= bounds[1]:
                problems.append(f"{name} {day}: {value} outside {bounds}")
    unexpected = sorted(set(values) - set(parameters))
    if unexpected:
        problems.append(f"unexpected parameters {unexpected}")
    return problems


def response_rows(payload, place, parameters, community, retrieved_at):
    """Tidy rows from a validated response. Fill values become unavailable."""
    header = payload["header"]
    lon, lat = payload["geometry"]["coordinates"][:2]
    sources = sorted(header["sources"])
    provisional = bool(PROVISIONAL_SOURCES & set(sources))
    rows = []
    for name in parameters:
        for day, value in payload["properties"]["parameter"][name].items():
            missing = value == FILL_VALUE
            rows.append(
                {
                    "place": place["place"],
                    "query_lat": place["lat"],
                    "query_lon": place["lon"],
                    "grid_lat": lat,
                    "grid_lon": lon,
                    "parameter": name,
                    "date": f"{day[:4]}-{day[4:6]}-{day[6:]}",
                    "value": None if missing else float(value),
                    "status": "unavailable" if missing else "available",
                    "reason": "source_fill_value" if missing else None,
                    "unit": PARAMETERS[name][2],
                    "source_unit": PARAMETERS[name][1],
                    "community": community,
                    "api_version": header["api"]["version"],
                    "sources": ";".join(sources),
                    "time_standard": header["time_standard"],
                    "provisional": provisional,
                    "retrieved_at": retrieved_at,
                }
            )
    return rows


# ---------------------------------------------------------
# Local store: immutable versions and a current pointer
# ---------------------------------------------------------


def key_of(row):
    return (row["place"], row["parameter"], row["date"])


def read_pointer(store):
    path = Path(store) / "current.json"
    return json.loads(path.read_text()) if path.exists() else None


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return value


def write_rows(path, rows):
    with open(path, "w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(COLUMNS)
        for row in rows:
            writer.writerow(_cell(row[c]) for c in COLUMNS)
        handle.flush()
        os.fsync(handle.fileno())


def read_rows(path):
    floats = ("query_lat", "query_lon", "grid_lat", "grid_lon")
    rows = []
    with open(path, newline="") as handle:
        for row in csv.DictReader(handle):
            for name in floats:
                row[name] = float(row[name])
            row["value"] = float(row["value"]) if row["value"] != "" else None
            row["reason"] = row["reason"] or None
            row["provisional"] = row["provisional"] == "true"
            rows.append(row)
    return rows


def read_current(store):
    """Rows of the last validated dataset version ([] before the first load)."""
    pointer = read_pointer(store)
    if pointer is None:
        return []
    return read_rows(Path(store) / pointer["data_path"])


def watermarks(rows, parameters):
    """Latest date with an available value, per parameter (None if none)."""
    latest = {name: None for name in parameters}
    for row in rows:
        name = row["parameter"]
        if name in latest and row["status"] == "available":
            if latest[name] is None or row["date"] > latest[name]:
                latest[name] = row["date"]
    return latest


def merge(existing, incoming, parameters, refresh_days=0):
    """Combine validated rows without duplicates (key: place, parameter, date).

    - Days after a parameter's newest available value are not stored: NASA has
      not published them yet, so they are requested again on the next run.
    - Days at or before the stored watermark are already validated and are
      left alone, unless they fall inside the refresh window, where a changed
      value replaces the stored one and is counted as a revision. A changed
      value outside the window is kept as stored and counted as
      ``revision_ignored`` (first 50 keys listed), never silently dropped.
    """
    merged = {key_of(row): row for row in existing}
    if len(merged) != len(existing):
        raise UpdateError("the validated dataset contains duplicate keys")
    incoming_keys = [key_of(row) for row in incoming]
    if len(set(incoming_keys)) != len(incoming_keys):
        raise UpdateError("the retrieved data contains duplicate observations")

    stored_through = watermarks(existing, parameters)
    published_through = watermarks(list(existing) + list(incoming), parameters)
    refresh_from = {
        name: mark
        and (date.fromisoformat(mark) - timedelta(days=refresh_days)).isoformat()
        for name, mark in stored_through.items()
    }
    counts = {
        "fetched": len(incoming),
        "new": 0,
        "duplicates_skipped": 0,
        "revised": 0,
        "not_yet_published": 0,
        "unavailable_stored": 0,
        "revision_ignored": 0,
        "revision_ignored_keys": [],
    }
    for row in incoming:
        name = row["parameter"]
        limit = published_through[name]
        if limit is None or row["date"] > limit:
            counts["not_yet_published"] += 1
            continue
        key = key_of(row)
        old = merged.get(key)
        if old is None:
            counts["new"] += 1
            counts["unavailable_stored"] += row["status"] == "unavailable"
            merged[key] = row
        elif old["value"] == row["value"] and old["status"] == row["status"]:
            counts["duplicates_skipped"] += 1
        elif refresh_days and row["date"] > refresh_from[name]:
            counts["revised"] += 1
            merged[key] = row
        else:
            # validated earlier and outside the refresh window: keep as stored,
            # but record that the provider now reports something different so
            # an operator can decide to run with --refresh-days.
            counts["revision_ignored"] += 1
            if len(counts["revision_ignored_keys"]) < 50:
                counts["revision_ignored_keys"].append(list(key))
    rows = sorted(merged.values(), key=key_of)
    return rows, counts


def publish(store, rows, parameters, run_id, request_floor, build_sqlite=False):
    """Write a new immutable version, verify it, then switch the pointer.

    ``build_sqlite`` (off by default) also builds the version's read-only
    SQLite file (``src/mcp/nasa_power_sqlite.py``) in the staging folder, so
    the version appears with it or not at all.
    """
    store = Path(store)
    marks = watermarks(rows, parameters)
    newest = max(m for m in marks.values() if m).replace("-", "")
    version = f"nasa-power-daily-{newest}-{run_id}"
    staging = store / "staging" / version
    staging.mkdir(parents=True, exist_ok=False)
    data_path = staging / DATA_FILE
    write_rows(data_path, rows)

    # verify what is on disk before anyone can read it
    written = read_rows(data_path)
    if len(written) != len(rows) or len({key_of(r) for r in written}) != len(rows):
        raise UpdateError("written dataset failed the row and duplicate check")
    digest = sha256_bytes(data_path.read_bytes())
    if build_sqlite:
        from src.mcp import nasa_power_sqlite

        try:
            nasa_power_sqlite.build_sqlite(
                data_path, version, expected_rows=len(rows), expected_sha256=digest
            )
        except (nasa_power_sqlite.SqliteBuildError, OSError, sqlite3.Error) as exc:
            raise UpdateError(f"the SQLite file could not be built: {exc}") from exc

    final = store / "versions" / version
    final.parent.mkdir(parents=True, exist_ok=True)
    os.replace(staging, final)
    pointer = {
        "dataset_version": version,
        "data_path": f"versions/{version}/{DATA_FILE}",
        "sha256": digest,
        "rows": len(rows),
        "latest_validated_date": marks,
        "request_floor": request_floor,
        "published_at": utc_now(),
        "run_id": run_id,
    }
    temporary = store / "current.json.tmp"
    temporary.write_text(json.dumps(pointer, indent=2) + "\n")
    os.replace(temporary, store / "current.json")
    return pointer


def prune_versions(store, keep):
    """Delete all but the newest ``keep`` versions and return the removed names.

    The version ``current.json`` points to is never deleted. Versions are
    ordered by the run id at the end of their name, which is a UTC timestamp.
    """
    if isinstance(keep, bool) or not isinstance(keep, int) or keep < 1:
        raise ValueError("keep must be a whole number of 1 or more")
    store = Path(store)
    current = read_pointer(store)["dataset_version"]
    versions = sorted(
        (p for p in (store / "versions").iterdir() if p.is_dir()),
        key=lambda p: p.name.rsplit("-", 1)[-1],
    )
    removed = []
    for path in versions[: max(0, len(versions) - keep)]:
        if path.name != current:
            shutil.rmtree(path)
            removed.append(path.name)
    return removed


# ---------------------------------------------------------
# One update run
# ---------------------------------------------------------


def plan_range(marks, floor, end, refresh_days):
    """Days to request: from the day after the oldest watermark in ``marks``.

    Called once per community group with that group's parameters only.

    A parameter with no validated value yet (NASA publishes some parameters
    months later than others) is requested from the floor, the first day the
    store was initialised with.
    """
    starts = [
        date.fromisoformat(mark) + timedelta(days=1) if mark else floor
        for mark in marks.values()
    ]
    start = max(floor, min(starts) - timedelta(days=refresh_days))
    return (start, end) if start <= end else None


def run_update(
    store=DEFAULT_STORE,
    places_file=DEFAULT_PLACES,
    parameters=None,
    initial_start=None,
    end=None,
    refresh_days=0,
    fetch=http_fetch,
    api_url=API_URL,
    pause=1.0,
    keep_versions=None,
    build_sqlite=False,
):
    """Run one update and return its run record (also written to runs/).

    ``build_sqlite`` (off by default) also builds the read-only SQLite file of
    a newly published version (``python -m src.mcp.nasa_power_sqlite build``
    does the same for a version that is already published).

    ``keep_versions`` (optional) removes the oldest published versions after a
    successful publication, keeping that many; by default every version stays.
    """
    store = Path(store)
    parameters = list(parameters or PARAMETERS)
    unknown = [p for p in parameters if p not in PARAMETERS]
    if unknown:
        raise UpdateError(f"unknown parameters {unknown}")
    if keep_versions is not None and (
        isinstance(keep_versions, bool)
        or not isinstance(keep_versions, int)
        or keep_versions < 1
    ):
        raise UpdateError("keep_versions must be a whole number of 1 or more")
    end = end or (datetime.now(timezone.utc).date() - timedelta(days=1))
    run_id = datetime.now(timezone.utc).strftime("r%Y%m%dT%H%M%S%fZ")
    before = read_pointer(store)
    record = {
        "run_id": run_id,
        "task": "01A-99",
        "started_at": utc_now(),
        "source": {
            "name": SOURCE_NAME,
            "endpoint": api_url,
            "time_standard": TIME_STANDARD,
            "format": "JSON",
        },
        "parameters": {p: PARAMETERS[p][0] for p in parameters},
        "refresh_days": refresh_days,
        "previous_version": before and before["dataset_version"],
        "requests": [],
        "validation_status": "not_run",
        "outcome": "failed",
    }
    store.mkdir(parents=True, exist_ok=True)
    lock = store / "update.lock"
    owns_lock = False
    try:
        try:
            descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise UpdateError("another update is running (update.lock exists)")
        owns_lock = True
        os.write(descriptor, f"{run_id} pid {os.getpid()}\n".encode())
        os.close(descriptor)

        places = read_places(places_file)
        existing = read_current(store)
        marks = watermarks(existing, parameters)
        record["latest_validated_date_before"] = marks
        record["places"] = len(places)
        if before is not None:
            floor = date.fromisoformat(before["request_floor"])
            if initial_start not in (None, floor):
                raise UpdateError(f"the store was initialised from {floor}")
        elif initial_start is None:
            raise UpdateError("first run: pass --initial-start YYYYMMDD")
        else:
            floor = initial_start
        groups = {}
        for name in parameters:
            groups.setdefault(PARAMETERS[name][0], []).append(name)
        # Each community group (one request each) asks only for the days its
        # own parameters lack, so a group that is current is not re-fetched
        # while another group's parameters are still months behind.
        windows = {}
        for community, names in sorted(groups.items()):
            window = plan_range(
                {name: marks[name] for name in names}, floor, end, refresh_days
            )
            if window is not None:
                windows[community] = window
        if not windows:
            record.update(outcome="no_update", reason="already up to date")
            return record
        record["requested_range"] = {
            "start": ymd(min(w[0] for w in windows.values())),
            "end": ymd(max(w[1] for w in windows.values())),
        }
        record["requested_range_by_community"] = {
            c: {"start": ymd(w[0]), "end": ymd(w[1])} for c, w in windows.items()
        }

        incoming, failures = [], 0
        for place in places:
            for community, names in sorted(groups.items()):
                if community not in windows:
                    continue
                for start, stop in year_chunks(*windows[community]):
                    url = build_url(place, names, community, start, stop, api_url)
                    retrieved_at = utc_now()
                    status, body = fetch(url)
                    entry = {
                        "place": place["place"],
                        "url": url,
                        "community": community,
                        "parameters": names,
                        "start": ymd(start),
                        "end": ymd(stop),
                        "retrieved_at": retrieved_at,
                        "http_status": status,
                        "bytes": len(body),
                        "sha256": sha256_bytes(body),
                    }
                    record["requests"].append(entry)
                    if status != 200:
                        problems = [f"HTTP {status}"]
                    else:
                        try:
                            payload = json.loads(body)
                        except ValueError:
                            payload, problems = None, ["response is not JSON"]
                        else:
                            problems = validate_response(
                                payload, place, names, start, stop
                            )
                    entry["validation"] = "failed" if problems else "passed"
                    entry["problems"] = problems[:20]
                    if problems:
                        failures += 1
                        continue
                    header = payload["header"]
                    entry["api_version"] = header["api"]["version"]
                    entry["sources"] = header["sources"]
                    incoming += response_rows(
                        payload, place, names, community, retrieved_at
                    )
                    if pause:
                        time.sleep(pause)
        if failures:
            record["validation_status"] = "failed"
            total = len(record["requests"])
            raise UpdateError(f"{failures} of {total} responses failed validation")
        record["validation_status"] = "passed"

        rows, counts = merge(existing, incoming, parameters, refresh_days)
        record["counts"] = counts
        if counts["new"] == 0 and counts["revised"] == 0:
            record.update(
                outcome="no_update",
                reason="the API has published no new values since the last update",
            )
            return record
        pointer = publish(
            store,
            rows,
            parameters,
            run_id,
            floor.isoformat(),
            build_sqlite=build_sqlite,
        )
        record.update(
            outcome="published",
            new_version=pointer["dataset_version"],
            dataset_sha256=pointer["sha256"],
            dataset_rows=pointer["rows"],
            latest_validated_date_after=pointer["latest_validated_date"],
        )
        if keep_versions is not None:
            # the new version is already published; a failed clean-up must not
            # turn a successful update into a failed one
            try:
                record["versions_removed"] = prune_versions(store, keep_versions)
            except OSError as exc:
                record["prune_error"] = repr(exc)
        return record
    except UpdateError as exc:
        record.update(outcome="failed", reason=str(exc))
        return record
    except Exception as exc:  # publish is atomic, so the dataset is untouched
        record.update(outcome="failed", reason=f"unexpected error: {exc!r}")
        return record
    finally:
        if owns_lock:
            shutil.rmtree(store / "staging", ignore_errors=True)
            lock.unlink(missing_ok=True)
        after = read_pointer(store)
        record["current_version"] = after and after["dataset_version"]
        record["finished_at"] = utc_now()
        runs = store / "runs"
        runs.mkdir(parents=True, exist_ok=True)
        (runs / f"{run_id}.json").write_text(json.dumps(record, indent=2) + "\n")


# ---------------------------------------------------------
# ADR-0002 output records
# ---------------------------------------------------------


def to_output_record(row, dataset_version):
    """One stored row as an ADR-0002 record (docs/adr/0002-generic-output-schema.md).

    resolution_arcsec is the coarser axis of the source grid (see PARAMETERS):
    3600 for the solar parameters, 2250 for the MERRA-2 meteorology and soil
    parameters whose cells are 0.5 by 0.625 degrees.
    """
    from src.schema.output_record import FIELDS, SCHEMA_VERSION

    slug = "".join(c if c.isalnum() else "-" for c in row["place"]).strip("-").lower()
    record = {name: None for name in FIELDS}
    record.update(
        schema_version=SCHEMA_VERSION,
        record_id=f"power:{row['parameter']}:{slug}:{row['date']}",
        record_kind="point_value",
        source_id="nasa_power",
        source_version=row["api_version"],
        source_product=(
            f"POWER Daily API; sources {row['sources']}; community {row['community']}"
        ),
        dataset_version=dataset_version,
        retrieved_at=row["retrieved_at"],
        layer=row["parameter"],
        variable_name=f"{row['parameter']} ({row['place']})",
        value=row["value"],
        unit=row["unit"],
        source_unit=row["source_unit"],
        status=row["status"],
        reason=row["reason"],
        geometry_type="point",
        query_lat=row["query_lat"],
        query_lon=row["query_lon"],
        data_basis="grid_cell",
        resolution_arcsec=PARAMETERS[row["parameter"]][3],
        temporal_interpretation=(
            "recent_provisional" if row["provisional"] else "historical_dated"
        ),
        temporal_resolution="daily",
        period_start=row["date"],
        period_end=row["date"],
        time_standard=row["time_standard"],
        provisional=row["provisional"],
    )
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, metavar="FILE")
    parser.add_argument("--store", type=Path)
    parser.add_argument("--places", type=Path)
    parser.add_argument("--initial-start", type=parse_ymd, metavar="YYYYMMDD")
    parser.add_argument("--end", type=parse_ymd, metavar="YYYYMMDD")
    parser.add_argument("--refresh-days", type=int, default=0)
    parser.add_argument("--parameters", nargs="+", metavar="NAME")
    parser.add_argument("--keep-versions", type=positive_int, metavar="N")
    parser.add_argument("--api-url", default=API_URL)
    parser.add_argument(
        "--build-sqlite",
        action="store_true",
        help="also build the read-only SQLite file of a newly published version "
        "(or set build_sqlite to true in the configuration file)",
    )
    args = parser.parse_args(argv)

    try:
        # a value given on the command line wins over the configuration file
        settings = load_config(args.config) if args.config else {}
        keep_versions = args.keep_versions
        if keep_versions is None:
            keep_versions = settings.get("keep_versions")
        record = run_update(
            store=args.store or settings.get("store", DEFAULT_STORE),
            places_file=args.places or settings.get("places", DEFAULT_PLACES),
            parameters=args.parameters or settings.get("parameters"),
            initial_start=args.initial_start or settings.get("initial_start"),
            end=args.end,
            refresh_days=args.refresh_days,
            api_url=args.api_url,
            keep_versions=keep_versions,
            build_sqlite=args.build_sqlite or settings.get("build_sqlite") is True,
        )
    except UpdateError as exc:
        print("FAILED:", exc)
        return 1
    print(f"run {record['run_id']}: {record['outcome']}")
    for key in ("reason", "requested_range", "counts", "new_version"):
        if key in record:
            print(f"  {key}: {record[key]}")
    print(f"  current version: {record['current_version']}")
    return 0 if record["outcome"] in ("published", "no_update") else 1


if __name__ == "__main__":
    sys.exit(main())
