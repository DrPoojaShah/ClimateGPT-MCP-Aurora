# 01A-166 Question Bank Expansion Coverage Report

## Summary

- Final question-bank size: **250**
- Existing questions retained: **161**
- New 01A-166 questions: **89**
- New impossible/boundary questions: **20**
- New policy-focused questions: **69**
- Fully unsupported questions in final bank: **48 (19.2%)**
- New questions with answer-spec failures: **0**
- New questions without answer specifications: **0**

## Final counts by category

| Category | Count |
|---|---:|
| Boundaries and limitations | 49 |
| Decision support | 42 |
| Direct retrieval | 36 |
| Seasonal pattern | 31 |
| Location comparison | 28 |
| Historical and dated analysis | 28 |
| Regional and spatial analysis | 25 |
| Cross-source reasoning | 11 |

## Final counts by difficulty

| Difficulty | Count |
|---|---:|
| intermediate | 101 |
| easy | 87 |
| challenging | 62 |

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
| residential_community_solar | 8 |
| ev_charging | 8 |

## 01A-166 additions

- Available: **69**
- Unsupported: **20**
- Easy: **36**
- Intermediate: **39**
- Challenging: **14**

### Impossible-question range

- B162-B181: 20 deliberately impossible/boundary questions.
- The set covers P1-P8 at least once.

### Policy-question range

- B182-B250: 69 policy-focused questions.
- Questions use historical/long-term evidence for policy context.
- Future claims are declined rather than extrapolated from historical data.
- Harder combined GSA + NASA POWER and multi-turn coverage was not duplicated.

## Expected-answer validation

- `compute_expected_answers.py`: **236 calculated; 0 failed; 14 without answer_spec**.
- All 14 rows without an answer specification pre-date 01A-166.
- For B162-B250: **89/89 have answer specifications, 89/89 have expected answers, 0 answer errors**.
