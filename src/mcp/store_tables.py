"""The other datasets in the SQLite store: GSA PVOUT, places and manifests.

``src/mcp/nasa_power_sqlite.py`` builds one SQLite file per published data
version and puts the NASA POWER rows in it. This module adds, to the same
file, every other dataset the MCP server reads from flat files:

==========================  =================================================
Table                       Built from
==========================  =================================================
``gsa_records``             the GSA PVOUT records JSON the server would serve
                            (``GSA_RECORDS_PATH``, else
                            ``data/processed/gsa_pvout_records.json``, else the
                            validated snapshot): one row per record, unchanged
``gsa_pilot_values``        ``data/processed/pilot_pvout_values.csv`` (the
                            legacy GSA PVOUT values), every column as text
``places``                  the one shared place table: every place of the
                            NASA POWER data file, the NASA POWER roster
                            (``data/processed/pilot_locations.csv``) and the
                            GSA roster (``pilot-places.csv``), with the GSA
                            record each GSA place resolves to and the standard
                            place codes of the roster (GeoNames ID, ISO 3166;
                            stored, read by no lookup)
``provenance_manifests``    ``docs/provenance/gsa_manifest.json`` and
                            ``processed_manifest.json``, as text
==========================  =================================================

``store_meta`` records, for every table, its row count and a SHA-256 of its
rows (``tables``), and for every source file its size and SHA-256
(``sources``).

**Reading.** With ``NASA_POWER_SQLITE=on`` the GSA lookups and the NASA POWER
place roster are answered from these tables. A table is used only while the
file the server would otherwise read is byte-for-byte the file the table was
built from (same size and SHA-256; the hash of a file is computed once and
remembered until the file changes). Otherwise :data:`MISS` is returned and the
file reader answers exactly as before, so results never differ. Lookups use
the same matching rules as the file readers (``strip().casefold()`` on names,
roster order, first match).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sqlite3
from pathlib import Path
from typing import Any

MISS = object()  # "not answered from SQLite: use the file reader"


class _Miss(Exception):
    """This lookup is left to the file reader; the message says why."""


GSA_RECORDS = "gsa_records"
GSA_PILOT_VALUES = "gsa_pilot_values"
PLACES = "places"
MANIFESTS = "provenance_manifests"
ROW_COLUMN = "row_number"
_REPO_ROOT = Path(__file__).resolve().parents[2]
_PROCESSED_MANIFEST = _REPO_ROOT / "docs/provenance/processed_manifest.json"
# Problems a file reader can meet in a source file. The builder leaves such a
# source out, so the file reader keeps reporting the problem itself.
_SOURCE_ERRORS = (
    OSError,
    csv.Error,
    UnicodeError,
    KeyError,
    TypeError,
    ValueError,
    AttributeError,
    RuntimeError,
)


def _quoted(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def default_sources() -> dict[str, Path | None]:
    """The files the server reads now (same rules and settings as the server)."""

    from src.mcp import gsa_pilot_data as gsa
    from src.mcp import nasa_power_data as nasa

    return {
        "gsa_records": gsa.resolve_records_path(),
        "gsa_places": gsa.pilot_places_path(),
        "gsa_pilot_values": gsa._DEFAULT_DATA_PATH,
        "gsa_manifest": gsa._MANIFEST_PATH,
        "processed_manifest": _PROCESSED_MANIFEST,
        "nasa_places": Path(os.environ.get("NASA_POWER_PLACES", nasa.DEFAULT_PLACES)),
    }


# ------------------------------------------------------------------- building


def table_checksum(connection: sqlite3.Connection, table: str) -> dict:
    """Row count and SHA-256 of one table's rows, in primary-key order.

    Each row is hashed as one line of compact JSON (a list of its values).
    """

    key = [row[1] for row in connection.execute(f"PRAGMA table_info({table})")]
    primary = [
        row[1]
        for row in sorted(
            (r for r in connection.execute(f"PRAGMA table_info({table})") if r[5]),
            key=lambda r: r[5],
        )
    ]
    order = ", ".join(_quoted(name) for name in (primary or key))
    digest = hashlib.sha256()
    rows = 0
    dumps = json.dumps
    for row in connection.execute(f"SELECT * FROM {table} ORDER BY {order}"):
        digest.update(dumps(row, separators=(",", ":")).encode("ascii"))
        digest.update(b"\n")
        rows += 1
    return {"rows": rows, "sha256": digest.hexdigest()}


def _source_entry(path: Path | None) -> dict:
    entry: dict[str, Any] = {
        "file": None if path is None else Path(path).name,
        "bytes": None,
        "sha256": None,
        "stored": False,
        "reason": None,
    }
    if path is None:
        entry["reason"] = "no such source is configured"
        return entry
    try:
        entry["bytes"] = Path(path).stat().st_size
        entry["sha256"] = _sha256(path)
    except OSError:
        entry["reason"] = "the file could not be read"
    return entry


def _add_manifests(connection, sources, entries) -> None:
    connection.execute(
        f"CREATE TABLE {MANIFESTS} (name TEXT PRIMARY KEY, file_name TEXT NOT NULL, "
        "bytes INTEGER NOT NULL, sha256 TEXT NOT NULL, content TEXT NOT NULL) "
        "WITHOUT ROWID"
    )
    for name in ("gsa_manifest", "processed_manifest"):
        entry = entries[name]
        if entry["sha256"] is None:
            continue
        try:
            content = Path(sources[name]).read_bytes()
            text = content.decode("utf-8")
        except (OSError, UnicodeError):
            entry["reason"] = "the file is not readable UTF-8 text"
            continue
        if hashlib.sha256(content).hexdigest() != entry["sha256"]:
            entry["reason"] = "the file changed while it was being read"
            continue
        connection.execute(
            f"INSERT INTO {MANIFESTS} VALUES (?, ?, ?, ?, ?)",
            (name, entry["file"], entry["bytes"], entry["sha256"], text),
        )
        entry["stored"] = True


def _add_pilot_values(connection, sources, entries) -> None:
    entry = entries["gsa_pilot_values"]
    header: list[str] = []
    rows: list[tuple] = []
    if entry["sha256"] is not None:
        try:
            content = Path(sources["gsa_pilot_values"]).read_bytes()
            if hashlib.sha256(content).hexdigest() != entry["sha256"]:
                raise ValueError("the file changed while it was being read")
            # Read as the file reader does (newline="").
            reader = csv.reader(io.StringIO(content.decode("utf-8"), newline=""))
            header = next(reader, [])
            lowered = [name.lower() for name in header]
            if (
                not header
                or len(set(lowered)) != len(lowered)
                or ROW_COLUMN in lowered
                or "place" not in header
            ):
                raise ValueError("the column names cannot be kept as they are")
            for row in reader:
                if not row:  # csv.DictReader skips blank lines too
                    continue
                if len(row) != len(header):
                    raise ValueError("a row has the wrong number of fields")
                rows.append((len(rows) + 1, *row))
            entry["stored"] = True
        except _SOURCE_ERRORS as exc:
            entry["reason"] = str(exc) or type(exc).__name__
            header, rows = [], []
    columns = "".join(f", {_quoted(name)} TEXT NOT NULL" for name in header)
    connection.execute(
        f"CREATE TABLE {GSA_PILOT_VALUES} ({ROW_COLUMN} INTEGER PRIMARY KEY{columns})"
    )
    if rows:
        marks = ", ".join("?" * (len(header) + 1))
        connection.executemany(f"INSERT INTO {GSA_PILOT_VALUES} VALUES ({marks})", rows)
    entry["columns"] = header


def _gsa_roster(sources, entries):
    """(name, lat text, lon text, preset, record key) of each GSA roster row."""

    entry = entries["gsa_places"]
    if entry["sha256"] is None:
        return None
    try:
        content = Path(sources["gsa_places"]).read_bytes()
        if hashlib.sha256(content).hexdigest() != entry["sha256"]:
            raise ValueError("the file changed while it was being read")
        lines = io.StringIO(content.decode("utf-8"), newline="")
        roster = []
        for row in csv.DictReader(lines):
            # Exactly the conversions of gsa_pilot_data._pilot_places.
            key = (float(row["query_lat"]), float(row["query_lon"]))
            name = row["place"]
            name.strip()
            roster.append(
                (name, row["query_lat"], row["query_lon"], row.get("preset"), key)
            )
        if len({item[0] for item in roster}) != len(roster):
            raise ValueError("a place name is listed twice")
    except _SOURCE_ERRORS as exc:
        entry["reason"] = str(exc) or type(exc).__name__
        return None
    return roster


def _nasa_roster(sources, entries):
    """(name, lat text, lon text, preset) of each NASA POWER roster row.

    When the roster carries the standard place codes (GeoNames, ISO 3166),
    they are read from the same bytes and kept for ``_place_codes``.
    """

    entry = entries["nasa_places"]
    if entry["sha256"] is None:
        return None
    try:
        content = Path(sources["nasa_places"]).read_bytes()
        if hashlib.sha256(content).hexdigest() != entry["sha256"]:
            raise ValueError("the file changed while it was being read")
        lines = io.StringIO(content.decode("utf-8"), newline="")
        rows = [row for row in csv.DictReader(lines) if row.get("place", "").strip()]
        roster = [
            (
                row["place"].strip(),
                row.get("query_lat"),
                row.get("query_lon"),
                row.get("preset"),
            )
            for row in rows
        ]
        entry["_rows"] = rows
        # The conditions under which nasa_power_data.list_places refuses it.
        if not roster or len({item[0] for item in roster}) != len(roster):
            raise ValueError("the roster is empty or lists a place twice")
    except _SOURCE_ERRORS as exc:
        entry["reason"] = str(exc) or type(exc).__name__
        return None
    return roster


def _place_codes(entry, roster_stored: bool) -> dict[str, tuple]:
    """Code columns of each roster place, for the ``places`` table.

    The codes are stored, not used: no lookup of this module selects them
    (docs/design/place-codes-and-scaling.md). ``entry["place_codes"]`` records
    whether they were stored. A roster without code columns (an older or a
    test roster) stores none; codes that are present but not valid
    (``place_codes.problems`` for their form, ``place_codes.area_problems``
    for their meaning) are left out too, with the reason, so a wrong code
    never reaches the store.
    """

    from src.mcp import place_codes

    rows = entry.pop("_rows", None) or []
    report = {"stored": False, "places": 0, "reason": None}
    entry["place_codes"] = report
    if not roster_stored:
        report["reason"] = "the roster was not stored"
        return {}
    present = [c for c in place_codes.CODE_COLUMNS if rows and c in rows[0]]
    if not present:
        report["reason"] = "the roster has no code columns"
        return {}
    if len(present) != len(place_codes.CODE_COLUMNS):
        report["reason"] = "the roster has only some of the code columns"
        return {}
    invalid = place_codes.problems(rows)
    if not invalid:
        # Well-formed is not enough: the codes must be those of the listed
        # countries and subdivisions (data/processed/place_areas.csv).
        try:
            invalid = place_codes.area_problems(rows, place_codes.read_areas())
        except _SOURCE_ERRORS:
            report["reason"] = "the list of countries and subdivisions is unreadable"
            return {}
    if invalid:
        report["reason"] = "the codes are not valid: " + "; ".join(invalid[:3])
        return {}
    report.update(stored=True, places=len(rows))
    return {
        row["place"].strip(): tuple(row[c] for c in place_codes.CODE_COLUMNS)
        for row in rows
    }


def _text(value) -> str | None:
    return value if isinstance(value, str) else None


def add_tables(
    connection: sqlite3.Connection,
    nasa_table: str,
    sources: dict[str, Path | None] | None = None,
) -> dict:
    """Create and fill the GSA, places and manifest tables; return the metadata.

    Runs inside the builder's transaction. ``nasa_table`` is the NASA POWER
    table already filled. A source file that is missing or that the file
    readers would refuse is left out (``stored: false`` and a reason), so the
    file reader keeps answering for it.
    """

    from src.mcp import gsa_pilot_data as gsa

    chosen = default_sources()
    if sources:
        chosen.update(sources)
    entries = {name: _source_entry(path) for name, path in chosen.items()}

    _add_manifests(connection, chosen, entries)
    _add_pilot_values(connection, chosen, entries)

    # GSA records: validated exactly as the file reader validates them.
    connection.execute(
        f"CREATE TABLE {GSA_RECORDS} (record_number INTEGER PRIMARY KEY, "
        "record_kind TEXT, record_id TEXT, area_key TEXT, record_json TEXT NOT NULL)"
    )
    records_entry = entries["gsa_records"]
    points: dict[tuple, int] = {}
    stored_records: list[tuple] = []
    if records_entry["sha256"] is not None:
        try:
            records = gsa.load_records(Path(chosen["gsa_records"]))
            if _sha256(chosen["gsa_records"]) != records_entry["sha256"]:
                raise ValueError("the file changed while it was being read")
            gsa._point_records(records)  # refuses duplicate coordinates
            for number, record in enumerate(records, 1):
                kind = record.get("record_kind")
                area_key = None
                if kind == "point_value":
                    points[(record["query_lat"], record["query_lon"])] = number
                elif kind == "area_statistic":
                    area_key = (record.get("area_name") or "").strip().casefold()
                stored_records.append(
                    (
                        number,
                        _text(kind),
                        _text(record.get("record_id")),
                        area_key,
                        json.dumps(record),
                    )
                )
        except (gsa.RecordsSourceError, *_SOURCE_ERRORS) as exc:
            records_entry["reason"] = str(exc) or type(exc).__name__
            points, stored_records = {}, []

    gsa_roster = _gsa_roster(chosen, entries)
    if stored_records and gsa_roster is not None:
        connection.executemany(
            f"INSERT INTO {GSA_RECORDS} VALUES (?, ?, ?, ?, ?)", stored_records
        )
        records_entry["stored"] = entries["gsa_places"]["stored"] = True
    else:
        # The records are served only together with the roster that names them.
        if stored_records and records_entry["reason"] is None:
            records_entry["reason"] = "the GSA place roster could not be stored"
        if gsa_roster is not None and entries["gsa_places"]["reason"] is None:
            entries["gsa_places"]["reason"] = "the GSA records could not be stored"
        gsa_roster, points = None, {}
    connection.execute(
        f"CREATE INDEX gsa_records_kind_area ON {GSA_RECORDS} (record_kind, area_key)"
    )

    nasa_roster = _nasa_roster(chosen, entries)
    if nasa_roster is not None:
        entries["nasa_places"]["stored"] = True
    codes = _place_codes(entries["nasa_places"], nasa_roster is not None)

    # One shared place table. The last columns are the standard place codes
    # of the roster (GeoNames ID, ISO 3166), NULL for a place without them.
    from src.mcp.place_codes import CODE_COLUMNS

    code_columns = "".join(f", {_quoted(name)} TEXT" for name in CODE_COLUMNS)
    connection.execute(
        f"CREATE TABLE {PLACES} (place TEXT PRIMARY KEY, place_key TEXT NOT NULL, "
        "preset TEXT, query_lat TEXT, query_lon TEXT, "
        "nasa_power_rows INTEGER NOT NULL, nasa_roster_order INTEGER, "
        f"gsa_roster_order INTEGER, gsa_record_number INTEGER{code_columns}) "
        "WITHOUT ROWID"
    )
    places: dict[str, dict] = {}

    def place(name: str) -> dict:
        return places.setdefault(
            name,
            {
                "preset": None,
                "query_lat": None,
                "query_lon": None,
                "nasa_power_rows": 0,
                "nasa_roster_order": None,
                "gsa_roster_order": None,
                "gsa_record_number": None,
            },
        )

    for (name,) in connection.execute(
        f'SELECT DISTINCT "place" FROM {nasa_table} WHERE "place" <> \'\''
    ):
        place(name)["nasa_power_rows"] = 1
    for order, (name, lat, lon, preset) in enumerate(nasa_roster or (), 1):
        row = place(name)
        row.update(nasa_roster_order=order, preset=preset, query_lat=lat, query_lon=lon)
    for order, (name, lat, lon, preset, key) in enumerate(gsa_roster or (), 1):
        row = place(name)
        row.update(
            gsa_roster_order=order,
            preset=preset,
            query_lat=lat,
            query_lon=lon,
            gsa_record_number=points.get(key),
        )
    no_codes = (None,) * len(CODE_COLUMNS)
    marks = ", ".join("?" * (9 + len(CODE_COLUMNS)))
    connection.executemany(
        f"INSERT INTO {PLACES} VALUES ({marks})",
        [
            (
                name,
                name.strip().casefold(),
                _text(row["preset"]),
                _text(row["query_lat"]),
                _text(row["query_lon"]),
                row["nasa_power_rows"],
                row["nasa_roster_order"],
                row["gsa_roster_order"],
                row["gsa_record_number"],
                *codes.get(name, no_codes),
            )
            for name, row in places.items()
        ],
    )
    connection.execute(f"CREATE INDEX places_place_key ON {PLACES} (place_key)")
    return {"sources": entries}


def all_tables(nasa_table: str) -> tuple[str, ...]:
    return (nasa_table, PLACES, GSA_RECORDS, GSA_PILOT_VALUES, MANIFESTS)


# -------------------------------------------------------------------- reading

# SHA-256 of source files already hashed, keyed by path, size, time and inode.
_HASHES: dict[tuple, str] = {}


def _same_file(store, name: str, path: Path | None) -> bool:
    """True if ``path`` is byte-for-byte the file table ``name`` was built from."""

    entry = store.meta.get("sources", {}).get(name)
    if not isinstance(entry, dict) or not entry.get("stored") or path is None:
        return False
    try:
        stat = Path(path).stat()
        if stat.st_size != entry.get("bytes"):
            return False
        key = (str(path), stat.st_size, stat.st_mtime_ns, stat.st_ino)
        digest = _HASHES.get(key)
        if digest is None:
            digest = _sha256(path)
            if len(_HASHES) > 64:
                _HASHES.clear()
            _HASHES[key] = digest
    except OSError:
        return False
    return digest == entry.get("sha256")


def _open_store():
    """The open SQLite store of the current published version, or None."""

    from src.mcp import nasa_power_data as nasa
    from src.mcp import nasa_power_index as nindex
    from src.mcp import nasa_power_sqlite as nsqlite

    if not (nindex.index_enabled() and nsqlite.sqlite_enabled()):
        return None
    try:
        store = nasa.resolve_store()
        pointer = nasa.load_pointer(store)
    except nasa.NasaPowerDataError:
        nsqlite.note_fallback(("-", "no published store"), "no published store")
        return None
    return nsqlite.current_store(
        store / pointer["data_path"], pointer["dataset_version"]
    )


def _gsa_places(connection) -> list[str]:
    return [
        name
        for (name,) in connection.execute(
            f"SELECT place FROM {PLACES} WHERE gsa_record_number IS NOT NULL "
            "ORDER BY gsa_roster_order"
        )
    ]


def _pilot_rows(store) -> list[dict[str, str]]:
    columns = store.meta["sources"]["gsa_pilot_values"]["columns"]
    select = ", ".join(_quoted(name) for name in columns)
    return [
        dict(zip(columns, row))
        for row in store.connection.execute(
            f"SELECT {select} FROM {GSA_PILOT_VALUES} ORDER BY {ROW_COLUMN}"
        )
    ]


def _manifest(store, name: str) -> dict:
    (content,) = store.connection.execute(
        f"SELECT content FROM {MANIFESTS} WHERE name = ?", (name,)
    ).fetchone()
    return json.loads(content)


def _lookup(store, lookup: str, arguments: tuple):
    from src.mcp import gsa_pilot_data as gsa

    connection = store.connection
    records_path = gsa.resolve_records_path()
    if records_path is None:
        # Legacy source: the pilot CSV, and the manifest for a record.
        if lookup not in ("places", "point_record"):
            raise _Miss("no GSA records file is served")
        if not _same_file(store, "gsa_pilot_values", arguments[-1]):
            raise _Miss("GSA files differ from the ones in the SQLite file")
        if lookup == "places":
            return [row["place"] for row in _pilot_rows(store)]
        if not _same_file(store, "gsa_manifest", gsa._MANIFEST_PATH):
            raise _Miss("GSA files differ from the ones in the SQLite file")
        return gsa.legacy_record(
            arguments[0],
            lambda: _pilot_rows(store),
            lambda: _manifest(store, "gsa_manifest"),
        )

    if not _same_file(store, "gsa_records", records_path):
        raise _Miss("GSA files differ from the ones in the SQLite file")
    if lookup in ("places", "point_record") and not _same_file(
        store, "gsa_places", gsa.pilot_places_path()
    ):
        raise _Miss("GSA files differ from the ones in the SQLite file")

    if lookup == "places":
        return _gsa_places(connection)
    if lookup == "point_record":
        found = connection.execute(
            f"SELECT r.record_json FROM {PLACES} p JOIN {GSA_RECORDS} r "
            "ON r.record_number = p.gsa_record_number WHERE p.place_key = ? "
            "ORDER BY p.gsa_roster_order LIMIT 1",
            (arguments[0].strip().casefold(),),
        ).fetchone()
        if found is not None:
            return json.loads(found[0])
        available = ", ".join(_gsa_places(connection))
        raise gsa.PilotLocationError(
            "Place is not in the prepared pilot artifact. "
            f"Available places: {available}"
        )

    names = [
        json.loads(text)["area_name"]
        for (text,) in connection.execute(
            f"SELECT record_json FROM {GSA_RECORDS} WHERE record_kind = "
            "'area_statistic' ORDER BY record_number"
        )
    ]
    names = [name for name in names if name]
    if lookup == "area_names":
        return names
    found = connection.execute(
        f"SELECT record_json FROM {GSA_RECORDS} WHERE record_kind = "
        "'area_statistic' AND area_key = ? ORDER BY record_number LIMIT 1",
        (arguments[0].strip().casefold(),),
    ).fetchone()
    if found is not None:
        return json.loads(found[0])
    available = ", ".join(names) or "none"
    raise gsa.PilotLocationError(
        "Area is not in the prepared processed artifact. "
        f"Available areas: {available}"
    )


def gsa_lookup(lookup: str, *arguments):
    """One GSA lookup from the SQLite store, or :data:`MISS`.

    ``lookup`` is ``places`` (legacy data path), ``point_record`` (place,
    legacy data path), ``area_names`` or ``area_record`` (area name). Raises
    ``PilotLocationError`` for an unknown place or area, as the file readers do.
    """

    from src.mcp import gsa_pilot_data as gsa
    from src.mcp import nasa_power_sqlite as nsqlite

    with nsqlite.LOCK:
        store = _open_store()
        if store is None:
            return MISS
        try:
            found = _lookup(store, lookup, arguments)
        except gsa.PilotLocationError:
            nsqlite.note_served("gsa")
            raise
        except _Miss as miss:
            nsqlite.note_fallback((str(store.path), "gsa"), str(miss))
            return MISS
        except sqlite3.Error:
            nsqlite.note_fallback((str(store.path),), "SQLite query failed", True)
            return MISS
        except _SOURCE_ERRORS:
            # Anything else (stored content the lookup cannot use): the file
            # reader answers, or reports the problem in its own words.
            nsqlite.note_fallback(
                (str(store.path), "gsa"), "GSA tables could not be used"
            )
            return MISS
        nsqlite.note_served("gsa")
        return found


def nasa_roster_places(places_path: Path) -> list[str] | None:
    """The NASA POWER roster's place names from the SQLite store, or None."""

    from src.mcp import nasa_power_sqlite as nsqlite

    with nsqlite.LOCK:
        store = _open_store()
        if store is None:
            return None
        if not _same_file(store, "nasa_places", places_path):
            nsqlite.note_fallback(
                (str(store.path), "roster"),
                "place roster differs from the one in the SQLite file",
            )
            return None
        try:
            names = [
                name
                for (name,) in store.connection.execute(
                    f"SELECT place FROM {PLACES} WHERE nasa_roster_order IS NOT NULL "
                    "ORDER BY nasa_roster_order"
                )
            ]
        except sqlite3.Error:
            nsqlite.note_fallback((str(store.path),), "SQLite query failed", True)
            return None
        nsqlite.note_served("places")
        return names


def clear_hashes() -> None:
    _HASHES.clear()
