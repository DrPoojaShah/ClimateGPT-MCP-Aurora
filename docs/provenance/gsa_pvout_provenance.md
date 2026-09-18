# Global Solar Atlas raw layers — provenance and governance record

Task 01A-60, subtask 1: Stage the selected GSA layers in the team storage and repository.
Author: Bhuvan Sri Sai Damarla. Verifier: John Matthew Kope.
Version 1.0, 17 September 2026. Companion files: `gsa_manifest.md` / `gsa_manifest.json` (generated), `gsa_inspect_output.txt` (rasterio output).

## 1. What was staged

The complete World GIS download set from Global Solar Atlas 2.0: nine GeoTIFF layers, 18,273,142,634 bytes (18.27 GB), each as the provider's zip containing the GeoTIFF plus ISO 19115 metadata PDF and XML. All nine were retained; the primary layers for Sprint 2 are PVOUT yearly (`PVOUT_LTAy`) and PVOUT monthly (`PVOUT_LTAm`).

| Layer | Content | Unit | Resolution | Size |
|---|---|---|---|---|
| PVOUT_LTAy | PV power potential, long-term yearly average of daily totals | kWh/kWp/day | 30 arc-sec (~1 km) | 361.72 MB |
| PVOUT_LTAm | PV power potential, long-term monthly averages (12 bands) | kWh/kWp/day | 30 arc-sec | 4.59 GB |
| GHI | Global horizontal irradiation | kWh/m²/day | 9 arc-sec (~250 m) | 2.72 GB |
| DNI | Direct normal irradiation | kWh/m²/day | 9 arc-sec | 3.81 GB |
| DIF | Diffuse horizontal irradiation | kWh/m²/day | 9 arc-sec | 2.11 GB |
| GTI | Global irradiation at optimum tilt | kWh/m²/day | 9 arc-sec | 3.37 GB |
| OPTA | Optimum tilt of PV modules | degrees | 30 arc-sec | 6.23 MB |
| TEMP | Air temperature at 2 m, long-term average | °C | 30 arc-sec | 225.65 MB |
| ELE | Terrain elevation | m | 30 arc-sec | 1.09 GB |

Provider: Global Solar Atlas 2.0, developed and operated by Solargis s.r.o. on behalf of the World Bank Group, funded by ESMAP. Model version v2.2.68, May 2026 release, period ending 2025. Provider file dates 2026-05-06 (ELE 2025-05-05). Spatial reference EPSG:4326 (WGS 84). Every file name, byte size, SHA-256 and source URL is in `gsa_manifest.md`.

Retrieval: downloaded 15–16 September 2026 by John Matthew Kope with `solar_download.sh` (plain HTTPS GET per zip from the provider's download list at `https://api.globalsolaratlas.info/download/World`; no account, resumable), then uploaded unchanged to the team storage below and verified against local sizes on 17 September 2026.

## 2. Storage (partner governance question 1)

| Item | Answer |
|---|---|
| Agreed raw-data storage location | Team site (SharePoint / Teams) > Files > Data > `global-solar-atlas` > `raw` |
| Contents of that folder | The nine zips, the provider's download list `world_manifest.json`, and `SHA256SUMS.txt` |
| Source of record | The same nine files on John Matthew Kope's machine (`corpus/datasets/global-solar-atlas/full/`); identical checksums |
| Derived products next to it | `gsa_1km_parquet/` (one row per 1 km land cell, all nine layers, 184.5 M rows, 6 GB, 49 files) and `extracts/` (pilot places, Virginia, DC metro, world 10 km CSVs, column summary, READMEs) |
| In git | Never the raw files. Only `src/preprocessing/acquire_gsa.py`, this record, the manifest and the rasterio output. The `data/` folder is git-ignored |
| How a teammate gets the files | Sync `Data > global-solar-atlas` with OneDrive, then set `GSA_RAW_DIR` to the synced `raw` folder |

## 3. Size (partner governance question 2)

Raw set 18.27 GB; PVOUT alone 4.95 GB (yearly 0.36 GB + monthly 4.59 GB). The processed 1 km table is 6 GB in Parquet. A single country or city extract is megabytes. A partner installation that only serves the curated tables does not need the raw set.

## 4. Licence and attribution

CC BY 4.0, with the mandatory WIPO mediation / UNCITRAL arbitration clause in the provider's Terms of Use (https://globalsolaratlas.info/support/terms-of-use). Redistribution, storage and transformation are permitted with attribution. The provider's required attribution text, to be carried by every response that returns these values:

> Data obtained from the Global Solar Atlas 2.0, a free, web-based application developed and operated by the company Solargis s.r.o. on behalf of the World Bank Group, utilizing Solargis data, with funding provided by the Energy Sector Management Assistance Program (ESMAP). For additional information: https://globalsolaratlas.info

No use of provider logos or implied endorsement. The Terms forbid automated agents against the GSA web application; a one-time scripted download of published files is not that, and the script does not poll.

## 5. Refresh cadence and re-pull procedure (partner governance questions 3 and 4)

Cadence: none. Every value is a long-term modelled average; there is no daily, monthly-by-year or yearly series to refresh. The provider republishes the whole set when the model changes (current v2.2.68, May 2026; the previous World set dated from 2019). Check the download list before each sprint review; re-pull only when it shows newer file dates than those in `gsa_manifest.md`.

Re-pull, one command per layer or all at once, from any machine with Python and the repository:

```
export GSA_RAW_DIR=/path/to/raw            # the synced team folder, or a local folder
python -m src.preprocessing.acquire_gsa download              # all nine, resumable
python -m src.preprocessing.acquire_gsa download --layer PVOUT_LTAy   # one layer
python -m src.preprocessing.acquire_gsa checksum              # record the new sizes and SHA-256
```

After a re-pull, commit the regenerated manifest and note the new provider file dates here.

## 6. Known limits of the data (for every analysis that uses it)

- Long-term averages only: no time series, no trend, no "current year" claim.
- Coverage 60°S to 65°N. The northern limit is 65°N west of 40°E but only 60°N across Siberia; Iceland is absent (Reykjavik returns no data). Ocean cells and out-of-coverage cells are NoData.
- GHI, DNI, DIF and GTI are published at 250 m; PVOUT, OPTA, TEMP and ELE at 1 km. The team's 1 km table averages the 250 m layers onto the PVOUT grid; use the raw GeoTIFFs where native 250 m matters.
- PVOUT is per kWp of installed capacity per day; multiply by 365 for the yearly figure shown on the GSA website.

## 7. How this record and the manifest were produced and verified

1. Checksums: John Matthew Kope computed SHA-256 for the nine zips after download (`SHA256SUMS.txt`, in `raw/` and `extracts/`).
2. Manifest: `python -m src.preprocessing.acquire_gsa import-sums --sums SHA256SUMS.txt --provider-manifest world_manifest.json` combined those checksums with the byte sizes and file dates from the provider's download list into `docs/provenance/gsa_manifest.json` and `.md`. Nothing was retyped by hand.
3. Rasterio: `python -m src.preprocessing.acquire_gsa inspect` opened the GeoTIFF inside each zip via GDAL's `/vsizip/` path and printed CRS, dimensions, resolution, bounds, NoData and value ranges; the output is in `gsa_inspect_output.txt` and in the pull request.
4. Verifier: on a different machine, re-downloaded at least one layer from the provider (`download --layer OPTA`, 6 MB) and ran `verify --layer OPTA`, which recomputes size and SHA-256 and compares them with the committed manifest; the "ALL PASS" line is pasted in the pull request. Any layer copied from team storage can be checked the same way.
