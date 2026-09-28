# Field definitions - Sprint 2 processed records (Global Solar Atlas)

Part of the data dictionary for task [01A-79](https://daencapstone.myjetbrains.com/youtrack/issue/01A-79). Read `README.md` in this folder first for the layout and the reading rules; this file defines each field.

The processed artefact is a set of **output records** in the generic schema decided in [ADR 0002](../adr/0002-generic-output-schema.md) (`docs/adr/0002-generic-output-schema.md`, task 01A-76). One record holds one value or one statistic for one place or area, one layer and one period. There is no wide table: the twelve monthly PVOUT values of a place are twelve records, and the yearly PVOUT, GHI, DNI, DIF, GTI, OPTA, TEMP and ELE values are one record each. Every record has every field below, in this order; a field that does not apply is null, never blank and never 0.

The machine-readable definition is `src/schema/output_record.py` (`FIELDS`, `validate_record`). The tables below repeat that definition and add what each field holds when the source is the Global Solar Atlas. If the two ever disagree, `src/schema/output_record.py` wins and this file is corrected in the same pull request: `src/preprocessing/check_dictionary_coverage.py` fails when a field is in one and not the other, and `tests/unit/test_processed_artefacts.py` runs that check.

Types are the logical types of ADR 0002; CSV stores everything as text (empty cell = null), Parquet and JSON store the native type.

## Record fields

### Identity and version

| Field | Type | Null | Meaning, and the value for Global Solar Atlas records |
|---|---|---|---|
| schema_version | string | never | Version of the record schema, `1.0` for ADR 0002 as accepted. A consumer refuses a record whose major version it does not know. |
| record_id | string | never | `<source>:<layer>:<place or area>[:<period>]`, unique within one dataset_version. Examples: `gsa:PVOUT:point_38.8500_-77.3000`, `gsa:PVOUT_07:point_38.8500_-77.3000` (July climatology), `gsa:PVOUT:bbox_...` for an area statistic. The place part is the query point to four decimals or the area name. |
| record_kind | string | never | `point_value` (one raster cell at a point), `area_statistic` (a statistic over the cells in a bounding box), `comparison` (a derived record comparing two operands; see `operands`). Sprint 2 produces point values and area statistics. |
| source_id | string | never | `gsa`. (`nasa_power` is reserved by the ADR for the second source; no NASA POWER records exist in Sprint 2.) |
| source_version | string | never | Provider model version, `v2.2.68` as printed in the provider's metadata PDF (the XML edition tag says "version 1" and is not the model version). |
| source_product | string | never | `Global Solar Atlas 2.0, World GIS data (GeoTIFF)`. |
| dataset_version | string | never | `gsa-v2.2.68-2026-05-06`: source, model version and the provider release date of the staged archives. Key into the metadata block. A new provider release means a new dataset_version, a pipeline re-run and a new manifest. |
| retrieved_at | timestamp | never | When the raw archives were downloaded by the staging task (01A-60), ISO 8601 UTC; one value for the whole dataset_version, copied into every record. |

### Layer and value

| Field | Type | Null | Meaning, and the value for Global Solar Atlas records |
|---|---|---|---|
| layer | string | never | Provider layer code: `PVOUT` (yearly), `PVOUT_01` to `PVOUT_12` (monthly climatology, January to December), `GHI`, `DNI`, `DIF`, `GTI`, `OPTA`, `TEMP`, `ELE`. The raw archive each code comes from is in the metadata block. |
| variable_name | string | never | Human name of the layer: `PV power potential`, `PV power potential, July`, `Global horizontal irradiation`, `Direct normal irradiation`, `Diffuse horizontal irradiation`, `Global tilted irradiation at optimum angle`, `Optimum tilt angle`, `Air temperature at 2 m`, `Terrain elevation`. |
| value | number | when status is not `available` | The value, in `unit`. Null whenever the record is unavailable, unsupported, insufficient or in error; a consumer never reads `value` without reading `status`. |
| unit | string | never | Unit of `value` after the pipeline's conversion: `kWh/kWp/day` (PVOUT), `kWh/m2/day` (GHI, DNI, DIF, GTI), `deg` (OPTA), `degC` (TEMP), `m` (ELE). `Wh/m2` is in the ADR vocabulary for the second source and does not occur in GSA records. Units are taken from the provider documentation, not from the raster (its band tags are empty). |
| source_unit | string | never | Unit as published by the provider for the layer. For every GSA layer it equals `unit` (no conversion); it is kept so a consumer can see that. |

### Status and reason

| Field | Type | Null | Meaning, and the value for Global Solar Atlas records |
|---|---|---|---|
| status | string | never | `available` (value present), `unavailable` (the source has no value here), `insufficient_data` (a statistic could not be computed to the agreed standard), `unsupported` (the question is outside what the source can answer), `error` (the request itself failed). Only `available` records carry a number. |
| reason | string | when status is `available` | Why the record is not available; one of the ADR reason codes for the status. `unavailable`: `outside_bounds` (north of the coverage edge, south of 60 S), `masked_in_bounds` (inside the raster but masked by the provider, for example Reykjavik and all of Iceland), `nonfinite` (NaN or infinity in the cell), `source_fill_value` (the provider's declared NoData value), `no_valid_values` (an area statistic where every cell was one of the above). `insufficient_data`: `too_few_periods`, `incomplete_inputs`, `below_agreed_threshold`. `unsupported`: `temporal_not_available` (a dated year, week or day: GSA is a climatology), `forecast_not_available`, `variable_not_in_source`, `site_level_not_supported`. `error`: `invalid_coordinates`, `invalid_parameter`, `data_access_failure`, `timeout`, `version_not_found`. |

### Where

| Field | Type | Null | Meaning, and the value for Global Solar Atlas records |
|---|---|---|---|
| geometry_type | string | never | `point` for point values; `bbox` for area statistics. |
| query_lat | number | for bbox records | Latitude the consumer asked for, WGS84 degrees, -90 to 90. |
| query_lon | number | for bbox records | Longitude asked for, -180 to 180. |
| cell_lat | number | when no cell was read | Latitude of the centre of the raster cell that supplied the value (30 arcsec grid; 9 arcsec for the irradiation layers; 120 arcsec for OPTA). Lets a consumer see how far the cell is from the query. |
| cell_lon | number | when no cell was read | Longitude of that cell centre. |
| area_name | string | for point records | Name the consumer gave the area, if any (for example `Fairfax County`), else the bbox as text. |
| area_bbox | string | for point records | `min_lon,min_lat,max_lon,max_lat` in WGS84 degrees. |
| data_basis | string | never | `cell_at_point` (the single cell containing the query point), `area_statistic` (computed over the cells in `area_bbox`), `grid_cell` (a whole native cell, for grid exports), `derived` (computed from other records, for example a comparison). A consumer only compares records with the same data_basis. |
| resolution_arcsec | integer | never | Native resolution of the layer read: 30 for PVOUT, PVOUT_01 to PVOUT_12, TEMP and ELE; 9 for GHI, DNI, DIF and GTI; 120 for OPTA. |
| uncertainty_class | string | until the rule is implemented | `typical` (about +/-4 % on irradiation) or `elevated` (up to +/-8 %: latitude above 50 degrees, humid tropics, coasts, high-aerosol and mountain regions). Null in Sprint 2 for every record, because the rule that assigns it is not implemented yet (see D3 below). |

### When

| Field | Type | Null | Meaning, and the value for Global Solar Atlas records |
|---|---|---|---|
| temporal_interpretation | string | never | What the value means in time. GSA records are `long_term_climatology` (yearly layers) or `monthly_climatology` (PVOUT_01 to PVOUT_12: the average January, not January of any year). The other ADR values (`historical_dated`, `higher_frequency_dated`, `recent_provisional`, `current_condition`, `forecast`) never occur for GSA; a question that needs one gets `status = unsupported`, `reason = temporal_not_available`. |
| temporal_resolution | string | never | `long_term` for the yearly layers, `monthly` for the monthly layers. `daily` and `hourly` are reserved for the second source. |
| period_start | date | always for GSA | Start of a dated period. Null for every GSA record: a climatology has no dated period. The provider's averaging window is stated in `period_description` and in the metadata block. |
| period_end | date | always for GSA | End of a dated period; null for GSA, as above. |
| period_description | string | never | Human text for the period: `long-term average of daily totals over the provider's regional window (1994, 1999, 2007, 2017 or 2019 to 2025 depending on region), release 2026` for yearly layers; the same with `, July` for a monthly layer. |
| month | integer | unless the layer is monthly | 1 to 12 for PVOUT_01 to PVOUT_12; null for every other layer. |
| time_standard | string | for climatologies | `LST` or `UTC` for dated values. Null for GSA records, which have no clock time. |
| provisional | boolean | never | `false` for every GSA record; the provider publishes finished releases, not provisional data. |

### How the value was computed

| Field | Type | Null | Meaning, and the value for Global Solar Atlas records |
|---|---|---|---|
| statistic | string | for point values | The statistic an `area_statistic` record holds, as named in `src/schema/output_record.py` (mean, minimum, maximum, and so on). Null for `point_value` records, which hold the cell value itself. |
| aggregation_method | string | for point values | How the cells were combined, as named in the schema module; describes the computation, not the weighting. |
| weighting | string | for point values | `unweighted` (every valid cell counts once), `area_weighted` (cells weighted by their area, which shrinks with latitude), `day_weighted_365_25` (months weighted by their length, used when a yearly figure is derived from the twelve monthly layers). |
| n_expected | integer | for point values | Number of cells (or periods) the statistic should have used. |
| n_valid | integer | for point values | Number that held a finite value and were used. |
| n_missing | integer | for point values | `n_expected - n_valid`. NoData cells are never counted as 0 and never imputed. |
| coverage | number | for point values | `n_valid / n_expected`, 0 to 1. Reported with every statistic so a consumer can judge it; the record itself does not decide whether the coverage is enough. |
| completeness | string | never | `complete` (every expected input used), `partial` (a statistic from some inputs; check `coverage`), `unavailable` (no numeric result). A point value is `complete` when available and `unavailable` otherwise. |

### Derived records

| Field | Type | Null | Meaning, and the value for Global Solar Atlas records |
|---|---|---|---|
| operands | string | unless record_kind is `comparison` | The `record_id` values a comparison was computed from, as a JSON list in CSV and Parquet, a list in JSON. |
| within_uncertainty | boolean | unless record_kind is `comparison` | `true` when the two operands differ by less than the uncertainty of the source (about 4 % for GSA irradiation), meaning the difference is not meaningful. |

## Metadata block

One metadata block accompanies every set of records, keyed by `dataset_version`. It carries what is the same for every record and is therefore not repeated per record: provider and product, model version, provider release date, `retrieved_at`, the raw archive name and SHA-256 for each `layer` (matching `data/raw/gsa/SHA256SUMS.txt` and `docs/provenance/gsa_manifest.md`), native resolution, declared NoData handling (`NaN` for the float32 solar layers, none declared for TEMP and ELE), the provider's averaging window, spatial coverage (60 S to 60 N, to 65 N west of 40 E), licence (`CC BY 4.0` with the World Bank addition) and the attribution sentence that must travel with any value shown to a user:

"Obtained from the Global Solar Atlas 2.0, a free, web-based application developed and operated by Solargis s.r.o. on behalf of the World Bank Group, utilizing Solargis data, with funding provided by the Energy Sector Management Assistance Program (ESMAP)."

The exact keys are those of `docs/schema/samples/output_records.metadata.json`; the block is stored inside the JSON serialisation, as a sidecar `<file>.metadata.json` next to a CSV, and in the file metadata of a Parquet file.

## Serialisations

The same record is written in any of the four forms ADR 0002 allows. Field names and order are identical in all of them.

| Form | File | Notes |
|---|---|---|
| JSON | `<name>.json` | `{"metadata": {...}, "records": [...]}`; lists stay lists. |
| CSV | `<name>.csv` + `<name>.metadata.json` | UTF-8, header row of the field names in schema order, empty cell = null, `operands` as a JSON string. |
| Parquet | `<name>.parquet` | Native types; metadata block in the file's key-value metadata. Preferred for the full processed release. |
| GeoJSON | `<name>.geojson` | One Feature per record; geometry from `query_lat`/`query_lon` (Point) or `area_bbox` (Polygon); every field in `properties`. |

Reference examples of all four, produced from the schema module, are in `docs/schema/samples/`.

## Field order

Files are written with the fields in the order they appear above, which is the order of `FIELDS` in `src/schema/output_record.py`: identity and version first, derived-record fields last. The coverage check compares names, not order.

## Provisional items (D1 to D6)

Decisions the schema leaves to the pipeline or to a later task. Each is labelled in the tables above; none is implemented in this pull request.

| Item | What is open | Owner |
|---|---|---|
| D1 | Exact `record_id` place part for area statistics (area name versus bbox text). | 01A-76 / 01A-77 |
| D2 | Whether monthly records repeat the yearly `period_description` or shorten it. | 01A-77 |
| D3 | The rule that assigns `uncertainty_class`; until it exists the field is null. | Task 4.3 owner |
| D4 | The names allowed in `statistic` and `aggregation_method` beyond mean, minimum and maximum. | `src/schema/output_record.py` |
| D5 | Whether Sprint 2 writes grid exports (`data_basis = grid_cell`) or only point values and area statistics. | 01A-77 |
| D6 | Minimum acceptable `coverage` for an area statistic; not fixed here, decided per use case, so records report coverage and never hide a partial result. | consumer / Task 5.2 |
