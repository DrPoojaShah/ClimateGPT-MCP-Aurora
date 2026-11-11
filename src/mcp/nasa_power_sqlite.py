"""One SQLite store per published data version (draft card after 01A-219).

01A-219 keeps an index of the published CSV in the memory of every server
process: about 5.5 s to build and about 50 MiB more peak memory per process,
and both grow with every place, year and parameter. This module stores the
same rows in one SQLite file per published store version, built once, and
lets the server read that file instead.

* **One file per version, all datasets.**
  ``versions/<version>/nasa_power_daily.sqlite`` sits beside the published
  ``nasa_power_daily.csv``. It holds the NASA POWER rows (``nasa_power_daily``:
  every CSV column as text, in file order (``row_number``), with an index on
  ``(place, parameter, date)``) and every other dataset the MCP server reads
  (``src/mcp/store_tables.py``): the GSA PVOUT records and values, one shared
  ``places`` table and the provenance manifests. ``store_meta`` records the
  dataset version, the SHA-256 of each source file, and a row count and
  SHA-256 for every table. A manifest beside the file
  (``nasa_power_daily.sqlite.json``) records the same facts plus the SHA-256
  and size of the SQLite file itself.
* **Built once, never edited.** :func:`build_sqlite` writes a temporary file,
  checks it and renames it into place, so a reader never sees a half-built
  file. A published file is replaced as a whole or not at all: if a forced
  rebuild fails, the previous file and its manifest stay in place.
* **Read-only.** The server opens the file with ``mode=ro&immutable=1``; it
  cannot write to it and takes no lock, so the store folder can be mounted
  read-only and shared by any number of server processes.
* **Same rows, same answers.** :func:`matching_rows` returns exactly the rows,
  in file order and as the same string dictionaries, that the in-memory index
  and the old ``csv.DictReader`` scan return for the same filter.
* **Behind a setting.** ``NASA_POWER_SQLITE=on`` (or ``1``, ``true``,
  ``yes``) turns it on; it is off by default. ``NASA_POWER_INDEX=off`` still
  restores the old scan for every call and takes precedence.
* **Fallback.** If the SQLite file of the current version is missing, was
  built for another version or another CSV, is older than a change to the
  CSV (size or modification time), cannot be opened, or fails during
  a query, this module returns ``None`` and the caller uses the in-memory
  index (01A-219) exactly as before. The reason is logged once and counted in
  :func:`sqlite_stats`.
* **New versions without a restart.** Every call resolves the current data
  file and looks for the SQLite file beside it; a new version is a new file,
  so it is opened on the next call and the previous one is closed.

Only the Python standard library is used (``sqlite3``), so the builder runs on
any Python 3.11 or later without the server's dependencies::

    python -m src.mcp.nasa_power_sqlite build  --store <store folder>
    python -m src.mcp.nasa_power_sqlite verify --store <store folder>
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import os
import sqlite3
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import quote

SQLITE_ENV = "NASA_POWER_SQLITE"
SCHEMA_VERSION = "2"
TABLE = "nasa_power_daily"
ROW_COLUMN = "row_number"
INDEX_NAME = "nasa_power_daily_place_parameter_date"
INDEX_COLUMNS = ("place", "parameter", "date")
_ON = {"1", "on", "true", "yes"}
_REQUIRED_COLUMNS = ("place", "parameter", "date", "value")
_BATCH = 50_000

log = logging.getLogger(__name__)


class SqliteBuildError(Exception):
    """The SQLite file was not built; nothing was published."""


class SqliteStoreMismatch(Exception):
    """A SQLite file does not belong to the current published data file."""


def sqlite_enabled(environ=None) -> bool:
    """True only when ``NASA_POWER_SQLITE`` turns the SQLite reader on."""

    environ = os.environ if environ is None else environ
    return environ.get(SQLITE_ENV, "").strip().lower() in _ON


def sqlite_path(data_path: Path) -> Path:
    """The SQLite file of one published data file (same folder, ``.sqlite``)."""

    return Path(data_path).with_suffix(".sqlite")


def manifest_path(sqlite_file: Path) -> Path:
    """The manifest written beside a SQLite file."""

    return Path(str(sqlite_file) + ".json")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _quoted(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _check_layout(fieldnames: list[str]) -> None:
    """Refuse the layouts the in-memory index refuses, plus SQLite clashes."""

    lowered = [name.lower() for name in fieldnames]
    if len(set(fieldnames)) != len(fieldnames):
        raise SqliteBuildError("the data file has a duplicate column")
    if not set(_REQUIRED_COLUMNS) <= set(fieldnames):
        raise SqliteBuildError(
            "the data file lacks one of the columns place, parameter, date, value"
        )
    # SQLite column names are case-insensitive and row_number is ours.
    if len(set(lowered)) != len(lowered) or ROW_COLUMN in lowered:
        raise SqliteBuildError(
            "the data file has column names SQLite cannot keep apart"
        )


def _read_rows(reader, width: int, counter: list[int]):
    for row in reader:
        if len(row) != width:
            if not row:  # csv.DictReader skips blank lines too
                continue
            raise SqliteBuildError(
                "data row %d has %d fields, expected %d"
                % (counter[0] + 1, len(row), width)
            )
        counter[0] += 1
        yield (counter[0], *row)


def _publish_pair(
    temporary: Path, out_path: Path, manifest_temporary: Path, manifest_file: Path
) -> None:
    """Rename the new SQLite file and its manifest into place, as a pair.

    If either rename fails, the pair that was there before (a forced rebuild)
    is put back, so a working SQLite file is never lost; with nothing there
    before, nothing is left. The previous pair is kept as hard links while
    the renames run.
    """

    kept: list[tuple[Path, Path]] = []
    try:
        for current in (out_path, manifest_file):
            if current.exists():
                backup = current.with_name(f"{current.name}.old-{os.getpid()}")
                backup.unlink(missing_ok=True)
                os.link(current, backup)
                kept.append((backup, current))
        try:
            os.replace(temporary, out_path)
            os.replace(manifest_temporary, manifest_file)
        except BaseException:
            had = {current for _, current in kept}
            for backup, current in kept:
                os.replace(backup, current)
            for current in (out_path, manifest_file):
                if current not in had:
                    current.unlink(missing_ok=True)
            raise
    finally:
        for backup, _ in kept:
            backup.unlink(missing_ok=True)


def build_sqlite(
    data_path: Path,
    dataset_version: str,
    out_path: Path | None = None,
    expected_rows: int | None = None,
    expected_sha256: str | None = None,
    overwrite: bool = False,
    sources: dict | None = None,
) -> dict:
    """Build the SQLite file of one published CSV and return its manifest.

    The GSA, places and manifest tables are built from the files the server
    reads now (``store_tables.default_sources``); ``sources`` replaces any of
    them by name.

    ``expected_rows`` and ``expected_sha256`` (from ``current.json``) are
    checked against the CSV when given. The file is written under a temporary
    name, checked, then renamed to ``out_path`` (default: beside the CSV), so
    it appears complete or not at all. Raises :class:`SqliteBuildError` when
    the CSV layout cannot be reproduced exactly or a check fails, and
    ``OSError``/``csv.Error``/``UnicodeDecodeError`` for read errors.
    """

    data_path = Path(data_path)
    out_path = sqlite_path(data_path) if out_path is None else Path(out_path)
    if out_path.exists() and not overwrite:
        raise SqliteBuildError(f"{out_path} already exists (use --force to rebuild)")

    started = time.perf_counter()
    before = data_path.stat()
    csv_sha256 = file_sha256(data_path)
    if expected_sha256 is not None and csv_sha256 != expected_sha256:
        raise SqliteBuildError(
            "the data file's SHA-256 is not the one recorded in current.json"
        )

    temporary = out_path.with_name(f"{out_path.name}.tmp-{os.getpid()}")
    manifest_file = manifest_path(out_path)
    manifest_temporary = manifest_file.with_name(
        f"{manifest_file.name}.tmp-{os.getpid()}"
    )
    temporary.unlink(missing_ok=True)
    connection = None
    try:
        with data_path.open(newline="", encoding="utf-8") as handle:
            reader = csv.reader(handle)
            try:
                fieldnames = next(reader)
            except StopIteration:
                raise SqliteBuildError("the data file is empty") from None
            _check_layout(fieldnames)
            columns = ", ".join(f"{_quoted(name)} TEXT NOT NULL" for name in fieldnames)
            marks = ", ".join("?" * (len(fieldnames) + 1))

            connection = sqlite3.connect(temporary, isolation_level=None)
            connection.execute("PRAGMA journal_mode = OFF")
            connection.execute("PRAGMA synchronous = OFF")
            connection.execute("PRAGMA locking_mode = EXCLUSIVE")
            connection.execute("BEGIN")
            connection.execute(
                f"CREATE TABLE {TABLE} ({ROW_COLUMN} INTEGER PRIMARY KEY, {columns})"
            )
            counter = [0]
            rows = _read_rows(reader, len(fieldnames), counter)
            insert = f"INSERT INTO {TABLE} VALUES ({marks})"
            while True:
                batch = [row for _, row in zip(range(_BATCH), rows)]
                if not batch:
                    break
                connection.executemany(insert, batch)
            row_count = counter[0]

        if expected_rows is not None and row_count != expected_rows:
            raise SqliteBuildError(
                "the data file has %d rows, current.json records %d"
                % (row_count, expected_rows)
            )
        after = data_path.stat()
        if (after.st_size, after.st_mtime_ns) != (before.st_size, before.st_mtime_ns):
            raise SqliteBuildError("the data file changed while it was being read")

        connection.execute(
            "CREATE INDEX %s ON %s (%s)"
            % (INDEX_NAME, TABLE, ", ".join(_quoted(c) for c in INDEX_COLUMNS))
        )
        from src.mcp import store_tables

        extra = store_tables.add_tables(connection, TABLE, sources)
        place_count = connection.execute(
            "SELECT count(*) FROM places WHERE nasa_power_rows = 1"
        ).fetchone()[0]
        tables = {
            name: store_tables.table_checksum(connection, name)
            for name in store_tables.all_tables(TABLE)
        }
        if tables[TABLE]["rows"] != row_count:
            raise SqliteBuildError(
                "SQLite holds %d rows, the data file has %d"
                % (tables[TABLE]["rows"], row_count)
            )
        parameter_count = connection.execute(
            f'SELECT count(DISTINCT "parameter") FROM {TABLE}'
        ).fetchone()[0]
        meta = {
            "schema_version": SCHEMA_VERSION,
            "dataset_version": str(dataset_version),
            "source_csv": data_path.name,
            "source_csv_bytes": before.st_size,
            "source_csv_mtime_ns": before.st_mtime_ns,
            "source_csv_sha256": csv_sha256,
            "rows": row_count,
            "places": place_count,
            "parameters": parameter_count,
            "columns": list(fieldnames),
            "index": {"name": INDEX_NAME, "columns": list(INDEX_COLUMNS)},
            "tables": tables,
            "sources": extra["sources"],
            "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "sqlite_library_version": sqlite3.sqlite_version,
        }
        connection.execute(
            "CREATE TABLE store_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) "
            "WITHOUT ROWID"
        )
        connection.executemany(
            "INSERT INTO store_meta VALUES (?, ?)",
            [(key, json.dumps(value)) for key, value in meta.items()],
        )
        connection.execute("COMMIT")
        connection.execute("ANALYZE")

        stored = connection.execute(f"SELECT count(*) FROM {TABLE}").fetchone()[0]
        if stored != row_count:
            raise SqliteBuildError(
                "SQLite holds %d rows, the data file has %d" % (stored, row_count)
            )
        if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise SqliteBuildError("the SQLite integrity check failed")
        connection.close()
        connection = None

        manifest = {
            **meta,
            "sqlite_file": out_path.name,
            "sqlite_bytes": temporary.stat().st_size,
            "sqlite_sha256": file_sha256(temporary),
            "build_seconds": round(time.perf_counter() - started, 2),
        }
        # The manifest is written before anything is published, so a failure
        # to write it leaves the folder as it was.
        manifest_temporary.write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        _publish_pair(temporary, out_path, manifest_temporary, manifest_file)
    except BaseException:
        if connection is not None:
            connection.close()
        temporary.unlink(missing_ok=True)
        manifest_temporary.unlink(missing_ok=True)
        raise
    return manifest


# ---------------------------------------------------------------- read-only use


class SqliteStore:
    """Read-only view of the SQLite file of one published data file."""

    def __init__(self, path: Path, connection: sqlite3.Connection, meta: dict):
        self.path = path
        self.meta = meta
        self.fieldnames = tuple(meta["columns"])
        self.rows = meta["rows"]
        self._connection = connection
        self._select = "SELECT %s FROM %s" % (
            ", ".join(_quoted(name) for name in self.fieldnames),
            TABLE,
        )

    @classmethod
    def open(
        cls,
        path: Path,
        dataset_version: str | None = None,
        csv_bytes: int | None = None,
        csv_mtime_ns: int | None = None,
    ) -> "SqliteStore":
        """Open one SQLite file read-only and check whose data it holds.

        Raises ``sqlite3.Error`` if it is not a readable database of this
        layout and :class:`SqliteStoreMismatch` if it was built for another
        dataset version, or a CSV of another size or modification time (the
        same test of "unchanged" as the in-memory index applies).
        """

        uri = "file:%s?mode=ro&immutable=1" % quote(str(Path(path).resolve()))
        connection = sqlite3.connect(uri, uri=True, check_same_thread=False)
        try:
            connection.execute("PRAGMA query_only = ON")
            meta = {
                key: json.loads(value)
                for key, value in connection.execute(
                    "SELECT key, value FROM store_meta"
                )
            }
            if meta.get("schema_version") != SCHEMA_VERSION:
                raise SqliteStoreMismatch("unknown SQLite store layout")
            columns = meta.get("columns")
            if (
                not isinstance(columns, list)
                or not isinstance(meta.get("rows"), int)
                or not isinstance(meta.get("tables"), dict)
                or not isinstance(meta.get("sources"), dict)
            ):
                raise SqliteStoreMismatch("incomplete SQLite store metadata")
            if (
                dataset_version is not None
                and meta.get("dataset_version") != dataset_version
            ):
                raise SqliteStoreMismatch("built for another dataset version")
            if csv_bytes is not None and meta.get("source_csv_bytes") != csv_bytes:
                raise SqliteStoreMismatch("built from another data file")
            if (
                csv_mtime_ns is not None
                and meta.get("source_csv_mtime_ns") != csv_mtime_ns
            ):
                raise SqliteStoreMismatch(
                    "data file changed since the SQLite file was built"
                )
            present = [
                row[1] for row in connection.execute(f"PRAGMA table_info({TABLE})")
            ]
            if present != [ROW_COLUMN, *columns]:
                raise SqliteStoreMismatch("table columns differ from the metadata")
            indexed = [
                row[2] for row in connection.execute(f"PRAGMA index_info({INDEX_NAME})")
            ]
            if tuple(indexed) != INDEX_COLUMNS:
                raise SqliteStoreMismatch("the place, parameter, date index is missing")
        except (json.JSONDecodeError, TypeError) as exc:
            connection.close()
            raise SqliteStoreMismatch("unreadable SQLite store metadata") from exc
        except BaseException:
            connection.close()
            raise
        return cls(Path(path), connection, meta)

    def close(self) -> None:
        self._connection.close()

    @property
    def connection(self) -> sqlite3.Connection:
        return self._connection

    def places(self) -> tuple[str, ...]:
        """Sorted non-empty place names of the NASA POWER rows."""

        return tuple(
            sorted(
                place
                for (place,) in self._connection.execute(
                    "SELECT place FROM places WHERE nasa_power_rows = 1"
                )
                if place
            )
        )

    def matching_rows(
        self, place: str, codes: Iterable[str], first: str, last: str
    ) -> list[dict[str, str]]:
        """Rows with this place, one of these parameters and first <= date <= last.

        The same rows, in the same file order and as the same string
        dictionaries, that the in-memory index and the old scan select. Text
        is compared byte by byte (SQLite's BINARY collation on UTF-8), which
        orders strings exactly as Python compares them.
        """

        codes = sorted(set(codes))
        if not codes:
            return []
        query = (
            f'{self._select} WHERE "place" = ? AND "parameter" IN '
            f'({", ".join("?" * len(codes))}) AND "date" >= ? AND "date" <= ? '
            f"ORDER BY {ROW_COLUMN}"
        )
        fieldnames = self.fieldnames
        return [
            dict(zip(fieldnames, row))
            for row in self._connection.execute(query, (place, *codes, first, last))
        ]

    def query_plan(self, codes: int = 1) -> list[str]:
        """How SQLite answers a tool query (shows the index is used)."""

        query = (
            f'EXPLAIN QUERY PLAN {self._select} WHERE "place" = ? AND "parameter" '
            f'IN ({", ".join("?" * codes)}) AND "date" >= ? AND "date" <= ? '
            f"ORDER BY {ROW_COLUMN}"
        )
        arguments = ("", *[""] * codes, "", "")
        return [row[3] for row in self._connection.execute(query, arguments)]


# One open file at a time: a published version replaces the previous one.
_LOCK = LOCK = threading.RLock()
_OPEN: dict[tuple, SqliteStore] = {}
_WARNED: set[tuple] = set()
_STATS: dict[str, Any] = {
    "opens": 0,
    "served": 0,
    "served_by": {},
    "fallbacks": 0,
    "reasons": {},
}


def _fallback(key: tuple, reason: str, close: bool = True) -> None:
    # Whatever was open belongs to another version or is no longer usable.
    # Closing it lets a pruned version's disk space be reclaimed. (A source
    # file that differs from the stored one leaves the store open: its other
    # tables are still right.)
    if close:
        _close_all()
    _STATS["fallbacks"] += 1
    _STATS["reasons"][reason] = _STATS["reasons"].get(reason, 0) + 1
    if (key, reason) not in _WARNED:
        if len(_WARNED) > 64:
            _WARNED.clear()
        _WARNED.add((key, reason))
        log.warning(
            "NASA POWER SQLite store not used (%s); using the file readers: %s",
            reason,
            key[1] if len(key) > 1 else key,
        )


def note_fallback(key: tuple, reason: str, close: bool = False) -> None:
    """Count (and log once) a lookup the file readers answer instead."""

    with _LOCK:
        _fallback(key, reason, close)


def note_served(kind: str) -> None:
    """Count one lookup answered from the SQLite store (``nasa``, ``gsa``...)."""

    with _LOCK:
        _STATS["served"] += 1
        _STATS["served_by"][kind] = _STATS["served_by"].get(kind, 0) + 1


def current_store(data_path: Path, dataset_version: str) -> "SqliteStore | None":
    """The open SQLite store of this data file version, or None (fallback)."""

    with _LOCK:
        return _current(data_path, dataset_version)


def _close_all() -> None:
    for store in _OPEN.values():
        try:
            store.close()
        except sqlite3.Error:
            pass
    _OPEN.clear()


def _current(data_path: Path, dataset_version: str) -> SqliteStore | None:
    """The open SQLite file of this data file version, or None (fallback)."""

    path = sqlite_path(data_path)
    try:
        stat = path.stat()
    except OSError:
        _fallback((str(dataset_version), str(path)), "no SQLite file for this version")
        return None
    try:
        csv_stat = Path(data_path).stat()
        csv_bytes = csv_stat.st_size
    except OSError:
        _fallback((str(dataset_version), str(path)), "data file not readable")
        return None
    key = (
        str(dataset_version),
        str(path.resolve()),
        stat.st_size,
        stat.st_mtime_ns,
        stat.st_ino,
        csv_bytes,
        csv_stat.st_mtime_ns,
        csv_stat.st_ino,
    )
    store = _OPEN.get(key)
    if store is not None:
        return store
    try:
        store = SqliteStore.open(
            path, str(dataset_version), csv_bytes, csv_stat.st_mtime_ns
        )
    except SqliteStoreMismatch as exc:
        _fallback(key, str(exc))
        return None
    except sqlite3.Error:
        _fallback(key, "SQLite file could not be opened")
        return None
    _close_all()
    _OPEN[key] = store
    _STATS["opens"] += 1
    return store


def matching_rows(
    data_path: Path,
    dataset_version: str,
    place: str,
    codes: Iterable[str],
    first: str,
    last: str,
) -> list[dict[str, str]] | None:
    """Rows from the SQLite file of this version, or None to use the index."""

    with _LOCK:
        store = _current(data_path, dataset_version)
        if store is None:
            return None
        try:
            rows = store.matching_rows(place, codes, first, last)
        except sqlite3.Error:
            _fallback((str(dataset_version), str(store.path)), "SQLite query failed")
            return None
        note_served("nasa")
        return rows


def places(data_path: Path, dataset_version: str) -> tuple[str, ...] | None:
    """Place names from the SQLite file of this version, or None (fallback)."""

    with _LOCK:
        store = _current(data_path, dataset_version)
        if store is None:
            return None
        try:
            names = store.places()
        except sqlite3.Error:
            _fallback((str(dataset_version), str(store.path)), "SQLite query failed")
            return None
        if not names:
            return None
        note_served("places")
        return names


def close_sqlite() -> None:
    """Close the open SQLite file and reset the counters (tests, benchmarks)."""

    with _LOCK:
        _close_all()
        _WARNED.clear()
        _STATS.update(opens=0, served=0, served_by={}, fallbacks=0, reasons={})
        from src.mcp import store_tables

        store_tables.clear_hashes()


def sqlite_stats() -> dict[str, Any]:
    """How often SQLite was opened, used and passed over in this process."""

    with _LOCK:
        return {
            "opens": _STATS["opens"],
            "served": _STATS["served"],
            "served_by": dict(_STATS["served_by"]),
            "fallbacks": _STATS["fallbacks"],
            "reasons": dict(_STATS["reasons"]),
            "open_files": len(_OPEN),
        }


# ------------------------------------------------------------------ verification


def verify_sqlite(data_path: Path, dataset_version: str | None = None) -> dict:
    """Compare a SQLite file with its CSV, row by row, and return a report.

    Checks the recorded dataset version, the CSV's SHA-256 and row count, the
    SQLite file's SHA-256 against the manifest, the index, that every stored
    NASA POWER row equals the CSV row at the same position, that every table
    still has its recorded row count and SHA-256, and that the GSA, roster and
    manifest files the server would read now are the ones stored (a file left
    out when the store was built is reported with its reason and is not a
    failure). ``report["ok"]`` is True only if every check passed.
    """

    from src.mcp import store_tables

    data_path = Path(data_path)
    path = sqlite_path(data_path)
    checks: dict[str, bool] = {}
    report: dict[str, Any] = {"sqlite_file": str(path), "checks": checks}
    store = SqliteStore.open(path)
    try:
        meta = store.meta
        report["dataset_version"] = meta.get("dataset_version")
        report["rows"] = meta.get("rows")
        checks["dataset_version"] = (
            dataset_version is None or meta.get("dataset_version") == dataset_version
        )
        checks["csv_bytes"] = meta.get("source_csv_bytes") == data_path.stat().st_size
        # The server serves the file only while the CSV keeps the modification
        # time it had at the build (copy stores with their timestamps).
        checks["csv_modification_time"] = (
            meta.get("source_csv_mtime_ns") == data_path.stat().st_mtime_ns
        )
        checks["csv_sha256"] = meta.get("source_csv_sha256") == file_sha256(data_path)
        try:
            manifest = json.loads(manifest_path(path).read_text(encoding="utf-8"))
            checks["manifest_sqlite_sha256"] = manifest.get(
                "sqlite_sha256"
            ) == file_sha256(path)
            checks["manifest_rows"] = manifest.get("rows") == meta.get("rows")
        except (OSError, json.JSONDecodeError):
            checks["manifest_sqlite_sha256"] = checks["manifest_rows"] = False
        report["query_plan"] = store.query_plan()
        checks["index_used"] = any(INDEX_NAME in step for step in report["query_plan"])

        cursor = store._connection.execute(f"{store._select} ORDER BY {ROW_COLUMN}")
        compared, same = 0, True
        with data_path.open(newline="", encoding="utf-8") as handle:
            reader = csv.reader(handle)
            header = next(reader, None)
            same = header == list(store.fieldnames)
            for row in reader:
                if not row:
                    continue
                stored = cursor.fetchone()
                compared += 1
                if stored is None or tuple(row) != stored:
                    same = False
                    break
            if same and cursor.fetchone() is not None:
                same = False
        report["rows_compared"] = compared
        report["tables"] = {}
        for name, recorded in meta["tables"].items():
            found = store_tables.table_checksum(store.connection, name)
            report["tables"][name] = {**found, "as_recorded": found == recorded}
        checks["table_checksums"] = set(report["tables"]) == set(
            store_tables.all_tables(TABLE)
        ) and all(table["as_recorded"] for table in report["tables"].values())
        current = store_tables.default_sources()
        report["sources"] = {
            name: {
                "file": entry.get("file"),
                "stored": bool(entry.get("stored")),
                "reason": entry.get("reason"),
                "same_as_current_file": store_tables._same_file(
                    store, name, current.get(name)
                ),
            }
            for name, entry in meta["sources"].items()
        }
        checks["stored_sources_current"] = all(
            source["same_as_current_file"]
            for source in report["sources"].values()
            if source["stored"]
        )
        checks["rows_identical"] = same
        checks["row_count"] = same and compared == meta.get("rows")
    finally:
        store.close()
    report["ok"] = all(checks.values())
    return report


# -------------------------------------------------------------------------- CLI


def _pointer(store: Path) -> dict:
    pointer = json.loads((store / "current.json").read_text(encoding="utf-8"))
    for key in ("data_path", "dataset_version"):
        if key not in pointer:
            raise SqliteBuildError(f"current.json has no {key}")
    return pointer


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Build or verify the SQLite store of the current published "
        "data version (the version current.json points to). It holds the NASA "
        "POWER rows and the GSA, place and manifest files the server reads "
        "(GSA_RECORDS_PATH, GSA_PLACES_PATH and NASA_POWER_PLACES are honoured)."
    )
    parser.add_argument("command", choices=("build", "verify"))
    parser.add_argument(
        "--store",
        type=Path,
        required=True,
        help="store folder that holds current.json and versions/",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="build: replace an existing SQLite file of this version",
    )
    args = parser.parse_args(argv)

    try:
        pointer = _pointer(args.store)
        data_path = args.store / pointer["data_path"]
        if args.command == "build":
            result = build_sqlite(
                data_path,
                pointer["dataset_version"],
                expected_rows=pointer.get("rows"),
                expected_sha256=pointer.get("sha256"),
                overwrite=args.force,
            )
        else:
            result = verify_sqlite(data_path, pointer["dataset_version"])
    except (
        SqliteBuildError,
        SqliteStoreMismatch,
        OSError,
        csv.Error,
        UnicodeDecodeError,
        json.JSONDecodeError,
        sqlite3.Error,
    ) as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
