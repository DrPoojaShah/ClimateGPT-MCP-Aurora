"""Check that the data dictionary matches the output record schema (task 01A-79).

Checks:

1. Schema: the field names in docs/data_dictionary/gsa_pvout_processed.md
   and their logical types/nullability must match FIELDS of src/schema/output_record.py
   (ADR 0002). A field in one and not the other is a problem.
2. Files: when a release folder exists (data/processed/gsa or PROCESSED_DIR),
   every record in every CSV, Parquet, JSON and GeoJSON file in it must carry
   exactly the schema fields.

The 01A-77 pipeline writes its output flat to data/processed/
(gsa_pvout_records.json, .csv, .metadata.json, .geojson and .run.json).
scripts/release_processed.sh copies those five files into the release folder
data/processed/gsa/, so the 01A-64 pilot files that also live in
data/processed/ are not mistaken for release records.

The metadata sidecar (*.metadata.json) and the pipeline run manifest
(*.run.json) describe the records; they are not record files and are skipped.

    python -m src.preprocessing.check_dictionary_coverage

Exit status 1 on any problem. The files check is skipped, with a note, when
the release folder does not exist yet. Use --require-records for release
acceptance: missing or empty record files fail.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DICTIONARY = ROOT / "docs" / "data_dictionary" / "gsa_pvout_processed.md"
DEFAULT_DIR = ROOT / "data" / "processed" / "gsa"
RECORD_SUFFIXES = {".csv", ".parquet", ".json", ".geojson"}
# Companion files that describe the records but hold none of their own.
NOT_RECORD_FILES = (".metadata.json", ".run.json")


def schema_field_names() -> list[str]:
    """Field names from src/schema/output_record.py, in schema order."""
    from src.schema import output_record  # imported here: absent before merge

    fields = output_record.FIELDS
    if isinstance(fields, dict):
        return list(fields.keys())
    names: list[str] = []
    for item in fields:
        if isinstance(item, str):
            names.append(item)
        elif isinstance(item, dict):
            names.append(item["name"])
        elif isinstance(item, (tuple, list)):
            names.append(item[0])
        else:
            names.append(getattr(item, "name"))
    return names


def documented_fields(text: str) -> list[str]:
    """Field names from the tables under '## Record fields', in table order."""
    start = text.index("## Record fields")
    end = text.index("## Metadata block", start)
    names: list[str] = []
    for line in text[start:end].splitlines():
        m = re.match(r"^\| ([a-z][a-z0-9_]*) \| ", line)
        if m and m.group(1) not in names:
            names.append(m.group(1))
    return names


def is_record_file(path: Path) -> bool:
    """True for files that hold records (not sidecars or run manifests)."""
    return (
        path.is_file()
        and path.suffix.lower() in RECORD_SUFFIXES
        and not path.name.endswith(NOT_RECORD_FILES)
    )


def json_records(path: Path) -> object:
    """The records held by a JSON or GeoJSON file (GeoJSON: feature properties)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if path.suffix.lower() == ".geojson":
        features = data.get("features") if isinstance(data, dict) else None
        if not isinstance(features, list):
            return None
        return [f.get("properties") if isinstance(f, dict) else None for f in features]
    return data.get("records") if isinstance(data, dict) else data


def file_columns(path: Path) -> list[str]:
    """Column names of a CSV, Parquet, JSON or GeoJSON records file."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8") as fh:
            return next(csv.reader(fh), [])
    if suffix == ".parquet":
        import pyarrow.parquet as pq  # type: ignore

        # Arrow schema: a list column such as operands keeps its name (the
        # low-level Parquet schema would flatten it to 'element').
        return pq.read_schema(path).names
    if suffix in {".json", ".geojson"}:
        records = json_records(path)
        if isinstance(records, list) and records and isinstance(records[0], dict):
            return list(records[0].keys())
        return []
    return []


def check_schema(dictionary_text: str, schema: list[str]) -> list[str]:
    """Problems between the dictionary and the schema module."""
    documented = documented_fields(dictionary_text)
    problems = [
        f"dictionary: field '{f}' is in the schema but not documented"
        for f in schema
        if f not in documented
    ]
    problems += [
        f"dictionary: field '{f}' is documented but not in the schema"
        for f in documented
        if f not in schema
    ]
    return problems


def check_files(directory: Path, schema: list[str], require_records=False) -> list[str]:
    """Check every record's keys; release mode also requires nonempty records."""
    problems: list[str] = []
    paths = [p for p in sorted(directory.rglob("*")) if is_record_file(p)]
    if require_records and not paths:
        problems.append(f"{directory}: no record files")
    for path in paths:
        label = path.relative_to(directory).as_posix()
        try:
            if path.suffix.lower() in {".json", ".geojson"}:
                records = json_records(path)
                if not isinstance(records, list) or not records:
                    problems.append(f"{label}: expected a nonempty records list")
                    continue
                column_sets = []
                for index, record in enumerate(records, 1):
                    if not isinstance(record, dict):
                        problems.append(f"{label}: record {index} must be an object")
                    else:
                        column_sets.append((f"{label}: record {index}", list(record)))
            else:
                cols = file_columns(path)
                column_sets = [(label, cols)]
                if require_records:
                    if path.suffix.lower() == ".csv":
                        with path.open(newline="", encoding="utf-8") as fh:
                            rows = csv.reader(fh)
                            next(rows, None)
                            count = 0
                            for index, row in enumerate(rows, 2):
                                if not row:
                                    continue
                                count += 1
                                if len(row) != len(cols):
                                    problems.append(
                                        f"{label}: row {index} has wrong column count"
                                    )
                    else:
                        import pyarrow.parquet as pq

                        count = pq.ParquetFile(path).metadata.num_rows
                    if not count:
                        problems.append(f"{label}: no records")
            for location, cols in column_sets:
                if not cols:
                    problems.append(f"{location}: no records or no header")
                for c in cols:
                    if c not in schema:
                        problems.append(
                            f"{location}: column '{c}' is not a schema field"
                        )
                for f in schema:
                    if f not in cols:
                        problems.append(f"{location}: schema field '{f}' is missing")
        except (ValueError, OSError, ImportError) as exc:
            problems.append(f"{label}: cannot inspect records: {exc}")
    return problems


def check_definitions(dictionary_text: str) -> list[str]:
    """Verify documented logical types and nullability against the real schema."""
    from src.schema.output_record import FIELDS, SCHEMA_VERSION

    problems = []
    section = dictionary_text.split("## Record fields", 1)[1].split(
        "## Metadata block", 1
    )[0]
    for line in section.splitlines():
        cells = [c.strip() for c in line.split("|")]
        if len(cells) < 6 or cells[1] not in FIELDS:
            continue
        name, kind, nullable = cells[1:4]
        expected_kind, expected_nullable = FIELDS[name]
        if (kind, nullable) != (expected_kind, "yes" if expected_nullable else "no"):
            problems.append(f"dictionary: type/nullability mismatch for '{name}'")
        if name == "schema_version" and f"`{SCHEMA_VERSION}`" not in cells[4]:
            problems.append("dictionary: schema_version differs from SCHEMA_VERSION")
    return problems


def check(
    directory: Path | None, dictionary_text: str, require_records=False
) -> list[str]:
    """Check definitions and files; allow schema-only development before the release."""
    schema = schema_field_names()
    problems = check_schema(dictionary_text, schema)
    problems += check_definitions(dictionary_text)
    if directory is not None and directory.is_dir():
        problems += check_files(directory, schema, require_records)
    elif require_records:
        problems.append(f"{directory}: processed folder is missing")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--require-records",
        action="store_true",
        help="Fail on missing or empty release records",
    )
    args = parser.parse_args()
    directory = Path(os.environ.get("PROCESSED_DIR", DEFAULT_DIR))
    if not directory.exists():
        print(f"note: no release folder at {directory} (release not built yet)")
    text = DICTIONARY.read_text(encoding="utf-8")
    problems = check(directory, text, require_records=args.require_records)
    for p in problems:
        print("PROBLEM:", p)
    n_schema, n_doc = len(schema_field_names()), len(documented_fields(text))
    print(f"schema fields: {n_schema}; documented fields: {n_doc}")
    verdict = "dictionary matches the schema" if not problems else "problem(s)"
    print(f"{len(problems)} {verdict}" if problems else verdict)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
