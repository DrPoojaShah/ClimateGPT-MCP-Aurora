"""Unit tests for src/preprocessing/acquire_gsa.py (no network, no raw data needed)."""

import hashlib
import json

from src.preprocessing import acquire_gsa as aq


def test_sha256_matches_hashlib(tmp_path):
    f = tmp_path / "blob.bin"
    data = b"team aurora" * 1000
    f.write_bytes(data)
    assert aq.sha256_of(f) == hashlib.sha256(data).hexdigest()


def test_nine_layers_with_required_fields():
    assert len(aq.LAYERS) == 9
    ids = [layer["id"] for layer in aq.LAYERS]
    assert len(set(ids)) == 9
    for layer in aq.LAYERS:
        for key in ("id", "title", "unit", "resolution", "format", "url", "filename"):
            assert layer[key], f"{layer.get('id')} missing {key}"
        assert layer["url"] == aq.BASE_URL + layer["filename"]
        assert layer["filename"].endswith("_GEOTIFF.zip")


def test_selected_filters_and_rejects_unknown():
    assert [layer["id"] for layer in aq.selected(["opta", "TEMP"])] == ["OPTA", "TEMP"]
    assert aq.selected(None) is aq.LAYERS
    try:
        aq.selected(["NOPE"])
    except SystemExit as e:
        assert "NOPE" in str(e)
    else:
        raise AssertionError("unknown layer id should exit")


def test_import_sums_builds_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr(aq, "PROV_DIR", tmp_path)
    monkeypatch.setattr(aq, "MANIFEST_JSON", tmp_path / "gsa_manifest.json")
    monkeypatch.setattr(aq, "MANIFEST_MD", tmp_path / "gsa_manifest.md")
    opta = next(layer for layer in aq.LAYERS if layer["id"] == "OPTA")
    sums = tmp_path / "SHA256SUMS.txt"
    sums.write_text(f"{'ab' * 32}  {opta['filename']}\n")
    prov = tmp_path / "world_manifest.json"
    prov.write_text(
        json.dumps(
            [
                {
                    "name": opta["filename"],
                    "size": 6234541,
                    "lastModified": "2026-05-06T12:32:25.000Z",
                }
            ]
        )
    )
    aq.import_sums(sums, prov, "2026-09-15", "tester")
    m = json.loads((tmp_path / "gsa_manifest.json").read_text())
    rec = m["layers"]["OPTA"]
    assert rec["bytes"] == 6234541
    assert rec["sha256"] == "ab" * 32
    assert rec["provider_file_date"] == "2026-05-06"
    assert rec["retrieved"] == "2026-09-15"
    md = (tmp_path / "gsa_manifest.md").read_text()
    assert opta["filename"] in md and "6.23 MB" in md
