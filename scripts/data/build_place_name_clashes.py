"""List other towns that share a prepared city's name (01A-230).

With ``TEAM_AURORA_PLACE_CODES=on`` a bare city name such as ``Bristol`` must
not be answered with our Bristol, VA when Bristol in England is as likely to
be meant. This script finds, in GeoNames ``cities1000.zip``, every populated
place with at least ``--min-population`` people whose name (or ASCII name) is
the name of a prepared city and that is not the prepared place itself. It
writes ``data/processed/place_name_clashes.csv``; the resolver lists those
towns as places that are not prepared, so the bare name is ``ambiguous``.

Columns: ``name`` (the prepared city name, normalised), ``geonames_id``,
``geonames_name``, ``country_iso2``, ``admin1_geonames`` (``US.CT``) and
``population``.

``docs/provenance/place_name_clashes_manifest.json`` records the source URL,
download time, size and SHA-256 and the output's SHA-256. ``--check``
rebuilds from the recorded download and fails if the output differs.

    python scripts/data/build_place_name_clashes.py --download
    python scripts/data/build_place_name_clashes.py --check --cities PATH
"""

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.mcp.place_resolver import _label_parts, normalise  # noqa: E402

URL = "https://download.geonames.org/export/dump/cities1000.zip"
PLACES = ROOT / "data" / "processed" / "pilot_locations.csv"
OUT = ROOT / "data" / "processed" / "place_name_clashes.csv"
MANIFEST = ROOT / "docs" / "provenance" / "place_name_clashes_manifest.json"
FIELDS = [
    "name",
    "geonames_id",
    "geonames_name",
    "country_iso2",
    "admin1_geonames",
    "population",
]
# Historical places and sections of a city are not towns of their own.
SKIP_FEATURES = {"PPLH", "PPLQ", "PPLW", "PPLX"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build(zip_bytes: bytes, min_population: int) -> str:
    with PLACES.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    prepared_ids = {row["geonames_id"] for row in rows}
    names = {normalise(_label_parts(row["place"])[0]) for row in rows}
    found = []
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        with archive.open("cities1000.txt") as raw:
            for line in io.TextIOWrapper(raw, encoding="utf-8"):
                f = line.rstrip("\n").split("\t")
                gid, name, ascii_name = f[0], f[1], f[2]
                if gid in prepared_ids or f[7] in SKIP_FEATURES:
                    continue
                population = int(f[14] or 0)
                if population < min_population:
                    continue
                for key in {normalise(name), normalise(ascii_name)} & names:
                    found.append(
                        {
                            "name": key,
                            "geonames_id": gid,
                            "geonames_name": name,
                            "country_iso2": f[8],
                            "admin1_geonames": f"{f[8]}.{f[10]}" if f[10] else "",
                            "population": str(population),
                        }
                    )
    found.sort(key=lambda r: (r["name"], -int(r["population"]), r["geonames_id"]))
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(found)
    return out.getvalue()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--cities", type=Path, help="a saved cities1000.zip")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--min-population", type=int, default=1000)
    args = parser.parse_args(argv)

    if args.download:
        with urllib.request.urlopen(URL, timeout=120) as response:
            data = response.read()
        downloaded = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    elif args.cities:
        data = args.cities.read_bytes()
        downloaded = None
    else:
        parser.error("give --download or --cities PATH")

    recorded = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else None
    if args.check:
        if recorded is None:
            parser.error("no manifest to check against")
        if sha256(data) != recorded["source"]["sha256"]:
            print(json.dumps({"check": "different source"}))
            return 1
        text = build(data, recorded["min_population"])
        same = text == OUT.read_text(encoding="utf-8")
        print(json.dumps({"check": "same" if same else "different output"}))
        return 0 if same else 1

    text = build(data, args.min_population)
    OUT.write_text(text, encoding="utf-8")
    manifest = {
        "description": (
            "Other towns that share a prepared city's name; written by "
            "scripts/data/build_place_name_clashes.py."
        ),
        "licence": "GeoNames data: Creative Commons Attribution 4.0.",
        "source": {
            "file": "cities1000.zip",
            "url": URL,
            "downloaded_at_utc": downloaded
            or (recorded or {}).get("source", {}).get("downloaded_at_utc"),
            "bytes": len(data),
            "sha256": sha256(data),
        },
        "min_population": args.min_population,
        "output": {
            "file": str(OUT.relative_to(ROOT)),
            "rows": text.count("\n") - 1,
            "sha256": sha256(text.encode("utf-8")),
        },
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest["output"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
