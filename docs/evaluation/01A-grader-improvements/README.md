# Grader and evaluation improvements from the Campaign 1 human reviews

The partner asked that the human reviews be used to improve the grader and the evaluation set. This note groups the verdicts that people changed by cause and proposes one change for each. Patterns 1 to 7 use Campaign 1 only. Campaign 2 was graded automatically and has no human review, so nothing here says whether Campaign 2 answers state their limits better. A last section compares the automatic tool failures of the two campaigns (patterns 8 and 9).

## Where the human-review data is

| What | Path |
|---|---|
| Every run with automatic, AI and review verdicts, and the final verdict (`final.source` is `human`, `human_model_drafted`, `ai_agreed` or `automatic`) | `docs/evaluation/01A-172/campaign1/graded.json` |
| Review sheets (parts 1 to 3) | `docs/evaluation/01A-172/campaign1/review/review-2-part1.csv`, `review-2-part2.csv`, `review-2-part3.csv`, assignment in `review-parts.csv` |
| Flagged runs sent for review (740) | `docs/evaluation/01A-172/campaign1/flagged-review.csv` |
| Campaign 1 blind sample, two scorings, agreement | `docs/evaluation/01A-172/campaign1/blind-sample.csv`, `blind-sample-second.csv`, `agreement-second-review.json` |
| Second review of the earlier before sample (reviewer disagreements) | `docs/evaluation/01A-172/before-sample/second-review-agreement.md`; narrative in `docs/evaluation/01A-173/README.md` |
| AI graders and spot-checks | `docs/evaluation/01A-172/campaign1/ai-graders/` |
| The 20 verdicts people changed, with notes and cause group (this note) | `changed_verdicts.csv`, `cause_summary.json` |

Reproduce: `python3 -I docs/evaluation/01A-grader-improvements/inputs/extract_changed_verdicts.py` from the repository root.

## What changed

People scored 59 flagged runs. They changed 20 automatic answer verdicts: 17 pass to fail and 3 fail to pass (3 baseline runs, 17 MCP runs). 16 of the 20 had been graded by the key-facts checklist and 4 by the runner. A reviewer also checked 43 model-drafted verdicts (`final.source` is `human_model_drafted`); those changed 9 more (5 pass to fail, 4 fail to pass) and are not grouped in this note. The AI-agreed verdicts changed another 125 (93 pass to fail, 32 fail to pass), so 154 answer verdicts changed in all.

## Failure patterns, proposed changes and status

Status means: planned (to do in the remaining sprint if time allows) or future work (for a later team or the partner). Nothing in this table is done yet.

| # | Pattern | Cases (question and repeat) | Proposed change | Status |
|---|---|---|---|---|
| 1 | The answer is plausible but misses a limit or decision criterion the question requires (crop, soil and water data unavailable; roof suitability and shading; grid and land limits; ownership and community criteria; 2026 incomplete) | 7: B077 r2, B090 r2, B112 r3, B127 r1, B212 r1, B214 r2, B216 r3 | Make the required-limit checklist item blocking, so a numerically correct answer without the limit cannot pass: in B077, B112 and B127 the checklist already had the limit item (scored 1, 0 and 0) and the answer still passed on the 0.75 ratio. For the other cases add the item. Reword the criteria to list the limit explicitly. | planned |
| 2 | The 5% comparison threshold is applied to a point-versus-area comparison, which the expected answer forbids | 3: B215 r1, B217 r1, B217 r3 | Add a grader rule: the 5% threshold applies only point to point; an answer that applies it to a point against an area fails. | planned |
| 3 | A required value, count, percentage or ordering is missing or wrong | 4: B140 r1, B220 r1, B220 r3, B243 r3 | Turn each required number into its own numeric checklist item with a tolerance (for example the bounding-box coverage percentage, the three PVOUT values, the rank order). Let a failed runner order check block a checklist pass: for B220 r1 and r3 the runner's check (`places_not_in_expected_order`) already failed and the checklist pass overrode it. | planned |
| 4 | Unsupported or incorrect added content: invented ranges, wrong arithmetic, a cause speculated from a ranking | 3: B010 r3, B083 r2, B249 r2 | Grader check that every number in the answer traces to a tool result or the question, and a recomputation check for derived figures; flag causal wording not supported by the tool result. | future work |
| 5 | The grader was too strict and failed a correct answer (checklist items the criterion does not ask for, with checklist and runner disagreeing in two of the three) | 3: B024 r2, B070 r3, B072 r1 | Make checklist items that the criterion does not ask for non-blocking (B072: the two values; B070: naming each source, a judgement call; B024: `asks_for_candidates`); send checklist-versus-runner disagreements to the AI graders before a person. | planned |
| 6 | The criterion cannot be machine-checked, so a person is needed (85 of the 125 AI-agreed changes carry this flag) | 85 runs flagged `criterion_needs_human_review` | Reword the criteria into separately checkable elements and add extra questions for each limit type in patterns 1 to 3, in category G, where 14 of the 20 verdicts people changed fall, and in D and E, where 64 of the 85 flagged AI-agreed changes fall. | future work |
| 7 | The model does not state limits unprompted (supports pattern 1) | same cases as pattern 1 | Add one instruction to the MCP system prompt: say what the data do not cover when the question asks for a decision. This changes the model configuration, so it would need a new campaign. | future work |

Supporting examples from the second review of the earlier before sample (`docs/evaluation/01A-173/README.md`, not Campaign 1): B041 was failed for a missing PVOUT unit the criterion does not ask for (pattern 5), and B148 was passed without twelve monthly means (pattern 3).

## Tool failures in Campaign 2 (automatic verdicts, no human review)

The tool verdict is automatic in both campaigns. Campaign 2 had more tool failures than Campaign 1 (script: `inputs/tool_failures.py`; output: `tool_failures.csv`, `tool_failures_summary.json`).

| | Campaign 1 | Campaign 2 |
|---|---|---|
| Runs with a tool failure (831 MCP runs each) | 25 (tool pass 97.0%) | 34 (tool pass 95.9%) |
| Runs failing in both campaigns | 9 | 9 |
| Runs failing only in this campaign | 16 | 25 |
| Tool-round limit exceeded | 10 | 10 |
| Expected tool not called | 15 | 18 |
| A tool name that does not exist was called | 0 | 6 |

Most of the change is churn: 16 runs that failed in Campaign 1 passed in Campaign 2 and 25 runs went the other way. The model is not deterministic, so part of this is run-to-run variation.

The one new cause is a tool name that does not exist. In 6 runs (B073 r2, B105 r3, B115 r2, B153 r2, B268 r2, B273 r3) the model called `compare_global_solar_atlas_pv_power_potential_at_location` (3 times), `get_global_solar_atlas_pv_power_potential_at_location` (2, "annual" missing), `calculate`, a wrong-case `get_nasa_POWER_seasonal_cycle_at_location` and `get_nasa_POWER_daily_solar_and_weather_at_location`, and a cut-off `get_n`. Campaign 1 had none. Campaign 2 shortened the tool descriptions; that may make the model guess names more often, but these data do not show it. The `get_global_solar_atlas_annual_pv_power_potential_area_mean` tool was also not called in 5 runs, against 2.

| # | Pattern | Cases | Proposed change | Status |
|---|---|---|---|---|
| 8 | The model calls a tool name that does not exist | 6 runs in Campaign 2 (B073 r2, B105 r3, B115 r2, B153 r2, B268 r2, B273 r3), 0 in Campaign 1 | When an unknown name is called, return an error that lists the seven valid names so the model can correct itself in the next round (needs a new run); add the exact tool names to the system prompt or the descriptions. Report near-miss names separately in the grader. | future work |
| 9 | The expected tool is not called | 18 runs in Campaign 2, 15 in Campaign 1; for example the area-mean tool in B008 r1, B008 r2, B234 r1, B234 r2, B234 r3 in Campaign 2 (5) against B008 r2, B052 r3 in Campaign 1 (2), and the seasonal-cycle tool in B272 r1 and r3 (Campaign 2) and B267 r1, r2, r3 (both campaigns) | Make the area-mean tool's description say when to use it instead of the point tool; say in the compare-periods description that it is for two periods and that the mean of a single period comes from the seasonal-cycle tool (`summary.mean_daily_over_period`); add questions that need it. | future work |

Example for pattern 9, B272 (category F, challenging): "Rank Charlottesville, Roanoke and Blacksburg by long-term GSA PVOUT, then compare their mean NASA POWER all-sky irradiance over 2016 to 2025."

| | Campaign 1 | Campaign 2 |
|---|---|---|
| Passes out of 3 (automatic) | 3 | 0 |
| NASA tool chosen | seasonal-cycle in all 3 runs | compare-periods in r1 and r3; seasonal-cycle in r2 |
| Tool calls per run | 5, 6, 6 | 9, 12, 6 |
| Median run time | 19.7 s | 29.5 s |

In r1 and r3 the tool verdict failed with `expected_tool_not_called:get_nasa_power_seasonal_cycle_at_location`: the compare-periods tool is built for two periods, and the three irradiance means (4.176, 4.187, 4.285 kWh/m2/day) were not in the answer; r3 said it could not give a single mean. In r2 the model called the right tools and gave all six values, but it called the same tools twice (12 tool calls) and lost two checklist items (the PVOUT tie and that Roanoke leads in irradiance); a person should read that answer. The two NASA tool descriptions are about 25% shorter in Campaign 2 (868 against 1,172 characters, and 888 against 1,173), which may make the choice harder, but one question with three runs does not show it. The model is not deterministic, so part of the difference may be run-to-run variation.

## Limits

- The cause groups were assigned by reading the reviewers' notes; a second member should check them against `changed_verdicts.csv`.
- 20 cases are a small sample. They show where the grader missed things, not how often.
- Patterns 1 to 7 use Campaign 1 only (the two supporting examples come from the before sample) and describe the grader at that time. The tool-failure section compares Campaign 2 with Campaign 1; the tool verdicts are automatic in both campaigns and were not reviewed by a person.
