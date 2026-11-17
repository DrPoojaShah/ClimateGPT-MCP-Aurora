# Grader and evaluation improvements from the Campaign 1 human reviews

The partner asked that the human reviews be used to improve the grader and the evaluation set. This note groups the verdicts that people changed by cause and proposes one change for each. It uses Campaign 1 only. Campaign 2 was graded automatically and has no human review, so nothing here says whether Campaign 2 answers state their limits better.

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

## Limits

- The cause groups were assigned by reading the reviewers' notes; a second member should check them against `changed_verdicts.csv`.
- 20 cases are a small sample. They show where the grader missed things, not how often.
- The counts are Campaign 1 only (the two supporting examples come from the before sample) and describe the grader at that time.
