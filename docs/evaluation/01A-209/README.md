---
date: 2026-10-30
issue: 01A-209
author: John Matthew Kope
status: in progress (cases selected; comparison runs pending)
---

# 01A-209: Cross-model diagnostic of Campaign 1 failures

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-209

Cross-model diagnostic of Campaign 1 failures: the same questions, system prompt, MCP tool schemas and frozen data are sent to Qwen3.6-35B-A3B and DeepSeek V4.1 Flash, and each model's first incorrect step is compared with ClimateGPT's recorded Campaign 1 runs.

## Exit criteria

Copied from the live YouTrack card on 2026-11-12; the card is the authority.

- [x] Selected Campaign 1 failure cases listed, with question IDs and the cause recorded in 01A-172 / 01A-177. See [Selected cases](#selected-cases)
- [x] Access to Qwen3.6-35B-A3B and DeepSeek V4.1 Flash confirmed and documented (endpoint and configuration; no keys in any file). See [Access check](#access-check-2026-10-30)
- [x] Partner acceptance of the two comparison models recorded (3 November 2026), with the guidance that the results show how models differ and are not a ranking. See [Partner acceptance](#partner-acceptance-3-november-2026)
- [ ] Each selected case run on both comparison models with identical context, 3 repeats, with providers pinned and requests sent one at a time, and records saved under docs/evaluation/
- [ ] First incorrect step recorded for ClimateGPT and both comparison models for every case
- [ ] Tool calls, prompt and completion tokens, time and cost per case recorded for each model, with any repeated or looping tool calls noted
- [ ] Each case classified as likely context problem (system prompt, tool descriptions, metadata or output format), ClimateGPT-specific, or unclear, and the context problems handed to 01A-178
- [ ] Results described as diagnostic evidence about how the models differ, not a model ranking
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

- **Context guard:** a request that clearly exceeds 65,536 tokens (size / 4 characters + `max_tokens`) is not sent. A response whose reported `prompt_tokens + max_tokens` exceeds 65,536 is not graded. Both are recorded as `context_over_limit`, and the campaign continues with the next question.
- **Records:** each request records the serving `provider` and `cost_usd`. The config records `target`, `model`, `endpoint_host`, `provider_pinned` and `context_limit_tokens`.
- **First run:** run one case before the full batch, to check real-size requests against the pinned providers.

Example (VM, after `set -a; source /etc/team-aurora/.env; set +a`):

```
python -m scripts.integration.climategpt_mcp_nl --compare qwen3.6-35b-a3b \
  --only <ID> --repeats 1 --max-requests 8 \
  --out docs/evaluation/01A-209/qwen-<ID>-<date>.json \
  --steps-out docs/evaluation/01A-209/qwen-<ID>-<date>-steps.json
```

Still to do: the replay of recorded Campaign 1 tool results. At present the tool results come from the live MCP server, which returns the same data for the same calls.
