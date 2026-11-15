"""The list of other towns with a prepared city's name (01A-230)."""

import csv
import importlib.util
import io
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "data" / "build_place_name_clashes.py"
spec = importlib.util.spec_from_file_location("build_clashes", SCRIPT)
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


def _row(gid, name, feature, country, admin1, population):
    fields = [""] * 19
    fields[0], fields[1], fields[2] = gid, name, name
    fields[7], fields[8], fields[10] = feature, country, admin1
    fields[14] = str(population)
    return "\t".join(fields)


def _zip(lines):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("cities1000.txt", "\n".join(lines) + "\n")
    return out.getvalue()


def test_only_other_towns_of_a_prepared_name_with_enough_people():
    data = _zip(
        [
            _row("2654675", "Bristol", "PPLA2", "GB", "ENG", 479024),
            _row("4748993", "Bristol", "PPLA2", "US", "VA", 17219),  # ours
            _row("1", "Bristol", "PPL", "US", "CT", 999),  # too small
            _row("2", "Bristol", "PPLX", "US", "TN", 5000),  # a section
            _row("3", "Paris", "PPLC", "FR", "11", 2138551),  # not prepared
        ]
    )
    rows = list(csv.DictReader(io.StringIO(build.build(data, 1000))))
    assert [(r["name"], r["geonames_id"], r["admin1_geonames"]) for r in rows] == [
        ("bristol", "2654675", "GB.ENG")
    ]


def test_committed_list_matches_its_manifest():
    import hashlib
    import json

    manifest = json.loads(build.MANIFEST.read_text())
    text = build.OUT.read_bytes()
    assert hashlib.sha256(text).hexdigest() == manifest["output"]["sha256"]
    names = {r["name"] for r in csv.DictReader(io.StringIO(text.decode()))}
    assert {"bristol", "richmond", "arlington", "santiago"} <= names


def test_a_town_is_left_out_only_when_its_id_is_a_prepared_place():
    other = _zip([_row("99", "Bristol", "PPL", "US", "VA", 5000)])
    assert "bristol,99," in build.build(other, 1000)
