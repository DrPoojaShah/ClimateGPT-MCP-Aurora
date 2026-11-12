# Campaign 1: automatic grading only (flagged runs not reviewed yet)

> Automatic verdicts only. 740 flagged runs wait for a person, so every rate here can change; do not report these as the Campaign 1 result.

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
In 68 runs the final answer itself was cut. A failure there shows truncation, not wrong content. Pass rate without them: baseline 183 of 768; mcp 688 of 826.

Human review of flagged runs: 0 of 740 reviewed.

## Summary

| | Baseline | MCP | Change |
|---|---|---|---|
| Questions | 277 | 277 |  |
| Runs (scored + errors) | 831 (831 + 0) | 831 (831 + 0) |  |
| Pass rate | 187/831 (22.5 %) | 688/831 (82.8 %) | +60.3 pts |
| Pass rate by repeat (spread) | 21.7 % – 23.8 % | 81.9 % – 83.4 % |  |
| Answer pass | 187/831 (22.5 %) | 694/831 (83.5 %) |  |
| Tool pass | n/a | 806/831 (97.0 %) |  |
| Expected declines passed | 144/180 (80.0 %) | 154/180 (85.6 %) |  |
| Same verdict in every repeat | 249/277 | 226/277 |  |
| Flagged / human-reviewed / changed by review | 369 / 0 / 0 | 371 / 0 / 0 |  |

## Pass rate by category

| Category | Baseline | MCP | Change |
|---|---|---|---|
| A | 1/114 (0.9 %) | 113/114 (99.1 %) | +98.2 pts |
| B | 1/93 (1.1 %) | 88/93 (94.6 %) | +93.5 pts |
| C | 8/78 (10.3 %) | 58/78 (74.4 %) | +64.1 pts |
| D | 38/96 (39.6 %) | 81/96 (84.4 %) | +44.8 pts |
| E | 12/90 (13.3 %) | 70/90 (77.8 %) | +64.5 pts |
| F | 1/81 (1.2 %) | 40/81 (49.4 %) | +48.2 pts |
| G | 0/126 (0.0 %) | 96/126 (76.2 %) | +76.2 pts |
| H | 126/153 (82.4 %) | 142/153 (92.8 %) | +10.4 pts |

## Pass rate by difficulty

| Difficulty | Baseline | MCP | Change |
|---|---|---|---|
| challenging | 40/342 (11.7 %) | 230/342 (67.3 %) | +55.6 pts |
| easy | 107/222 (48.2 %) | 210/222 (94.6 %) | +46.4 pts |
| intermediate | 40/267 (15.0 %) | 248/267 (92.9 %) | +77.9 pts |

## Pass rate by persona

| Persona | Baseline | MCP | Change |
|---|---|---|---|
| P1 | 26/291 (8.9 %) | 241/291 (82.8 %) | +73.9 pts |
| P2 | 23/66 (34.8 %) | 57/66 (86.4 %) | +51.6 pts |
| P3 | 18/33 (54.5 %) | 26/33 (78.8 %) | +24.3 pts |
| P4 | 12/36 (33.3 %) | 22/36 (61.1 %) | +27.8 pts |
| P5 | 12/27 (44.4 %) | 19/27 (70.4 %) | +26.0 pts |
| P6 | 7/138 (5.1 %) | 112/138 (81.2 %) | +76.1 pts |
| P7 | 80/207 (38.6 %) | 185/207 (89.4 %) | +50.8 pts |
| P8 | 9/33 (27.3 %) | 26/33 (78.8 %) | +51.5 pts |

## Pass rate by application family

| Application family | Baseline | MCP | Change |
|---|---|---|---|
| agriculture | 18/33 (54.5 %) | 26/33 (78.8 %) | +24.3 pts |
| climate_risk | 23/66 (34.8 %) | 57/66 (86.4 %) | +51.6 pts |
| ev_charging | 12/27 (44.4 %) | 19/27 (70.4 %) | +26.0 pts |
| public_policy_planning | 26/279 (9.3 %) | 230/279 (82.4 %) | +73.1 pts |
| residential_community_solar | 9/33 (27.3 %) | 26/33 (78.8 %) | +51.5 pts |
| solar_climate_reference | 81/276 (29.3 %) | 252/276 (91.3 %) | +62.0 pts |
| utility_solar_developer | 6/81 (7.4 %) | 56/81 (69.1 %) | +61.7 pts |
| warehouse_logistics | 12/36 (33.3 %) | 22/36 (61.1 %) | +27.8 pts |

## Change from baseline to MCP (majority verdict of each question)

| Category | Improved | Unchanged | Regressed | Not comparable |
|---|---|---|---|---|
| A | 38 | 0 | 0 | 0 |
| B | 30 | 1 | 0 | 0 |
| C | 17 | 7 | 2 | 0 |
| D | 16 | 15 | 1 | 0 |
| E | 22 | 7 | 1 | 0 |
| F | 13 | 14 | 0 | 0 |
| G | 33 | 9 | 0 | 0 |
| H | 9 | 40 | 2 | 0 |
| **All** | **178** | **93** | **6** | **0** |

Regressed questions: B011, B015, B034, B067, B085, B156.

## Errors excluded from the rates

None.

Cells show passes / scored runs (pass rate); `+n err` counts runs that ended in an endpoint error. Category, difficulty, persona and application family come from the question bank and the persona index. Group rates rest on few questions and are indicative only.
