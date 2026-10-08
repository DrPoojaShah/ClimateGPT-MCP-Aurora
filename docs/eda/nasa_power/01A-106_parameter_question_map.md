# NASA POWER parameters mapped to the test questions

Task [01A-106](https://daencapstone.myjetbrains.com/youtrack/issue/01A-106) - Map NASA POWER Parameters to Representative Questions (subtask of story 01A-105, Define the Bounded NASA POWER Scope for MCP Access). Owner: Bhuvan Sri Sai Damarla. Verifier: Pooja Jitendra Shah. Version 1.1, October 2026 (v1.1: verifier fixes, 8 October).

Machine-readable copy: [`tables/parameter_question_map.csv`](tables/parameter_question_map.csv) (one row per question and parameter).

## 1. Purpose

Sprint 2 (01A-100) recommended 15 NASA POWER parameters and excluded 6. This document links each of those parameters to the questions in the team's test-question catalogue, so that the bounded Sprint 3 set (01A-107) is chosen from what the questions actually need rather than from what the API happens to offer. It records each parameter's definition, units, temporal levels and the reason it is in or out.

## 2. Inputs

- Test-question catalogue: Q01-Q30 from `docs/limitations/evidence/Usecases_updated.csv` (01A-73) and Q31-Q34 from the fitness assessment `docs/use_cases/gsa_use_case_fitness_assessment.md` (01A-69), which also carries the Supported / Partially Supported / Unsupported classification of every question.
- Sprint 2 parameter assessment (01A-100): `docs/eda/nasa_power/findings.md`, `tables/final_candidate_parameters.csv`, `tables/correlation_pearson_within_place_mean_daily.csv`.
- Consumer requirements R-W1 to R-W9 (`docs/requirements/01A-74-consumer-output-requirements.md`).
- The existing update workflow (01A-99, `src/preprocessing/nasa_power_update.py`), which already retrieves the 15 kept parameters.
- Live missing-data check of 5 October 2026 (publication lag by parameter).

## 3. Method

1. Took every catalogue question whose answer needs dated, historical, hourly or meteorological data. These are Q18-Q23 and Q25-Q27. The other questions are answered by GSA (Q01-Q17, Q24, Q28, Q31-Q34) or by neither source (Q29 forecast, Q30 live generation).
2. For each of those questions, listed the parameters needed and gave each one a role:
   - **primary**: the question cannot be answered without it;
   - **supporting**: it explains or qualifies the answer (for example why a year was dull, or frost risk in a planning question);
   - **comparison**: used only to compare with a GSA layer, never merged with it.
3. Checked that each parameter is offered at the temporal level the question needs, that its history starts early enough, and that its publication lag allows "recent" questions.
4. Marked parameters that overlap strongly with another parameter, or that no question uses, as redundant or out of scope.

## 4. Parameter profile

| Parameter | What it is | Daily unit (hourly) | Temporal levels | History starts | Publication lag | Grid |
|---|---|---|---|---|---|---|
| ALLSKY_SFC_SW_DWN | Total solar irradiance on a horizontal surface under real sky; NASA POWER's counterpart of GHI | kWh/m2/day (Wh/m2) | hourly, daily, monthly, climatology | daily 1984, hourly 2001 | about 5 days | 1 degree |
| CLRSKY_SFC_SW_DWN | The same irradiance for a cloud-free sky | kWh/m2/day (Wh/m2) | hourly, daily, monthly, climatology | daily 1984, hourly 2001 | patchy in recent weeks | 1 degree |
| ALLSKY_SFC_SW_DNI | Direct normal irradiance | kWh/m2/day (Wh/m2) | hourly, daily, monthly, climatology | daily 1984, hourly 2001 | about 3 months | 1 degree |
| ALLSKY_SFC_SW_DIFF | Diffuse irradiance on a horizontal surface | kWh/m2/day (Wh/m2) | hourly, daily, monthly, climatology | daily 1984, hourly 2001 | about 3 months | 1 degree |
| ALLSKY_KT | Clearness index (surface / top-of-atmosphere irradiance, 0-1); undefined at night | 1 | hourly, daily, monthly, climatology | daily 1984, hourly 2001 | about 3 months | 1 degree |
| ALLSKY_SFC_PAR_TOT | Photosynthetically active radiation (AG community) | MJ/m2/day | daily, monthly, climatology | daily 1984 | about 3 months | 1 degree |
| CLOUD_AMT | Share of the sky covered by cloud | % | daily, monthly, climatology | daily 1984 | about 3 months | 1 degree |
| T2M | Mean air temperature at 2 m | degC (degC) | hourly, daily, monthly, climatology | daily 1981, hourly 2001 | about 3 days | 0.5 x 0.625 degree |
| T2M_MAX | Daily maximum air temperature at 2 m | degC | daily, monthly, climatology | daily 1981 | about 3 days | 0.5 x 0.625 degree |
| T2M_MIN | Daily minimum air temperature at 2 m | degC | daily, monthly, climatology | daily 1981 | about 3 days | 0.5 x 0.625 degree |
| RH2M | Relative humidity at 2 m | % (%) | hourly, daily, monthly, climatology | daily 1981, hourly 2001 | about 3 days | 0.5 x 0.625 degree |
| PRECTOTCORR | Bias-corrected total precipitation | mm/day (mm/hour) | hourly, daily, monthly, climatology | daily 1981, hourly 2001 | about 3 days | 0.5 x 0.625 degree |
| WS10M | Wind speed at 10 m | m/s (m/s) | hourly, daily, monthly, climatology | daily 1981, hourly 2001 | about 3 days | 0.5 x 0.625 degree |
| GWETTOP | Topsoil wetness (0 dry to 1 saturated, AG community) | 1 | daily, monthly, climatology | daily 1981 | about 3 days | 0.5 x 0.625 degree |
| GWETROOT | Root-zone soil wetness (0 dry to 1 saturated, AG community) | 1 | daily, monthly, climatology | daily 1981 | about 3 days | 0.5 x 0.625 degree |

Solar parameters sit on the 1-degree solar grid and meteorological parameters on the finer 0.5 x 0.625 degree grid (R-W3). Recent values are provisional and must carry `recent_provisional` (R-W7); fill values are stored as unavailable, never as zero (R-W4).

## 5. Question-to-parameter map

| Question | Classification | Primary | Supporting | Comparison only | Notes |
|---|---|---|---|---|---|
| Q18 Seasonal solar, temperature and rain in an agricultural region | Supported | ALLSKY_SFC_SW_DWN, T2M, PRECTOTCORR | ALLSKY_SFC_PAR_TOT, CLOUD_AMT | | monthly |
| Q19 Solar change in Fairfax over 20 years | Supported | ALLSKY_SFC_SW_DWN | CLRSKY_SFC_SW_DWN, CLOUD_AMT | | stated period; solar history from 1984 |
| Q20 Solar change across Virginia | Supported | ALLSKY_SFC_SW_DWN | CLOUD_AMT | | needs a documented set of Virginia points |
| Q21 Recent conditions vs long-term pattern | Supported | ALLSKY_SFC_SW_DWN | CLRSKY_SFC_SW_DWN, CLOUD_AMT | | recent values provisional; CLOUD_AMT missing for the last ~3 months |
| Q22 Hour-by-hour solar on a past day | Supported | ALLSKY_SFC_SW_DWN (hourly) | CLRSKY_SFC_SW_DWN, ALLSKY_KT | | hourly from 2001; KT unavailable at night |
| Q23 Solar, temperature and rain in a past week | Supported | ALLSKY_SFC_SW_DWN, T2M, PRECTOTCORR | T2M_MAX, T2M_MIN, RH2M, WS10M | | daily; needs named Virginia points |
| Q25 Historical patterns for agricultural planning | Partially Supported | ALLSKY_SFC_SW_DWN, T2M, PRECTOTCORR | T2M_MAX, T2M_MIN, ALLSKY_SFC_PAR_TOT, GWETTOP, GWETROOT | | crop, soil and water data still needed |
| Q26 Do high-GSA places also have strong NASA POWER history | Supported | ALLSKY_SFC_SW_DWN | | ALLSKY_SFC_SW_DNI, ALLSKY_SFC_SW_DIFF, T2M | sources reported side by side |
| Q27 GSA monthly pattern vs NASA POWER monthly pattern | Supported | ALLSKY_SFC_SW_DWN | | | pattern only; values not equated |

Questions not mapped to NASA POWER:

- **Q01-Q17, Q24, Q28, Q31-Q34** are answered by GSA. NASA POWER can add dated context to Q31-Q33 (for example summer heat or rainy-season months), but the catalogue does not require it.
- **Q29** (next week's conditions) needs a forecast source and **Q30** (live solar output) needs PV telemetry. No NASA POWER parameter answers either, and recent NASA POWER values must not be presented as a forecast or as live generation.

## 6. Parameter usage summary

| Parameter | Primary for | Supporting for | Comparison for | Questions using it |
|---|---|---|---|---|
| ALLSKY_SFC_SW_DWN | Q18-Q23, Q25-Q27 | | | 9 |
| T2M | Q18, Q23, Q25 | | Q26 | 4 |
| PRECTOTCORR | Q18, Q23, Q25 | | | 3 |
| CLOUD_AMT | | Q18-Q21 | | 4 |
| CLRSKY_SFC_SW_DWN | | Q19, Q21, Q22 | | 3 |
| T2M_MAX | | Q23, Q25 | | 2 |
| T2M_MIN | | Q23, Q25 | | 2 |
| ALLSKY_SFC_PAR_TOT | | Q18, Q25 | | 2 |
| ALLSKY_KT | | Q22 | | 1 |
| RH2M | | Q23 | | 1 |
| WS10M | | Q23 | | 1 |
| GWETTOP | | Q25 | | 1 |
| GWETROOT | | Q25 | | 1 |
| ALLSKY_SFC_SW_DNI | | | Q26 | 1 |
| ALLSKY_SFC_SW_DIFF | | | Q26 | 1 |

## 7. Redundant and out-of-scope variables

**Excluded in Sprint 2 and still out of scope** (no catalogue question needs them):

| Parameter | Reason |
|---|---|
| ALLSKY_SFC_LW_DWN | Longwave radiation serves building energy balance; no question in scope |
| T2MDEW | Dew point adds nothing beyond T2M and RH2M |
| TS | Earth skin temperature; excluded in 01A-100 as redundant with T2M for the use cases (`tables/final_candidate_parameters.csv`, decision `exclude`) |
| WS50M | Hub-height wind serves wind energy, outside the project scope |
| PS | Surface pressure has no use case |
| SI_EF_TILTED_SURFACE | Climatology only; kept as a reference for the GSA GTI and OPTA comparison, not as a pipeline parameter |

**Overlaps inside the kept set** (within-place correlations of daily values, 01A-100):

| Pair | r | What it means for the bounded set |
|---|---|---|
| T2M and T2M_MAX | 0.96 | T2M_MAX adds only extremes; keep it only if heat-stress questions stay in scope |
| ALLSKY_KT and ALLSKY_SFC_SW_DNI | 0.92 | KT and DNI carry largely the same cloudiness signal |
| CLOUD_AMT and ALLSKY_SFC_SW_DNI | -0.85 | cloud amount explains most of the DNI variation |
| CLOUD_AMT and ALLSKY_KT | -0.81 | KT and CLOUD_AMT are two views of cloudiness; one is enough for explanation |

**Parameters used by only one question or only for comparison:** ALLSKY_KT, RH2M, WS10M, GWETTOP, GWETROOT, ALLSKY_SFC_SW_DNI and ALLSKY_SFC_SW_DIFF. They are valid, but they are the first candidates to leave out of a bounded Sprint 3 MCP set.

## 8. Findings for the bounded set (input to 01A-107)

1. **Three parameters answer every NASA POWER question in the catalogue:** ALLSKY_SFC_SW_DWN, T2M and PRECTOTCORR. ALLSKY_SFC_SW_DWN alone is primary for all nine questions.
2. **A second group explains or qualifies answers:** CLOUD_AMT, CLRSKY_SFC_SW_DWN, T2M_MAX, T2M_MIN and ALLSKY_SFC_PAR_TOT.
3. **Comparison-only parameters** (ALLSKY_SFC_SW_DNI, ALLSKY_SFC_SW_DIFF) are needed for the GSA comparison but not for user questions about dated conditions.
4. **Publication lag matters for "recent" questions.** DNI, DIFF, KT, CLOUD_AMT and PAR arrive about three months late, so they cannot support a question about the last few weeks. ALLSKY_SFC_SW_DWN arrives in about 5 days and the meteorological parameters in about 3 days.
5. **No new parameter is needed.** All mapped parameters are already retrieved by the 01A-99 update workflow, so any bounded set chosen in 01A-107 is a subset of what the workflow already collects.

## 9. Exit criteria

| Exit criterion | Where it is met |
|---|---|
| Parameters mapped to use cases/questions | Sections 5 and 6; `tables/parameter_question_map.csv` |
| Definitions, units, temporal resolution, and rationale recorded | Section 4 (definitions, units, levels, start, lag, grid); Sections 5 and 7 (rationale) |
| Redundant/out-of-scope variables identified | Section 7 |
| Independent verification completed | Verifier checklist below |

## 10. Verifier checklist (Pooja)

- [ ] Every question in Section 5 appears in `docs/limitations/evidence/Usecases_updated.csv` with the same meaning.
- [ ] Units and temporal levels in Section 4 match `tables/final_candidate_parameters.csv`.
- [ ] Correlations in Section 7 match `tables/correlation_pearson_within_place_mean_daily.csv`.
- [ ] The CSV has one row per question and parameter in Section 5 (36 rows).
- [ ] No excluded parameter appears as primary or supporting.
