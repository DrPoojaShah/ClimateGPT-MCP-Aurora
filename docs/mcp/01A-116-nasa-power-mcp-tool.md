# 01A-116: NASA POWER MCP Data Access

| | |
|---|---|
| User story | 01A-108 - Operationalize NASA POWER for Sprint 3 MCP Access |
| Task | 01A-116 - Implement NASA POWER MCP Data Access |
| Owner | Pranavi Potnuru |
| Depends on | 01A-110 NASA POWER data; 01A-147 canonical geography matching |
| Design | ADR-0003 bounded, parameterized MCP tool set |
| Status | Implementation and owner verification complete; independent review pending |

## 1. Purpose

This task exposes the published Sprint 3 NASA POWER store through one bounded,
parameterized MCP retrieval tool. It also replaces the source-specific GSA
listing tool with one metadata-only discovery tool for Global Solar Atlas and
NASA POWER.

The implementation does not call the NASA API at query time. It reads the
published Team Aurora store produced and validated by 01A-110.

## 2. Implemented Tools

### `get_nasa_power_daily_solar_and_weather_at_location`

Returns stored daily NASA POWER values for one canonical prepared location.

Parameters:

| Parameter | Requirement |
|---|---|
| `place` | Required canonical location from the advertised 26-place enum |
| `parameters` | Required list containing one to three approved public parameter names |
| `start_date` | Required inclusive date in `YYYY-MM-DD` format |
| `end_date` | Required inclusive date in `YYYY-MM-DD` format |
| `temporal_resolution` | Optional; `daily` is supported, while `hourly` and `monthly` return an explicit unsupported result |

Each call is limited to 31 inclusive days and no more than three parameters.
Unknown arguments are rejected because the schema advertises
`additionalProperties: false`.

### `list_available_solar_and_weather_data_sources_and_locations`

Returns metadata only and accepts an optional `source` filter:

- `global_solar_atlas`
- `nasa_power`

For each selected source, it reports the provider, dataset version, canonical
locations, areas, parameters, units, temporal availability, spatial resolution,
licence, attribution, and unsupported request types. It does not return or
combine data values.

This replaces
`list_global_solar_atlas_available_pv_power_potential_geographies`. Active
source code, tests, and validation callers were migrated. Historical evidence
files were preserved unchanged because they document the tool name observed
during earlier runs.

## 3. Approved NASA POWER Parameters

| Public MCP parameter | NASA POWER code | Unit |
|---|---|---|
| `solar_irradiance_all_sky` | `ALLSKY_SFC_SW_DWN` | `kWh/m2/day` |
| `solar_irradiance_clear_sky` | `CLRSKY_SFC_SW_DWN` | `kWh/m2/day` |
| `cloud_amount` | `CLOUD_AMT` | `%` |
| `air_temperature_mean` | `T2M` | `degC` |
| `air_temperature_daily_maximum` | `T2M_MAX` | `degC` |
| `air_temperature_daily_minimum` | `T2M_MIN` | `degC` |
| `precipitation` | `PRECTOTCORR` | `mm/day` |

The public names are descriptive for model selection. The returned record keeps
the original NASA POWER code in its `layer` field.

## 4. Data and Availability

The implementation was verified against the shared read-only VM store:

`/srv/team-aurora/data/nasa_power_sprint3`

The local project path
`data/processed/nasa_power_sprint3` points to that shared store on the Team
Aurora VM. The data directory and symlink are not committed.

Verified dataset version:

`nasa-power-daily-20261009-r20261013T191705041242Z`

The store contains:

- 1,711,216 daily records;
- 1,709,744 available values;
- 26 canonical locations;
- seven approved parameters; and
- data beginning on 2001-01-01.

The latest available date is parameter-specific. A multi-parameter request may
end no later than the earliest latest-validated date among its requested
parameters. This prevents a partially unpublished period from being presented
as complete.

## 5. Returned Scientific Meaning

Each daily record follows the shared ADR-0002 output schema and preserves:

- source and dataset version;
- original NASA POWER parameter code;
- query coordinates;
- value, unit, status, and reason;
- local solar time;
- date;
- provisional status;
- retrieval time; and
- `data_basis: grid_cell`.

NASA POWER values are direct stored grid-cell estimates. Their aggregation
fields remain null.

The MCP response places the data result under `series` and adds:

- a short `limitations` list; and
- `source_details_tool`, pointing to the combined discovery tool.

NASA POWER irradiance is not GSA photovoltaic power potential. The two sources
remain separate and their numeric values are not blended or treated as
interchangeable.

## 6. Missing Data and Error Behavior

- Source missing values remain `status: unavailable`, `value: null`, with a
  reason.
- Valid numeric zero remains a valid value.
- Missing values are not replaced with zero, an average, another location, or
  GSA data.
- Malformed dates, reversed ranges, unknown locations, unsupported parameters,
  duplicate parameters, more than three parameters, and ranges longer than 31
  days return `error / invalid_parameter`.
- Dates before 2001 or after the applicable published boundary return
  `unsupported / temporal_not_available`.
- Hourly and monthly requests return
  `unsupported / temporal_not_available`.
- Missing or malformed published data returns a sanitized
  `error / data_access_failure` without exposing internal paths.

## 7. Performance Decision

Initial tool discovery scanned the approximately 269 MB NASA POWER CSV and took
6.68 seconds. Normal discovery now reads the small canonical
`data/processed/pilot_locations.csv` roster, reducing measured discovery time
to 0.94 seconds.

An explicitly supplied store is still scanned by the data-access module. This
supports isolated tests and independently published stores without weakening
the production schema contract.

## 8. Verification

### Automated tests

The affected test group passed:

- 99 affected tests passed, covering NASA POWER data access, MCP boundaries,
  GSA regression behavior, stdio MCP behavior, and the existing ClimateGPT
  runner.
- The NASA POWER-specific file contains 23 passing tests.
- The full MCP and unit suite produced 611 passed, two skipped, and one
  environment-only failure: the Python 3.14 VM lacks the repository-pinned
  `pyarrow==21.0.0` package required by
  `test_parquet_has_typed_nulls_and_same_records`. This failure is unrelated
  to Task 01A-116.
- Black formatting passed.
- Critical Flake8 checks `E9,F63,F7,F82` passed.
- `git diff --check` passed.

Permanent tests cover:

- the exact seven approved parameters;
- canonical location discovery;
- direct records and preserved unavailable values;
- output-schema validation;
- empty, duplicate, unsupported, and excessive parameter lists;
- malformed and reversed dates;
- the 31-day inclusive limit;
- dates outside the published period;
- parameter-specific latest dates;
- unknown locations;
- closed MCP schemas and enums;
- valid request forwarding;
- explicit hourly and monthly unsupported responses; and
- safe mapping of request, temporal, and data-access failures.

### Full stored-data validation

The existing direct-versus-calculated validation was rerun after migrating its
discovery caller.

Result: `PASS`, with no findings.

It checked:

- 26 GSA point responses;
- one GSA area response; and
- all 1,711,216 NASA POWER records.

The retained result is:

`docs/mcp/01A-116-evidence/direct-vs-calculated-validation.json`

### MCP smoke evidence

The retained MCP trace contains:

- the exact four registered tool names;
- the NASA POWER input schema;
- NASA POWER source metadata;
- a valid one-day, three-parameter response;
- an explicit unsupported hourly response; and
- rejection of a four-parameter request.

The retained trace is:

`docs/mcp/01A-116-evidence/mcp-smoke.json`

Both retained evidence files were checked for credential-like fields; no
matches were found.

## 9. Scope Boundaries

Implemented in this task:

- direct daily NASA POWER access from the published store;
- one to three parameters per request;
- up to 31 inclusive days;
- the approved 26 canonical locations;
- parameter-specific availability boundaries;
- combined source discovery;
- source-specific provenance, units, attribution, licence, and limitations.

Not implemented in this task:

- hourly values;
- calculated monthly or seasonal summaries;
- long-period comparisons;
- location-comparison analysis;
- forecasts or future dates;
- arbitrary-coordinate queries;
- live NASA API retrieval; or
- end-to-end ClimateGPT natural-language evaluation of the new NASA tool.

The calculated summary and comparison capabilities remain separate follow-up
tools under ADR-0003.

## 10. Exit-Criteria Status

| Exit criterion | Status | Evidence |
|---|---|---|
| Bounded NASA POWER MCP retrieval tool implemented | Satisfied | Server tool and closed schema |
| Approved seven-parameter set exposed | Satisfied | Schema enum and parameter tests |
| Canonical prepared locations exposed | Satisfied | 26-place schema enum |
| Date range and result size bounded | Satisfied | 31-day and three-parameter limits |
| Published store used without query-time API calls | Satisfied | `src/mcp/nasa_power_data.py` |
| Source meaning, units, provenance, and provisional status preserved | Satisfied | Output records and smoke evidence |
| Missing values remain distinct from valid zero | Satisfied | Data tests and full-store validation |
| Unsupported and invalid requests distinguished | Satisfied | MCP boundary tests |
| GSA and NASA POWER remain scientifically separate | Satisfied | Source-specific tools and limitations |
| Existing callers migrated to combined discovery | Satisfied | Active-code search and regression tests |
| Owner verification complete | Satisfied | 99 tests and full-store PASS |
| Independent verification complete | Pending | Teammate review of the pull request |
