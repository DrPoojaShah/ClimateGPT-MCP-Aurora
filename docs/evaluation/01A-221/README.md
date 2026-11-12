# 01A-221: Client-side conversation memory (fact ledger)

YouTrack: [01A-221](https://daencapstone.myjetbrains.com/youtrack/issue/01A-221) · Verifier: Matthew (jkope) · Part of 01A-175

Status: **built and tested offline. Off by default. Not used by Campaign 1.** The live check of the 14 multi-turn cases (exit criterion 7) ran on 11 November 2026, after Campaign 1 finished (7:43 PM ET), with Matthew's and Pooja's approval: 42 of 42 runs pass, against 41 of 42 in Campaign 1.

## Why

The model is stateless, so the client resends the conversation on every request. Until now the runner resent everything, including the full tool results of earlier turns. In the 01A-169 multi-turn dry run this gave requests of 19,000 to 21,000 tokens (largest 21,361). The partner asked us not to repeat the full context in every query.

## What changes

The runner now keeps two things apart.

| | Audit log | Request view |
|---|---|---|
| What it is | Every message of the conversation: questions, tool calls, raw tool results, answers | What one model request carries |
| Where it is | The evidence file (`tool_calls`, `earlier_turns`, and `messages` with `--steps-out`) | Built again for every request from the audit log |
| Changed by this task | No. It is complete, as before | Yes, when `--conversation-memory ledger` is set |

With `--conversation-memory ledger` (MCP mode), a request carries, in this order:

1. the system prompt, unchanged, followed by the **fact ledger**;
2. the tool schemas, unchanged;
3. a short **dialogue window**: the last completed turn, as the exact user question and the final answer;
4. the **current turn**, unchanged: the user question and every tool call and tool result of this turn.

Earlier turns' tool calls and tool results are never resent. A call and its result are always left out together, so no tool-call ID is left without its result or its call.

What does not change:

- The first turn of a conversation. There is nothing to remember yet, so the request is the same as before. Single-turn questions are not affected at all.
- The current turn's tool results. They are sent in full, in the compact formats of 01A-176 and 01A-216.
- The tool schemas (about 4,792 tokens on every MCP request, 01A-215). Shortening them is 01A-178.
- The baseline mode. It has no tool results, so the option is not applied there and the evidence says so.
- The default. Without the option the runner sends the whole conversation, exactly as at the Campaign 1 re-freeze (01A-224).

The code is in [`scripts/integration/conversation_memory.py`](../../../scripts/integration/conversation_memory.py). It has no project imports: it reads the messages of the audit log and nothing else.

## Ledger design

### Where the facts come from

Two sources only:

1. **Tool results of the earlier turns.** Each fact is read from the stored result of one tool call.
2. **The user's own words.** The exact text of the earlier user questions.

The ledger never reads the model's answers, the model's reasoning, the expected answers or any question-bank label. No model call is made to summarise anything. The model's reasoning is never resent (it never was).

### Fields of a fact

| Field | Content | Example |
|---|---|---|
| `turn` | The user turn that established the fact | 1 |
| `evidence` | The tool call it came from, as numbered in the audit log (`call_1`, `call_2`, ... in `context.messages` of the step file) | `call_1` |
| `tool` | The tool that returned it | `get_global_solar_atlas_annual_pv_power_potential_at_location` |
| `place` | Place or area name | `Madrid, Spain` |
| `parameter` | Parameter and source code | `air_temperature_mean (T2M)`, `PVOUT` |
| `period` | Date, date range, years or "long-term average" | `2023-07-26`, `2011-2020` |
| `statistic` | What the value is | `value`, `mean`, `highest daily value in 2023-07-01 to 2023-07-31`, `difference, Madrid, Spain minus Berlin, Germany` |
| `value` | The value exactly as the tool returned it (no rounding) | `4.5320000648498535` |
| `unit` | Unit | `kWh/kWp/day` |
| `status`, `reason` | Status and reason of the result, also when there is no value | `unsupported (temporal_not_available)` |
| `provisional` | The provisional flag of the result | shown only when true |
| `coverage` | Coverage and completeness, when the result has them | `0.973362 (partial)`, `10 of 10 years` |
| `note` | What was left out and how to get it back | `annual means are not kept; call the tool again for them` |

### How facts are added

| Tool result | Facts kept |
|---|---|
| GSA value at a location, GSA area mean | One fact: place, PVOUT, value, unit, status, coverage |
| GSA comparison of two locations | Each location's value, and the difference with its direction written with the two place names, the relative difference and the threshold flag |
| NASA POWER daily values, 1 to 3 days | One fact per day |
| NASA POWER daily values, more than 3 days | Two facts: the highest and the lowest value, each with its date. The note says how many values the series had |
| NASA POWER seasonal cycle | One fact: the twelve monthly means, the highest and lowest month, the seasonal range and the mean over the period |
| NASA POWER comparison of two periods | The mean of each period, and the difference with its direction, the relative difference and the year-to-year standard deviation |
| Any result with a status but no value (`unsupported`, `unavailable`, `error`, or the 01A-217 budget message of a call that did not run) | One fact with the status, the reason and the message. The place, the parameter and the dates or years are taken from the arguments of the call, so the ledger says which call failed |
| The list of sources and locations, or a result in a format the client does not know | One line that says the result is not kept and that the tool must be called again |

The result formats before 01A-176 and 01A-216 are read as well, so the stored runs can be replayed.

The same fact is kept once, even if several calls returned it.

**User selections.** The dialogue window sends the last completed turn word for word. The questions of the turns before it are quoted in the ledger (`- [turn 1, user] "..."`), so every earlier user question reaches the model exactly once.

### What is dropped

- The raw tool results of earlier turns, and the tool calls that produced them.
- The days of a long daily series other than the highest and the lowest.
- The annual means of a period comparison.
- Source metadata that does not change the answer: record identifiers, coordinates of the grid cell, source product and version, schema versions, the text of the limitations, and the detail after "long-term average" in the GSA period description.
- The list of sources and locations.
- The final answers of turns before the dialogue window. (The answer of the last turn is sent in the window.)

When something is dropped, the ledger says so in the fact's note, and its first line tells the model: "If you need a value that is not listed here, call a tool again. Do not guess a value." The retrieval then happens inside the normal request budget of the turn (`MAX_ROUNDS`, the 01A-217 limits and the 01A-220 gate all still apply).

### Limits

| Setting | Default | Meaning |
|---|---|---|
| `--memory-dialogue-turns` | 1 | Completed turns sent word for word before the current question |
| `--memory-max-facts` | 40 | Most facts in the ledger. The oldest are dropped first, and the ledger says how many |
| Earlier answer | 2,000 characters | A longer answer in the dialogue window is cut at a paragraph or sentence end, with a line that says so |
| Earlier user question in the ledger | 600 characters | Same rule |
| Daily series kept in full | 3 values | Longer series keep the highest and the lowest |

### Examples

B253 (three turns: Madrid, then Berlin, then "What is the difference between the two?"). The ledger sent in the third turn, from the stored before-sample run:

```text
- [turn 1, user] "What is the typical solar PV potential in Madrid?"
- [turn 1, call_1] Madrid, Spain; PVOUT; long-term average; value: 4.5320000648498535 kWh/kWp/day; status available
- [turn 2, call_2] Berlin, Germany; PVOUT; long-term average; value: 2.931999921798706 kWh/kWp/day; status available
```

B256 (the hottest day in Phoenix in July 2023, then "How much rain fell in Phoenix on that day?"):

```text
- [turn 1, call_1] Phoenix, US; air_temperature_daily_maximum (T2M_MAX); 2023-07-26; highest daily value in 2023-07-01 to 2023-07-31: 47.49 degC; status available; series of 31 daily values, 31 with a value; only the highest and the lowest are kept, call the tool again for any other day
- [turn 1, call_1] Phoenix, US; air_temperature_daily_maximum (T2M_MAX); 2023-07-31; lowest daily value in 2023-07-01 to 2023-07-31: 40.51 degC; status available; series of 31 daily values, 31 with a value; only the highest and the lowest are kept, call the tool again for any other day
```

The follow-up needs the place and the exact day (2023-07-26). Both are in the ledger, and the last answer is in the dialogue window. The rainfall is then fetched with a new tool call for that one day.

## How to use it

```bash
python3 -m scripts.integration.climategpt_mcp_nl --mode mcp \
  --conversation-memory ledger \
  --bank docs/testing/01A-151-question-generation/question_bank.csv --only B253 B256 \
  --out RUN-evidence.json --steps-out RUN-steps.json
```

What the evidence records:

| Where | Content |
|---|---|
| `config.conversation_memory_01A_221` | The mode (`off` or `ledger`), the version (`01A-221.1`) and the limits |
| each request, `conversation_memory` | Turn, facts in the ledger, facts dropped, earlier tool results not resent, messages in the audit log and messages sent |
| each request, `messages` and `request_bytes` | The request that was sent (the view) |
| each record, `conversation_memory.ledgers` | The ledger of every follow-up turn: its text and its facts |
| each record, `messages` (with `--steps-out` only) | The audit log: every message in full. Without `--steps-out` the evidence still has `tool_calls` (every raw tool result), `earlier_turns` and the ledgers, but not `messages`, so a run with the memory on should always pass `--steps-out` |

In the step file, `run.conversation_memory_01A_221` and `context.conversation_memory` carry the same information. `scripts/evaluation/token_profile.py` reads the setting and profiles the view that was sent, so the profile of a run with the memory on stays exact.

The memory works together with the earlier options. The 01A-220 token gate counts the view, because it counts the request at the moment it is sent. The 01A-217 limits count requests and tool calls as before.

## Replay on stored runs

`scripts/evaluation/memory_replay.py` rebuilds every stored request of the multi-turn MCP runs and counts it twice: as it was sent, and as the view. It sends no request and calls no tool. Three stored sets are replayed:

| Stored run | What it is |
|---|---|
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | The multi-turn dry run named on the card: the 14 conversations, one repeat, 27 October |
| `01A-223/01A-223-mcp-20261103-steps.json` | The before sample (frozen version of 31 October): the same 14 conversations |
| `01A-216/final-format-all-affected/steps.json` | The runs of 7 November with the compact tool results now on main: 9 of the 14 conversations, three repeats |

**Result (prompt tokens).** A replay is a projection, not a live result.

<!-- replay-result:start -->
Counting method for the view: the pinned 01A-220 tokenizer and chat template.

| Stored run | Conversations | Requests | Largest request before | Largest request after | Follow-up turns: before | Follow-up turns: after | First request of a follow-up turn: after |
|---|---|---|---|---|---|---|---|
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | 14 | 59 | 21,361 | 18,997 | 21,361 | 13,476 | 5,565 |
| `01A-216/final-format-all-affected/steps.json` | 27 | 118 | 11,308 | 9,087 | 11,308 | 9,078 | 5,889 |
| `01A-223/01A-223-mcp-20261103-steps.json` | 14 | 56 | 21,469 | 13,761 | 21,469 | 13,761 | 5,777 |

* `01A-169/dry-run-mcp-2026-10-27-steps.json`: all follow-up requests together go from 307,669 to 191,147 prompt tokens (38 % less). The largest follow-up request after the change (B259, 13,476 tokens) is made of 4,530 tokens of tool schemas, 7,996 of the current turn's tool results, and 950 of everything else. In the first request of a follow-up turn, everything except the tool schemas is 526 tokens at the median and 1,035 at most.
* `01A-216/final-format-all-affected/steps.json`: all follow-up requests together go from 454,456 to 381,048 prompt tokens (16 % less). The largest follow-up request after the change (B259, 9,078 tokens) is made of 4,792 tokens of tool schemas, 3,248 of the current turn's tool results, and 1,038 of everything else. In the first request of a follow-up turn, everything except the tool schemas is 739 tokens at the median and 1,097 at most.
* `01A-223/01A-223-mcp-20261103-steps.json`: all follow-up requests together go from 248,911 to 186,125 prompt tokens (25 % less). The largest follow-up request after the change (B259, 13,761 tokens) is made of 4,792 tokens of tool schemas, 7,996 of the current turn's tool results, and 973 of everything else. In the first request of a follow-up turn, everything except the tool schemas is 664 tokens at the median and 985 at most.

The tool schemas are 4,530 to 4,792 tokens of every request in these runs.
The fact ledger is 187 tokens at the median and 521 at most.
Views that resend an earlier tool result or leave a tool-call ID unpaired: 0 of 233 requests.
Stored conversations whose ledger holds every fact the follow-up needs: 55 of 55.
<!-- replay-result:end -->

How to read it:

- "Largest request" covers every request of the conversations, the first turn included. The first turn is not changed by the memory, so a large tool result in the first turn (B256 in the dry run: 31 daily values in the format before 01A-176) stays the largest request.
- "Follow-up turns" are the requests the memory acts on.
- "First request of a follow-up turn" is the request that carries the memory and the new question, before any new tool call. Almost all of it is the tool schemas.

The card projected a multi-turn maximum of about 4,600 tokens. The replay does not reach that figure, and this change alone cannot. Two parts of every request are outside this task:

- the tool schemas: 4,530 tokens in the dry run of 27 October and 4,792 tokens in the runs since the first freeze. Shortening them is 01A-178;
- the current turn's tool results, which are sent in full. They are the largest part of the largest follow-up requests above. The compact formats of 01A-216 already cut them: in the follow-up turn of B259 they are 7,996 tokens in the dry run and in the before sample, and 3,248 tokens with the formats now on main.

What the memory controls is everything else: the system prompt with the ledger, the dialogue window and the question. That part is about 500 to 750 tokens at the median in the first request of a follow-up turn, and at most about 1,100. Before the change, the same part of those requests was up to about 14,500 tokens.

Full tables, per conversation and per request: [`replay/memory-replay-summary.md`](replay/memory-replay-summary.md) and [`replay/memory-replay-requests.csv`](replay/memory-replay-requests.csv).

To reproduce (from the repository root, with the pinned tokenizer files of 01A-220 in `~/01A-220-tokenizer/`):

```bash
python3 -m scripts.evaluation.memory_replay \
  --steps docs/evaluation/01A-169/dry-run-mcp-2026-10-27-steps.json \
          docs/evaluation/01A-223/01A-223-mcp-20261103-steps.json \
          docs/evaluation/01A-216/final-format-all-affected/steps.json \
  --tokenizer ~/01A-220-tokenizer/tokenizer.json \
  --chat-template ~/01A-220-tokenizer/tokenizer_config.json \
  --out docs/evaluation/01A-221/replay
```

### The 14 multi-turn cases

For each of the 14 conversations of the bank (B048, B068, B251 to B262), `FOLLOW_UP_NEEDS` in the replay script lists what the follow-up question needs from the earlier turns: the place, the parameter or the period the user refers to with "that", "there", "the two" or "the same day". The list was written by hand from the wording of the conversations, not from the expected answers. The replay and a unit test check that the ledger built from the stored run holds every one of them, with a value. The summary file has the table.

## Tests

`tests/unit/test_conversation_memory.py` (offline, no network, no MCP server):

| Exit criterion | Tests |
|---|---|
| The request view is separate from the audit log, and the audit log still holds the full messages | `test_runner_with_memory_sends_the_view_and_keeps_the_full_audit_log`, `test_view_is_system_with_ledger_then_dialogue_window_then_current_turn` |
| Earlier turns' tool results are never resent; no tool-call ID without its result or its call | `test_earlier_tool_results_are_never_resent`, `test_stored_requests_never_resend_earlier_results_or_orphan_a_call_id` (every stored request of the three sets) |
| The 14 multi-turn cases on stored data, including B253 and B256 | `test_the_14_stored_conversations_keep_the_facts_the_follow_up_needs`, `test_stored_b253_and_b256_facts`, `test_the_bank_has_14_multi_turn_cases_and_each_has_its_needs` |
| The ledger is never built from expected answers or bank labels | `test_ledger_is_never_built_from_expected_answers_or_bank_labels` (reading such a field before the request leaves raises), `test_ledger_reads_only_the_audit_log` |
| Prompt tokens before and after (replay) | `test_replay_counts_before_and_after_and_finds_no_problem` |
| Live check compared with Campaign 1 | `test_live_check_is_compared_with_campaign_1_run_by_run`, `test_live_check_tool_writes_its_three_files` |
| Default unchanged | `test_runner_default_is_off_and_sends_the_whole_conversation`, and the existing runner tests, which pass unchanged |

Other tests cover each result format, the status and reason of a result without a value, an error result that still names the place, parameter and period of its call, the provisional and coverage flags, the limits, the shortened answer, the settings and the step record.

## Live check

Exit criterion 7 asks for a live check of the 14 multi-turn cases, only after Campaign 1 and with Matthew's and Pooja's approval, with the scores compared with Campaign 1. Campaign 1 finished on 11 November 2026. Matthew approved and ran it that evening, and Pooja reviewed the result and approved it. The run, on the Aurora VM, one request at a time, at the commit that has this change, with `--steps-out` so that the full audit log is kept:

```bash
set +x; set -a; source /etc/team-aurora/.env; set +a
export NASA_POWER_STORE=/srv/team-aurora/data/nasa_power_sprint3
python3 -m scripts.integration.climategpt_mcp_nl --mode mcp \
  --bank docs/testing/01A-151-question-generation/question_bank.csv \
  --only B048 B068 B251 B252 B253 B254 B255 B256 B257 B258 B259 B260 B261 B262 \
  --repeats 3 --no-pause --timeout 90 --continue-on-client-error --max-requests 348 \
  --conversation-memory ledger \
  --out docs/evaluation/01A-221/live-check/01A-221-live-mcp.json \
  --steps-out docs/evaluation/01A-221/live-check/01A-221-live-mcp-steps.json
```

The command is the Campaign 1 MCP command (same bank, three repeats, `--no-pause`, 90 s timeout, `--continue-on-client-error`, no token files) with one difference: `--conversation-memory ledger`. The code is the Campaign 1 commit plus this change.

At most 348 requests: 29 user turns (13 conversations of two turns and B253 with three), up to 4 requests per turn, three repeats. The stored runs used 56 to 59 requests for one repeat. Compare with the same 14 cases of Campaign 1: answer and tool pass counts per case, the largest request, and any case where the model had to call a tool again for a fact that the ledger did not keep. If a case that passes in Campaign 1 fails here because a needed fact was missing, the ledger rule is corrected before the memory is used in Campaign 2. `scripts/evaluation/run_campaign_2.sh` is not changed by this task; using the memory in Campaign 2 is decided after the live check.

After the run, `scripts/evaluation/memory_live_check.py` compares it with the Campaign 1 MCP runs of the same 14 questions. Both sides are graded again offline with the same grader, and the tool reports the answer, tool and overall passes per question, the endpoint errors, the largest request, and the requests and tool calls per run. The automatic verdicts are a first pass: Matthew and Pooja review the answers.

### Result

<!-- live-check:start -->
Live check: 42 runs of 14 multi-turn questions with the memory on (`01A-221-live-mcp.json`), compared with the 42 Campaign 1 MCP runs of the same questions. Both sides were graded again offline with the same grader (`01A-216.2`). Automatic verdicts only; the answers are reviewed by the verifiers.

| | Campaign 1 (memory off) | Live check (memory on) |
|---|---|---|
| Runs | 42 | 42 |
| Endpoint errors | 0 | 0 |
| Answer pass | 41 of 42 | 42 of 42 |
| Tool pass | 42 of 42 | 42 of 42 |
| Overall pass | 41 of 42 | 42 of 42 |
| Largest request (prompt tokens) | 13,386 | 10,931 |
| All prompt tokens | 1,147,100 | 1,035,716 |

Questions with a lower overall pass rate than in Campaign 1: none. With a higher one: B262. Runs that carried the memory evidence: 42 of 42.
<!-- live-check:end -->

How it was run (Matthew, Aurora VM, 11 November 2026, 10:12 to 10:20 PM ET): 174 requests, one at a time, no request errors, no timeouts, no ledger facts dropped. Two differences from the command above, neither of which changes what is sent to the model:

- The run is at commit `941a144`. The commits after it add only the comparison tool, its tests and this text; the runner and the memory code are the same.
- The run also had `--tokenizer` and `--chat-template` (`~/01A-220-tokenizer/`), so each request carries a `token_budget` record. The token gate was in log-only mode.

Files: [`live-check/01A-221-live-mcp.json`](live-check/01A-221-live-mcp.json), [`live-check/01A-221-live-mcp-steps.json`](live-check/01A-221-live-mcp-steps.json), and the comparison per question in [`live-check/comparison-with-campaign-1.md`](live-check/comparison-with-campaign-1.md) (Campaign 1 files from `docs/evaluation/01A-171/`, PR #105).

To look at in the review of the answers: in B254 repeat 2 the model asked again for Richmond, Roanoke and Blacksburg within the first turn, which is why B254 has the one larger request (10,931 against 10,171). B262 is larger by 116 tokens. Both pass.

## Exit criteria

- [x] Ledger design documented: fields, how facts are added from tool results and user selections, and what is dropped (this file)
- [x] Request-view builder is separate from the audit log, and the audit log still holds the full messages
- [x] A test shows earlier turns' tool results are never resent, and that no tool-call ID is left without its result or its call
- [x] The 14 multi-turn bank cases checked on stored data: the facts needed for each follow-up are present, including B253 and B256
- [x] A test shows the ledger is never built from expected answers or bank labels
- [x] Prompt tokens of the stored multi-turn requests measured before and after (replay), with the maximum reported
- [x] Live check of the 14 multi-turn cases only after Campaign 1 and with Matthew's and Pooja's approval; scores compared with Campaign 1
- [x] Change listed in the "Changes after the freeze" table; unit tests added and passing in CI
- [ ] Pull request reviewed and merged
- [ ] Verifier: @jkope
