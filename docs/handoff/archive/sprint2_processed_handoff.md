# Processed-data handoff - Sprint 2 to the MCP server (Task 5.2) and Sprint 3

Task [01A-79](https://daencapstone.myjetbrains.com/youtrack/issue/01A-79). Written by Bhuvan Sri Sai Damarla for the server skeleton owners (Task 5.2) and for whoever builds the full server in Sprint 3. Companion to the data dictionary in `docs/data_dictionary/`. Version 2.2: aligned to the real 01A-77 output and the produced release; rewritten to the ADR 0002 output record in version 2.0.

## 1. What you are being handed

One release of **output records** built from the Global Solar Atlas 2.0 World yearly PVOUT layer (model v2.2.68, release 2026-05-06, period to 2025) by the Sprint 2 pipeline (task 01A-77, `src/preprocessing/raster_pipeline.py`), in the generic schema of `docs/adr/0002-generic-output-schema.md` and `src/schema/output_record.py`. Every record is one value or statistic for one layer at one point or area, with its status, reason, unit, source, version, temporal meaning and counts.

The release holds 27 records: yearly `PVOUT` at the 26 pilot places of `docs/limitations/evidence/pilot-places.csv` (25 `available`; Reykjavik `unavailable`, `masked_in_bounds`) and one area statistic, the unweighted mean over the Virginia bounding box (`gsa:PVOUT:virginia-bbox:mean`, 3.928 kWh/kWp/day, `partial`, coverage 0.973). No monthly, irradiation, tilt, temperature or elevation layer is in this release.

The pipeline writes its files flat to `data/processed/`; `scripts/release_processed.sh` copies them into the release folder `data/processed/gsa/` and adds the release note. The 01A-64 pilot validation set that also lives in `data/processed/` is separate and is not this release.

| File | What it holds |
|---|---|
| `gsa_pvout_records.json` | the 27 records with the metadata block inline; the file to load in the server |
| `gsa_pvout_records.csv` + `gsa_pvout_records.metadata.json` | the same records as a table, with the metadata block as a sidecar |
| `gsa_pvout_records.geojson` | the same records as map features |
| `gsa_pvout_records.run.json` | the pipeline's run manifest (source archive SHA-256, pipeline script SHA-256, artefact SHA-256s, record count); not records |
| `README.txt` | release note: packaging commit, producer, record count, dataset_version, attribution |

Location: SharePoint `Data > global-solar-atlas > processed/`; in a repository checkout the release is rebuilt at `data/processed/gsa/`. Checksums: `docs/provenance/processed_manifest.md`.

## 2. Before you load anything

1. Verify the copy: `PROCESSED_DIR=<your copy> python -m src.preprocessing.processed_manifest verify` must end with `ALL PASS`. A server must refuse to start on a folder that does not pass.
2. Confirm the fields: `PROCESSED_DIR=<your copy> python -m src.preprocessing.check_dictionary_coverage --require-records` must say "dictionary matches the schema". It compares the dictionary with `FIELDS` in `src/schema/output_record.py` and every record in every file with both.
3. Validate records as you read them with `validate_record` from `src/schema/output_record.py`.
4. Read `docs/limitations/gsa_pvout_limitations.md` once. The rules below are the short form.

## 3. The rules the server must implement (with the field that carries each)

Status contract (L1, L2). Read `status` first. `available`: return `value` with `unit`. `unavailable`: return no number, return `reason` and a sentence: `outside_bounds` -> "outside the provider's coverage (60 S to 60 N)"; `masked_in_bounds` -> "no provider data for this location" (Iceland, some coasts); `nonfinite`, `source_fill_value`, `no_valid_values` -> "no valid data". Never 0, never extrapolate, never fall back to a neighbouring cell silently; `cell_lat`/`cell_lon` show which cell was read.

Temporal (L4). Every answer carries `temporal_interpretation` and `period_description` and the words "long-term average"; monthly records also carry `month`. A question about a year, a trend, last week, today or a forecast is answered with `status = unsupported`, `reason = temporal_not_available`, not with the average. Daily to yearly is 365.25.

Definition and unit (L6). PVOUT is presented as "potential for a 1 kWp fixed, optimally tilted PV system, kWh per kWp per day", never as "output". Units come from `unit` and the metadata block, not from the raster.

Data basis and counts (L3, L10, L13). Return `data_basis` with every value, and for an `area_statistic` also `statistic`, `weighting`, `n_valid`, `n_expected` and `coverage`. Do not compare records with different `data_basis` or `layer`. Do not hide a `partial` completeness; show the coverage and let the user judge (D6).

Uncertainty (L5). `uncertainty_class` is nullable pending its assignment rule (D3). Keep `within_uncertainty` null until an applicable comparison method is agreed and validated. Regional irradiation estimates do not establish a universal 4% or 5% PVOUT comparison threshold. A null flag means uncertainty has not been assessed, not that an ordering is significant. Do not build composite scores from these values.

Attribution and version (L8, L12). Every response includes `dataset_version` and the attribution sentence from the release note. The server never calls the provider at query time.

Elevation (L11). ELE records, when a later release adds them, may be negative (sea floor). Do not use them for terrain screening without a land mask; no land mask ships with this release.

## 4. Questions this release answers, and does not

Answers: yearly PV power potential (long-term average) at the 26 pilot places, and the mean over the Virginia bounding box with its coverage; comparisons between records of the same layer and data basis, with the uncertainty caveat; the definition, period, source, version and licence of any value.

Not supported, and the server says so with `status = unsupported`: any specific year; change over time; today's or this month's weather; a forecast; a specific rooftop or site (`site_level_not_supported`); monthly, irradiation, tilt, temperature or elevation values (not in this release); anything requiring the raster itself. Reykjavik is inside the solar raster bounds and gives `unavailable` / `masked_in_bounds`.

## 5. Contract tests the server should carry

On the Sprint 2 release (the records exist):

- Fairfax, VA (GMU) (38.8304, -77.3078): record `gsa:PVOUT:fairfax-va-gmu`, `status = available`, value 4.010 kWh/kWp/day, `data_basis = cell_at_point`.
- Reykjavik (64.1466, -21.9426): record `gsa:PVOUT:reykjavik-iceland`, `status = unavailable`, `reason = masked_in_bounds`, `value` null.
- Virginia bounding box: record `gsa:PVOUT:virginia-bbox:mean`, `status = available`, `completeness = partial`, `n_valid` 345,750 of `n_expected` 355,212, coverage 0.973.

Server behaviour (no record needed): any "trend since 2010" question gives `status = unsupported`, `reason = temporal_not_available`.

Future-layer tests (need layers or record kinds that are not in the Sprint 2 release; keep them for the release that adds them):

- `TEMP` at Reykjavik is `available` while `PVOUT` there is `masked_in_bounds`.
- A point at 70 N gives `status = unavailable`, `reason = outside_bounds`.
- Phoenix vs Calama as a `comparison` record: both operands available; `within_uncertainty` remains null until the applicable comparison method is validated.

## 6. Open items Sprint 3 inherits

1. D2 to D6 in `docs/data_dictionary/gsa_pvout_processed.md`, in particular the `uncertainty_class` rule (D3) and the minimum coverage per use case (D6). D1 is closed by the 01A-77 record identifiers.
2. Place-name resolution: the schema carries coordinates and bounding boxes, not a separate name field; the server keeps its own name-to-coordinate mapping and shows the coordinates it used.
3. The layers beyond yearly PVOUT, and a land mask for ELE.
4. The provider has no refresh schedule; re-pull is manual (`docs/provenance/gsa_pvout_provenance.md`). A new release is a new `dataset_version`, a pipeline re-run and a new manifest; the dictionary version is bumped in the same pull request.
5. Written confirmation from Erasmus.ai that a long-term-average dataset meets their need (A3 in the limitations record).

## 7. Who to ask

Schema: ADR 0002 owner (task 01A-76). Pipeline and record production: task 01A-77 owner. Validation: task 01A-78 owner. Dictionary, limitations, this note: Bhuvan.

## 8. Completion evidence

Release produced on 03 October 2026 (UTC).

- Producer: `src/preprocessing/raster_pipeline.py` at commit 36956ff (task 01A-77), script SHA-256 `29fba1014270d217a980df7a1f0005701a73e6f2fab57f7feacbfeaf2984156a`; run manifest `gsa_pvout_records.run.json`, generated 2026-10-03T20:09:09.639212+00:00.
- dataset_version `gsa-v2.2.68-2026-05-06`; 27 records (26 pilot points: 25 available, Reykjavik unavailable; one Virginia bounding-box mean).
- Source archive SHA-256 verified by the pipeline: `97a206a0ba78ce4d0b08cb640003d0bc5c6066ffc79c63a5dd335bc3ec4852eb` (the staged release in `docs/provenance/gsa_manifest.json`).
- The four record files are byte-identical to the artefacts validated in task 01A-78: [`docs/validation/01A-78/final-validation-2026-09-30.json`](../../validation/01A-78/final-validation-2026-09-30.json), `artifact_sha256`.
- Release inventory and checksums: [`docs/provenance/processed_manifest.md`](../../provenance/processed_manifest.md) (6 files, 107,161 bytes), packaged from commit `56b2a61`.
- Storage: SharePoint Data > global-solar-atlas > processed > gsa (the 6 files of the release folder). In a checkout the release is rebuilt at `data/processed/gsa/` with `python -m src.preprocessing.raster_pipeline` and `bash scripts/release_processed.sh`.
- Separate-copy check by the owner: a copy of the release folder made outside the checkout passed `processed_manifest verify` with ALL PASS (6 of 6 files) on 03 October 2026. The verifier's check of the stored copy is recorded on PR #40.

Solar-only scope: respond with the solar-resource evidence only. Investment, agriculture and electrification decisions require additional variables; name the missing factors instead of ranking those decisions from PVOUT alone (L14).
