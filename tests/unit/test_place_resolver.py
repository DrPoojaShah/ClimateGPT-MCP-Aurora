"""Place resolution: one prepared place, or an error that lists the matches.

The first tests use the 26 prepared places. The later ones use a small
invented gazetteer with the classic same-name cases (Paris, Springfield,
Georgia, Singapore, Luxembourg, Mexico, Washington), so the rules are tested
beyond what the prepared list happens to contain.
"""

import pytest

from src.mcp import place_codes
from src.mcp import place_resolver as pr

ROWS = place_codes.read_place_codes()
REAL = pr.load()
# Other towns of 1,000+ people with a prepared city's name (GeoNames).
CLASHES = pr._read_csv(pr.DEFAULT_CLASHES)


def _towns(city, country_iso2=None):
    name = pr.normalise(city)
    return [
        row
        for row in CLASHES
        if row["name"] == name
        and (country_iso2 is None or row["country_iso2"] == country_iso2)
    ]


def _refused(resolver, query):
    with pytest.raises(pr.PlaceError) as caught:
        resolver.resolve(query)
    return caught.value


# ----------------------------------------------------------- the 26 places


@pytest.mark.parametrize("row", ROWS, ids=[row["place"] for row in ROWS])
def test_every_place_resolves_by_id_label_and_names(row):
    label = row["place"]
    city = label.split(",")[0]
    country = next(
        a for a in REAL.areas if a.kind == "country" and a.code == row["country_iso3"]
    )
    division = next(a for a in REAL.areas if a.code == row["subdivision_iso"])
    accepted = [
        row["place_id"],
        label,
        f"  {label.upper()}  ",
        f"{city}, {country.name}",
        f"{city}, {row['country_iso3']}",
        f"{city}, {row['country_iso2']}",
        f"{city}, {division.name}",
        f"{city}, {row['subdivision_iso']}",
        f"{city} {row['country_iso3']}",
    ]
    same_named_division = any(
        a.kind == "subdivision"
        and a.country_iso2 == row["country_iso2"]
        and pr.normalise(city) in a.names
        for a in REAL.areas
    )
    if same_named_division or _towns(city, row["country_iso2"]):
        # With only the country, the name also fits a subdivision of that
        # country (Washington state, the Madrid region) or another town of
        # that country (Richmond, Indiana): refused.
        # The exact label ("Phoenix, US") always resolves.
        by_country = [accepted[i] for i in (3, 4, 5, 8) if accepted[i] != label]
        for query in by_country:
            assert _refused(REAL, query).kind == "ambiguous", query
            accepted.remove(query)
    for query in accepted:
        assert REAL.resolve(query).label == label, query
        assert REAL.resolve(query).place_id == row["place_id"], query


def _other_country(row):
    return next(
        a for a in REAL.areas if a.kind == "country" and a.code != row["country_iso3"]
    )


@pytest.mark.parametrize("row", ROWS, ids=[row["place"] for row in ROWS])
def test_every_place_in_the_wrong_country_is_unknown_and_lists_it(row):
    """Each prepared city named with a country it is not in is refused."""

    city = row["place"].split(",")[0]
    for country in (_other_country(row).name, "Atlantis"):
        error = _refused(REAL, f"{city}, {country}")
        assert error.kind == "unknown", (city, country)
        if country != "Atlantis":
            assert row["place"] in [m.get("place") for m in error.matches]


@pytest.mark.parametrize("row", ROWS, ids=[row["place"] for row in ROWS])
def test_every_place_is_ambiguous_once_a_same_named_city_exists(row):
    """Add an invented city with the same name in another country: the bare
    name is refused listing both, and the label and ID still resolve."""

    city = row["place"].split(",")[0]
    other = _other_country(row)
    twin = dict(row)
    twin.update(
        place=f"{city}, {other.code}",
        place_id="geonames:999999999",
        country_iso2=other.country_iso2,
        country_iso3=other.code,
        subdivision_iso="",
    )
    resolver = pr.Resolver(
        ROWS + [twin],
        pr._read_csv(pr.DEFAULT_AREAS),
        [(a["place_id"], a["alias"]) for a in pr._read_csv(pr.DEFAULT_ALIASES)],
    )
    error = _refused(resolver, city)
    assert error.kind == "ambiguous", city
    listed = [m.get("place") for m in error.matches]
    assert row["place"] in listed and twin["place"] in listed
    assert resolver.resolve(row["place"]).place_id == row["place_id"]
    assert resolver.resolve(row["place_id"]).label == row["place"]
    assert resolver.resolve(f"{city}, {other.name}").place_id == twin["place_id"]


# Cities that share their name with an area: the area holding them
# (Madrid, Lagos, Cairo, Beijing, Jakarta) or another one (Washington).
SAME_NAMED_AS_AN_AREA = {
    "Washington",
    "Lagos",
    "Cairo",
    "Madrid",
    "Beijing",
    "Jakarta",
    "Berlin",  # the ISO 3166-2 name of DE-BE
}


def test_city_name_alone_is_refused_when_a_town_elsewhere_shares_it():
    """B190 asked about Bristol, UK: a bare "Bristol" is never our Bristol."""

    error = _refused(REAL, "Bristol")
    assert error.kind == "ambiguous"
    assert error.matches[0]["place"] == "Bristol, VA"
    others = [m for m in error.matches if m["kind"] == "not_prepared"]
    assert {"GB", "US"} <= {m["country_iso2"] for m in others}
    assert "place_id" not in others[0]
    for name in ("Arlington", "Richmond", "Norfolk", "Santiago", "Phoenix"):
        assert _refused(REAL, name).kind == "ambiguous", name
    for name in ("Sydney", "Berlin", "Fairfax", "Roanoke", "Blacksburg"):
        assert _refused(REAL, name).kind == "ambiguous", name
    # A region that holds only our town still resolves.
    assert REAL.resolve("Bristol, VA").label == "Bristol, VA"
    assert REAL.resolve("Bristol (Virginia)").label == "Bristol, VA"
    assert REAL.resolve("Sydney, Australia").label == "Sydney, Australia"
    assert REAL.resolve("Berlin, Germany").label == "Berlin, Germany"
    # A country holding another town of that name does not.
    assert _refused(REAL, "Bristol, US").kind == "ambiguous"
    assert _refused(REAL, "Bristol (USA)").kind == "ambiguous"
    # The name repeated in brackets fits every Bristol, so all stay listed.
    for query in (
        "Bristol (Bristol)",
        "Bristol (USA) (Bristol)",
        "Bristol, Bristol",
        "Bristol, Bristol (USA)",
    ):
        assert _refused(REAL, query).kind == "ambiguous", query
    # "Berlin" is also the ISO 3166-2 name of the state of Berlin (DE-BE).
    for query in ("Berlin, DEU", "Berlin (Germany)", "Berlin, Germany, DE"):
        error = _refused(REAL, query)
        assert error.kind in ("ambiguous", "unknown"), query
    assert _refused(REAL, "Berlin, DEU").kind == "ambiguous"
    assert {m.get("code") for m in _refused(REAL, "Berlin, DEU").matches} >= {"DE-BE"}
    assert _refused(REAL, "Berlin").kind == "ambiguous"
    assert REAL.resolve("Berlin, DE-BE").label == "Berlin, Germany"
    # A region we do not know is not guessed.
    assert _refused(REAL, "Bristol, England").kind == "unknown"


def test_city_name_alone_resolves_unless_it_is_also_an_area():
    for row in ROWS:
        city = row["place"].split(",")[0]
        if city in SAME_NAMED_AS_AN_AREA or _towns(city):
            # "Madrid" may be the city, the region around it or a town
            # elsewhere: all listed, ours first.
            error = _refused(REAL, city)
            assert error.kind == "ambiguous"
            assert error.matches[0]["place"] == row["place"]
            kinds = {m["kind"] for m in error.matches[1:]}
            assert kinds <= {"subdivision", "not_prepared"} and kinds
        else:
            assert REAL.resolve(city).label == row["place"]


@pytest.mark.parametrize(
    "query, label",
    [
        # The rejected forms of 13 and 14 October (01A-152 finding 8).
        ("Fairfax, Virginia", "Fairfax, VA (GMU)"),
        ("George Mason University, Fairfax", "Fairfax, VA (GMU)"),
        ("Nairobi", "Nairobi, Kenya"),
        ("Reykjavik", "Reykjavik, Iceland"),
        ("Virginia Beach", "Virginia Beach, VA"),
        ("Fairfax, VA", "Fairfax, VA (GMU)"),
        # Other spellings and reviewed aliases.
        ("Reykjavík", "Reykjavik, Iceland"),
        ("Peking", "Beijing, China"),
        ("GMU", "Fairfax, VA (GMU)"),
        ("George Mason University", "Fairfax, VA (GMU)"),
        ("Washington DC", "Washington, DC"),
        ("Washington, D.C.", "Washington, DC"),
        ("Washington D.C.", "Washington, DC"),
        ("Richmond VA", "Richmond, VA"),
        ("Phoenix, Arizona", "Phoenix, US"),
        ("Seattle, Washington", "Seattle, US"),
        ("Sydney, New South Wales", "Sydney, Australia"),
        ("Madrid, Madrid", "Madrid, Spain"),
        ("Calama", "Calama, Chile (Atacama)"),
    ],
)
def test_common_names_resolve(query, label):
    assert REAL.resolve(query).label == label


def test_a_name_with_two_meanings_is_refused_with_both():
    for query in ("Washington", "washington", "Washington, US", "Washington, USA"):
        error = _refused(REAL, query)
        assert error.kind == "ambiguous"
        kinds = [m["kind"] for m in error.matches]
        assert kinds[:2] == ["city", "subdivision"]
        assert set(kinds[2:]) <= {"not_prepared"}
        assert error.matches[0]["place"] == "Washington, DC"
        assert error.matches[0]["place_id"] == "geonames:4140963"
        assert error.matches[1]["code"] == "US-WA"
        assert error.matches[1]["prepared_places"] == ["Seattle, US"]


@pytest.mark.parametrize(
    "query, code, count",
    [
        ("Virginia", "US-VA", 10),
        ("US-VA", "US-VA", 10),
        ("VA", "US-VA", 10),
        ("Spain", "ESP", 1),
        ("ESP", "ESP", 1),
        ("ES", "ESP", 1),
        ("Chile", "CHL", 2),
        ("United States", "USA", 13),
        ("USA", "USA", 13),
        ("Delhi", "IN-DL", 1),
        ("New South Wales", "AU-NSW", 1),
    ],
)
def test_a_country_or_subdivision_is_never_answered_with_a_city(query, code, count):
    error = _refused(REAL, query)
    assert error.kind == "area_not_a_place"
    assert [m["code"] for m in error.matches] == [code]
    assert len(error.matches[0]["prepared_places"]) == count
    assert error.matches[0]["kind"] in ("country", "subdivision")


@pytest.mark.parametrize(
    "query",
    ["Atlantis", "", "   ", "geonames:999", "geonames:0", "3117735", "Paris, France"],
)
def test_unknown_names_are_refused(query):
    error = _refused(REAL, query)
    assert error.kind == "unknown"
    assert error.matches == ()


def test_a_city_in_the_wrong_region_is_not_moved():
    error = _refused(REAL, "Madrid, Germany")
    assert error.kind == "unknown"
    assert [m["place"] for m in error.matches] == ["Madrid, Spain"]
    error = _refused(REAL, "Bristol, Tennessee")
    assert error.kind == "unknown"
    assert [m["place"] for m in error.matches] == ["Bristol, VA"]


def test_every_name_form_gives_one_place_or_an_error_never_two():
    """Property: resolution is a function; no name maps to two places."""

    forms = set()
    for city in REAL.cities:
        forms |= set(city.names) | {city.label, city.place_id}
    for area in REAL.areas:
        forms |= set(area.names)
    for form in sorted(forms):
        try:
            found = REAL.resolve(form)
        except pr.PlaceError as error:
            assert error.kind in ("ambiguous", "area_not_a_place", "unknown")
            continue
        assert found in REAL.cities


def test_messages_say_nothing_was_chosen():
    assert "none was chosen" in _refused(REAL, "Washington").message()
    assert "no city inside it was substituted" in _refused(REAL, "Spain").message()
    assert "no other place was substituted" in _refused(REAL, "Atlantis").message()
    payload = _refused(REAL, "Spain").payload()
    assert set(payload) == {"kind", "query", "matches"}


# ------------------------------------------------- same-name cases, invented


def _place(label, number, iso2, iso3, division):
    return {
        "place": label,
        "place_id": f"geonames:{number}",
        "country_iso2": iso2,
        "country_iso3": iso3,
        "subdivision_iso": division,
    }


def _area(kind, code, iso2, iso3, name, admin1=""):
    return {
        "kind": kind,
        "code": code,
        "country_iso2": iso2,
        "country_iso3": iso3,
        "admin1_geonames": admin1,
        "name": name,
        "ascii_name": name,
    }


WORLD = pr.Resolver(
    [
        _place("Paris, France", 1, "FR", "FRA", "FR-IDF"),
        _place("Paris, TX", 2, "US", "USA", "US-TX"),
        _place("Paris, TN", 3, "US", "USA", "US-TN"),
        _place("Springfield, IL", 4, "US", "USA", "US-IL"),
        _place("Springfield, MO", 5, "US", "USA", "US-MO"),
        _place("Atlanta, GA", 6, "US", "USA", "US-GA"),
        _place("Tbilisi, Georgia", 7, "GE", "GEO", "GE-TB"),
        _place("Singapore, Singapore", 8, "SG", "SGP", "SG-01"),
        _place("Luxembourg, Luxembourg", 9, "LU", "LUX", "LU-LU"),
        _place("Mexico City, Mexico", 10, "MX", "MEX", "MX-CMX"),
        _place("Washington, DC", 11, "US", "USA", "US-DC"),
        _place("Seattle, WA", 12, "US", "USA", "US-WA"),
        _place("Georgia, VT", 13, "US", "USA", "US-VT"),
    ],
    [
        _area("country", "FRA", "FR", "FRA", "France"),
        _area("country", "USA", "US", "USA", "United States"),
        _area("country", "GEO", "GE", "GEO", "Georgia"),
        _area("country", "SGP", "SG", "SGP", "Singapore"),
        _area("country", "LUX", "LU", "LUX", "Luxembourg"),
        _area("country", "MEX", "MX", "MEX", "Mexico"),
        _area("subdivision", "US-TX", "US", "USA", "Texas", "US.TX"),
        _area("subdivision", "US-TN", "US", "USA", "Tennessee", "US.TN"),
        _area("subdivision", "US-IL", "US", "USA", "Illinois", "US.IL"),
        _area("subdivision", "US-MO", "US", "USA", "Missouri", "US.MO"),
        _area("subdivision", "US-GA", "US", "USA", "Georgia", "US.GA"),
        _area("subdivision", "US-WA", "US", "USA", "Washington", "US.WA"),
        _area("subdivision", "US-DC", "US", "USA", "District of Columbia", "US.DC"),
        _area("subdivision", "US-VT", "US", "USA", "Vermont", "US.VT"),
        _area("subdivision", "LU-LU", "LU", "LUX", "Luxembourg", "LU.03"),
        _area("subdivision", "MX-CMX", "MX", "MEX", "Mexico City", "MX.09"),
    ],
    [("geonames:10", "CDMX")],
)


def test_same_name_cities_are_ambiguous_until_narrowed():
    error = _refused(WORLD, "Paris")
    assert error.kind == "ambiguous"
    assert [m["place"] for m in error.matches] == [
        "Paris, France",
        "Paris, TX",
        "Paris, TN",
    ]
    assert len({m["place_id"] for m in error.matches}) == 3
    assert WORLD.resolve("Paris, France").place_id == "geonames:1"
    assert WORLD.resolve("Paris, FRA").place_id == "geonames:1"
    assert WORLD.resolve("Paris, Texas").place_id == "geonames:2"
    assert WORLD.resolve("Paris, US-TX").place_id == "geonames:2"
    assert WORLD.resolve("Paris TN").place_id == "geonames:3"
    assert WORLD.resolve("geonames:3").label == "Paris, TN"
    # The country alone still leaves two.
    error = _refused(WORLD, "Paris, USA")
    assert error.kind == "ambiguous"
    assert [m["place"] for m in error.matches] == ["Paris, TX", "Paris, TN"]
    assert _refused(WORLD, "Paris, Germany").kind == "unknown"


def test_springfield():
    assert _refused(WORLD, "Springfield").kind == "ambiguous"
    assert _refused(WORLD, "Springfield, US").kind == "ambiguous"
    assert WORLD.resolve("Springfield, Illinois").label == "Springfield, IL"
    assert WORLD.resolve("Springfield MO").label == "Springfield, MO"


def test_georgia_the_country_the_state_and_a_town():
    """Three meanings: a country, a US state, and a town in Vermont."""

    error = _refused(WORLD, "Georgia")
    assert error.kind == "ambiguous"
    kinds = [(m["kind"], m.get("code") or m["place"]) for m in error.matches]
    assert kinds == [
        ("city", "Georgia, VT"),
        ("country", "GEO"),
        ("subdivision", "US-GA"),
    ]
    by_code = {m.get("code"): m for m in error.matches}
    assert by_code["GEO"]["prepared_places"] == ["Tbilisi, Georgia"]
    assert by_code["US-GA"]["prepared_places"] == ["Atlanta, GA"]
    # Codes and regions separate them.
    assert _refused(WORLD, "GEO").matches[0]["code"] == "GEO"
    assert _refused(WORLD, "US-GA").matches[0]["code"] == "US-GA"
    assert WORLD.resolve("Georgia, Vermont").label == "Georgia, VT"
    assert WORLD.resolve("Atlanta, Georgia").label == "Atlanta, GA"
    assert WORLD.resolve("Tbilisi, Georgia").label == "Tbilisi, Georgia"
    assert WORLD.resolve("Tbilisi, GEO").label == "Tbilisi, Georgia"
    # A city is never moved into the other Georgia.
    assert _refused(WORLD, "Atlanta, GEO").kind == "unknown"
    assert _refused(WORLD, "Tbilisi, US-GA").kind == "unknown"
    # "Georgia, US" is the state or the Vermont town: refused with both.
    error = _refused(WORLD, "Georgia, US")
    assert error.kind == "ambiguous"
    assert {m.get("code") or m["place"] for m in error.matches} == {
        "Georgia, VT",
        "US-GA",
    }


def test_city_states_are_ambiguous_with_the_same_named_country():
    # The city or the country of the same name: never one chosen silently.
    assert _refused(WORLD, "Singapore").kind == "ambiguous"
    assert _refused(WORLD, "Luxembourg").kind == "ambiguous"
    assert WORLD.resolve("Singapore, Singapore").label == "Singapore, Singapore"
    assert WORLD.resolve("Luxembourg, Luxembourg").label == "Luxembourg, Luxembourg"
    # The country code is the country, not the city.
    assert _refused(WORLD, "SGP").kind == "area_not_a_place"
    assert _refused(WORLD, "LUX").matches[0]["kind"] == "country"


def test_mexico_is_the_country_and_mexico_city_is_the_city():
    error = _refused(WORLD, "Mexico")
    assert error.kind == "area_not_a_place"
    assert error.matches[0]["code"] == "MEX"
    assert error.matches[0]["prepared_places"] == ["Mexico City, Mexico"]
    # The city, or the subdivision of the same name (MX-CMX).
    assert _refused(WORLD, "Mexico City").kind == "ambiguous"
    assert WORLD.resolve("CDMX").label == "Mexico City, Mexico"
    assert WORLD.resolve("Mexico City, Mexico").label == "Mexico City, Mexico"


def test_washington_the_city_and_the_state():
    error = _refused(WORLD, "Washington")
    assert error.kind == "ambiguous"
    assert {m.get("code") or m["place"] for m in error.matches} == {
        "Washington, DC",
        "US-WA",
    }
    assert WORLD.resolve("Washington, DC").label == "Washington, DC"
    assert WORLD.resolve("Washington, District of Columbia").label == "Washington, DC"
    assert WORLD.resolve("Seattle, Washington").label == "Seattle, WA"


def test_two_letter_codes_never_resolve_to_a_place():
    """GA (the state) and GE (the country) are areas; neither is a city."""

    assert _refused(WORLD, "GA").matches[0]["code"] == "US-GA"
    assert _refused(WORLD, "GE").matches[0]["code"] == "GEO"
    for area in WORLD.areas:
        for name in area.names:
            if len(name) <= 3:
                assert _refused(WORLD, name).kind in ("area_not_a_place", "ambiguous")


def test_aliases_must_name_prepared_places():
    with pytest.raises(place_codes.PlaceCodesError, match="not prepared places"):
        pr.Resolver(ROWS, [], [("geonames:1", "Nowhere")])
    with pytest.raises(place_codes.PlaceCodesError, match="used twice"):
        pr.Resolver([ROWS[0], ROWS[0]], [])


def test_committed_aliases_resolve_and_do_not_collide():
    import csv

    with pr.DEFAULT_ALIASES.open(newline="", encoding="utf-8") as handle:
        aliases = list(csv.DictReader(handle))
    assert aliases
    for row in aliases:
        assert REAL.resolve(row["alias"]).place_id == row["place_id"], row["alias"]


def test_normalise():
    assert pr.normalise("  Reykjavík ") == "reykjavik"
    assert pr.normalise("Washington, D.C.") == "washington dc"
    assert pr.normalise("U.S.") == "us"
    assert pr.normalise("US-VA") == "us va"
    assert pr.normalise("St. Louis") == "st louis"


@pytest.mark.parametrize(
    "query",
    [
        "Madrid (Germany)",
        "Bristol (Tennessee)",
        "Fairfax, VA (not GMU)",
        "Fairfax (Texas)",
        "Madrid, Spain (Germany)",
        "Calama, Chile (Antarctica)",
        "Richmond (GMU)",
        "Madrid (Spain) (Germany)",
        "Madrid ()",
        "Madrid (Spain",
        "Madrid Spain)",
        "Madrid ((Spain))",
    ],
)
def test_a_bracketed_qualifier_that_does_not_fit_is_refused(query):
    """Brackets are not ignored: a qualifier must agree with the place."""

    error = _refused(REAL, query)
    assert error.kind == "unknown"


@pytest.mark.parametrize(
    "query, label",
    [
        ("Fairfax (GMU)", "Fairfax, VA (GMU)"),
        ("Fairfax (Virginia)", "Fairfax, VA (GMU)"),
        ("Fairfax, Virginia (GMU)", "Fairfax, VA (GMU)"),
        ("Fairfax, VA (George Mason University)", "Fairfax, VA (GMU)"),
        ("Calama (Atacama)", "Calama, Chile (Atacama)"),
        ("Calama, CHL (Atacama)", "Calama, Chile (Atacama)"),
        ("Bristol (Virginia)", "Bristol, VA"),
    ],
)
def test_a_bracketed_qualifier_that_fits_is_accepted(query, label):
    assert REAL.resolve(query).label == label


def test_a_refused_qualifier_lists_the_place_it_did_not_fit():
    error = _refused(REAL, "Madrid (Germany)")
    assert [m["place"] for m in error.matches] == ["Madrid, Spain"]
    # The same holds for the invented list.
    assert _refused(WORLD, "Paris (Germany)").kind == "unknown"
    assert _refused(WORLD, "Atlanta (GEO)").kind == "unknown"
    assert WORLD.resolve("Atlanta (US-GA)").label == "Atlanta, GA"


@pytest.mark.parametrize(
    "query",
    [
        "Madrid Germany",
        "Madrid, Spain, Germany",
        "Richmond, VA, UK",
        "North Madrid",
        "Fairfax County",
        "Madrid Madrid Germany",
        "Not Madrid",
        "geonames:3117735 Germany",
        "geonames:3117735, Germany",
    ],
)
def test_extra_words_are_never_dropped(query):
    """Every word of a name must be accounted for, or it is refused."""

    assert _refused(REAL, query).kind == "unknown"


@pytest.mark.parametrize(
    "query",
    [
        "Madrid 德国",
        "Madrid, Spain 德国",
        "Madrid, 德国",
        "Madrid (德国)",
        "Мадрид",
        "Madrid Испания",
        "Madrid é",
        "Madrid_Germany",
        "geonames:3117735 德国",
    ],
)
def test_words_in_other_scripts_are_not_dropped(query):
    """A word the resolver cannot read is a reason to refuse, not to ignore."""

    assert _refused(REAL, query).kind == "unknown"


def test_normalise_keeps_letters_of_every_script():
    assert pr.normalise("Madrid 德国") == "madrid 德国"
    assert pr.normalise("Мадрид") == "мадрид"
    assert pr.normalise("Reykjavík") == "reykjavik"
    assert pr.normalise("a_b") == "ab"  # initials are joined
    assert pr.normalise("Madrid_Germany") == "madrid germany"


def test_a_bracketed_qualifier_can_choose_between_matches():
    assert REAL.resolve("Washington (DC)").label == "Washington, DC"
    assert REAL.resolve("Washington (D.C.)").label == "Washington, DC"
    assert REAL.resolve("Washington (District of Columbia)").label == "Washington, DC"
    # The country alone does not choose between the city and the state.
    assert _refused(REAL, "Washington (USA)").kind == "ambiguous"
    nothing = _refused(REAL, "Washington (Germany)")
    assert nothing.kind == "unknown"  # as for "Washington, Germany"
    assert [m["place"] for m in nothing.matches] == ["Washington, DC"]
    assert _refused(REAL, "Washington, Germany").kind == "unknown"
    assert _refused(REAL, "Virginia (Germany)").kind == "unknown"
    assert _refused(REAL, "Virginia (Germany)").matches == ()
    assert _refused(REAL, "Spain (USA)").kind == "unknown"
    fits = _refused(REAL, "Virginia (USA)")
    assert fits.kind == "area_not_a_place"
    assert [m["code"] for m in fits.matches] == ["US-VA"]
    assert WORLD.resolve("Paris (France)").label == "Paris, France"
    assert WORLD.resolve("Paris (Texas)").label == "Paris, TX"
    assert WORLD.resolve("Paris (US-TN)").label == "Paris, TN"
    assert WORLD.resolve("Springfield (Missouri)").label == "Springfield, MO"
    still = _refused(WORLD, "Paris (USA)")
    assert still.kind == "ambiguous"
    assert [m["place"] for m in still.matches] == ["Paris, TX", "Paris, TN"]
    assert _refused(WORLD, "Paris (Germany)").kind == "unknown"
    assert _refused(WORLD, "Georgia (Germany)").kind == "unknown"
    assert WORLD.resolve("Georgia (Vermont)").label == "Georgia, VT"
    # The state itself, named in brackets, is an area, not a place.
    state = _refused(REAL, "Washington (WA)")
    assert state.kind == "area_not_a_place"
    assert [m["code"] for m in state.matches] == ["US-WA"]


@pytest.mark.parametrize(
    "query",
    [
        "Madrid 🇩🇪",
        "Madrid 🇪🇸",
        "Madrid ≠ Spain",
        "Madrid + Germany",
        "Madrid | Germany",
        "Madrid <Germany>",
        "Madrid [Germany]",
        "Madrid {Germany}",
        "Madrid = Berlin",
        "Madrid * ",
        "Madrid\x00",
    ],
)
def test_symbols_that_cannot_be_read_are_refused_not_ignored(query):
    assert _refused(REAL, query).kind == "unknown"


@pytest.mark.parametrize(
    "query, label",
    [
        ("Nairobi - Kenya", "Nairobi, Kenya"),
        ("Nairobi/Kenya", "Nairobi, Kenya"),
        ("Nairobi: Kenya", "Nairobi, Kenya"),
        ("Nairobi;Kenya", "Nairobi, Kenya"),
        ("Washington, D.C.", "Washington, DC"),
        ("Reykjavík, Iceland", "Reykjavik, Iceland"),
    ],
)
def test_ordinary_punctuation_only_separates_words(query, label):
    assert REAL.resolve(query).label == label


def test_accents_typed_either_way_are_the_same_name():
    """Precomposed and decomposed accents resolve alike."""

    import unicodedata

    composed = "Reykjav\u00edk"
    decomposed = "Reykjavi\u0301k"
    assert composed != decomposed
    assert unicodedata.normalize("NFC", decomposed) == composed
    for name in (composed, decomposed, f"{decomposed}, Iceland", f"{decomposed} (ISL)"):
        assert REAL.resolve(name).label == "Reykjavik, Iceland", name
    # Beijing is the city or the municipality; the accent does not hide that.
    assert _refused(REAL, "Bei\u0301jing, China").kind == "ambiguous"
    assert REAL.resolve("Bei\u0301jing, CN-BJ").label == "Beijing, China"
    # A combining mark does not smuggle in an unreadable symbol.
    assert _refused(REAL, "Madrid \u0301\U0001f1e9\U0001f1ea").kind == "unknown"


@pytest.mark.parametrize(
    "query",
    [
        "Madrid",
        "Madrid.",
        "Madrid (Spain)",
        "Madrid (ESP)",
        "Madrid (Spain) (ES-MD)",
        "Madrid, ESP",
        "Madrid Spain",
        "Madrid;Spain",
    ],
)
def test_madrid_alone_is_the_city_or_the_region(query):
    """A qualifier that fits both meanings leaves both; none is chosen."""

    error = _refused(REAL, query)
    assert error.kind == "ambiguous"
    # Madrid in Colombia and Mexico are listed too when no country is given.
    listed = [m.get("place") or m.get("code") for m in error.matches]
    assert listed[:2] == ["Madrid, Spain", "ES-MD"]
    assert all(m["kind"] == "not_prepared" for m in error.matches[2:])
