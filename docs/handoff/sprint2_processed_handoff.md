# Processed-data handoff - Sprint 2 to the MCP server (Task 5.2) and Sprint 3

Task [01A-79](https://daencapstone.myjetbrains.com/youtrack/issue/01A-79). Written by Bhuvan Sri Sai Damarla for the server skeleton owners (Task 5.2) and for whoever builds the full server in Sprint 3. Companion to the data dictionary in `docs/data_dictionary/`. Version 2.1: aligned definitions and release verification; rewritten to the ADR 0002 output record.

## 1. What you are being handed

One release of **output records** built from the Global Solar Atlas 2.0 World layers (model v2.2.68, release 2026-05-06, period to 2025) by the Sprint 2 pipeline (task 01A-77), in the generic schema of `docs/adr/0002-generic-output-schema.md` and `src/schema/output_record.py`. Every record is one value or statistic for one layer at one point or area, with its status, reason, unit, source, version, temporal meaning and counts. The pilot validation set under `data/processed/` (task 01A-64) is separate and is not this release.

Status at hand-over: the record definition, the dictionary, the coverage check and the manifest tooling are in the repository; the processed files themselves are produced by the first full 01A-77 run, after which `scripts/release_processed.sh` fills in the manifest and the release note. Until that run, load the reference samples in `docs/schema/samples/` to build against; they have the same fields.

| File (planned) | What it holds |
|---|---|
| `gsa_output_records.parquet` | every record of the release; the file to load in the server |
| `gsa_output_records.csv` + `gsa_output_records.metadata.json` | the same records for tools without Parquet |
| `gsa_output_records.json` | the same records with the metadata block inline |
| `README.txt` | release note: pipeline commit, run date, record count, dataset_version, attribution |

Location: working copy on the team VM at `/srv/aurora/data/processed/gsa/`; backup on SharePoint `Data > global-solar-atlas > processed/`. Checksums: `docs/provenance/processed_manifest.md`.

## 2. Before you load anything

1. Verify the copy: `PROCESSED_DIR=<your copy> python -m src.preprocessing.processed_manifest verify` must end with `ALL PASS`. A server must refuse to start on a folder that does not pass.
2. Confirm the fields: `PROCESSED_DIR=<your copy> python -m src.preprocessing.check_dictionary_coverage --require-records` must say "dictionary matches the schema". It compares the dictionary with `FIELDS` in `src/schema/output_record.py` and every file's columns with both.
3. Validate records as you read them with `validate_record` from `src/schema/output_record.py`.
4. Read `docs/limitations/gsa_pvout_limitations.md` once. The rules below are the short form.

## 3. The rules the server must implement (with the field that carries each)

Status contract (L1, L2). Read `status` first. `available`: return `value` with `unit`. `unavailable`: return no number, return `reason` and a sentence: `outside_bounds` -> "outside the provider's coverage (60 S to 60 N)"; `masked_in_bounds` -> "no provider data for this location" (Iceland, some coasts); `nonfinite`, `source_fill_value`, `no_valid_values` -> "no valid data". Never 0, never extrapolate, never fall back to a neighbouring cell silently; `cell_lat`/`cell_lon` show which cell was read.

Temporal (L4). Every answer carries `temporal_interpretation` and `period_description` and the words "long-term average"; monthly records also carry `month`. A question about a year, a trend, last week, today or a forecast is answered with `status = unsupported`, `reason = temporal_not_available`, not with the average. Daily to yearly is 365.25.

Definition and unit (L6). PVOUT is presented as "potential for a 1 kWp fixed, optimally tilted PV system, kWh per kWp per day", never as "output". Units come from `unit` and the metadata block, not from the raster.

Data basis and counts (L3, L10, L13). Return `data_basis` with every value, and for an `area_statistic` also `statistic`, `weighting`, `n_valid`, `n_expected` and `coverage`. Do not compare records with different `data_basis` or `layer`. Do not hide a `partial` completeness; show the coverage and let the user judge (D6).

Uncertainty (L5). `uncertainty_class` is nullable pending its assignment rule (D3). Keep `within_uncertainty` null until an applicable comparison method is agreed and validated. Regional irradiation estimates do not establish a universal 4% or 5% PVOUT comparison threshold. A null flag means uncertainty has not been assessed, not that an ordering is significant. Do not build composite scores from these values.

Attribution and version (L8, L12). Every response includes `dataset_version` and the attribution sentence from the metadata block. The server never calls the provider at query time.

Elevation (L11). ELE records may be negative (sea floor). Do not use them for terrain screening without a land mask; Sprint 2 ships no land mask.

## 4. Questions this release answers, and does not

Answers: solar potential (yearly, and by month as a climatology) at a point or over a bounding box between 60 S and 60 N; the irradiation components, optimum tilt, temperature and elevation for the same; comparisons between records of the same layer and data basis, with the uncertainty caveat; the definition, period, source, version and licence of any value.

Not supported, and the server says so with `status = unsupported`: any specific year; change over time; today's or this month's weather; a forecast; a specific rooftop or site (`site_level_not_supported`); points outside the actual layer bounds give `unavailable` / `outside_bounds`; Reykjavik is inside the solar raster bounds and gives `unavailable` / `masked_in_bounds` for solar layers while TEMP/ELE remain available; anything requiring the raster itself.

## 5. Contract tests the server should carry (from the limitations record)

- Fairfax, VA (38.85, -77.30): `PVOUT` record `status = available`, value near 4.0 kWh/kWp/day, `data_basis = cell_at_point`.
- Reykjavik (64.13, -21.90): `PVOUT` record `status = unavailable`, `reason = masked_in_bounds`; the `TEMP` record for the same point is `available`.
- A point at 70 N: `status = unavailable`, `reason = outside_bounds`.
- Phoenix vs Calama: both available; `within_uncertainty` remains null until the applicable comparison method is validated.
- Any "trend since 2010" question: `status = unsupported`, `reason = temporal_not_available`.

## 6. Open items Sprint 3 inherits

1. D1 to D6 in `docs/data_dictionary/gsa_pvout_processed.md`, in particular the `uncertainty_class` rule (D3) and the minimum coverage per use case (D6).
2. Place-name resolution: the schema carries coordinates and bounding boxes, not names; the server keeps its own name-to-coordinate mapping and shows the coordinates it used.
3. A land mask for ELE.
4. The provider has no refresh schedule; re-pull is manual (`docs/provenance/gsa_pvout_provenance.md`). A new release is a new `dataset_version`, a pipeline re-run and a new manifest; the dictionary version is bumped in the same pull request.
5. Written confirmation from Erasmus.ai that a long-term-average dataset meets their need (A3 in the limitations record).

## 7. Who to ask

Schema: ADR 0002 owner (task 01A-76). Pipeline and record production: task 01A-77 owner. Validation: task 01A-64 owner. Dictionary, limitations, this note: Bhuvan.

## 8. Completion evidence to add after 01A-77

Pending: actual pipeline commit and validation results, dataset_version, release inventory and agreed storage URL/path, committed manifest link, and the result of verifying a separately copied release. No processed release is claimed by this preparation PR. Keep 01A-79 open until these exist.

Solar-only scope: respond with the solar-resource evidence only. Investment, agriculture and electrification decisions require additional variables; name the missing factors instead of ranking those decisions from PVOUT alone (L14).
