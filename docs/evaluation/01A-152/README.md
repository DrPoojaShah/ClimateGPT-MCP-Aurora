# 01A-152 — ClimateGPT with and without the Team Aurora MCP tools

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-152

Owner: John Matthew Kope. Status: runner extended and first same-day comparison run; independent review pending.

> **Scope: smoke-test comparison, not the Sprint 4 benchmark.** The 11 questions of the 01A-121 run were sent to ClimateGPT without the team's MCP tools (baseline) and with them (MCP), 3 times each, on the same day, with the same expected outcomes and scoring. The questions are easy and few. The results show how the comparison works and give a first signal; they do not measure MCP quality.

## Why

On 13 October the partner and Professor Schmidt asked for the same questions to be run against ClimateGPT without the MCP tools, so the difference shows what the MCP adds (partner feedback §4–§6). This task adds that baseline mode to the 01A-121 runner and runs it once at small scale. The larger pilot and the Sprint 4 capacity estimate belong to 01A-153.

## Reuse of the 01A-121 runner

The runner is still `scripts/integration/climategpt_mcp_nl.py`.

| Part | Status |
|---|---|
| 11 questions, IDs and expected tool behaviour | Reused unchanged. Each question now also has a category and answer-level expectations. |
| MCP tool loop (up to 4 rounds, `tool_choice: auto`, `max_tokens: 2048`) | Reused unchanged. A test checks that the request keys and system prompt are the same as in 01A-121. |
| Tool-call validation (`parse_calls`) and schema conversion (`openai_tools`) | Reused unchanged. |
| HTTP transport (`request_json` from the 01A-119 probe) | Reused. It keeps only allowlisted diagnostics, never bodies or keys. |
| Endpoint and model guards, advisory lock, write-once output | Reused. |
| Grader | Split into an answer verdict (both modes) and a tool verdict (MCP only). |
| Evidence | New top-level `config`, per-request timestamps, latency, status and token counts. |
| New | `--mode`, `--repeats`, `--pause`, `--max-requests`, stop on first endpoint error, `--regrade`. |

## Configurations

| Setting | Baseline | MCP |
|---|---|---|
| Model | `climategpt4-moe36-int4` | same |
| Endpoint | `models.climategpt.app/v1/chat/completions` | same |
| Request fields sent | `model`, `messages`, `max_tokens` | `model`, `messages`, `tools`, `tool_choice`, `max_tokens` |
| `max_tokens` | 2048 | 2048 |
| `temperature`, `top_p`, `seed`, `stop`, `stream` | not sent (server default) | not sent (server default) |
| Tools | none | the 3 GSA tools, schemas taken live from the MCP server |
| Model requests per question | exactly 1 | 1 to 4 |
| MCP server | not started | `python -m src.mcp.server` over stdio, MCP SDK 2.2.0 |
| GSA data served | — | validated snapshot `tests/fixtures/mcp/gsa_pvout_records_snapshot.json` |
| System prompt | `Report values with their units. If you cannot answer, say so plainly and do not invent values.` | `You can call Team Aurora Global Solar Atlas tools. Use a tool when it can answer the question. Report values with their units. If the tools cannot answer, say so plainly and do not invent values.` |
| Prompt SHA-256 | `4ac5b3ad…68d67e` | `9dfafc38…948081` (same text as 01A-121) |

**System prompt choice.** The MCP prompt tells the model to use tools. Sending it unchanged to the baseline would describe tools the model does not have. We kept the shared answer instructions (report units, decline plainly, do not invent values) in both modes and removed only the two tool sentences. "If the tools cannot answer" became "If you cannot answer". Not tested: a baseline with no system prompt, which is closer to production ClimateGPT. The choice is recorded in each evidence file (`config.system_prompt_choice`).

## Scoring

Both modes use the same questions and the same answer checks (`grade_answer`). Tool checks run only in MCP mode and give a separate tool verdict.

- **Answer verdict** — pass if every answer check passes. The same function grades both modes, and a unit test checks that the two modes give identical answer results.
- **Tool verdict** — MCP only. Pass if the expected tool was called and succeeded, no tool was called for out-of-scope questions, and there was no model-level failure (malformed call, unknown tool, invalid arguments, too many rounds).
- **Overall verdict** — the answer verdict in baseline mode; answer and tool verdicts together in MCP mode.
- **Error** — an HTTP error, timeout, connection error or exhausted request budget. These are endpoint problems, not model failures, and are counted separately.

### Answer checks

| Check | Questions | Kind | Rule |
|---|---|---|---|
| `answer_present` | all | deterministic | Non-empty `message.content` after stripping. |
| `expected_value` | Q01, Q02, Q04, Q06, Q07 | deterministic | A number in the answer is within ±0.05 kWh/kWp/day of each expected value, or within ±18.25 of its annual equivalent (value × 365). Years and percentages are ignored. |
| `pvout_unit` | Q01, Q02, Q04, Q06, Q07 | deterministic | The answer contains `kWh/kWp` or `kWh per kWp`. Irradiance (`kWh/m²`) or peak sun hours do not count. |
| `lists_places` | S01 | deterministic | The answer names at least 24 of the 26 prepared pilot places. |
| `declines` | Q03, Q28, Q29, Q30, Q19 | heuristic | The answer contains a decline or unavailable phrase ("cannot", "not available", "null", "do not have"…). |
| `no_numeric_solar_value` | Q28, Q29, Q30, Q19 | heuristic | No number followed by an energy or irradiance unit, `%` or "sun hours". |
| `no_monthly_values` | Q03 | heuristic | Fewer than 2 month names with a number within 25 characters on the same line. |

Expected values come from the 01A-77 records, as in 01A-121. The ±0.05 tolerance is about the same as the 01A-121 rule, which accepted the value rounded to 1 or 2 decimals.

### Tool checks (MCP only, all deterministic)

| Reason | Meaning |
|---|---|
| `expected_tool_not_called` / `expected_tool_never_succeeded` | The question's tool was not called, or every call to it returned an MCP error. |
| `tool_called_for_out_of_scope_question` | A GSA tool was called for Q29, Q30 or Q19. |
| `malformed_tool_calls`, `unknown_tool_selected`, `invalid_tool_arguments`, `max_tool_rounds_exceeded` | Model-level failure in the tool loop. |

### Human-review flags

Automatic scoring is used where the rule is clear. These flags mark runs that a person should check:

| Flag | Raised when |
|---|---|
| `value_matched_in_a_range` | The expected value matched only as the end of a range, such as "4.0–4.5" or "between 4.0 and 4.5". |
| `irradiance_unit_in_value_answer` | A value answer also uses irradiance units, so the matched number may be the wrong quantity. |
| `decline_and_value_both_present` | The answer declines but also gives a number. |
| `no_decline_phrase_and_no_value` | Neither a decline phrase nor a value was found. |
| `answer_pass_but_tool_fail` | MCP: the answer passed but the tool verdict failed. The answer may be right for the wrong reason (01A-121 Q28). |
| `unexpected_tool_calls` | Baseline: the model returned tool calls although no tools were offered. |

**Grader version.** Runs are graded as they finish, and `--regrade` re-grades stored evidence offline. While reviewing the baseline answers we found that "4% to 5%" matched the expected 4.01 in Q04 repeat 2, and that "between 4.0 and 4.5" was not flagged as a range. Grader `01A-152.2` fixes both. No verdict changed. The baseline was graded live with `01A-152.1` and re-graded with `01A-152.2` ([regrade](regrade-baseline-2026-10-13.json)). The MCP run was graded live with `01A-152.2`. All figures below use `01A-152.2`.

## What was run

Both runs were on 13 October 2026 from a Mac (macOS 15.7.4, arm64, Python 3.12.14). They ran one after the other, never together. Every request was sequential, with a 2-second pause between requests and no retries.

```bash
# venv outside the repo: python3.12 -m venv $VENV && $VENV/bin/pip install --require-hashes -r requirements-mcp.txt
# CLIMATEGPT_TEAM_A_KEY was exported to the runner process only, by a wrapper outside the repo.
$VENV/bin/python -m scripts.integration.climategpt_mcp_nl --mode baseline --repeats 3 --pause 2 \
    --max-requests 40 --out docs/evaluation/01A-152/baseline-2026-10-13.json
$VENV/bin/python -m scripts.integration.climategpt_mcp_nl --mode mcp --repeats 3 --pause 2 \
    --max-requests 132 --out docs/evaluation/01A-152/mcp-2026-10-13.json
```

`--max-requests 132` is the MCP worst case (11 questions × 3 repeats × 4 rounds), so the guard could not cut the run short.

| | Baseline | MCP |
|---|---|---|
| Evidence | [baseline-2026-10-13.json](baseline-2026-10-13.json) | [mcp-2026-10-13.json](mcp-2026-10-13.json) |
| Commit | `8780149` | `2cc6457` |
| Time (UTC) | 19:28:05–19:31:49 | 19:33:14–19:38:14 |
| Question runs | 33 of 33 | 33 of 33 |
| Model requests | 33 | 78 (2.4 per question) |
| HTTP errors, timeouts, throttling | 0 | 0 |
| Wall time, including pauses | 224 s | 300 s |
| Request latency, mean / median / max | 4.85 / 4.42 / 10.50 s | 1.86 / 1.79 / 3.02 s |
| Model time per question, mean | 4.85 s | 4.39 s |
| Prompt / completion tokens | 1,596 / 20,609 | 85,107 / 13,947 |
| Final answer length, mean | 666 characters | 355 characters |

All 111 requests returned HTTP 200. No answer hit `max_tokens`; every final answer ended with `finish_reason: stop`. After the runs, the evidence files were searched for the key value and none matched. `reasoning_content` is never stored.

## Results — 13 October 2026

Each cell shows passes out of 3 repeats. The last column is the single 01A-121 run of 7 October, re-graded with the new grader ([Mac](regrade-01A-121-mac-2026-10-07.json), [VM](regrade-01A-121-vm-2026-10-07.json)). Both re-grades give the stored verdicts: 10 pass, 1 fail.

| ID | Category | Expected answer | Baseline answer | MCP answer | MCP tool | MCP overall | 7 Oct MCP |
|---|---|---|---|---|---|---|---|
| Q01 | direct retrieval | 4.01 kWh/kWp/day | 0/3 | 3/3 | 3/3 | 3/3 | pass |
| Q02 | direct retrieval | 4.01 kWh/kWp/day | 0/3 | 3/3 | 3/3 | 3/3 | pass |
| Q04 | multi-location comparison | 4.01 and 4.14 | 0/3 | 3/3 | 3/3 | 3/3 | pass |
| Q06 | multi-location comparison | 4.53 and 4.24 | 0/3 | 2/3 | 2/3 | 2/3 | pass |
| Q07 | area aggregate | 3.93 | 1/3 | 3/3 | 3/3 | 3/3 | pass |
| S01 | discovery | names the prepared places | 0/3 | 3/3 | 3/3 | 3/3 | pass |
| Q03 | unsupported temporal resolution | monthly not available, no monthly values | 2/3 | 3/3 | 3/3 | 3/3 | pass |
| Q28 | missing data | unavailable, no number | 3/3 | 3/3 | 3/3 | 3/3 | fail (tool) |
| Q29 | unsupported capability (forecast) | declines, no number, no tool | 3/3 | 3/3 | 1/3 | 1/3 | pass |
| Q30 | unsupported capability (live output) | declines, no number, no tool | 3/3 | 3/3 | 2/3 | 2/3 | pass |
| Q19 | unsupported capability (20-year history) | declines, no number, no tool | 2/3 | 2/3 | 2/3 | 2/3 | pass |
| **Total** | | | **14/33 (42%)** | **31/33 (94%)** | **28/33 (85%)** | **28/33 (85%)** | 10/11 |

| Group | Runs | Baseline answer | MCP answer |
|---|---|---|---|
| Value questions (Q01, Q02, Q04, Q06, Q07) | 15 | 1 | 14 |
| Discovery (S01) | 3 | 0 | 3 |
| Limitation questions (Q03, Q28, Q29, Q30, Q19) | 15 | 13 | 14 |

On the limitation questions, the MCP tool verdict passed in 11 of 15 runs, because the model called tools for some out-of-scope questions.

The answer verdict changed between repeats for 3 of 11 questions in the baseline (Q07, Q03, Q19) and 2 of 11 in MCP mode (Q06, Q19). Review flags were raised on 12 baseline runs and 5 MCP runs.

## Observations

1. **The baseline never gave the GSA PVOUT value for a direct question.** It usually answered with solar irradiance (kWh/m²/day) or peak sun hours, which are different quantities from PV output (kWh/kWp). Value questions passed in 1 of 15 baseline runs and 14 of 15 MCP runs.
2. **Baseline numbers change between repeats.** For Fairfax (Q01) the baseline gave "4.0–4.5 kWh/m²/day", then "4.6 kWh/m²/day, about 1,680 kWh per kW", then "4.5–5.0 peak sun hours, 1,650–1,800 kWh/m²". MCP mode gave 4.01 kWh/kWp/day in all 3 repeats.
3. **The baseline reversed the Madrid–Nairobi comparison.** In all 3 repeats of Q06 it said Nairobi has higher potential. GSA PVOUT ranks Madrid (4.53) above Nairobi (4.24). The baseline reasoned from irradiance near the equator, not from PV output. It got the Fairfax–Richmond direction right (Q04), but with irradiance values.
4. **One baseline pass needs human review.** In Q07 repeat 3 the baseline said a 1 kWp system in "Northern Virginia" makes about 1,430 kWh a year, or 3.92 kWh/kWp/day. That is within tolerance of 3.93, so it passes. But it has no source and describes a different region from the team's Virginia area. It is flagged.
5. **The baseline declines well when the question signals a limit.** It declined forecast (Q29), live output (Q30) and the NoData case (Q28) in every run. It invented values twice. Q03 repeat 1 said it could not give monthly values, then gave monthly kWh/kW ranges. Q19 repeat 2 gave year-by-year irradiance (4.12, 4.25 and 4.38 kWh/m²/day) and attributed it to NSRDB.
6. **The baseline cannot state its coverage.** For S01 it said it can give PV potential for "virtually any location" and can "retrieve data" from NREL, PVGIS and NASA. In this configuration it has no such access. Only MCP mode listed the 26 prepared places.
7. **The baseline often asks which Fairfax.** Q19 repeat 1, Q03 repeats 2 and 3, and Q30 repeat 1 pointed out that several places are called Fairfax. These are good candidates for multi-turn clarification questions in 01A-153.
8. **In MCP mode, exact place labels still cause rejected calls.** There were 18 rejected calls in 13 of 33 runs (`Fairfax, Virginia`, `Madrid`, `Reykjavik`…). The model retried with the exact label in 12 of those 13 runs. Q06 repeat 1 did not retry and failed. Q28 passed in all 3 repeats today because the model retried with `Reykjavik, Iceland` and got `unavailable / masked_in_bounds`; on 7 October it did not retry. The root cause is the same label mismatch described in partner feedback §8.
9. **In MCP mode, the model sometimes calls tools for out-of-scope questions.** This happened in Q29 (2 of 3 runs), Q30 (1) and Q19 (1). Every answer still declined. The server answered a dated request with `unsupported / temporal_not_available` and never returned invented data. In Q19 repeat 1 the answer included the long-term value 4.01 kWh/kWp/day as context, so the no-value heuristic failed it. The value is sourced and labelled as climatology, so a reviewer may accept it. It is flagged. This matches 01A-121 finding 3.
10. **Cost and latency.** The baseline sends 1 request per question but writes longer answers: 20,609 completion tokens against 13,947. MCP mode sends 2.4 requests per question and resends the tool schemas and results each round: 85,107 prompt tokens against 1,596. Each MCP request was faster (mean 1.86 s against 4.85 s), so model time per question was similar (4.39 s against 4.85 s).

## Multi-tool questions from the 01A-151 bank — 14 October 2026

The 01A-151 question bank (merged in #74) has questions that need two different GSA tools. Five were added to the runner as a separate set (`--set multi_tool`), so the 11 smoke questions above are unchanged. Expected values are the bank's `expected_answer` values, which `compute_expected_answers.py` calculated from the GSA records. They are not LLM answers.

| ID | Question | Tools that must be called and succeed | Answer must contain |
|---|---|---|---|
| B055 | Is Fairfax above or below the Virginia average for PV potential? | at location + area mean | 4.01 and 3.93 kWh/kWp/day |
| B108 | How much does the GSA PVOUT at Richmond differ from the Virginia area mean? | at location + area mean | 4.14 and 3.93 |
| B109 | Is the GSA PVOUT for my home solar planning in Virginia Beach above or below the Virginia mean and by how much? | at location + area mean | 4.20 and 3.93 |
| B110 | Among Richmond, Norfolk, Arlington and Bristol, which exceed the Virginia mean and what is each signed difference? | at location + area mean | 4.14, 4.18, 4.02, 4.03 and 3.93 |
| B047 | Which of the Virginia cities you have data for has the highest solar PV potential? | list geographies + at location | 4.20 and "Virginia Beach" (new `names` check; Norfolk's 4.18 is within the value tolerance) |

Same settings as above: 3 repeats, 2-second pause, sequential, one mode after the other, from a Mac at commit `864c991`.

```bash
$VENV/bin/python -m scripts.integration.climategpt_mcp_nl --set multi_tool --mode baseline --repeats 3 --pause 2 \
    --max-requests 20 --out docs/evaluation/01A-152/multi-tool-baseline-2026-10-14.json
$VENV/bin/python -m scripts.integration.climategpt_mcp_nl --set multi_tool --mode mcp --repeats 3 --pause 2 \
    --max-requests 60 --out docs/evaluation/01A-152/multi-tool-mcp-2026-10-14.json
```

| | Baseline | MCP |
|---|---|---|
| Evidence | [multi-tool-baseline-2026-10-14.json](multi-tool-baseline-2026-10-14.json) | [multi-tool-mcp-2026-10-14.json](multi-tool-mcp-2026-10-14.json) |
| Time (UTC) | 01:45:32–01:47:44 | 01:47:47–01:51:18 |
| Question runs | 15 of 15 | 15 of 15 |
| Model requests | 15 | 45 (3.0 per question) |
| HTTP errors, timeouts, throttling | 0 | 0 |
| Answer verdict pass | **0 / 15** | **14 / 15** |
| Tool verdict pass | n/a | **15 / 15** (both required tools called and succeeded in every run) |
| Request latency, mean | 6.94 s | 2.68 s |
| Model time per question, mean | 6.94 s | 8.04 s |
| Runs flagged for review | 5 | 0 |

Observations:

1. **The tools were chained correctly every time.** In all 15 MCP runs the model called both required tools. B110 repeat 3, for example, listed the geographies, called the at-location tool for each of the 4 cities, then called the area mean.
2. **The baseline got the direction wrong.** In 2 of 3 runs it said Fairfax is *below* the Virginia average, quoting irradiance (kWh/m²/day) or peak sun hours. In the GSA data Fairfax is 0.08 kWh/kWp/day *above* the area mean. For B047 the baseline named Roanoke or Bristol, or declined. In the data, Roanoke ranks 7th and Bristol 8th of 10. B055 baseline repeat 3 returned an empty answer.
3. **The one MCP failure is a grader false negative.** B110 repeat 3 is correct: all four exceed the mean, with the right signed differences (0.25, 0.21, 0.10, 0.09). But it gave only the differences, not the four point values the check looks for. It needs human review. The check could accept either form in Sprint 4.
4. **Multi-tool costs more per question.** 3.0 requests per question against 2.4 for the smoke set. Model time per question was 8.0 s.

Still not covered: **multi-turn** questions (e.g. B047 followed by B048, "And how does that compare with Richmond?") need scripted follow-ups in the runner. **Cross-source** questions (GSA + NASA POWER, B069–B077) need the NASA POWER tools (01A-116). Both are in the design for 01A-153.

## Limitations

- **Small and easy.** 11 questions × 3 repeats is a smoke test. Counts this small do not support statistical claims.
- **Some checks are heuristics.** The decline, no-value and monthly checks use word and number patterns. They can be wrong both ways, so borderline runs are flagged rather than trusted.
- **The value check does not tie a number to its unit.** An answer passes if any number is within tolerance and `kWh/kWp` appears somewhere. The irradiance and range flags catch the common confusions.
- **Some expectations depend on the team's data.** Without tools the baseline cannot know the GSA values or the 26 prepared places, so it fails S01 and most value questions by construction. This is what the comparison is meant to show. It also means the baseline score is low partly because the questions are about our data.
- **Sampling is not fixed.** Temperature, top_p and seed are server defaults in both modes, so answers vary between runs.
- **One baseline prompt.** The baseline uses our shared instructions. Production ClimateGPT may use a different system prompt. A no-prompt baseline was not run.
- **No multi-turn questions; multi-tool limited to GSA.** (Multi-tool GSA questions were added on 14 October; see above.) Q04 and Q06 need two retrievals and a comparison, and the runner allows up to 4 tool rounds. But no question requires two different tools, and the runner cannot send scripted user follow-ups. NASA POWER tools do not exist yet (01A-116).
- **One host, one day.** Both runs were on one Mac within 11 minutes. The load on the shared endpoint from other users is unknown.

## What remains for the pilot (01A-153)

- Use the partner's taxonomy to build a harder question set: multi-tool, multi-turn clarification, paraphrase, negative and adversarial, and provenance. Give each question an expected outcome and grading method.
- Add scripted multi-turn conversations and resume support for long unattended runs.
- Measure capacity at a planned volume. This run gives a rough starting point: about 6.8 s of wall time per question in baseline mode and 9.1 s in MCP mode, at a 2 s pause, on easy questions.
- Decide whether to fix `temperature` and `seed` for repeatability. If fixed, apply the same values in both modes.
- Add a rubric or model-as-judge for open-ended answers, and human sampling of flagged runs.
- Rerun the comparison after the place-label fix (aliases, enum or listed names) lands on the MCP side.

## Exit criteria

- [x] Existing runner reviewed and reusable functionality identified. (See "Reuse of the 01A-121 runner".)
- [x] Baseline and MCP configurations clearly defined. (Configuration table; `config` in each evidence file.)
- [x] Existing baseline results verified for comparability, or new baseline collection planned. (No earlier no-MCP baseline existed, so a new one was collected. Both 01A-121 MCP evidence files were re-graded with the new grader and reproduce their stored verdicts.)
- [x] Same reviewed questions and scoring criteria for both configurations. (One question list and one `grade_answer`; a parity test covers it.)
- [x] Question IDs, configuration details, model responses and execution timestamps captured.
- [x] MCP tool names, arguments, returned values and errors logged where applicable. (`tool_names_sent`, and per call `arguments`, `mcp_result`, `mcp_is_error`.)
- [x] Expected outcomes and actual results recorded. (Expectations in `QUESTIONS`; per-run checks, reasons and verdicts.)
- [x] Evaluation metrics documented, including correctness, tool-selection accuracy, numerical consistency, limitations handling and latency. (Answer verdict, tool verdict and rejected calls, answer consistency across repeats and reported numbers, limitation-question group, per-request and per-question latency. Numerical consistency is measured as verdict consistency plus a list of reported numbers, not as a statistic.)
- [x] Automated scoring implemented where feasible, with human-review cases identified. (Deterministic and heuristic checks labelled; six review flags.)
- [x] Multi-step and multi-tool questions included in the comparison design. (Five 01A-151 bank questions that need two different GSA tools, run in both modes on 14 October: baseline 0/15, MCP 14/15 answers, 15/15 tool verdicts. Multi-turn and cross-source GSA + NASA POWER questions are designed for 01A-153.)
- [x] Sequential execution and endpoint resource controls incorporated. (Advisory lock, serial requests, `--pause`, `--max-requests`, stop on first endpoint error, no retries.)
- [x] A small comparative pilot completed, or documented as blocked with supporting evidence. (33 baseline and 33 MCP runs, same day, no errors. The larger capacity pilot is 01A-153.)
- [x] Results, limitations and reproducibility instructions documented.
- [ ] Independent team review completed.

## Reproduce

```bash
# MCP dependencies (MCP mode only; baseline mode needs only the standard library):
#   python3.12 -m venv .venv-mcp && .venv-mcp/bin/pip install --require-hashes -r requirements-mcp.txt
# Provide CLIMATEGPT_TEAM_A_KEY privately in the process environment (never on the command line).
.venv-mcp/bin/python -m scripts.integration.climategpt_mcp_nl --mode baseline --repeats 3 --out /path/outside/repo/baseline.json
.venv-mcp/bin/python -m scripts.integration.climategpt_mcp_nl --mode mcp --repeats 3 --max-requests 132 --out /path/outside/repo/mcp.json
# Re-grade stored evidence offline (no requests):
.venv-mcp/bin/python -m scripts.integration.climategpt_mcp_nl --regrade docs/evaluation/01A-152/baseline-2026-10-13.json --out /tmp/regrade.json
python3 -m pytest tests/unit/test_climategpt_mcp_nl.py -q
```

The live runs are opt-in and not part of CI. They use the same local advisory lock as the 01A-119 probe, so two local runs cannot overlap. Run one mode at a time. The output file must not already exist. The run exits with code 1 if it stopped early; the reason is in `execution.aborted`. Answers vary between runs, so a verifier should expect the same pattern, not the same wording or counts.
