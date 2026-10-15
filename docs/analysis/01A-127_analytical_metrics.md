# Selected analytical metrics for the evidence-aware analysis capability

Task [01A-127](https://daencapstone.myjetbrains.com/youtrack/issue/01A-127) - Define and Validate Selected Analytical Metrics (subtask of story 01A-126, Develop an Evidence-Aware Climate Analysis Capability). Owner: Bhuvan Sri Sai Damarla. Verifier: Santhoshini Batchu. Version 1.1, 14 October 2026 (review fixes: relative change restricted to non-negative parameters, point-record guard enforced in the comparison function, 5 % threshold and M2 rounding wording qualified, pooled-SD note).

Feeds 01A-146 (location comparison as the first evidence-aware analysis), 01A-128 (implement evidence-aware analytical responses) and 01A-129 (retrieval-to-analysis-to-decision-boundary demonstration). Depends on ADR 0002 (output record schema), the 01A-124 warehouse use case (monthly-spread definition), the 01A-106/107 NASA POWER scope and the 01A-111 direct-versus-calculated check.

## 1. Purpose and scope

Story 01A-126 adds one bounded capability beyond retrieval: a small set of scientifically defensible calculations whose results carry their own evidence (source, variable, unit, temporal meaning, data basis, method, valid and missing counts, limitation or status). This document selects the calculations, defines each one precisely enough to implement and test, and validates each definition on real project data.

Three metrics are selected. Two use NASA POWER history and one uses Global Solar Atlas (GSA) climatology. Each is a transparent arithmetic operation on records that already exist in the ADR 0002 schema; none fits a model, estimates a trend or blends sources.

| ID | Metric | Source | Temporal meaning | First use |
|---|---|---|---|---|
| M1 | Location comparison and ranking | GSA PVOUT (annual long-term) | `long_term_climatology` | 01A-146, Sprint 3 |
| M2 | Seasonal variability | NASA POWER monthly (dated period); GSA monthly climatology as the same formula on 12 climatology values | `historical_dated` (NASA POWER); `monthly_climatology` (GSA) | 01A-128, Sprint 3 or 4 |
| M3 | Historical period comparison | NASA POWER monthly (dated periods) | `historical_dated` | 01A-128, Sprint 3 or 4 |

### Candidates considered and not selected

| Candidate | Why not now |
|---|---|
| Linear trend (slope per decade) with a significance test | A statistical claim about change, not an arithmetic summary; needs a stated method for autocorrelation and a review of what "significant" means to a user. M3 reports the difference between two period means together with the year-to-year spread instead, which is honest and easy to verify. Reconsider after Sprint 4. |
| Composite "best location" score (strength plus consistency) | 01A-124 rules out a single blended score without an independently reviewed weighting. M1 and M2 are reported side by side; a trade-off is stated, not resolved. |
| Cross-source difference (GSA PVOUT minus NASA POWER irradiance) | Different physical quantities, units, resolutions and periods (R-A6, R-G11, 01A-124 section 5). Pattern-level comparison for Q26 and Q27 uses M2 on each source separately, with the two results shown side by side. |
| Hourly metrics (daily profile, peak hour) | Hourly tools are out of the Sprint 3 bounded scope (01A-107); revisit when an hourly tool exists. |

## 2. Common rules for all three metrics

1. **Same source, same layer, same version.** Operands must share `source_id`, `layer`, `dataset_version`, `unit` and `temporal_interpretation`. Anything else is an `error` with `reason = invalid_parameter`. GSA values are never compared with NASA POWER values (R-A6).
2. **An unavailable input gives no number.** If any required input record is not `available`, the result is `unavailable` and carries the input's `reason` (for example `masked_in_bounds` for Reykjavik in GSA). A missing value is never replaced by zero, a mean or another source.
3. **Insufficient evidence is explicit.** Each metric states a minimum-data rule. Below it, the result is `insufficient_data` with `reason = too_few_periods` or `below_agreed_threshold`, with the counts kept. The thresholds below are proposed values for ADR 0002 follow-up D2; they are easy to change and are recorded in one place in the validation script.
4. **Counts and coverage travel with the result.** `n_expected`, `n_valid`, `n_missing` and `coverage` are populated for every derived value, and `completeness` is `partial` when coverage is below 1.
5. **Recent values stay provisional.** A NASA POWER result that uses any month flagged `provisional` is itself flagged `provisional`.
6. **The result record says how it was made.** `data_basis = derived`, `statistic`, `aggregation_method`, `weighting` and, for comparisons, `operands` and direction are filled, so the answer can be re-derived from the operands.
7. **Attribution and units are inherited** from the operand records (GSA attribution sentence; ADR 0002 canonical units `kWh/kWp/day`, `kWh/m2/day`, `degC`).

## 3. M1: Location comparison and ranking (GSA)

**Question answered.** Which of two or more locations has the higher long-term PV power potential, by how much, and is the difference meaningful?

**Inputs.** Two or more `point_value` records of the same GSA layer (Sprint 3: `PVOUT`, unit `kWh/kWp/day`), from the same `dataset_version`, each with `status = available`.

**Formula (pairwise, A minus B).**

- difference: `D = V_A - V_B` (unit of the layer);
- relative difference: `R = (V_A - V_B) / V_B` (dimensionless, reported as a percentage of B);
- `within_uncertainty = |V_A - V_B| / V_B < 0.05` (the project's GSA comparison threshold, ADR 0002 R-G10 and limitation L5, adopted from the provider's stated typical model accuracy of about ±4 %; see the limitations below for what the flag does and does not mean).

**Formula (ranking of N locations).** Sort the available values in descending order; for each location report rank, value, `difference_from_leader = V_i - V_1` and `within_uncertainty_of_leader = |V_i - V_1| / V_1 < 0.05`. Unavailable locations are listed separately with their reason and counted in `n_missing`; they are never ranked.

**Output record.** One `comparison` record per pair: `record_kind = comparison`, `data_basis = derived`, `statistic = difference`, `operands = [A, B]`, `value = D`, `within_uncertainty`, inherited `unit`, `temporal_interpretation = long_term_climatology`, `period_description` of the operands. Both operand records are returned with it (01A-146 exit criterion). A ranking is a list of such comparisons against the leader plus the ordered operand records.

**Temporal interpretation.** Long-term climatology (GSA regional averaging windows 1994-2025 to 2019-2025, provider release 2026). The result is not dated and must not be described as a current condition or a forecast.

**Assumptions and limitations.**

- The 5 % threshold is a project comparison rule, not a validated uncertainty assessment. It was adopted in ADR 0002 from the provider's published typical model accuracy; no site-specific uncertainty has been estimated for the pilot places, and the provider's figure does not cover the difference between two cells. `within_uncertainty = true` therefore means "the difference is smaller than the agreed threshold", and the explanation must say so; it must not be presented as proof that the two values are scientifically indistinguishable. The validation below shows that all eleven Virginia and DC pilot points are within 5 % of the leader, so a ranking inside Virginia must state that the differences are below the comparison threshold and that the order should not be relied on, rather than claiming the data proves the places are equal.
- The rule is defined for GSA only. A NASA POWER location comparison is not offered in Sprint 3: the 1-degree solar grid places Arlington, Fairfax and Washington in one cell and Charlottesville and Harrisonburg in another (01A-100), so nearby places would compare as identical for a reason the user would not expect. If offered later it needs its own rule and a `same_grid_cell` note.
- Only point records are compared. A point value and an area mean are different kinds of evidence (`cell_at_point` versus `area_statistic`) and are rejected with `invalid_parameter`.
- A tie in value gives consecutive ranks in input order; the `within_uncertainty_of_leader` flag, not the rank, is the honest signal.

**Linked questions.** Q04, Q05, Q06 (two-point comparisons); Q24, Q31, Q32, Q33 (the solar-strength component of screening and site questions; the result is solar-resource screening, not a site decision); Q28 (unavailable operand); Q26 (pattern-level only, each source ranked separately).

## 4. M2: Seasonal variability

**Question answered.** When in the year is a parameter highest and lowest at a place, and how large is the swing?

**Inputs (NASA POWER form).** Monthly values `m(y, k)` of one parameter for years `y = Y1..Y2` and calendar months `k = 1..12`, from the POWER Monthly and Annual API (monthly mean of daily values) or aggregated from the stored daily records. The API's annual value (key `YYYY13`) is excluded, as ADR 0002 requires. Sprint 3 parameters: `ALLSKY_SFC_SW_DWN` (`kWh/m2/day`), `T2M`, `T2M_MAX`, `T2M_MIN` (`degC`), `PRECTOTCORR` (`mm/day`), `CLRSKY_SFC_SW_DWN`, `CLOUD_AMT` (`%`).

**Inputs (GSA form).** The twelve `monthly_climatology` records `PVOUT_01..PVOUT_12` for one location (`kWh/kWp/day`). This is the monthly-spread measure already defined in 01A-124 section 3.

**Formula.**

- monthly climatological mean for each calendar month: `M_k = mean over y of m(y, k)` using valid values only (GSA form: `M_k` is the climatology value itself);
- `max_month = argmax_k M_k`, `max_value = M_max`; `min_month = argmin_k M_k`, `min_value = M_min`;
- seasonal range: `S = M_max - M_min` (unit of the parameter; the 01A-124 "monthly spread" for GSA);
- seasonal ratio: `Q = M_min / M_max` (dimensionless, 0 to 1), reported only for non-negative parameters (irradiance, precipitation, cloud amount), not for temperature;
- the twelve `M_k` are returned with the result so the user can see the cycle.

**Output record.** One derived record per place and parameter with `data_basis = derived`, `statistic = range` (and `ratio`), `aggregation_method = "monthly climatological mean over the period; range = max minus min of the 12 means"`, `weighting = unweighted`, `temporal_resolution = monthly`, `period_start = Y1-01-01`, `period_end = Y2-12-31`, counts `n_expected = 12 x years`, `n_valid`, `n_missing`, `coverage`. GSA form: `temporal_interpretation = monthly_climatology`, no dates, `n_expected = 12`.

**Temporal interpretation.** NASA POWER form: `historical_dated`; the result describes the stated years, which must always be printed with it (Fairfax 2015-2024 is not Fairfax in general). GSA form: `monthly_climatology`; typical values, not observations of any year.

**Minimum-data rule (proposed for D2).** Every calendar month must have at least 3 valid years and overall `coverage` must be at least 0.8; otherwise `insufficient_data` (`too_few_periods` if a month falls short, `below_agreed_threshold` if only the coverage does).

**Assumptions and limitations.**

- A monthly mean from the POWER monthly endpoint and a monthly mean computed from the stored daily records agree closely in the validation sample (within 0.002 kWh/m2/day and 0.014 degC for all 16 place-parameter cases below). The residual is consistent with rounding of the published monthly values, but the sample does not establish that rounding is the only cause; either input is acceptable, the method field says which was used, and a larger difference must be reported, not assumed away.
- The range and ratio describe the mean annual cycle, not any single year; a user asking about one year needs the dated monthly records.
- For places near the equator the cycle is weak and the extreme months are less stable from decade to decade (Nairobi: ratio 0.69); the ratio is the better summary there.
- Cloud amount and clear-sky irradiance arrive about three months late (01A-107); a period that includes the latest months may fall below the minimum-data rule for those parameters and must then be reported as `insufficient_data`, not estimated.
- Comparing GSA PVOUT seasonality with NASA POWER irradiance seasonality (Q27) is allowed at pattern level only: same extreme months, similar ratio. Values are never subtracted across sources.

**Linked questions.** Q03, Q14, Q16, Q17, Q34 (GSA form); Q18, Q25 (NASA POWER form, with temperature and precipitation); Q15, Q24, Q32, Q33 (seasonal-consistency component of screening questions); Q27 (pattern comparison of the two forms).

## 5. M3: Historical period comparison

**Question answered.** How does a recent period compare with an earlier or longer reference period at a place, and is the difference large relative to year-to-year variation?

**Inputs.** Monthly values of one NASA POWER parameter for two non-overlapping periods `P1 = [a1, a2]` and `P2 = [b1, b2]` (whole calendar years). Sprint 3 parameters as for M2.

**Formula.**

- annual mean for each year: `A_y = sum_k days(y, k) * m(y, k) / sum_k days(y, k)` using the actual calendar days of each month (leap-aware). A year with any missing month is not complete and is excluded (counted in `n_missing`);
- period means: `mean_P1 = mean of complete A_y in P1`, `mean_P2` likewise;
- difference, period 2 minus period 1: `D = mean_P2 - mean_P1` (unit of the parameter); relative difference `R = D / mean_P1` (non-negative parameters only: irradiance and precipitation; not reported for temperature in degC, whose zero is arbitrary, so a percentage change has no meaning);
- year-to-year spread over all complete years in both periods (pooled): `sd = sample standard deviation of A_y`; coefficient of variation `cv = sd / mean` (non-negative parameters only);
- `difference_in_sd_units = |D| / sd`, a plain scale for "large relative to year-to-year variation"; it is not a significance test and is not described as one.

**Output record.** One derived record with `data_basis = derived`, `statistic = difference`, direction "period 2 minus period 1", `aggregation_method` as above, `weighting = day_weighted_calendar` (see section 8), both period means, `sd`, `cv`, `difference_in_sd_units`, the list of annual means used, `n_expected = years in P1 + years in P2`, `n_valid = complete years`, `coverage`.

**Temporal interpretation.** `historical_dated`; both periods are printed with the result. For Q21 the reference period is the longer earlier window and the recent period is the last complete years; a period that includes provisional months is flagged `provisional`.

**Minimum-data rule (proposed for D2).** At least 3 complete years in each period; otherwise `insufficient_data / too_few_periods`.

**Assumptions and limitations.**

- This is a comparison of two means. It is not a trend, not a projection and not an attribution; wording such as "has become sunnier" is only justified when `difference_in_sd_units` is well above 1 and even then describes the stated years only.
- `sd` pools the complete years of both periods, so it includes variation within each period and the shift between them; a real shift between the periods is therefore part of the reported spread, and `difference_in_sd_units` must be read with that in mind. Using the period-1 standard deviation as the reference scale is a possible alternative and would change the ratio in either direction, depending on period-1 variability; the pooled form is kept because it is the one reproduced in the Sprint 2 table, and the explanation must name it as "year-to-year spread over both periods".
- Five-year periods (the Sprint 3 default, 2015-2019 versus 2020-2024) are short; the validation below shows that irradiance differences between the two halves of 2015-2024 are 0.1-1.0 standard deviations at all eight places, that is, within year-to-year noise.
- NASA POWER solar values before 2001 and all values are model-based estimates on a 1-degree grid, not station observations; the result inherits that limitation.
- The POWER monthly endpoint's own annual value matches the calendar-day-weighted mean to within 0.005 (validation below), so either may be used, but the ADR 0002 rule that the `YYYY13` value is never stored as a month still applies.

**Linked questions.** Q19, Q20 (change over the available period, expressed as period means); Q21 (recent versus longer-term pattern); Q26 (the "consistently strong" part, through `cv`); Q25 (historical patterns for planning, with temperature and precipitation).

## 6. Evidence chain of a result

Every M1-M3 response returns, in this order: the operand records (unchanged), the derived record, and a plain-language explanation built from the record fields by the MCP layer (R-L3). The explanation names the source and version, the variable and unit, the temporal meaning and period, the data basis and method, the counts and coverage, and the status or limitation. For an `insufficient_data` or `unavailable` result the explanation states the reason and what would be needed, and gives no number.

## 7. Validation on real data

All three metrics were computed with `scripts/analysis/validate_01A-127_metrics.py` (standard library only) and checked against independent calculations. Full results: `docs/analysis/evidence/01A-127_validation.md` and `01A-127_validation.json`.

**Inputs.**

| Input | What it is | Where |
|---|---|---|
| GSA records | Verbatim copy of the Sprint 2 processed release records, dataset `gsa-v2.2.68-2026-05-06`, 27 records (26 points, 25 available; Reykjavik `masked_in_bounds`), producer commit 36956ff, packaged 2026-10-03 (`docs/provenance/processed_manifest.md`) | `docs/analysis/evidence/01A-127_inputs/gsa_pvout_records.csv` |
| NASA POWER monthly | POWER Monthly and Annual API v2.10.0, community `RE`, time standard LST, sources SYN1DEG and MERRA2, fill value -999 (none present), `ALLSKY_SFC_SW_DWN` and `T2M`, 8 places, 2015-2024, retrieved 2026-10-07 (2,080 values; copied verbatim from the API responses and checked by count and sum) | `docs/analysis/evidence/01A-127_inputs/nasa_power_monthly_2015_2024_raw.txt` |
| Independent reference | Monthly means by place computed from the daily records in Sprint 2 (01A-100), the same 8 places | `docs/analysis/evidence/01A-127_inputs/repo_seasonal_cycle_reference_8_places.csv` (extract of `docs/eda/nasa_power/tables/seasonal_cycle_monthly_means_by_place.csv`) |

**M1 results and checks.**

| Case | A | B | A - B (kWh/kWp/day) | Relative | within_uncertainty | Status |
|---|---|---|---|---|---|---|
| Q04 Fairfax vs Richmond | 4.010 | 4.136 | -0.126 | -3.0 % | true | available |
| Q05 Phoenix vs Seattle | 5.193 | 3.442 | +1.751 | +50.9 % | false | available |
| Q06 Madrid vs Nairobi | 4.532 | 4.241 | +0.291 | +6.9 % | false | available |
| Q28 Reykjavik vs Fairfax | - | - | null | - | null | unavailable / masked_in_bounds |
| Guard: point vs Virginia area mean | - | - | null | - | - | error / invalid_parameter |

The Fairfax-Richmond result reproduces the ADR 0002 sample record exactly (-0.126, within the 5 % rule). Ranking the eleven Virginia and DC points gives Virginia Beach 4.202 first and Fairfax 4.010 last, a spread of 0.192 kWh/kWp/day (4.6 %); every point is within 5 % of the leader, so the answer to "which Virginia location is best" must say that all differences are below the project's comparison threshold and the order should not be relied on.

**M2 results and checks (2015-2024).** For all 16 place-parameter cases the maximum and minimum months agree with the Sprint 2 daily-based analysis, and the monthly means agree to within 0.002 kWh/m2/day for irradiance and 0.014 degC for temperature. Examples: Fairfax irradiance peaks in June (6.27) and bottoms in December (1.89), range 4.38 kWh/m2/day, ratio 0.30; Seattle ratio 0.13 (strongest seasonality), Nairobi 0.69 (weakest), Reykjavik 0.01 (December 0.05 kWh/m2/day); Calama, in the southern hemisphere, peaks in November and bottoms in June. Removing one calendar month from a three-year window returns `insufficient_data / too_few_periods` with no value.

**M3 results and checks (2015-2019 vs 2020-2024).** The calendar-day-weighted annual means match the API's own annual values to within 0.005, and the interannual standard deviations of irradiance match the Sprint 2 daily-data table to four decimals at all eight places. Irradiance differences between the two periods range from -2.3 % (Nairobi) to +1.6 % (Seattle) and are 0.04-0.99 standard deviations, so none is large relative to year-to-year variation. Fairfax temperature rose 0.66 degC between the periods (1.2 standard deviations), the largest signal in the set. Q21 form, Fairfax irradiance, 2022-2024 versus 2015-2021: +0.037 kWh/m2/day (+0.9 %, 0.46 standard deviations). Two-year periods return `insufficient_data / too_few_periods`.

**How to reproduce.** From the repository root, `python scripts/analysis/validate_01A-127_metrics.py`; the script rewrites both evidence files. To refresh the NASA POWER input, request `https://power.larc.nasa.gov/api/temporal/monthly/point?parameters=ALLSKY_SFC_SW_DWN,T2M&community=RE&longitude=<lon>&latitude=<lat>&start=2015&end=2024&format=JSON` for each place and store the 130 values per parameter in API order.

## 8. Notes for implementation (01A-146, 01A-128)

1. **Record kind for derived point statistics.** M1 fits the existing `comparison` kind. M2 and M3 produce a derived statistic for one point over a period, which no current `record_kind` describes. Proposed: add `derived_statistic` to the allowed values (a backward-compatible minor bump of `schema_version`, per ADR 0002 versioning), or reuse `point_value` with `data_basis = derived` if the team prefers no schema change. Decide in 01A-128 before implementation.
2. **Weighting vocabulary.** ADR 0002 lists `day_weighted_365_25`. M3 uses actual calendar days, which is what reproduces the POWER annual value; proposed value `day_weighted_calendar` (minor bump). This also closes ADR follow-up D3 for this use.
3. **Thresholds (D2).** Proposed: 3 valid years per calendar month and coverage 0.8 for M2; 3 complete years per period for M3. Recorded once in the validation script.
4. **Consistency check first.** 01A-111 found that `validate_record` does not enforce the pairing of `record_kind`, `data_basis` and the aggregation fields; 01A-145 closes that gap and should land before M1-M3 results are produced by the server.
5. **Tests to add (01A-134, 01A-135).** For each metric: the worked examples in section 7 as expected results; the `unavailable` operand case; the `insufficient_data` case; the cross-source and mixed-kind rejections; and the Virginia ranking "all within uncertainty" case.
6. **Presentation example.** Fairfax versus Richmond (M1) is the calculated example for the next partner meeting, as 01A-146 requires.

## 9. Exit criteria

| Exit criterion | Where it is met |
|---|---|
| At least two metrics selected | Section 1: three metrics, with the candidates not selected and why |
| Formula documented | Sections 3-5 |
| Inputs and units documented | Sections 3-5 (inputs, canonical units, output record) |
| Temporal interpretation documented | Sections 3-5 and the common rules in section 2 |
| Assumptions and limitations documented | Sections 3-5 and section 2 |
| Linked to representative questions | Each metric's last paragraph; 21 of the 34 catalogue questions are covered |
| Independent verification completed | Verifier checklist below |

## 10. Verifier checklist (Santhoshini)

- [ ] `python scripts/analysis/validate_01A-127_metrics.py` runs from the repository root and regenerates `docs/analysis/evidence/01A-127_validation.md` unchanged.
- [ ] The M1 Fairfax-Richmond result (-0.126, within uncertainty) matches the ADR 0002 sample and the values in the release copy `docs/analysis/evidence/01A-127_inputs/gsa_pvout_records.csv` (and `docs/provenance/processed_manifest.md`).
- [ ] Every formula in sections 3-5 is the one implemented in the script (function names `m1_compare`, `m1_rank`, `m2_seasonal`, `m3_period_comparison`).
- [ ] The eight-place NASA POWER input reproduces from the API request in section 7 (spot-check one place: count 130 values per parameter, 13 per year).
- [ ] Nothing in this document compares a GSA value with a NASA POWER value numerically.
- [ ] The implementation notes in section 8 are consistent with what 01A-146 needs.
