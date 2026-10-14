# 01A-82 — GSA MCP Tool Description

> **Historical contract notice:** This document records the GSA-only contract at the time of its task. Task 01A-116 later replaced the `list_global_solar_atlas_available_pv_power_potential_geographies` tool with `list_available_solar_and_weather_data_sources_and_locations`. See `docs/mcp/01A-116-nasa-power-mcp-tool.md` for the current contract.

## Purpose

This document describes the initial Team Aurora Model Context Protocol (MCP) tools for accessing prepared Global Solar Atlas (GSA) photovoltaic power potential (PVOUT) data.

The current MCP implementation exposes prepared pilot-location data from the committed Team Aurora GSA artifact. It provides long-term annual PVOUT climatology and does not provide historical observations, daily or weekly time-series data, current PV generation, or forecasts.

The existing MCP server exposes tool metadata through the tool signatures, docstrings, and server instructions in src/mcp/server.py. This document provides the detailed human-readable tool contract and does not modify the server implementation. Returned GSA records follow the generic output schema defined in src/schema/output_record.py and the source definitions and limitations documented in docs/data_dictionary.md and docs/limitations/gsa_pvout_limitations.md.

## Available MCP Tools

The GSA MCP server exposes three tools:

### `get_global_solar_atlas_annual_pv_power_potential_at_location`

Returns annual long-term GSA PVOUT for a location contained in the prepared Team Aurora pilot artifact.

Parameters:

- `place` — required location name. The current implementation accepts a case-insensitive exact match to a prepared pilot location.
- `date` — optional date parameter. GSA PVOUT in the current tool is long-term climatology, so providing a date results in an explicit unsupported response rather than substituting the annual climatology.
- `temporal_resolution` — optional temporal-resolution request. The supported value is `long_term`, which is the default. Other temporal resolutions are explicitly unsupported.

### `get_global_solar_atlas_annual_pv_power_potential_area_mean`

Returns the annual long-term GSA PVOUT mean for a prepared area. The current
processed artifact provides the `Virginia bounding box` area. The response
preserves the aggregation method, weighting, cell counts, coverage, and
completeness.

### `list_global_solar_atlas_available_pv_power_potential_geographies`

Lists supported geography names using the required `geography_type` parameter.
Use `location` for prepared point locations or `area` for defined regions with
area-mean records. The parameterized design consolidates two listing operations
that use the same discovery behavior.
## Returned Record and Field Meanings

`get_global_solar_atlas_annual_pv_power_potential_at_location` returns a structured point-value record when GSA PVOUT is available for the requested pilot location. The record follows the generic output schema in `src/schema/output_record.py`.

For GSA-specific field semantics, the PVOUT variable definition, `kWh/kWp/day` unit, temporal meaning, and NoData handling are traced to `docs/data_dictionary.md`; the implemented response field names and status/reason vocabulary follow the generic schema in `src/schema/output_record.py`.

| Field | Meaning for the current GSA PVOUT tool |
|---|---|
| `schema_version` | Version of the Team Aurora generic output-record schema. |
| `record_id` | Unique identifier for the returned GSA point-value record. |
| `record_kind` | `point_value` for the current pilot lookup tool. |
| `source_id` | `gsa`, identifying Global Solar Atlas as the source. |
| `source_version` | GSA source/model version represented by the prepared artifact. |
| `source_product` | Specific GSA source product from which the value was prepared. |
| `dataset_version` | Version identifier for the prepared Team Aurora dataset. |
| `retrieved_at` | Retrieval timestamp when applicable; may be null for the committed static artifact. |
| `layer` | GSA data layer. The current tool exposes `PVOUT`. |
| `variable_name` | Human-readable definition of the returned PVOUT variable. |
| `value` | Numeric PVOUT when available; otherwise null. |
| `unit` | `kWh/kWp/day` for PVOUT. |
| `source_unit` | Unit recorded for the source variable. |
| `status` | Availability state such as `available` or `unavailable`. |
| `reason` | Explanation for a non-available result, such as `masked_in_bounds`. |
| `geometry_type` | `point` for the current pilot-location lookup. |
| `query_lat`, `query_lon` | Coordinates representing the requested pilot location. |
| `cell_lat`, `cell_lon` | Coordinates of the GSA raster cell used for the returned value. |
| `area_name`, `area_bbox` | Area fields from the generic schema; not used for the current point lookup. |
| `data_basis` | `cell_at_point` for the current lookup. |
| `resolution_arcsec` | Native PVOUT spatial resolution, 30 arc-seconds (approximately 1 km). |
| `uncertainty_class` | Generic-schema uncertainty field; may be null when not assigned by the current pilot artifact. |
| `temporal_interpretation` | `long_term_climatology`. |
| `temporal_resolution` | `long_term` for the current annual tool. |
| `period_start`, `period_end` | Generic dated-period fields; not used as a historical observation interval for the climatological value. |
| `period_description` | Human-readable explanation of the long-term averaging period and release context. |
| `month` | Generic monthly field; null for the current annual tool. |
| `time_standard` | Generic time-standard field; not applicable to the current annual climatology. |
| `provisional` | Indicates whether the record is provisional. |
| `statistic`, `aggregation_method`, `weighting` | Generic aggregation fields; not used by the current point lookup. |
| `n_expected`, `n_valid`, `n_missing`, `coverage`, `completeness` | Generic aggregation/completeness fields; not used by the current point lookup. |
| `operands`, `within_uncertainty` | Generic comparison fields; not used by the current point lookup. |

## Data Meaning, Resolution, and Coverage

PVOUT represents photovoltaic power potential in `kWh/kWp/day`: the long-term average daily electricity potential of a reference 1 kWp fixed, optimally tilted crystalline-silicon PV system. It must not be described as the actual generation of a specific PV installation.

The current tool returns annual long-term climatology rather than observations for a particular date or year. GSA monthly layers may exist elsewhere in the project, but the current MCP tool exposes annual long-term PVOUT only.

The PVOUT source resolution is 30 arc-seconds, approximately 1 km. This resolution does not support rooftop-scale or site-specific engineering conclusions.

Global Solar Atlas coverage is limited. The provider's modeled data generally cover land from 60°S to 60°N, extending to approximately 65°N only west of 40°E in parts of Scandinavia and the Americas; coverage across Siberia extends only to approximately 60°N. Iceland is absent from the source coverage, and the Reykjavik pilot location therefore has no valid PVOUT value and is represented as source NoData rather than zero.

The current MCP implementation is further restricted to locations contained in the committed Team Aurora pilot artifact. It is not an arbitrary-coordinate global lookup service.


## Availability, Unsupported Requests, and Errors

The MCP response must distinguish a valid value, source NoData, an unsupported request, an invalid request, and an actual data-access failure. A null value must never be interpreted as zero.

| Situation | `status` | `value` | `reason` | MCP `isError` |
|---|---|---|---|---|
| Valid request and GSA value exists | `available` | Numeric PVOUT | null | `false` |
| Valid request but GSA source has NoData | `unavailable` | null | Source reason such as `masked_in_bounds` or `nonfinite` | `false` |
| Valid request asks for unsupported temporal data | `unsupported` | null | `temporal_not_available` | `false` |
| Invalid place or parameter | `error` | null | `invalid_parameter` | `true` |
| Prepared data or provenance cannot be read | `error` | null | `data_access_failure` | `true` |

Source NoData is not a tool failure. For example, a prepared location whose GSA cell is masked returns `status: unavailable`, a null value, and the appropriate reason. Missing source data must not be replaced with zero, a neighboring value, an average, or another estimate.

An unsupported temporal request is also not an MCP execution failure. If a caller supplies a date or requests a temporal resolution other than `long_term`, the current tool returns `status: unsupported`, `reason: temporal_not_available`, and `isError: false`. This indicates that the tool executed successfully but the requested temporal capability is not provided by the dataset/tool.

Invalid parameters and actual data-access failures are MCP tool errors and therefore return `isError: true`.

## Supported and Declined Question Types

The current tool is intended for questions that can be answered from annual long-term GSA PVOUT at one of the prepared pilot locations, for example:

- typical long-term PV potential at a supported pilot location;
- retrieval of the PVOUT value, unit, source/version, spatial context, and temporal interpretation for that location; and
- discovery of supported location or area names through `list_global_solar_atlas_available_pv_power_potential_geographies`.

The current tool must not answer the following requests by presenting annual climatology as if it were the requested information:

- PVOUT for a specific historical date, month, or year;
- historical change or year-to-year trend questions;
- daily or weekly PVOUT observations;
- current or real-time PV generation;
- future conditions or forecasts;
- arbitrary locations that are not present in the prepared pilot artifact;
- rooftop-scale or site-specific engineering conclusions;
- variables that are not exposed by the current tool; or
- complete investment, agriculture, electrification, or site-selection decisions that require factors beyond the available solar-resource evidence.

Where a broader decision question includes a solar-resource component, GSA PVOUT may provide that component, but it must not be presented as a complete decision or recommendation.

## Aggregation Behavior

The location-retrieval tool returns one point-value record and does not
perform regional aggregation. The separate
`get_global_solar_atlas_annual_pv_power_potential_area_mean` tool returns the
existing prepared Virginia bounding-box mean with its documented aggregation
method, weighting, cell counts, coverage, and completeness.

The server does not provide arbitrary regional aggregation or multi-record
comparison. Clients must not infer capabilities beyond the prepared point and
area records merely because the generic output schema contains additional
aggregation or comparison fields.

## Source NoData and Valid Zero

Unavailable source data and valid numerical zero are different states.

For source NoData, the tool returns a null `value` with `status: unavailable` and an explanatory `reason`. It must never substitute numeric zero for missing data.

A legitimate source value of zero, where a variable permits zero, remains a numeric value and is not treated as missing. This distinction prevents downstream MCP clients or LLMs from interpreting missing source data as a measured zero.

## Provenance and Traceability

The current MCP response is derived from the committed Team Aurora prepared GSA pilot artifact rather than querying the Global Solar Atlas web application at request time.

The tool description and response semantics are traced to the following project artifacts:

- `src/mcp/server.py` — implemented MCP tools, parameters, unsupported-request behavior, and MCP error signaling.
- `src/mcp/gsa_pilot_data.py` — prepared pilot-data lookup and record construction.
- `src/schema/output_record.py` — generic output fields, status vocabulary, reason vocabulary, and validation rules.
- `docs/data_dictionary.md` — GSA variable definitions, units, temporal meaning, NoData rules, and known limitations.
- `docs/limitations/gsa_pvout_limitations.md` — geographic coverage, temporal limitations, NoData behavior, resolution, and use-case constraints.
- `docs/provenance/gsa_pvout_provenance.md` and related provenance artifacts — source and dataset provenance.
- `docs/use_cases/gsa_use_case_fitness_assessment.md` — supported, partially supported, and unsupported question categories.
- `docs/mcp/01A-81-initial-gsa-server.md` — implementation scope and verification instructions for the initial GSA MCP server.

The generic schema is authoritative for implemented response field names. Some older documentation contains provisional names created before the generic schema was finalized; MCP documentation should use the implemented schema names such as `status`, `n_expected`, `n_valid`, `n_missing`, and `coverage`.



