# Campaign 1 results (final verdicts, 14 November 2026)

> Of the 102 flagged runs with a verdict from a review sheet, 59 were scored by a person (parts 2 and 3) and 43 (part 1) were drafted by a language model and adopted by the reviewer; see the README. 638 flagged runs carry the verdict on which both AI graders agree.

Graded offline by `scripts/evaluation/campaign_grading.py` (01A-172.4): answers by the key-facts checklist 01A-154.2 where the question has one, otherwise by the runner grader 01A-216.2; tool checks by the runner (MCP only). A run passes when its answer passes and, in MCP mode, its tool check passes. Endpoint errors are listed and left out of every rate.

## Inputs

| Evidence | Mode | Commit | Runs | sha256 |
|---|---|---|---|---|
| `docs/evaluation/01A-171/RUN-baseline-B001-B139.json` | baseline | `bc10701d0eb7` | 417 | `507828568e95…` |
| `docs/evaluation/01A-171/RUN-baseline-B140-B277.json` | baseline | `bc10701d0eb7` | 414 | `6bc31f5486ca…` |
| `docs/evaluation/01A-171/RUN-mcp-B001-B069.json` | mcp | `bc10701d0eb7` | 22 | `3118d2e3f3bc…` |
| `docs/evaluation/01A-171/RUN-mcp-B001-B069-resume1.json` | mcp | `bc10701d0eb7` | 144 | `12c6c3fe2832…` |
| `docs/evaluation/01A-171/RUN-mcp-B001-B069-resume2.json` | mcp | `bc10701d0eb7` | 42 | `3c7aa03f3d39…` |
| `docs/evaluation/01A-171/RUN-mcp-B070-B139.json` | mcp | `bc10701d0eb7` | 210 | `d9994f3ec474…` |
| `docs/evaluation/01A-171/RUN-mcp-B140-B208.json` | mcp | `bc10701d0eb7` | 207 | `9bd6382e36aa…` |
| `docs/evaluation/01A-171/RUN-mcp-B209-B277.json` | mcp | `bc10701d0eb7` | 207 | `953f5b954d88…` |

Runs with a response cut at the output-token limit (`finish_reason` `length`): 70; baseline: B015, B024, B027, B028, B041, B046, B057, B059, B064, B068, B070, B072, B078, B104, B106, B117, B119, B125, B126, B127, B129, B134, B144, B149, B155, B177, B182, B184, B185, B186, B192, B195, B201, B212, B213, B216, B219, B230, B231, B234, B235, B248, B249, B251, B257, B263, B266, B267, B268, B269, B272, B274, B275, B276, B277; mcp: B024, B032, B153, B262, B268.
Of these, 2 had only an earlier turn cut and a complete final answer (baseline: B068, B257).
In 68 runs the final answer itself was cut. A failure there shows truncation, not wrong content. Pass rate without them: baseline 135 of 768; mcp 663 of 826.

Human review of flagged runs: 102 of 740 reviewed; reviewers bdamarla, pranavipotnuru, sbatchu3.
Of these, 59 were scored by a person and 43 were drafted by a model and checked by the reviewer (final source `human_model_drafted`); the model-drafted ones are not part of the spot-check agreement.
AI graders (fable, astra) on the answers of 740 flagged runs: they agree on 683 and disagree on 57. An agreed AI verdict replaces the automatic answer verdict of a flagged run that no person reviewed (638 runs); the tool verdict stays automatic. Flagged runs with neither a human nor an agreed AI verdict: 0.
Blind sample (seed 172): 30 of 30 answers scored; agreement with the automatic answer verdict 93.3 %, Cohen's kappa 0.867 (target 90.0 %).

## Summary

| | Baseline | MCP | Change |
|---|---|---|---|
| Questions | 277 | 277 |  |
| Runs (scored + errors) | 831 (831 + 0) | 831 (831 + 0) |  |
| Pass rate | 137/831 (16.5 %) | 663/831 (79.8 %) | +63.3 pts |
| Pass rate by repeat (spread) | 16.2 % – 17.0 % | 78.7 % – 80.5 % |  |
| Answer pass | 137/831 (16.5 %) | 668/831 (80.4 %) |  |
| Tool pass | n/a | 806/831 (97.0 %) |  |
| Expected declines passed | 131/180 (72.8 %) | 156/180 (86.7 %) |  |
| Same verdict in every repeat | 257/277 | 219/277 |  |
| Flagged / human-reviewed / changed by review | 369 / 16 / 54 | 371 / 43 / 99 |  |
| Model-drafted and checked by the reviewer (not in human-reviewed) | 10 | 33 |  |
| Final verdict from: human / model-drafted / AI-agreed / automatic | 16 / 10 / 343 / 462 | 43 / 33 / 295 / 460 |  |

## Pass rate by category

| Category | Baseline | MCP | Change |
|---|---|---|---|
| A | 0/114 (0.0 %) | 113/114 (99.1 %) | +99.1 pts |
| B | 2/93 (2.2 %) | 91/93 (97.8 %) | +95.6 pts |
| C | 6/78 (7.7 %) | 57/78 (73.1 %) | +65.4 pts |
| D | 7/96 (7.3 %) | 79/96 (82.3 %) | +75.0 pts |
| E | 2/90 (2.2 %) | 57/90 (63.3 %) | +61.1 pts |
| F | 1/81 (1.2 %) | 61/81 (75.3 %) | +74.1 pts |
| G | 0/126 (0.0 %) | 62/126 (49.2 %) | +49.2 pts |
| H | 119/153 (77.8 %) | 143/153 (93.5 %) | +15.7 pts |

## Pass rate by difficulty

| Difficulty | Baseline | MCP | Change |
|---|---|---|---|
| challenging | 17/342 (5.0 %) | 207/342 (60.5 %) | +55.5 pts |
| easy | 97/222 (43.7 %) | 210/222 (94.6 %) | +50.9 pts |
| intermediate | 23/267 (8.6 %) | 246/267 (92.1 %) | +83.5 pts |

## Pass rate by persona

| Persona | Baseline | MCP | Change |
|---|---|---|---|
| P1 | 20/291 (6.9 %) | 212/291 (72.9 %) | +66.0 pts |
| P2 | 16/66 (24.2 %) | 56/66 (84.8 %) | +60.6 pts |
| P3 | 15/33 (45.5 %) | 20/33 (60.6 %) | +15.1 pts |
| P4 | 12/36 (33.3 %) | 25/36 (69.4 %) | +36.1 pts |
| P5 | 12/27 (44.4 %) | 17/27 (63.0 %) | +18.6 pts |
| P6 | 6/138 (4.3 %) | 118/138 (85.5 %) | +81.2 pts |
| P7 | 46/207 (22.2 %) | 187/207 (90.3 %) | +68.1 pts |
| P8 | 10/33 (30.3 %) | 28/33 (84.8 %) | +54.5 pts |

## Pass rate by application family

| Application family | Baseline | MCP | Change |
|---|---|---|---|
| agriculture | 15/33 (45.5 %) | 20/33 (60.6 %) | +15.1 pts |
| climate_risk | 16/66 (24.2 %) | 56/66 (84.8 %) | +60.6 pts |
| ev_charging | 12/27 (44.4 %) | 17/27 (63.0 %) | +18.6 pts |
| public_policy_planning | 20/279 (7.2 %) | 201/279 (72.0 %) | +64.8 pts |
| residential_community_solar | 10/33 (30.3 %) | 28/33 (84.8 %) | +54.5 pts |
| solar_climate_reference | 46/276 (16.7 %) | 254/276 (92.0 %) | +75.3 pts |
| utility_solar_developer | 6/81 (7.4 %) | 62/81 (76.5 %) | +69.1 pts |
| warehouse_logistics | 12/36 (33.3 %) | 25/36 (69.4 %) | +36.1 pts |

## Change from baseline to MCP (majority verdict of each question)

| Category | Improved | Unchanged | Regressed | Not comparable |
|---|---|---|---|---|
| A | 38 | 0 | 0 | 0 |
| B | 31 | 0 | 0 | 0 |
| C | 18 | 6 | 2 | 0 |
| D | 24 | 8 | 0 | 0 |
| E | 18 | 11 | 1 | 0 |
| F | 23 | 4 | 0 | 0 |
| G | 22 | 20 | 0 | 0 |
| H | 10 | 40 | 1 | 0 |
| **All** | **184** | **89** | **4** | **0** |

Regressed questions: B011, B015, B020, B156.

## Errors excluded from the rates

None.

Cells show passes / scored runs (pass rate); `+n err` counts runs that ended in an endpoint error. Category, difficulty, persona and application family come from the question bank and the persona index. Group rates rest on few questions and are indicative only.
