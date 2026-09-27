"""Check that every column in the processed files is documented (task 01A-79).

Reads the header of each CSV and the schema of each Parquet file under
data/processed/gsa (or PROCESSED_DIR), and the field tables in
docs/data_dictionary/gsa_pvout_processed.md. Fails if a column in a file is
not in the dictionary, and warns if a documented field is in no file.

    python -m src.preprocessing.check_dictionary_coverage
"""

from __future__ import annotations

import csv
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DICTIONARY = ROOT / "docs" / "data_dictionary" / "gsa_pvout_processed.md"
DEFAULT_DIR = ROOT / "data" / "processed" / "gsa"
TIER_FILES = (
    "gsa_pvout_countries",
    "gsa_pvout_admin1",
    "gsa_pvout_cities",
    "gsa_pvout_grid10km",
)


def documented_fields(text: str) -> dict[str, set[str]]:
    """Return {'tier': fields, 'sources': fields} from the dictionary's tables."""
    out = {"tier": set(), "sources": set()}
    section = "tier"
    for line in text.splitlines():
        if line.startswith("## Table: `gsa_sources.csv`"):
            section = "sources"
        elif line.startswith("## Table: tier tables"):
            section = "tier"
        m = re.match(r"^\| ([a-z0-9_]+(?: \.\.\. [a-z0-9_]+)?) \| ", line)
        if not m or m.group(1) == "field":
            continue
        name = m.group(1)
        if " ... " in name:  # pvout_ltam_01 ... pvout_ltam_12
            first, last = name.split(" ... ")
            stem = first.rsplit("_", 1)[0]
            for i in range(
                int(first.rsplit("_", 1)[1]), int(last.rsplit("_", 1)[1]) + 1
            ):
                out[section].add(f"{stem}_{i:02d}")
        else:
            out[section].add(name)
    return out


def file_columns(path: Path) -> list[str]:
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8") as fh:
            return next(csv.reader(fh))
    if path.suffix.lower() == ".parquet":
        import pyarrow.parquet as pq  # type: ignore

        return pq.ParquetFile(path).schema.names
    return []


def check(directory: Path, dictionary_text: str) -> list[str]:
    """Return a list of problems (empty means every column is documented)."""
    fields = documented_fields(dictionary_text)
    problems: list[str] = []
    seen: set[str] = set()
    for path in sorted(directory.glob("*")):
        if path.suffix.lower() not in {".csv", ".parquet"}:
            continue
        expected = fields["sources"] if path.stem == "gsa_sources" else fields["tier"]
        if path.stem not in TIER_FILES and path.stem != "gsa_sources":
            problems.append(
                f"{path.name}: file is not listed in the dictionary's artefact table"
            )
            continue
        cols = file_columns(path)
        seen.update(cols)
        for c in cols:
            if c not in expected:
                problems.append(f"{path.name}: column '{c}' is not documented")
    for name in sorted((fields["tier"] | fields["sources"]) - seen):
        print(f"note: documented field '{name}' appears in no processed file")
    return problems


def main() -> None:
    directory = Path(os.environ.get("PROCESSED_DIR", DEFAULT_DIR))
    if not directory.exists():
        sys.exit(f"no processed folder at {directory}")
    problems = check(directory, DICTIONARY.read_text(encoding="utf-8"))
    for p in problems:
        print("PROBLEM:", p)
    print("every column documented" if not problems else f"{len(problems)} problem(s)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
