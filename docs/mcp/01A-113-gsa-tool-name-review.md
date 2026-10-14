# 01A-113: GSA MCP Tool Name Review

> **Historical contract notice:** This document records the GSA-only contract at the time of its task. Task 01A-116 later replaced the `list_global_solar_atlas_available_pv_power_potential_geographies` tool with `list_available_solar_and_weather_data_sources_and_locations`. See `docs/mcp/01A-116-nasa-power-mcp-tool.md` for the current contract.

## Purpose

This review addresses partner feedback that MCP tool names should communicate
their source, capability, and result without relying on unexplained
abbreviations or surrounding context.

## Name Review

| Previous name | Final name or disposition |
|---|---|
| `get_gsa_pilot_pvout` | `get_global_solar_atlas_annual_pv_power_potential_at_location` |
| `get_gsa_area_statistic` | `get_global_solar_atlas_annual_pv_power_potential_area_mean` |
| `list_gsa_pilot_places` | Consolidated into `list_global_solar_atlas_available_pv_power_potential_geographies` with `geography_type="location"` |
| `list_gsa_areas` | Consolidated into `list_global_solar_atlas_available_pv_power_potential_geographies` with `geography_type="area"` |

The earlier names used unexplained abbreviations and vague terms such as
`pilot`, `places`, and `statistic`. The final names spell out Global Solar
Atlas and photovoltaic power potential and identify the result type.

## Design Decision

The two listing tools used the same discovery behavior, so they were
consolidated into one tool with a required `geography_type` parameter.

The retrieval tools remain separate because they return materially different
records. Location retrieval returns a point value. Area retrieval returns an
area mean with aggregation method, weighting, cell counts, coverage, and
completeness.

This decision provides evidence for the dependent parameterized-design task
but does not independently close that task.

## Verification

- Tool discovery returned exactly the three final names.
- The listing schema requires `geography_type`.
- Allowed values are `location` and `area`.
- Both listing modes returned the expected records.
- Missing, invalid, and unknown parameters returned `isError: true` with
  `reason: invalid_parameter`.
- Affected unit and stdio integration suites passed: 60 tests.
- Black, critical Flake8, pre-commit, and diff checks passed.
- The direct-versus-calculated validation caller succeeded with the three
  final tool names, 26 point records, and one area record.
- The stale-name search includes both `scripts/mcp_validation` and
  `scripts/validation`, along with active server code, tests, README, and
  current MCP documentation.
- Previous names do not remain in those active files.
- Historical evidence was left unchanged because it records earlier runs.

The complete local suite has a separate environment limitation: the Python
3.14 virtual environment lacks the pinned `pyarrow==21.0.0` wheel used by one
unrelated Parquet test. Exact-commit CI uses the reviewed Python 3.12 bundle
and is the authoritative full-suite check.

## Exit-Criteria Status

| Exit criterion | Status |
|---|---|
| All existing names reviewed | Satisfied |
| Unclear abbreviations and vague names identified | Satisfied |
| Final names are self-descriptive | Satisfied |
| Affected code, tests, and documentation updated | Satisfied |
| Independent verification completed | Pending teammate review of the exact PR commit and CI result |
