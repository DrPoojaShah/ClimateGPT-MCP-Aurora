"""Offline checks for the Sprint 2 processed artefacts (task 01A-79).

No data is needed: the tests build tiny CSV files in a temporary folder and
check that the manifest and the dictionary-coverage check behave as the exit
criteria require.
"""

from pathlib import Path

import pytest

from src.preprocessing import check_dictionary_coverage as cov
from src.preprocessing import processed_manifest as pm

ROOT = Path(__file__).resolve().parents[2]
DICTIONARY = ROOT / "docs" / "data_dictionary" / "gsa_pvout_processed.md"
README = ROOT / "docs" / "data_dictionary" / "README.md"
HANDOFF = ROOT / "docs" / "handoff" / "sprint2_processed_handoff.md"

TIER_HEADER = (
    "place_id,tier,place_name,country_iso3,admin1_name,geoname_id,latitude,longitude,"
    "pvout_ltay,pvout_ltam_01,ghi,dni,dif,gti,opta,temp_c,elevation_m,"
    "pvout_available,nodata_reason,data_basis,n_cells,n_valid_cells,completeness,"
    "uncertainty_class,period_start,period_end,period_kind,source_id,extracted_at,pipeline_version"
)


def _write_processed(tmp_path: Path, extra_col: str = "") -> Path:
    d = tmp_path / "processed"
    d.mkdir()
    header = TIER_HEADER + (f",{extra_col}" if extra_col else "")
    ident = "4758023,cities,Fairfax,USA,Virginia,4758023,38.85,-77.30"
    values = "4.01,2.1,4.5,4.6,1.7,5.0,33,13.2,120"
    flags = "true,,centroid_cell,1,1,1.0,typical,1999,2025,long_term_average"
    prov = "gsa_v2_2026_world,2026-09-30T00:00:00Z,abc1234"
    row = f"{ident},{values},{flags},{prov}"
    (d / "gsa_pvout_cities.csv").write_text(f"{header}\n{row}\n")
    s1 = "source_id,layer,provider,dataset,release,model_version,archive_file"
    s2 = "archive_sha256,archive_bytes,native_resolution_arcsec,nodata_native"
    s3 = "unit,source_url,licence,attribution,retrieved_on"
    sources_header = f"{s1},{s2},{s3}"
    (d / "gsa_sources.csv").write_text(sources_header + "\n")
    return d


def test_dictionary_documents_required_semantics():
    text = README.read_text(encoding="utf-8").lower()
    for phrase in (
        "nodata",
        "long-term average",
        "source_id",
        "data_basis",
        "completeness",
        "period_start",
    ):
        assert phrase in text, f"README does not cover {phrase}"
    assert "docs/limitations/gsa_pvout_limitations.md" in README.read_text(
        encoding="utf-8"
    )


def test_dictionary_field_tables_parse():
    fields = cov.documented_fields(DICTIONARY.read_text(encoding="utf-8"))
    assert "pvout_ltay" in fields["tier"]
    assert "pvout_ltam_12" in fields["tier"]
    assert "nodata_reason" in fields["tier"]
    assert "attribution" in fields["sources"]


def test_coverage_passes_when_every_column_documented(tmp_path):
    d = _write_processed(tmp_path)
    assert cov.check(d, DICTIONARY.read_text(encoding="utf-8")) == []


def test_coverage_fails_on_undocumented_column(tmp_path):
    d = _write_processed(tmp_path, extra_col="mystery")
    problems = cov.check(d, DICTIONARY.read_text(encoding="utf-8"))
    assert any("mystery" in p for p in problems)


def test_manifest_build_and_verify(tmp_path, monkeypatch):
    d = _write_processed(tmp_path)
    monkeypatch.setattr(pm, "MANIFEST_JSON", tmp_path / "m.json")
    monkeypatch.setattr(pm, "MANIFEST_MD", tmp_path / "m.md")
    manifest = pm.build(d)
    assert {e["file"] for e in manifest["files"]} == {
        "gsa_pvout_cities.csv",
        "gsa_sources.csv",
    }
    assert (
        next(e for e in manifest["files"] if e["file"] == "gsa_pvout_cities.csv")[
            "rows"
        ]
        == 1
    )
    assert pm.verify(d) is True
    (d / "gsa_sources.csv").write_text("changed\n")
    assert pm.verify(d) is False


def test_handoff_note_exists_and_names_consumers():
    text = HANDOFF.read_text(encoding="utf-8")
    for phrase in ("Task 5.2", "Sprint 3", "processed_manifest", "not_supported"):
        assert phrase in text, f"handoff note lacks {phrase}"


@pytest.mark.parametrize("stage", ["raw", "interim", "processed"])
def test_layout_keeps_stages_separate(stage):
    readme = README.read_text(encoding="utf-8")
    assert f"`data/{stage}/gsa/`" in readme
