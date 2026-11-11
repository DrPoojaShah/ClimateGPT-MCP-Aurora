"""The place codes stored in the place list are complete and valid.

Draft card "Adopt a Standard Place-Code Convention". The codes are written by
``scripts/data/build_place_codes.py``; these tests check the committed result
against the GeoNames rows it was built from (saved under
``docs/provenance/place_codes_sources/``), the manifest and, when ``pycountry``
is installed, the ISO 3166 lists.
"""

import csv
import hashlib
import importlib.util
import json
import re
from pathlib import Path

import pytest

from src.mcp import place_codes as codes

ROOT = Path(__file__).resolve().parents[2]
PLACES = ROOT / "data/processed/pilot_locations.csv"
GSA_ROSTER = ROOT / "docs/limitations/evidence/pilot-places.csv"
MANIFEST = ROOT / "docs/provenance/place_codes_manifest.json"
EXTRACTS = ROOT / "docs/provenance/place_codes_sources"
CROSSWALK = ROOT / "config/place_codes_admin1_to_iso3166_2.csv"
ROWS = codes.read_place_codes()
BY_PLACE = {row["place"]: row for row in ROWS}


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _tsv(name):
    lines = (EXTRACTS / name).read_text(encoding="utf-8").splitlines()
    return [line.split("\t") for line in lines if not line.startswith("#")]


CITIES = {fields[0]: fields for fields in _tsv("cities500_rows.tsv")}
COUNTRIES = {fields[0]: fields for fields in _tsv("countryInfo_rows.tsv")}
ADMIN1 = {fields[0]: fields for fields in _tsv("admin1CodesASCII_rows.tsv")}


def test_all_26_places_are_listed_with_every_code_column():
    assert len(ROWS) == 26
    with PLACES.open(newline="", encoding="utf-8") as handle:
        header = next(csv.reader(handle))
    assert tuple(header) == (*codes.ROSTER_COLUMNS, *codes.CODE_COLUMNS)


def test_codes_are_valid():
    assert codes.problems(ROWS) == []


@pytest.mark.parametrize("row", ROWS, ids=[row["place"] for row in ROWS])
def test_every_code_of_a_place_is_present_and_well_formed(row):
    for column in codes.CODE_COLUMNS:
        if column not in codes.OPTIONAL_COLUMNS:
            assert row[column].strip(), column
    assert re.fullmatch(r"[1-9][0-9]*", row["geonames_id"])
    assert row["place_id"] == "geonames:" + row["geonames_id"]
    assert re.fullmatch(r"[A-Z]{2}", row["country_iso2"])
    assert re.fullmatch(r"[A-Z]{3}", row["country_iso3"])
    assert re.fullmatch(r"[A-Z]{2}-[A-Z0-9]{1,3}", row["subdivision_iso"])
    assert row["subdivision_iso"].startswith(row["country_iso2"] + "-")
    assert row["admin1_geonames"].startswith(row["country_iso2"] + ".")
    assert row["feature_kind"] == "city"


@pytest.mark.parametrize("row", ROWS, ids=[row["place"] for row in ROWS])
def test_place_is_within_the_distance_limit_of_the_stored_point(row):
    actual = codes.distance_km(
        float(row["query_lat"]),
        float(row["query_lon"]),
        float(row["gazetteer_lat"]),
        float(row["gazetteer_lon"]),
    )
    assert actual <= codes.MAX_DISTANCE_KM == 25.0
    assert float(row["distance_to_store_point_km"]) == pytest.approx(actual, abs=0.005)


def test_geonames_ids_and_place_ids_are_unique():
    assert len({row["geonames_id"] for row in ROWS}) == 26
    assert len({row["place_id"] for row in ROWS}) == 26


@pytest.mark.parametrize("row", ROWS, ids=[row["place"] for row in ROWS])
def test_codes_are_those_of_the_saved_geonames_rows(row):
    city = CITIES[row["geonames_id"]]
    assert city[6] == "P"  # a populated place
    assert (city[4], city[5]) == (row["gazetteer_lat"], row["gazetteer_lon"])
    assert city[8] == row["country_iso2"]
    assert f"{city[8]}.{city[10]}" == row["admin1_geonames"]
    assert row["admin1_geonames"] in ADMIN1
    country = COUNTRIES[row["country_iso2"]]
    assert country[1] == row["country_iso3"]
    # The label's city is the GeoNames name (accents aside).
    label_city = re.split(r"[,(]", row["place"])[0].strip()
    assert label_city.casefold() in {
        city[1].casefold(),
        city[2].casefold(),
    }


def test_saved_geonames_rows_are_exactly_the_rows_used():
    assert set(CITIES) == {row["geonames_id"] for row in ROWS}
    assert set(COUNTRIES) == {row["country_iso2"] for row in ROWS}
    assert set(ADMIN1) == {row["admin1_geonames"] for row in ROWS}


def test_labels_and_stored_points_are_unchanged():
    """The four original columns are byte for byte the GSA roster file."""

    with PLACES.open(newline="", encoding="utf-8") as handle:
        original = [row[:4] for row in csv.reader(handle)]
    with GSA_ROSTER.open(newline="", encoding="utf-8") as handle:
        assert original == list(csv.reader(handle))
    assert _sha256(GSA_ROSTER) == (
        "5ab21ee516c10919d11ea303414b66d9c0b2abb9867cf8ba511fe54adc4d412f"
    )


def test_labels_with_a_qualifier_are_flagged():
    flagged = {row["place"]: row["match_note"] for row in ROWS if row["match_note"]}
    assert flagged == {
        "Fairfax, VA (GMU)": "label_qualifier=GMU;codes=city_named_in_label",
        "Calama, Chile (Atacama)": "label_qualifier=Atacama;codes=city_named_in_label",
    }


def test_known_codes():
    """Spot checks against public references (GeoNames and ISO pages)."""

    madrid = BY_PLACE["Madrid, Spain"]
    assert madrid["place_id"] == "geonames:3117735"
    assert (madrid["country_iso2"], madrid["country_iso3"]) == ("ES", "ESP")
    assert (madrid["subdivision_iso"], madrid["admin1_geonames"]) == ("ES-MD", "ES.29")
    assert BY_PLACE["Fairfax, VA (GMU)"]["subdivision_iso"] == "US-VA"
    assert BY_PLACE["Bristol, VA"]["subdivision_iso"] == "US-VA"  # not Bristol, TN
    assert BY_PLACE["Washington, DC"]["subdivision_iso"] == "US-DC"
    assert BY_PLACE["Phoenix, US"]["subdivision_iso"] == "US-AZ"


def test_manifest_records_sources_and_outputs():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert [source["file"] for source in manifest["sources"]] == [
        "cities500.zip",
        "countryInfo.txt",
        "admin1CodesASCII.txt",
    ]
    for source in manifest["sources"]:
        assert source["url"].startswith("https://download.geonames.org/export/dump/")
        assert re.fullmatch(r"[0-9a-f]{64}", source["sha256"])
        assert re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", source["downloaded_at_utc"]
        )
        assert source["bytes"] > 0
    assert manifest["pycountry"]["version"]
    assert manifest["rule"]["max_distance_km"] == codes.MAX_DISTANCE_KM
    assert manifest["crosswalk"]["sha256"] == _sha256(CROSSWALK)
    for path, recorded in manifest["outputs"].items():
        assert _sha256(ROOT / path) == recorded, path
    assert "data/processed/pilot_locations.csv" in manifest["outputs"]
    assert [item["place"] for item in manifest["places"]] == list(BY_PLACE)
    for item in manifest["places"]:
        assert item["geonames_id"] == BY_PLACE[item["place"]]["geonames_id"]


def test_problems_reports_each_kind_of_error():
    def broken(**changes):
        rows = [dict(row) for row in ROWS]
        rows[0].update(changes)
        return codes.problems(rows)

    assert any("is empty" in p for p in broken(country_iso3=""))
    assert any("not well formed" in p for p in broken(country_iso2="usa"))
    assert any("not well formed" in p for p in broken(subdivision_iso="VA"))
    assert any("not in country" in p for p in broken(subdivision_iso="ES-MD"))
    assert any("place_id" in p for p in broken(place_id="geonames:1"))
    assert any("also used" in p for p in broken(geonames_id=ROWS[1]["geonames_id"]))
    assert any("feature_kind" in p for p in broken(feature_kind="town"))
    assert any("km from" in p for p in broken(gazetteer_lat="10.0"))
    assert any("stored distance" in p for p in broken(distance_to_store_point_km="9"))
    assert any("not numbers" in p for p in broken(gazetteer_lon="east"))
    for column in (
        "query_lat",
        "query_lon",
        "gazetteer_lat",
        "gazetteer_lon",
        "distance_to_store_point_km",
    ):
        for value in ("nan", "inf", "-inf"):
            assert any("not finite" in p for p in broken(**{column: value})), column
    assert any("out of range" in p for p in broken(query_lat="95"))
    assert any("out of range" in p for p in broken(gazetteer_lon="-200"))
    assert any("stored distance" in p for p in broken(distance_to_store_point_km="-1"))


def test_reading_a_list_without_codes_is_an_error(tmp_path):
    assert codes.has_code_columns(GSA_ROSTER) is False
    assert codes.has_code_columns(PLACES) is True
    assert codes.has_code_columns(tmp_path / "missing.csv") is False
    with pytest.raises(codes.PlaceCodesError, match="no code column"):
        codes.read_place_codes(GSA_ROSTER)


@pytest.mark.skipif(
    importlib.util.find_spec("pycountry") is None,
    reason="pycountry is used by the build script only; it is not installed here",
)
def test_iso_codes_exist_in_pycountry():
    import pycountry

    for row in ROWS:
        country = pycountry.countries.get(alpha_2=row["country_iso2"])
        assert country is not None and country.alpha_3 == row["country_iso3"]
        subdivision = pycountry.subdivisions.get(code=row["subdivision_iso"])
        assert subdivision is not None, row["subdivision_iso"]
        assert subdivision.country_code == row["country_iso2"]


AREAS = codes.read_areas()


def test_codes_are_those_of_the_listed_countries_and_subdivisions():
    assert codes.area_problems(ROWS, AREAS) == []
    assert len([a for a in AREAS if a["kind"] == "country"]) == 13
    assert len([a for a in AREAS if a["kind"] == "subdivision"]) == 17


def test_the_area_list_agrees_with_the_saved_geonames_rows():
    for area in AREAS:
        country = COUNTRIES[area["country_iso2"]]
        assert country[1] == area["country_iso3"]
        if area["kind"] == "country":
            assert (area["code"], area["name"]) == (country[1], country[4])
        else:
            division = ADMIN1[area["admin1_geonames"]]
            assert (area["name"], area["ascii_name"]) == (division[1], division[2])
            assert area["code"].startswith(area["country_iso2"] + "-")


def test_area_problems_reports_wrong_meaning():
    def broken(**changes):
        rows = [dict(row) for row in ROWS]
        madrid = next(row for row in rows if row["place"] == "Madrid, Spain")
        madrid.update(changes)
        assert codes.problems(rows) == []  # the shape is still fine
        return codes.area_problems(rows, AREAS)

    assert any("not a listed country" in p for p in broken(country_iso3="DEU"))
    assert any(
        "not a listed subdivision" in p for p in broken(subdivision_iso="ES-ZZZ")
    )
    assert any("GeoNames division" in p for p in broken(admin1_geonames="ES.07"))


@pytest.mark.skipif(
    importlib.util.find_spec("pycountry") is None,
    reason="pycountry is used by the build script only; it is not installed here",
)
def test_the_area_list_exists_in_pycountry():
    import pycountry

    for area in AREAS:
        country = pycountry.countries.get(alpha_2=area["country_iso2"])
        assert country is not None and country.alpha_3 == area["country_iso3"]
        if area["kind"] == "subdivision":
            subdivision = pycountry.subdivisions.get(code=area["code"])
            assert subdivision is not None
            assert subdivision.country_code == area["country_iso2"]
