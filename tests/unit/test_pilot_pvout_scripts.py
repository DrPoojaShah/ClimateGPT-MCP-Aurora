"""Offline checks for the Sprint 1 pilot PVOUT scripts (01A-64).

These need pandas, which is in requirements-analysis.txt but not in the CI
image, so CI skips them. Run them with:
    pip install -r requirements.txt -r requirements-dev.txt -r requirements-analysis.txt
    python -m pytest tests/unit/test_pilot_pvout_scripts.py
"""

import importlib
import sys

import pytest

pd = pytest.importorskip("pandas", reason="needs pandas from requirements-analysis.txt")

EXTRACTOR = "src.preprocessing.extract_pilot_pvout"
validate = importlib.import_module("src.preprocessing.validate_pilot_pvout")


def test_importing_the_extractor_writes_nothing(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("the extractor wrote a file on import")

    monkeypatch.setattr(pd.DataFrame, "to_csv", refuse)
    sys.modules.pop(EXTRACTOR, None)
    importlib.import_module(EXTRACTOR)


def test_extractor_main_rebuilds_the_table(tmp_path):
    module = importlib.import_module(EXTRACTOR)
    out = tmp_path / "pilot.csv"
    module.main(out)
    table = pd.read_csv(out)
    assert len(table) == 26
    assert {"pvout_annual", "pvout_m12", "status"} <= set(table.columns)


def _fake_api(percent_off):
    raster = pd.read_csv(validate.INPUT).set_index(["query_lat", "query_lon"])

    def fake(lat, lon):
        daily = float(raster.loc[(lat, lon), "pvout_annual"])
        annual = daily * 365.0 * (1 + percent_off / 100)
        return {"annual": {"data": {"PVOUT_csi": annual}}}, "fake://gsa"

    return fake


@pytest.fixture
def last_good(tmp_path, monkeypatch):
    out = tmp_path / "validation.csv"
    out.write_text("last good\n", encoding="utf-8")
    monkeypatch.setattr(validate, "OUTPUT", out)
    return out


def _input_with(tmp_path, monkeypatch, change):
    table = pd.read_csv(validate.INPUT)
    table = change(table)
    path = tmp_path / "input.csv"
    table.to_csv(path, index=False)
    monkeypatch.setattr(validate, "INPUT", path)


def test_validator_passes_within_tolerance(last_good, monkeypatch):
    monkeypatch.setattr(validate, "get_gsa_data", _fake_api(0.05))
    assert validate.main() == 0
    assert set(pd.read_csv(last_good)["status"]) == {"validated"}
    assert not list(last_good.parent.glob("*.tmp"))


def test_success_keeps_the_published_file_permissions(last_good, monkeypatch):
    last_good.chmod(0o644)
    monkeypatch.setattr(validate, "get_gsa_data", _fake_api(0.05))
    assert validate.main() == 0
    assert last_good.stat().st_mode & 0o777 == 0o644


def test_a_failed_write_keeps_the_last_good_output(last_good, monkeypatch):
    monkeypatch.setattr(validate, "get_gsa_data", _fake_api(0.05))

    def half_write(self, path, *args, **kwargs):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("place,partial")
        raise OSError("disk full")

    monkeypatch.setattr(pd.DataFrame, "to_csv", half_write)
    with pytest.raises(OSError, match="disk full"):
        validate.main()
    assert last_good.read_text(encoding="utf-8") == "last good\n"
    assert not list(last_good.parent.glob("*.tmp"))


def test_out_of_tolerance_fails_and_keeps_the_last_good_output(last_good, monkeypatch):
    monkeypatch.setattr(validate, "get_gsa_data", _fake_api(5.0))
    assert validate.main() == 1
    assert last_good.read_text(encoding="utf-8") == "last good\n"


def test_api_error_fails_and_keeps_the_last_good_output(last_good, monkeypatch):
    def broken(lat, lon):
        raise OSError("offline")

    monkeypatch.setattr(validate, "get_gsa_data", broken)
    assert validate.main() == 1
    assert last_good.read_text(encoding="utf-8") == "last good\n"


def test_blank_raster_value_fails(last_good, tmp_path, monkeypatch):
    def blank(table):
        table.loc[table["place"] == "Phoenix, US", "pvout_annual"] = None
        return table

    _input_with(tmp_path, monkeypatch, blank)
    monkeypatch.setattr(validate, "get_gsa_data", _fake_api(0.05))
    assert validate.main() == 1
    assert last_good.read_text(encoding="utf-8") == "last good\n"


def test_duplicated_place_is_refused(last_good, tmp_path, monkeypatch):
    def duplicate(table):
        madrid = table[table["place"] == "Madrid, Spain"]
        rest = table[table["place"] != "Sydney, Australia"]
        return pd.concat([rest, madrid])

    _input_with(tmp_path, monkeypatch, duplicate)
    monkeypatch.setattr(validate, "get_gsa_data", _fake_api(0.05))
    with pytest.raises(ValueError, match="exactly one row"):
        validate.main()
    assert last_good.read_text(encoding="utf-8") == "last good\n"
