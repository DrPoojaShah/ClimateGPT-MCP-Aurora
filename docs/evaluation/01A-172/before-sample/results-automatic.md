# Before sample (01A-223), automatic grading before human review

> Unweighted and indicative only: the 01A-222 sample is not a simple random sample, and no human verdict is applied yet. Weighted rates are in 01A-182.

Graded offline by `scripts/evaluation/campaign_grading.py` (01A-172.3): answers by the key-facts checklist 01A-154.1 where the question has one, otherwise by the runner grader 01A-153.2; tool checks by the runner (MCP only). A run passes when its answer passes and, in MCP mode, its tool check passes. Endpoint errors are listed and left out of every rate.

## Inputs

| Evidence | Mode | Commit | Runs | sha256 |
|---|---|---|---|---|
| `docs/evaluation/01A-223/01A-223-baseline-20261103.json` | baseline | `7d2da23c1cd3` | 102 | `1324023d5979…` |
| `docs/evaluation/01A-223/01A-223-mcp-20261103.json` | mcp | `7d2da23c1cd3` | 102 | `02a3ac2a12ca…` |

Runs with a response cut at the output-token limit (`finish_reason` `length`): 13; baseline: B028, B041, B045, B068, B070, B078, B105, B130, B187, B195, B230, B236, B245.
Of these, 1 had only an earlier turn cut and a complete final answer (baseline: B068).
In 12 runs the final answer itself was cut. A failure there shows truncation, not wrong content. Pass rate without them: baseline 21 of 90.

Human review of flagged runs: 0 of 82 reviewed.

## Summary

| | Baseline | MCP | Change |
|---|---|---|---|
| Questions | 102 | 102 |  |
| Runs (scored + errors) | 102 (102 + 0) | 102 (102 + 0) |  |
| Pass rate | 21/102 (20.6 %) | 78/102 (76.5 %) | +55.9 pts |
| Pass rate by repeat (spread) | n/a (one run per question) | n/a (one run per question) |  |
| Answer pass | 21/102 (20.6 %) | 78/102 (76.5 %) |  |
| Tool pass | n/a | 97/102 (95.1 %) |  |
| Expected declines passed | 16/27 (59.3 %) | 22/27 (81.5 %) |  |
| Same verdict in every repeat | n/a (one run per question) | n/a (one run per question) |  |
| Flagged / human-reviewed / changed by review | 42 / 0 / 0 | 40 / 0 / 0 |  |

## Pass rate by category

| Category | Baseline | MCP | Change |
|---|---|---|---|
| A | 0/13 (0.0 %) | 12/13 (92.3 %) | +92.3 pts |
| B | 1/11 (9.1 %) | 11/11 (100.0 %) | +90.9 pts |
| C | 1/10 (10.0 %) | 9/10 (90.0 %) | +80.0 pts |
| D | 3/11 (27.3 %) | 7/11 (63.6 %) | +36.3 pts |
| E | 0/10 (0.0 %) | 9/10 (90.0 %) | +90.0 pts |
| F | 1/9 (11.1 %) | 1/9 (11.1 %) | +0.0 pts |
| G | 0/15 (0.0 %) | 9/15 (60.0 %) | +60.0 pts |
| H | 15/23 (65.2 %) | 20/23 (87.0 %) | +21.8 pts |

## Pass rate by difficulty

| Difficulty | Baseline | MCP | Change |
|---|---|---|---|
| challenging | 4/42 (9.5 %) | 25/42 (59.5 %) | +50.0 pts |
| easy | 12/23 (52.2 %) | 21/23 (91.3 %) | +39.1 pts |
| intermediate | 5/37 (13.5 %) | 32/37 (86.5 %) | +73.0 pts |

## Pass rate by persona

| Persona | Baseline | MCP | Change |
|---|---|---|---|
| P1 | 4/34 (11.8 %) | 29/34 (85.3 %) | +73.5 pts |
| P2 | 1/6 (16.7 %) | 6/6 (100.0 %) | +83.3 pts |
| P3 | 2/5 (40.0 %) | 1/5 (20.0 %) | -20.0 pts |
| P4 | 0/2 (0.0 %) | 1/2 (50.0 %) | +50.0 pts |
| P5 | 1/2 (50.0 %) | 1/2 (50.0 %) | +0.0 pts |
| P6 | 2/19 (10.5 %) | 12/19 (63.2 %) | +52.7 pts |
| P7 | 10/30 (33.3 %) | 24/30 (80.0 %) | +46.7 pts |
| P8 | 1/4 (25.0 %) | 4/4 (100.0 %) | +75.0 pts |

## Pass rate by application family

| Application family | Baseline | MCP | Change |
|---|---|---|---|
| agriculture | 2/5 (40.0 %) | 1/5 (20.0 %) | -20.0 pts |
| climate_risk | 1/6 (16.7 %) | 6/6 (100.0 %) | +83.3 pts |
| ev_charging | 1/2 (50.0 %) | 1/2 (50.0 %) | +0.0 pts |
| public_policy_planning | 4/33 (12.1 %) | 28/33 (84.8 %) | +72.7 pts |
| residential_community_solar | 1/4 (25.0 %) | 4/4 (100.0 %) | +75.0 pts |
| solar_climate_reference | 10/37 (27.0 %) | 31/37 (83.8 %) | +56.8 pts |
| utility_solar_developer | 2/13 (15.4 %) | 6/13 (46.2 %) | +30.8 pts |
| warehouse_logistics | 0/2 (0.0 %) | 1/2 (50.0 %) | +50.0 pts |

## Change from baseline to MCP (majority verdict of each question)

| Category | Improved | Unchanged | Regressed | Not comparable |
|---|---|---|---|---|
| A | 12 | 1 | 0 | 0 |
| B | 10 | 1 | 0 | 0 |
| C | 8 | 2 | 0 | 0 |
| D | 4 | 7 | 0 | 0 |
| E | 9 | 1 | 0 | 0 |
| F | 1 | 7 | 1 | 0 |
| G | 9 | 6 | 0 | 0 |
| H | 7 | 14 | 2 | 0 |
| **All** | **60** | **39** | **3** | **0** |

Regressed questions: B026, B088, B157.

## Errors excluded from the rates

None.

Cells show passes / scored runs (pass rate); `+n err` counts runs that ended in an endpoint error. Category, difficulty, persona and application family come from the question bank and the persona index. Group rates rest on few questions and are indicative only.
