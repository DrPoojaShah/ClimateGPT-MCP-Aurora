"""Structure checks for the limitations record (offline, no data needed).

These give the verifier a quick, repeatable check that the record still has
the shape the exit criteria require after later edits: every limitation has
evidence, impact and mitigation; every assumption has a disposition; the data
dictionary links back.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # tests/unit/ -> repository root
RECORD = ROOT / "docs" / "limitations" / "gsa_pvout_limitations.md"
DICTIONARY = ROOT / "docs" / "data_dictionary.md"


def _sections():
    text = RECORD.read_text(encoding="utf-8")
    parts = re.split(r"^### (L\d+)\. ", text, flags=re.MULTILINE)
    return {parts[i]: parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def test_record_exists_and_covers_required_dimensions():
    text = RECORD.read_text(encoding="utf-8").lower()
    for word in ("nodata", "resolution", "temporal", "coverage", "uncertainty"):
        assert word in text, f"record does not mention {word}"


def test_every_limitation_has_evidence_impact_and_mitigation():
    sections = _sections()
    assert len(sections) >= 5
    for key, body in sections.items():
        assert "Evidence:" in body, f"{key} lacks Evidence"
        assert "Impact:" in body, f"{key} lacks Impact"
        assert "Mitigation / usage constraint:" in body, f"{key} lacks Mitigation"
        assert "http" in body or "`" in body, f"{key} has no evidence link or path"


def test_assumptions_have_valid_dispositions():
    text = RECORD.read_text(encoding="utf-8")
    rows = re.findall(r"^\| A\d+ \| .+? \| (.+?) \| ", text, flags=re.MULTILINE)
    assert rows, "no assumption rows found"
    for status in rows:
        assert status.split(",")[0].split(" ")[0] in {
            "Confirmed",
            "Revised",
            "Rejected",
        }, status


def test_data_dictionary_references_record():
    assert DICTIONARY.exists()
    assert "docs/limitations/gsa_pvout_limitations.md" in DICTIONARY.read_text(
        encoding="utf-8",
    )


def test_record_covers_temporal_distinction_and_incomplete_data():
    """Keyword presence only: this proves the sections exist, not that they are
    scientifically complete; the verifier reads the text."""
    text = RECORD.read_text(encoding="utf-8")
    sections = _sections()
    assert "L13" in sections, "L13 incomplete-data limitation missing"
    l13 = sections["L13"].lower()
    for phrase in (
        "valid count",
        "expected count",
        "coverage",
        "unavailable",
        "insufficient",
    ):
        assert phrase in l13, f"L13 lacks {phrase}"
    l4 = sections["L4"].lower()
    for phrase in ("last week", "typical month", "current", "historical"):
        assert phrase in l4, f"L4 lacks {phrase}"
    assert "[2, 4, missing]" in text


def test_data_dictionary_has_relative_link_and_provisional_fields():
    text = DICTIONARY.read_text(encoding="utf-8")
    assert "](limitations/gsa_pvout_limitations.md)" in text
    assert "provisional" in text.lower()


def test_record_covers_nodata_decision_and_multi_factor():
    """Keyword presence only; the verifier reads the text for completeness."""
    sections = _sections()
    l1 = sections["L1"].lower()
    for phrase in (
        "nodata handling decision",
        "downstream behaviour",
        "never replaced",
    ):
        assert phrase in l1, f"L1 lacks {phrase}"
    assert "L14" in sections, "L14 multi-factor limitation missing"
    l14 = sections["L14"].lower()
    for phrase in ("investment", "agriculture", "outside", "solar resource only"):
        assert phrase in l14, f"L14 lacks {phrase}"
    text = RECORD.read_text(encoding="utf-8")
    assert "## 6. Exit-criteria crosswalk" in text
