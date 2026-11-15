"""Matching rules of ``scripts/data/build_place_codes.py``.

The tests build small GeoNames-shaped source files, so they need neither the
downloaded files nor ``pycountry`` (the ISO 3166-2 lookup is replaced).
"""

import json
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "data"))
import build_place_codes as build  # noqa: E402


def _city(geonames_id, name, lat, lon, country, admin1, feature="PPL", cls="P"):
    fields = [""] * 19
    fields[0], fields[1], fields[2] = str(geonames_id), name, name
    fields[4], fields[5], fields[6], fields[7] = str(lat), str(lon), cls, feature
    fields[8], fields[10] = country, admin1
    return "\t".join(fields)


CITIES = [
    _city(1, "Bristol", 36.5951, -82.1887, "US", "TN"),
    _city(2, "Bristol", 36.5965, -82.1885, "US", "VA"),
    _city(3, "Reykjavík", 64.1355, -21.8954, "IS", "39", "PPLC"),
    _city(4, "Springfield", 39.80, -89.64, "US", "IL"),
    _city(5, "Springfield", 39.81, -89.65, "US", "IL"),
    _city(6, "Fairfax", 38.8462, -77.3064, "US", "VA"),
    _city(7, "Fairfax", 38.8300, -77.3000, "US", "VA", "ADM2", "A"),
]


@pytest.fixture
def folder(tmp_path, monkeypatch):
    with zipfile.ZipFile(tmp_path / "cities500.zip", "w") as archive:
        archive.writestr("cities500.txt", "\n".join(CITIES) + "\n")
    (tmp_path / "countryInfo.txt").write_text(
        "# comment\n#ISO\tISO3\tISO-Numeric\tfips\tCountry\n"
        "US\tUSA\t840\tUS\tUnited States\nIS\tISL\t352\tIC\tIceland\n",
        encoding="utf-8",
    )
    (tmp_path / "admin1CodesASCII.txt").write_text(
        "US.VA\tVirginia\tVirginia\t6254928\nUS.TN\tTennessee\tTennessee\t4662168\n"
        "US.IL\tIllinois\tIllinois\t4896861\nIS.39\tCapital Region\tCapital Region\t1\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        build,
        "subdivision_code",
        lambda key, line, crosswalk: (key.replace(".", "-"), "test"),
    )
    return tmp_path


def _match(folder, place, lat, lon, max_km=25.0):
    row = {"place": place, "preset": "x", "query_lat": str(lat), "query_lon": str(lon)}
    return build.match_place(row, build.read_sources(folder), {}, max_km)


def test_label_parts():
    assert build.parse_label("Fairfax, VA (GMU)") == ("Fairfax", "VA", "GMU")
    assert build.parse_label("Riyadh, Saudi Arabia") == ("Riyadh", "Saudi Arabia", "")
    with pytest.raises(build.BuildError):
        build.parse_label("Fairfax")


def test_state_in_the_label_separates_same_name_cities(folder):
    found, evidence = _match(folder, "Bristol, VA", 36.5951, -82.1887)
    assert found["place_id"] == "geonames:2"
    assert found["admin1_geonames"] == "US.VA"
    assert (found["country_iso2"], found["country_iso3"]) == ("US", "USA")
    assert found["feature_kind"] == "city"
    assert evidence["geonames_feature"] == "P.PPL"


def test_country_name_and_accents(folder):
    found, _ = _match(folder, "Reykjavik, Iceland", 64.1466, -21.9426)
    assert found["geonames_id"] == "3"
    assert (found["gazetteer_lat"], found["gazetteer_lon"]) == ("64.1355", "-21.8954")
    assert found["distance_to_store_point_km"] == "2.60"
    assert found["match_note"] == ""


def test_only_populated_places_match_and_qualifier_is_flagged(folder):
    found, _ = _match(folder, "Fairfax, VA (GMU)", 38.8304, -77.3078)
    assert found["geonames_id"] == "6"
    assert found["match_note"] == "label_qualifier=GMU;codes=city_named_in_label"


def test_two_matches_stop_the_build(folder):
    with pytest.raises(build.BuildError, match="2 GeoNames places"):
        _match(folder, "Springfield, IL", 39.80, -89.64)


def test_no_match_stops_the_build(folder):
    with pytest.raises(build.BuildError, match="0 GeoNames places"):
        _match(folder, "Atlantis, VA", 36.0, -80.0)
    with pytest.raises(build.BuildError, match="0 GeoNames places"):
        _match(folder, "Bristol, VA", 36.5951, -82.1887, max_km=0.05)
    with pytest.raises(build.BuildError, match="0 GeoNames places"):
        _match(folder, "Bristol, VA", 40.0, -82.0)  # too far away


def test_unknown_region_stops_the_build(folder):
    with pytest.raises(build.BuildError, match="not a US state"):
        _match(folder, "Bristol, ZZ", 36.5951, -82.1887)
    with pytest.raises(build.BuildError, match="countries are named"):
        _match(folder, "Bristol, Narnia", 36.5951, -82.1887)


def test_build_output_is_the_same_every_time(folder, tmp_path):
    places = tmp_path / "places.csv"
    places.write_text(
        "place,preset,query_lat,query_lon,place_id\n"
        '"Bristol, VA",virginia-cities,36.5951,-82.1887,old\n'
        '"Reykjavik, Iceland",use-case-cities,64.1466,-21.9426,old\n',
        encoding="utf-8",
    )
    first = build.build(places, folder, build.CROSSWALK, 25.0)
    assert first == build.build(places, folder, build.CROSSWALK, 25.0)
    lines = first["places_csv"].splitlines()
    assert lines[0].startswith("place,preset,query_lat,query_lon,place_id,geonames_id")
    # The four original columns are kept as written; old codes are replaced.
    assert lines[1].startswith(
        '"Bristol, VA",virginia-cities,36.5951,-82.1887,geonames:2,'
    )
    assert first["extracts"]["cities500_rows.tsv"].splitlines() == [
        CITIES[1],
        CITIES[2],
    ]
    assert [item["geonames_id"] for item in first["summary"]] == ["2", "3"]


def test_changed_source_file_is_refused(folder, tmp_path, capsys):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        '{"sources": [{"file": "countryInfo.txt", "sha256": "0", '
        '"downloaded_at_utc": "2026-11-11T00:00:00Z"}]}',
        encoding="utf-8",
    )
    code = build.main(["--sources", str(folder), "--manifest", str(manifest)])
    assert code == 1
    assert "not the file recorded in the manifest" in capsys.readouterr().err
    assert (
        build.main(["--sources", str(folder), "--manifest", str(tmp_path / "x")]) == 1
    )


def test_changed_iso_inputs_are_refused(folder, tmp_path, capsys, monkeypatch):
    """A rebuild needs the recorded pycountry database and crosswalk file."""

    recorded = {
        "pycountry_version": "1.0",
        "iso3166_2_json_sha256": "a",
        "crosswalk_sha256": "b",
    }
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "sources": [
                    {
                        "file": name,
                        "sha256": build.sha256(folder / name),
                        "downloaded_at_utc": "2026-11-11T00:00:00Z",
                    }
                    for name in build.SOURCE_FILES
                ],
                "pycountry": {"version": "1.0", "iso3166_2_json_sha256": "a"},
                "crosswalk": {"sha256": "b"},
            }
        ),
        encoding="utf-8",
    )
    places = tmp_path / "places.csv"
    places.write_text(
        'place,preset,query_lat,query_lon\n"Bristol, VA",x,36.5951,-82.1887\n',
        encoding="utf-8",
    )
    arguments = [
        "--sources",
        str(folder),
        "--manifest",
        str(manifest),
        "--places",
        str(places),
        "--extract-dir",
        str(tmp_path / "rows"),
        "--check",
    ]
    for changed in recorded:
        monkeypatch.setattr(build, "iso_inputs", lambda: {**recorded, changed: "new"})
        assert build.main(arguments) == 1
        error = capsys.readouterr().err
        assert "ISO 3166-2 inputs are not the ones recorded" in error
        assert changed in error
    # The recorded inputs pass this check (the build then goes on).
    monkeypatch.setattr(build, "iso_inputs", lambda: dict(recorded))
    build.check_iso_inputs(json.loads(manifest.read_text(encoding="utf-8")))


def test_check_cannot_download(folder, monkeypatch):
    """--check writes nothing, so it refuses to fetch new source files."""

    called = []
    monkeypatch.setattr(build, "download", lambda path: called.append(path))
    before = {name: build.sha256(folder / name) for name in build.SOURCE_FILES}
    with pytest.raises(SystemExit) as stopped:
        build.main(["--check", "--download", "--sources", str(folder)])
    assert stopped.value.code == 2
    assert called == []
    assert before == {name: build.sha256(folder / name) for name in build.SOURCE_FILES}
