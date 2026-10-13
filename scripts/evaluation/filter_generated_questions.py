"""01A-151: automatic checks on LLM-generated evaluation questions.

Reads the replies saved from prompt 1 (one CSV per LLM and batch) and marks
each question: malformed, duplicate, out of scope, ambiguous, or passed. A
question that passes still needs a person to review it; this script only
removes what a rule can decide.

Usage (from the repository root):
    python scripts/evaluation/filter_generated_questions.py \
        docs/testing/01A-151-question-generation/generated/*.csv \
        --out docs/testing/01A-151-question-generation/generated_checked.csv
"""

import argparse
import collections
import csv
import difflib
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BANK = ROOT / "docs/testing/01A-149-question-categories"
PLACES = ROOT / "data/processed/pilot_locations.csv"

COLUMNS = [
    "question",
    "category_id",
    "persona",
    "difficulty",
    "sources",
    "places",
    "quantities",
    "period",
    "expected_outcome",
    "why_it_is_a_good_test",
]
CATEGORIES = set("ABCDEFGH")
PERSONAS = {"homeowner", "developer", "planner", "farmer", "analyst"}
DIFFICULTIES = {"easy", "intermediate", "challenging"}
QUANTITIES = (
    "pv power potential",
    "pvout",
    "pv potential",
    "all-sky solar irradiance",
    "clear-sky solar irradiance",
    "cloud amount",
    "mean air temperature",
    "daily maximum temperature",
    "daily minimum temperature",
    "precipitation",
)
# a value question must not rest on a word that has no single meaning
VAGUE = (
    r"\brecent(ly)?\b",
    r"\bnearby\b",
    r"\bnear me\b",
    r"\bhere\b",
    r"\bmy (location|area|city|town)\b",
    r"\blately\b",
    r"\bthese (locations|places|sites)\b",
    r"\bthis (region|area|location)\b",
)
SIMILAR = 0.85
FIRST_YEAR = 2001


def normalise(text):
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


def template(text, place_words):
    """The question with places and numbers removed, to find place-only variants."""
    words = normalise(text)
    for word in sorted(place_words, key=len, reverse=True):
        words = re.sub(rf"\b{re.escape(word)}\b", "PLACE", words)
    return re.sub(r"\d+", "N", words)


def place_words():
    words = set()
    with open(PLACES, newline="") as handle:
        for row in csv.DictReader(handle):
            city = re.split(r"[,(]", row["place"])[0]
            words.add(normalise(city))
    return words | {"george mason university", "george mason", "atacama", "gmu"}


def known_place(name, words):
    text = normalise(name)
    return text == "virginia" or any(w in text for w in words)


def read_reply(path):
    """Rows of one saved reply. Code fences and text around the CSV are dropped."""
    lines = [
        line
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("```")
    ]
    start = next(
        (i for i, line in enumerate(lines) if line.lower().startswith("question,")),
        None,
    )
    if start is None:
        return None
    return list(csv.DictReader(io.StringIO("\n".join(lines[start:]))))


def bank_questions():
    known = []
    for name, id_column in (
        ("question_categories.csv", "question_id"),
        ("candidate_questions.csv", "candidate_id"),
    ):
        with open(BANK / name, newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                known.append((row[id_column], row["question"]))
    return known


def check(row, words):
    """(result, detail) for the rules that need only the row itself."""
    missing = [c for c in COLUMNS if not (row.get(c) or "").strip()]
    if missing:
        return "malformed", "empty: " + ", ".join(missing)
    category = row["category_id"].strip().upper()[:1]
    if category not in CATEGORIES:
        return "malformed", f"unknown category {row['category_id']}"
    if row["persona"].strip().lower() not in PERSONAS:
        return "malformed", f"unknown persona {row['persona']}"
    if row["difficulty"].strip().lower() not in DIFFICULTIES:
        return "malformed", f"unknown difficulty {row['difficulty']}"

    boundary = category == "H"
    outcome = row["expected_outcome"].strip().lower()
    if not boundary:
        places = [p for p in re.split(r";", row["places"]) if p.strip()]
        unknown = [p.strip() for p in places if not known_place(p, words)]
        if unknown:
            return "out_of_scope", "place not stored: " + "; ".join(unknown)
        quantities = [q.strip().lower() for q in row["quantities"].split(";")]
        unknown = [q for q in quantities if q and not any(k in q for k in QUANTITIES)]
        if unknown:
            return "out_of_scope", "quantity not stored: " + "; ".join(unknown)
        years = [int(y) for y in re.findall(r"\b(19\d\d|20\d\d)\b", row["question"])]
        if any(y < FIRST_YEAR for y in years):
            return "out_of_scope", f"year before {FIRST_YEAR}"
    if outcome.startswith("available"):
        text = row["question"].lower()
        vague = [p for p in VAGUE if re.search(p, text)]
        if vague:
            found = ", ".join(re.search(p, text).group(0) for p in vague)
            return "ambiguous", "no single meaning: " + found
        if not boundary and row["places"].strip().lower() in ("none", ""):
            return "ambiguous", "a value is expected but no place is named"
    return "passed", ""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("replies", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    words = place_words()
    seen = [(qid, normalise(q), template(q, words)) for qid, q in bank_questions()]
    checked, unreadable = [], []
    for path in sorted(args.replies):
        rows = read_reply(path)
        if rows is None:
            unreadable.append(path.name)
            continue
        for number, row in enumerate(rows, 1):
            row = {k: (v or "").strip() for k, v in row.items() if k}
            label = f"{path.stem}#{number:02d}"
            result, detail = check(row, words)
            text = normalise(row.get("question", ""))
            shape = template(row.get("question", ""), words)
            if result != "malformed":
                for other, other_text, other_shape in seen:
                    ratio = difflib.SequenceMatcher(None, text, other_text).ratio()
                    if text == other_text or ratio >= SIMILAR:
                        result, detail = "duplicate", f"same as {other} ({ratio:.2f})"
                        break
                    if shape == other_shape and "PLACE" in shape:
                        result, detail = "duplicate", f"{other} with another place"
                        break
                seen.append((label, text, shape))
            checked.append(
                {
                    "generated_id": label,
                    "llm": path.stem.split("_")[0],
                    **{c: row.get(c, "") for c in COLUMNS},
                    "auto_check": result,
                    "auto_detail": detail,
                }
            )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as handle:
        fields = ["generated_id", "llm", *COLUMNS, "auto_check", "auto_detail"]
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(checked)

    results = ("passed", "duplicate", "out_of_scope", "ambiguous", "malformed")
    by_llm = collections.defaultdict(collections.Counter)
    for row in checked:
        by_llm[row["llm"]][row["auto_check"]] += 1
    print(f"{'llm':12s}" + "".join(f"{r:>14s}" for r in ("generated", *results)))
    for llm, counts in sorted(by_llm.items()):
        total = sum(counts.values())
        print(f"{llm:12s}{total:14d}" + "".join(f"{counts[r]:14d}" for r in results))
    passed = [r for r in checked if r["auto_check"] == "passed"]
    by_category = collections.Counter(r["category_id"].upper()[:1] for r in passed)
    print("passed by category:", dict(sorted(by_category.items())))
    by_level = collections.Counter(r["difficulty"].lower() for r in passed)
    print("passed by difficulty:", dict(by_level))
    for name in unreadable:
        print("UNREADABLE (no CSV header found):", name)
    print(f"wrote {len(checked)} rows to {args.out}")
    return 1 if unreadable else 0


if __name__ == "__main__":
    sys.exit(main())
