"""Relative-date benchmark questions whose expected answers depend on the run date.

Draft card "Optimise the System Prompt and Tool Schemas" (partner meeting,
10 November 2026). The questions say "last month", "this year" or "the past
30 days". Their ``answer_spec`` in
docs/evaluation/archive/system-prompt-date-schema-optimisation/benchmark/relative_date_questions.csv
is a template: ``{last_month_start}`` and the other placeholders below are
filled from the run date (UTC), the date the runner puts in the system prompt
with ``--system-prompt-date run``. The expected answer is then calculated from
our own data by scripts/evaluation/compute_expected_answers.py, exactly as for
the question bank, so the same question has a different expected answer on a
different run date.

Meaning of the phrases (also what a correct answer must use):

    last month         the previous calendar month
    this year          the calendar year of the run date
    last year          the calendar year before it
    the past 30 days   the 30 days that end the day before the run date

A window that ends after the latest stored day of its parameter cannot be
answered with a value: the daily tool returns unsupported /
temporal_not_available and says through which day data exists. That part's
expected answer is then that status, never a value, so the expected answer
also depends on the store used.

The output is a bank CSV the runner reads with ``--bank``. Two columns are
added: ``run_date_utc`` and ``resolved_windows``, the place, parameter and
dates a correct tool call uses (read by
scripts/evaluation/prompt_schema_variants.py to score date resolution).

No model request is sent.

    python -m scripts.evaluation.relative_dates --run-date 2026-11-10 \\
        --store data/processed/nasa_power_sprint3 --out relative-2026-11-10.csv
"""

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path

from scripts.evaluation import compute_expected_answers as cea

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = (
    ROOT
    / "docs/evaluation/archive/system-prompt-date-schema-optimisation/benchmark"
    / "relative_date_questions.csv"
)
PHRASES = ("last month", "this year", "the past 30 days")
PAST_DAYS = 30
FLOOR = dt.date(2001, 1, 1)
DAILY_TOOL = "get_nasa_power_daily_solar_and_weather_at_location"
# NASA POWER source code -> the parameter name the MCP tools accept.
TOOL_PARAMETER = {
    "ALLSKY_SFC_SW_DWN": "solar_irradiance_all_sky",
    "CLRSKY_SFC_SW_DWN": "solar_irradiance_clear_sky",
    "CLOUD_AMT": "cloud_amount",
    "T2M": "air_temperature_mean",
    "T2M_MAX": "air_temperature_daily_maximum",
    "T2M_MIN": "air_temperature_daily_minimum",
    "PRECTOTCORR": "precipitation",
}
EXTRA_COLUMNS = ("run_date_utc", "resolved_windows")


def placeholders(run_date):
    """The value of every placeholder for one run date (a ``datetime.date``)."""
    first_of_month = run_date.replace(day=1)
    last_month_end = first_of_month - dt.timedelta(days=1)
    return {
        "today": run_date.isoformat(),
        "yesterday": (run_date - dt.timedelta(days=1)).isoformat(),
        "last_month_start": last_month_end.replace(day=1).isoformat(),
        "last_month_end": last_month_end.isoformat(),
        "this_year": run_date.year,
        "last_year": run_date.year - 1,
        "past_30_start": (run_date - dt.timedelta(days=PAST_DAYS)).isoformat(),
        "past_30_end": (run_date - dt.timedelta(days=1)).isoformat(),
    }


def resolve(template, run_date):
    """Fill the placeholders of an answer_spec template (object or list)."""
    values = placeholders(run_date)

    def fill(item):
        if isinstance(item, str):
            return item.format(**values)
        if isinstance(item, list):
            return [fill(x) for x in item]
        if isinstance(item, dict):
            return {key: fill(x) for key, x in item.items()}
        return item

    return fill(template)


def has_placeholder(template):
    return json.dumps(resolve(template, dt.date(2001, 2, 3))) != json.dumps(
        resolve(template, dt.date(2019, 11, 28))
    )


def window_of(part):
    """The daily-tool window a correct call uses for one resolved spec part."""
    return {
        "tool": DAILY_TOOL,
        "place": part["place"],
        "parameter": TOOL_PARAMETER[part["parameter"]],
        "start_date": part["start"],
        "end_date": part["end"],
    }


def _parts(spec):
    return spec if isinstance(spec, list) else [spec]


def gate(part, latest, run_date):
    """The spec part to grade: itself, or the status the tool returns instead.

    `latest` maps a source code to its latest validated day (the store
    pointer), or is None when no store is given.
    """
    start, end = cea.day(part["start"]), cea.day(part["end"])
    last_stored = cea.day(latest[part["parameter"]]) if latest else None
    reason = None
    if end >= run_date:
        reason = "the window has not ended on the run date"
    elif start < FLOOR:
        reason = "the window starts before 2001-01-01"
    elif last_stored is not None and end > last_stored:
        reason = "data is stored through %s" % last_stored.isoformat()
    if reason is None:
        return part
    return {
        "kind": "status",
        "status": "unsupported",
        "reason": "temporal_not_available",
        "detail": "%s to %s: %s" % (part["start"], part["end"], reason),
    }


def resolve_row(row, run_date, store=None):
    """One template row -> one bank row for this run date (and store)."""
    template = json.loads(row["answer_spec"])
    resolved = resolve(template, run_date)
    latest = store.pointer["latest_validated_date"] if store else None
    graded = [gate(part, latest, run_date) for part in _parts(resolved)]
    spec = graded if isinstance(resolved, list) else graded[0]
    unsupported = [part["kind"] == "status" for part in graded]
    out = dict(row)
    out.update(
        answer_spec=json.dumps(spec),
        run_date_utc=run_date.isoformat(),
        resolved_windows=json.dumps([window_of(p) for p in _parts(resolved)]),
        expected_status=(
            "unsupported"
            if all(unsupported)
            else "partly unsupported" if any(unsupported) else "available"
        ),
        expected_reason="temporal_not_available" if any(unsupported) else "",
        expected_outcome="resolved for run date %s" % run_date.isoformat(),
        expected_answer="",
        answer_data_version="",
        answer_error="",
    )
    if store is None and not all(unsupported):
        out["answer_error"] = "no store given: expected values not calculated"
        return out
    try:
        answer = cea.answer(spec, cea.Data(None, store))
    except (cea.SpecError, KeyError, ValueError) as exc:
        out["answer_error"] = f"{type(exc).__name__}: {exc}"
        return out
    out["expected_answer"] = json.dumps(answer, sort_keys=True)
    if store is not None and not all(unsupported):
        out["answer_data_version"] = store.version() or ""
    return out


def read_template(path=TEMPLATE):
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames), list(reader)


def build_bank(run_date, store=None, template=TEMPLATE):
    """(fieldnames, rows) of the bank for one run date."""
    fields, rows = read_template(template)
    fields += [name for name in EXTRA_COLUMNS if name not in fields]
    return fields, [resolve_row(row, run_date, store) for row in rows]


def write_bank(path, fields, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--run-date",
        type=dt.date.fromisoformat,
        default=dt.datetime.now(dt.timezone.utc).date(),
        help="the run date, YYYY-MM-DD (default: today in UTC)",
    )
    parser.add_argument("--store", type=Path, help="NASA POWER store folder")
    parser.add_argument("--template", type=Path, default=TEMPLATE)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    store = cea.Store(args.store) if args.store else None
    if store is not None and store.pointer is None:
        parser.error("no NASA POWER store at %s" % args.store)
    fields, rows = build_bank(args.run_date, store, args.template)
    write_bank(args.out, fields, rows)
    failed = [row for row in rows if row["answer_error"]]
    print("run date (UTC): %s" % args.run_date.isoformat())
    print("NASA POWER version: %s" % (store.version() if store else "no store"))
    for row in rows:
        print(
            "%s %-18s %-18s %s"
            % (
                row["bank_id"],
                row.get("relative_phrase", ""),
                row["expected_status"],
                row["answer_error"] or row["expected_answer"][:90],
            )
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
