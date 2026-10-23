# Field definitions - Sprint 2 processed records (Global Solar Atlas)

Part of the data dictionary for task [01A-79](https://daencapstone.myjetbrains.com/youtrack/issue/01A-79). Read `README.md` in this folder first for the layout and the reading rules; this file defines each field.

The processed artefact is a set of **output records** in the generic schema decided in [ADR 0002](../adr/0002-generic-output-schema.md) (`docs/adr/0002-generic-output-schema.md`, task 01A-76). One record holds one value or one statistic for one place or area, one layer and one period. There is no wide table: the twelve monthly PVOUT values of a place would be twelve records, and the yearly PVOUT, GHI, DNI, DIF, GTI, OPTA, TEMP and ELE values one record each. Every record has every field below, in this order; a field that does not apply is null, never blank and never 0.

The machine-readable definition is `src/schema/output_record.py` (`FIELDS`, `validate_record`). The tables below repeat that definition and add what each field holds when the source is the Global Solar Atlas. If the two ever disagree, `src/schema/output_record.py` wins and this file is corrected in the same pull request: `src/preprocessing/check_dictionary_coverage.py` fails when a field is in one and not the other, and `tests/unit/test_processed_artefacts.py` runs that check.

Types and nullable flags match FIELDS in the schema module; conditional requirements are described in the Meaning column. CSV stores everything as text (empty cell = null), JSON and GeoJSON store the native type.

What the Sprint 2 release contains (01A-77 pipeline, `src/preprocessing/raster_pipeline.py`): 27 records of the yearly `PVOUT` layer only. 26 are `point_value` records at the pilot places in `docs/limitations/evidence/pilot-places.csv` (25 `available`; Reykjavik `unavailable` with `masked_in_bounds`), and one is an `area_statistic`, the mean over the Virginia bounding box (`partial`, coverage 0.973). The other layers below (monthly PVOUT, GHI, DNI, DIF, GTI, OPTA, TEMP, ELE) are defined so the same record serves them when a later pipeline run adds them; no Sprint 2 record carries them.

## Record fields

### Identity and version

| Field | Type | Nullable | Meaning, and the value for Global Solar Atlas records |
|---|---|---|---|
| schema_version | str | no | Version of the record schema, `0.2.0` for the current ADR 0002 implementation (0.2.0 added the `derived_statistic` record kind and the `day_weighted_calendar` weighting, task 01A-128; records written as 0.1.0 remain valid). A consumer refuses a record whose major version it does not know. |
| record_id | str | no | `<source>:<layer>:<place or area>[:<statistic>]`, unique within one dataset_version. Point records use the pilot place name in lower case, spaces as hyphens, commas and brackets removed: `gsa:PVOUT:fairfax-va-gmu`, `gsa:PVOUT:reykjavik-iceland`. The area statistic is `gsa:PVOUT:virginia-bbox:mean`. |
| record_kind | str | no | `point_value` (one raster cell at a point), `area_statistic` (a statistic over the cells in a bounding box), `comparison` (a derived record comparing two operands; see `operands`), `derived_statistic` (a calculated value for one place over a stated period, such as a monthly climatological mean, a seasonal range or a multi-year period mean; `data_basis` is `derived`, the aggregation fields are populated with counts in the unit named by `aggregation_method`, `operands` and `within_uncertainty` are null). Sprint 2 produces point values and one area statistic; the NASA POWER analysis tools (01A-128) produce derived statistics. |
| source_id | str | no | `gsa` for this release. The shared schema also supports `nasa_power`; this dictionary covers the GSA release only. |
| source_version | str | no | Provider model version, `v2.2.68` as printed in the provider's metadata PDF (the XML edition tag says "version 1" and is not the model version). |
| source_product | str | no | The GSA archive name for the record's layer, as mapped in `docs/provenance/gsa_manifest.json`: `World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF` for yearly PVOUT. |
| dataset_version | str | no | `gsa-v2.2.68-2026-05-06`: source, model version and the provider release date of the staged archives. Key into the metadata block. A new provider release means a new dataset_version, a pipeline re-run and a new manifest. |
| retrieved_at | datetime | yes | Null for GSA file records under ADR 0002. For API sources, the UTC retrieval timestamp is required; archive acquisition dates remain in source provenance. |

### Layer and value

| Field | Type | Nullable | Meaning, and the value for Global Solar Atlas records |
|---|---|---|---|
| layer | str | no | Provider layer code: `PVOUT` (yearly), `PVOUT_01` to `PVOUT_12` (monthly climatology, January to December), `GHI`, `DNI`, `DIF`, `GTI`, `OPTA`, `TEMP`, `ELE`. The Sprint 2 release holds `PVOUT` only. |
| variable_name | str | no | Human name of the layer: `PV power potential` for point records; `PV power potential, mean over Virginia bounding box` for the area statistic. Later layers: `Global horizontal irradiation`, `Direct normal irradiation`, `Diffuse horizontal irradiation`, `Global tilted irradiation at optimum angle`, `Optimum tilt angle`, `Air temperature at 2 m`, `Terrain elevation`. |
| value | float | yes | Null when status is not `available`. The value, in `unit`. Null whenever the record is unavailable, unsupported, insufficient or in error; a consumer never reads `value` without reading `status`. |
| unit | str | no | Unit of `value` after the pipeline's conversion: `kWh/kWp/day` (PVOUT), `kWh/m2/day` (GHI, DNI, DIF, GTI), `deg` (OPTA), `degC` (TEMP), `m` (ELE). `Wh/m2` is in the ADR vocabulary for the second source and does not occur in GSA records. Units are taken from the provider documentation, not from the raster (its band tags are empty). |
| source_unit | str | yes | Unit as published by the provider for the layer. For every GSA layer it equals `unit` (no conversion); it is kept so a consumer can see that. |

### Status and reason

| Field | Type | Nullable | Meaning, and the value for Global Solar Atlas records |
|---|---|---|---|
| status | str | no | `available` (value present), `unavailable` (the source has no value here), `insufficient_data` (a statistic could not be computed to the agreed standard), `unsupported` (the question is outside what the source can answer), `error` (the request itself failed). Only `available` records carry a number. |
| reason | str | yes | Null when status is `available`. Why the record is not available; one of the ADR reason codes for the status. `unavailable`: `outside_bounds` (north of the coverage edge, south of 60 S), `masked_in_bounds` (inside the raster but masked by the provider, for example Reykjavik and all of Iceland), `nonfinite` (NaN or infinity in the cell), `source_fill_value` (the provider's declared NoData value), `no_valid_values` (an area statistic where every cell was one of the above). `insufficient_data`: `too_few_periods`, `incomplete_inputs`, `below_agreed_threshold`. `unsupported`: `temporal_not_available` (a dated year, week or day: GSA is a climatology), `forecast_not_available`, `variable_not_in_source`, `site_level_not_supported`. `error`: `invalid_coordinates`, `invalid_parameter`, `data_access_failure`, `timeout`, `version_not_found`. |

### Where

| Field | Type | Nullable | Meaning, and the value for Global Solar Atlas records |
|---|---|---|---|
| geometry_type | str | no | `point` for point values; `bbox` for area statistics. |
| query_lat | float | yes | Null for bbox records. Latitude the consumer asked for, WGS84 degrees, -90 to 90. |
| query_lon | float | yes | Null for bbox records. Longitude asked for, -180 to 180. |
| cell_lat | float | yes | Null when no cell was read. Latitude of the centre of the raster cell that supplied the value (30 arcsec grid; 9 arcsec for the irradiation layers; 120 arcsec for OPTA). Lets a consumer see how far the cell is from the query. |
| cell_lon | float | yes | Null when no cell was read. Longitude of that cell centre. |
| area_name | str | yes | Null for point records. Name of the area: `Virginia bounding box` in the Sprint 2 release. |
| area_bbox | str | yes | Null for point records. `min_lon,min_lat,max_lon,max_lat` in WGS84 degrees: `-83.6754,36.5407,-75.2422,39.466` for the Virginia bounding box. |
| data_basis | str | no | `cell_at_point` (the single cell containing the query point), `area_statistic` (computed over the cells in `area_bbox`), `grid_cell` (a whole native cell, for grid exports), `derived` (computed from other records, for example a comparison or a derived statistic). A consumer only compares records with the same data_basis. |
| resolution_arcsec | float | no | Native resolution of the layer read: 30 for PVOUT, PVOUT_01 to PVOUT_12, TEMP and ELE; 9 for GHI, DNI, DIF and GTI; 120 for OPTA. |
| uncertainty_class | str | yes | Null until the rule is implemented. `typical` (about +/-4 % on irradiation) or `elevated` (up to +/-8 %: latitude above 50 degrees, humid tropics, coasts, high-aerosol and mountain regions). Null in Sprint 2 for every record, because the rule that assigns it is not implemented yet (see D3 below). |

### When

| Field | Type | Nullable | Meaning, and the value for Global Solar Atlas records |
|---|---|---|---|
| temporal_interpretation | str | no | What the value means in time. GSA records are `long_term_climatology` (yearly layers) or `monthly_climatology` (PVOUT_01 to PVOUT_12: the average January, not January of any year). The other ADR values (`historical_dated`, `higher_frequency_dated`, `recent_provisional`, `current_condition`, `forecast`) never occur for GSA; a question that needs one gets `status = unsupported`, `reason = temporal_not_available`. |
| temporal_resolution | str | no | `long_term` for the yearly layers, `monthly` for the monthly layers. `daily` and `hourly` are reserved for the second source. |
| period_start | date | yes | Start of a dated period. Null for every GSA record: a climatology has no dated period. The provider's averaging window is stated in `period_description` and in the metadata block. |
| period_end | date | yes | End of a dated period; null for GSA, as above. |
| period_description | str | yes | Human text for the period. Every Sprint 2 record holds `long-term average; regional window 1994-2025 to 2019-2025; provider release 2026`. How monthly records will word it is open (D2). |
| month | int | yes | Null unless the layer is monthly. 1 to 12 for PVOUT_01 to PVOUT_12; null for every other layer. |
| time_standard | str | yes | Null for climatologies. `LST` or `UTC` for dated values. Null for GSA records, which have no clock time. |
| provisional | bool | no | `false` for every GSA record; the provider publishes finished releases, not provisional data. |

### How the value was computed

| Field | Type | Nullable | Meaning, and the value for Global Solar Atlas records |
|---|---|---|---|
| statistic | str | yes | Null for point values. The statistic an `area_statistic` record holds: `mean` in the Sprint 2 release. A `derived_statistic` record holds `mean` or `range`; a `comparison` record holds `difference`. Null for `point_value` records, which hold the cell value itself. |
| aggregation_method | str | yes | Null for point values. How the cells were combined; describes the computation, not the weighting: `mean of valid cells; NoData excluded` in the Sprint 2 release. |
| weighting | str | yes | Null for point values. `unweighted` (every valid cell counts once; the Sprint 2 area statistic), `area_weighted` (cells weighted by their area, which shrinks with latitude), `day_weighted_365_25` (months weighted by their length, used when a yearly figure is derived from the twelve monthly layers), `day_weighted_calendar` (actual leap-aware calendar days; used by the NASA POWER period means, because it reproduces the provider's annual value). |
| n_expected | int | yes | Null for point values. Number of cells (or periods) the statistic should have used: 355,212 for the Virginia bounding box. |
| n_valid | int | yes | Null for point values. Number that held a finite value and were used: 345,750 for the Virginia bounding box. |
| n_missing | int | yes | Null for point values. `n_expected - n_valid` (9,462 for the Virginia bounding box). NoData cells are never counted as 0 and never imputed. |
| coverage | float | yes | Null for point values. `n_valid / n_expected`, 0 to 1: cell-count or period-count coverage, not area coverage (0.973 for the Virginia bounding box). Reported with every statistic so a consumer can judge it; the record itself does not decide whether the coverage is enough. |
| completeness | str | yes | `complete` (every expected input used), `partial` (a statistic from some inputs; check `coverage`), `unavailable` (no numeric result). Point records leave it null in the Sprint 2 release; their `status` says whether the cell held a value. The area statistic is `partial`. |

### Derived records

| Field | Type | Nullable | Meaning, and the value for Global Solar Atlas records |
|---|---|---|---|
| operands | list | yes | Null unless record_kind is `comparison`. The `record_id` values a comparison was computed from, ordered A then B: a native list in JSON and GeoJSON, joined with `;` in CSV (ADR 0002). Null in every Sprint 2 record and in every `derived_statistic` record, whose inputs are the source records of the period named in `period_description`. |
| within_uncertainty | bool | yes | Nullable pending an agreed, validated comparison method for the source and statistic. Do not infer this flag from a universal 4% or 5% PVOUT threshold. The historical ADR example is not validation of such a method. |

## Metadata block

One metadata block accompanies each record set. It holds what is the same for every record and is therefore not repeated per record. Its keys in the Sprint 2 release are `schema_version`, `crs` (`EPSG:4326`), `adr` (path of ADR 0002) and `datasets`, which maps each `dataset_version` to: `source` (Global Solar Atlas 2.0, Solargis for World Bank/ESMAP), `model_version` (`v2.2.68`), `release` (`2026-05`), `source_file_date` (`2026-05-06`), `licence` (CC BY 4.0 with the Global Solar Atlas terms of use), `definition` (what PVOUT means), `coverage` (60 S to 65 N with regional northern-limit variation; ocean and out-of-coverage cells are NoData) and `manifest` (`docs/provenance/gsa_manifest.json`, which holds the raw archive names and SHA-256 sums per layer).

The block does not carry the attribution sentence. The release note `README.txt` in the release folder carries it, and it must travel with any value shown to a user:

"Obtained from the Global Solar Atlas 2.0, a free, web-based application developed and operated by Solargis s.r.o. on behalf of the World Bank Group, utilizing Solargis data, with funding provided by the Energy Sector Management Assistance Program (ESMAP)."

The block is stored inside the JSON and GeoJSON files (top-level `metadata`) and as the sidecar `gsa_pvout_records.metadata.json` next to the CSV.

## Serialisations

The Sprint 2 release writes the same 27 records in three of the four forms ADR 0002 allows. Field names and order are identical in all of them.

| Form | File | Notes |
|---|---|---|
| JSON | `gsa_pvout_records.json` | `{"metadata": {...}, "records": [...], "response_examples": []}`; lists stay lists. |
| CSV | `gsa_pvout_records.csv` + `gsa_pvout_records.metadata.json` | UTF-8, header row of the field names in schema order, empty cell = null, booleans `true`/`false`, `operands` joined with `;`. |
| GeoJSON | `gsa_pvout_records.geojson` | One Feature per record; geometry from `query_lat`/`query_lon` (Point) or `area_bbox` (Polygon); every field in `properties`; the metadata block at the top level. |
| Parquet | not produced in Sprint 2 | Allowed by ADR 0002 (native types, metadata block in the file's key-value metadata); the coverage check reads it if a later run writes one. |

The pipeline also writes `gsa_pvout_records.run.json`, its run manifest: run time, the verified SHA-256 of the source archive, the SHA-256 of the pipeline script and of each artefact, and the record count. It describes the records and holds none, so the coverage check skips it; the release manifest records it as the producer identity.

Reference examples of all four forms, produced from the schema module, are in `docs/schema/samples/`.

## Field order

Files are written with the fields in the order they appear above, which is the order of `FIELDS` in `src/schema/output_record.py`: identity and version first, derived-record fields last. The coverage check compares names, not order.

## Provisional items (D1 to D6)

Decisions the schema leaves to the pipeline or to a later task. Each is labelled in the tables above.

| Item | What is open | Owner |
|---|---|---|
| D1 | Closed by the 01A-77 output: point records use the place name (`gsa:PVOUT:reykjavik-iceland`), the area statistic uses the area name and the statistic (`gsa:PVOUT:virginia-bbox:mean`). | 01A-76 / 01A-77 |
| D2 | Whether monthly records repeat the yearly `period_description` or shorten it. No monthly record is in the Sprint 2 release. | 01A-77 |
| D3 | The rule that assigns `uncertainty_class`; until it exists the field is null. | Task 4.3 owner |
| D4 | The names allowed in `statistic` and `aggregation_method` beyond mean, minimum and maximum. | `src/schema/output_record.py` |
| D5 | Whether a later release writes grid exports (`data_basis = grid_cell`). The Sprint 2 release writes point values and one area statistic only. | 01A-77 |
| D6 | Minimum acceptable `coverage` for an area statistic; not fixed here, decided per use case, so records report coverage and never hide a partial result. | consumer / Task 5.2 |
