"""The place codes in the SQLite ``places`` table.

``place_codes.add_to_places_table`` copies the code columns of the place list
into a ``places`` table. The first tests use a table with the layout of the
SQLite store of the draft card "Move All MCP Server Data into One Indexed
SQLite Store" (pull request 137). The last test runs only where that store
exists in the checkout: it builds the real store and requires the codes in
it, so the two pull requests can be merged in either order.
"""

import importlib.util
import sqlite3

import pytest

from src.mcp import place_codes as codes

# The CREATE TABLE of src/mcp/store_tables.py in pull request 137.
PLACES_DDL = (
    "CREATE TABLE places (place TEXT PRIMARY KEY, place_key TEXT NOT NULL, "
    "preset TEXT, query_lat TEXT, query_lon TEXT, "
    "nasa_power_rows INTEGER NOT NULL, nasa_roster_order INTEGER, "
    "gsa_roster_order INTEGER, gsa_record_number INTEGER) WITHOUT ROWID"
)
ROWS = codes.read_place_codes()
STORE_EXISTS = importlib.util.find_spec("src.mcp.store_tables") is not None


@pytest.fixture
def connection():
    connection = sqlite3.connect(":memory:")
    connection.execute(PLACES_DDL)
    connection.executemany(
        "INSERT INTO places VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?)",
        [
            (
                row["place"],
                row["place"].strip().casefold(),
                row["preset"],
                row["query_lat"],
                row["query_lon"],
                order,
                order,
                order,
            )
            for order, row in enumerate(ROWS, 1)
        ],
    )
    # A place of the data file that is in no roster keeps NULL codes.
    connection.execute(
        "INSERT INTO places VALUES ('Elsewhere', 'elsewhere', NULL, NULL, NULL, "
        "1, NULL, NULL, NULL)"
    )
    yield connection
    connection.close()


def _table(connection, columns="*"):
    return connection.execute(f"SELECT {columns} FROM places ORDER BY place").fetchall()


def test_codes_are_added_for_every_place(connection):
    before = _table(connection)
    assert codes.add_to_places_table(connection) == 26
    header = [row[1] for row in connection.execute("PRAGMA table_info(places)")]
    assert header[:9] == [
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
    assert tuple(header[9:]) == codes.CODE_COLUMNS
    # The existing columns and rows are unchanged.
    assert [row[:9] for row in _table(connection)] == before
    stored = {
        row[0]: dict(zip(codes.CODE_COLUMNS, row[1:]))
        for row in _table(connection, "place, " + ", ".join(codes.CODE_COLUMNS))
    }
    for row in ROWS:
        assert stored[row["place"]] == {name: row[name] for name in codes.CODE_COLUMNS}
    assert set(stored["Elsewhere"].values()) == {None}


def test_stored_codes_are_valid_and_unique(connection):
    codes.add_to_places_table(connection)
    connection.row_factory = sqlite3.Row
    rows = [
        dict(row)
        for row in connection.execute(
            "SELECT * FROM places WHERE place_id IS NOT NULL ORDER BY nasa_roster_order"
        )
    ]
    assert len(rows) == 26
    assert codes.problems(rows) == []
    assert (
        connection.execute("SELECT count(DISTINCT geonames_id) FROM places").fetchone()[
            0
        ]
        == 26
    )
    madrid = connection.execute(
        "SELECT place FROM places WHERE place_id = 'geonames:3117735'"
    ).fetchall()
    assert [tuple(row) for row in madrid] == [("Madrid, Spain",)]


def test_adding_twice_changes_nothing(connection):
    codes.add_to_places_table(connection)
    first = _table(connection)
    assert codes.add_to_places_table(connection) == 26
    assert _table(connection) == first


def test_a_list_without_codes_adds_nothing(connection, tmp_path):
    plain = tmp_path / "places.csv"
    plain.write_text(
        'place,preset,query_lat,query_lon\n"Richmond, VA",x,37.5407,-77.436\n',
        encoding="utf-8",
    )
    before = _table(connection)
    assert codes.add_to_places_table(connection, plain) == 0
    assert _table(connection) == before
    assert len(list(connection.execute("PRAGMA table_info(places)"))) == 9


def test_invalid_codes_are_not_stored(connection, tmp_path):
    text = codes.DEFAULT_PLACES.read_text(encoding="utf-8")
    broken = tmp_path / "places.csv"
    broken.write_text(text.replace(",ESP,", ",ES,"), encoding="utf-8")
    before = _table(connection)
    with pytest.raises(codes.PlaceCodesError, match="country_iso3"):
        codes.add_to_places_table(connection, broken)
    assert _table(connection) == before
    partial = tmp_path / "partial.csv"
    partial.write_text(
        "place,preset,query_lat,query_lon,place_id\nA,x,1,2,geonames:1\n",
        encoding="utf-8",
    )
    with pytest.raises(codes.PlaceCodesError, match="no code column"):
        codes.add_to_places_table(connection, partial)


def test_table_name_and_layout_are_checked(connection):
    with pytest.raises(codes.PlaceCodesError):
        codes.add_to_places_table(connection, table="places; DROP TABLE places")
    connection.execute("CREATE TABLE other (name TEXT)")
    with pytest.raises(codes.PlaceCodesError, match="no place column"):
        codes.add_to_places_table(connection, table="other")


@pytest.mark.skipif(
    not STORE_EXISTS,
    reason="the SQLite store (pull request 137) is not in this checkout",
)
def test_the_built_sqlite_store_carries_the_codes(tmp_path):
    """Once both pull requests are in one checkout, the real store has the codes.

    If this fails after a merge or rebase, add to ``store_tables.add_tables``,
    after the ``places`` table is filled::

        from src.mcp import place_codes
        place_codes.add_to_places_table(connection, chosen["nasa_places"])
    """

    from src.mcp import nasa_power_sqlite as nsqlite
    from src.mcp.nasa_power_data import load_pointer
    from tests.unit.test_nasa_power_analysis import build_store

    store = build_store(tmp_path)
    pointer = load_pointer(store)
    data_path = store / pointer["data_path"]
    nsqlite.build_sqlite(data_path, pointer["dataset_version"])
    connection = sqlite3.connect(nsqlite.sqlite_path(data_path))
    try:
        connection.row_factory = sqlite3.Row
        rows = [
            dict(row)
            for row in connection.execute(
                "SELECT * FROM places WHERE nasa_roster_order IS NOT NULL "
                "ORDER BY nasa_roster_order"
            )
        ]
    finally:
        connection.close()
    assert [row["place"] for row in rows] == [row["place"] for row in ROWS]
    for stored, row in zip(rows, ROWS):
        for column in codes.CODE_COLUMNS:
            assert stored[column] == row[column], (row["place"], column)
    assert codes.problems(rows) == []
