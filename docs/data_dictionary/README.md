# Data dictionary - Sprint 2 processed data (Global Solar Atlas)

Task [01A-79](https://daencapstone.myjetbrains.com/youtrack/issue/01A-79) - Data dictionary and processed Sprint 2 artefact. Version 2.2, October 2026. Owner: Bhuvan Sri Sai Damarla. Verifier: John Matthew Kope.

This folder documents every field of the processed records the Sprint 2 pipeline (task 01A-77) produces, the rules a consumer must apply when reading them, and where the files live. The records follow the generic output schema decided in [ADR 0002](../adr/0002-generic-output-schema.md) (task 01A-76); this dictionary does not define a schema of its own, it explains that one for the Global Solar Atlas source. It is the contract between the pipeline, the cleaning rules (Task 4.3), the MCP server skeleton (Task 5.2) and the Sprint 3 server work. If a field is not in `src/schema/output_record.py` it is not part of the contract.

Files in this folder:

- `README.md` (this file): layout, artefact list, reading rules that apply to every record
- `gsa_pvout_processed.md`: field-by-field definitions, the metadata block, the serialisations and the open items D1 to D6
- [`../limitations/gsa_pvout_limitations.md`](../limitations/gsa_pvout_limitations.md): the limitations record (Task 3.3, 01A-70) that these rules come from; read it before using any value

Coverage is enforced two ways: `src/preprocessing/check_dictionary_coverage.py` compares the field tables in `gsa_pvout_processed.md` with `FIELDS` in `src/schema/output_record.py` and fails on any difference, and checks that every record in every release file (CSV, JSON, GeoJSON, Parquet) carries exactly those fields; `tests/unit/test_processed_artefacts.py` runs both.

## 1. Repository and data layout

Data never enters git. The three stages are separate folders with one direction of flow: raw is read, never written; interim is disposable; processed is what consumers use.

| Stage | Path (git-ignored) | Contents | Written by | May be deleted |
|---|---|---|---|---|
| raw | `data/raw/gsa/` | the provider archives, unchanged, plus `SHA256SUMS.txt`; the Sprint 2 run reads `World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip` | staging task (01A-60), manual re-pull only | never |
| interim | `data/interim/gsa/` | unzipped GeoTIFFs and any intermediate extracts kept between steps (the Sprint 2 pipeline reads the archive directly and keeps none) | pipeline (01A-77) | yes, regenerable |
| processed | `data/processed/gsa/` | the release: the five pipeline files plus `README.txt` | `scripts/release_processed.sh` | only by a new release |

The 01A-77 pipeline writes its output flat to `data/processed/` (`gsa_pvout_records.json`, `.csv`, `.metadata.json`, `.geojson`, `.run.json`). `data/processed/` also holds the pilot validation set of task 01A-64 (`pilot_locations.csv`, `pilot_pvout_values.csv`, `pilot_pvout_api_validation.csv`), which is not the Sprint 2 release and is not covered by this dictionary. `scripts/release_processed.sh` therefore copies the five pipeline files into the release folder `data/processed/gsa/`, adds the release note, and checks and hashes that folder only.

The release is kept at the agreed storage location, SharePoint `Data > global-solar-atlas > processed/` (with the team VM `aurora` at `/srv/aurora/data/processed/gsa/` as the working copy). Checksums of every file in the release are committed in `docs/provenance/processed_manifest.md` and `.json`, produced by `src/preprocessing/processed_manifest.py build`; a consumer verifies a copy with `... verify`.

## 2. Processed artefacts (Sprint 2 release)

Status: **produced.** The release holds the 27 records of the first full 01A-77 run (dataset_version `gsa-v2.2.68-2026-05-06`). File sizes, row counts and SHA-256 sums are in `docs/provenance/processed_manifest.md`; the producer identity (pipeline script and its SHA-256, run time, record count, verified source checksum) is in the same manifest, read from the run manifest.

| File | Contents | Form |
|---|---|---|
| `gsa_pvout_records.json` | the 27 output records with the metadata block inline; the file the server skeleton loads | JSON |
| `gsa_pvout_records.csv` + `gsa_pvout_records.metadata.json` | the same records for tools that read tables, with the metadata block as a sidecar | CSV, header in schema order |
| `gsa_pvout_records.geojson` | the same records as map features (Point per place, Polygon for the bounding box) | GeoJSON |
| `gsa_pvout_records.run.json` | the pipeline's run manifest: run time, source archive SHA-256, pipeline script SHA-256, artefact SHA-256s, record count | JSON, not records |
| `README.txt` | release note: packaging commit, producer, record count, dataset_version, attribution | text |

The records cover the yearly `PVOUT` layer at the 26 pilot places (25 available; Reykjavik `unavailable`, `masked_in_bounds`) and one area statistic, the unweighted mean over the Virginia bounding box (`partial`, coverage 0.973). Which places and areas a release covers is a 01A-77 decision; this dictionary defines the record, not the place list. The coverage check reads every CSV, JSON, GeoJSON and Parquet file in the folder, so a renamed or added file is caught, not missed.

## 3. Reading rules that apply to every record

These are the semantics the exit criteria ask for. Each rule names the limitation it implements and the schema field that carries it.

Availability and NoData (L1, L2). Read `status` before `value`. Only `status = available` records carry a number; for every other status `value` is null and `reason` says why, using the ADR reason codes: `outside_bounds` (north of the coverage edge or south of 60 S), `masked_in_bounds` (inside the raster but masked by the provider, for example Reykjavik and all of Iceland), `nonfinite`, `source_fill_value`, `no_valid_values` (an area where every cell was one of the above). Null is never 0, records are never dropped for being unavailable, and a value is never taken from a neighbouring cell silently. The temperature and elevation layers can be available where the solar layers are masked; each layer is its own record with its own status.

Temporal interpretation (L4). Every GSA value is a long-term average, not a measurement of any year and not a series: `temporal_interpretation` is `long_term_climatology` for the yearly layers and `monthly_climatology` for PVOUT_01 to PVOUT_12 (the average July, not July of any year, `month` = 7). `period_start` and `period_end` are null because there is no dated period; `period_description` gives the provider's regional averaging window (`long-term average; regional window 1994-2025 to 2019-2025; provider release 2026`). A consumer must not compute trends, must not present a value as current, and converts daily to yearly with 365.25. A question about a specific year, last week, today or a forecast is answered with `status = unsupported`, `reason = temporal_not_available`, never with the average.

Source and version (L8, L12). Every record carries `source_id` (`gsa`), `source_version` (`v2.2.68`), `source_product`, `dataset_version` (`gsa-v2.2.68-2026-05-06`) and `retrieved_at` (null for file sources). The metadata block, keyed by `dataset_version`, carries the provider, release date, licence, definition, coverage and the path of the source manifest with the raw archive SHA-256 per layer. The attribution sentence is in the release note and must travel with any value shown to a user. A new provider release is a new `dataset_version`, never an overwrite.

Aggregation and completeness (L3, L10, L11, L13). `data_basis` says how the value was produced: `cell_at_point`, `area_statistic`, `grid_cell` or `derived`. An `area_statistic` record also carries `statistic`, `aggregation_method`, `weighting`, and the counts `n_expected`, `n_valid`, `n_missing` with cell-count coverage `coverage = n_valid / n_expected` (not area coverage); `completeness` summarises it as `complete`, `partial` or `unavailable`. Statistics use valid cells only; NoData cells are never counted as 0 and never imputed; zero valid cells gives `status = unavailable`, `reason = no_valid_values`. No minimum coverage is built into the record (D6): the record reports coverage and the consumer decides. Consumers compare only records with the same `data_basis` and `layer`. ELE includes sea-floor depths (negative values) and must not be used as land elevation without a land mask.

Precision and uncertainty (L5, L6). The provider's regional irradiation accuracy estimates are not a universal PVOUT comparison threshold. `uncertainty_class` is nullable until its assignment rule is implemented (D3); `within_uncertainty` stays null until an applicable comparison method is agreed and validated. Do not classify two places as indistinguishable merely because their values differ by less than 4% or 5%. PVOUT is potential for a reference 1 kWp fixed, optimally tilted crystalline-silicon system, not measured installation output.

Identity. A record is identified by `record_id` within a `dataset_version` (`gsa:PVOUT:fairfax-va-gmu`, `gsa:PVOUT:virginia-bbox:mean`). Places are also identified by coordinates (`query_lat`, `query_lon`, with `cell_lat`, `cell_lon` showing the cell actually read) or by `area_bbox`; the schema carries no separate place-name field, so a server that resolves names to coordinates keeps that mapping on its side and shows the coordinates it used.

Solar-only scope (L14). These records provide solar-resource evidence, not investment, agriculture or electrification decisions. Name the additional cost, grid, demand, policy, water, crop or land factors a question requires; do not rank such decisions from PVOUT alone.

## 4. Handoff

The processed-data handoff for the Sprint 2 MCP server skeleton and for Sprint 3 is `docs/handoff/archive/sprint2_processed_handoff.md`: what to load, how to verify it, the rules above as code-level checks on the schema fields, the questions the data can and cannot answer, the open items Sprint 3 inherits, and the completion evidence of this release.

## 5. Known limitations

The processed records inherit the provider's limitations. Before using any value, read [`../limitations/gsa_pvout_limitations.md`](../limitations/gsa_pvout_limitations.md) (Task 3.3, 01A-70). In short: coverage is 60 S to 60 N (65 N only west of 40 E; Iceland absent); NoData is a null value with a status and a reason, never 0; the value is a long-term average over a regional window (1994-2025 to 2019-2025, provider release 2026), not a time series; irradiation uncertainty is region-specific and supplies no validated universal PVOUT comparison threshold; and PVOUT is the daily electricity of a reference 1 kWp fixed, optimally tilted crystalline-silicon PV system, in kWh/kWp/day.

## 6. Change control

The dictionary is versioned with the schema and the pipeline. A change to `FIELDS` in `src/schema/output_record.py`, or a pipeline change that writes a column not in `FIELDS`, fails the coverage check until this dictionary is updated in the same pull request. The version line at the top is bumped with each change and the change is listed here.

| Version | Date | Change |
|---|---|---|
| 1.0 | September 2026 | first draft, written as wide per-tier tables before the schema decision |
| 2.0 | September 2026 | rewritten to the ADR 0002 output record; coverage check now compares with `src/schema/output_record.py`; artefact list marked pending 01A-77; limitations record linked by relative path |
| 2.1 | September 2026 | matched schema types/nullability; strict release inventory and record checks; corrected comparison policy and completed main integration |
| 2.2 | October 2026 | aligned to the real 01A-77 output: actual file names (`gsa_pvout_records.*`, no Parquet), release folder `data/processed/gsa/` staged from the flat pipeline output, real `record_id` and `period_description` strings (closes D1), real metadata block keys, CSV `operands` joined with `;` as in ADR 0002; run manifest excluded from and GeoJSON added to the coverage check; manifest records the producer from the run manifest; release produced and its manifest committed |

Release mode uses `check_dictionary_coverage --require-records`: it requires nonempty record files and checks every JSON and GeoJSON record, CSV row width and Parquet field names. The default command supports schema-only development before a release exists. Neither field coverage nor matching checksums validates scientific results; use the pipeline validation evidence (`docs/validation/01A-78/`) and `validate_record` as well. Manifest verification rejects unexpected and missing files. The release script writes the manifest and the release note but does not commit or push.
