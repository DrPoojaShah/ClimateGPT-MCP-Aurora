# 01A-81 Initial GSA MCP Server

> **Historical contract notice:** This document records the GSA-only contract at the time of its task. Task 01A-116 later replaced the `list_global_solar_atlas_available_pv_power_potential_geographies` tool with `list_available_solar_and_weather_data_sources_and_locations`. See `docs/mcp/01A-116-nasa-power-mcp-tool.md` for the current contract.

## Purpose

This implementation provides an initial local stdio MCP server for Team
Aurora's prepared Global Solar Atlas (GSA) pilot PVOUT artifact.

Since the 01A-83 rewiring (2026-09-30) the server serves the processed
records produced by the 01A-77 pipeline **unchanged**. Data-source resolution
order, first match wins:

1. `GSA_RECORDS_PATH` environment variable (an ADR-0002 records JSON; a missing
   override is reported as `data_access_failure`, never silently replaced)
2. `data/processed/gsa_pvout_records.json` (01A-77 output; git-ignored)
3. `tests/fixtures/mcp/gsa_pvout_records_snapshot.json` (hash-pinned copy of
   the 01A-78 validated release, used offline and in CI)
4. `data/processed/pilot_pvout_values.csv` (legacy 01A-64 extract, rebuilt into
   records as the initial server did; fallback only)

Place names are resolved through `docs/limitations/evidence/pilot-places.csv`
because the generic schema carries coordinates, not names. It does not use
stub or synthetic values.

## Current scope

The server currently supports prepared pilot locations only. This is an
intentional initial boundary while Tasks 01A-77, 01A-78, and 01A-79 complete
the production processed artifact, validation evidence, and integration
details.

The implementation must not be described as a global arbitrary-coordinate
query service yet.

## Dependencies

The MCP SDK version is pinned as `mcp==2.2.0` in:

`scripts/ci/mcp-requirements.txt`

The team CI environment uses Python 3.12. Local development verification was
also completed in the project virtual environment.

## Files

- `src/mcp/server.py` — MCP server and registered tools
- `src/mcp/gsa_pilot_data.py` — real pilot-data access and ADR-0002 record
  construction
- `src/schema/output_record.py` — agreed generic output-record validation
- `data/processed/pilot_pvout_values.csv` — prepared pilot GSA data
- `docs/provenance/gsa_manifest.json` — source and dataset metadata

## Available MCP tools

### `list_global_solar_atlas_available_pv_power_potential_geographies`

Accepts the required `geography_type` parameter. Use `location` to return the
prepared point-location names or `area` to return defined regions with an
area-mean record. Other values, missing parameters, and unknown parameters
return an `invalid_parameter` error.

### `get_global_solar_atlas_annual_pv_power_potential_area_mean`

Accepts an optional `area_name` (default `Virginia bounding box`) and returns
the `area_statistic` record unchanged: `statistic`, `aggregation_method`,
`weighting`, `n_expected`, `n_valid`, `n_missing`, cell-count `coverage` and
`completeness`, so a partial aggregate is never presented as complete. Unknown
areas return an `invalid_parameter` error.

### Argument policy

Every tool advertises `additionalProperties: false`. The server validates call
arguments against the advertised schema before running the tool; unknown,
missing or wrongly typed arguments (for example `month=7`, `place=123`) return
`isError: true` with `status: error`, `reason: invalid_parameter`. Unknown
tool names return the same envelope. Unknown arguments are never ignored.

### `get_global_solar_atlas_annual_pv_power_potential_at_location`

Accepts a case-insensitive exact pilot place name and returns the annual
long-term GSA PVOUT record.

Optional `date` and `temporal_resolution` arguments are accepted so unsupported
temporal requests can be rejected explicitly. The only supported temporal
resolution is `long_term`. Supplying a date or another resolution such as
`daily` returns:

- `status: unsupported`
- `value: null`
- `reason: temporal_not_available`

An unknown pilot location returns `status: error` with
`reason: invalid_parameter`. A failure to read the prepared data or provenance
metadata returns `status: error` with `reason: data_access_failure`. These
conditions are therefore distinguishable to MCP clients. Invalid parameters
and data-access failures set MCP `isError: true`; valid-but-unsupported temporal
requests retain `isError: false`.

Successful available records include:

- PVOUT value and unit
- source and dataset version
- source product
- query and source-cell coordinates
- spatial resolution
- temporal interpretation
- data status
- provenance-related metadata

Source NoData is preserved as:

- `status: unavailable`
- `value: null`
- an explicit reason such as `masked_in_bounds`

The implementation never converts unavailable data to zero, a mean, a median,
or an estimated value.

## Run locally

From the repository root:

```bash
source .venv/bin/activate
python -m pip install "mcp==2.2.0"
python -m src.mcp.server

```

## Verification commands

Check registered tools:

```bash
python -c "import asyncio; from src.mcp.server import server; print([tool.name for tool in asyncio.run(server.list_tools())])"
```

Expected tool names:

```text
get_global_solar_atlas_annual_pv_power_potential_at_location
get_global_solar_atlas_annual_pv_power_potential_area_mean
list_global_solar_atlas_available_pv_power_potential_geographies
```

Verify a valid prepared location:

```bash
python -c "import asyncio; from src.mcp.server import server; result=asyncio.run(server.call_tool('get_global_solar_atlas_annual_pv_power_potential_at_location', {'place': 'Fairfax, VA (GMU)'})); print(result.structured_content)"
```

Verify preserved GSA NoData:

```bash
python -c "import asyncio; from src.mcp.server import server; result=asyncio.run(server.call_tool('get_global_solar_atlas_annual_pv_power_potential_at_location', {'place': 'Reykjavik, Iceland'})); print(result.structured_content)"
```

## Verified initial results

For `Fairfax, VA (GMU)`, the MCP tool returned:

- `status: available`
- `value: 4.010000228881836`
- `unit: kWh/kWp/day`
- `source_version: v2.2.68`
- `resolution_arcsec: 30.0`
- `temporal_interpretation: long_term_climatology`

For `Reykjavik, Iceland`, the MCP tool returned:

- `status: unavailable`
- `value: null`
- `reason: masked_in_bounds`

These results came through the registered MCP tool layer.

## Remaining Task 01A-81 work

- Reconcile the data adapter with the accepted outputs of Tasks 01A-77,
  01A-78, and 01A-79.
- Run the repository's full automated test suite and PR CI.
- Obtain independent teammate reproduction using these instructions.
- Record PR, CI, and teammate-verification evidence before marking Task
  01A-81 complete.

## 2026-09-30 update (task 01A-83)

Changed under 01A-83 with the 01A-81 owner's agreement: the server now reads
the 01A-77 processed records directly (see the data-source order above), so
`record_id`, `source_product`, `variable_name` and `period_description` equal
the pipeline records; unknown arguments are rejected; two area tools were added.
Server version 0.2.0. Evidence: `docs/mcp/evidence/gsa-probe-83-2026-09-30.json`
(six stdio calls, all with one JSON text block identical to the structured
content; the extra-parameter case now returns `invalid_parameter`). Tests:
`tests/unit/test_gsa_pilot_data.py`, `tests/unit/test_gsa_server_vs_pipeline.py`
(every served record identical to the snapshot), `tests/mcp/test_gsa_server.py`
(real stdio transport, no skips).
