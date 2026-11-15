"""The place codes in the SQLite store's ``places`` table.

The store builder (``src/mcp/store_tables.py``) copies the code columns of
the place list into the ``places`` table of every store it builds. These
tests build the real store and read the table. The codes are stored only: no
lookup selects them, so serving from SQLite gives the same results.
"""

import csv
import inspect
import json
import shutil
import sqlite3

import pytest

from src.mcp import nasa_power_sqlite as nsqlite
from src.mcp import place_codes as codes
from src.mcp import store_tables
from src.mcp.nasa_power_data import load_pointer
from tests.unit.test_nasa_power_analysis import build_store

ROWS = codes.read_place_codes()
ORIGINAL = [
    "place",
    "place_key",
    "preset",
    "query_lat",
    "query_lon",
    "nasa_power_rows",
    "nasa_roster_order",
    "gsa_roster_order",
    "gsa_record_number",
]


def _build(tmp_path, sources=None):
    """Build the store of a small NASA POWER data file; return (path, manifest)."""

    store = build_store(tmp_path)
    pointer = load_pointer(store)
    data_path = store / pointer["data_path"]
    manifest = nsqlite.build_sqlite(
        data_path, pointer["dataset_version"], sources=sources
    )
    return nsqlite.sqlite_path(data_path), manifest


def _places(path, where="1 = 1"):
    connection = sqlite3.connect(path)
    try:
        connection.row_factory = sqlite3.Row
        return [
            dict(row)
            for row in connection.execute(
                f"SELECT * FROM places WHERE {where} ORDER BY nasa_roster_order, place"
            )
        ]
    finally:
        connection.close()


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    folder = tmp_path_factory.mktemp("store")
    yield _build(folder)
    shutil.rmtree(folder, ignore_errors=True)


@pytest.fixture(autouse=True)
def no_store_left_behind(tmp_path):
    """The CI sandbox has little temporary space: delete each test's stores."""

    yield
    shutil.rmtree(tmp_path, ignore_errors=True)


def test_the_built_store_carries_the_codes_of_every_place(built):
    path, manifest = built
    rows = _places(path, "nasa_roster_order IS NOT NULL")
    assert list(rows[0]) == [*ORIGINAL, *codes.CODE_COLUMNS]
    assert [row["place"] for row in rows] == [row["place"] for row in ROWS]
    for stored, row in zip(rows, ROWS):
        for column in codes.CODE_COLUMNS:
            assert stored[column] == row[column], (row["place"], column)
    assert codes.problems(rows) == []
    assert len({row["geonames_id"] for row in rows}) == 26
    report = manifest["sources"]["nasa_places"]["place_codes"]
    assert report == {"stored": True, "places": 26, "reason": None}
    assert "_rows" not in manifest["sources"]["nasa_places"]


def test_codes_can_be_queried_in_the_store(built):
    path, _ = built
    assert [r["place"] for r in _places(path, "place_id = 'geonames:3117735'")] == [
        "Madrid, Spain"
    ]
    assert len(_places(path, "subdivision_iso = 'US-VA'")) == 10
    assert len(_places(path, "country_iso3 = 'CHL'")) == 2
    assert [r["place"] for r in _places(path, "match_note <> ''")] == [
        "Fairfax, VA (GMU)",
        "Calama, Chile (Atacama)",
    ]


def test_the_original_columns_are_what_they_were(built):
    """The first nine columns hold the roster values, as before the codes."""

    path, _ = built
    for order, (stored, row) in enumerate(
        zip(_places(path, "nasa_roster_order IS NOT NULL"), ROWS), 1
    ):
        assert stored["place_key"] == row["place"].strip().casefold()
        assert (stored["query_lat"], stored["query_lon"]) == (
            row["query_lat"],
            row["query_lon"],
        )
        assert stored["preset"] == row["preset"]
        assert stored["nasa_roster_order"] == stored["gsa_roster_order"] == order


def test_the_table_checksum_covers_the_codes(built):
    path, manifest = built
    connection = sqlite3.connect(path)
    try:
        before = store_tables.table_checksum(connection, "places")
        assert before == manifest["tables"]["places"]
        connection.execute(
            "UPDATE places SET country_iso3 = 'XXX' WHERE place = 'Madrid, Spain'"
        )
        assert store_tables.table_checksum(connection, "places") != before
    finally:
        connection.close()


def _roster(tmp_path, change):
    """A copy of the place list with ``change(header, rows)`` applied."""

    with codes.DEFAULT_PLACES.open(newline="", encoding="utf-8") as handle:
        table = list(csv.reader(handle))
    header, rows = change(table[0], table[1:])
    path = tmp_path / "places.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows([header, *rows])
    return path


def test_a_roster_without_codes_builds_a_store_with_empty_codes(tmp_path):
    plain = _roster(tmp_path, lambda h, rows: (h[:4], [r[:4] for r in rows]))
    path, manifest = _build(tmp_path / "store", {"nasa_places": plain})
    rows = _places(path, "nasa_roster_order IS NOT NULL")
    assert len(rows) == 26
    assert all(row[c] is None for row in rows for c in codes.CODE_COLUMNS)
    entry = manifest["sources"]["nasa_places"]
    assert entry["stored"] is True  # the roster itself is still stored
    assert entry["place_codes"] == {
        "stored": False,
        "places": 0,
        "reason": "the roster has no code columns",
    }


def test_invalid_or_partial_codes_never_reach_the_store(tmp_path):
    def wrong_country(header, rows):
        column = header.index("country_iso3")
        rows[17][column] = "ES"  # not three letters
        return header, rows

    path, manifest = _build(
        tmp_path / "a", {"nasa_places": _roster(tmp_path, wrong_country)}
    )
    report = manifest["sources"]["nasa_places"]["place_codes"]
    assert report["stored"] is False and "country_iso3" in report["reason"]
    assert all(row[c] is None for row in _places(path) for c in codes.CODE_COLUMNS)

    (tmp_path / "b").mkdir()
    partial = _roster(tmp_path / "b", lambda h, rows: (h[:6], [r[:6] for r in rows]))
    path, manifest = _build(tmp_path / "c", {"nasa_places": partial})
    report = manifest["sources"]["nasa_places"]["place_codes"]
    assert report == {
        "stored": False,
        "places": 0,
        "reason": "the roster has only some of the code columns",
    }
    assert all(row["place_id"] is None for row in _places(path))


def test_a_place_outside_the_roster_has_no_codes(built):
    path, _ = built
    connection = sqlite3.connect(path)
    try:
        connection.execute(
            "INSERT INTO places (place, place_key, nasa_power_rows) "
            "VALUES ('Elsewhere', 'elsewhere', 1)"
        )
        row = connection.execute(
            "SELECT place_id, country_iso3 FROM places WHERE place = 'Elsewhere'"
        ).fetchone()
    finally:
        connection.rollback()
        connection.close()
    assert row == (None, None)


def test_no_lookup_of_the_store_reads_a_code_column():
    """The codes are stored only: the readers name none of them."""

    source = inspect.getsource(store_tables)
    reading = source[
        source.index(
            "# -------------------------------------------------------------------- reading"
        ) :
    ]
    for column in codes.CODE_COLUMNS:
        assert column not in reading, column
    assert "place_codes" not in reading


def test_serving_from_the_store_gives_the_same_place_list(tmp_path, monkeypatch):
    """With the SQLite store on, the roster served is still the 26 labels."""

    from src.mcp import nasa_power_index as nindex
    from src.mcp.nasa_power_data import list_places

    store = build_store(tmp_path)
    pointer = load_pointer(store)
    nsqlite.build_sqlite(store / pointer["data_path"], pointer["dataset_version"])
    monkeypatch.setenv("NASA_POWER_STORE", str(store))
    monkeypatch.delenv("NASA_POWER_PLACES", raising=False)
    labels = [row["place"] for row in ROWS]
    try:
        monkeypatch.setenv(nsqlite.SQLITE_ENV, "on")
        nsqlite.close_sqlite()
        nindex.clear_index()
        served = store_tables.nasa_roster_places(codes.DEFAULT_PLACES)
        assert served == labels
        assert json.dumps(served) == json.dumps(labels)
        assert set(list_places()) <= set(labels)
    finally:
        nsqlite.close_sqlite()
        nindex.clear_index()


def test_a_refused_roster_stores_no_codes(tmp_path):
    """A roster the file reader refuses (a place listed twice) stores nothing."""

    twice = _roster(tmp_path, lambda h, rows: (h, [*rows, rows[0]]))
    path, manifest = _build(tmp_path / "store", {"nasa_places": twice})
    entry = manifest["sources"]["nasa_places"]
    assert entry["stored"] is False
    assert entry["place_codes"] == {
        "stored": False,
        "places": 0,
        "reason": "the roster was not stored",
    }
    assert "_rows" not in entry
    assert all(row["place_id"] is None for row in _places(path))


@pytest.mark.parametrize(
    "column, value, reason",
    [
        ("country_iso3", "DEU", "ES/DEU is not a listed country"),
        ("subdivision_iso", "ES-ZZZ", "ES-ZZZ is not a listed subdivision of ESP"),
        ("subdivision_iso", "ES-M", "ES-M is not a listed subdivision of ESP"),
        ("admin1_geonames", "ES.07", "ES.07 is not the GeoNames division of ES-MD"),
    ],
)
def test_well_formed_but_wrong_codes_never_reach_the_store(
    tmp_path, column, value, reason
):
    """Madrid with Germany's code has the right shape and the wrong meaning."""

    def wrong(header, rows):
        madrid = next(row for row in rows if row[0] == "Madrid, Spain")
        madrid[header.index(column)] = value
        return header, rows

    roster = _roster(tmp_path, wrong)
    assert codes.problems(codes.read_place_codes(roster)) == []  # shape is fine
    path, manifest = _build(tmp_path / "store", {"nasa_places": roster})
    report = manifest["sources"]["nasa_places"]["place_codes"]
    assert report["stored"] is False and report["places"] == 0
    assert reason in report["reason"]
    assert all(row["place_id"] is None for row in _places(path))


def test_unreadable_area_list_stores_no_codes(tmp_path, monkeypatch):
    monkeypatch.setattr(codes, "DEFAULT_AREAS", tmp_path / "missing.csv")
    path, manifest = _build(tmp_path / "store")
    report = manifest["sources"]["nasa_places"]["place_codes"]
    assert report == {
        "stored": False,
        "places": 0,
        "reason": "the list of countries and subdivisions is unreadable",
    }
    assert all(row["place_id"] is None for row in _places(path))
