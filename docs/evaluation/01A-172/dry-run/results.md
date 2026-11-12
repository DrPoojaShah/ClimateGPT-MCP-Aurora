# Dry run of the campaign 1 grading pipeline

> DRY RUN on existing live-check evidence (two bank questions of 27 October and the fourteen multi-turn conversations of the 27 October dry run), MCP mode only, one repeat. These are not campaign results; no human verdicts have been entered.

Graded offline by `scripts/evaluation/campaign_grading.py` (01A-172.1): answers by the key-facts checklist 01A-154.1 where the question has one, otherwise by the runner grader 01A-153.2; tool checks by the runner (MCP only). A run passes when its answer passes and, in MCP mode, its tool check passes. Endpoint errors are listed and left out of every rate.

## Inputs

| Evidence | Mode | Commit | Runs | sha256 |
|---|---|---|---|---|
| `docs/evaluation/01A-210/live-check-2026-10-27-bank-evidence.json` | mcp | `d31836ece204` | 2 | `2ea70b3055e9…` |
| `docs/evaluation/01A-169/dry-run-mcp-2026-10-27-evidence.json` | mcp | `6bc9e86398e1` | 14 | `ab4c0c940ce8…` |

Human review of flagged runs: 0 of 8 reviewed.

## Summary

| | MCP |
|---|---|
| Questions | 16 |
| Runs (scored + errors) | 16 (16 + 0) |
| Pass rate | 14/16 (87.5 %) |
| Pass rate by repeat (spread) | n/a (one run per question) |
| Answer pass | 14/16 (87.5 %) |
| Tool pass | 16/16 (100.0 %) |
| Expected declines passed | 3/3 (100.0 %) |
| Same verdict in every repeat | n/a (one run per question) |
| Flagged / human-reviewed / changed by review | 8 / 0 / 0 |

## Pass rate by category

| Category | MCP |
|---|---|
| A | 3/3 (100.0 %) |
| B | 3/4 (75.0 %) |
| C | 1/1 (100.0 %) |
| D | 2/2 (100.0 %) |
| E | 3/3 (100.0 %) |
| F | 0/1 (0.0 %) |
| H | 2/2 (100.0 %) |

## Pass rate by difficulty

| Difficulty | MCP |
|---|---|
| challenging | 2/3 (66.7 %) |
| easy | 1/1 (100.0 %) |
| intermediate | 11/12 (91.7 %) |

## Pass rate by persona

| Persona | MCP |
|---|---|
| P1 | 1/2 (50.0 %) |
| P2 | 3/3 (100.0 %) |
| P4 | 1/1 (100.0 %) |
| P6 | 3/3 (100.0 %) |
| P7 | 3/4 (75.0 %) |
| P8 | 3/3 (100.0 %) |

## Pass rate by application family

| Application family | MCP |
|---|---|
| climate_risk | 3/3 (100.0 %) |
| public_policy_planning | 1/2 (50.0 %) |
| residential_community_solar | 3/3 (100.0 %) |
| solar_climate_reference | 4/5 (80.0 %) |
| utility_solar_developer | 2/2 (100.0 %) |
| warehouse_logistics | 1/1 (100.0 %) |

## Errors excluded from the rates

None.

Cells show passes / scored runs (pass rate); `+n err` counts runs that ended in an endpoint error. Category, difficulty, persona and application family come from the question bank and the persona index. Group rates rest on few questions and are indicative only.
