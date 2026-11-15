# Campaign 1 results from the final verdicts (card 01A-182)

Source: `docs/evaluation/01A-172/campaign1/graded.json`; grading version 01A-172.4. Verdict used: `final`: the verdict of a review sheet where a person (or a model draft checked by the reviewer) decided, the verdict on which both AI graders agree where no sheet holds the run (638 runs; it replaces only the answer verdict), and otherwise the automatic verdict.

## Sanity check: what the final verdicts rest on

| Mode | Runs | Final from a person | Final from a model draft checked by a person (part 1) | Final from the two AI graders (both agree) | Final automatic | Not decided |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 831 | 16 | 10 | 343 | 462 | 0 |
| mcp | 831 | 43 | 33 | 295 | 460 | 0 |

Runs of part 1 carry the final source `human_model_drafted` in graded.json: a language model drafted the verdict and the reviewer checked it, so they are counted apart from the runs a person scored.

(Source values found: ['ai_agreed', 'automatic', 'human', 'human_model_drafted'])

## Overall (277 questions x 3 repeats per mode)

The interval resamples the 277 questions (their three repeats stay together), because the repeats of one question mostly agree; counting the 831 runs as independent would give a narrower interval than the real uncertainty.

| Mode | Overall pass | Answer pass | Tool pass (MCP only) | Questions passing by majority of repeats | 95% interval of the overall pass rate (resampling questions) |
|---|---|---|---|---|---|
| baseline | 137/831 (16.5%) | 137/831 (16.5%) | n/a | 45 of 277 (16.2%) | 12.4% to 20.8% |
| mcp | 663/831 (79.8%) | 668/831 (80.4%) | 806/831 (97.0%) | 225 of 277 (81.2%) | 75.7% to 83.8% |

## By category

| Category | Baseline | MCP | Gain (points) |
|---|---|---|---:|
| A | 0/114 (0.0%) | 113/114 (99.1%) | +99.1 |
| B | 2/93 (2.2%) | 91/93 (97.8%) | +95.7 |
| C | 6/78 (7.7%) | 57/78 (73.1%) | +65.4 |
| D | 7/96 (7.3%) | 79/96 (82.3%) | +75.0 |
| E | 2/90 (2.2%) | 57/90 (63.3%) | +61.1 |
| F | 1/81 (1.2%) | 61/81 (75.3%) | +74.1 |
| G | 0/126 (0.0%) | 62/126 (49.2%) | +49.2 |
| H | 119/153 (77.8%) | 143/153 (93.5%) | +15.7 |

## By difficulty

| Difficulty | Baseline | MCP | Gain (points) |
|---|---|---|---:|
| challenging | 17/342 (5.0%) | 207/342 (60.5%) | +55.6 |
| easy | 97/222 (43.7%) | 210/222 (94.6%) | +50.9 |
| intermediate | 23/267 (8.6%) | 246/267 (92.1%) | +83.5 |

## By persona

| Persona | Baseline | MCP | Gain (points) |
|---|---|---|---:|
| P1 | 20/291 (6.9%) | 212/291 (72.9%) | +66.0 |
| P2 | 16/66 (24.2%) | 56/66 (84.8%) | +60.6 |
| P3 | 15/33 (45.5%) | 20/33 (60.6%) | +15.2 |
| P4 | 12/36 (33.3%) | 25/36 (69.4%) | +36.1 |
| P5 | 12/27 (44.4%) | 17/27 (63.0%) | +18.5 |
| P6 | 6/138 (4.3%) | 118/138 (85.5%) | +81.2 |
| P7 | 46/207 (22.2%) | 187/207 (90.3%) | +68.1 |
| P8 | 10/33 (30.3%) | 28/33 (84.8%) | +54.5 |

## Spread across the three repeats (overall, answer and tool pass rate)

| Mode | Measure | Repeat 1 | Repeat 2 | Repeat 3 | Range (points) |
|---|---|---|---|---|---:|
| baseline | overall | 45/277 (16.2%) | 45/277 (16.2%) | 47/277 (17.0%) | 0.7 |
| baseline | answer | 45/277 (16.2%) | 45/277 (16.2%) | 47/277 (17.0%) | 0.7 |
| mcp | overall | 218/277 (78.7%) | 223/277 (80.5%) | 222/277 (80.1%) | 1.8 |
| mcp | answer | 220/277 (79.4%) | 224/277 (80.9%) | 224/277 (80.9%) | 1.4 |
| mcp | tool | 268/277 (96.8%) | 266/277 (96.0%) | 272/277 (98.2%) | 2.2 |

## Consistency per question (three repeats)

| Mode | All pass | Mixed | All fail | Questions |
|---|---:|---:|---:|---:|
| baseline | 36 | 20 | 221 | 277 |
| mcp | 190 | 58 | 29 | 277 |

## Paired test, baseline against MCP (exact McNemar, majority of three repeats per question)

| Questions | Baseline passes only | MCP passes only | p-value |
|---|---:|---:|---:|
| all 277 | 4 | 184 | 2.63e-49 |
| the 102 paired | 0 | 76 | 2.65e-23 |

## Before and after on the same 102 questions (accuracy)

The before sample has one repeat of each question (102 runs per mode); Campaign 1 has three (306 runs per mode). The question bank changed in four rows between the freezes (B016, B017, B024, B025).

| Mode | Measure | Before sample (102 runs) | Campaign 1, same 102 questions (306 runs) |
|---|---|---|---|
| baseline | overall pass | 21/102 (20.6%) | 48/306 (15.7%) |
| baseline | answer pass | 21/102 (20.6%) | 48/306 (15.7%) |
| mcp | overall pass | 78/102 (76.5%) | 260/306 (85.0%) |
| mcp | answer pass | 78/102 (76.5%) | 262/306 (85.6%) |
| mcp | tool pass | 97/102 (95.1%) | 298/306 (97.4%) |

Like for like: the automatic verdicts on both sides (the before sample has no review applied to its graded file yet, so this is the comparison that does not mix grading methods).

| Mode | Measure | Before sample, automatic (102 runs) | Campaign 1, same 102 questions, automatic (306 runs) |
|---|---|---|---|
| baseline | overall pass | 21/102 (20.6%) | 64/306 (20.9%) |
| mcp | overall pass | 78/102 (76.5%) | 258/306 (84.3%) |
| mcp | tool pass | 97/102 (95.1%) | 298/306 (97.4%) |

## Errors, declining, and cut answers

| Mode | Endpoint errors | Cut at the 2,048-token limit | Final answer cut | Pass rate without runs whose final answer was cut |
|---|---:|---:|---:|---|
| baseline | 0 | 65 | 63 | 135/768 (17.6%) |
| mcp | 0 | 5 | 5 | 663/826 (80.3%) |

Questions whose expected answer is a refusal (expected status `unsupported`): pass rate means the model declined correctly.

| Mode | Pass rate on refusal questions | Pass rate on answerable questions |
|---|---|---|
| baseline | 116/144 (80.6%) | 21/687 (3.1%) |
| mcp | 128/144 (88.9%) | 535/687 (77.9%) |

