# Data dictionary - Sprint 2 processed data (Global Solar Atlas PVOUT)

Task [01A-79](https://daencapstone.myjetbrains.com/youtrack/issue/01A-79) - Data dictionary and processed Sprint 2 artefact. Version 1.0, September 2026. Owner: Bhuvan Sri Sai Damarla. Verifier: ______.

This folder documents every field in the processed tables the Sprint 2 pipeline produces, the rules a consumer must apply when reading them, and where the files live. It is the contract between the pipeline (Task 4.2), the cleaning rules (Task 4.3), the MCP server skeleton (Task 5.2) and the Sprint 3 server work. If a field is not in this dictionary it is not part of the contract.

Files in this folder:

- `README.md` (this file): layout, reading rules, semantics that apply to every table
- `gsa_pvout_processed.md`: field-by-field definitions for the tier tables and the sources table
- `../limitations/gsa_pvout_limitations.md`: the limitations record (Task 3.3, 01A-70) that these rules come from; read it before using any value

Coverage is enforced: `src/preprocessing/check_dictionary_coverage.py` reads every processed file and fails if a column is missing from `gsa_pvout_processed.md`; `tests/unit/test_processed_artefacts.py` runs it.

## 1. Repository and data layout

Data never enters git. The three stages are separate folders with one direction of flow: raw is read, never written; interim is disposable; processed is what consumers use.

| Stage | Path (git-ignored) | Contents | Written by | May be deleted |
|---|---|---|---|---|
| raw | `data/raw/gsa/` | the nine provider archives, unchanged, plus `SHA256SUMS.txt` | staging task (01A-60), manual re-pull only | never |
| interim | `data/interim/gsa/` | unzipped GeoTIFFs, the 1 km parquet (49 files, 184.5 M rows), per-tier intermediate extracts | pipeline (Task 4.2) | yes, regenerable |
| processed | `data/processed/gsa/` | the tier tables, the sources table, the SQLite bundle, `README.txt` | pipeline final run | only by a new pipeline run |

The same three folders exist at the agreed storage locations: team VM `aurora` at `/srv/aurora/data/{raw,interim,processed}` (working copy) and SharePoint `Data > global-solar-atlas > {raw,interim,processed}` (backup). Checksums of everything under processed are committed in `docs/provenance/processed_manifest.md` and `.json`, produced by `src/preprocessing/processed_manifest.py build`; a consumer verifies a copy with `... verify`.

## 2. Processed artefacts (Sprint 2 release)

| File | Tier | Grain | Rows (expected) | Format |
|---|---|---|---|---|
| `gsa_pvout_countries.csv` | countries | one row per country (ISO 3166-1 alpha-3) | about 200 | CSV, UTF-8, header |
| `gsa_pvout_admin1.csv` | admin1 | one row per first-level administrative unit (GeoNames admin1 code) | about 3,800 | CSV |
| `gsa_pvout_cities.csv` | cities | one row per GeoNames populated place with population >= 15,000 (cities15000) | about 26,000 | CSV |
| `gsa_pvout_grid10km.parquet` | grid10km | one row per 10 km cell centre, 60 S to 60 N | about 1.8 M | Parquet |
| `gsa_sources.csv` | - | one row per source layer used | 20 | CSV |
| `gsa_pvout_sprint2.sqlite` | all | the five tables above as SQLite tables of the same names | - | SQLite 3 |
| `README.txt` | - | release note: pipeline commit, run date, row counts, attribution | - | text |

All tables share the column set in `gsa_pvout_processed.md`; the tier tables differ only in what `place_id` means. Row counts are filled in from the final run and recorded in `README.txt` and the manifest.

## 3. Reading rules that apply to every table

These are the semantics the exit criteria ask for. Each rule names the limitation it implements.

Availability and NoData (L1, L2). A value column is NULL when the provider has no value. NULL is never 0, and rows are never dropped for being NULL. The reason is always given in `nodata_reason`, one of: `out_of_extent` (the place is outside the raster, north of the coverage edge or south of 60 S), `masked_in_bounds` (inside the raster but masked by the provider, for example Reykjavik and all of Iceland), `non_finite` (the raster cell holds NaN or infinity), `no_valid_cells` (an area mean where every cell was one of the above), or NULL when the value is present. `pvout_available` is the boolean shortcut for "pvout_ltay is not NULL". The temperature and elevation layers can be present where the solar layers are masked; `nodata_reason` describes the solar layers.

Temporal interpretation (L4). Every value is a long-term average over the provider's regional averaging window, not a measurement of any year and not a series. `period_start` and `period_end` give that window for the row's location (1994 to 2025 at the earliest start, 2019 to 2025 at the latest, as published by the provider; release 2026). The monthly columns are a climatology: the average January, not January of any year. A consumer must not compute trends, must not present a value as "current", and converts daily to yearly with 365.25. Questions about a specific year, a trend, or today's conditions are not supported by this data.

Source and version (L8, L12). Each row carries `source_id`, a key into `gsa_sources.csv`, which holds the provider, dataset, layer file name, release, model version, raw archive SHA-256, licence and the attribution sentence. Nothing about the source is repeated per row except the key. The attribution sentence must travel with any value shown to a user: "Obtained from the Global Solar Atlas 2.0, a free, web-based application developed and operated by Solargis s.r.o. on behalf of the World Bank Group, utilizing Solargis data, with funding provided by the Energy Sector Management Assistance Program (ESMAP)."

Aggregation and completeness (L3, L10, L11). `data_basis` says how the value was produced: `centroid_cell` (the single raster cell containing the place's point) or `area_mean` (the mean of valid cells inside the place's polygon or 10 km cell). `n_cells` is the number of cells considered, `n_valid_cells` the number with a value, `completeness` their ratio in [0, 1]. For `centroid_cell` rows `n_cells` is 1. A consumer that compares places must use rows with the same `data_basis`. `elevation_m` includes sea-floor depths (negative values) and must not be used as land elevation without a land mask.

Precision and uncertainty (L5, L6). `uncertainty_class` is `typical` (about +/-4 % on irradiation) or `elevated` (up to +/-8 %: latitude above 50 degrees, humid tropics, coasts, high-aerosol and mountain regions, as classified by the pipeline rule in Task 4.3). Differences between two places smaller than 5 % are not meaningful. PVOUT is the daily yield of a reference 1 kWp fixed, optimally tilted crystalline-silicon system in kWh per kWp per day; it is potential, not the output of anyone's installation.

Identity (L10). Places are GeoNames entities. `place_id` is stable across releases; `place_name` is the GeoNames ASCII name and may be ambiguous, so consumers show `country_iso3` (and `admin1_name` for cities) with it and never match on name alone.

## 4. Handoff

The processed-data handoff for the Sprint 2 MCP server skeleton and for Sprint 3 is `docs/handoff/sprint2_processed_handoff.md`: what to load, how to verify it, the four rules above as code-level checks, the questions the data can and cannot answer, and the open items Sprint 3 inherits.

## 5. Known limitations

The processed tables inherit the provider's limitations. Before using any value, read `docs/limitations/gsa_pvout_limitations.md` (Task 3.3, 01A-70). In short: coverage is 60 S to 60 N (65 N only west of 40 E; Iceland absent); NoData is stored as NULL with a reason, never 0; the value is a long-term average over a regional window (1994-2025 to 2019-2025, provider release 2026), not a time series; expected model uncertainty is about +/-4 % (up to +/-8 % at high latitude, in humid tropics, coasts, high-aerosol and mountain regions); and PVOUT is the daily electricity of a reference 1 kWp fixed, optimally tilted crystalline-silicon PV system, in kWh/kWp/day.

## 6. Change control

The dictionary is versioned with the pipeline. A pipeline change that adds, removes or renames a column fails the coverage test until this dictionary is updated in the same pull request. The version line at the top is bumped with each change and the change is listed here.

| Version | Date | Change |
|---|---|---|
| 1.0 | September 2026 | first release with the Sprint 2 artefacts |
