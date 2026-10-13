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
LLMs, and applies the workflow once. The result is a reviewed bank of 148
questions, 134 of them with an expected answer calculated from our own data.

The main rule: **an LLM writes questions, never answers.** Every expected
number comes from a script that reads the GSA records and the NASA POWER
store.

## 2. The workflow

| Step | What happens | Who or what | Output |
|---|---|---|---|
| 1 | Generate questions with prompt 1, the same prompt for every LLM | Two or more LLMs | `generated/<llm>_<batch>.csv`, saved as received |
| 2 | Automatic checks: format, duplicates, scope, vague wording | `filter_generated_questions.py` | `generated_checked.csv` |
| 3 | Review of every question: accept, reword, move to another category, or reject with a reason | A person; prompt 2 on a different LLM may advise | `generated_review.csv` |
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

Difficulty is that of 01A-149: easy (one call, one value), intermediate (two
or more calls, one calculation, or one condition to state) and challenging
(several tools or both sources, or only part can be answered).

## 4. Prompts

| File | Use |
|---|---|
| `prompts/generate_questions.md` | Prompt 1. States the data we hold, the eight categories, the personas, the difficulty levels, six rules and a CSV output format. Only the category and the count change between batches. |
| `prompts/review_questions.md` | Prompt 2. Asks a different LLM five yes-or-no checks for each question. Advice for the reviewer only. |
| `generated/prompt_used_2026-10-13.md` | Prompt 1 exactly as sent for this run: all eight categories, five questions each. |

Prompt 1 forbids the LLM to write an answer or any number that would be the
answer.

## 5. This run: three LLMs compared

| | ChatGPT | Gemini | Claude |
|---|---|---|---|
| How | Prompt 1, one chat | Prompt 1, one chat | The 65 candidates of 01A-149, written from the gap list |
| Model version | Not recorded | Not recorded | Claude Opus 5.5 |
| Questions | 40 | 40 | 65 |
| Rejected by the script (step 2) | 0 | 2 | Not applicable |
| Rejected in review (step 3) | 12 | 17 | 0 |
| Accepted | 28 | 21 | 65 |
| Moved to another category | 3 | 6 | 1 (in the 01A-149 review) |
| Difficulty label changed to follow the rule | 10 | 7 | 14 (in the 01A-149 review) |
| Reworded | 0 | 0 | 11 |

Reasons for rejection:

| Reason | ChatGPT | Gemini | Example |
|---|---|---|---|
| Duplicate of a question already in the bank | 11 | 7 | "What is the GSA mean solar power potential across Virginia?" (same as Q07) |
| Scientifically incorrect | 0 | 6 | Asks GSA for clear-sky irradiance; asks NASA POWER for a Virginia area mean |
| Ambiguous | 0 | 5 | "the last decade", "summer", "a typical year" with no dates |
| Out of scope | 0 | 1 | A place that is not stored, in a category that expects a value |
| Several faults in one question | 1 | 0 | Six unsupported things at once: a decline cannot be tied to one cause |

What the comparison shows:

- ChatGPT followed the rules best. Its questions name the place, the quantity
  and the dates. Its weakness is repetition of what we already had.
- Gemini wrote the most errors of substance. All five of its
  decision-support questions were forecast requests, so three were moved to
  category H and two rejected. It was the only one to treat NASA POWER points
  as a region.
- The Claude questions were written from our gap list, so they cover invalid
  requests and multi-turn cases, which the other two did not write. Eleven
  named no period and were reworded in review.
- The automatic check found 2 of the 31 rejected questions. It removes exact
  repeats and unknown places; the review by a person is what finds wrong
  science. The script does not replace step 3.

The Claude questions were not written with prompt 1, so the three are not
compared on equal terms. The next batch should run prompt 1 on all three.

## 6. The question bank

File: `question_bank.csv`, 148 rows.

| ID | Category | Catalogue | Claude | ChatGPT | Gemini | Total | Easy | Intermediate | Challenging |
|---|---|---|---|---|---|---|---|---|---|
| A | Direct retrieval | 2 | 14 | 3 | 3 | 22 | 20 | 2 | 0 |
| B | Location comparison | 3 | 8 | 3 | 4 | 18 | 0 | 17 | 1 |
| C | Regional and spatial analysis | 8 | 5 | 1 | 0 | 14 | 4 | 2 | 8 |
| D | Seasonal pattern | 6 | 6 | 4 | 3 | 19 | 1 | 16 | 2 |
| E | Historical and dated analysis | 4 | 7 | 5 | 3 | 19 | 1 | 15 | 3 |
| F | Cross-source reasoning | 2 | 5 | 6 | 1 | 14 | 0 | 0 | 14 |
| G | Decision support | 5 | 6 | 4 | 1 | 16 | 0 | 2 | 14 |
| H | Boundaries and limitations | 4 | 14 | 2 | 6 | 26 | 12 | 10 | 4 |
| | Total | 34 | 65 | 28 | 21 | 148 | 38 | 64 | 46 |

Categories and difficulty labels follow the rules of 01A-149 sections 2 and 3,
as revised after its review. The LLMs' own labels were corrected where they
did not follow the rule; each change is noted in `generated_review.csv`.

Every category now has at least 14 questions, above the minimum of 10
proposed in 01A-149.

Each row has: the question, its origin, category, persona, difficulty,
sources, the MCP tools it needs, when it can be asked, the requirements it
tests, one expected status and reason from ADR-0002, whether it depends on
the day of the run, the evaluation criteria, the answer specification, the expected
answer and the dataset version the answer was calculated from.

When each question can be asked:

| State | Questions |
|---|---|
| Now, with the tools that exist, or with no tool | 55 |
| Now, with tool 1 called once for each place (until tool 5 exists) | 15 |
| After the NASA POWER tools (01A-116, 01A-128) | 64 |
| Depends on inputs the question does not state, or on the day of the run | 14 |

## 7. Expected answers

Script: `scripts/evaluation/compute_expected_answers.py`

```bash
python scripts/evaluation/compute_expected_answers.py \
    docs/testing/01A-151-question-generation/question_bank.csv \
    --out docs/testing/01A-151-question-generation/question_bank.csv
```

The reviewer writes a small specification for each question, for example
`{"kind": "nasa_extreme", "place": "Phoenix, US", "parameter": "T2M_MAX",
"start": "2023-07-01", "end": "2023-07-31", "op": "max"}`. The script reads
the data and writes the answer. A question with several parts has a list of
specifications.

| Kind | What it calculates |
|---|---|
| `gsa_value`, `gsa_area_mean` | The stored record |
| `gsa_compare` | Ranking, difference from the leader, and the 5 % rule (metric M1 of 01A-127) |
| `gsa_scaled` | A labelled conversion, for example per year |
| `nasa_daily`, `nasa_extreme`, `nasa_count` | Daily values, the highest or lowest day, or a count of days |
| `nasa_monthly_cycle` | Twelve monthly means, highest and lowest month, range (metric M2) |
| `nasa_period_mean`, `nasa_two_periods` | Mean of complete annual means; difference of two periods (metric M3) |
| `status` | The expected status and reason, when no value is expected |

Run on the Team Aurora VM on 13 October 2026:

| | |
|---|---|
| GSA version | `gsa-v2.2.68-2026-05-06` |
| NASA POWER version | `nasa-power-daily-20261009-r20261013T153357919187Z` (validated in 01A-110) |
| Answers calculated | 134 |
| Failed | 0 |
| Without a specification | 14 |

The 14 without a specification are 11 catalogue questions that name no place
or period ("this region", "these locations") and 3 questions whose answer
depends on the day of the run ("last week", the current year). They are judged by their
evaluation criteria until they are asked with stated inputs.

Three examples:

| Question | Expected answer |
|---|---|
| What was the hottest day in Phoenix in July 2023, and how hot was it? | 26 July 2023, 47.49 degC |
| Which has the higher PV potential, Lagos or Jakarta? | Lagos 3.623 and Jakarta 3.613 kWh/kWp/day; the difference is within the 5 % uncertainty, so the data cannot separate them |
| What was the mean air temperature in Sydney on 15 January 2020? | 23.08 degC |

### Independent check

Four answers were recalculated from the live NASA POWER API on 13 October
2026, without the store and without the script's functions:

| Question | Script | Live API |
|---|---|---|
| Hottest day in Phoenix, July 2023 | 26 July, 47.49 degC | 26 July, 47.49 degC |
| Mean air temperature in Sydney, 15 January 2020 | 23.08 degC | 23.08 degC |
| Rain in Jakarta, 1 February 2020 | 24.45 mm/day | 24.45 mm/day |
| Days above 1 mm of rain in Lagos, June 2019 | 27 | 27 |

The GSA answers are read from the same records that the MCP tools serve,
which were validated in 01A-78.

## 8. Files

| File | What it is |
|---|---|
| `prompts/generate_questions.md`, `prompts/review_questions.md` | The reusable prompts |
| `generated/prompt_used_2026-10-13.md` | The prompt as sent |
| `generated/chatgpt_all.csv`, `generated/gemini_all.csv` | The replies. The ChatGPT reply was pasted as one line; line breaks were restored, nothing else changed |
| `generated_checked.csv` | Output of the automatic checks |
| `generated_review.csv` | The decision, reason and note for each of the 80 generated questions |
| `question_bank.csv` | The 148 accepted questions with expected answers |
| `scripts/evaluation/filter_generated_questions.py` | Step 2 |
| `scripts/evaluation/compute_expected_answers.py` | Step 5 |

## 9. Exit criteria

| Exit criterion | Where | State |
|---|---|---|
| Question-generation workflow documented | Section 2 | Done |
| Evaluation categories from 01A-149 incorporated | Prompt 1; section 6 | Done |
| Subject-matter expert feedback incorporated where available | 01A-150 | Not available yet; see section 10 |
| Representative user personas and difficulty levels defined | Section 3 | Done |
| Reusable LLM prompts developed and documented | Section 4 | Done |
| Multiple LLMs considered or compared where feasible | Section 5 | Done, three LLMs |
| Questions generated across direct retrieval, multi-step reasoning, comparisons, analytical use cases and negative scenarios | Section 6 | Done, eight categories |
| Duplicate, ambiguous, scientifically incorrect and out-of-scope questions identified and filtered | Section 5, `generated_review.csv` | Done, 31 rejected with reasons |
| Accepted questions mapped to requirements, data sources and MCP capabilities | `question_bank.csv` | Done |
| Expected results or evaluation criteria independently verified | Section 7 | Done: calculated from our data; four checked against the live API |
| Reviewed sample question bank and validation evidence saved | Section 8 | Done |
| Independent team review completed | Pull request review | Open |

## 10. Limits and open points

- The review in step 3 was done by the task owner with an LLM assistant. The
  second reviewer should read `generated_review.csv`, in particular the 31
  rejections, the 9 questions moved to another category and the 17 changed
  difficulty labels.
- The new questions map to the requirement groups of their category
  (01A-149 section 5), not to single requirements chosen question by
  question. The 34 catalogue questions keep their own mapping from 01A-132.
- No subject-matter expert has seen the categories or the questions yet
  (01A-150). When feedback arrives, it is applied in step 3 of the next batch.
- Prompt 2 (review by a different LLM) is written but was not run.
- The ChatGPT and Gemini model versions were not recorded. Record them for
  the next batch.
- Persona is recorded for the 49 ChatGPT and Gemini questions only.
- A status specification with an empty reason (five catalogue questions with
  no tool) follows the open point of 01A-149 section 12.
- N-H06 (cloud amount for last week) has no expected status yet: days NASA
  has not published are not stored, so tool 4 (01A-116) decides the status.
- 64 questions need NASA POWER tools that are not merged. Their expected
  answers follow the metric definitions of 01A-127; if a tool is built
  differently, the script is the place to change.
- Expected answers belong to one dataset version. After a store update, run
  the script again; values for recent, provisional days can change.
