# Bounded NASA POWER parameter set for Sprint 3

Task [01A-107](https://daencapstone.myjetbrains.com/youtrack/issue/01A-107) - Approve and Record the Bounded NASA POWER Parameter Set (subtask of story 01A-105, Define the Bounded NASA POWER Scope for MCP Access). Owner: Bhuvan Sri Sai Damarla. Verifier: Pooja Jitendra Shah. Version 1.1, October 2026 (v1.1: Q22 scope and history requirement added after verification, 8 October).

Depends on [01A-106](01A-106_parameter_question_map.md) (parameter-to-question map). Feeds 01A-109 (configure the NASA POWER update workflow) and the Sprint 3 MCP tool design.

## 1. Decision

**Sprint 3 exposes seven NASA POWER parameters through MCP, at the daily level, with history from 1 January 2001.** The update workflow keeps collecting all fifteen parameters kept in Sprint 2, but only the seven below are exposed through the MCP tools and are covered by Sprint 3 tests. The scope is the daily endpoint only: the hourly endpoint is not collected by the 01A-99 workflow, so the hour-by-hour question Q22 is out of Sprint 3 scope (section 3.3).

| # | Parameter | What it is | Role in the catalogue (01A-106) | Publication lag |
|---|---|---|---|---|
| 1 | ALLSKY_SFC_SW_DWN | Total solar irradiance on a horizontal surface, real sky (kWh/m2/day) | Primary for all eight daily or monthly NASA POWER questions (Q18-Q21, Q23, Q25-Q27); also primary for Q22, which needs the hourly endpoint and is out of Sprint 3 scope | about 5 days |
| 2 | T2M | Mean air temperature at 2 m (degC) | Primary for Q18, Q23, Q25; comparison with GSA TEMP in Q26 | about 3 days |
| 3 | PRECTOTCORR | Bias-corrected precipitation (mm/day) | Primary for Q18, Q23, Q25 | about 3 days |
| 4 | CLRSKY_SFC_SW_DWN | Solar irradiance for a cloud-free sky (kWh/m2/day) | Supporting for Q19, Q21 (and Q22 when hourly is in scope): the clear-sky baseline against which cloud loss is read | patchy in recent weeks; gaps filled later |
| 5 | CLOUD_AMT | Share of the sky covered by cloud (%) | Supporting for Q18-Q21: explains why irradiance differs between seasons, years and places | about 3 months |
| 6 | T2M_MAX | Daily maximum air temperature (degC) | Supporting for Q23, Q25: heat extremes | about 3 days |
| 7 | T2M_MIN | Daily minimum air temperature (degC) | Supporting for Q23, Q25: frost risk | about 3 days |

All seven are in the `RE` community, so one request per place and day range covers the whole set.

## 2. Why this set

The choice was made from the question map in 01A-106, not from what the API offers.

1. **Three parameters answer every in-scope question.** ALLSKY_SFC_SW_DWN, T2M and PRECTOTCORR are the only parameters that are *primary* for any catalogue question, and between them they are primary for all eight NASA POWER questions that use daily or monthly data (Q18-Q21, Q23, Q25-Q27). The ninth, Q22, needs hourly data that the workflow does not collect (section 3.3). A set without them answers nothing; a set with only them answers everything in scope but explains nothing.
2. **Four parameters make the answers explainable.** The partner asked that we explain our reasoning, and ClimateGPT users will ask "why". CLOUD_AMT and CLRSKY_SFC_SW_DWN explain irradiance differences (cloud loss is clear-sky minus all-sky, Sprint 2 EDA). T2M_MAX and T2M_MIN turn a mean temperature into a heat or frost statement, which is what the agricultural questions (Q23, Q25) actually need.
3. **The set is bounded.** Seven named parameters in one community keep the MCP tool surface small enough for ClimateGPT to select correctly from a shared tool list, which was the partner's first feedback point. Each parameter maps to at least two catalogue questions.
4. **Lag is known and recorded.** Five of the seven arrive within days. CLOUD_AMT arrives about three months late and CLRSKY_SFC_SW_DWN is patchy in recent weeks; both are *supporting* parameters, so a question about recent weeks still gets its answer from the primary parameters and is told that the explanation is not yet available. This is the honest-unavailability behaviour the limitations record requires.

### Alternatives considered

| Option | Parameters | Why not |
|---|---|---|
| Minimal | 3 (ALLSKY_SFC_SW_DWN, T2M, PRECTOTCORR) | Answers every in-scope question but cannot explain any of them; the partner specifically asked for reasoning in answers and presentations |
| All Sprint 2 parameters | 15 | Seven of them are used by a single question or only for the GSA comparison; two communities (`RE` and `AG`) double the request count; a 15-parameter tool surface is harder for ClimateGPT to select from |
| Chosen | 7 | Every in-scope catalogue question answered and explained with the smallest single-community set |

## 3. Parameters not exposed in Sprint 3

### 3.1 Kept in Sprint 2, collected by the workflow, not exposed through MCP

| Parameter | Catalogue use (01A-106) | Reason for deferral | Revisit when |
|---|---|---|---|
| ALLSKY_SFC_PAR_TOT | Supporting for Q18, Q25 (agriculture) | `AG` community (second request group); only useful for crop questions, which are Partially Supported until crop and soil data exist | an agriculture use case is approved |
| GWETTOP | Supporting for Q25 | `AG` community; same as above | same |
| GWETROOT | Supporting for Q25 | `AG` community; same as above | same |
| ALLSKY_SFC_SW_DNI | Comparison with GSA DNI (Q26) | Comparison only; the GSA comparison is already done in 01A-100 and does not need a live tool | a tracking-PV or concentrating use case is approved |
| ALLSKY_SFC_SW_DIFF | Comparison with GSA DIF (Q26) | Comparison only; same as above | same |
| ALLSKY_KT | Supporting for Q22 (hourly) | Cloudiness signal already carried by CLOUD_AMT (r = -0.81) and DNI (r = 0.92); undefined at night; about 3 months late | an hourly tool is in scope |
| RH2M | Supporting for Q23 | Weather context only; one question | a soiling or comfort use case is approved |
| WS10M | Supporting for Q23 | Weather context only; one question | same |

### 3.2 Excluded in Sprint 2 and still excluded

ALLSKY_SFC_LW_DWN, T2MDEW, TS, WS50M, PS and SI_EF_TILTED_SURFACE, for the reasons recorded in `docs/eda/nasa_power/tables/final_candidate_parameters.csv` (no use case in scope, redundant with a kept parameter, or climatology-only reference).

### 3.3 Temporal levels: daily in scope, hourly out of scope

The 01A-99 workflow requests the POWER **daily** endpoint only. Catalogue question Q22 (hour-by-hour solar radiation on a selected historical day) needs the **hourly** endpoint (`ALLSKY_SFC_SW_DWN` in Wh/m2 per hour, with `CLRSKY_SFC_SW_DWN` and `ALLSKY_KT` as supporting parameters, LST time standard). Q22 is therefore **out of Sprint 3 scope**. Answering it later needs an hourly extension of the workflow: a second endpoint, the hourly unit mapping already recorded in ADR 0002, hourly storage and tests, and a rule that hourly and daily values are never mixed in one statistic (R-G11). Until then an hourly question must return `unsupported / temporal_not_available`, not a daily value presented as hourly. Monthly questions (Q18, Q27) are served from the stored daily records by aggregation, which is why the monthly endpoint is not collected either.

### 3.4 History the questions need

| Question | History needed | Earliest the parameters offer |
|---|---|---|
| Q19 solar change in Fairfax over the past 20 years | at least 20 full years before the current year: daily records from 1 January 2006 or earlier | solar daily from 1984 |
| Q20 change over the available historical period; Q21 recent versus longer-term pattern | a reference period long enough to be called "long-term"; the Sprint 2 analysis used 2001-2024 for trends and 2015-2024 for climatological means | solar daily from 1984; meteorology (T2M, T2M_MAX, T2M_MIN, PRECTOTCORR) daily from 1981 |
| Q18, Q23, Q25, Q26, Q27 | ten or more years for seasonal and year-to-year summaries; 2015-2024 was sufficient in Sprint 2 | as above |

**Requirement for 01A-109:** the initial store for all seven parameters starts on **1 January 2001** (`--initial-start 20010101`). This covers the 20-year window of Q19 with margin, matches the 2001-2024 window of the Sprint 2 trend analysis, and is the year from which hourly data would also be available if Q22 is brought into scope later. For 26 pilot places this is about 9,400 days x 7 parameters x 26 places, roughly 1.7 million daily values, requested in calendar-year chunks (one request per place, year and community group: 26 x 26 = 676 requests for the seven `RE` parameters), which the existing storage and versioning handle. The workflow fixes the floor at the first run and refuses a different `--initial-start` afterwards, so the date must be right before the initial load; changing it later means a new store. Starting later than 2006 would make Q19 unanswerable; starting earlier than 2001 adds history no catalogue question needs.

## 4. Dependencies on the existing update workflow (01A-99)

The workflow in `src/preprocessing/nasa_power_update.py` already supports this decision without code changes for the daily level (the hourly endpoint, needed only by Q22, is out of scope, section 3.3):

| Need | How the workflow provides it | Action for 01A-109 |
|---|---|---|
| Collect all fifteen, expose seven | `--parameters NAME ...` selects a subset of `PARAMETERS`; the default is all fifteen | Keep the default (all fifteen) for the stored dataset, so deferred parameters are available later without a backfill; the MCP layer exposes only the seven |
| Single-community request | The seven are all `RE`; the workflow groups requests per community | No change; a run limited to the seven makes one request per place and range |
| Recent values provisional | Rows from near-real-time sources carry `provisional = true`; records get `temporal_interpretation = recent_provisional` (R-W7) | Schedule the weekly `--refresh-days 120` run so revisions and filled gaps are picked up |
| Late parameters | A parameter with no validated value is requested from the store's start date until NASA publishes it; a current group is not re-requested while another lags | Expect CLOUD_AMT (and the deferred DNI, DIFF, KT, PAR) to stay `null` for about three months after the start date; this is recorded, not an error |
| Fill values | `-999` becomes `status = unavailable, reason = source_fill_value`; never zero (R-W4) | No change |
| Units | Source units are mapped to the ADR-0002 units (`kW-hr/m^2/day` to `kWh/m2/day`, `C` to `degC`) and checked on every response (R-W2) | No change |
| Versioning | Every run publishes a new dataset version or leaves the last one untouched; the MCP tool reads the stored version and never calls the API (R-W8) | No change |
| History | `--initial-start YYYYMMDD` sets the first day of the store | Run the initial load with `--initial-start 20010101` (section 3.4) |
| Hourly data | Not collected; the workflow requests the daily endpoint only | No change in Sprint 3; Q22 returns `unsupported / temporal_not_available` |

Twenty-three unit tests in `tests/unit/test_nasa_power_update.py` cover these behaviours; the Sprint 3 component tests (01A-136) should add one test that the MCP layer exposes exactly the seven parameters and refuses the others with `invalid_parameter`.

## 5. Presentation summary (one slide)

**What we did.** Chose the NASA POWER parameters ClimateGPT can ask for in Sprint 3.

**How.** Mapped all fifteen Sprint 2 candidates to the 34-question catalogue (01A-106) and kept the parameters that are primary or explanatory for the eight daily or monthly questions NASA POWER answers in Sprint 3 (the ninth, hour-by-hour Q22, needs the hourly endpoint and is deferred).

**Why this set.** Three parameters (sunlight, temperature, rain) answer every in-scope question; four more (clear-sky sunlight, cloud amount, daily max and min temperature) explain the answers. Seven in one request group is small enough for a shared tool list.

**What we learned.** Five of the seven arrive within days; cloud amount arrives about three months late, so recent-weeks answers are given without the cloud explanation and say so.

**What is deferred.** Eight collected but unexposed parameters (agriculture, comparison-only, single-use) and six excluded; each has a stated condition for revisiting.

**Impact on next work.** 01A-109 configures the workflow with no code change and loads history from 1 January 2001; the MCP tool design (T7) has seven named parameters to describe; one component test enforces the boundary; hourly questions are declined as unsupported until an hourly extension is approved.

## 6. Exit criteria

| Exit criterion | Where it is met |
|---|---|
| Final set documented | Sections 1 and 3.3 (daily level; hourly out of scope) |
| Exclusions documented | Section 3 |
| Existing update-workflow dependencies identified | Sections 3.4 and 4 |
| Presentation-ready rationale prepared | Sections 2 and 5 |
| Independent verification completed | Verifier checklist below |

## 7. Verifier checklist (Pooja)

- [ ] Every parameter in Section 1 is `include` in `docs/eda/nasa_power/tables/final_candidate_parameters.csv` and `RE` in `PARAMETERS` in `src/preprocessing/nasa_power_update.py`.
- [ ] The roles and lags in Section 1 match `docs/eda/nasa_power/01A-106_parameter_question_map.md` Sections 4 and 6.
- [ ] Section 3.1 lists exactly the eight kept-but-unexposed parameters (15 kept minus 7 exposed).
- [ ] The `--parameters`, `--refresh-days` and `--initial-start` behaviour in Sections 3.4 and 4 matches the 01A-99 workflow document.
- [ ] Section 3.3 states that Q22 (hourly) is out of Sprint 3 scope and Section 3.4 gives the history requirement (store from 1 January 2001).
- [ ] Nothing here changes a Sprint 2 exclusion.
