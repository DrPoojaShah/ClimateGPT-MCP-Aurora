# 01A-167 — End-to-end step recording for the ClimateGPT + MCP evaluation

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-167

Status: the recording format, the runner changes, the converter for old evidence and the human scoring sheet are done and tested. The evaluation campaigns themselves (scenarios 1–3 of the card) and the harder questions (scenario 4) are still to come.

## Why

Until now, the answer bank (CSV) and the Python grader only checked the selected tool and the final answer. For the end-to-end evaluation, the team also records the steps in between for every question, so reviewers can see where a wrong answer started.

## What is recorded

The steps follow the team's workflow figure ("MCP Workflow with Recorded Steps (ClimateGPT)", adapted from Venkata (2025), *MCP Client-Agent Architecture*, DEV Community).

| Step | Field | Content | Source in the runner evidence |
|---|---|---|---|
| 1 | `step_1_user_query` | Question, earlier turns, timestamp | `question`, `history`, `started_at` |
| 3 | `step_3_tools_list` | Tools offered by the MCP server and the count (e.g. `7/7`) | `config.tool_names_sent` |
| 5 | `step_5_tool_selection` | For each round: tool(s) called, arguments, tool names attempted, `finish_reason`, the model's reasoning, latency and tokens. Also the selection failure (e.g. `unknown_tool_selected`) and, if no tool was called, the reason | `requests[]`, `tool_calls[]`, `failure` |
| 7 | `step_7_tool_response` | Each tool result, its round, `is_error` and `status` | `tool_calls[].mcp_result` |
| 10 | `step_10_final_response` | Final answer, `finish_reason`, endpoint error, total requests and latency | `final_response`, `requests[]` |

Each record also carries:

- `expected`: what the answer bank expects (tools, values, decline);
- `automatic_grade`: the existing grader's answer, tool and overall verdicts, with its reasons and review flags;
- `human_evaluation`: a verdict (`pass`, `fail` or `n/a`) and notes for each step, the yes/no questions below, and an overall verdict with the step where the run failed.

| Step | Extra yes/no questions for the reviewer |
|---|---|
| 5 | `correct_tool`, `correct_parameters`, `reasoning_sound` |
| 10 | `faithful_to_tool_data`, `matches_expected_answer` |

In baseline mode (no tools), steps 3 and 5 have `applies: false`, but the model's reasoning is still recorded.

Template: [`e2e_step_record_template.json`](e2e_step_record_template.json). It is generated from the converter's own output, and a unit test keeps the two in the same shape.

## Why ClimateGPT chose or skipped a tool

The ClimateGPT endpoint (`climategpt4-moe36-int4`, OpenAI-compatible, served by vLLM) returns a `reasoning_content` field next to `content` and `tool_calls`. That field contains the model's own explanation of its decision. The runner stores it as `model_reasoning` for each round. When no tool is called, the reasoning from the last round also goes into `no_tool_called_reason`. When the model asks for a tool that does not exist, `attempted_tools` keeps the name it asked for, so the reviewer can see what it tried.

Live check on October 26, 2026 ([evidence](live-check-2026-10-26-evidence.json), [step records](live-check-2026-10-26-steps.json)), two questions, three requests, sent one at a time:

- **Q01** (Fairfax PV potential): 7/7 tools offered. In round 1 the model called `get_global_solar_atlas_annual_pv_power_potential_at_location` and explained that this tool "is the appropriate function to use". In round 2 it answered 4.01 kWh/kWp/day. Grade: pass.
- **Q29** (solar conditions in Fairfax "next week"): no tool called. Recorded reason: "This is a request for future, specific-time data. According to the tool descriptions, NASA POWER provides satellite- and model-based estimates…". Grade: pass.

The run used the branch's working tree before the commit (`tracked_files_clean: false` on top of `bf94b2a`). The code that ran is the code in this commit.

Limits:

- The reasoning is the model's self-report, written in the same reply as the decision. It helps the reviewer, but it is not proof of the cause. Reviewers answer `reasoning_sound` in step 5.
- The API returns no separate reason code. The only structured signal is `finish_reason` (`tool_calls` or `stop`).
- The model is not asked "why didn't you use the tool?" afterwards, because a follow-up answer is a justification written after the fact.
- Reasoning is stored only when `--steps-out` is given. Without it, the runner behaves as in 01A-119/121/152 and stores no reasoning. Keys, headers, tool-call IDs and raw bodies are never stored.

## How to run

From the repository root, with `CLIMATEGPT_TEAM_A_KEY` in the environment (never on the command line):

```bash
# New run: evidence as before, plus the step records
python3 -m scripts.integration.climategpt_mcp_nl --mode mcp --set pilot --repeats 3 \
  --out RUN-evidence.json --steps-out RUN-steps.json

# Same, with the 250-question bank (01A-166)
python3 -m scripts.integration.climategpt_mcp_nl --mode mcp \
  --bank docs/testing/01A-166-question-bank-expansion/question_persona_application_250.csv \
  --out RUN-evidence.json --steps-out RUN-steps.json

# Older evidence (01A-121/152/153) -> step records (no requests sent)
python3 scripts/evaluation/step_records.py convert docs/evaluation/01A-153/pilot-mcp-2026-10-15.json --out OLD-steps.json

# Human scoring: export the sheet, fill it in, merge it back
python3 scripts/evaluation/step_records.py sheet RUN-steps.json --out RUN-sheet.csv
python3 scripts/evaluation/step_records.py merge RUN-steps.json RUN-sheet.csv --out RUN-steps-reviewed.json
```

Output files are never overwritten. The sheet has one row per run with the question, tools selected and their arguments, the model's reasoning, the final answer and the automatic grade, followed by the step columns the reviewer fills. Verdicts accept `pass`, `fail` or `n/a`, and the extra questions accept `yes` or `no`. Merging rejects anything else and checks that every row still matches its record.

## How this fits with the earlier system

| Earlier part | Status |
|---|---|
| Runner `scripts/integration/climategpt_mcp_nl.py`: modes, request settings, prompts, tool loop, serial endpoint, lock | Unchanged. New options: `--steps-out` and `--bank`. Without them the requests and the evidence are identical to before (the existing 67 runner tests pass unchanged). |
| Grader (`grade`, `regrade`, version 01A-153.2) | Unchanged. Its verdicts are copied into `automatic_grade`. `--regrade` also finds bank questions. |
| Answer bank / built-in questions with expected values | Copied into `expected`. |
| Earlier evidence files (01A-121, 01A-152, 01A-153) | Convert with `step_records.py convert`. They have no reasoning (`reasoning_recorded: false`) and do not record which request each tool call came from (`rounds_grouped: false`), so per-round calls are `null` while the flat `calls` list is complete. |
| 01A-154 key-fact scoring sheet | Kept for answer content (key facts). The new step sheet covers the steps. A run can be scored with both: the step sheet decides where it failed, the key-fact sheet decides how complete the answer is. |
| 250-question bank (01A-166) | Runs through `--bank`. The bank has no expected values or tools yet, so its questions check only the decline behaviour and are flagged `criterion_needs_human_review`. Adding answer specs is part of freezing the question set before campaign 1. |

## Files

- `scripts/integration/climategpt_mcp_nl.py`: `--steps-out` (stores reasoning, attempted tool names and the request each tool call came from, then writes step records), `--bank`, `load_bank`, `cases_for`
- `scripts/evaluation/step_records.py`: `convert`, `sheet`, `merge`
- `tests/unit/test_step_records.py`: 13 tests (reasoning off by default, rounds, no-tool reason, wrong tool name, baseline, old evidence, template shape, bank loading and regrade, sheet round-trip, input validation, no overwrite)
- `docs/evaluation/01A-167/e2e_step_record_template.json`, `live-check-2026-10-26-*.json`, this README

## Exit criteria (card 01A-167)

- [ ] Scenario 1: Campaign 1 complete and traceable. Not run yet. The runner now writes the step records campaign 1 needs.
- [ ] Scenario 2: Results graded and checked by people. Not done yet. The step sheet and the merge tool are ready for the two reviewers.
- [ ] Scenario 3: Improvement measured in campaign 2. Not run yet.
- [ ] Scenario 4: Harder questions ready. Not in this change.
- [ ] Independent verification completed.

## Verification

- `python3 -m pytest tests/unit -q`: 856 passed (including 13 new tests and 67 unchanged runner tests)
- `black` applied to the changed files
- `step_records.py convert` on `docs/evaluation/01A-153/pilot-mcp-2026-10-15.json`: 43 records; `sheet`: 43 rows
- Live check above: 3 requests, sent one at a time, Team A key; the key does not appear in either output file
