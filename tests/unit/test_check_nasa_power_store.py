"""Tests for the NASA POWER store validation script (01A-110).

A small store is built with the fake API of the update-workflow tests. The
script must pass it, and must fail a copy that was damaged in one way. The
checksum of a damaged copy is recomputed, so only the check on the content
can find the fault.
"""

import csv
import json
from datetime import date

import pytest

from scripts.validation import check_nasa_power_store as check
from src.preprocessing import nasa_power_update as npu
from tests.unit.test_nasa_power_update import FakePower

PARAMS = ["T2M", "ALLSKY_SFC_SW_DWN"]
START = date(2026, 9, 1)


@pytest.fixture
def config(tmp_path):
    places = tmp_path / "places.csv"
    places.write_text(
        "place,preset,query_lat,query_lon\n"
        '"Fairfax, VA (GMU)",virginia-cities,38.8304,-77.3078\n'
        '"Reykjavik, Iceland",use-case-cities,64.1466,-21.9426\n'
    )
    store = tmp_path / "store"
    api = FakePower({"T2M": date(2026, 9, 27), "ALLSKY_SFC_SW_DWN": date(2026, 9, 25)})
    record = npu.run_update(
        store=store,
        places_file=places,
        parameters=PARAMS,
        initial_start=START,
        end=date(2026, 9, 30),
        fetch=api,
        pause=0,
    )
    assert record["outcome"] == "published"
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "store": str(store),
                "places": str(places),
                "initial_start": START.isoformat(),
                "parameters": PARAMS,
            }
        )
    )
    return path


def run_check(config, tmp_path):
    out = tmp_path / "evidence.json"
    code = check.main(["--config", str(config), "--out", str(out)])
    return code, json.loads(out.read_text())


def damage(config, change):
    """Apply ``change`` to the stored rows and make the checksum match again."""
    store = npu.load_config(config)["store"]
    pointer = npu.read_pointer(store)
    data_path = store / pointer["data_path"]
    with open(data_path, newline="") as handle:
        rows = list(csv.DictReader(handle))
    rows = change(rows)
    with open(data_path, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=npu.COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    pointer["sha256"] = npu.sha256_bytes(data_path.read_bytes())
    pointer["rows"] = len(rows)
    (store / "current.json").write_text(json.dumps(pointer))


def failed(evidence):
    return {c["check"] for c in evidence["checks"] if not c["passed"]}


def test_a_published_store_passes_every_check(config, tmp_path):
    code, evidence = run_check(config, tmp_path)

    assert code == 0
    assert evidence["result"] == "PASS"
    assert failed(evidence) == set()
    assert evidence["counts"]["places"] == 2
    assert evidence["counts"]["parameters"] == 2
    assert evidence["counts"]["checked_on"] == date.today().isoformat()


def duplicate_row(rows):
    return rows + [rows[0]]


def remove_one_day(rows):
    return rows[:5] + rows[6:]


def change_unit(rows):
    rows[0]["unit"] = "W/m2"
    return rows


def impossible_temperature(rows):
    row = next(r for r in rows if r["parameter"] == "T2M")
    row["value"] = "99"
    return rows


def fill_value_as_value(rows):
    rows[0]["value"] = str(npu.FILL_VALUE)
    return rows


def missing_row_with_a_number(rows):
    rows[0].update(status="unavailable", reason="source_fill_value")
    return rows


@pytest.mark.parametrize(
    "change, expected",
    [
        (duplicate_row, "no duplicate place, parameter and date"),
        (remove_one_day, "every series has no missing or repeated day"),
        (change_unit, "every row has the expected unit and source unit"),
        (impossible_temperature, "every value is inside its physical range"),
        (fill_value_as_value, "the fill value is never stored as a value"),
        (
            missing_row_with_a_number,
            "a missing value is null with a reason, never a number",
        ),
    ],
)
def test_a_damaged_store_fails_the_matching_check(config, tmp_path, change, expected):
    damage(config, change)

    code, evidence = run_check(config, tmp_path)

    assert code == 1
    assert evidence["result"] == "FAIL"
    assert expected in failed(evidence)
    # the checksum was recomputed, so the fault was found in the content
    assert "file checksum equals the recorded checksum" not in failed(evidence)


def test_a_changed_file_fails_the_checksum(config, tmp_path):
    store = npu.load_config(config)["store"]
    data_path = store / npu.read_pointer(store)["data_path"]
    data_path.write_text(data_path.read_text() + "\n")

    code, evidence = run_check(config, tmp_path)

    assert code == 1
    assert "file checksum equals the recorded checksum" in failed(evidence)
