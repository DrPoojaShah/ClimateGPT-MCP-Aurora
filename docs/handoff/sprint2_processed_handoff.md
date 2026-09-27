# Processed-data handoff - Sprint 2 to the MCP server (Task 5.2) and Sprint 3

Task [01A-79](https://daencapstone.myjetbrains.com/youtrack/issue/01A-79). Written by Bhuvan Sri Sai Damarla for Santhoshini and John (server skeleton, Task 5.2) and for whoever builds the full server in Sprint 3. Companion to the data dictionary in `docs/data_dictionary/`.

## 1. What you are being handed

One release of processed tables built from the Global Solar Atlas 2.0 World layers (2026 release, period to 2025) by the Sprint 2 pipeline (`src/preprocessing/`, Task 4.2), validated against the provider's web application for the pilot places (Task 4.4) and cleaned under the Task 4.3 rules.

| File | What it answers |
|---|---|
| `gsa_pvout_countries.csv` | "solar potential of <country>" - area mean |
| `gsa_pvout_admin1.csv` | "solar potential of <state or province>" - area mean |
| `gsa_pvout_cities.csv` | "solar potential of <city>" - the raster cell at the GeoNames point |
| `gsa_pvout_grid10km.parquet` | any point: nearest 10 km cell, area mean over its 30 arcsec cells |
| `gsa_sources.csv` | provenance and the attribution sentence, joined by `source_id` |
| `gsa_pvout_sprint2.sqlite` | the same five tables in one file for the server |
| `README.txt` | release note: pipeline commit, run date, row counts |

Location: working copy on the team VM at `/srv/aurora/data/processed/gsa/`; backup on SharePoint `Data > global-solar-atlas > processed/`. Checksums: `docs/provenance/processed_manifest.md`.

## 2. Before you load anything

1. Copy the folder and verify it: `PROCESSED_DIR=<your copy> python -m src.preprocessing.processed_manifest verify` must end with `ALL PASS`. A server must refuse to start on a folder that does not pass.
2. Confirm the dictionary matches the files: `PROCESSED_DIR=<your copy> python -m src.preprocessing.check_dictionary_coverage` must say "every column documented".
3. Read `docs/limitations/gsa_pvout_limitations.md` once. The rules below are the short form.

## 3. The rules the server must implement (with the dictionary field that carries each)

Null contract (L1, L2). If `pvout_available` is false, return no number. Return `nodata_reason` and a sentence: `out_of_extent` -> "outside the provider's coverage (60 S to 60 N)"; `masked_in_bounds` -> "no provider data for this location" (Iceland, some coasts); `non_finite`, `no_valid_cells` -> "no valid data". Never 0, never extrapolate, never fall back to a neighbouring place silently.

Temporal (L4). Every answer carries `period_start`-`period_end` and the words "long-term average". Questions about a year, a trend, or current conditions are answered `not_supported` with the reason, not with the average. Daily to yearly is 365.25.

Definition and unit (L6). PVOUT is presented as "potential for a 1 kWp fixed, optimally tilted PV system, kWh per kWp per day", never as "output". Units come from the dictionary, not from the raster (its band tags are empty).

Data basis (L3, L10). Return `data_basis`, `n_cells` and `completeness` with the value. Do not compare a `centroid_cell` row with an `area_mean` row. Match cities by `place_id` or `geoname_id`, never by name alone; when a name is ambiguous return the candidates with `country_iso3` and `admin1_name`.

Uncertainty (L5). Return `uncertainty_class`. When two places differ by less than 5 % say they are indistinguishable. Do not build composite scores from these values.

Attribution (L8). Every response includes the attribution sentence from `gsa_sources.csv` and `source_id`. The server never calls the provider at query time.

Elevation (L11). `elevation_m` may be negative (sea floor). Do not use it for terrain screening without a land mask; Sprint 2 ships no land mask.

## 4. Questions this release answers, and does not

Answers: solar potential (yearly, and by month as a climatology) for a country, a first-level region, a city of 15,000 or more people, or any point on land between 60 S and 60 N; the irradiation components and optimum tilt for the same; comparisons between places of the same tier, with the 5 % rule; the definition, period, source and licence of any value.

Not supported, and the server says so: any specific year; change over time; today's or this month's weather; a specific rooftop or site; places north of the coverage edge (Iceland, northern Scandinavia east of 40 E, northern Siberia, Antarctica); anything requiring the raster itself.

## 5. Contract tests the server should carry (from the record)

- Fairfax, VA (`geoname_id` 4758023): `pvout_available` true, value near 4.0 kWh/kWp/day, `data_basis` centroid_cell.
- Reykjavik (`geoname_id` 3413829): `pvout_available` false, `nodata_reason` masked_in_bounds, `temp_c` present.
- A point at 70 N: `nodata_reason` out_of_extent.
- Phoenix vs Calama: both available; ordering by value only after the 5 % rule.
- Any "trend since 2010" question: `not_supported`.

## 6. Open items Sprint 3 inherits

1. City polygons (an `area_mean` city tier) - decision pending with the partner; Sprint 2 cities are centroid only.
2. The uncertainty-class rule is a simple regional rule (Task 4.3); a finer rule needs provider input.
3. A land mask for `elevation_m`.
4. The provider has no refresh schedule; re-pull is manual (`docs/provenance/gsa_pvout_provenance.md`). A new release means a new `source_id`, a pipeline re-run and a new manifest; the dictionary version is bumped in the same pull request.
5. Written confirmation from Erasmus.ai that a long-term-average dataset meets their need (A3 in the record).

## 7. Who to ask

Pipeline and tiers: Santhoshini, Wafaa (Task 4.2). Cleaning and uncertainty rule: Task 4.3 owner. Validation: Pranavi (Task 4.4). Dictionary, limitations, this note: Bhuvan.
