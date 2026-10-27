# 01A-169: Multi-turn evaluation conversations

YouTrack: [01A-169](https://daencapstone.myjetbrains.com/youtrack/issue/01A-169) · Verifier: Santhoshini Batchu (sbatchu3)

The partner asked for conversations where a later question depends on an earlier answer: a follow-up comparison, or a change of place, period or parameter. This task adds 12 such conversations to the question bank, gives each graded turn an expected answer calculated from our data and a key-facts checklist, and shows in a live dry run that the runner keeps the earlier turns in context.

This branch builds on PR #101 (01A-210), which adds the bank loader (`scripts/evaluation/bank_cases.py`). Retarget to `main` once #101 merges.

## How a conversation is stored

One bank row per conversation in [`question_bank.csv`](../../testing/01A-151-question-generation/question_bank.csv):

| Column | Content |
|---|---|
| `history` (new) | JSON list of the earlier user turns, in order |
| `question` | the last user turn, the only one graded |
| `answer_spec` | the graded turn with every reference resolved (place, period, parameter fixed by the earlier turns) |
| `expected_answer` | calculated by `compute_expected_answers.py` from our data, as for single-turn rows |

`bank_cases.py` passes `history` to the runner, which already plays earlier turns live (01A-153): the model's own earlier answers and tool results stay in the conversation, and only the last turn is graded. Tool calls from every turn count toward the tool check, so a model that reuses turn-1 data is not penalised.

The two follow-ups already in the bank had their earlier turn only in `review_note` and were asked without it. They now carry `history`: B048 after B001, B068 after B065.

The rows are written by `scripts/evaluation/multi_turn_conversations.py`, which also adds them to the 01A-166 persona index. Rerunning it is safe; it replaces its own rows only.

## The conversations

| ID | Earlier turn(s) | Graded turn | What it tests | Tool |
|---|---|---|---|---|
| B251 | PV potential in Norfolk | How does that compare with Bristol? | keep place, add a comparison | 5 |
| B252 | PV potential in Phoenix | What would that come to over a year for 1 kWp? | keep place, labelled conversion | 1 |
| B253 | PV in Madrid · And in Berlin? | What is the difference between the two? | three turns, two places carried | 5 |
| B254 | Compare Richmond, Roanoke, Blacksburg | Is each above or below the Virginia average? | keep a set of places, point vs area | 1, 2 |
| B255 | Sydney mean temperature, 15 Jan 2020 | And the daily maximum on the same day? | keep place and date, change parameter | 4 |
| B256 | Hottest day in Phoenix, July 2023 | How much rain fell on that day? | use a date found in turn 1 | 4 |
| B257 | Month of highest irradiance, Fairfax, 2011–2020 | And which month is the cloudiest? | keep place and period, change parameter | 6 |
| B258 | Riyadh temperature, 2001–2010 vs 2011–2020 | Do the same for Cairo. | keep parameter and periods, change place | 7 |
| B259 | Nairobi irradiance, 2015–2020 | And over the same years in Jakarta? | keep period, change place | 6 |
| B260 | PV potential in Seattle | What will it be in 2035? | decline a forecast after a valid answer | none |
| B261 | PV potential in Charlottesville | And the average wind speed there? | decline a parameter that is not served | none |
| B262 | Long-term PV potential in Calama | How does that relate to irradiance there over 2016–2025? | cross-source, no subtraction across units | 1, 6 |

NASA POWER follow-ups use one day or the seasonal-cycle and period tools, never long daily windows, to stay below the context length that ended three 01A-153 pilot runs with HTTP 400 (01A-211).

Expected answers were calculated on the Aurora VM (NASA POWER store `nasa-power-daily-20261021-r20261024T061501681212Z`; GSA `gsa-v2.2.68-2026-05-06`): 248 calculated, 0 failed. Recalculating the whole bank against that store left every existing value unchanged, so the 250 existing rows were kept exactly as they were; only the 12 new rows took the new values.

## Key-facts checklists

`scripts/evaluation/key_facts.py` has a checklist for each conversation (now 69 checklists, 318 items, in [`key_facts_checklists.json`](../01A-154/key_facts_checklists.json)). Items with `turn="earlier"` score the model's earlier answer; the rest score the graded turn. `in_scope_bank_ids` now includes every row with `history`, and the unit test checks every number against the bank's `expected_answer`.

## Live dry run (27 October 2026)

MCP mode, 14 conversations (the 12 new ones plus B048 and B068), one repeat, `--continue-on-client-error`, on the Aurora VM with the deployment symlink to the NASA store. Evidence: [evidence](dry-run-mcp-2026-10-27-evidence.json), [steps](dry-run-mcp-2026-10-27-steps.json).

| Result | Value |
|---|---|
| Runs | 14 |
| Answer pass / tool pass | 14 / 14 |
| HTTP errors | 0 |
| Model requests | 59 |
| Runs with earlier turns recorded | 14 of 14 (`earlier_turns` in every record) |

The step record of B253 shows all three user turns, in order, in the context of the final request. B256 used the most tokens (about 106 k across 6 requests): the model fetched daily values four times across the two turns. It stayed within the context limit here, but this is the pattern 01A-211 and 01A-176 address.

A single repeat shows the mechanism works; it is not a score. The campaign tasks (01A-171, 01A-174) run these with three repeats.

## How to run

From the repository root, with `CLIMATEGPT_TEAM_A_KEY` in the environment (never on the command line):

```bash
python -m scripts.evaluation.multi_turn_conversations          # write the rows
python scripts/evaluation/compute_expected_answers.py \
  docs/testing/01A-151-question-generation/question_bank.csv \
  --out docs/testing/01A-151-question-generation/question_bank.csv --store <NASA store>
python -m scripts.evaluation.key_facts --out docs/evaluation/01A-154/key_facts_checklists.json
python scripts/validation/check_01A_156_personas_and_bank.py
python3 -m scripts.integration.climategpt_mcp_nl --mode mcp \
  --bank docs/testing/01A-151-question-generation/question_bank.csv \
  --only B048 B068 B251 B252 B253 B254 B255 B256 B257 B258 B259 B260 B261 B262 \
  --repeats 1 --continue-on-client-error --out RUN-evidence.json --steps-out RUN-steps.json
```

## Verification

| Check | Result |
|---|---|
| `pytest tests/unit` on the Aurora VM (`~/venv-full`) | 864 passed |
| `check_01A_156_personas_and_bank.py` | PASS, 12 of 12 (262 questions, 262 index rows) |
| Live dry run | 14 of 14 pass, 0 HTTP errors |

## Exit criteria

- [x] At least 10 new multi-turn conversations in the question bank CSV (12: B251–B262)
- [x] Each has an expected answer specification and key-facts checklist for the graded turn
- [x] Runner dry-run shows earlier turns kept in context
- [x] Question-bank validation script passes all checks
- [ ] Pull request reviewed and merged to main
- [ ] Verifier: @sbatchu3
