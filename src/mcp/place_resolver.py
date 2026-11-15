"""Resolve a place argument to one prepared place, or say why not.

Used by the MCP server only when ``TEAM_AURORA_PLACE_CODES=on`` (off by
default; with it off the server never imports this module). A place argument
may then be:

* a place ID (``geonames:3117735``);
* the prepared label (``Madrid, Spain``), exactly as before;
* a common name: the city alone (``Madrid``), the city with its state,
  subdivision or country by name or code (``Fairfax, Virginia``,
  ``Fairfax, US-VA``, ``Madrid, ES-MD``, ``Richmond VA``), or a reviewed alias
  from ``config/place_aliases.csv`` (``Peking``, ``GMU``).

The result is exactly one prepared place or a :class:`PlaceError` that lists
the matching places. Nothing is ever picked silently:

* a name that fits several prepared places is ``ambiguous``;
* a name that is a country or a subdivision (``Spain``, ``Virginia``,
  ``US-VA``) is ``area_not_a_place``: the tools return values for points, so
  an area is never answered with a city inside it. The error lists the
  prepared places in that area;
* a name that fits a city and also an area of the same name is
  ``ambiguous``, whether the area holds the city (``Madrid``: the city or
  the region) or not (``Washington``: the city in DC or the state);
* a bare city name that is also the name of a town elsewhere with at least
  1,000 people (GeoNames, ``data/processed/place_name_clashes.csv``) is
  ``ambiguous``: ``Bristol`` may be Bristol, VA or Bristol in England. The
  other towns are listed as ``not_prepared``; a state or country that holds
  only our place (``Bristol, VA``) still resolves;
* anything else is ``unknown``.

The codes come from the place list (``place_codes.read_place_codes``) and the
areas from ``data/processed/place_areas.csv``; both are written by
``scripts/data/build_place_codes.py``. See
``docs/design/place-codes-and-scaling.md``.
"""

from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from src.mcp import place_codes

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_AREAS = ROOT / "data" / "processed" / "place_areas.csv"
DEFAULT_ALIASES = ROOT / "config" / "place_aliases.csv"
DEFAULT_CLASHES = ROOT / "data" / "processed" / "place_name_clashes.csv"
# ISO 3166-2 names where GeoNames spells the subdivision differently
# ("State of Berlin" is "Berlin" in ISO 3166-2).
DEFAULT_CROSSWALK = ROOT / "config" / "place_codes_admin1_to_iso3166_2.csv"
PLACE_ID = re.compile(r"geonames:[1-9][0-9]*")
UNREADABLE = re.compile(r"[^\w\s,.;:'’\-()/&]")


def normalise(text: str) -> str:
    """Lower case, no accents or punctuation, single spaces.

    Initials are joined, so "D.C." and "U.S." read as "dc" and "us".
    """

    decomposed = unicodedata.normalize("NFKD", text)
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    # Letters and digits of every script are kept, so a word in another
    # script is never dropped; only punctuation and spaces separate words.
    words = re.sub(r"[\W_]+", " ", plain.casefold()).split()
    joined: list[str] = []
    for word in words:
        if len(word) == 1 and joined and joined[-1][1]:
            joined[-1] = (joined[-1][0] + word, True)
        else:
            joined.append((word, len(word) == 1))
    return " ".join(word for word, _ in joined)


@dataclass(frozen=True)
class City:
    """One prepared place (a point the tools can answer for)."""

    label: str
    place_id: str
    country_iso2: str
    country_iso3: str
    subdivision_iso: str
    names: frozenset[str]
    qualifier: str = ""  # the bracketed part of the label, normalised

    def match(self) -> dict:
        return {
            "place": self.label,
            "place_id": self.place_id,
            "kind": "city",
            "country": self.country_iso3,
            "subdivision": self.subdivision_iso,
        }


@dataclass(frozen=True)
class Area:
    """A country or first-level subdivision: known, but not a point."""

    kind: str
    code: str
    name: str
    country_iso2: str
    names: frozenset[str]
    admin1: str = ""  # GeoNames first-level code, "US.VA"; empty for a country

    def contains(self, city: City) -> bool:
        if self.kind == "country":
            return city.country_iso2 == self.country_iso2
        return city.subdivision_iso == self.code

    def match(self, cities: tuple[City, ...]) -> dict:
        return {
            "name": self.name,
            "kind": self.kind,
            "code": self.code,
            "prepared_places": [c.label for c in cities if self.contains(c)],
        }

    def holds(self, other: "OtherPlace") -> bool:
        if self.kind == "country":
            return other.country_iso2 == self.country_iso2
        return bool(self.admin1) and other.admin1 == self.admin1


@dataclass(frozen=True)
class OtherPlace:
    """A town elsewhere with a prepared city's name: known, but not prepared."""

    name: str
    geonames_id: str
    geonames_name: str
    country_iso2: str
    admin1: str

    def match(self) -> dict:
        return {
            "name": self.geonames_name,
            "kind": "not_prepared",
            "geonames_id": self.geonames_id,
            "country_iso2": self.country_iso2,
            "admin1_geonames": self.admin1,
        }


class PlaceError(Exception):
    """A place argument that does not name exactly one prepared place.

    ``kind`` is "ambiguous", "area_not_a_place" or "unknown"; ``matches``
    lists the places (and areas) the name could mean.
    """

    def __init__(self, kind: str, query: str, matches: tuple[dict, ...] = ()):
        super().__init__(kind, query)
        self.kind = kind
        self.query = query
        self.matches = tuple(matches)

    def message(self) -> str:
        if self.kind == "ambiguous":
            return (
                f"'{self.query}' matches more than one place; none was chosen. "
                "Use the place_id or exact label of one of the matches."
            )
        if self.kind == "area_not_a_place":
            return (
                f"'{self.query}' is a country or subdivision, not a prepared "
                "place; no city inside it was substituted. Use the place_id or "
                "exact label of one of its prepared places."
            )
        return (
            f"'{self.query}' is not a prepared place, a place_id or a known "
            "name of one; no other place was substituted."
        )

    def payload(self) -> dict:
        return {
            "kind": self.kind,
            "query": self.query,
            "matches": list(self.matches),
        }


def _label_parts(label: str) -> tuple[str, str]:
    """(city, region) of a label such as 'Fairfax, VA (GMU)'."""

    head = re.sub(r"\([^()]*\)", "", label)
    city, _, region = head.partition(",")
    return city.strip(), region.strip()


class Resolver:
    """Names and codes of the prepared places and the areas they lie in."""

    def __init__(self, rows, areas, aliases=(), others=()):
        """``rows``: place-list rows; ``areas``: area rows; ``aliases``:
        (place_id, alias) pairs; ``others``: rows of towns elsewhere with a
        prepared city's name (``place_name_clashes.csv``)."""

        extra: dict[str, set[str]] = {}
        for place_id, alias in aliases:
            extra.setdefault(place_id, set()).add(normalise(alias))
        cities = []
        for row in rows:
            city, _ = _label_parts(row["place"])
            names = {normalise(city)} | extra.pop(row["place_id"], set())
            cities.append(
                City(
                    label=row["place"],
                    place_id=row["place_id"],
                    country_iso2=row["country_iso2"],
                    country_iso3=row["country_iso3"],
                    subdivision_iso=row["subdivision_iso"],
                    names=frozenset(names - {""}),
                    qualifier=normalise(
                        " ".join(re.findall(r"\(([^()]*)\)", row["place"]))
                    ),
                )
            )
        if extra:
            raise place_codes.PlaceCodesError(
                "Aliases name place IDs that are not prepared places: "
                + ", ".join(sorted(extra))
            )
        self.cities: tuple[City, ...] = tuple(cities)
        self.areas: tuple[Area, ...] = tuple(self._area(area) for area in areas)
        self._others: dict[str, list[OtherPlace]] = {}
        for row in others:
            other = OtherPlace(
                name=normalise(row["name"]),
                geonames_id=row["geonames_id"],
                geonames_name=row["geonames_name"],
                country_iso2=row["country_iso2"],
                admin1=row.get("admin1_geonames") or "",
            )
            self._others.setdefault(other.name, []).append(other)
        self._by_label = {c.label.strip().casefold(): c for c in self.cities}
        self._by_id = {c.place_id: c for c in self.cities}
        if len(self._by_id) != len(self.cities):
            raise place_codes.PlaceCodesError("A place ID is used twice.")

    @staticmethod
    def _area(row) -> Area:
        names = {normalise(row["name"]), normalise(row.get("ascii_name") or "")}
        names.add(normalise(row.get("iso_name") or ""))
        names.add(normalise(row["code"]))
        if row["kind"] == "country":
            # Three-letter and two-letter country codes ("ESP", "ES").
            names.add(normalise(row["country_iso2"]))
        else:
            # "US-VA" is also written "VA"; GeoNames writes "US.VA".
            names.add(normalise(row["code"].split("-", 1)[1]))
            names.add(normalise(row.get("admin1_geonames") or ""))
        return Area(
            kind=row["kind"],
            code=row["code"],
            name=row["name"],
            country_iso2=row["country_iso2"],
            names=frozenset(names - {""}),
            admin1=row.get("admin1_geonames") or "",
        )

    # ------------------------------------------------------------- matching

    def _named(self, name: str) -> list[City]:
        return [city for city in self.cities if name in city.names]

    def _areas_named(self, name: str) -> list[Area]:
        return [area for area in self.areas if name in area.names]

    def _in_region(self, head: str, tail: str, query: str) -> City | None:
        """The one city named ``head`` inside the area named ``tail``.

        None when ``tail`` names no known area or no city named ``head`` lies
        in it. Raises PlaceError when several do, or when ``head`` is also a
        subdivision of that country that is a different place ("Washington,
        US": the city in DC or the state).
        """

        regions = self._areas_named(tail)
        if not regions:
            return None
        found = [
            city
            for city in self._named(head)
            if any(region.contains(city) for region in regions)
        ]
        countries = {r.country_iso2 for r in regions if r.kind == "country"}
        other_areas = [
            area
            for area in self._areas_named(head)
            if area.kind == "subdivision" and area.country_iso2 in countries
        ]
        towns = [
            other
            for other in self._others.get(head, ())
            if any(region.holds(other) for region in regions)
        ]
        if found and (len(found) > 1 or other_areas or towns):
            raise self._error("ambiguous", query, found, other_areas, towns)
        if other_areas:
            raise self._error("area_not_a_place", query, (), other_areas)
        return found[0] if found else None

    def _error(self, kind, query, cities=(), areas=(), others=()) -> PlaceError:
        matches = [city.match() for city in cities]
        matches += [area.match(self.cities) for area in areas]
        matches += [other.match() for other in others]
        return PlaceError(kind, query, tuple(matches))

    def resolve(self, query: str) -> City:
        """The one prepared place ``query`` names, or raise PlaceError."""

        text = query.strip()
        if PLACE_ID.fullmatch(text):
            if text in self._by_id:
                return self._by_id[text]
            raise self._error("unknown", query)
        exact = self._by_label.get(text.casefold())
        if exact is not None:
            return exact
        # Only letters, digits, spaces and ordinary name punctuation can be
        # read. Anything else (a flag emoji, a symbol) might carry meaning,
        # so the name is refused instead of being matched without it.
        # Accents are checked after they are separated from their letters, so
        # "Reykjavík" is readable whether the accent is typed as part of the
        # letter or as a combining mark after it.
        decomposed = unicodedata.normalize("NFKD", text)
        if UNREADABLE.search(
            "".join(c for c in decomposed if not unicodedata.combining(c))
        ):
            raise self._error("unknown", query)
        # Text in brackets is a qualifier, not noise: the place is resolved
        # without it and must then agree with every qualifier.
        qualifiers = [normalise(q) for q in re.findall(r"\(([^()]*)\)", text)]
        if "(" in text or ")" in text:
            rest = re.sub(r"\([^()]*\)", " ", text)
            if "(" in rest or ")" in rest or not all(qualifiers):
                raise self._error("unknown", query)
            try:
                city = self._resolve_plain(rest, query)
            except PlaceError as error:
                if error.kind == "unknown":
                    raise
                # The name alone is ambiguous or an area. Keep only what the
                # qualifiers fit: "Washington (DC)" and "Paris (France)"
                # leave one place; "Washington (USA)" still leaves the city
                # and the state; "Washington (Germany)" leaves nothing.
                labels = {match.get("place") for match in error.matches}
                codes = {match.get("code") for match in error.matches}
                town_ids = {match.get("geonames_id") for match in error.matches}
                named = [city for city in self.cities if city.label in labels]
                fitting = [
                    city
                    for city in named
                    if all(self._agrees(city, q) for q in qualifiers)
                ]
                areas = [
                    area
                    for area in self.areas
                    if area.code in codes
                    and all(self._area_agrees(area, q) for q in qualifiers)
                ]
                towns = [
                    other
                    for others in self._others.values()
                    for other in others
                    if other.geonames_id in town_ids
                    and all(self._other_agrees(other, q) for q in qualifiers)
                ]
                if len(fitting) == 1 and not areas and not towns:
                    return fitting[0]
                if fitting:
                    raise self._error(
                        "ambiguous", query, fitting, areas, towns
                    ) from None
                if areas:
                    raise self._error("area_not_a_place", query, (), areas) from None
                # Nothing fits the qualifiers: unknown. Cities of that name
                # are listed, as for "Madrid, Germany"; none is chosen.
                raise self._error("unknown", query, named) from None
            for qualifier in qualifiers:
                if not self._agrees(city, qualifier):
                    raise self._error("unknown", query, [city])
            return city
        return self._resolve_plain(text, query)

    def _agrees(self, city: City, qualifier: str) -> bool:
        """True if ``qualifier`` is a name of the city or of an area holding it."""

        if qualifier in city.names or qualifier == city.qualifier:
            return True
        return any(area.contains(city) for area in self._areas_named(qualifier))

    def _other_agrees(self, other: OtherPlace, qualifier: str) -> bool:
        """True if ``qualifier`` is the town's name or names an area holding it."""

        if qualifier == other.name:
            return True
        return any(area.holds(other) for area in self._areas_named(qualifier))

    def _area_agrees(self, area: Area, qualifier: str) -> bool:
        """True if ``qualifier`` names the area or the country it lies in."""

        if qualifier in area.names:
            return True
        return any(
            region.kind == "country" and region.country_iso2 == area.country_iso2
            for region in self._areas_named(qualifier)
        )

    def _resolve_plain(self, text: str, query: str) -> City:
        """Resolve a name that has no brackets."""

        exact = self._by_label.get(" ".join(text.split()).casefold())
        if exact is not None and not exact.qualifier:
            return exact

        # "City, Region": the region must be a known area holding the city.
        plain = text
        if "," in plain:
            head, _, tail = plain.partition(",")
            head, tail = normalise(head), normalise(tail)
            found = self._in_region(head, tail, query)
            if found is not None:
                return found
            # "George Mason University, Fairfax": two names of one place.
            both = [city for city in self._named(head) if tail in city.names]
            # "Bristol, Bristol" fits every Bristol, not only ours.
            towns = [
                other
                for other in self._others.get(head, ())
                if self._other_agrees(other, tail)
            ]
            if len(both) == 1 and not towns:
                return both[0]
            if both:
                raise self._error("ambiguous", query, both, (), towns)
            # Unknown region, or the city is not in it: nothing is resolved;
            # cities of that name are listed, not chosen.
            raise self._error("unknown", query, self._named(head))

        name = normalise(plain)
        if not name:
            raise self._error("unknown", query)
        cities = self._named(name)
        areas = self._areas_named(name)
        # Any area of the same name is a second meaning, even one that holds
        # the city: "Madrid" may be the city or the region around it.
        # A town elsewhere with the same name is a third kind of meaning:
        # "Bristol" may be our Bristol, VA or Bristol in England.
        towns = self._others.get(name, []) if cities else []
        if len(cities) == 1 and not areas and not towns:
            return cities[0]
        if cities:
            raise self._error("ambiguous", query, cities, areas, towns)
        if areas:
            raise self._error("area_not_a_place", query, (), areas)

        # "Richmond VA", "Madrid Spain": a region written without a comma.
        words = name.split()
        found: dict[str, City] = {}
        for cut in range(1, len(words)):
            head, tail = " ".join(words[:cut]), " ".join(words[cut:])
            city = self._in_region(head, tail, query)
            if city is not None:
                found[city.place_id] = city
        if len(found) == 1:
            return next(iter(found.values()))
        if found:
            raise self._error("ambiguous", query, tuple(found.values()))
        raise self._error("unknown", query)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with Path(path).open(newline="", encoding="utf-8") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def load(
    places: Path | None = None,
    areas: Path | None = None,
    aliases: Path | None = None,
    clashes: Path | None = None,
    crosswalk: Path | None = None,
) -> Resolver:
    """Resolver over the committed place list, areas and aliases.

    Raises :class:`place_codes.PlaceCodesError` when the codes are missing or
    not valid, and ``OSError``/``csv.Error`` when a file cannot be read.
    """

    rows = place_codes.read_place_codes(places)
    invalid = place_codes.problems(rows)
    if invalid:
        raise place_codes.PlaceCodesError(
            "Place codes are not valid: " + "; ".join(invalid)
        )
    area_rows = _read_csv(DEFAULT_AREAS if areas is None else areas)
    invalid = place_codes.area_problems(rows, area_rows)
    iso_names = {
        row["subdivision_iso"]: row["pycountry_name"]
        for row in _read_csv(DEFAULT_CROSSWALK if crosswalk is None else crosswalk)
    }
    area_rows = [
        {**row, "iso_name": iso_names.get(row["code"], "")} for row in area_rows
    ]
    if invalid:
        raise place_codes.PlaceCodesError(
            "Place codes are not valid: " + "; ".join(invalid)
        )
    alias_rows = _read_csv(DEFAULT_ALIASES if aliases is None else aliases)
    other_rows = _read_csv(DEFAULT_CLASHES if clashes is None else clashes)
    return Resolver(
        rows,
        area_rows,
        [(row["place_id"], row["alias"]) for row in alias_rows],
        other_rows,
    )


# ------------------------------------------------------------ server helpers

PLACE_DESCRIPTION = (
    "One prepared place: its place_id (for example 'geonames:3117735'), its "
    "exact label ('Madrid, Spain') or its name with state or country "
    "('Fairfax, Virginia'). An ambiguous or unknown name returns the matching "
    "places and no data; then use one of their place_id values."
)
PLACES_DESCRIPTION = (
    "Exactly two distinct prepared places, [A, B]; value is A minus B. Each "
    "is a place_id, an exact label or a name with state or country; an "
    "ambiguous or unknown name returns the matching places and no data."
)

_LOADED: dict[tuple, Resolver] = {}


def _resolver() -> Resolver:
    """The resolver of the committed files, reloaded when one of them changes."""

    paths = (
        place_codes.DEFAULT_PLACES,
        DEFAULT_AREAS,
        DEFAULT_ALIASES,
        DEFAULT_CLASHES,
        DEFAULT_CROSSWALK,
    )
    key = tuple(
        (str(path), path.stat().st_size, path.stat().st_mtime_ns) for path in paths
    )
    if key not in _LOADED:
        _LOADED.clear()
        _LOADED[key] = load()
    return _LOADED[key]


def advertised_tools(tools):
    """Copies of the tools whose place arguments accept IDs and names.

    Only the ``place`` and ``places`` arguments change: the list of allowed
    labels is removed and the description says what is accepted. The given
    tools are not modified.
    """

    advertised = []
    for tool in tools:
        tool = tool.model_copy(deep=True)
        properties = tool.input_schema.get("properties", {})
        if "place" in properties:
            properties["place"].pop("enum", None)
            properties["place"]["description"] = PLACE_DESCRIPTION
        if "places" in properties:
            properties["places"]["items"] = {"type": "string"}
            properties["places"]["description"] = PLACES_DESCRIPTION
        advertised.append(tool)
    return advertised


def _refusal(reason: str, message: str, **extra) -> dict:
    return {
        "status": "error",
        "value": None,
        "reason": reason,
        "message": message,
        **extra,
    }


def resolve_arguments(arguments):
    """(arguments with place names replaced by labels, None) or (None, error).

    Only string values of ``place`` and of the items of ``places`` are
    resolved; anything else is left for the schema check. The error is the
    structured content of an ``invalid_parameter`` result with a
    ``place_error`` that lists the matching places.
    """

    if not isinstance(arguments, dict):
        return arguments, None
    targets = []
    if isinstance(arguments.get("place"), str):
        targets.append(("place", None))
    if isinstance(arguments.get("places"), list):
        targets += [
            ("places", index)
            for index, value in enumerate(arguments["places"])
            if isinstance(value, str)
        ]
    if not targets:
        return arguments, None
    try:
        resolver = _resolver()
    except (place_codes.PlaceCodesError, OSError, csv.Error, KeyError, ValueError):
        return None, _refusal(
            "data_access_failure", "The prepared place codes could not be read."
        )
    resolved = dict(arguments)
    if isinstance(resolved.get("places"), list):
        resolved["places"] = list(resolved["places"])
    for name, index in targets:
        value = arguments[name] if index is None else arguments[name][index]
        try:
            label = resolver.resolve(value).label
        except PlaceError as error:
            argument = name if index is None else f"{name}[{index}]"
            return None, _refusal(
                "invalid_parameter",
                error.message(),
                place_error={"argument": argument, **error.payload()},
            )
        if index is None:
            resolved[name] = label
        else:
            resolved[name][index] = label
    return resolved, None
