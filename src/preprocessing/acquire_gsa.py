"""Acquire, record and verify the Global Solar Atlas (GSA) raw layers.

Task 01A-60 / subtask 1 - Stage the selected GSA layers in the team storage
and repository.

The nine World GeoTIFF layers were downloaded by the team on 15-16 September
2026 and staged unchanged in the team storage:

    Team site > Files > Data > global-solar-atlas > raw

That folder also holds the provider's download list (``world_manifest.json``)
and the SHA-256 list of the nine zips (``SHA256SUMS.txt``).  This script turns
those two files into the committed manifest, lets anyone re-pull one or all
layers from the provider with the same command, and lets a second member
verify a copy against the manifest.

Commands
--------
    import-sums  Build docs/provenance/gsa_manifest.json and .md from the
                 team's SHA256SUMS.txt and the provider's world_manifest.json
                 (no raw files needed).  This is how the committed manifest
                 was produced.
    download     Stream one or all layers from the provider's stable URL into
                 GSA_RAW_DIR (resumable; never overwrites an existing file).
    checksum     Compute size and SHA-256 of the layers present in GSA_RAW_DIR
                 and record them in the manifest.
    verify       Re-compute size and SHA-256 of the layers present in
                 GSA_RAW_DIR and compare with the committed manifest.  Used by
                 the verifier; ends with "ALL PASS" or the number of failures.
    inspect      Open every GeoTIFF inside each present zip with rasterio
                 (without extracting) and print CRS, size, resolution, bounds,
                 NoData and a NaN check.  Paste the output into the PR.

Use ``--layer ID`` (repeatable) to limit any command to some layers, for
example ``verify --layer OPTA`` re-downloads and checks the 6 MB layer only.

Raw files are NEVER committed to git.  Only this script, the manifest and the
provenance record are.  The raw folder is read from the environment variable
``GSA_RAW_DIR`` (default ``data/raw/gsa`` inside the repository, git-ignored);
point it at the synced team folder to work on the staged copies.

Provider facts were read from https://globalsolaratlas.info/download/world and
the Terms of Use page on 2026-09-17.  The download URL redirects to a
pre-signed Amazon S3 link valid for 15 minutes; the script follows the redirect
and never stores the signed URL.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path

import requests

BASE_URL = "https://api.globalsolaratlas.info/download/World/"

# ----------------------------------------------------------------------------
# The nine World GeoTIFF layers retained by the team (all nine were pulled).
# Primary layers for Sprint 2: PVOUT_LTAy and PVOUT_LTAm.
# ----------------------------------------------------------------------------
LAYERS = [
    {
        "id": "PVOUT_LTAy",
        "title": "PVOUT - PV power potential, long-term yearly average of daily totals",
        "unit": "kWh/kWp/day",
        "resolution": "30 arc-seconds (~1 km)",
        "filename": "World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip",
    },
    {
        "id": "PVOUT_LTAm",
        "title": "PVOUT - PV power potential, long-term monthly averages of daily totals (12 bands)",
        "unit": "kWh/kWp/day",
        "resolution": "30 arc-seconds (~1 km)",
        "filename": "World_PVOUT_GISdata_LTAm_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip",
    },
    {
        "id": "GHI",
        "title": "GHI - Global horizontal irradiation, long-term yearly average of daily totals",
        "unit": "kWh/m2/day",
        "resolution": "9 arc-seconds (~250 m)",
        "filename": "World_GHI_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip",
    },
    {
        "id": "DNI",
        "title": "DNI - Direct normal irradiation, long-term yearly average of daily totals",
        "unit": "kWh/m2/day",
        "resolution": "9 arc-seconds (~250 m)",
        "filename": "World_DNI_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip",
    },
    {
        "id": "DIF",
        "title": "DIF - Diffuse horizontal irradiation, long-term yearly average of daily totals",
        "unit": "kWh/m2/day",
        "resolution": "9 arc-seconds (~250 m)",
        "filename": "World_DIF_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip",
    },
    {
        "id": "GTI",
        "title": "GTI - Global irradiation at optimum tilt, long-term yearly average of daily totals",
        "unit": "kWh/m2/day",
        "resolution": "9 arc-seconds (~250 m)",
        "filename": "World_GTI_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip",
    },
    {
        "id": "OPTA",
        "title": "OPTA - Optimum tilt of PV modules",
        "unit": "degrees",
        "resolution": "30 arc-seconds (~1 km)",
        "filename": "World_OPTA_GISdata_LTAy_GlobalSolarAtlas-v2_GEOTIFF.zip",
    },
    {
        "id": "TEMP",
        "title": "TEMP - Air temperature at 2 m, long-term yearly average",
        "unit": "degrees C",
        "resolution": "30 arc-seconds (~1 km)",
        "filename": "World_TEMP_GISdata_LTAy_GlobalSolarAtlas-v2_GEOTIFF.zip",
    },
    {
        "id": "ELE",
        "title": "ELE - Terrain elevation",
        "unit": "m",
        "resolution": "30 arc-seconds (~1 km)",
        "filename": "World_ELE_GISdata_GlobalSolarAtlas-v2_GEOTIFF.zip",
    },
]
for _layer in LAYERS:
    _layer["url"] = BASE_URL + _layer["filename"]
    _layer["format"] = "GeoTIFF (zip with ISO 19115 metadata PDF/XML)"

PROVIDER = {
    "name": "Global Solar Atlas 2.0 (Solargis for the World Bank Group, funded by ESMAP)",
    "model_version": "v2.2.68 (May 2026 release; period ending 2025)",
    "download_page": "https://globalsolaratlas.info/download/world",
    "download_manifest": "https://api.globalsolaratlas.info/download/World",
    "terms_of_use": "https://globalsolaratlas.info/support/terms-of-use",
    "licence": (
        "CC BY 4.0 with the mandatory WIPO mediation / UNCITRAL arbitration "
        "addition stated in the Terms of Use"
    ),
    "attribution": (
        "Data obtained from the Global Solar Atlas 2.0, a free, web-based application "
        "developed and operated by the company Solargis s.r.o. on behalf of the World Bank "
        "Group, utilizing Solargis data, with funding provided by the Energy Sector Management "
        "Assistance Program (ESMAP). For additional information: https://globalsolaratlas.info"
    ),
    "refresh_note": (
        "All values are long-term averages; there is no time series and no update schedule. "
        "The provider republishes the whole set when the model changes (current release "
        "v2.2.68, files dated 2026-05-06; ELE dated 2025-05-05). Re-pull only when the "
        "download manifest shows newer file dates."
    ),
    "coverage_note": (
        "60 S to 65 N. The northern limit is 65 N west of 40 E but only 60 N across "
        "Siberia; Iceland is absent. Ocean and out-of-coverage cells are NoData."
    ),
    "spatial_reference": "EPSG:4326 (geographic, WGS 84)",
    "team_storage": "Team site > Files > Data > global-solar-atlas > raw",
}

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = Path(os.environ.get("GSA_RAW_DIR", REPO_ROOT / "data" / "raw" / "gsa"))
PROV_DIR = REPO_ROOT / "docs" / "provenance"
MANIFEST_JSON = PROV_DIR / "gsa_manifest.json"
MANIFEST_MD = PROV_DIR / "gsa_manifest.md"
CHUNK = 1024 * 1024  # 1 MiB


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def human(n: int) -> str:
    return f"{n / 1_000_000:,.2f} MB" if n < 10**9 else f"{n / 10**9:,.2f} GB"


def today() -> str:
    return dt.datetime.now(tz=dt.timezone.utc).date().isoformat()


def selected(ids: list[str] | None) -> list[dict]:
    if not ids:
        return LAYERS
    wanted = {i.upper() for i in ids}
    chosen = [layer for layer in LAYERS if layer["id"].upper() in wanted]
    missing = wanted - {layer["id"].upper() for layer in chosen}
    if missing:
        sys.exit(f"unknown layer id(s): {', '.join(sorted(missing))}")
    return chosen


def load_manifest() -> dict:
    if MANIFEST_JSON.exists():
        return json.loads(MANIFEST_JSON.read_text())
    return {"provider": PROVIDER, "layers": {}}


def save_manifest(manifest: dict) -> None:
    PROV_DIR.mkdir(parents=True, exist_ok=True)
    manifest["provider"] = PROVIDER
    manifest["generated_on"] = today()
    MANIFEST_JSON.write_text(json.dumps(manifest, indent=2) + "\n")
    total = sum(rec.get("bytes", 0) for rec in manifest["layers"].values())
    lines = [
        "# Global Solar Atlas raw-layer manifest",
        "",
        (
            f"Generated by `src/preprocessing/acquire_gsa.py` on {today()}. "
            f"Raw files are staged unchanged at: {PROVIDER['team_storage']}. "
            "They are not committed; only this manifest is."
        ),
        "",
        "| Layer | File name | Bytes | Size | SHA-256 | Provider file date | Retrieved | Source URL |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for lid, rec in manifest["layers"].items():
        lines.append(
            f"| {lid} | {rec['filename']} | {rec['bytes']:,} | {human(rec['bytes'])} | "
            f"`{rec['sha256']}` | {rec.get('provider_file_date', '')} | {rec['retrieved']} | "
            f"{rec['url']} |"
        )
    lines += [
        "",
        f"Total: {len(manifest['layers'])} files, {total:,} bytes ({human(total)}).",
        "",
        f"Provider: {PROVIDER['name']}, model {PROVIDER['model_version']}.",
        "",
        f"Licence: {PROVIDER['licence']}.",
        "",
        f"Attribution text required by the provider: {PROVIDER['attribution']}",
        "",
        f"Coverage: {PROVIDER['coverage_note']}",
        "",
        f"Refresh: {PROVIDER['refresh_note']}",
        "",
    ]
    MANIFEST_MD.write_text("\n".join(lines))


# ----------------------------------------------------------------------------
# commands
# ----------------------------------------------------------------------------
def import_sums(
    sums_path: Path, provider_manifest_path: Path, retrieved: str, by: str
) -> None:
    """Build the manifest from the team's SHA256SUMS.txt and the provider's
    world_manifest.json without needing the raw files on this machine."""
    sums: dict[str, str] = {}
    for line in sums_path.read_text().splitlines():
        parts = line.split()
        if len(parts) >= 2:
            sums[parts[-1]] = parts[0]
    provider = {e["name"]: e for e in json.loads(provider_manifest_path.read_text())}
    manifest = load_manifest()
    for layer in LAYERS:
        fn = layer["filename"]
        if fn not in sums:
            print(f"[miss] {fn} not in {sums_path.name}")
            continue
        if fn not in provider:
            print(f"[miss] {fn} not in {provider_manifest_path.name}")
            continue
        rec = manifest["layers"].setdefault(layer["id"], {})
        rec.update(
            {
                "title": layer["title"],
                "unit": layer["unit"],
                "resolution": layer["resolution"],
                "format": layer["format"],
                "url": layer["url"],
                "filename": fn,
                "bytes": provider[fn]["size"],
                "sha256": sums[fn],
                "provider_file_date": provider[fn]["lastModified"][:10],
                "retrieved": retrieved,
                "retrieved_by": by,
                "checksum_source": f"{sums_path.name} from team storage",
                "size_source": f"{provider_manifest_path.name} (provider download list)",
            }
        )
        print(
            f"[rec ] {layer['id']:<11} {provider[fn]['size']:>14,} bytes  sha256 {sums[fn][:12]}..."
        )
    save_manifest(manifest)
    print(f"[ok  ] manifest written: {MANIFEST_JSON} and {MANIFEST_MD}")


def download(ids: list[str] | None, force: bool = False) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()
    for layer in selected(ids):
        target = RAW_DIR / layer["filename"]
        part = target.with_suffix(target.suffix + ".part")
        known = manifest["layers"].get(layer["id"])
        if target.exists() and not force:
            if known and target.stat().st_size == known["bytes"]:
                print(f"[skip] {target.name} already present with the recorded size")
            else:
                print(
                    f"[keep] {target.name} exists; run `checksum` or `download --force`"
                )
            continue
        print(f"[get ] {layer['url']}")
        start = part.stat().st_size if part.exists() else 0
        headers = {"Range": f"bytes={start}-"} if start else {}
        with requests.get(
            layer["url"],
            headers=headers,
            stream=True,
            allow_redirects=True,
            timeout=120,
        ) as r:
            if r.status_code not in (200, 206):
                sys.exit(f"HTTP {r.status_code} for {layer['url']}")
            if start and r.status_code == 200:
                start = 0
            total = r.headers.get("Content-Length")
            done = start
            with part.open("ab" if start else "wb") as fh:
                for block in r.iter_content(CHUNK):
                    fh.write(block)
                    done += len(block)
                    if total:
                        pct = 100 * done / (int(total) + start)
                        print(f"\r      {human(done)} ({pct:5.1f} %)", end="")
            print()
            lm = r.headers.get("Last-Modified", "")
        part.rename(target)
        print(
            f"[ok  ] saved {target} ({human(target.stat().st_size)}); provider Last-Modified: {lm}"
        )


def checksum(ids: list[str] | None) -> None:
    manifest = load_manifest()
    for layer in selected(ids):
        target = RAW_DIR / layer["filename"]
        if not target.exists():
            print(f"[miss] {target.name} not in {RAW_DIR}")
            continue
        digest = sha256_of(target)
        rec = manifest["layers"].setdefault(layer["id"], {})
        rec.update(
            {
                "title": layer["title"],
                "unit": layer["unit"],
                "resolution": layer["resolution"],
                "format": layer["format"],
                "url": layer["url"],
                "filename": layer["filename"],
                "bytes": target.stat().st_size,
                "sha256": digest,
                "retrieved": rec.get("retrieved") or today(),
                "checksummed_on": today(),
                "checksum_source": f"computed locally from {target}",
            }
        )
        print(f"[sum ] {target.name}: {target.stat().st_size:,} bytes, sha256 {digest}")
    save_manifest(manifest)
    print(f"[ok  ] manifest written: {MANIFEST_JSON} and {MANIFEST_MD}")


def verify(ids: list[str] | None) -> int:
    manifest = load_manifest()
    failures = checked = 0
    for layer in selected(ids):
        rec = manifest["layers"].get(layer["id"])
        target = RAW_DIR / layer["filename"]
        if not rec:
            print(f"[fail] {layer['id']} has no manifest entry")
            failures += 1
            continue
        if not target.exists():
            print(f"[skip] {target.name} not in {RAW_DIR}")
            continue
        checked += 1
        size_ok = target.stat().st_size == rec["bytes"]
        digest = sha256_of(target)
        sum_ok = digest == rec["sha256"]
        status = "pass" if size_ok and sum_ok else "FAIL"
        print(
            f"[{status}] {layer['id']}: size {'ok' if size_ok else 'DIFFERS'}, "
            f"sha256 {'ok' if sum_ok else 'DIFFERS'} ({target.name})"
        )
        failures += 0 if (size_ok and sum_ok) else 1
    who = os.environ.get("GSA_VERIFIER") or os.environ.get("USER", "unknown")
    if not checked:
        print(f"verified by: {who} on {today()} - 0 file(s) checked - NOTHING CHECKED")
        print(
            "[warn] no selected layer is present in GSA_RAW_DIR; download or copy one first"
        )
        return 1
    result = "ALL PASS" if not failures else f"{failures} failure(s)"
    print(f"verified by: {who} on {today()} - {checked} file(s) checked - {result}")
    return failures


def inspect(ids: list[str] | None) -> None:
    try:
        import numpy as np
        import rasterio
    except ImportError:
        sys.exit("rasterio and numpy are required: pip install rasterio numpy")
    for layer in selected(ids):
        target = RAW_DIR / layer["filename"]
        if not target.exists():
            print(f"[skip] {layer['id']}: {target.name} not in {RAW_DIR}")
            continue
        with zipfile.ZipFile(target) as z:
            names = z.namelist()
            print(f"\n== {layer['id']}: {target.name} ({len(names)} members)")
            for n in names:
                print(f"   {n}  ({z.getinfo(n).file_size:,} bytes)")
            tifs = [n for n in names if n.lower().endswith((".tif", ".tiff"))]
        for n in tifs:
            with rasterio.open(f"/vsizip/{target}/{n}") as ds:
                print(f"\n-- {n}")
                print(f"   driver      : {ds.driver}")
                print(f"   crs         : {ds.crs}")
                print(f"   cols x rows : {ds.width} x {ds.height}")
                print(f"   bands       : {ds.count}, dtype {ds.dtypes[0]}")
                print(
                    f"   resolution  : {ds.res} degrees ({ds.res[0] * 3600:.1f} arc-seconds)"
                )
                b = ds.bounds
                print(
                    f"   bounds      : W {b.left:.4f}  S {b.bottom:.4f}  E {b.right:.4f}  N {b.top:.4f}"
                )
                print(f"   nodata      : {ds.nodata}")
                rows = min(100, ds.height)
                win_top = ds.read(1, window=((0, rows), (0, ds.width)))
                mid = ds.height // 2
                win_mid = ds.read(1, window=((mid, mid + rows), (0, ds.width)))
                nan_top = (
                    np.isnan(win_top)
                    if np.issubdtype(win_top.dtype, np.floating)
                    else win_top == ds.nodata
                )
                nan_mid = (
                    np.isnan(win_mid)
                    if np.issubdtype(win_mid.dtype, np.floating)
                    else win_mid == ds.nodata
                )
                print(f"   NoData share, top {rows} rows   : {nan_top.mean():.3f}")
                print(f"   NoData share, middle {rows} rows: {nan_mid.mean():.3f}")
                valid = win_mid[~nan_mid]
                if valid.size:
                    print(
                        f"   value range, middle rows  : {valid.min():.3f} to {valid.max():.3f} {layer['unit']}"
                    )
                print(f"   tags        : {ds.tags()}")


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "command", choices=["import-sums", "download", "checksum", "verify", "inspect"]
    )
    ap.add_argument(
        "--layer", action="append", help="layer id, repeatable (default: all nine)"
    )
    ap.add_argument(
        "--force", action="store_true", help="download: refetch even if the file exists"
    )
    ap.add_argument(
        "--sums",
        default="SHA256SUMS.txt",
        help="import-sums: path to the team SHA256SUMS.txt",
    )
    ap.add_argument(
        "--provider-manifest",
        default="world_manifest.json",
        help="import-sums: path to world_manifest.json",
    )
    ap.add_argument(
        "--retrieved",
        default="2026-09-15",
        help="import-sums: date the raw files were downloaded",
    )
    ap.add_argument(
        "--by",
        default="John Matthew Kope (solar_download.sh)",
        help="import-sums: who downloaded them",
    )
    args = ap.parse_args()
    print(f"raw storage folder: {RAW_DIR}")
    if args.command == "import-sums":
        import_sums(
            Path(args.sums), Path(args.provider_manifest), args.retrieved, args.by
        )
    elif args.command == "download":
        download(args.layer, force=args.force)
    elif args.command == "checksum":
        checksum(args.layer)
    elif args.command == "verify":
        sys.exit(1 if verify(args.layer) else 0)
    elif args.command == "inspect":
        inspect(args.layer)


if __name__ == "__main__":
    main()
