# 01A-117: Validate Source-Appropriate GSA and NASA POWER Access

Validation performed by Santhoshini Batchu on 16 October 2026.

Implementation validated at commit:

`0d9641c7f7027d7561574d08cea033dcf77bbdbe`

## 1. Purpose

This task validates that Global Solar Atlas (GSA) and NASA POWER are exposed
through MCP in a source-appropriate way.

The validation checks source selection, scientific meaning, units, temporal
interpretation, canonical geography, missing-data behavior, unsupported
requests, invalid parameters, insufficient-data handling, and regression
behavior.

## 2. Validation environment

Validation used the real MCP stdio server:

`python -m src.mcp.server`

NASA POWER was read from the published Team Aurora VM store:

`/srv/team-aurora/data/nasa_power_sprint3`

The documented local project path:

`data/processed/nasa_power_sprint3`

was linked to the shared store for runtime validation. The symlink and shared
data are not committed to the repository.

The validated NASA POWER store contained the approved 26 canonical locations,
seven daily parameters, and data beginning on 2001-01-01.

## 3. Scientific separation

| Property | Global Solar Atlas | NASA POWER |
|---|---|---|
| Primary validated quantity | PVOUT | Solar/weather daily variables |
| PV/solar meaning | Photovoltaic power potential | Solar irradiance and meteorological observations/estimates |
| Example unit | `kWh/kWp/day` | `kWh/m2/day` for irradiance |
| Temporal meaning | Long-term climatology | Dated historical daily values |
| Appropriate use | Long-term PV potential | Historical/time-varying solar and weather analysis |

GSA PVOUT and NASA POWER irradiance are different physical quantities and are
not numerically interchangeable.

The MCP NASA response explicitly states that NASA POWER irradiance is not
Global Solar Atlas photovoltaic power potential.

## 4. Source discovery and metadata

The combined source-discovery tool exposes GSA and NASA POWER separately.

GSA metadata identifies:

- source `global_solar_atlas`;
- source code `PVOUT`;
- unit `kWh/kWp/day`;
- long-term temporal resolution;
- long-term PV potential scope; and
- unsupported dated, daily, hourly, forecast, and current-generation requests.

NASA POWER metadata identifies:

- source `nasa_power`;
- the approved seven parameters;
- source-specific units;
- daily temporal resolution;
- availability from 2001-01-01;
- parameter-specific latest validated dates; and
- unsupported hourly, forecast, future-date, arbitrary-coordinate, and
  out-of-bound request types.

## 5. MCP validation results

Sixteen source-access and boundary cases were executed through the MCP stdio
server.

| Case | Expected | Actual | Result |
|---|---|---|---|
| GSA Fairfax | Available long-term PVOUT | `available` | Pass |
| GSA Reykjavik canonical | NoData remains unavailable | `unavailable`, `value: null`, `masked_in_bounds` | Pass |
| GSA shortened Reykjavik | Reject non-canonical name | `invalid_parameter` | Pass |
| GSA unknown place | Reject unsupported geography | `invalid_parameter` | Pass |
| GSA ambiguous Arlington | Reject ambiguous non-canonical geography | `error`, `invalid_parameter`; no silent resolution | Pass |
| GSA dated request | Explicit temporal limitation | `unsupported`, `temporal_not_available` | Pass |
| NASA Fairfax irradiance | Daily NASA irradiance | Available, `kWh/m2/day` | Pass |
| NASA Fairfax temperature | Daily temperature | Available, `degC` | Pass |
| NASA Reykjavik canonical | Canonical geography accepted | Available | Pass |
| NASA shortened Reykjavik | Reject non-canonical name | `invalid_parameter` | Pass |
| NASA unknown place | Reject unsupported geography | `invalid_parameter` | Pass |
| NASA ambiguous Arlington | Reject ambiguous non-canonical geography | `error`, `invalid_parameter`; no silent resolution | Pass |
| NASA invalid parameter | Reject unsupported variable | `invalid_parameter` | Pass |
| NASA hourly request | Explicit temporal limitation | `unsupported`, `temporal_not_available` | Pass |
| NASA date before 2001 | Explicit temporal limitation | `unsupported`, `temporal_not_available` | Pass |
| Source discovery | Sources remain distinct | Separate GSA/NASA metadata returned | Pass |

Detailed MCP evidence is retained in:

`docs/mcp/evidence/01A-117/mcp-source-access-validation.json`

## 6. Canonical geography validation

The validation is consistent with 01A-147.

Canonical values such as:

`Reykjavik, Iceland`

are accepted.

Shortened, misspelled, unknown, or ambiguous names are not silently substituted.
For example:

`Reykjavik`

is rejected with `invalid_parameter`.

The ambiguous shortened name:

`Arlington`

is also rejected with `error` / `invalid_parameter` by both the GSA and NASA
POWER tools. Neither source silently resolves it to the canonical
`Arlington, VA` location or to any other geography.

Geographical aliases and shortened names are deliberately unsupported unless
they exactly match the canonical 01A-147 geography vocabulary. This unresolved
matching behavior is intentional for Sprint 3 and prevents fuzzy or ambiguous
location substitution.

This preserves authoritative geography and avoids ambiguous fuzzy matching.

## 7. Missing and unavailable data

GSA NoData is not converted to zero.

The canonical Reykjavik GSA request returns:

- `status: unavailable`;
- `value: null`; and
- `reason: masked_in_bounds`.

NASA POWER missing source values are also preserved as unavailable records.
Permanent tests verify that `source_fill_value` remains:

- `status: unavailable`;
- `value: null`; and
- an explicit reason.

A valid numeric zero therefore remains distinct from missing data.

## 8. Insufficient-data and failure handling

Permanent NASA POWER tests verify insufficient-data behavior.

`test_missing_requested_rows_are_data_failure` requests a date range that the
test store cannot fully satisfy and verifies that an incomplete result raises
`NasaPowerDataError`.

The data-access layer separately distinguishes:

- no matching requested records; and
- an incomplete set of requested records.

At the MCP boundary, data-access failures are mapped to a safe
`data_access_failure` response without exposing private filesystem paths.

Invalid user parameters remain distinguishable from data-access failures.

## 9. Temporal behavior

GSA is exposed as long-term climatology only.

A dated GSA PVOUT request does not return the long-term value as though it were
historical data. It returns:

- `status: unsupported`; and
- `reason: temporal_not_available`.

NASA POWER provides bounded historical daily values.

Hourly and monthly direct retrieval requests are explicitly unsupported by the
Sprint 3 NASA POWER retrieval tool.

Requests before the supported NASA POWER period are also returned as
`temporal_not_available`.

## 10. Regression validation

The focused source-access regression suite covered:

- NASA POWER data access;
- GSA pilot access;
- MCP stdio behavior; and
- negative/error paths.

Result:

`149 passed`

Retained output:

`docs/mcp/evidence/01A-117/regression-tests.txt`

## 11. Exit-criteria status

| Exit criterion | Status |
|---|---|
| GSA access verified | Satisfied |
| NASA POWER access verified | Satisfied |
| PVOUT is not represented as equivalent to irradiance | Satisfied |
| Descriptions and metadata support appropriate source selection | Satisfied |
| GSA PVOUT and NASA irradiance retain original units and meanings | Satisfied |
| GSA long-term climatology is not presented as year-specific historical data | Satisfied |
| Unsupported temporal requests return explicit status/reason | Satisfied |
| GSA NoData remains unavailable rather than zero | Satisfied |
| Canonical geography and parameter behavior validated for both sources | Satisfied |
| Passing and failing examples retained with source metadata | Satisfied |
| Valid, non-canonical, ambiguous/unsupported geography behavior tested | Satisfied |
| Geography behavior consistent with 01A-147 | Satisfied |
| Invalid parameters, unsupported variables, unavailable observations, and insufficient-data scenarios tested | Satisfied |
| Expected versus actual failure responses and regression results documented | Satisfied |
| Independent verification completed | Pending reviewer |

## 12. Evidence

Primary evidence:

- `docs/mcp/evidence/01A-117/mcp-source-access-validation.json`
- `docs/mcp/evidence/01A-117/regression-tests.txt`

Validation generator:

- `scripts/validation/validate_01A_117_source_access.py`

Independent verification remains pending and must be completed by another
reviewer before the task is closed.

## 13. Manual MCP Inspector verification

The Team Aurora MCP server was also connected and exercised manually through
MCP Inspector over stdio.

Manual evidence confirmed:

- successful MCP connection and discovery of five tools;
- GSA source discovery and Fairfax PVOUT access;
- GSA Reykjavik NoData behavior;
- NASA POWER Fairfax irradiance access;
- explicit rejection of unsupported hourly retrieval; and
- canonical geography behavior using `Reykjavik, Iceland`.

Presentation screenshots are retained in the Team Aurora Teams/SharePoint
`MCP Screenshots` folder under the 01A-117 evidence work.
