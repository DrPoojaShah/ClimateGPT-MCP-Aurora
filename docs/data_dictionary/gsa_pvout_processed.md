# Field definitions - Sprint 2 processed tables

Part of the data dictionary for task [01A-79](https://daencapstone.myjetbrains.com/youtrack/issue/01A-79). Read `README.md` in this folder first for the layout and the reading rules; this file defines each column. The coverage check (`src/preprocessing/check_dictionary_coverage.py`) parses the tables below: every column in a processed file must appear in the "Field" column of the table for its file, spelled exactly.

Types are the logical types; CSV stores them as text, Parquet and SQLite as the native type in the "Storage" column. "Null" says whether the field may be NULL and when.

## Table: tier tables (`gsa_pvout_countries.csv`, `gsa_pvout_admin1.csv`, `gsa_pvout_cities.csv`, `gsa_pvout_grid10km.parquet`)

All four tier tables have the same columns.

### Identity

| Field | Type | Storage | Unit | Null | Meaning |
|---|---|---|---|---|---|
| place_id | string | text | - | never | Stable key for the row. countries: ISO 3166-1 alpha-3 (`USA`); admin1: GeoNames admin1 code (`US.VA`); cities: GeoNames id as text (`4758023` for Fairfax); grid10km: `g10_<lat>_<lon>` with the cell centre to 2 decimals (`g10_38.85_-77.30`). Unique within a table. |
| tier | string | text | - | never | One of `countries`, `admin1`, `cities`, `grid10km`. Repeated in every row so a union of the tables stays unambiguous. |
| place_name | string | text | - | never | Display name: GeoNames ASCII name for countries, admin1 and cities; the cell id for grid10km. Not unique; never match on it alone. |
| country_iso3 | string | text | - | never | ISO 3166-1 alpha-3 of the country the place belongs to; for grid10km the country containing the cell centre, or `XXX` for open ocean cells. |
| admin1_name | string | text | - | countries, grid10km | First-level administrative unit name (state, province) for admin1 and cities rows. |
| geoname_id | integer | int64 | - | grid10km | GeoNames id of the place; present for countries, admin1 and cities. |
| latitude | decimal | float64 | degrees, WGS84 | never | Latitude of the lookup point: the GeoNames coordinate for places, the cell centre for grid10km. |
| longitude | decimal | float64 | degrees, WGS84 | never | Longitude of the lookup point, -180 to 180. |

### Solar values (long-term averages; see temporal rule)

| Field | Type | Storage | Unit | Null | Meaning |
|---|---|---|---|---|---|
| pvout_ltay | decimal | float64 | kWh/kWp/day | when nodata_reason is set | Photovoltaic power potential, yearly long-term average of daily totals, for a 1 kWp fixed, optimally tilted crystalline-silicon reference system. Provider layer `PVOUT_LTAy_AvgDailyTotals`. Multiply by 365.25 for kWh/kWp/year. Observed range in the audit: 0.725 to 6.735. |
| pvout_ltam_01 ... pvout_ltam_12 | decimal | float64 | kWh/kWp/day | when nodata_reason is set | Monthly long-term average of daily PVOUT totals for January (01) to December (12). Twelve columns. A climatology, not any particular year. Day-weighted mean over the twelve months agrees with pvout_ltay within 0.001. |
| ghi | decimal | float64 | kWh/m2/day | when nodata_reason is set | Global horizontal irradiation, long-term yearly average of daily totals. Native 9 arcsec layer. |
| dni | decimal | float64 | kWh/m2/day | when nodata_reason is set | Direct normal irradiation, long-term yearly average of daily totals. |
| dif | decimal | float64 | kWh/m2/day | when nodata_reason is set | Diffuse horizontal irradiation, long-term yearly average of daily totals. |
| gti | decimal | float64 | kWh/m2/day | when nodata_reason is set | Global tilted irradiation at the optimum tilt, long-term yearly average of daily totals. |
| opta | decimal | float64 | degrees | when nodata_reason is set | Optimum tilt angle of a fixed PV module to maximise yearly yield. Native 120 arcsec layer (coarser than the others). Observed 0 to 65. |

### Other layers

| Field | Type | Storage | Unit | Null | Meaning |
|---|---|---|---|---|---|
| temp_c | decimal | float64 | degrees C | out_of_extent only | Air temperature at 2 m, long-term yearly average. Present in some places where solar layers are masked (Reykjavik: 4.31). |
| elevation_m | integer | int32 | metres | out_of_extent only | Terrain elevation from the provider's ELE layer, which includes GEBCO bathymetry: negative values are sea floor, down to -5,059 in the audit. Not land elevation; apply a land mask before terrain use. |

### Availability and NoData

| Field | Type | Storage | Unit | Null | Meaning |
|---|---|---|---|---|---|
| pvout_available | boolean | bool | - | never | True when pvout_ltay is not NULL. The one-column answer to "can this place be answered". |
| nodata_reason | string | text | - | when pvout_available is true | Why the solar values are NULL: `out_of_extent`, `masked_in_bounds`, `non_finite`, `no_valid_cells`. NULL when a value is present. Never blank, never 0. |

### Aggregation and completeness

| Field | Type | Storage | Unit | Null | Meaning |
|---|---|---|---|---|---|
| data_basis | string | text | - | never | `centroid_cell` (the raster cell containing the lookup point) or `area_mean` (mean of valid cells inside the place polygon or the 10 km cell). Countries and admin1 rows are area_mean; cities are centroid_cell in Sprint 2 (a polygon tier is a Sprint 3 decision); grid10km rows are area_mean over the 30 arcsec cells in the 10 km cell. |
| n_cells | integer | int32 | cells | never | Number of 30 arcsec raster cells considered. 1 for centroid_cell. |
| n_valid_cells | integer | int32 | cells | never | Number of those cells with a finite PVOUT value. |
| completeness | decimal | float64 | ratio 0 to 1 | never | n_valid_cells / n_cells. 1.0 for a centroid_cell row with a value, 0.0 for one without. |
| uncertainty_class | string | text | - | when pvout_available is false | `typical` (about +/-4 % on irradiation) or `elevated` (up to +/-8 %), assigned by the Task 4.3 rule from latitude, coast distance and terrain class. Differences under 5 % between places are within model uncertainty. |

### Temporal

| Field | Type | Storage | Unit | Null | Meaning |
|---|---|---|---|---|---|
| period_start | integer | int16 | year | never | First year of the provider's averaging window for the row's location (1994, 1999, 2007, 2017 or 2019 depending on region). |
| period_end | integer | int16 | year | never | Last year of the window: 2025 for the 2026 release. |
| period_kind | string | text | - | never | Always `long_term_average`. Present so a consumer that unions this table with a future time-series table can tell the two apart. |

### Provenance

| Field | Type | Storage | Unit | Null | Meaning |
|---|---|---|---|---|---|
| source_id | string | text | - | never | Key into `gsa_sources.csv`, for example `gsa_v2_2026_world`. |
| extracted_at | timestamp | text, ISO 8601 UTC | - | never | When the pipeline produced the row, for example `2026-09-30T14:05:00Z`. Same value for every row of one run. |
| pipeline_version | string | text | - | never | Git commit of `202670-001-Team-Aurora` that produced the file, short hash, for example `0ef73ef`. |

## Table: `gsa_sources.csv`

One row per provider layer used. Referenced by `source_id`; consumers join to it to attribute and to know what they are looking at.

| Field | Type | Storage | Unit | Null | Meaning |
|---|---|---|---|---|---|
| source_id | string | text | - | never | Key, for example `gsa_v2_2026_world`. One id covers the whole 2026 World release; layers are rows under it. |
| layer | string | text | - | never | Provider layer code: `PVOUT_LTAy`, `PVOUT_LTAm`, `GHI`, `DNI`, `DIF`, `GTI`, `OPTA`, `TEMP`, `ELE`. |
| provider | string | text | - | never | `World Bank Group / ESMAP, data by Solargis`. |
| dataset | string | text | - | never | `Global Solar Atlas 2.0, World GIS data`. |
| release | string | text | - | never | `2026 (period to 2025)`; the previous release was 2019. |
| model_version | string | text | - | never | `Solargis v2.2.68` as printed in the provider's metadata PDF (the XML edition tag says "version 1" and is not the model version). |
| archive_file | string | text | - | never | Raw archive file name, for example `World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip`. |
| archive_sha256 | string | text | - | never | SHA-256 of the raw archive, matching `data/raw/gsa/SHA256SUMS.txt` and `docs/provenance/gsa_manifest.md`. |
| archive_bytes | integer | int64 | bytes | never | Size of the raw archive. |
| native_resolution_arcsec | integer | int16 | arcseconds | never | 30 for PVOUT, TEMP, ELE; 9 for GHI, DNI, DIF, GTI; 120 for OPTA. |
| nodata_native | string | text | - | never | How the raster marks missing data: `NaN` for the float32 solar layers; `none declared` for TEMP and ELE. |
| unit | string | text | - | never | Unit of the layer's values as documented here (the raster band tags are empty). |
| source_url | string | text | - | never | `https://globalsolaratlas.info/download/world`. |
| licence | string | text | - | never | `CC BY 4.0` with the World Bank addition (binding mediation and arbitration clause). |
| attribution | string | text | - | never | The required attribution sentence, verbatim, as in the README of this folder. |
| retrieved_on | date | text, ISO 8601 | - | never | Date the archive was downloaded by the staging task. |

## Column order

Files are written with the columns in the order they appear above, identity first and provenance last, so a `head -1` of any tier table reads as a sentence. The coverage check does not depend on order.
