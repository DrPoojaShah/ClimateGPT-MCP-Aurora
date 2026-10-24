# 01A-166 Question Bank Expansion Coverage Report

## Summary

- Final question-bank size: **250**
- Existing questions retained unchanged: **161**
- New 01A-166 questions: **89**
- New deliberately impossible/boundary questions: **20**
- Genuine policy questions among the 89 additions: **45 (50.6%)**
- Fully unsupported questions in final bank: **48 (19.2%)**
- New questions with answer-spec failures: **0**
- New questions without answer specifications: **0**
- New rows not yet accepted after review: **0**

## Final counts by category

| Category | Count |
|---|---:|
| Boundaries and limitations | 49 |
| Decision support | 42 |
| Direct retrieval | 36 |
| Seasonal pattern | 31 |
| Historical and dated analysis | 28 |
| Location comparison | 28 |
| Regional and spatial analysis | 25 |
| Cross-source reasoning | 11 |

## Final counts by difficulty

| Difficulty | Count |
|---|---:|
| easy | 74 |
| intermediate | 80 |
| challenging | 96 |

## Final counts by expected status

| Expected status | Count |
|---|---:|
| available | 190 |
| unsupported | 48 |
| error | 6 |
| unavailable | 3 |
| to be fixed by 01A-116 | 2 |
| to be fixed by decision D2 | 1 |

## Final counts by job-specific persona

| Persona | Count |
|---|---:|
| P1 | 93 |
| P2 | 19 |
| P3 | 10 |
| P4 | 9 |
| P5 | 8 |
| P6 | 41 |
| P7 | 62 |
| P8 | 8 |

## Final counts by application family

| Application family | Count |
|---|---:|
| public_policy_planning | 89 |
| solar_climate_reference | 85 |
| utility_solar_developer | 22 |
| climate_risk | 19 |
| agriculture | 10 |
| warehouse_logistics | 9 |
| ev_charging | 8 |
| residential_community_solar | 8 |

## 01A-166 additions

- Available: **69**
- Unsupported: **20**
- Easy: **23**
- Intermediate: **18**
- Challenging: **48**

### Impossible-question coverage

- B162-B181 contain **20 deliberately impossible/boundary questions**.
- B168 and B180 were replaced after verifier review because their original variables were already ingested by the NASA POWER preprocessing workflow.
- The replacements ask for crop-yield and retail-electricity-price data, which are outside the available GSA and NASA POWER sources.
- The impossible-question set covers personas P1-P8.

### Genuine policy-question coverage

- **45 of the 89 additions (50.6%) are genuine policy questions**, satisfying the verifier requirement that most added questions be policy-based.
- B182-B218 contain 37 rewritten policy questions with an answerable data component plus an explicitly unsupported policy decision.
- B242-B249 contain 8 additional policy questions using the same evidence-plus-decline pattern.
- Policy decisions involving grants, budgets, incentives, building codes, emergency thresholds, programme eligibility, capacity targets and similar choices are not inferred from solar or historical climate data alone.
- B250 remains a future-risk/forecast boundary case: it reports historical evidence and declines the requested 2035 forecast.

## Expected-answer validation

- Questions with answer specifications: **236**
- Questions without answer specifications: **14**; all pre-date 01A-166.
- `compute_expected_answers.py`: **0 failed** for the 01A-166 additions.
- For B162-B250: **89/89 have answer specifications, 89/89 have expected answers, 0 answer errors**.

## Mapping validation

- Mapping rows: **250**
- Missing bank IDs: **0**
- Question-text mismatches between mapping and bank: **0**
- Expected-status mismatches between mapping and bank: **0**

## Review status

- B162-B250 not in `accepted` review state: **0**
- Independent verifier: **John Matthew Kope (Matt2434)**.
