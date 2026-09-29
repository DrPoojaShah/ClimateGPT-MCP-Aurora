# 01A-81 Initial GSA MCP Server

## Purpose

This implementation provides an initial local stdio MCP server for Team
Aurora's prepared Global Solar Atlas (GSA) pilot PVOUT artifact.

The initial server reads committed real-data records from:

`data/processed/pilot_pvout_values.csv`

It does not use stub or synthetic values.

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

### `list_gsa_pilot_places`

Returns the location names available in the prepared pilot artifact.

### `get_gsa_pilot_pvout`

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
get_gsa_pilot_pvout
list_gsa_pilot_places
```

Verify a valid prepared location:

```bash
python -c "import asyncio; from src.mcp.server import server; result=asyncio.run(server.call_tool('get_gsa_pilot_pvout', {'place': 'Fairfax, VA (GMU)'})); print(result.structured_content)"
```

Verify preserved GSA NoData:

```bash
python -c "import asyncio; from src.mcp.server import server; result=asyncio.run(server.call_tool('get_gsa_pilot_pvout', {'place': 'Reykjavik, Iceland'})); print(result.structured_content)"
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
