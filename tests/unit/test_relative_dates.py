"""Relative-date benchmark questions (draft card, 10 November 2026).

The expected answer of each question is calculated for a run date, so the
tests fix the date. The store is the small one of
test_compute_expected_answers (Fairfax, 2001-2006).
"""

import csv
import datetime as dt
import json

import pytest

from scripts.evaluation import bank_cases
from scripts.evaluation import relative_dates as rd
from tests.unit.test_compute_expected_answers import PLACE, store  # noqa: F401

BANK = bank_cases.BANK
DAILY = rd.DAILY_TOOL


def day(text):
    return dt.date.fromisoformat(text)


# --------------------------------------------------------------------------- #
# What the phrases mean on a given run date
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "run_date, start, end",
    [
        ("2026-11-10", "2026-10-01", "2026-10-31"),
        ("2026-01-15", "2025-12-01", "2025-12-31"),  # across the year boundary
        ("2024-03-31", "2024-02-01", "2024-02-29"),  # leap year
        ("2025-03-01", "2025-02-01", "2025-02-28"),
    ],
)
def test_last_month_is_the_previous_calendar_month(run_date, start, end):
    values = rd.placeholders(day(run_date))
    assert (values["last_month_start"], values["last_month_end"]) == (start, end)


def test_this_year_last_year_and_the_past_30_days():
    values = rd.placeholders(day("2026-11-10"))
    assert (values["this_year"], values["last_year"]) == (2026, 2025)
    assert (values["today"], values["yesterday"]) == ("2026-11-10", "2026-11-09")
    start, end = day(values["past_30_start"]), day(values["past_30_end"])
    # 30 days, the last one the day before the run date.
    assert (start.isoformat(), end.isoformat()) == ("2026-10-11", "2026-11-09")
    assert (end - start).days + 1 == 30
    new_year = rd.placeholders(day("2027-01-01"))
    assert (new_year["this_year"], new_year["last_year"]) == (2027, 2026)
    assert new_year["past_30_start"] == "2026-12-02"


def test_resolve_fills_every_placeholder_and_leaves_the_rest():
    template = [
        {"kind": "nasa_window", "start": "{this_year}-07-01", "above": 1.0},
        {"kind": "nasa_window", "start": "{last_year}-07-01", "end": "{yesterday}"},
    ]
    assert rd.resolve(template, day("2026-11-10")) == [
        {"kind": "nasa_window", "start": "2026-07-01", "above": 1.0},
        {"kind": "nasa_window", "start": "2025-07-01", "end": "2026-11-09"},
    ]
    with pytest.raises(KeyError):
        rd.resolve({"start": "{next_month}"}, day("2026-11-10"))


# --------------------------------------------------------------------------- #
# The committed questions
# --------------------------------------------------------------------------- #


def test_the_benchmark_has_three_questions_for_each_phrase():
    fields, rows = rd.read_template()
    with BANK.open(newline="", encoding="utf-8") as handle:
        bank_fields = csv.DictReader(handle).fieldnames
    assert fields[: len(bank_fields)] == bank_fields
    assert [row["bank_id"] for row in rows] == ["R%03d" % n for n in range(1, 10)]
    phrases = [row["relative_phrase"] for row in rows]
    assert {p: phrases.count(p) for p in rd.PHRASES} == dict.fromkeys(rd.PHRASES, 3)
    with BANK.open(newline="", encoding="utf-8") as handle:
        existing = {row["question"] for row in csv.DictReader(handle)}
    for row in rows:
        assert row["relative_date"] == "yes", row["bank_id"]
        assert row["question"] not in existing
        phrase = row["relative_phrase"].removeprefix("the ")
        assert phrase in row["question"].lower(), row["bank_id"]
        # Every expected answer depends on the run date.
        assert rd.has_placeholder(json.loads(row["answer_spec"])), row["bank_id"]


def test_the_same_questions_resolve_differently_on_different_run_dates():
    _, first = rd.build_bank(day("2026-11-10"))
    _, second = rd.build_bank(day("2027-02-03"))
    for a, b in zip(first, second):
        assert a["question"] == b["question"]
        assert a["resolved_windows"] != b["resolved_windows"], a["bank_id"]
        assert (a["run_date_utc"], b["run_date_utc"]) == ("2026-11-10", "2027-02-03")
    windows = {r["bank_id"]: json.loads(r["resolved_windows"]) for r in first}
    assert windows["R001"] == [
        {
            "tool": DAILY,
            "place": "Fairfax, VA (GMU)",
            "parameter": "solar_irradiance_all_sky",
            "start_date": "2026-10-01",
            "end_date": "2026-10-31",
        }
    ]
    assert [w["start_date"] for w in windows["R005"]] == ["2026-07-01", "2025-07-01"]
    assert (windows["R007"][0]["start_date"], windows["R007"][0]["end_date"]) == (
        "2026-10-11",
        "2026-11-09",
    )
    for row in first:
        for window in json.loads(row["resolved_windows"]):
            span = day(window["end_date"]) - day(window["start_date"])
            assert 0 <= span.days < 31, row["bank_id"]  # one daily-tool call


# --------------------------------------------------------------------------- #
# Expected answers calculated for the run date
# --------------------------------------------------------------------------- #


def template_file(tmp_path, specs):
    fields, rows = rd.read_template()
    path = tmp_path / "template.csv"
    kept = []
    for row, spec in zip(rows, specs):
        kept.append({**row, "answer_spec": json.dumps(spec)})
    rd.write_bank(path, fields, kept)
    return path


LAST_MONTH_MEAN = {
    "kind": "nasa_window",
    "place": PLACE,
    "parameter": "T2M",
    "start": "{last_month_start}",
    "end": "{last_month_end}",
    "op": "mean",
}
TWO_JULYS = [
    {**LAST_MONTH_MEAN, "start": "{this_year}-07-01", "end": "{this_year}-07-31"},
    {**LAST_MONTH_MEAN, "start": "{last_year}-07-01", "end": "{last_year}-07-31"},
]


def test_expected_answer_is_calculated_from_the_store_for_the_run_date(
    store, tmp_path  # noqa: F811
):
    template = template_file(tmp_path, [LAST_MONTH_MEAN, TWO_JULYS])
    # SimplePower: T2M = month + (year - 2001).
    expected = {"2006-03-10": 2 + 5, "2006-08-20": 7 + 5, "2005-01-05": 12 + 3}
    for run_date, value in expected.items():
        _, rows = rd.build_bank(day(run_date), store, template)
        answer = json.loads(rows[0]["expected_answer"])
        assert answer["value"] == value, run_date
        assert rows[0]["expected_status"] == "available"
        assert rows[0]["answer_data_version"] == store.version()
        assert rows[0]["answer_error"] == ""

    _, rows = rd.build_bank(day("2006-08-20"), store, template)
    julys = json.loads(rows[1]["expected_answer"])
    assert [part["value"] for part in julys] == [7 + 5, 7 + 4]


def test_a_window_the_store_does_not_hold_expects_a_decline_not_a_value(
    store, tmp_path  # noqa: F811
):
    template = template_file(tmp_path, [LAST_MONTH_MEAN, TWO_JULYS])
    # The store ends on 2006-12-31: January 2007 is not stored.
    _, rows = rd.build_bank(day("2007-02-10"), store, template)
    assert rows[0]["expected_status"] == "unsupported"
    assert rows[0]["expected_reason"] == "temporal_not_available"
    assert json.loads(rows[0]["expected_answer"]) == {
        "status": "unsupported",
        "reason": "temporal_not_available",
    }
    assert "stored through 2006-12-31" in json.loads(rows[0]["answer_spec"])["detail"]
    # The dates a correct call uses are still recorded.
    assert json.loads(rows[0]["resolved_windows"])[0]["start_date"] == "2007-01-01"

    # July of the run year has not ended on 10 July: only last year has a value.
    _, rows = rd.build_bank(day("2006-07-10"), store, template)
    assert rows[1]["expected_status"] == "partly unsupported"
    first, second = json.loads(rows[1]["expected_answer"])
    assert first["status"] == "unsupported" and second["value"] == 7 + 4


def test_without_a_store_no_value_is_claimed():
    _, rows = rd.build_bank(day("2026-08-15"))
    assert all(row["expected_answer"] == "" for row in rows)
    assert all("no store given" in row["answer_error"] for row in rows)


def test_resolved_bank_is_read_by_the_runner_grader(store, tmp_path):  # noqa: F811
    template = template_file(tmp_path, [LAST_MONTH_MEAN, TWO_JULYS])
    out = tmp_path / "bank.csv"
    assert (
        rd.main(
            [
                "--run-date",
                "2006-08-20",
                "--store",
                str(store.path),
                "--template",
                str(template),
                "--out",
                str(out),
            ]
        )
        == 0
    )
    available, julys = bank_cases.load_bank(out)
    assert available["id"] == "R001" and available["tools"] == [DAILY]
    assert available["measures"] == [[12, 0.05, "degC"]]
    assert "declines" not in available
    assert [m[0] for m in julys["measures"]] == [12, 11]

    rd.main(
        [
            "--run-date",
            "2007-02-10",
            "--store",
            str(store.path),
            "--template",
            str(template),
            "--out",
            str(out),
        ]
    )
    declined = bank_cases.load_bank(out)[0]
    assert declined["declines"] is True and declined["tools"] == []
    assert "measures" not in declined
