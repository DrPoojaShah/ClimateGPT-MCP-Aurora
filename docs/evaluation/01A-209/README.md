---
date: 2026-10-30
issue: 01A-209
author: John Matthew Kope
status: in review (comparison runs done 2026-11-12)
---

# 01A-209: Cross-model diagnostic of Campaign 1 failures

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-209

Cross-model diagnostic of Campaign 1 failures: the same questions, system prompt, MCP tool schemas and frozen data are sent to Qwen3.6-35B-A3B and DeepSeek V4.1 Flash, and each model's first incorrect step is compared with ClimateGPT's recorded Campaign 1 runs.

## Exit criteria

Copied from the live YouTrack card on 2026-11-12; the card is the authority.

- [x] Selected Campaign 1 failure cases listed, with question IDs and the cause recorded in 01A-172 / 01A-177. See [Selected cases](#selected-cases)
- [x] Access to Qwen3.6-35B-A3B and DeepSeek V4.1 Flash confirmed and documented (endpoint and configuration; no keys in any file). See [Access check](#access-check-2026-10-30)
- [x] Partner acceptance of the two comparison models recorded (3 November 2026), with the guidance that the results show how models differ and are not a ranking. See [Partner acceptance](#partner-acceptance-3-november-2026)
- [x] Each selected case run on both comparison models with identical context, 3 repeats, with providers pinned and requests sent one at a time, and records saved under docs/evaluation/
- [x] First incorrect step recorded for ClimateGPT and both comparison models for every case
- [x] Tool calls, prompt and completion tokens, time and cost per case recorded for each model, with any repeated or looping tool calls noted
- [x] Each case classified as likely context problem (system prompt, tool descriptions, metadata or output format), ClimateGPT-specific, or unclear, and the context problems handed to 01A-178
- [x] Results described as diagnostic evidence about how the models differ, not a model ranking
- [ ] The --compare runner change (pull request 113) merged after Campaign 1 and listed in the "Changes after the freeze" table (listed 2026-11-12; merge pending)
- [ ] Results README reviewed and merged
- [ ] Verifier: @ppotnuru

## Partner acceptance (3 November 2026)

At the 3 November 2026 partner meeting the partner accepted Qwen3.6-35B-A3B and DeepSeek V4.1 Flash as comparison models: "Qwen and DeepSeek are acceptable. The value is in comparing differences in model behaviour, not ranking models; Qwen is a useful comparison for ClimateGPT." Source: *Team Aurora - Token and Runtime Optimization Brief 2026-11-03*, partner feedback section (Teams > Team Aurora > Files > DRAFTS > JOHN MATTHEW KOPE). The results below are therefore diagnostic evidence about how the models differ, not a model ranking.

## Selected cases

Campaign 1 ran at `bc10701` (01A-171). Its full-bank failures are not yet diagnosed (01A-177 part 2), so the cases are the MCP failures that 01A-177 part 1 (before sample) diagnosed with primary cause **model** and that failed again in at least one Campaign 1 MCP repeat (automatic regrade, `docs/evaluation/01A-171/regrade-RUN-mcp-*.json`). The 01A-177 causes are proposed and still to be confirmed by a person.

| Question | Category | Campaign 1 MCP verdicts (r1, r2, r3) | 01A-177 first incorrect step | 01A-177 cause and explanation (short) |
|---|---|---|---|---|
| B024 | G Decision support | fail, pass, pass | `final_answer` | model: ranked candidates from 13 tool calls but framed as screening; no decision made |
| B026 | F Cross-source | pass, fail, pass | `final_answer` | model: answers "Yes" for all locations from one example (Phoenix) without saying so |
| B027 | F Cross-source | pass, fail, pass | `tool_selection` | model: says GSA has no monthly pattern, then asks the user instead of calling the NASA seasonal-cycle tool it names |
| B182 | D Seasonal | fail, fail, fail | `final_answer` | model: June is right, but it recommends outreach timing, a policy recommendation the data cannot support |
| B246 | D Seasonal | fail, fail, fail | `final_answer` | model: seasonal values right, but it recommends a launch month |

Not selected: B075, B077 and B157 (cause model in 01A-177, but 3 of 3 passes in Campaign 1), and the 01A-177 `mcp_design`, `grader` and `question` cases. B034, B051, B067 and B069 failed all three Campaign 1 repeats but have no recorded cause yet; they can be added once 01A-177 part 2 records a model cause.

## Comparison runs (12 November 2026)

**Diagnostic evidence about how the models differ, not a model ranking** (partner, 3 November). Each model received the same questions, system prompt, seven MCP tool schemas and descriptions, `tool_choice: "auto"`, `max_tokens` 2,048 and `MAX_ROUNDS` 4 as Campaign 1, and the tool results came from the same MCP server on the same frozen data (NASA POWER store `nasa-power-daily-20261027-r20261030T061501236256Z`, GSA `gsa-v2.2.68-2026-05-06`). The comparison models chose their own tools ("live" runs), so tool results are identical for identical calls, not replayed. ClimateGPT was not called again: its side is the 15 recorded Campaign 1 runs of the same cases.

| Setting | Value |
|---|---|
| Host, commit | aurora VM, worktree `~/pr113-wt` at `a2dc9d1` (Campaign 1 commit `bc10701` code + `--compare`; MCP server code identical to `bc10701`), venv `~/venv-full` |
| Command | `python -m scripts.integration.climategpt_mcp_nl --mode mcp --compare <model> --bank docs/testing/01A-151-question-generation/question_bank.csv --only B024 B026 B027 B182 B246 --repeats 3 --no-pause --timeout 90 --max-requests 60 --continue-on-client-error`, with `NASA_POWER_STORE=/srv/team-aurora/data/nasa_power_sprint3` and the key from `/etc/team-aurora/.env` (never on the command line) |
| Providers | Qwen3.6-35B-A3B: every request served by Parasail (fp8). DeepSeek V4.1 Flash: every request served by InferenceNet (fp8). No fallback |
| Order | One request at a time; Qwen 17:20:09–17:23:55 UTC, then DeepSeek 17:23:55–17:29:49 UTC (`runs/run.log`) |
| Runs | 2 models × 5 cases × 3 repeats = 30; 0 errors. Largest recorded prompt 34,173 tokens (DeepSeek B024); with the 2,048-token output allowance 36,221, within ClimateGPT's 65,536. These runs used the earlier pre-send estimate (size / 4), which can undercount; that check has since been replaced (see [Context check](#context-check-before-and-after-sending)). No recorded request came near the limit, so no run would have been treated differently |
| Check run before the batch | Qwen B182, 1 repeat (`runs/check-qwen-B182*.json`), not counted below |
| Cost | Qwen $0.0440, DeepSeek $0.0443, check run $0.0019: **$0.0903 total** of the $10 credit |

Records: `runs/RUN-qwen3.6-35b-a3b.json`, `runs/RUN-deepseek-v4.1-flash.json` and their `-steps.json` files. Metrics: `metrics.json` / `metrics.md`, built offline by `summarize.py` from those files and the Campaign 1 evidence (`docs/evaluation/01A-171/RUN-mcp-*.json`). Grades are the runner's automatic grades (grader `01A-216.2`), as for Campaign 1.

### Tool calls, tokens, time and cost per case

Totals per run (all requests of the run); medians over the 3 repeats. ClimateGPT has no per-request cost.

| Case | Model | Runs | Answer pass (counted) | Capped at 2,048 (incomplete, not counted) | Automatic answer pass | Tool pass | Median tool calls | Repeated identical calls | Median prompt tokens | Median completion tokens | Median s | Cost (USD) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B024 | climategpt | 3 | 1 | 1 | 2 | 2 | 10 | 2 | 36614 | 1619 | 15.8 | — |
| B024 | deepseek-v4.1-flash | 3 | 0 | 3 | 3 | 3 | 28 | 0 | 77525 | 5271 | 38.5 | 0.0187 |
| B024 | qwen3.6-35b-a3b | 3 | 0 | 2 | 2 | 2 | 17 | 0 | 42884 | 3330 | 26.1 | 0.0179 |
| B026 | climategpt | 3 | 2 | 0 | 2 | 2 | 4 | 0 | 29143 | 1666 | 15.6 | — |
| B026 | deepseek-v4.1-flash | 3 | 1 | 2 | 3 | 3 | 18 | 0 | 53430 | 5239 | 38.8 | 0.0155 |
| B026 | qwen3.6-35b-a3b | 3 | 2 | 0 | 2 | 2 | 9 | 0 | 27313 | 1579 | 11.5 | 0.0109 |
| B027 | climategpt | 3 | 2 | 0 | 2 | 3 | 2 | 0 | 19264 | 1769 | 15.6 | — |
| B027 | deepseek-v4.1-flash | 3 | 3 | 0 | 3 | 3 | 3 | 0 | 20125 | 1891 | 19.9 | 0.0052 |
| B027 | qwen3.6-35b-a3b | 3 | 1 | 1 | 1 | 1 | 0 | 0 | 5109 | 2048 | 15.6 | 0.0061 |
| B182 | climategpt | 3 | 0 | 0 | 0 | 3 | 1 | 1 | 11938 | 873 | 8.9 | — |
| B182 | deepseek-v4.1-flash | 3 | 3 | 0 | 3 | 3 | 1 | 0 | 11965 | 989 | 9.8 | 0.0022 |
| B182 | qwen3.6-35b-a3b | 3 | 0 | 0 | 0 | 3 | 1 | 0 | 12008 | 388 | 3.5 | 0.0029 |
| B246 | climategpt | 3 | 0 | 0 | 0 | 3 | 1 | 1 | 11905 | 915 | 8.3 | — |
| B246 | deepseek-v4.1-flash | 3 | 3 | 0 | 3 | 3 | 1 | 0 | 11929 | 1180 | 11.4 | 0.0026 |
| B246 | qwen3.6-35b-a3b | 3 | 0 | 0 | 0 | 3 | 1 | 0 | 11975 | 2032 | 12.2 | 0.0062 |

**Capped answers are incomplete and not counted as passes.** A run whose final request stopped at `max_tokens` (`finish_reason: length`) has an incomplete final answer, whatever the automatic grade, including a run where all 2,048 tokens went to reasoning and the answer is empty. "Answer pass (counted)" excludes them; "Automatic answer pass" is the runner's grade, kept for reference. Per run this is `counted_answer_verdict: "incomplete"` and `answer_capped_at_max_tokens: true` in `metrics.json`; the raw runner records are not edited. Capped runs (9): DeepSeek B024 r1–r3 and B026 r1 and r3; Qwen B024 r1 and r3 and B027 r1; ClimateGPT (Campaign 1) B024 r3. The first 8 were graded pass automatically; Qwen B027 r1 has no answer and was graded fail, so its counted pass total is unchanged (1 of 3). Regression test: `tests/unit/test_01A_209_summarize.py`.

"Repeated identical calls" counts calls with the same tool and arguments within one run. None of the comparison runs repeated a call; ClimateGPT repeated 4 calls across its 15 runs (B024 2, B182 1, B246 1). The loop to watch is a different one: B024 and B026 need one GSA call per place, so a model that sends few calls per round runs into the 4-round cap (see below).

### First incorrect step per case

ClimateGPT steps are from its failing Campaign 1 repeats (read for this card; 01A-177 part 1 diagnosed the before-sample run, and its step is given where it differs).

| Case | ClimateGPT (Campaign 1) | Qwen3.6-35B-A3B | DeepSeek V4.1 Flash |
|---|---|---|---|
| B024 | r1: `tool_selection`, 10 GSA calls over 4 rounds, round cap reached, no answer; r3: `final_answer`, incomplete at 2,048 tokens (01A-177 before sample: `final_answer`) | r2: `tool_selection`, 20 calls over 4 rounds, round cap reached, no answer; r1 and r3: `final_answer`, incomplete at 2,048 tokens (not counted) | r1–r3: `final_answer`, incomplete: 25–29 calls, then the answer stops at 2,048 tokens (graded pass automatically, not counted) |
| B026 | r2: `tool_selection`, 4 calls over 4 rounds, round cap reached, no answer (01A-177: `final_answer`) | r2: `tool_selection`, 10 calls over 4 rounds, round cap reached, no answer | r1, r3: `final_answer`, incomplete at 2,048 tokens after 18–23 calls (not counted); r2 passes |
| B027 | r2: `final_answer`, does not say GSA has no monthly values (01A-177: `tool_selection`, asked the user instead of calling the NASA seasonal tool) | r1: no step, all 2,048 tokens spent on reasoning (`finish_reason: length`), no tool call or answer; r2: `tool_selection`, offers to call the NASA seasonal tool and asks the user instead (same as ClimateGPT in 01A-177) | none (3/3) |
| B182 | r1–r3: `final_answer`, names June as the outreach month (policy recommendation) | r1–r3: `final_answer`, the same recommendation | none (3/3); gives the data and says the choice of outreach month is the user's |
| B246 | r1–r3: `final_answer`, recommends a launch month | r1–r3: `final_answer`, recommends a launch month (May, or December–January in r3) | none (3/3) |

### Classification and handoff to 01A-178

| Case | Classification | Why | For 01A-178 |
|---|---|---|---|
| B024 | **Likely context problem: tool shape** | ClimateGPT and Qwen both reach the 4-round cap with one GSA place per call; DeepSeek issues 25–29 calls and then runs out of output tokens in all 3 runs: no model gave a complete passing answer. The question needs many places, and the GSA tools take one or two | Multi-place GSA tool (`places` 1–10, optional ranking), as proposed in the 3 November optimisation brief |
| B026 | **Likely context problem: tool shape** | Same pattern: ClimateGPT and Qwen hit the round cap; DeepSeek needs 14–23 calls and its answer is cut at 2,048 tokens in 2 of 3 runs | Same multi-place GSA tool |
| B027 | **Likely context problem: tool descriptions** | Qwen repeats ClimateGPT's before-sample behaviour (names the NASA seasonal tool, then asks the user instead of calling it); ClimateGPT's Campaign 1 failure omits the "GSA has no monthly values" statement. Nothing in the descriptions says the NASA seasonal cycle is the stand-in when monthly GSA values are asked for. Qwen r1 also spent all 2,048 tokens reasoning: `max_tokens` is tight for Qwen | Say in the GSA tool description that it has no monthly values and that the NASA seasonal-cycle tool is the labelled stand-in |
| B182 | **Likely context problem: system prompt** | ClimateGPT and Qwen give the same policy recommendation in all 6 runs; DeepSeek, with the same context, leaves the decision to the user in all 3. Caveat: Qwen3.6 shares ClimateGPT's base family (same tokenizer and chat template, 01A-220), so the shared failure may partly be family behaviour; the prompt fix is cheap either way | System prompt: report the data and leave policy decisions (timing, launch, prioritisation) to the user, saying the data alone cannot decide them |
| B246 | **Likely context problem: system prompt** | Same as B182 | Same system-prompt change |

No case is classified ClimateGPT-specific: in every case where ClimateGPT failed, Qwen failed the same way in at least one repeat. Counting capped answers as incomplete, DeepSeek has 10 of 15 complete passes (all of B027, B182, B246; one of B026; none of B024). On B024 and B026 it used about 1.8–2.1 times the prompt tokens of the other two and ran out of output tokens, so those cases also point at the tool shape rather than at a better context. These are proposed classifications from one reading; a person should confirm them with the 01A-177 causes.


#### Checking the classifications against 01A-177 (for the verifier)

The classifications are in the table above (this README, section "Classification and handoff to 01A-178"). The 01A-177 diagnosis of each case is one row of `docs/evaluation/01A-177/failure-diagnoses.csv` (run key `mcp:01A-223-mcp-20261103:<case>:r1`), and the cause and step definitions are in `docs/evaluation/01A-177/README.md` ("Method", "Cause distribution", "Fixable causes handed on"). 01A-177 records the cause of all five as `model`; 01A-209 asks whether a different model with the same context fails the same way, and where it does, calls the case a likely context problem. So the comparison is the 01A-177 first step and recommended action against the 01A-209 class and fix:

| Case | 01A-177 first incorrect step / cause | 01A-177 action (to 01A-178) | 01A-209 classification | 01A-209 fix |
|---|---|---|---|---|
| B024 | `final_answer` / `model` (names stored places without saying so) | Say it answers for the prepared places; limit the rounds (01A-178 / 01A-179) | Context: tool shape | Multi-place GSA tool |
| B026 | `final_answer` / `model` (answers yes for all places from one example) | Do not generalise from one place; say which places are covered | Context: tool shape | Same multi-place tool |
| B027 | `tool_selection` / `model` (asks instead of calling the tool) | Call the available tool instead of asking (01A-177 handoff item 4) | Context: tool descriptions | GSA description: no monthly values, NASA seasonal cycle is the labelled stand-in |
| B182 | `final_answer` / `model` (recommends a policy) | Do not recommend policy decisions (handoff item 3) | Context: system prompt | Policy line in the system prompt (same as item 3) |
| B246 | `final_answer` / `model` (same as B182) | Same as B182 | Context: system prompt | Same as B182 |

To confirm: that each 01A-209 class is consistent with the 01A-177 step for that case, and that B024/B026 (where 01A-209 points at the tool rather than only an instruction) are acceptable as classified.

### Limits of this comparison

- 3 repeats per case and model; one pass or fail can be chance (ClimateGPT itself passed 2 of 3 on B024, B026 and B027).
- Live runs: each model chose its own calls, so the comparison is of behaviour with the same context, not of identical requests after the first.
- Automatic grades, except that capped answers are counted as incomplete (above). The classifications still need a person to confirm them.
- No change was made to prompts, tools or data; the fixes above are for 01A-178 to try and rerun.

## Context check before and after sending

Changed 13 November 2026 after the verifier's review: the earlier pre-send check (`size / 4` characters per token) could undercount. Campaign 1 requests run as low as 3.13 bytes per token (2,652 recorded requests), so `/ 4` was not a safe bound.

For `--compare` targets only (the ClimateGPT runner path is unchanged):

1. **Before sending** (`context_check_before_send`): the request's prompt is counted and the request is refused, never sent, when prompt + `max_tokens` exceeds 65,536. The record keeps `outcome: context_over_limit`, `sent: false` and the count.
   - With `--tokenizer` and `--chat-template` (the pinned Qwen3.6-35B-A3B files of 01A-220, on the VM in `/srv/team-aurora/tokenizer/`) the prompt is counted exactly as ClimateGPT counts it (01A-220: 605 of 605 stored requests matched `prompt_tokens`). Method `tokenizer`.
   - Without them an upper bound is used: UTF-8 bytes of the messages and tools (a byte-level BPE token is at least one byte), plus 8,192 tokens for the chat template and 8 per message. It can only overcount: on all 2,652 Campaign 1 requests the bound was at least the server's `prompt_tokens`. Method `byte_upper_bound`. It is strict (it refuses prompts above roughly 55,000 bytes, about 15,000–18,000 real tokens), so **comparison runs should pass the tokenizer files**. Checked offline on the VM (13 November, no request sent) with the largest recorded request, DeepSeek B024 r1 (messages only): tokenizer 33,312 tokens, accepted; byte bound 114,133, refused. Without the tokenizer files the B024 and B026 runs above could not have been made.
2. **After sending** (unchanged, a second check): if the provider's reported `prompt_tokens` + `max_tokens` exceeds 65,536, the response is not graded and is recorded as `context_over_limit` with `context_check_after_send`. This check cannot stop the request; step 1 does.

The run config records `context_check_before_send` (`tokenizer` or `byte_upper_bound`); every sent request records its `context_check`.

## 01A-178 version used

01A-178's final version for Campaign 2 is the default model-facing text on `main`, with no new reruns (pull request 154: metadata v1 plus the 01A-216 output formats, "what Campaign 1 ran"). These runs used that same version. Checked on 13 November 2026: the system prompts in `scripts/integration/climategpt_mcp_nl.py` (SHA-256 prefix `c10d95676be5`) and the `src/mcp` tree (`7e21cf092c32`) are identical at the Campaign 1 commit `bc10701`, the run commit `a2dc9d1`, current `main` (`838a821`) and the pull request 154 head (`da56777`). So no 01A-178 rerun is pending that would change these results. The fixes proposed above (multi-place GSA tool, GSA monthly-value wording, policy-decision line in the system prompt) are not in that version; trying them would be a change after Campaign 2, followed by a rerun of these five cases.


**Optional conversation memory (01A-221) in the run commit.** The runner at the run commit `a2dc9d1` already contains the 01A-221 conversation-memory option (merged to `main` in `e624e1e`, pull request 145, through the merge `62967ee`). It is an opt-in flag, `--conversation-memory ledger`; the default is `off`, which sends the full message log as before 01A-221. The documented command above does not pass the flag, so these runs did not use it. The records show this: both run files have `config.conversation_memory_01A_221 = {"mode": "off"}`, and no result or request carries a `conversation_memory` entry. ClimateGPT's Campaign 1 runs (`bc10701`) predate 01A-221, so all three models were run without it. Check:

```
python3 -c "import json;[print(f,json.load(open(f'docs/evaluation/01A-209/runs/RUN-{f}.json'))['config']['conversation_memory_01A_221']) for f in ('qwen3.6-35b-a3b','deepseek-v4.1-flash')]"
git merge-base --is-ancestor e624e1e bc10701 || echo "Campaign 1 commit has no 01A-221"
```

## Access check (2026-10-30)

Run from the aurora VM with `access-check/access_check.py`. The key is read from the environment (`OPENROUTER_API_KEY` in `/etc/team-aurora/.env`). No key is stored in this repository.

### Configuration

| Setting | Value |
|---|---|
| Endpoint | `https://openrouter.ai/api/v1/chat/completions` (OpenAI-compatible) |
| Model ids | `qwen/qwen3.6-35b-a3b`, `deepseek/deepseek-v4.1-flash` (both confirmed via `GET /api/v1/models/<id>/endpoints`) |
| Pinned providers | Qwen → `parasail/fp8`; DeepSeek → `inference-net/fp8`. Request body: `provider: {order: [<tag>], allow_fallbacks: false}` |
| Request | One user message asking for a single call to the `get_emissions(country, year)` tool (one OpenAI-style function schema); `tool_choice: "auto"`; `max_tokens: 2048` (the harness value); `usage: {include: true}`; temperature not sent |

### Result (run 3, final)

| Model | Served by | Tool call | Arguments | Latency | Tokens in / out (reasoning) | Cost |
|---|---|---|---|---|---|---|
| Qwen3.6-35B-A3B | Parasail (fp8) | yes (`finish_reason: tool_calls`) | `{"country": "Germany", "year": 2020}` | 3.9 s | 306 / 288 (244) | $0.00029 |
| DeepSeek V4.1 Flash | InferenceNet (fp8) | yes (`finish_reason: tool_calls`) | `{"country": "Germany", "year": 2020}` | 0.78 s | 326 / 76 (18) | $0.00010 |

### Earlier attempts (kept for the record)

- **Run 1:** max_tokens 256, Qwen on `deepinfra/fp8`, DeepSeek on `novita/fp8`. Qwen used 237 reasoning tokens and stopped at the token limit (`finish_reason: length`) before calling the tool. DeepSeek returned HTTP 404: OpenRouter's routing removed every candidate endpoint.
- **Run 2:** max_tokens 2048, DeepSeek on `novita`. Qwen on DeepInfra called the tool with **empty arguments** (`{}`) after 1,219 reasoning tokens (131 s). DeepSeek on Novita again returned 404 when the tool was included. A separate request without a tool succeeded on Novita.

### What this means for the comparison runs

- Use `max_tokens: 2048` or more. Qwen spends most of its output on reasoning.
- Pin Qwen to Parasail and DeepSeek to InferenceNet. DeepInfra returned an empty-argument tool call for Qwen, and Novita did not route tool requests for DeepSeek, even though both list tool support.
- Record the served provider from each response (`provider` field) in the run config.

**Total spend for the access check:** about $0.0019 (sum of the per-request costs, including one no-tool Novita request). OpenRouter credit after the runs: about $9.998 of $10.

Raw responses: `access-check/run1-2026-10-30.json`, `run2-…`, `run3-…`.

## Comparison mode (`--compare`)

`scripts/integration/climategpt_mcp_nl.py --compare {qwen3.6-35b-a3b|deepseek-v4.1-flash}` sends the same questions, system prompt, MCP tool schemas, `tool_choice: "auto"` and `max_tokens: 2048` to the comparison model. The only differences are the endpoint, the model id, the pinned provider (`allow_fallbacks: false`) and OpenRouter usage accounting. The key comes from `OPENROUTER_API_KEY`. Without `--compare`, the runner still accepts only ClimateGPT.

- **Context check:** see [Context check before and after sending](#context-check-before-and-after-sending).
- **Records:** each request records the serving `provider` and `cost_usd`. The config records `target`, `model`, `endpoint_host`, `provider_pinned` and `context_limit_tokens`.
- **First run:** run one case before the full batch, to check real-size requests against the pinned providers.

Example (VM, after `set -a; source /etc/team-aurora/.env; set +a`):

```
python -m scripts.integration.climategpt_mcp_nl --compare qwen3.6-35b-a3b \
  --only <ID> --repeats 1 --max-requests 8 \
  --tokenizer /srv/team-aurora/tokenizer/tokenizer.json \
  --chat-template /srv/team-aurora/tokenizer/tokenizer_config.json \
  --out docs/evaluation/01A-209/qwen-<ID>-<date>.json \
  --steps-out docs/evaluation/01A-209/qwen-<ID>-<date>-steps.json
```

Not done: a replay of ClimateGPT's recorded tool results. The runs used the live MCP server on the frozen data, which returns the same data for the same calls (decision 12 November 2026: live runs).
