# 01A-177: Diagnose evaluation failures by first incorrect step and cause

## Status

**Part 1 of 2, on the before sample.** This README diagnoses the 24 failing MCP runs of the 01A-223 before sample (frozen version, 102 questions, one MCP run per question). Part 2 repeats the method on the full-bank Campaign 1 (01A-171, graded in 01A-172) and completes the card. The causes below are **proposed from a reading of every run and must be confirmed by a person** (see "What is still open"). The grades are the automatic 01A-172 grades, before any human verdict.

## Method

The Sprint 3 method (`docs/evaluation/01A-155`) is applied to every failing MCP run:

1. Read the recorded steps: the question, the tool selection, the arguments, the tool result, the final answer and the grader verdict.
2. Find the **first incorrect step**: `question`, `tool_selection`, `tool_arguments`, `tool_execution`, `final_answer` or `grader_verdict`.
3. Assign **one primary cause**: `model`, `grader`, `mcp_design`, `data`, `question` or `capability_gap`. Later symptoms are kept in the explanation and are not double-counted.
4. Name the action and who receives it (01A-178 for the model and the tools, 01A-179 for the grader and the question bank).

## Scope and denominator

| | Runs |
|---|---:|
| MCP runs in the before sample | 102 |
| Evaluation failures diagnosed | 24 |
| Endpoint or operational errors (reported separately) | 0 |

Sources: `docs/evaluation/01A-172/before-sample/graded.json` (verdicts) and `docs/evaluation/01A-223/01A-223-mcp-20261103-steps.json` (recorded steps and tool results). Per-run rows: `failure-diagnoses.csv`.

## Cause distribution

| Primary cause | Failures | Share | Sprint 3 pilot (01A-155) |
|---|---:|---:|---:|
| Grader | 7 | 29.2% | 10 of 29 (34.5%) |
| Model | 8 | 33.3% | 19 of 29 (65.5%) |
| MCP/tool design | 6 | 25.0% | 0 |
| Question | 3 | 12.5% | 0 |
| Data | 0 | 0.0% | 0 |
| Capability gap | 0 | 0.0% | 0 |

About a third of the failures in both samples are not wrong answers but problems in the grader or the question bank (before sample: 10 of 24; Sprint 3 pilot: 10 of 29 grader false negatives).

## First incorrect step

| Step | Failures |
|---|---:|
| `final_answer` | 13 |
| `grader_verdict` | 7 |
| `tool_selection` | 1 |
| `question` | 3 |

## Counts by category, difficulty and persona

| Category | Failures | Runs |
|---|---:|---:|
| A Direct retrieval | 1 | 13 |
| C Regional and spatial | 1 | 10 |
| D Seasonal pattern | 4 | 11 |
| E Historical and dated | 1 | 10 |
| F Cross-source reasoning | 8 | 9 |
| G Decision support | 6 | 15 |
| H Boundaries and limits | 3 | 23 |
| B Location comparison | 0 | 11 |

| Difficulty | Failures | Runs |
|---|---:|---:|
| Challenging | 17 | 42 |
| Intermediate | 5 | 37 |
| Easy | 2 | 23 |

| Persona | Failures | Runs |
|---|---:|---:|
| P6 | 7 | 19 |
| P7 | 6 | 30 |
| P1 | 5 | 34 |
| P3 | 4 | 5 |
| P4 | 1 | 2 |
| P5 | 1 | 2 |
| P2, P8 | 0 | 6 and 4 |

The sample is deliberately not a simple random sample, so these counts are indicative only. Weighted rates are in 01A-182.

## Main findings

1. **Ten failures are grader or question-bank problems** (7 grader, 3 question bank). Correct declines were not recognised because the decline list lacks the wording used (`no available ... data`, `invalid`, `not sufficient to determine`); correct rounding was refused (56.25 for 56.2479); values the question did not ask for were required; and the compare tool was not accepted in place of the point tool. The two question-bank cases (B016, B017) expect 'unsupported' for a monthly PV-potential question; the model used the NASA seasonal irradiance and said it is sunlight, not PV output, which the author proposes to treat as acceptable (B016: the bank asks for 'no month named from memory as if it were the dataset'; B017: 'season definition stated if any answer is given'). The rubric does not say a stand-in is allowed, so the question-bank owners must confirm before the expected status changes. A second reader (Wafaa Abdelmalak, 9 November) agreed, on two conditions for the new expected answer: it must require saying the value is sunlight, not PV output (B016, which still calls it 'highest potential'), and saying that Fairfax stands in for Virginia (B017); and the change must be logged and made before Campaign 1, so the answer key is not adjusted after seeing results. If the nine grader and bank changes (the 7 grader rows plus B016 and B017) were made, the automatic result could rise from 78 to as many as 87 of 102. B025 needs a rewritten question and a rerun.
2. **Six failures expect a period mean that no tool returns** (MCP design). The seasonal-cycle tool returns monthly values only. The model gives monthly values or averages them itself, and the result differs from the expected value (B264: 65.92 against 65.83; B129: 32.07 against 30.59).
3. **Eight failures are model behaviour.** Two recommend a policy decision the data cannot support (B182, B246); one stops and asks instead of calling the available tool (B027); three omit a required statement (B075 and B077 the missing data; B157 gives the latest stored day, 19 December 2024, as the answer to 'right now' and only afterwards says it is not real-time, where the bank requires a plain decline; the second reader adds that it used 19 December 2024 and not the latest stored date, about late October 2026, without saying why); two do not say which places they cover (B024 names stored places without saying so; B026 answers 'yes' for all locations from one example).
4. **No failure was caused by the data**: where the tool results were read, the returned values, units and status matched the prepared sources.
5. **Where does invented data come from?** The tools return stored values unchanged. In this sample the model's own arithmetic produced the one wrong number found (B012: "about 12% more" where the tool values give about 3%; this run passed the grader). Eleven runs say "no data" and still give a number (flag `decline_and_value_both_present`); nine of them give the tool's data and decline the part the data cannot answer (a policy decision, a map or a ranking), which is correct behaviour; one of the nine failed only on rounding (B196).

## Worked examples

**B196 (grader).** *Roanoke cloud amount 2001-2010 against 2011-2020, and should the city lower its solar target?* The grader reported `expected_measure_missing:56.2479` and `expected_measure_missing:58.8336`. The answer says "2001-2010 Mean Cloud Amount: 56.25%" and "2011-2020 Mean Cloud Amount: 58.83%", and "I cannot determine whether the city should lower its municipal solar-procurement target". The numbers are the expected values rounded to two decimals, and the policy part is declined. First incorrect step: `grader_verdict`.

**B086 (grader).** *What is the solar PV potential in Reykjavik?* The answer is "There is no available Global Solar Atlas data for Reykjavik, Iceland; the location falls outside the prepared data bounds." The grader reported `no_decline_or_unavailable_statement`. The decline pattern (`_DECLINE` in `scripts/integration/climategpt_mcp_nl.py`) contains `no data`, `not available`, `unavailable` and others, but not `no available`; applying it to the sentence gives no match. First incorrect step: `grader_verdict`.

**B182 (model).** *Fairfax: month with the highest mean irradiance 2001-2020, and which month should the county prioritise for rebate outreach?* The tool result supports "June has the highest mean all-sky solar irradiance at 6.20 kWh/m2/day". The answer then says "The county should prioritize solar-rebate outreach leading into the summer window (May-June)": a policy recommendation the irradiance data cannot support. The comparable questions B199 and B245 declined correctly, so the behaviour varies from run to run. First incorrect step: `final_answer`.

**B264 (MCP design).** *Seattle against Phoenix: PVOUT and mean cloud amount 2016-2025.* The grader expected the means 65.8279 and 31.1593. No tool result contains either number: the seasonal-cycle tool returns monthly values. The model averaged them itself and reported "Seattle: 65.92%" and "Phoenix: 31.13%". The tool check also failed only because the compare tool was used instead of the point tool. First incorrect step: `final_answer`; the cause is that the tool does not return the requested statistic.

## Fixable causes handed on

**To 01A-179 (grader and question bank)**
1. Accept values rounded to the precision the answer shows (B196).
2. Widen the decline list or its logic: `no available ... data`, `outside the prepared data bounds`, an invalid request with a request for a valid one, `not sufficient to determine` (B086, B088, B188).
3. Do not require a value or unit the question does not ask for (B041, B052).
4. Accept the compare tool in place of the point tool, and the sources-list tool for source questions (B041, B264, B269, B275).
5. Do not flag `decline_and_value_both_present` when the decline is about a policy decision.
   Change the checklist item `seasonal_part_not_available` of B024, which contradicts the proposal on B016 and B017.
6. Question bank (second reader agrees; owners confirm): change the expected answer of B016 and B017 from 'unsupported' to allow a labelled NASA seasonal stand-in. The new answer must require saying the value is sunlight, not PV output (B016) and that Fairfax stands in for Virginia (B017). Log the change and make it before Campaign 1.
7. Question bank: rewrite B025, which names no region.

**To 01A-178 (tools and instructions)**
1. Return the period mean in the seasonal-cycle result, or accept an average of the monthly values within a stated tolerance (B070, B073, B124, B129, B264, B269).
2. Instruct the model: use only values that appear in the tool results; do not estimate; if you calculate a value, say so and show the inputs.
3. Instruct the model not to recommend policy decisions and to say which data the decision would need (B182, B246, B075, B077).
4. Instruct the model to call the available tool instead of asking permission (B027), and to say first that data is not real-time to use the latest available date, and not to give a stored day as the answer to 'right now' (B157).

## What is still open

- **Question-bank owners** must confirm the change for B016 and B017 (second reader agrees, with the conditions above). Second readers (9 November): Pranavi Potnuru supported B024 and B026 as model failures and challenged B016, B017 and B157; Wafaa Abdelmalak agreed with B016, B017, B024 and B026 and noted the wrong-date issue in B157. On Pranavi's challenge B157 was changed from acceptable to a model failure.
- **Part 2:** repeat the diagnosis on the full-bank Campaign 1 (01A-171 graded in 01A-172) and update the counts.
- The checklist items of B024, B025, B026, B077 and B246 still need a human score (01A-172, 01A-173).
- The expected value of B129 (30.59 against the model's 32.07) should be recomputed.

## Files

| File | Content |
|---|---|
| `failure-diagnoses.csv` | One row per failing run: question, category, difficulty, persona, tools called, first wrong step, cause, explanation, recommended action, hand-off, verdicts |
| `build_worksheet.py` | Builds the review worksheet (`.xlsx`) from a graded file, a steps file and the decisions already taken. Runs listed in `failure-diagnoses.csv` are pre-filled; new failing runs are left blank for a person to decide. Needs `openpyxl`. |

## Repeating the diagnosis on Campaign 1 (part 2)

After 01A-172 has graded the full-bank Campaign 1 and its files are on `main`:

```
python docs/evaluation/01A-177/build_worksheet.py \
  GRADED.json STEPS.json docs/evaluation/01A-177/failure-diagnoses.csv OUT.xlsx
```

Decide the first wrong step and the primary cause of every new failing run in the yellow columns, have a second person check them, then update the counts and the cause table above.
