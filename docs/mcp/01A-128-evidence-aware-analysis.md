# 01A-128: Evidence-aware analytical responses (NASA POWER seasonal cycle and period comparison)

| | |
|---|---|
| User story | 01A-126 - Develop an Evidence-Aware Climate Analysis Capability |
| Task | 01A-128 - Implement Evidence-Aware Analytical Responses |
| Owner | Bhuvan Sri Sai Damarla |
| Inputs | 01A-127 metric definitions (M2, M3) and validation; ADR-0002 output schema with the 01A-145 consistency rule; ADR-0003 bounded tool set; 01A-116 NASA POWER store and reader; 01A-146 comparison pattern |
| Status | implemented 17 October 2026 in branch `01A-128-analytical-responses`; independent verification pending |

## 1. Scope

Two bounded analysis tools on the published NASA POWER daily store, for one place and one parameter at a time:

| Tool | Metric (01A-127) | Question examples |
|---|---|---|
| `get_nasa_power_seasonal_cycle_at_location` | M2 seasonal variability | Q18, Q25 (NASA POWER form) |
| `compare_nasa_power_periods_at_location` | M3 historical period comparison | Q19, Q20, Q21 |

Out of scope here: M1 (done in 01A-146), the GSA monthly form of M2 (monthly layers are not processed), cross-source arithmetic (never), trends and significance tests (not selected in 01A-127).

A place, parameter or year is an input, never a new tool (ADR-0003). Both tools accept only the canonical place names from the store roster and the seven public parameter names of 01A-116.

## 2. Schema addition: `derived_statistic`

01A-145 made `validate_record` reject a `point_value` that carries aggregation fields and requires two operands on a `comparison`. A monthly mean, a seasonal range or a period mean for one place fits neither kind. Proposed, as recorded in 01A-127 section 8 and on the 01A-145 card:

- `RECORD_KINDS` gains `derived_statistic`. Rules: `data_basis = derived`; `geometry_type = point` with `query_lat`/`query_lon`; `statistic`, `aggregation_method`, `weighting`, `n_expected`, `n_valid`, `n_missing`, `coverage`, `completeness` all present; `n_valid + n_missing = n_expected`, `coverage = n_valid / n_expected`; `operands` null (the inputs are the daily records of the stated period, named in `period_description`); `within_uncertainty` null; zero valid inputs cannot be `available`.
- `WEIGHTINGS` gains `day_weighted_calendar` (actual calendar days, leap-aware; this is what reproduces the POWER annual value, 01A-127 section 7).
- `SCHEMA_VERSION` 0.1.0 → 0.2.0 (additive minor change; existing records stay valid, the validator does not compare the version string).
- ADR-0002 gets one row and one rule paragraph; `docs/schema/samples` gets one `derived_statistic` sample; `tests/unit/test_output_record_schema.py` gets positive and negative cases.

The M3 difference uses the existing `comparison` kind with the two period-mean record ids as operands, exactly as 01A-146 does for M1.

## 3. Calculations and representation

Source ADR records remain unchanged. Apart from the new seasonal
`mean_daily_over_period` output, the change is only the representation sent
to the model.

Inputs: daily records for one place and one parameter over whole calendar years, read from the published store (`current.json` pointer, same reader rules as 01A-116; no 31-day cap for the internal analysis reader, which is not exposed as a tool).

Monthly mean for calendar month k of year y: mean of the valid daily values; the month is valid only if at least 90 % of its days are `available` (proposed D2 threshold, recorded once in code). Fill values and unavailable days are never replaced.

M2 seasonal cycle over years Y1..Y2: `M_k` = mean over valid (y, k) of the monthly means; `max_month`, `min_month`, `range = M_max - M_min`; `ratio = M_min / M_max` for non-negative parameters only (irradiance, cloud amount, precipitation), never for temperature. Minimum-data rule: at least 3 valid years for every calendar month and overall coverage at least 0.8; otherwise `insufficient_data` (`too_few_periods` if a month falls short, `below_agreed_threshold` if only the coverage does).

M3 period comparison P1 = [a1, a2], P2 = [b1, b2] (whole years, non-overlapping, P1 before P2): annual mean `A_y` = calendar-day-weighted mean of the 12 monthly means; a year with any invalid month is incomplete and excluded; period mean = mean of complete years; `D = mean_P2 - mean_P1`; relative difference `D / mean_P1` for non-negative parameters only; `sd` = sample standard deviation of all complete years in both periods (pooled; includes the between-period shift, stated in the limitations); `difference_in_sd_units = |D| / sd`. Minimum-data rule: at least 3 complete years in each period, else `insufficient_data / too_few_periods`. Not a trend, not a significance test.

Provisional: if any daily input in the window is provisional, every derived record is `provisional = true`.

## 4. Records returned

Seasonal cycle: 12 `derived_statistic` records (one per calendar month: `statistic = mean`, `temporal_resolution = monthly`, `month = k`, `period_start = Y1-01-01`, `period_end = Y2-12-31`, counts over the days of that month in the window), then one `derived_statistic` range record (`statistic = range`, `value = M_max - M_min`, counts over all days). Envelope: `max_month`, `min_month`, `ratio_min_over_max` (or null with the reason), `years`, `explanation`, `limitations`.

Period comparison: two `derived_statistic` period-mean records (`statistic = mean`, `aggregation_method` names the day-weighted annual mean of monthly means, `weighting = day_weighted_calendar`, `n_expected` = years in the period, `n_valid` = complete years), then one `comparison` record (`statistic = difference`, direction "period 2 minus period 1", operands = the two period-mean ids, `within_uncertainty = null`). Envelope: `relative_difference` (null for temperature), `interannual_sd_all_years`, `difference_in_sd_units`, `annual_means`, `explanation`, `limitations`.

Every response: the derived records first pass `validate_record`; a failure is an `error / data_access_failure` with no partial numbers. Invalid arguments are `error / invalid_parameter`; a window outside the published availability is `unsupported / temporal_not_available`; too little data is `insufficient_data` with counts kept and `value = null`.


### Model-facing compact representation added by 01A-216

The calculations and ADR-0002 records described above remain the analytical
source of truth. From Campaign 2, the MCP boundary uses compact model-facing
representations so repeated record metadata is not serialized into the prompt.

- Seasonal cycle format: `01A-216-v1.1r2`.
- Period comparison format: `01A-216-v1.2r1`.

For both tools, the full validated ADR records may be written to the opt-in
local audit path configured by `TEAM_AURORA_FULL_RESULT_AUDIT`; the audit copy
is not included in the model-facing payload.

The compact formats preserve values, units, source/version, temporal meaning,
counts/completeness, provisional state and limitations. Calculations continue
to use the original unrounded values. Null-only ADR semantics are represented
by shared-null/reconstruction metadata rather than repeated JSON null fields.

## 5. Explanation (R-L3)

Built only from record fields, in this order: source and version; variable and unit; place; time meaning and period; data basis and method (including the weighting); counts and coverage; status or limitation. Example: "NASA POWER (POWER Daily API v2.10.0, dataset nasa-power-...) all-sky surface irradiance in kWh/m2/day at Fairfax, VA (GMU). Period 2 (2020-01-01 to 2024-12-31) minus period 1 (2015-01-01 to 2019-12-31) = 4.169 minus 4.127 = +0.042 kWh/m2/day (+1.0 %), from calendar-day-weighted annual means of monthly means; 10 of 10 years complete. Year-to-year spread over both periods 0.081; the difference is 0.51 of that spread. This is a comparison of two means, not a trend."

## 6. Independently checked example and negative tests

Example: Fairfax, VA (GMU), `solar_irradiance_all_sky`, 2015-2019 vs 2020-2024. The 01A-127 validation computed +0.0418 kWh/m2/day (+1.0 %), interannual SD 0.0814, 0.51 SD units from NASA's monthly endpoint; the server result from the daily store must agree within 0.005 on the means (the 01A-127 tolerance between monthly-endpoint and daily-based means). A second check: Fairfax `air_temperature_mean` must return no relative difference and +0.66 degC.

Negative tests (01A-134/135 list): unknown place; unknown parameter; years outside 2001..latest validated; overlapping or reversed periods; a period of two years (`too_few_periods`); a month removed from the window (`insufficient_data`, no value); temperature ratio and relative difference null; provisional propagation; an unavailable run of days not replaced by zero; the derived records rejected by the validator when a field is removed.

## 7. Evidence and verification

- Unit tests: `tests/unit/test_nasa_power_analysis.py` (26 cases) build a synthetic ten-year daily store with a known monthly pattern and a known year-to-year step, so every expected number is computed independently in the test from that formula: monthly means, calendar-day-weighted annual means, period means, pooled spread, the no-ratio and no-percentage rules for temperature, the three `insufficient_data` paths, provisional propagation, the rejected requests, and the two tools called in process with validator checks on every record.
- Schema tests: `tests/unit/test_output_record_schema.py` adds the `derived_statistic` sample and ten negative cases for the new rule.
- Transport: `scripts/analysis/capture_01A-128_evidence.py` runs both tools through the real stdio transport and writes one JSON file per call to `docs/mcp/evidence/01A-128/`. Run it on the VM against the published store to capture the independently checked example (Fairfax, all-sky irradiance, 2015-2019 vs 2020-2024): the period means must agree with the 01A-127 values (4.1268 and 4.1686 kWh/m2/day, difference +0.0418, spread 0.0814, 0.51 spread units) within 0.005, and the temperature form must show +0.66 degC with no percentage.
- Cost note: each call scans the published daily CSV once (about 1.7 million rows on the VM); acceptable for Sprint 3, to be revisited if the store is indexed.

## 8. Files

- `src/schema/output_record.py`: `derived_statistic`, `day_weighted_calendar`, rules, version 0.2.0
- `src/mcp/nasa_power_analysis.py`: store reader for whole years, monthly means, `seasonal_cycle()`, `period_comparison()`, explanation builders
- `src/mcp/server.py`: the two tools, argument schemas with the fixed place and parameter lists
- `tests/unit/test_output_record_schema.py`, `tests/unit/test_nasa_power_analysis.py`, `tests/mcp/test_gsa_server.py` (the two new tools in the discovery checks)
- `docs/adr/0002-generic-output-schema.md` (amendment), `docs/schema/samples/output_records.*` (one `derived_statistic` sample added, regenerated by `scripts/make_schema_samples.py`), `scripts/analysis/capture_01A-128_evidence.py`, `docs/mcp/evidence/01A-128/` (real stdio run on the VM store, to be captured)
