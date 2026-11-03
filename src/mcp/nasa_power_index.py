"""In-memory index of the published NASA POWER daily store (01A-219).

Before 01A-219 every NASA POWER tool call read the whole published CSV (about
1.7 million rows, about 5.7 s per call on the team VM). This module reads one
published data file once, keeps a compact typed index of it in memory, and
answers each call from that index.

* The index is keyed by the data file's identity: dataset version, resolved
  path, size, modification time and inode. A new published version is a new
  data file (and a new pointer), and a file changed in place has a new size or
  time, so either one is indexed again. Only one index is kept; switching to a
  new version drops the previous one.
* Inside one index, rows are grouped by the stored ``(place, parameter)``
  strings and kept in file order. A row is encoded as three small integer
  codes (date, value, and one tuple of every other column), so the index costs
  a few bytes per row rather than one Python dictionary per row.
* :meth:`StoreIndex.matching_rows` returns exactly the rows, in file order and
  as the same string dictionaries, that ``csv.DictReader`` returned to the old
  readers for the same filter. Callers keep their existing conversion and
  validation code, so answers do not change.
* A data file whose layout the index does not reproduce exactly (a duplicate,
  missing or extra column, or a row with the wrong number of fields) is not
  indexed; the readers then scan the file as before.
* ``NASA_POWER_INDEX=off`` (or ``0``, ``false``, ``no``) turns the index off
  and restores the old scan for every call, for comparison and rollback.

The optional result cache (``NASA_POWER_RESULT_CACHE``, off by default) is a
bounded least-recently-used memo of successful tool results, keyed by data
file identity, tool implementation version and normalised arguments. Errors
are never cached.
"""

from __future__ import annotations

import copy
import csv
import json
import os
import threading
from array import array
from collections import OrderedDict
from operator import itemgetter
from pathlib import Path
from typing import Any, Callable, Iterable

INDEX_ENV = "NASA_POWER_INDEX"
RESULT_CACHE_ENV = "NASA_POWER_RESULT_CACHE"
RESULT_CACHE_MAX = 4096
_OFF = {"0", "off", "false", "no"}
_REQUIRED_COLUMNS = ("place", "parameter", "date", "value")


def index_enabled(environ=None) -> bool:
    """True unless ``NASA_POWER_INDEX`` turns the index off."""

    environ = os.environ if environ is None else environ
    return environ.get(INDEX_ENV, "").strip().lower() not in _OFF


def data_file_identity(data_path: Path, dataset_version: str) -> tuple:
    """Identity of one published data file; raises OSError if it is missing."""

    stat = data_path.stat()
    return (
        str(dataset_version),
        str(data_path.resolve()),
        stat.st_size,
        stat.st_mtime_ns,
        stat.st_ino,
    )


def _compact(values: array, size: int) -> array:
    """The same codes in the smallest unsigned array type that holds them."""

    for typecode in ("B", "H", "I"):
        if size <= 2 ** (8 * array(typecode).itemsize):
            return values if values.typecode == typecode else array(typecode, values)
    return values


class StoreIndex:
    """Rows of one published data file, grouped by place and parameter."""

    def __init__(self, fieldnames, dates, values, rests, codes, groups):
        self.fieldnames = tuple(fieldnames)
        self._date_at = self.fieldnames.index("date")
        self._value_at = self.fieldnames.index("value")
        self._rest_at = tuple(
            position
            for position in range(len(self.fieldnames))
            if position not in (self._date_at, self._value_at)
        )
        self._dates = dates
        self._values = values
        self._rests = rests
        self._date_codes, self._value_codes, self._rest_codes = codes
        self._groups = groups
        self.rows = len(self._date_codes)

    @classmethod
    def build(cls, data_path: Path) -> "StoreIndex | None":
        """Index one data file, or return None if its layout is not plain.

        Read errors (OSError, csv.Error, UnicodeDecodeError) propagate
        unchanged, so callers map them exactly as they mapped a failed scan.
        """

        with data_path.open(newline="", encoding="utf-8") as handle:
            reader = csv.reader(handle)
            try:
                fieldnames = next(reader)
            except StopIteration:
                return None
            width = len(fieldnames)
            if len(set(fieldnames)) != width or not set(_REQUIRED_COLUMNS) <= set(
                fieldnames
            ):
                return None

            date_at = fieldnames.index("date")
            value_at = fieldnames.index("value")
            rest_at = [i for i in range(width) if i not in (date_at, value_at)]
            rest_of = itemgetter(*rest_at)
            place_in_rest = rest_at.index(fieldnames.index("place"))
            parameter_in_rest = rest_at.index(fieldnames.index("parameter"))

            date_codes: dict[str, int] = {}
            value_codes: dict[str, int] = {}
            rest_codes: dict[tuple, int] = {}
            rest_group: list[array] = []
            groups: dict[tuple[str, str], array] = {}
            dates_out, values_out, rests_out = array("I"), array("I"), array("I")
            number = 0

            for row in reader:
                if len(row) != width:
                    if not row:  # csv.DictReader skips blank lines too
                        continue
                    return None

                code = date_codes.get(row[date_at])
                if code is None:
                    code = date_codes[row[date_at]] = len(date_codes)
                dates_out.append(code)

                code = value_codes.get(row[value_at])
                if code is None:
                    code = value_codes[row[value_at]] = len(value_codes)
                values_out.append(code)

                rest = rest_of(row) if len(rest_at) > 1 else (rest_of(row),)
                code = rest_codes.get(rest)
                if code is None:
                    code = rest_codes[rest] = len(rest_codes)
                    key = (rest[place_in_rest], rest[parameter_in_rest])
                    group = groups.get(key)
                    if group is None:
                        group = groups[key] = array("I")
                    rest_group.append(group)
                rests_out.append(code)
                rest_group[code].append(number)
                number += 1

        return cls(
            fieldnames,
            list(date_codes),
            list(value_codes),
            list(rest_codes),
            (
                _compact(dates_out, len(date_codes)),
                _compact(values_out, len(value_codes)),
                _compact(rests_out, len(rest_codes)),
            ),
            groups,
        )

    def places(self) -> tuple[str, ...]:
        """Sorted non-empty place names, as the place list reads them."""

        return tuple(sorted({place for place, _ in self._groups if place}))

    def matching_rows(
        self, place: str, codes: Iterable[str], first: str, last: str
    ) -> list[dict[str, str]]:
        """Rows with this place, one of these parameters and first <= date <= last.

        The same rows, in the same file order and as the same string
        dictionaries, that the old ``csv.DictReader`` scan selected.
        """

        dates, date_codes = self._dates, self._date_codes
        numbers = []
        for code in set(codes):
            for number in self._groups.get((place, code), ()):
                if first <= dates[date_codes[number]] <= last:
                    numbers.append(number)
        numbers.sort()
        return [self._row(number) for number in numbers]

    def _row(self, number: int) -> dict[str, str]:
        fields = [""] * len(self.fieldnames)
        for position, value in zip(
            self._rest_at, self._rests[self._rest_codes[number]]
        ):
            fields[position] = value
        fields[self._date_at] = self._dates[self._date_codes[number]]
        fields[self._value_at] = self._values[self._value_codes[number]]
        return dict(zip(self.fieldnames, fields))

    def memory_bytes(self) -> int:
        """Approximate bytes held by the index (arrays, strings, tuples)."""

        import sys

        total = sum(
            codes.buffer_info()[1] * codes.itemsize
            for codes in (self._date_codes, self._value_codes, self._rest_codes)
        )
        total += sum(g.buffer_info()[1] * g.itemsize for g in self._groups.values())
        total += sum(sys.getsizeof(s) for s in self._dates)
        total += sum(sys.getsizeof(s) for s in self._values)
        seen = set()
        for rest in self._rests:
            total += sys.getsizeof(rest)
            for value in rest:
                if id(value) not in seen:
                    seen.add(id(value))
                    total += sys.getsizeof(value)
        return total


# One index at a time: a published version replaces the previous one.
_UNINDEXABLE = object()
_INDEXES: dict[tuple, Any] = {}
_INDEX_LOCK = threading.Lock()
_STATS = {"builds": 0, "hits": 0}


def get_index(data_path: Path, dataset_version: str) -> StoreIndex | None:
    """The index of this data file version, built on first use.

    Returns None when the file's layout cannot be indexed exactly; the caller
    then scans the file. A read error is raised and nothing is cached, so the
    next call tries again.
    """

    key = data_file_identity(data_path, dataset_version)
    with _INDEX_LOCK:
        index = _INDEXES.get(key)
        if index is None:
            index = StoreIndex.build(data_path)
            if index is None:
                index = _UNINDEXABLE
            _INDEXES.clear()
            _INDEXES[key] = index
            _STATS["builds"] += 1
        else:
            _STATS["hits"] += 1
    return None if index is _UNINDEXABLE else index


def clear_index() -> None:
    """Drop the cached index (tests and benchmarks)."""

    with _INDEX_LOCK:
        _INDEXES.clear()
        _STATS.update(builds=0, hits=0)


def index_stats() -> dict[str, int]:
    """How often an index was built and reused in this process."""

    with _INDEX_LOCK:
        return {**_STATS, "cached_versions": len(_INDEXES)}


# --------------------------------------------------------------- result cache


def result_cache_size(environ=None) -> int:
    """Entries allowed by ``NASA_POWER_RESULT_CACHE``; 0 (the default) is off."""

    environ = os.environ if environ is None else environ
    raw = environ.get(RESULT_CACHE_ENV, "").strip()
    try:
        size = int(raw) if raw else 0
    except ValueError:
        return 0
    return max(0, min(size, RESULT_CACHE_MAX))


def normalised_arguments(arguments: dict[str, Any]) -> str:
    """Canonical JSON of tool arguments; list order is kept (it orders output)."""

    return json.dumps(arguments, sort_keys=True, separators=(",", ":"))


class ResultCache:
    """Bounded LRU memo of successful NASA POWER tool results."""

    def __init__(self):
        self._entries: OrderedDict[tuple, Any] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self.hits = self.misses = 0

    def __len__(self) -> int:
        return len(self._entries)

    def get_or_compute(
        self,
        tool: str,
        tool_version: str,
        arguments: dict[str, Any],
        identity: Callable[[], tuple],
        compute: Callable[[], Any],
        size: int | None = None,
    ) -> Any:
        """Return compute(), memoised when the cache is on.

        ``identity`` returns the current data file identity; it is read before
        and after computing, and the result is stored only if both agree, so a
        version published during the call is never filed under the old one.
        Exceptions from ``compute`` or ``identity`` propagate and are not
        cached.
        """

        size = result_cache_size() if size is None else size
        if size <= 0:
            return compute()

        before = identity()
        key = (tool, tool_version, before, normalised_arguments(arguments))
        with self._lock:
            if key in self._entries:
                self._entries.move_to_end(key)
                self.hits += 1
                return copy.deepcopy(self._entries[key])
            self.misses += 1

        result = compute()
        if identity() == before:
            with self._lock:
                self._entries[key] = copy.deepcopy(result)
                self._entries.move_to_end(key)
                while len(self._entries) > size:
                    self._entries.popitem(last=False)
        return result


RESULT_CACHE = ResultCache()
