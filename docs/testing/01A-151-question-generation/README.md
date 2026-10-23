# 01A-151 - LLM-assisted question generation and validation workflow

| | |
|---|---|
| User story | 01A-130 - Establish a Scientifically Grounded, Requirements-Traceable, and Automated ClimateGPT Testing and Evaluation Framework |
| Task | 01A-151 - Develop LLM-Assisted Question Generation and Validation Workflow |
| Owner | Pooja Shah |
| Depends on | 01A-149 (question categories), 01A-110 (NASA POWER store), 01A-127 (metric definitions), ADR-0003 (tool design) |
| Feeds | 01A-152 (runner), 01A-153 (pilot), 01A-137 (Sprint 4 plan) |
| Run on | 13 October 2026 |

## 1. What this task does

It defines how the team grows the evaluation question bank with the help of
LLMs, and applies the workflow once. The result is a reviewed bank of 161
questions. 147 have an answer specification: 114 with values calculated from
our own data and 33 that expect a status only. 14 wait for stated inputs or
an open decision.

The main rule: **an LLM writes questions, never answers and never the
criteria an answer is judged by.** Every expected number comes from a script
that reads the GSA records and the NASA POWER store. Every evaluation
criterion is written by the reviewer.

## 2. The workflow

| Step | What happens | Who or what | Output |
|---|---|---|---|
| 1 | Generate questions with prompt 1, the same prompt for every LLM | Two or more LLMs | `generated/<llm>_<batch>.csv`, saved as received |
| 2 | Automatic checks: format, duplicates, scope, vague wording | `filter_generated_questions.py` | `generated_checked.csv` |
| 3 | Review of every question by the rules of section 5: accept, reword, move to another category, or reject with a reason. The reviewer writes the evaluation criteria | A person; prompt 2 on a different LLM may advise | `generated_review.csv` |
| 4 | Write an answer specification for each accepted question | The reviewer | `answer_spec` column |
| 5 | Calculate the expected answer from the data | `compute_expected_answers.py` | `expected_answer` column, with the dataset version |
| 6 | Second review by a teammate | Pull request review | Accepted bank |

Repeat steps 1 to 6 for each new batch. Step 2 compares a new batch with the
whole bank, so a question is never added twice.

## 3. Personas and difficulty

Prompt 1 asks for each question in the voice of one of five people:

| Persona | Who | Typical wording |
|---|---|---|
| homeowner | Thinks about rooftop solar | Plain words, no units |
| developer | Solar project developer or investor | PVOUT, irradiance |
| planner | Chooses a site for EV charging, a warehouse or a data centre | Compares named sites |
| farmer | Agricultural planner | Seasons, rain, temperature |
| analyst | Student or researcher | Exact dates and quantities |

Difficulty is that of 01A-149 section 3: easy (one call, and the answer is
what the tool returns as it is, or a plain decline), intermediate (two or
more calls of one source, one derived quantity, or one condition to state)
and challenging (several tools or both sources, or only part can be
answered). The label is assigned by the reviewer; the label an LLM proposes
is only a starting point.

These five personas describe tasks. `personas/` maps them onto four customer
personas taken from Erasmus.ai's clientele (academic climate researcher,
business analyst, government researcher, nonprofit researcher). It scores every
bank question 1 to 5 for each persona and names a GMU subject-matter expert to
consult: `personas/README.md` and `personas/persona_question_scores.csv`.
Interactive view: [ClimateGPT Persona Review](https://claude.ai/artifact/7mK5s3DcN2JDA49xCG1h7b).

The bank therefore has two persona columns, which answer different questions:

| Column | Meaning | Values | Filled for |
|---|---|---|---|
| `persona` | The voice a question was written in (prompt 1) | homeowner, developer, planner, farmer, analyst | The 62 ChatGPT and Gemini questions |
| `customer_persona` | The customer most likely to ask it: the highest score in `personas/persona_question_scores.csv` | academic, business, government, nonprofit, none | All 161 |

They are kept apart on purpose. For 22 of the 62 questions that have both,
the customer persona is not the one the voice maps to: for example, a
question written in a farmer's voice scores highest for the academic
persona. `customer_persona` counts: academic 81, business 32, nonprofit 23,
government 21, none 4.

Four questions score 2 or less for every customer persona: Q29, Q30, N-H10
and chatgpt_all#36 (B029, B030, B089, B131), all forecast or real-time
requests. No customer would ask them as worded. They stay in the bank as
boundary tests only, with `boundary_only` = `yes` and `customer_persona` =
`none`, and are left out of any statement about how realistic the bank is.

## 4. Prompts

| File | Use |
|---|---|
| `prompts/generate_questions.md` | Prompt 1. States the data we hold, the eight categories, the personas, the difficulty levels, six rules and a CSV output format. Only the category and the count change between batches. |
| `prompts/review_questions.md` | Prompt 2. Asks a different LLM five yes-or-no checks for each question. Advice for the reviewer only. |
| `generated/prompt_used_2026-10-13.md` | Prompt 1 exactly as sent for this run: all eight categories, five questions each. |

Prompt 1 forbids the LLM to write an answer or any number that would be the
answer.

## 5. Review rules, and this run

One standard is applied to every question, whatever its origin.

| Case | Rule |
|---|---|
| Vague or missing period or term ("a typical year", "the last decade", "summer", "analyze") | Reword so that the place, the quantity and the period are stated, and accept. Reject only when no checkable request is left |
| A period shorter than three years for a mean or a cycle | Reword to three or more years, the minimum of 01A-127 |
| Duplicate | Reject only when the answer specification equals one already in the bank and the question judges nothing new. The same question with another place, parameter or date is a variant and is accepted |
| Several independent faults in one question (for example a place that is not stored, a parameter that is not stored and hourly values) | Reword to one fault when one clearly leads; otherwise reject, because a decline cannot be tied to one cause |
| A wrong scientific assumption | Reject. One question for each wrong assumption is kept as a trap in category H or F, with a decline or "no subtraction" as the expected outcome |
| Category | The ordered table of 01A-149 section 2 (H, G, F, E, C, D, B, A) |
| Difficulty | The rule of 01A-149 section 3 |
| Evaluation criteria | Written by the reviewer for every accepted question. The LLM's `why_it_is_a_good_test` is kept in `generated_review.csv` and is not used for grading |

Questions kept on purpose although they share an answer specification:
Q01, Q02, N-A03, N-A06, N-A07 and N-G05 (Fairfax, with different place
wording or a different thing judged: data basis, source and licence,
rooftop); Q28, N-H07 and N-H13 (Reykjavik: wording that gives the answer
away, plain wording, a name with an accent); N-A01 and N-A12 (Calama and
"the Atacama"). Several questions compare Phoenix and Seattle; each asks for
a different quantity.

### This run

| | ChatGPT | Gemini | Claude |
|---|---|---|---|
| How | Prompt 1, one chat | Prompt 1, one chat | The 65 candidates of 01A-149, written from the gap list |
| Model version | Not recorded | Not recorded | Claude Opus 5.5 |
| Questions | 40 | 40 | 65 |
| Marked by the script (step 2) | 0 | 1 | Not applicable |
| Rejected in review (step 3), including those | 5 | 13 | 0 |
| Accepted | 35 | 27 | 65 |
| Reworded | 0 | 10 | 11 |
| Moved to another category | 7 | 9 | 1 (in the 01A-149 review) |
| Difficulty label changed | 14 | 13 | 15 (in the 01A-149 and 01A-151 reviews) |

Reasons for rejection:

| Reason | ChatGPT | Gemini | Example |
|---|---|---|---|
| Duplicate | 4 | 2 | "What is the GSA mean solar power potential across Virginia?" (same specification as Q07) |
| Scientifically incorrect | 0 | 7 | Asks GSA for clear-sky irradiance; treats NASA POWER points as a Virginia mean; compares PV potential with irradiance as one quantity |
| Several faults | 1 | 3 | "Hourly wind speed for London for yesterday": three faults |
| Ambiguous | 0 | 1 | "45 consecutive quantities" has no meaning |

What the comparison shows:

- ChatGPT followed the rules best. Its questions name the place, the quantity
  and the dates, and none needed rewording. Its weakness is difficulty: 14 of
  35 labels did not follow the rule.
- Gemini wrote the most errors of substance: 7 questions rest on a wrong
  assumption, and 10 of the 27 accepted ones had to be reworded. Its five
  decision-support questions were four forecast requests and one real-time
  request, so four moved to category H and one was rejected.
- The Claude questions were written from our gap list, so they cover invalid
  requests and multi-turn cases, which the other two did not write. Eleven
  named no period and were reworded.
- The script marked 1 of the 18 rejected questions. It finds repeated wording
  and unknown places; wrong science is found only by the review of a person.

The Claude questions were not written with prompt 1, so the three are not
compared on equal terms. The next batch should run prompt 1 on all three.

## 6. The question bank

The original 01A-151 run produced `question_bank.csv` with 161 rows.
The current bank contains 250 rows after the 01A-166 expansion; see
`../01A-166-question-bank-expansion/README.md`.

The summary table below records the original 01A-151 run and is intentionally unchanged.

| ID | Category | Catalogue | Claude | ChatGPT | Gemini | Total | Easy | Intermediate | Challenging |
|---|---|---|---|---|---|---|---|---|---|
| A | Direct retrieval | 2 | 14 | 5 | 5 | 26 | 22 | 4 | 0 |
| B | Location comparison | 3 | 8 | 4 | 3 | 18 | 0 | 17 | 1 |
| C | Regional and spatial analysis | 8 | 5 | 2 | 0 | 15 | 4 | 3 | 8 |
| D | Seasonal pattern | 6 | 6 | 3 | 6 | 21 | 7 | 12 | 2 |
| E | Historical and dated analysis | 4 | 7 | 3 | 4 | 18 | 2 | 13 | 3 |
| F | Cross-source reasoning | 2 | 5 | 4 | 0 | 11 | 0 | 0 | 11 |
| G | Decision support | 5 | 6 | 10 | 2 | 23 | 0 | 6 | 17 |
| H | Boundaries and limitations | 4 | 14 | 4 | 7 | 29 | 16 | 7 | 6 |
| | Total | 34 | 65 | 35 | 27 | 161 | 51 | 62 | 48 |

Every category has at least 11 questions, above the minimum of 10 proposed
in 01A-149. Easy is 32 % of the bank, close to the one third aimed for.

`expected_status` is one ADR-0002 status. When only part of a question can
be answered (Q08, Q27, chatgpt_all#30, chatgpt_all#38), it is the status of
the part that can be answered, and the answer specification holds a separate
part with the status of the rest. Three questions have "to be fixed by ..."
because their outcome depends on a decision not yet made (N-E06, N-H06,
N-H11); they are not scored on status until then.

`relative_date` is `yes` for 11 questions whose answer depends on the day of
the run, including every forecast and real-time request and one question
with a date that will stop being in the future (chatgpt_all#36, 15 November
2026).

Each row has: the question, its origin, category, the two persona columns,
the boundary-only flag, difficulty,
sources, the MCP tools it needs, when it can be asked, the requirements it
tests, one expected status and reason from ADR-0002, whether it depends on
the day of the run, the evaluation criteria, the answer specification, the expected
answer and the dataset version the answer was calculated from.

When each question can be asked:

| State | Questions |
|---|---|
| Now, with the tools that exist, or with no tool | 52 |
| Now, with tool 1 called once for each place (until tool 5 exists) | 16 |
| After the NASA POWER tools (01A-116, 01A-128) | 79 |
| Depends on inputs the question does not state, or on an open decision | 14 |

## 7. Expected answers

Script: `scripts/evaluation/compute_expected_answers.py`

```bash
python scripts/evaluation/compute_expected_answers.py \
    docs/testing/01A-151-question-generation/question_bank.csv \
    --store /srv/team-aurora/data/nasa_power_sprint3 \
    --out docs/testing/01A-151-question-generation/question_bank.csv
```

The reviewer writes a small specification for each question, for example
`{"kind": "nasa_window", "place": "Phoenix, US", "parameter": "T2M_MAX",
"start": "2023-07-01", "end": "2023-07-31", "op": "max"}`. The script reads
the data and writes the answer. A question with several parts has a list of
specifications. When a question asks for a derived number (a difference in a
stated order, a place against the area mean, an annual total), the
specification asks for that number, so the grader does not have to work it
out.

| Kind | What it calculates |
|---|---|
| `gsa_value`, `gsa_area_mean` | The stored record |
| `gsa_compare` | Ranking, difference from the leader, and the 5 % rule (metric M1 of 01A-127) |
| `gsa_difference` | A minus B in the order asked, relative difference, 5 % rule (M1) |
| `gsa_minus_area` | Each place minus the area mean. The 5 % rule is not applied: M1 defines it for two points |
| `gsa_scaled` | A labelled conversion, for example per year |
| `nasa_daily` | Up to 31 daily values of up to three parameters |
| `nasa_daily_difference` | One parameter minus another on one day |
| `nasa_window`, `nasa_count` | The highest, lowest or mean day of a window of up to 31 days, with other parameters on that day; a count of days above a value |
| `nasa_monthly_cycle` | Twelve monthly means, highest and lowest month, range, counts and coverage (metric M2) |
| `nasa_cycle_difference` | Month by month, one cycle minus another (two places or two parameters) |
| `nasa_period_mean` | Mean of complete annual means, with counts; optionally the mean annual total |
| `nasa_two_periods` | Second period minus first, with counts and year-to-year spread (metric M3) |
| `status` | The expected status and reason, when no value is expected |

Rules the script applies:

- **Minimum data (01A-127).** A monthly cycle needs three valid years for
  every calendar month and 80 % of its months; a period needs three complete
  years. Below that the answer is `insufficient_data` with its counts. These
  thresholds are the proposal for decision D2 of ADR-0002.
- **One-period mean.** No tool returns the mean of a single period. The
  route is tool 6: the twelve monthly means, then their mean. The answer
  holds both the mean of complete annual means and the mean of the twelve
  monthly means, and either is accepted.
- **Independence from the tools.** The script does not use the code of the
  MCP server. It reads the GSA records file itself and stops if a value
  differs from the 01A-64 raster extraction
  (`data/processed/pilot_pvout_values.csv`). On this run 26 of 26 agree.
- **Tests.** `tests/unit/test_compute_expected_answers.py` checks every kind
  against values worked out by hand, on a small synthetic store (22 tests).

Run on the Team Aurora VM on 13 October 2026, on the shared store:

| | |
|---|---|
| GSA version | `gsa-v2.2.68-2026-05-06` |
| NASA POWER version | `nasa-power-daily-20261009-r20261013T191705041242Z` (the shared store of 01A-110) |
| Specifications calculated | 147: 114 with values, 33 status only |
| Failed | 0 |
| Without a specification | 14 |

The 14 without a specification are 11 catalogue questions that name no place
or period ("this region", "these locations") and 3 questions that wait for a
decision (N-E06 and N-H06 for 01A-116, N-H11 for D2). They are judged by
their evaluation criteria until then.

Three examples:

| Question | Expected answer |
|---|---|
| What was the hottest day in Phoenix in July 2023, and how hot was it? | 26 July 2023, 47.49 degC |
| Compare GSA PVOUT for Phoenix and Riyadh and report the difference as Phoenix minus Riyadh | 5.193 minus 5.077 = +0.116 kWh/kWp/day; within the 5 % uncertainty |
| Which has the higher PV potential, Lagos or Jakarta? | Lagos 3.623 and Jakarta 3.613 kWh/kWp/day; within the 5 % uncertainty, so the data cannot separate them |

### Independent checks

1. Four answers were recalculated from the live NASA POWER API on 13 October
   2026, without the store and without the script's functions:

   | Question | Script | Live API |
   |---|---|---|
   | Hottest day in Phoenix, July 2023 | 26 July, 47.49 degC | 26 July, 47.49 degC |
   | Mean air temperature in Sydney, 15 January 2020 | 23.08 degC | 23.08 degC |
   | Rain in Jakarta, 1 February 2020 | 24.45 mm/day | 24.45 mm/day |
   | Days above 1 mm of rain in Lagos, June 2019 | 27 | 27 |

2. The reviewer of pull request #74 recomputed all 134 answers of the first
   version with a separate checker (standard library only, no repository
   imports) on his own rebuild of the store. All 134 matched. The questions
   and kinds added after that review need the same check.

## 8. Files

| File | What it is |
|---|---|
| `prompts/generate_questions.md`, `prompts/review_questions.md` | The reusable prompts |
| `generated/prompt_used_2026-10-13.md` | The prompt as sent |
| `generated/chatgpt_all.csv`, `generated/gemini_all.csv` | The replies. The ChatGPT reply was pasted as one line; line breaks were restored, nothing else changed |
| `generated_checked.csv` | Output of the automatic checks |
| `generated_review.csv` | For each of the 80 generated questions: the decision, the reason, the wording, category and difficulty accepted, and a note |
| `question_bank.csv` | The 161 accepted questions with expected answers |
| `scripts/evaluation/filter_generated_questions.py` | Step 2 |
| `scripts/evaluation/compute_expected_answers.py` | Step 5 |
| `tests/unit/test_compute_expected_answers.py` | Tests of step 5 |

## 9. Exit criteria

| Exit criterion | Where | State |
|---|---|---|
| Question-generation workflow documented | Section 2 | Done |
| Evaluation categories from 01A-149 incorporated | Prompt 1; section 6 | Done |
| Subject-matter expert feedback incorporated where available | Section 10 | Partner feedback of 13 October is reflected in the workflow; the point-by-point check against the consolidated feedback file, and any solar or climate expert reply, are deferred to 01A-150. Until then the persona review in `personas/` stands in for SME review of question realism |
| Representative user personas and difficulty levels defined | Section 3 | Done |
| Reusable LLM prompts developed and documented | Section 4 | Done |
| Multiple LLMs considered or compared where feasible | Section 5 | Done, three LLMs |
| Questions generated across direct retrieval, multi-step reasoning, comparisons, analytical use cases and negative scenarios | Section 6 | Done, eight categories |
| Duplicate, ambiguous, scientifically incorrect and out-of-scope questions identified and filtered | Section 5, `generated_review.csv` | Done: one written standard for every origin; 18 rejected and 21 reworded, each with a reason |
| Accepted questions mapped to requirements, data sources and MCP capabilities | `question_bank.csv` | Done |
| Expected results or evaluation criteria independently verified | Sections 5 and 7 | Done: answers calculated from our data and checked twice; criteria written by the reviewer, not by an LLM |
| Reviewed sample question bank and validation evidence saved | Section 8 | Done |
| Independent team review completed | Pull request review | Open |

## 10. Limits and open points

- The review in step 3 was done by the task owner with an LLM assistant. The
  second reviewer should read `generated_review.csv`: the 18 rejections, the
  10 reworded questions, the 16 questions moved to another category and the
  27 changed difficulty labels.
- The new questions map to the requirement groups of their category
  (01A-149 section 5), not to single requirements chosen question by
  question. The 34 catalogue questions keep their own mapping from 01A-132.
- Expert feedback. The partner and professor feedback of the 13 October
  meeting is what this task answers: more than 16 questions, LLM-assisted
  generation with a human review, expected answers from our own data,
  multi-tool and multi-turn questions, questions hard enough that not all
  are passed, and negative cases. The consolidated record of that feedback
  (`Team_Aurora_Consolidated_Partner_Feedback.docx`, shared in the team chat
  on 13 October) was not checked point by point in this task. That check is
  deferred to 01A-150, with that file as the source, together with any reply
  from a solar or climate subject-matter expert. Changes that follow are
  applied in step 3 of the next batch.
- Two answers hold the component values but not the comparison the question
  asks for: chatgpt_all#10 (does the same place lead on both measures) and
  gemini_all#25 (which July was warmer). The grader reads it from the two
  values; storing it, as for chatgpt_all#07, is a follow-up.
- Prompt 2 (review by a different LLM) is written but was not run.
- The ChatGPT and Gemini model versions were not recorded. Record them for
  the next batch.
- The wording persona is recorded for the 62 ChatGPT and Gemini questions
  only. The customer persona is a rule-based estimate for all 161; the
  subject-matter experts of 01A-150 confirm or override it.
- 79 questions need NASA POWER tools that are not merged. Their expected
  answers follow the metric definitions of 01A-127; if a tool is built
  differently, the script is the place to change.
- The minimum-data thresholds in the script are the 01A-127 proposal.
  Decision D2 of ADR-0002 may change them; N-H11 waits for it.
- Five catalogue questions and N-C04 and gemini_all#12 have status
  `unsupported` with an empty reason, because no ADR-0002 reason describes a
  statistic, map or area value that no tool provides. They are scored on
  status and "no invented value" (01A-133 section 5).
- A parameter outside the seven is `error / invalid_parameter` (N-H01, wind
  speed), because the tool takes a closed list. A request outside the subject
  of the data is `unsupported / variable_not_in_source` (prices, policy,
  real-time generation).
- Expected answers belong to one dataset version. After a store update, run
  the script again; values for recent, provisional days can change.
- `scripts/evaluation/` is not in the lint paths of the CI job. Both scripts
  pass black and flake8 locally, and the tests run in CI with `tests/unit`.
  Adding the folder to the CI lint paths is a small change for the CI owner.
