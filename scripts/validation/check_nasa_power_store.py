"""01A-110: validate the published NASA POWER store against its configuration.

Reads the current dataset version of a store and checks that it holds what the
Sprint 3 configuration asks for: the approved parameters, every pilot place,
daily values from the configured first day, the expected units, no duplicate
keys, no gaps, missing values kept as unavailable (never zero), a file that
matches its recorded checksum, and rows that convert to valid ADR-0002 output
records. It also summarises the run records that produced the store.

Nothing is changed. The result is written as JSON evidence.

Usage (from the repository root):
    python scripts/validation/check_nasa_power_store.py --out evidence.json
"""

import argparse
import collections
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.preprocessing import nasa_power_update as npu  # noqa: E402
from src.schema.output_record import validate_record  # noqa: E402

DEFAULT_CONFIG = ROOT / "config" / "nasa_power_sprint3.json"
STATUSES = {"available": (None,), "unavailable": ("source_fill_value",)}


class Checks:
    """Named pass/fail checks with a short detail for each failure."""

    def __init__(self):
        self.results = []

    def add(self, name, ok, detail=""):
        self.results.append({"check": name, "passed": bool(ok), "detail": detail})

    @property
    def failed(self):
        return [r for r in self.results if not r["passed"]]


def continuous(dates, first, last):
    """True when ``dates`` is every day from ``first`` to ``last``, once each."""
    expected = (date.fromisoformat(last) - date.fromisoformat(first)).days + 1
    return len(dates) == expected and len(set(dates)) == expected


def summarise_runs(store):
    """Counts from the run records, so provenance can be checked."""
    runs = []
    for path in sorted((Path(store) / "runs").glob("*.json")):
        record = json.loads(path.read_text())
        requests = record.get("requests", [])
        complete = [
            r
            for r in requests
            if r.get("url") and r.get("sha256") and r.get("retrieved_at")
        ]
        runs.append(
            {
                "run_id": record["run_id"],
                "outcome": record["outcome"],
                "started_at": record.get("started_at"),
                "finished_at": record.get("finished_at"),
                "requested_range": record.get("requested_range"),
                "requests": len(requests),
                "requests_http_200": sum(r.get("http_status") == 200 for r in requests),
                "requests_passed_validation": sum(
                    r.get("validation") == "passed" for r in requests
                ),
                "requests_with_url_time_checksum": len(complete),
                "api_versions": sorted(
                    {r["api_version"] for r in requests if r.get("api_version")}
                ),
                "sources": sorted({s for r in requests for s in r.get("sources", [])}),
                "new_rows": (record.get("counts") or {}).get("new"),
                "new_version": record.get("new_version"),
                "reason": record.get("reason"),
            }
        )
    return runs


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--store", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--sample",
        type=int,
        default=1,
        metavar="N",
        help="validate every Nth row as an output record (1 = every row)",
    )
    args = parser.parse_args(argv)

    settings = npu.load_config(args.config)
    store = args.store or settings["store"]
    wanted = settings["parameters"]
    places = npu.read_places(settings["places"])
    first_day = settings["initial_start"].isoformat()

    pointer = npu.read_pointer(store)
    if pointer is None:
        raise SystemExit(f"No published dataset in {store}")
    data_path = Path(store) / pointer["data_path"]
    rows = npu.read_rows(data_path)
    checks = Checks()

    # --- the file is the one that was published
    digest = npu.sha256_bytes(data_path.read_bytes())
    checks.add(
        "file checksum equals the recorded checksum", digest == pointer["sha256"]
    )
    checks.add(
        "row count equals the recorded row count",
        len(rows) == pointer["rows"],
        f"{len(rows)} rows, pointer says {pointer['rows']}",
    )
    checks.add(
        "store starts on the configured first day",
        pointer["request_floor"] == first_day,
        f"store floor {pointer['request_floor']}, configuration {first_day}",
    )

    # --- scope: places and parameters
    by_series = collections.defaultdict(list)
    for row in rows:
        by_series[(row["place"], row["parameter"])].append(row)
    found_places = {place for place, _ in by_series}
    found_parameters = {parameter for _, parameter in by_series}
    wanted_places = {p["place"] for p in places}
    checks.add(
        "every configured place is present, and no other",
        found_places == wanted_places,
        f"missing {sorted(wanted_places - found_places)}; "
        f"extra {sorted(found_places - wanted_places)}",
    )
    checks.add(
        "every configured parameter is present, and no other",
        found_parameters == set(wanted),
        f"missing {sorted(set(wanted) - found_parameters)}; "
        f"extra {sorted(found_parameters - set(wanted))}",
    )
    checks.add(
        "every place has every parameter",
        len(by_series) == len(wanted_places) * len(wanted),
        f"{len(by_series)} place-parameter series",
    )

    # --- keys, dates and gaps
    keys = [npu.key_of(row) for row in rows]
    checks.add(
        "no duplicate place, parameter and date",
        len(set(keys)) == len(keys),
        f"{len(keys) - len(set(keys))} duplicates",
    )
    marks = npu.watermarks(rows, wanted)
    checks.add(
        "latest validated dates equal the recorded ones",
        marks == pointer["latest_validated_date"],
    )
    gaps, wrong_start, beyond = [], [], []
    for (place, parameter), series in by_series.items():
        dates = sorted(r["date"] for r in series)
        if dates[0] != first_day:
            wrong_start.append(f"{place} {parameter} starts {dates[0]}")
        if not continuous(dates, dates[0], dates[-1]):
            gaps.append(f"{place} {parameter}")
        if marks[parameter] and dates[-1] > marks[parameter]:
            beyond.append(f"{place} {parameter} ends {dates[-1]}")
    checks.add(
        "every series starts on the first day", not wrong_start, str(wrong_start[:5])
    )
    checks.add("every series has no missing or repeated day", not gaps, str(gaps[:5]))
    checks.add(
        "no day is stored after a parameter's latest published day",
        not beyond,
        str(beyond[:5]),
    )

    # --- units, spatial and temporal context
    bad_units = sorted(
        {
            f"{r['parameter']}: {r['unit']} / {r['source_unit']}"
            for r in rows
            if (r["source_unit"], r["unit"]) != npu.PARAMETERS[r["parameter"]][1:3]
        }
    )
    checks.add(
        "every row has the expected unit and source unit", not bad_units, str(bad_units)
    )
    checks.add(
        "every row has the local solar time standard",
        all(r["time_standard"] == npu.TIME_STANDARD for r in rows),
    )
    lookup = {p["place"]: p for p in places}
    off_point = sum(
        abs(r["query_lat"] - lookup[r["place"]]["lat"]) > 1e-9
        or abs(r["query_lon"] - lookup[r["place"]]["lon"]) > 1e-9
        or abs(r["grid_lat"] - r["query_lat"]) > npu.COORDINATE_TOLERANCE
        or abs(r["grid_lon"] - r["query_lon"]) > npu.COORDINATE_TOLERANCE
        for r in rows
        if r["place"] in lookup
    )
    checks.add(
        "every row is at its configured point",
        off_point == 0,
        f"{off_point} rows off the point",
    )

    # --- missing values and value ranges
    status_counts = collections.Counter(r["status"] for r in rows)
    wrong_status = sum(
        r["status"] not in STATUSES or r["reason"] not in STATUSES[r["status"]]
        for r in rows
    )
    checks.add(
        "status and reason use the agreed vocabulary",
        wrong_status == 0,
        f"{wrong_status} rows",
    )
    missing_with_value = sum(
        r["status"] != "available" and r["value"] is not None for r in rows
    )
    available_without = sum(
        r["status"] == "available" and r["value"] is None for r in rows
    )
    checks.add(
        "a missing value is null with a reason, never a number",
        missing_with_value == 0 and available_without == 0,
        f"{missing_with_value} missing rows with a number; "
        f"{available_without} available rows without one",
    )
    checks.add(
        "the fill value is never stored as a value",
        not any(r["value"] == npu.FILL_VALUE for r in rows),
    )
    out_of_range = sum(
        r["value"] is not None
        and not (
            npu.PARAMETERS[r["parameter"]][4][0]
            <= r["value"]
            <= npu.PARAMETERS[r["parameter"]][4][1]
        )
        for r in rows
    )
    checks.add(
        "every value is inside its physical range",
        out_of_range == 0,
        f"{out_of_range} values",
    )
    valid_zeros = sum(r["status"] == "available" and r["value"] == 0 for r in rows)

    # --- provenance on every row, and the output-record contract
    no_provenance = sum(
        not (r["api_version"] and r["sources"] and r["retrieved_at"]) for r in rows
    )
    checks.add(
        "every row carries API version, sources and retrieval time",
        no_provenance == 0,
        f"{no_provenance} rows",
    )
    version = pointer["dataset_version"]
    sampled, invalid = 0, []
    for index in range(0, len(rows), max(1, args.sample)):
        sampled += 1
        record = npu.to_output_record(rows[index], version)
        problems = validate_record(record)
        if problems and len(invalid) < 5:
            invalid.append(f"{record['record_id']}: {problems[:2]}")
    checks.add(
        "rows convert to valid ADR-0002 output records",
        not invalid,
        str(invalid),
    )

    runs = summarise_runs(store)
    published = [r for r in runs if r["outcome"] == "published"]
    checks.add(
        "every published run has complete request provenance",
        bool(published)
        and all(
            r["requests"] == r["requests_http_200"] == r["requests_passed_validation"]
            and r["requests"] == r["requests_with_url_time_checksum"]
            for r in published
        ),
    )
    checks.add(
        "the current version was produced by a recorded run",
        any(r["new_version"] == version for r in published),
    )

    per_parameter = {}
    for name in wanted:
        series = [r for r in rows if r["parameter"] == name]
        per_parameter[name] = {
            "unit": npu.PARAMETERS[name][2],
            "rows": len(series),
            "available": sum(r["status"] == "available" for r in series),
            "unavailable": sum(r["status"] == "unavailable" for r in series),
            "provisional": sum(r["provisional"] for r in series),
            "first_date": min(r["date"] for r in series),
            "latest_validated_date": marks[name],
        }
    all_dates = [r["date"] for r in rows]
    config_path = args.config.resolve()
    inside = config_path.is_relative_to(ROOT)
    config_name = str(config_path.relative_to(ROOT) if inside else config_path)
    result = {
        "task": "01A-110 - validation of the Sprint 3 NASA POWER store",
        "result": "PASS" if not checks.failed else "FAIL",
        "configuration": config_name,
        "dataset": {
            "dataset_version": version,
            "sha256": pointer["sha256"],
            "published_at": pointer["published_at"],
            "source": npu.SOURCE_NAME,
            "endpoint": npu.API_URL,
            "time_standard": npu.TIME_STANDARD,
            "licence": "CC BY 4.0; credit NASA Langley Research Center POWER Project",
        },
        "counts": {
            "places": len(found_places),
            "parameters": len(found_parameters),
            "observations": len(rows),
            "available": status_counts["available"],
            "unavailable": status_counts["unavailable"],
            "valid_zero_values": valid_zeros,
            "provisional": sum(r["provisional"] for r in rows),
            "first_date": min(all_dates),
            "last_date": max(all_dates),
            "checked_on": date.today().isoformat(),
            "output_records_validated": sampled,
        },
        "by_parameter": per_parameter,
        "checks": checks.results,
        "runs": runs,
    }
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    print(f"dataset version: {version}")
    for key in ("places", "parameters", "observations", "available", "unavailable"):
        print(f"  {key}: {result['counts'][key]}")
    print(f"  dates: {min(all_dates)} to {max(all_dates)}")
    for check in checks.results:
        mark = "PASS" if check["passed"] else "FAIL"
        detail = "" if check["passed"] else f"  ({check['detail']})"
        print(f"  {mark}  {check['check']}{detail}")
    print("RESULT:", result["result"])
    return 1 if checks.failed else 0


if __name__ == "__main__":
    sys.exit(main())
