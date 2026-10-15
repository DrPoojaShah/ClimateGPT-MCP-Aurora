# ADR-0003: Bounded, parameterized MCP tool set for GSA and NASA POWER

- **Status:** Proposed; becomes Accepted when pull request #70 is merged
- **Date:** 2026-10-08
- **YouTrack task:** 01A-114 (subtask of story 01A-112)
- **Deciders:** Team Aurora, through review of pull request #70 (reviewed by Matthew Kope; server-side review by Pranavi Potnuru)

## Context

The MCP server exposes three Global Solar Atlas (GSA) tools today. Sprint 3
adds NASA POWER access (01A-116) and a small analytical capability (01A-146,
01A-128). Without a rule, each addition could become its own tool.

Forces:

- **Partner feedback, 6 October 2026.** Tools sit in one long list with other
  teams' tools. A name must say what the tool does without its metadata, and
  abbreviations such as GSA mean nothing to the model.
- **Sprint 3 plan.** The tool set must stay bounded: no tool per variable,
  location or question, and no merge of GSA and NASA POWER.
- **ClimateGPT evidence (01A-121).** With the three renamed GSA tools,
  ClimateGPT answered 10 of 11 questions correctly. In 4 of 11 its first call
  failed because the place name did not match exactly, and one of those
  (Reykjavik) ended in a wrong explanation. Unsupported requests were handled
  safely when the server returned an explicit status.
- **Approved scope.** NASA POWER exposes seven parameters at the daily level
  from 1 January 2001; hourly data is out of scope (01A-107). Three analytical
  metrics are defined (01A-127, pull request #67, in review): location
  comparison, seasonal variability and historical period comparison.
- **Open requirement gaps (01A-74).** Licence and attribution (R-P5) and a
  limitations list (R-L3) are not returned by any tool. Results must be small
  (R-L2).

Evidence: `docs/mcp/01A-113-gsa-tool-name-review.md`,
`docs/integration/01A-121/README.md`,
`docs/eda/nasa_power/01A-107_bounded_parameter_set.md`,
`docs/analysis/01A-127_analytical_metrics.md` (pull request #67, in review),
`docs/requirements/01A-74-consumer-output-requirements.md`.

## Decision

**The server exposes at most seven tools: four retrieval and discovery tools
and three analysis tools. A variable, a place, a date range or a temporal
level is always a parameter, never a new tool.**

### The tool set

| # | Tool | Parameters | Returns | State |
|---|---|---|---|---|
| 1 | `get_global_solar_atlas_annual_pv_power_potential_at_location` | `place` | One point record (direct value) | Exists |
| 2 | `get_global_solar_atlas_annual_pv_power_potential_area_mean` | `area_name` | One area-statistic record (calculated), with counts and coverage | Exists |
| 3 | `list_available_solar_and_weather_data_sources_and_locations` | `source` (optional) | No data values: sources, places, areas, parameters with units, period, resolution, dataset version, licence, attribution, unsupported request types | Replaces the GSA-only listing tool |
| 4 | `get_nasa_power_daily_solar_and_weather_at_location` | `place`, `parameters`, `start_date`, `end_date` | A series of stored daily values for one place (direct values) | New (01A-116) |
| 5 | `compare_global_solar_atlas_pv_power_potential_between_locations` | `places` (exactly 2) | The two operand records and one comparison record: difference, direction, within-uncertainty flag | New (01A-146) |
| 6 | `summarize_nasa_power_seasonal_cycle_at_location` | `place`, `parameter`, `start_year`, `end_year` | Twelve monthly means calculated from the daily values, highest and lowest month, seasonal range, counts | New (01A-128) |
| 7 | `compare_nasa_power_two_periods_at_location` | `place`, `parameter`, two year ranges | Two period means, their difference, counts | New (01A-128) |

All names are 64 characters or fewer. Each spells out its source and names
the quantity and the operation.

Tools 1 and 4 return direct source values. Tools 2, 5, 6 and 7 return values
calculated by Team Aurora. No tool returns both kinds.

### Why each tool exists

| # | Reason it is its own tool |
|---|---|
| 1 | The only direct GSA value: one raster cell at a point. |
| 2 | A different record kind from tool 1: a calculated statistic that must carry method, weighting, cell counts and coverage. Its input is an area, not a place. |
| 3 | Discovery returns no values, so it cannot mix sources. One tool answers "what can I ask for" for both sources. |
| 4 | A different source, physical quantity and temporal meaning from tools 1 and 2: dated radiation and weather, not long-term PV potential. Inputs include dates, which GSA tools must not accept as valid. It returns only values as stored, so it is the direct NASA POWER tool. |
| 5 | Takes exactly two places and returns a derived comparison with the 5 % comparison rule. Ranking across more than two places is deferred. The model can call tool 1 twice today, but then it does the subtraction itself and no comparison flag is applied. |
| 6 | Summarizes many years into twelve values. Its inputs are years, not a date range, and its result is a calculated summary, not stored values. It is the only route to monthly NASA POWER values: the store is daily, so any monthly value is a calculated mean and carries its method and day counts. |
| 7 | Needs two periods as input and returns a comparison. Neither tool 4 nor tool 6 has that input shape. |

### What was consolidated

| Same logic | Consolidated as |
|---|---|
| Listing GSA places and listing GSA areas | One tool with a parameter (done in 01A-113) |
| Listing GSA geographies, listing NASA POWER places and parameters, describing a source | Tool 3, with an optional `source` parameter |
| Seven NASA POWER parameters | The `parameters` argument of tool 4 and the `parameter` argument of tools 6 and 7 |
| 26 places | The `place` argument of every point tool |
| Comparing two places and ranking several | Tool 5: a ranking is a comparison of each place with the leader |

### Rules for every tool

1. **A new tool needs a different input contract or a different record
   kind.** A new variable, place, period or temporal level is added as a
   parameter value.
2. **Tools that return values are named for one source.** No tool returns GSA
   and NASA POWER values in one result. Only tool 3, which returns no values,
   covers both.
3. **`place` and `area_name` are closed lists in the schema.** The valid names
   are an `enum` generated from the prepared data. This addresses the failed
   first calls found in 01A-121. Both sources use the same 26 place names:
   the GSA roster and the NASA POWER places file
   (`data/processed/pilot_locations.csv`) hold the same list, so one name
   works in every point tool. Reykjavik is in the list for both; GSA returns
   `unavailable` there and NASA POWER returns values.
4. **NASA POWER parameters have descriptive names.** The model selects
   `solar_irradiance_all_sky`, `solar_irradiance_clear_sky`, `cloud_amount`,
   `air_temperature_mean`, `air_temperature_daily_maximum`,
   `air_temperature_daily_minimum` or `precipitation`. The NASA code (for
   example `ALLSKY_SFC_SW_DWN`) is returned in the record's `layer` field.
5. **Dates are `YYYY-MM-DD` and years are whole numbers.** Ranges are
   inclusive.
6. **Results are bounded.** Tool 4 returns at most 31 daily values per
   parameter and at most three parameters per call. A larger request returns
   `error / invalid_parameter` and names the limit. A selected week of solar
   radiation, temperature and precipitation (Q23) is 21 values and fits. The
   20-year and long-term questions (Q19 to Q21) do not fit by design: they go
   to tools 6 and 7, so a long history reaches the model as a summary.
7. **A request the source cannot answer returns a status, not an error.** A
   dated request to a GSA tool, a future date and a date before 1 January 2001
   return `unsupported` with a reason. Tool 4 accepts a `temporal_resolution`
   argument only so that an hourly or monthly request can be answered with
   `unsupported / temporal_not_available`; it returns values for `daily` only,
   and the message for `monthly` names tool 6. A malformed request returns
   `error / invalid_parameter`.
8. **Schemas stay closed.** Unknown arguments are rejected (01A-83).
9. **Single values are ADR-0002 records, unchanged.** A series (tool 4, tool
   6) returns the shared fields once and one short entry per date or month
   with value, status, reason and provisional flag. Every entry of tool 6 is a
   calculated mean and states its method and the days used.
10. **NASA POWER tools read the published store only** (configuration from
    01A-109). They never call the NASA API.
11. **Every tool that returns values returns its limitations and points to
    the source details.** The result of tools 1, 2 and 4 to 7 is an envelope
    with three parts: the record or series (rule 9); a short `limitations`
    list relevant to that answer, for example "long-term average, not a
    specific year" and "potential of a reference 1 kWp system, not a specific
    roof"; and `source_details_tool`, the name of tool 3, which returns the
    licence and attribution. This meets R-L3 and R-P5 of 01A-74. The
    sentences are added by the MCP layer, as ADR-0002 requires, and are not
    stored in the records. Tools 1 and 2 return the bare record today, so this
    is a change to existing responses.

### Options considered

| Option | Why not |
|---|---|
| One generic tool, such as `get_climate_value(source, variable, ...)` | The name says nothing, which is the partner's first objection. Parameters would be conditional on the source, which a closed schema cannot express. It invites treating PV potential and irradiance as the same thing. |
| One tool per variable | Seven NASA POWER tools now and fifteen later, plus one per GSA layer. The model would choose from a long list of near-identical names. |
| One tool per question type | The catalogue has 34 questions; tool count would follow the catalogue, not the data. |
| One `analyze` tool with a `metric` argument | The three metrics need different inputs (places, years, two periods). One schema would make most arguments optional and the model would have to guess which apply. |
| Keep the GSA listing tool and add a NASA POWER listing tool | Two tools with the same logic. It also leaves licence, attribution and limitations with no home. |
| Merge tools 1 and 2 with a `geography_type` argument | The two return different record kinds. Keeping them apart keeps the direct value and the calculated statistic visibly separate, which the partner asked about. |
| Daily and monthly NASA POWER values in one tool, with a `temporal_resolution` argument | The store is daily, so a monthly value is a calculated mean. One tool would then return direct and calculated values, against rule 1. Monthly values are left to tool 6. |

## Consequences

**What becomes easier**

- The tool list stays short as scope grows. A fifteenth NASA POWER parameter
  or a hundredth place adds no tool.
- Tool descriptions (01A-115) have a fixed set of seven to describe.
- Tests can assert the boundary: the exact tool names, the closed lists and
  the result limits.

**What it costs**

- **The listing tool changes again.** It was renamed in 01A-113 and is
  replaced by tool 3. Code, tests and the 01A-121 runner need updating.
- **Closed place lists do not scale to arbitrary coordinates.** If the server
  later accepts any latitude and longitude, rule 3 must be replaced by
  coordinate arguments with a tolerance.
- **A series is a second response shape** next to the single ADR-0002 record.
  It needs its own contract test.
- **Tools 1 and 2 change their response.** Rule 11 wraps the record in an
  envelope. Their tests, the 01A-111 check script and the 01A-121 runner read
  the bare record today and need updating.
- **A dated monthly value has no tool.** A request such as "the mean for
  March 2020" is answered only as part of a seasonal cycle or a period mean.
  No catalogue question needs it.

**Catalogue coverage with this set**

| Questions | Served by | Note |
|---|---|---|
| Q01, Q02, Q28 | Tool 1 | Q28 returns `unavailable` |
| Q04-Q06 | Tool 5 | Tool 1 twice until tool 5 exists |
| Q07, Q09 | Tool 2 | |
| Q18, Q25 | Tool 6 | Q25 is partially supported: crop and soil data are missing |
| Q19-Q21 | Tool 7 | A difference between two periods, not a fitted trend (01A-127) |
| Q23 | Tool 4 | |
| Q24, Q31-Q33 | Tool 5 | The solar part only; not a siting decision |
| Q26, Q27 | Tools 5 and 6, shown side by side | Values from the two sources are never subtracted |
| Q29, Q30 | No tool | The model declines; tool 3 lists unsupported request types |
| Q22 | None | Hourly is out of Sprint 3 scope; returns `unsupported` |
| Q03, Q14-Q17, Q34 | None yet | GSA monthly values are not in the processed records |
| Q08, Q10-Q13 | None | Other statistics, thresholds and maps are not MCP tools in Sprint 3 |

**Follow-up work**

| Item | Where |
|---|---|
| Replace the listing tool with tool 3, including licence, attribution and unsupported request types | 01A-116 or a new task |
| Add the `place` and `area_name` closed lists to tools 1 and 2, then rerun the 01A-121 questions | New task; closes 01A-121 findings 1 and 2 |
| Add the rule 11 envelope (`limitations`, `source_details_tool`) to tools 1 and 2 and update their tests and callers | Same new task |
| Implement tool 4 (daily values only) with the limits in rule 6 and the rule 11 envelope | 01A-116 |
| Implement tool 5 | 01A-146 |
| Implement tools 6 and 7 | 01A-128 |
| Write descriptions for the seven tools | 01A-115 |
| Add a discovery test for the exact tool names and limits | Sprint 3 component tests |

**To revisit**

- **GSA monthly values.** Six catalogue questions need them. When the pipeline
  produces monthly records, they are added as a `month` argument on tool 1,
  not as a new tool.
- **The result limits in rule 6** are design values. They should be checked
  against real ClimateGPT runs once tool 4 exists.
- **Dated monthly values.** If a question needs the mean of one specific
  month, it is added as its own calculated tool or as an argument of tool 6,
  not to tool 4.
- **The reason code for a date outside the stored range.** This record uses
  `unsupported / temporal_not_available`; ADR-0002 may need a more specific
  reason.
- **Names of tools 3 to 7** may be reworded in 01A-115 for clarity. The set
  and the parameters should not change without a new decision record.
- **Hourly data and the other eight NASA POWER parameters** are added as
  parameter values when they come into scope.

## Exit criteria (01A-114)

| Exit criterion | Status | Where |
|---|---|---|
| Same-logic operations consolidated where appropriate | Met | "What was consolidated" |
| Separate tools justified by materially different behavior | Met | "Why each tool exists" |
| One-tool-per-variable/question avoided | Met | Rule 1; "Options considered" |
| Design rationale documented | Met | This record |
| Independent verification completed | Open | Review of this pull request |
