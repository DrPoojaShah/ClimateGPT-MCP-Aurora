"""Fill the standard place codes of the prepared places from GeoNames and ISO.

Draft card "Adopt a Standard Place-Code Convention". For every row of the
place list (``data/processed/pilot_locations.csv``) this script finds the one
GeoNames populated place the label names and writes, after the four original
columns (kept exactly as they are)::

    place_id, geonames_id, feature_kind, country_iso2, country_iso3,
    subdivision_iso, admin1_geonames, gazetteer_lat, gazetteer_lon,
    distance_to_store_point_km, match_note

It also writes ``data/processed/place_areas.csv``: the countries and
first-level divisions those places lie in, with their codes and names.

Sources (never typed by hand):

* GeoNames ``cities500.zip`` (ID, coordinates, feature class, country and
  first-level division of each populated place), ``countryInfo.txt`` (ISO
  3166-1 alpha-2 and alpha-3) and ``admin1CodesASCII.txt`` (first-level
  division names), from https://download.geonames.org/export/dump/ (CC BY 4.0).
* ``pycountry`` (ISO 3166-2 subdivision codes). GeoNames files carry no ISO
  3166-2 code, so the code is the one first-level ``pycountry`` subdivision of
  the country whose name equals the GeoNames division name. Where the two sources spell
  the name differently, ``config/place_codes_admin1_to_iso3166_2.csv`` names
  the pair; the script accepts a pair only if ``pycountry`` has that code in
  that country. It is the one reviewed, hand-maintained input.

Matching rule: exactly one GeoNames populated place must have the label's city
name, lie in the label's US state or country, and lie within ``--max-km`` of
the stored point. Zero or several matches stop the build.

``docs/provenance/place_codes_manifest.json`` records every source file (URL,
download time, size, SHA-256), the ``pycountry`` version and the outputs.
Without ``--download`` the GeoNames files, the ``pycountry`` version and
database and the crosswalk file must be the recorded ones (same SHA-256), so a
rebuild gives the same files; ``--accept-iso-inputs`` adopts a changed
``pycountry`` or crosswalk on purpose. The GeoNames rows used are also saved, as
downloaded, under ``docs/provenance/place_codes_sources/``.

    python scripts/data/build_place_codes.py --download   # fetch, then build
    python scripts/data/build_place_codes.py              # rebuild, same files
    python scripts/data/build_place_codes.py --check      # change nothing

Needs ``pycountry`` (not a server or test dependency). Sends no model request.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import unicodedata
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.mcp.place_codes import (  # noqa: E402
    CODE_COLUMNS,
    MAX_DISTANCE_KM,
    ROSTER_COLUMNS,
    distance_km,
    problems,
)

PLACES = ROOT / "data/processed/pilot_locations.csv"
AREAS = ROOT / "data/processed/place_areas.csv"
AREA_COLUMNS = (
    "kind",
    "code",
    "country_iso2",
    "country_iso3",
    "admin1_geonames",
    "name",
    "ascii_name",
)
SOURCES_DIR = ROOT / "data/raw/geonames"
MANIFEST = ROOT / "docs/provenance/place_codes_manifest.json"
EXTRACT_DIR = ROOT / "docs/provenance/place_codes_sources"
CROSSWALK = ROOT / "config/place_codes_admin1_to_iso3166_2.csv"
BASE_URL = "https://download.geonames.org/export/dump/"
SOURCE_FILES = ("cities500.zip", "countryInfo.txt", "admin1CodesASCII.txt")
EXTRACTS = {
    "cities500.zip": "cities500_rows.tsv",
    "countryInfo.txt": "countryInfo_rows.tsv",
    "admin1CodesASCII.txt": "admin1CodesASCII_rows.tsv",
}
# GeoNames feature class -> what kind of place a code identifies.
FEATURE_KIND = {"P": "city"}


class BuildError(RuntimeError):
    """The codes cannot be built; the message says which place and why."""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalise(text: str) -> str:
    """Lower case, no accents, single spaces: for comparing names only."""

    decomposed = unicodedata.normalize("NFKD", text)
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", plain.casefold()).strip()


def parse_label(label: str) -> tuple[str, str, str]:
    """(city, region, qualifier) of a label such as 'Fairfax, VA (GMU)'."""

    match = re.fullmatch(r"([^,()]+),\s*([^,()]+?)\s*(?:\(([^()]+)\))?", label.strip())
    if not match:
        raise BuildError(f"{label!r}: the label is not 'City, Region'")
    return match.group(1).strip(), match.group(2).strip(), match.group(3) or ""


def download(folder: Path) -> dict[str, str]:
    """Fetch the GeoNames files into ``folder``; return their download times."""

    folder.mkdir(parents=True, exist_ok=True)
    times = {}
    for name in SOURCE_FILES:
        request = urllib.request.Request(
            BASE_URL + name, headers={"User-Agent": "place-codes-build"}
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            (folder / name).write_bytes(response.read())
        times[name] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return times


def read_sources(folder: Path) -> dict:
    """The three GeoNames files as raw lines keyed for lookup."""

    cities = []
    with zipfile.ZipFile(folder / "cities500.zip") as archive:
        with archive.open("cities500.txt") as handle:
            for line in io.TextIOWrapper(handle, encoding="utf-8", newline="\n"):
                line = line.rstrip("\n")
                cities.append((line.split("\t"), line))
    countries, header = {}, None
    for line in (folder / "countryInfo.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("#ISO\t"):
            header = line
        if line.startswith("#") or not line.strip():
            continue
        countries[line.split("\t")[0]] = line
    if header is None:
        raise BuildError("countryInfo.txt has no '#ISO' header line")
    admin1 = {}
    text = (folder / "admin1CodesASCII.txt").read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.strip():
            admin1[line.split("\t")[0]] = line
    return {
        "cities": cities,
        "countries": countries,
        "country_header": header,
        "admin1": admin1,
    }


def read_crosswalk(path: Path) -> dict[str, str]:
    with path.open(newline="", encoding="utf-8") as handle:
        return {
            row["admin1_geonames"]: row["subdivision_iso"]
            for row in csv.DictReader(handle)
        }


def subdivision_code(admin1_key: str, admin1_line: str, crosswalk: dict) -> tuple:
    """(ISO 3166-2 code, how it was found) of one GeoNames first-level division."""

    import pycountry

    country = admin1_key.split(".")[0]
    fields = admin1_line.split("\t")
    names = {normalise(fields[1]), normalise(fields[2])}
    known = list(pycountry.subdivisions.get(country_code=country) or [])
    # A GeoNames first-level division is a first-level ISO subdivision, so a
    # province with the same name as its region (ES-M, ES-MD) cannot match.
    same_name = sorted(
        s.code for s in known if s.parent_code is None and normalise(s.name) in names
    )
    if len(same_name) == 1:
        return same_name[0], "same name in GeoNames and pycountry"
    code = crosswalk.get(admin1_key)
    if code is None:
        raise BuildError(
            f"{admin1_key} ({fields[1]}): {len(same_name)} pycountry subdivisions "
            f"have this name; add the pair to {CROSSWALK.relative_to(ROOT)}"
        )
    if code not in {s.code for s in known}:
        raise BuildError(f"{admin1_key}: {code} is not a pycountry code of {country}")
    return code, "reviewed pair in the crosswalk file, code checked in pycountry"


def match_place(row: dict, sources: dict, crosswalk: dict, max_km: float) -> tuple:
    """(code columns, evidence) of one place-list row."""

    label = row["place"]
    city, region, qualifier = parse_label(label)
    lat, lon = float(row["query_lat"]), float(row["query_lon"])
    countries = sources["countries"]
    state = None
    if region == "US":
        country = "US"
    elif re.fullmatch(r"[A-Z]{2}", region):
        country, state = "US", region
        if f"US.{state}" not in sources["admin1"]:
            raise BuildError(f"{label!r}: {state} is not a US state in GeoNames")
    else:
        named = [
            code
            for code, line in countries.items()
            if normalise(line.split("\t")[4]) == normalise(region)
        ]
        if len(named) != 1:
            raise BuildError(f"{label!r}: {len(named)} countries are named {region!r}")
        country = named[0]

    wanted = normalise(city)
    found = []
    for fields, line in sources["cities"]:
        if fields[6] not in FEATURE_KIND or fields[8] != country:
            continue
        if state is not None and fields[10] != state:
            continue
        if wanted not in (normalise(fields[1]), normalise(fields[2])):
            continue
        distance = distance_km(lat, lon, float(fields[4]), float(fields[5]))
        if distance <= max_km:
            found.append((fields, line, distance))
    if len(found) != 1:
        ids = ", ".join(fields[0] for fields, _, _ in found) or "none"
        raise BuildError(
            f"{label!r}: {len(found)} GeoNames places named {city!r} in "
            f"{state or country} within {max_km:g} km of the stored point ({ids})"
        )
    fields, line, distance = found[0]
    admin1_key = f"{fields[8]}.{fields[10]}"
    if admin1_key not in sources["admin1"]:
        raise BuildError(
            f"{label!r}: GeoNames has no first-level division {admin1_key}"
        )
    subdivision, how = subdivision_code(
        admin1_key, sources["admin1"][admin1_key], crosswalk
    )
    country_fields = countries[country].split("\t")
    # The qualifier names a site or region; the codes are those of the city the
    # label names. Whether the stored point lies inside that city's boundary
    # is not checked (GeoNames gives a point, not a boundary).
    note = f"label_qualifier={qualifier};codes=city_named_in_label" if qualifier else ""
    codes = {
        "place_id": f"geonames:{fields[0]}",
        "geonames_id": fields[0],
        "feature_kind": FEATURE_KIND[fields[6]],
        "country_iso2": country_fields[0],
        "country_iso3": country_fields[1],
        "subdivision_iso": subdivision,
        "admin1_geonames": admin1_key,
        "gazetteer_lat": fields[4],
        "gazetteer_lon": fields[5],
        "distance_to_store_point_km": f"{distance:.2f}",
        "match_note": note,
    }
    evidence = {
        "place": label,
        "geonames_id": fields[0],
        "geonames_name": fields[1],
        "geonames_feature": f"{fields[6]}.{fields[7]}",
        "subdivision_iso": subdivision,
        "subdivision_found_by": how,
        "city_line": line,
        "country": country,
        "admin1": admin1_key,
    }
    return codes, evidence


def build(places: Path, folder: Path, crosswalk_path: Path, max_km: float) -> dict:
    """Everything the build writes, as text, without writing it."""

    sources = read_sources(folder)
    crosswalk = read_crosswalk(crosswalk_path)
    with places.open(newline="", encoding="utf-8") as handle:
        roster = [
            {name: row[name] for name in ROSTER_COLUMNS}
            for row in csv.DictReader(handle)
        ]
    rows, evidence = [], []
    for row in roster:
        codes, found = match_place(row, sources, crosswalk, max_km)
        rows.append({**row, **codes})
        evidence.append(found)
    invalid = problems(rows, max_km)
    if invalid:
        raise BuildError("The built codes are not valid: " + "; ".join(invalid))

    table = io.StringIO(newline="")
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow((*ROSTER_COLUMNS, *CODE_COLUMNS))
    for row in rows:
        writer.writerow([row[name] for name in (*ROSTER_COLUMNS, *CODE_COLUMNS)])

    countries = list(dict.fromkeys(item["country"] for item in evidence))
    divisions = list(dict.fromkeys(item["admin1"] for item in evidence))
    extracts = {
        "cities500_rows.tsv": "".join(item["city_line"] + "\n" for item in evidence),
        "countryInfo_rows.tsv": sources["country_header"]
        + "\n"
        + "".join(sources["countries"][code] + "\n" for code in countries),
        "admin1CodesASCII_rows.tsv": "".join(
            sources["admin1"][key] + "\n" for key in divisions
        ),
    }
    summary = [
        {
            key: item[key]
            for key in (
                "place",
                "geonames_id",
                "geonames_name",
                "geonames_feature",
                "subdivision_iso",
                "subdivision_found_by",
            )
        }
        for item in evidence
    ]
    # Countries and first-level divisions the places lie in, with the names the
    # sources give them: what a name such as "Virginia" or "Spain" refers to.
    areas = io.StringIO(newline="")
    writer = csv.writer(areas, lineterminator="\n")
    writer.writerow(AREA_COLUMNS)
    for code in countries:
        fields = sources["countries"][code].split("\t")
        writer.writerow(
            ["country", fields[1], fields[0], fields[1], "", fields[4], fields[4]]
        )
    by_division = {row["admin1_geonames"]: row for row in rows}
    for key in divisions:
        fields = sources["admin1"][key].split("\t")
        row = by_division[key]
        writer.writerow(
            [
                "subdivision",
                row["subdivision_iso"],
                row["country_iso2"],
                row["country_iso3"],
                key,
                fields[1],
                fields[2],
            ]
        )
    return {
        "places_csv": table.getvalue(),
        "areas_csv": areas.getvalue(),
        "extracts": extracts,
        "summary": summary,
    }


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def make_manifest(built: dict, folder: Path, times: dict, max_km: float) -> dict:
    import pycountry

    database = Path(pycountry.DATABASE_DIR)
    return {
        "description": "Sources and outputs of the place codes in "
        "data/processed/pilot_locations.csv. Written by "
        "scripts/data/build_place_codes.py.",
        "licence": "GeoNames data: Creative Commons Attribution 4.0, "
        "https://www.geonames.org/ . ISO 3166-2 codes: pycountry "
        "(Debian iso-codes, LGPL-2.1).",
        "sources": [
            {
                "file": name,
                "url": BASE_URL + name,
                "downloaded_at_utc": times[name],
                "bytes": (folder / name).stat().st_size,
                "sha256": sha256(folder / name),
                "rows_used_saved_as": "docs/provenance/place_codes_sources/"
                + EXTRACTS[name],
            }
            for name in SOURCE_FILES
        ],
        "pycountry": {
            "version": pycountry.__version__,
            "iso3166_2_json_sha256": sha256(database / "iso3166-2.json"),
        },
        "crosswalk": {
            "file": str(CROSSWALK.relative_to(ROOT)),
            "sha256": sha256(CROSSWALK),
        },
        "rule": {
            "max_distance_km": max_km,
            "match": "exactly one GeoNames populated place (feature class P) with "
            "the label's city name, in the label's US state or country, within "
            "max_distance_km of the stored point",
        },
        "outputs": {
            "data/processed/pilot_locations.csv": text_sha256(built["places_csv"]),
            "data/processed/place_areas.csv": text_sha256(built["areas_csv"]),
            **{
                f"docs/provenance/place_codes_sources/{name}": text_sha256(text)
                for name, text in built["extracts"].items()
            },
        },
        "places": built["summary"],
    }


def iso_inputs() -> dict:
    """Version and SHA-256 of the ISO 3166-2 inputs in use now."""

    import pycountry

    return {
        "pycountry_version": pycountry.__version__,
        "iso3166_2_json_sha256": sha256(
            Path(pycountry.DATABASE_DIR) / "iso3166-2.json"
        ),
        "crosswalk_sha256": sha256(CROSSWALK),
    }


def check_iso_inputs(recorded: dict) -> None:
    """Refuse a rebuild whose ISO 3166-2 inputs are not the recorded ones."""

    now = iso_inputs()
    was = {
        "pycountry_version": recorded.get("pycountry", {}).get("version"),
        "iso3166_2_json_sha256": recorded.get("pycountry", {}).get(
            "iso3166_2_json_sha256"
        ),
        "crosswalk_sha256": recorded.get("crosswalk", {}).get("sha256"),
    }
    changed = [name for name in now if now[name] != was[name]]
    if changed:
        raise BuildError(
            "ISO 3166-2 inputs are not the ones recorded in the manifest ("
            + ", ".join(f"{name}: {was[name]} -> {now[name]}" for name in changed)
            + "): install the recorded pycountry version and restore the "
            "crosswalk file, or pass --accept-iso-inputs to adopt the new ones."
        )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--download", action="store_true", help="fetch the sources")
    parser.add_argument("--check", action="store_true", help="compare, write nothing")
    parser.add_argument(
        "--accept-iso-inputs",
        action="store_true",
        help="adopt a changed pycountry version or crosswalk file",
    )
    parser.add_argument("--sources", type=Path, default=SOURCES_DIR)
    parser.add_argument("--places", type=Path, default=PLACES)
    parser.add_argument("--areas", type=Path, default=AREAS)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--extract-dir", type=Path, default=EXTRACT_DIR)
    parser.add_argument("--max-km", type=float, default=MAX_DISTANCE_KM)
    args = parser.parse_args(argv)
    if args.check and args.download:
        # --check promises to write nothing; a download replaces the sources.
        parser.error("--check cannot be combined with --download")

    try:
        if args.download:
            times = download(args.sources)
        else:
            if not args.manifest.exists():
                raise BuildError("No manifest yet: run with --download first.")
            recorded = json.loads(args.manifest.read_text(encoding="utf-8"))
            times = {}
            for source in recorded["sources"]:
                path = args.sources / source["file"]
                if not path.exists():
                    raise BuildError(f"{path} is missing: run with --download.")
                if sha256(path) != source["sha256"]:
                    raise BuildError(
                        f"{path} is not the file recorded in the manifest "
                        "(GeoNames republishes daily): use the recorded file, or "
                        "--download to adopt today's files."
                    )
                times[source["file"]] = source["downloaded_at_utc"]
            if not args.accept_iso_inputs:
                check_iso_inputs(recorded)
        built = build(args.places, args.sources, CROSSWALK, args.max_km)
        manifest = make_manifest(built, args.sources, times, args.max_km)
    except BuildError as exc:
        print(f"Place codes not built: {exc}", file=sys.stderr)
        return 1

    manifest_text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    targets = {
        args.places: built["places_csv"],
        args.areas: built["areas_csv"],
        args.manifest: manifest_text,
        **{args.extract_dir / name: text for name, text in built["extracts"].items()},
    }
    if args.check:
        different = [
            str(path)
            for path, text in targets.items()
            if not path.exists() or path.read_text(encoding="utf-8") != text
        ]
        print(json.dumps({"check": "same" if not different else "different"}))
        for path in different:
            print(f"differs: {path}", file=sys.stderr)
        return 1 if different else 0
    for path, text in targets.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            handle.write(text)
    print(
        json.dumps(
            {
                "places": len(built["summary"]),
                "places_csv_sha256": text_sha256(built["places_csv"]),
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
