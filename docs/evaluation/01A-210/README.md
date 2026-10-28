# 01A-210 — Record end-to-end steps and model reasoning for every evaluation run

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-210 (part of story 01A-167)

Owner: John Matthew Kope. Verifier: Pooja Shah (@pshah33).

## Why

The professor asked the team to record each step of the MCP workflow (26–27 October meetings). The partner advised that most failures come from the context the model receives. Until now, the answer bank and the grader only checked the selected tool and the final answer. With `--steps-out`, the runner now records every step, ClimateGPT's own reasoning and the full context of every run. With `--bank`, it grades the 01A-151 question bank automatically.

## What is recorded

The steps follow the team's workflow figure ("MCP Workflow with Recorded Steps (ClimateGPT)", adapted from Nagarakesh (2025), *MCP Client-Agent Architecture*, DEV Community).

| Step | Field | Content |
|---|---|---|
| 1 | `step_1_user_query` | Question, earlier turns, timestamp |
| 3 | `step_3_tools_list` | Tools the MCP server offered and the count (e.g. `7/7`) |
| 5 | `step_5_tool_selection` | For each round: tool(s) called, arguments, tool names attempted (including unknown ones), `finish_reason`, the model's reasoning, latency and tokens; the selection failure; the reason when no tool was called |
| 7 | `step_7_tool_response` | Each tool result, its round, `is_error` and `status` |
| 10 | `step_10_final_response` | Final answer, `finish_reason`, endpoint error, total requests and latency |
| context | `context.messages` and `run.system_prompt`, `run.tools_sent` | Every message as sent and received (system, user, assistant tool calls, tool results, final answer). The system prompt and the tool descriptions and schemas are stored once per run, exactly as sent. Tool-call IDs are replaced by `call_1`, `call_2`, … |

Each record also carries the question's category, difficulty, persona and application family, plus:

- `expected`: the checks taken from the answer bank;
- `automatic_grade`: the grader's answer, tool and overall verdicts, with its reasons and review flags;
- `human_evaluation`: a verdict (`pass`, `fail` or `n/a`) and notes for each step, the yes/no questions below, and an overall verdict with the step where the run failed.

| Step | Extra yes/no questions for the reviewer |
|---|---|
| 5 | `correct_tool`, `correct_parameters`, `reasoning_sound` |
| 10 | `faithful_to_tool_data`, `matches_expected_answer` |

In baseline mode (no tools), steps 3 and 5 have `applies: false`. The reasoning and the messages are still recorded.

Template: [`e2e_step_record_template.json`](e2e_step_record_template.json). It is generated from the converter's own output, and a unit test keeps the two in the same shape.

## Why ClimateGPT chose or skipped a tool

The ClimateGPT endpoint (`climategpt4-moe36-int4`, OpenAI-compatible, served by vLLM) returns a `reasoning_content` field next to `content` and `tool_calls`. That field contains the model's own explanation of its decision. The runner stores it as `model_reasoning` for each round. When no tool was called, the reasoning also goes into `no_tool_called_reason`. When the model asks for a tool that does not exist, `attempted_tools` keeps the name it asked for.

Limits:

- The reasoning is the model's self-report, written in the same reply as the decision. It helps the reviewer, but it is not proof of the cause. Reviewers answer `reasoning_sound`.
- The API returns no separate reason code. The only structured signal is `finish_reason` (`tool_calls` or `stop`).
- The model is not asked "why didn't you use the tool?" afterwards, because a follow-up answer is a justification written after the fact.
- Reasoning and context are stored only with `--steps-out`. Without it, the runner behaves exactly as in 01A-119/121/152/153. Keys, headers, original tool-call IDs and raw response bodies are never stored.

## Grading the question bank (`--bank`)

`--bank` reads [`docs/testing/01A-151-question-generation/question_bank.csv`](../../testing/01A-151-question-generation/question_bank.csv). Each row's `answer_spec` and `expected_answer` were calculated from our own data by `compute_expected_answers.py`, not by an LLM. `scripts/evaluation/bank_cases.py` turns them into checks for the existing grader, using the same conventions as the hand-written 01A-153 pilot cases:

| `answer_spec` kind | Checks |
|---|---|
| `gsa_value`, `gsa_area_mean`, `gsa_difference`, `gsa_minus_area` | `values` (kWh/kWp/day, ±0.05; the annual form is accepted) |
| `gsa_compare` | `values`, plus `order` of the short place names for rankings of three or more places |
| `gsa_scaled` | `measures` (±1 %, unit kWh) |
| `nasa_daily`, `nasa_daily_difference`, `nasa_window`, `nasa_period_mean`, `nasa_two_periods` | `measures` (±0.05; ±0.01 for irradiance under 10 kWh/m2/day). The unit is checked for °C, kWh/m2/day and kWh; other units (e.g. mm/day) are checked by value only |
| `nasa_count` | `measures` (exact count) |
| `nasa_monthly_cycle`, `nasa_cycle_difference` | `any_of` with the month name |
| `status` (unsupported), or a part whose value is null | `declines` (GSA: also `no_pvout_value`) |

- **Tools:** the `mcp_tools` column (tool numbers 1–7, as in the 01A-149 README) gives the tools that must be called for the available parts. For comparisons, tool 5 may be replaced by tool 1 once per place, as in grader 01A-153.2. Unsupported parts require no tool.
- **Coverage:** all 236 rows with an `answer_spec` get automatic checks. The 14 rows without one check only that an answer is present (and declines where the status is not `available`), and are flagged for human review.
- **Partial answers:** 51 questions expect an answer that is partly available and partly unsupported (for example a value plus a forecast or policy decision). Each part is graded on its own: the available parts get their value, measure and tool checks, and the unsupported part must be declined (`declines`). The question passes only if every part passes. 26 of them are also flagged for human review under the wording rule below.
- **Wording:** 56 questions of kinds whose wording varies (monthly cycles, two-period changes, counts, cycle differences) are graded automatically and also flagged for human review.
- **Persona:** persona and application family come from the 01A-166 index (`question_persona_application_250.csv`). That file has no expected answers, and passing it to `--bank` is rejected.
- **Pilot comparison:** for the simple kinds, the bank cases reproduce the values and measures of the 01A-153 pilot cases (unit test). Where they differ, the bank is current: for example, the pilot expected a decline for monthly cycles (P-B056) and period comparisons (P-B065) because tools 6 and 7 did not exist yet.
- **Regrade:** `--regrade` reloads the bank recorded in the evidence, so bank runs can be regraded offline.

## Live checks

| Date | Questions | Requests | Result | Files |
|---|---|---|---|---|
| October 26, 2026 | Q01 (Fairfax PV), Q29 (Fairfax "next week") | 3 | Both pass. Q29: no tool called, recorded reason "This is a request for future, specific-time data…" | [evidence](live-check-2026-10-26-evidence.json), [steps](live-check-2026-10-26-steps.json) |
| October 27, 2026 | `--bank`: B001 (Fairfax PV), B003 (monthly PVOUT for Fairfax, unsupported) | 5 | Both graded automatically from the bank and both pass. B003: the model checked the data sources and the GSA value, then said monthly values are not available. 7 tool schemas, the system prompt and every message were recorded | [evidence](live-check-2026-10-27-bank-evidence.json), [steps](live-check-2026-10-27-bank-steps.json) |

Requests were sent one at a time with the Team A key. Neither the key nor any original tool-call ID appears in the output files. Both runs used the branch's working tree before the respective commit (`tracked_files_clean: false`). The code that ran is the code committed right after.

## How to run

From the repository root, with `CLIMATEGPT_TEAM_A_KEY` in the environment (never on the command line):

```bash
# Question bank, graded automatically, with step records
python3 -m scripts.integration.climategpt_mcp_nl --mode mcp \
  --bank docs/testing/01A-151-question-generation/question_bank.csv --repeats 3 \
  --out RUN-evidence.json --steps-out RUN-steps.json

# Older evidence (01A-121/152/153) -> step records (no requests sent)
python3 scripts/evaluation/step_records.py convert docs/evaluation/01A-153/pilot-mcp-2026-10-15.json --out OLD-steps.json

# Human scoring: export the sheet, fill it in, merge it back
python3 scripts/evaluation/step_records.py sheet RUN-steps.json --out RUN-sheet.csv
python3 scripts/evaluation/step_records.py merge RUN-steps.json RUN-sheet.csv --out RUN-steps-reviewed.json
```

Output files are never overwritten. The sheet has one row per run with the question, the tools selected and their arguments, the model's reasoning, the final answer and the automatic grade, followed by the step columns the reviewer fills. Merging accepts only `pass`, `fail` or `n/a` for verdicts and `yes` or `no` for the extra questions, and checks that every row still matches its record.

A run of all 250 questions at 3 repeats in both modes is long. The pilot measured about 200 questions per 12-hour window (01A-153). The run window and the split into sessions belong to the campaign tasks.

## How this fits with the earlier system

| Earlier part | Status |
|---|---|
| Runner: modes, request settings, prompts, tool loop, serial endpoint, lock | Unchanged. New options: `--steps-out` and `--bank`. Without them, requests and evidence are identical to before (the 67 existing runner tests pass unchanged). |
| Grader 01A-153.2 | Unchanged, apart from one extension: a measure whose unit has no pattern is checked by value only. Built-in cases always have a unit, so their grades do not change. |
| Earlier evidence files (01A-121, 01A-152, 01A-153) | Convert with `step_records.py convert`. They have no reasoning, no messages and no round grouping, and the record says so (`reasoning_recorded`, `context.recorded`, `rounds_grouped` all false). |
| 01A-154 key-fact checklists | Kept for answer content in categories F and G. The step sheet records where a run failed; the key-fact sheet records how complete the answer is. |

## Files

- `scripts/integration/climategpt_mcp_nl.py`: `--steps-out` (reasoning, attempted tool names, round of each tool call, every message, tool schemas as sent) and `--bank`
- `scripts/evaluation/bank_cases.py` (new): 01A-151 bank → grader cases
- `scripts/evaluation/step_records.py` (new): `convert`, `sheet`, `merge`
- `tests/unit/test_step_records.py` (new): 21 tests
- `docs/evaluation/01A-210/`: this README, the template, and the live-check evidence and step records

## Exit criteria (card 01A-210)

- [x] Runner writes a step record for every run in baseline and MCP mode, covering steps 1, 3, 5, 7 and 10, with ClimateGPT's reasoning and attempted tool names
- [x] Full context saved for every run: system prompt, tool descriptions and schemas as sent, and every message
- [x] `--bank` reads the expected answers (`answer_spec`, `expected_answer`) from docs/testing/01A-151-question-generation/question_bank.csv, so the 236 specified questions are graded automatically
- [x] Converter, scoring-sheet export and merge work, and older evidence converts without errors
- [ ] Unit tests pass in CI (including the new tests), with no change to the existing runner behaviour without `--steps-out`. They pass locally and on the Aurora VM; the `team-aurora/local-ci` status on the PR is still to come.
- [x] Live check evidence committed, with no keys in any output file
- [ ] PR #101 reviewed and merged before the version freeze (01A-170)
- [ ] Verifier: @pshah33

## Verification

- `python3 -m pytest tests/unit -q`: 864 passed: 843 on `main` (90ae671) plus 21 new tests in `test_step_records.py`; the 67 runner tests unchanged)
- `black --check` and `flake8 --select=E9,F63,F7,F82` on `src tests` (the CI lint set): clean
- `step_records.py convert` on `docs/evaluation/01A-153/pilot-mcp-2026-10-15.json`: 43 records; `sheet`: 43 rows
- The live checks above
