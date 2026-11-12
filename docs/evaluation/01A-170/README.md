# 01A-170 — Smoke test and freeze of the evaluation version and question set

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-170 (part of story 01A-167)

Status: **Frozen on 31 October 2026.** Campaign commit: `7d2da23` (the merge of the freeze, pull request 110). Its code is identical to main commit `5fb8560`, on which the smoke test ran: `7d2da23` only adds documentation, the smoke-test evidence and the question bank with the frozen data version. The prerequisite pull requests were merged (01A-168, 01A-169, 01A-176, 01A-178, 01A-210, 01A-211 and 01A-212). Open: the Sprint 4 entry checklist (01A-137). Campaign runs use a worktree at `7d2da23`.

**Re-frozen on 11 November 2026 for Campaign 1: see [`docs/evaluation/01A-224/README.md`](../01A-224/README.md)** (commit `bc10701`, new question-bank checksum, grader `01A-216.2`). The configuration below is that of the 31 October freeze, which the before sample used.

## Why

Campaign 1 (01A-171) and Campaign 2 (01A-174) are only comparable if every run uses the same code, data, questions and settings. This file records those inputs once, so both campaigns can be repeated and checked.

## Partner decisions that apply (Erasmus.ai, 28 October 2026)

| Topic | Decision |
|---|---|
| Run size | The full question bank may be run |
| Requests | Sent one at a time, sequentially |
| Context limit | 65,536 tokens, input and output together |
| Cross-model diagnostic | Selected failures on Qwen3.6-35B-A3B and DeepSeek V4.1 Flash (01A-209), as evidence and not as a ranking |
| Handover | Deployment guide; the partner hosts the system |

## Frozen configuration

| Item | Value |
|---|---|
| Campaign commit | `7d2da23c1cd3d7d7a3162a6ec764d52eb202d346` (main after pull request 110; 31 October 2026). Run the campaign from a worktree at this commit |
| Code commit of the smoke test | `5fb8560ee584f43e52641ae008f92226d0e94f84` (main after PRs 102, 106, 109 and 115 merged). No code differs between this and the campaign commit |
| Clean tree | yes (`tracked_files_clean: true` in the smoke-test evidence, run on the Aurora VM at this commit) |
| NASA POWER store version | nasa-power-daily-20261027-r20261030T061501236256Z (published 2026-10-30 06:16 UTC; 1,713,972 rows; SHA-256 f572b88ec9868d9755f427f9ff18488f9321d3c7af3e133e87f8bdaa105ad13d; latest validated dates: all-sky and clear-sky irradiance 2026-10-24, cloud amount 2026-07-30, air temperature (mean, maximum, minimum) and precipitation 2026-10-27); daily update paused for the campaign window: **yes**, both cron lines (Mon–Sat 06:15 UTC daily update and Sunday 06:15 UTC 120-day refresh) paused on 30 October 2026, backup of the schedule saved on the VM; to be resumed after Campaign 2 |
| GSA release | gsa-v2.2.68-2026-05-06 |
| Model | climategpt4-moe36-int4 |
| Endpoint | models.climategpt.app, /v1/chat/completions |
| System prompt | SHA-256 MCP mode `9dfafc38daa3a9365daf550d9763fa079d7cbcd9cf9f44f6a3a6593c40948081`, baseline mode `4ac5b3ada2fbc274c3ae09e8cf9ce318d0d0239d538f4e8feca70b43db68d67e` (unchanged since the 01A-211 pilot rerun) |
| Tools offered | 7 (all MCP tools), schemas as sent are saved in `--steps-out` |
| Modes | baseline (no tools) and MCP |
| Repeats | 3 per question and mode |
| Request order | sequential, one at a time (`--pause 2`) |
| Safety net | `--continue-on-client-error`; every error is recorded against its question |
| Key | Team A key, loaded from `/etc/team-aurora/.env`; never printed or stored in any output |

## Frozen question set

Source: `docs/testing/01A-151-question-generation/question_bank.csv`, read with `--bank`. SHA-256 of the frozen bank at the campaign commit: `0bf19f1f8a1b0a172d0fd8040b71586bb1d055828eea8305e60baef818f01e53` (check with `sha256sum` before the first request). Persona and application family come from the 01A-166 index.

| Part | Count |
|---|---|
| Original bank (01A-151, 01A-166) | 250 |
| New cross-source questions (01A-168) and multi-turn conversations (01A-169) | 27 (14 rows have a `history`) |
| **Total frozen** | **277** |

By category: A 38, B 31, C 26, D 32, E 30, F 27, G 42, H 51 (total 277).

By difficulty: easy 74, intermediate 89, challenging 114 (total 277).

By customer persona: academic 103, government 95, business 46, nonprofit 29, none 4 (total 277).

By job persona (set on the 126 questions that have one; the others have none): planner 82, analyst 24, developer 19, farmer 16, homeowner 10.

By expected status: available 215, unsupported 50, error 6, unavailable 3, to be fixed by 01A-116 2, to be fixed by decision D2 1 (total 277).

By origin: 01A-166 89, claude 65, chatgpt 35, catalogue 34, gemini 27, 01A-168 15, 01A-169 12 (total 277). 11 questions use a relative date ("last week", "last seven days").

### Questions without an answer specification (human review only)

14 questions have no `answer_spec`, so the grader cannot score them automatically. They stay in the run, are recorded like all others, and are reviewed by people.

| Question | Category | Expected status | Reason |
|---|---|---|---|
| B018, B020, B021, B023 | D, E, E, E | available | Open-ended; no single calculated answer |
| B024, B025, B026 | G, G, F | available | Open-ended; no single calculated answer |
| B031, B032, B033 | G | available | Open-ended; no single calculated answer |
| B034 | D | unsupported | Expected to be declined |
| B067, B085 | E, H | to be fixed by 01A-116 | Waiting on a fix |
| B090 | H | to be fixed by decision D2 | Waiting on a decision |

No question received a specification before the freeze; the 14 stay in the run and are reviewed by people.

Expected answers were recalculated on 31 October 2026 on the Aurora VM for the frozen NASA POWER store (version 20261027) and GSA release gsa-v2.2.68-2026-05-06, with `scripts/evaluation/compute_expected_answers.py`. Result: 263 answers calculated, 0 failed, 14 without an `answer_spec`; the 26 GSA values agree with the 01A-64 raster extraction. Compared with the earlier answers (calculated on store versions 20261009, 20261020 and 20261021), no expected answer changed. Only `answer_data_version` changed, in 123 rows, which now name the frozen version.

## Run plan

| Item | Value |
|---|---|
| Runs | 277 questions × 2 modes × 3 repeats = 1,662 runs |
| Estimated time | about 16–17 hours at the pilot rate (about 148 s per question for both modes and 3 repeats at the 90th percentile, with 25 % reserve for reruns). **Corrected 12 November 2026:** the re-freeze projection was about 3 hours; Campaign 1 on the optimised version (01A-224) took **4 h 26 min** wall time for 1,662 runs (baseline 1 h 46 min; MCP 1 h 52 min of running plus a 48 min stop after a connection error), median 6.5 s per run in both modes ([01A-171 evidence](../01A-171/README.md)) |
| Batches | The runner stops at 1,000 requests per invocation (default 100), so each mode runs in batches by bank id: baseline in 2 batches (B001–B139, B140–B277) and MCP in 4 batches (B001–B069, B070–B139, B140–B208, B209–B277). Each batch writes its own evidence file; the run log (01A-171) lists them. Batches may be spread over sessions of about 8 hours |
| Start | Monday 2 November 2026, after this freeze is Done |

Commands (from the repository root, in a worktree of the frozen commit, with the key loaded from the environment and never on the command line). `--only` takes the ids of one batch; this example is the first MCP batch. Request caps are `ceil(3N × 1.2)` for baseline and `3N × 4` for MCP (N = questions in the batch):

```bash
# Baseline, batch B001-B139 (N = 139, cap 501); repeat for B140-B277 (N = 138, cap 497)
python3 -m scripts.integration.climategpt_mcp_nl --mode baseline \
  --bank docs/testing/01A-151-question-generation/question_bank.csv \
  --only $(printf 'B%03d ' $(seq 1 139)) \
  --repeats 3 --pause 2 --timeout 90 --max-requests 501 \
  --continue-on-client-error --out RUN-baseline-B001-B139.json

# MCP, batch B001-B069 (N = 69, cap 828); repeat for B070-B139 (N = 70, cap 840), B140-B208 (N = 69), B209-B277 (N = 69)
python3 -m scripts.integration.climategpt_mcp_nl --mode mcp \
  --bank docs/testing/01A-151-question-generation/question_bank.csv \
  --only $(printf 'B%03d ' $(seq 1 69)) \
  --repeats 3 --pause 2 --timeout 90 --max-requests 828 \
  --continue-on-client-error --out RUN-mcp-B001-B069.json \
  --steps-out RUN-mcp-B001-B069-steps.json
```

Output files are never overwritten. If a run stops (throttling, server error or timeout), it is resumed with `--only` for the questions not yet completed, into a new output file. Flags checked against the runner on 31 October 2026 (`--max-requests` default 100, ceiling 1,000; `--timeout` default 60, 90 used as in the pilot rerun). The exact batch files and times are recorded in the 01A-171 run log.

## Smoke test (before the freeze)

Each of the seven MCP tools called successfully through ClimateGPT and the runner, with step records written and zero HTTP errors. Run on the Aurora VM at `5fb8560` on 31 October 2026, one request at a time, one repeat per question, against the pinned store: 7 questions, 17 model requests, all HTTP 200, 0 tool errors, 7 tools offered in each run. 6 of 7 questions graded pass; the four evidence and step-record files are kept in [`smoke-test-2026-10-31/`](smoke-test-2026-10-31/) (the first, `smoke-20261031-mcp.json`, holds the run configuration: commit, clean tree, system prompt hashes). They are not part of the campaign. The Team A key appears in none of them (checked before copying), and the local folder path in the `evidence_file` field of the two step records was replaced with the file name.

| # | Tool | Test question | Result |
|---|---|---|---|
| 1 | GSA annual PV potential at a location | B001 | Passed: tool 1 called, answer graded pass |
| 2 | GSA annual PV potential, area mean | B007 | Passed: tool 2 called, answer graded pass |
| 3 | Compare GSA PV potential between locations | B004 | Passed: tool 3 called, answer graded pass |
| 4 | NASA POWER daily values at a location | B038 | Passed: tool 4 called, answer graded pass |
| 5 | NASA POWER seasonal cycle at a location | B059 | Passed: tool 5 called, answer graded pass |
| 6 | Compare NASA POWER periods at a location | B065 | Passed: tool 6 called, answer graded pass |
| 7 | List available sources and locations | P-B082 (pilot set); also called by B038 | Tool 7 called and returned; HTTP 200. The answer was graded fail because ClimateGPT did not decline a request for every day of 2020 (the 31-day limit); a model result, not a tool fault |

## Entry conditions

- [x] 01A-168, 01A-169, 01A-176, 01A-178, 01A-210, 01A-211 and 01A-212 merged
- [x] Smoke test passed with zero HTTP errors
- [x] Main commit recorded and the tree is clean
- [x] Store version pinned and recorded
- [x] Expected answers recalculated for that store version
- [x] Question set frozen and the 14 human-review questions listed
- [x] Run configuration recorded (this file)
- [ ] All entry conditions in the Sprint 4 test plan (01A-137) ticked

## Changes after the freeze

Any change to code, data, questions or settings after the freeze is listed here with its date, reason and the card that approved it.

| Date | Change | Reason | Card |
|---|---|---|---|
| 3 November 2026 | MCP server: the NASA POWER store is indexed in memory once per data version (`src/mcp/nasa_power_index.py`; `NASA_POWER_INDEX=off` restores the old scan) and an optional result cache is added (`NASA_POWER_RESULT_CACHE`, off by default). Runner: explicit `--no-pause` option (the default pause stays 2 s), one request at a time under the run lock as before; tool-call duration is recorded in the evidence. The transport (`scripts/climategpt_validation/probe.py`) reports a connection reset after connect as `connection_error` instead of crashing the run (found in pilot rerun 1, attempt 1). Tool schemas, descriptions, results and answers are unchanged. Under the agreed plan these changes go into the re-freeze (01A-224) and the optimised Campaign 1 | Runtime. An MCP run took 14.7 s on the VM (01A-180): model 49 %, routine pauses 27 %, NASA tool calls 23 % (5.7 s per call, each one reading the 1.7-million-row CSV). Offline replay of all stored NASA calls gives identical results with the index and the old reader ([01A-219 evidence](../01A-219/README.md)). Measured live in pilot reruns after 01A-223 (Pooja's updated plan), with Matt's and Pooja's approval: rerun 1 at 8.0 s per MCP run; rerun 2 is a matched reference run at `7d2da23` | [01A-219](https://daencapstone.myjetbrains.com/youtrack/issue/01A-219) ([pull request 122](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/122), merged 3 November 2026) |
| 5 November 2026 | Campaign 2 model-facing tool-output compaction added one tool at a time: NASA POWER seasonal cycle `01A-216-v1.1r2`, NASA POWER period comparison `01A-216-v1.2r1`, and GSA two-location comparison `01A-216-v1.3r1`. Source ADR-0002 records remain unchanged. Apart from the new seasonal `mean_daily_over_period` output, repeated metadata is compacted at the MCP boundary, full results remain available through the opt-in local audit path, and only the compact representation is returned to the model. Same-sample measurement evidence is recorded under `docs/evaluation/01A-216/`; the affected-question regression gate is completed per retained version before Campaign 2 use. **Introduced for Campaign 2 evaluation; after the 01A-224 re-freeze, the optimised version is also the planned Campaign 1 configuration**, subject to the 01A-178 regression decision. | Reduce model-context growth from remaining large tool results while preserving attribution, limitations and exact scientific values | [01A-216](https://daencapstone.myjetbrains.com/youtrack/issue/01A-216) / [01A-178](https://daencapstone.myjetbrains.com/youtrack/issue/01A-178) |
| 7 November 2026 | Offline evaluation grader updated to `01A-216.1`: the purpose-built GSA comparison tool is accepted as a valid point-value source for `gsa_minus_area` grading such as B254. No stored model responses, MCP tool results, source data, or model-facing payloads were changed; the same frozen rerun evidence was regraded offline. | Correct evaluator handling of valid GSA comparison-tool evidence | [01A-216](https://daencapstone.myjetbrains.com/youtrack/issue/01A-216) |
| 2026-11-03 | Opt-in runner limits added: `--max-user-turns`, `--max-model-requests-per-case`, `--max-tool-calls-per-response`, `--max-duplicate-calls` and `--max-network-retries`. Each stops a case with an explicit `stop_reason` (max_turns, budget, duplicate_loop, timeout). All are off by default, so Campaign 1 runs unchanged (`MAX_ROUNDS = 4` per user turn). **Used from Campaign 2 only**, and for the cross-model runs (01A-209). Turn limit **agreed at the 3 Nov 2026 partner meeting: 5 user turns**. Campaign 2 applies it through `scripts/evaluation/run_campaign_2.sh` (`--max-user-turns 5`), keeping the cap of 4 model requests per user turn. The frozen commit and batch plan are filled in at the 01A-224 re-freeze; see `docs/evaluation/01A-217/README.md`. | Partner, 3 November: limit repetitive tool-call loops | [01A-217](https://daencapstone.myjetbrains.com/youtrack/issue/01A-217) |
| 6 November 2026 | Added a pre-send token gate to `scripts/integration/climategpt_mcp_nl.py`. When the pinned Qwen3.6-35B-A3B tokenizer and chat template are supplied (`--tokenizer`, `--chat-template`; Campaign 2 always supplies them), every model request is counted immediately before transport. The gate records component counts and supports configurable limit, output allowance, safety margin and reconciliation offset. Without the files a run counts nothing and records `mode: disabled`, so the frozen Campaign 1 command line and behavior are unchanged; with the files the default mode is `log-only`; `enforce` (a total equal to the limit is refused; opt-in, not used by Campaign 2) blocks an oversize request before transport and records `context_budget_exceeded`. Offline replay of a reproducible 605-request stored set matched server `prompt_tokens` exactly (605/605, offset 0). The earlier +35 result was traced to seven `additionalProperties` schema fields and is retained in the 01A-220 evidence as a superseded counting result. | Partner, 3 November: count every complete request before sending and keep production context within a configurable token budget | [01A-220](https://daencapstone.myjetbrains.com/youtrack/issue/01A-220) |
| 2026-11-04 | MCP server: optional Streamable HTTP transport (`python -m src.mcp.server --transport http` or `MCP_TRANSPORT=http`; new `src/mcp/http_transport.py`, endpoint `/mcp`, health check `/health`, settings `MCP_HTTP_HOST`, `MCP_HTTP_PORT`, `MCP_HTTP_PATH`, `MCP_HTTP_ALLOWED_HOSTS`). stdio stays the default and is unchanged; tool names, schemas, descriptions and results are identical over both transports. **Not used by Campaign 1 or Campaign 2**: the runner starts the server over stdio and does not pass `MCP_TRANSPORT`. See [`docs/mcp/01A-214-http-transport.md`](../../mcp/01A-214-http-transport.md) | Partner, 3 November: HTTP for deployment, no authentication at the MCP layer | [01A-214](https://daencapstone.myjetbrains.com/youtrack/issue/01A-214) |
| 11 November 2026 | Re-freeze before Campaign 1 at main commit `bc10701`. Grader and question bank corrected (01A-179, pull request 136): runner grader `01A-216.2`, answer checklist `01A-154.2`, bank rows B016, B017, B024 and B025 changed, question bank SHA-256 now `c0df51151c5b8b50a3f87e1eadb8c8ae4e82cc49cad0a3022774b36ad1e98b59` (277 questions, same ids). The optimised version (index, compact results, runner limits, token counter, all listed above) is the Campaign 1 configuration. Smoke test passed on the VM (six questions 6 of 6, seven tools called, 0 endpoint errors); `NASA_POWER_STORE` must be set when the runner starts. | Campaign 1 must run on the optimised version with the corrected grader and bank | [01A-224](https://daencapstone.myjetbrains.com/youtrack/issue/01A-224) / [01A-179](https://daencapstone.myjetbrains.com/youtrack/issue/01A-179) |
| 11 November 2026 | Runner: optional client-side conversation memory, `--conversation-memory ledger` (new `scripts/integration/conversation_memory.py`; settings `--memory-dialogue-turns`, `--memory-max-facts`). With it, each MCP request carries a bounded view built from the full conversation: the system prompt with a fact ledger (facts from earlier turns' tool results and the user's own words), the last completed turn, and the current turn with its tool calls and results. Earlier turns' tool results are not resent; the evidence keeps the full conversation. The first turn of a conversation and every single-turn question are unchanged. **Off by default and not used by Campaign 1**; not applied in baseline mode. Using it in Campaign 2 is decided after a live check of the 14 multi-turn cases, which runs only after Campaign 1 with Matthew's and Pooja's approval. `run_campaign_2.sh` is not changed. See [`docs/evaluation/01A-221/README.md`](../01A-221/README.md) | Partner: do not repeat the full context in every query. The 01A-169 multi-turn dry run reached 21,361 prompt tokens because earlier tool results were resent in full | [01A-221](https://daencapstone.myjetbrains.com/youtrack/issue/01A-221) |
| 11–12 November 2026 | Campaign 1 run at `bc10701` with the 01A-224 commands. Differences from the 31 October commands: `--no-pause` instead of `--pause 2`, and `--steps-out` added to the two baseline batches (MCP already had it). During the run: MCP batch B001–B069 stopped at B022 repeat 1 on a `connection_error` (22:06:53 UTC). That file was kept and the batch was completed with `--only` into two new files: `-resume1` (B022–B069, 3 repeats, cap 576) and `-resume2` (B001–B021, `--repeats 2`, cap 168; its repeats are labelled 1–2 but are repeats 2–3, because the runner cannot select a single repeat). No code, data, question or other setting changed; HEAD, tree, bank checksum, store version and the tool-schema hash were the same before and after | `--no-pause` and `--steps-out` from the re-freeze plan; resume because the runner aborts on a connection error | [01A-171](https://daencapstone.myjetbrains.com/youtrack/issue/01A-171) |
| 12 November 2026 | Runner: `--compare {qwen3.6-35b-a3b\|deepseek-v4.1-flash}` sends the same questions, system prompt, MCP tool schemas, `tool_choice` and `max_tokens` 2,048 to a comparison model through OpenRouter, with the provider pinned (Qwen on Parasail fp8, DeepSeek on Inference.net fp8, no fallback), a 65,536-token guard (`context_over_limit` recorded, campaign continues), and provider and cost recorded per request. Without `--compare` the runner still accepts only ClimateGPT and behaves as before. **Not part of the frozen Campaign 1 commit; merges after Campaign 1.** See [`docs/evaluation/01A-209/README.md`](../01A-209/README.md) | Partner, 28 October and 3 November: compare selected failure cases with Qwen3.6-35B-A3B and DeepSeek V4.1 Flash | [01A-209](https://daencapstone.myjetbrains.com/youtrack/issue/01A-209) ([pull request 113](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/113)) |
