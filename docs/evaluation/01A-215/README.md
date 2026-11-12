# 01A-215: Token profile of every ClimateGPT request

`scripts/evaluation/token_profile.py` reads the step files written by the runner (`--steps-out`) and splits every model request into its components: tool schemas (per tool), system prompt, earlier turns, the current question, the model's tool calls, tool results (per tool), earlier tool results, and the chat template and wrappers. It reads no expected answer and sends no request.

```
python3 -m scripts.evaluation.token_profile --steps docs/evaluation/<campaign>/*-steps*.json \
    --out docs/evaluation/01A-215/<name>
```

Output: `requests.csv` (one row per model request, with the output allowance `max_tokens` read from the run settings) and `profile.md` (per mode: prompt tokens median, p90 and max, the output allowance against the context window (`--window`, default 65,536), requests over 5,000, 8,000 and 10,000, the share of each component, growth across the requests of a run, time per request and per run, tool calls per question, the top 20 requests, the size of every tool schema, the size of every tool result one result at a time (median, p95 and max) and added together per request, growth for single-turn, multi-call and multi-turn questions, and how much of the prompt is fixed text, earlier messages resent, or new).

Tool schemas are counted as the model's chat template writes them: one line per tool, `json.dumps` default separators, and without `additionalProperties`, which the step file keeps in `tools_sent` but which is not in the prompt the server counts (see the reconciliation below).

## Counting methods

| Method | How | Use |
|---|---|---|
| calibrated (default) | The server's prompt tokens of each request are shared out over the components in proportion to their characters. The total is exact; the split, and every per-tool and per-result size, is an estimate. Measured against the exact count on the before sample: tool results read about 11 % to 22 % low at the median (a seasonal-cycle result 7,081 against 7,962, compare periods 2,179 against 2,784), tool schemas up to 23 % high (list of sources 331 against 270), single results 25 % low to 40 % high, the schema share 68.8 % against 62.6 % and the template 0 % against 3.0 %. The cause is that the text of tool results has a different number of tokens per character than the rest of the prompt, so it applies to every tool result. Use `--tokenizer` for exact sizes and for any reduction estimate | Works on any step file, no download |
| tokenizer | `--tokenizer path/to/tokenizer.json` (needs the `tokenizers` package). Every component is counted directly; what the server counted beyond them is reported as "template and wrappers" (the template's own text and the role wrappers). With `--chat-template path/to/tokenizer_config.json` (needs `jinja2`) the whole prompt is also rendered with the model's template and compared with the server's count | Exact split; the difference between the rendered prompt and the server's count is the check |

## Checked on stored evidence (calibrated method)

| Evidence | Requests | Prompt tokens median / p90 / max | Over 5,000 / 8,000 | Tool schemas share |
|---|---|---|---|---|
| 01A-180 ClimateGPT run (VM) | 168 | 4,994 / 12,681 / 22,073 | 84 / 21 | 78.7 % |
| Freeze smoke test (31 October) | 13 | 5,679 / 7,755 / 12,814 | 13 / 1 | 82.3 % |

The shares are estimates (characters). The prompt totals are the server's own counts. These agree with the offline replay in the token and runtime brief (3 November) for the 01A-180 run: median 4,994, p90 12,681, max 22,073, 84 requests over 5,000 and 21 over 8,000.

## Results on the before sample (3 November 2026)

Input: the two step files of the frozen version on the 102-question sample (`docs/evaluation/01A-223/`, one baseline and one MCP file, 354 model requests). Method: tokenizer, with the Qwen3.6-35B-A3B `tokenizer.json` (SHA-256 `5f9e4d49…81cb42`, 12.8 MB, BPE, 248,044 tokens) and its `tokenizer_config.json`, counted directly. The server's totals are unchanged. Outputs: [`before-sample/profile.md`](before-sample/profile.md) and [`before-sample/requests.csv`](before-sample/requests.csv). Command:

```
python3 -m scripts.evaluation.token_profile --steps docs/evaluation/01A-223/*-steps.json \
    --tokenizer path/to/tokenizer.json --chat-template path/to/tokenizer_config.json \
    --out docs/evaluation/01A-215/before-sample
```

| Measure | Baseline | MCP |
|---|---|---|
| Model requests | 117 | 237 |
| Prompt tokens, median / p90 / max | 60 / 142 / 870 | 5,678 / 13,181 / 43,836 |
| Requests over 5,000 / 8,000 / 10,000 | 0 / 0 / 0 | 237 / 53 / 41 |
| Requests per run | 1.15 | 2.32 |
| Time per run, median | 7.1 s | 7.9 s |

### Output allowance and the context window

The window is 65,536 tokens for input and output together, and every request allows `max_tokens` 2,048 of output, so a prompt may use at most 63,488 tokens. The largest MCP prompt is 43,836 (headroom 19,652), and no request is over the limit or within 10 % of it. Completion tokens in MCP mode: median 303, p95 896, max 1,848; no request used the whole allowance. In baseline mode, where the model answers without tools, completion tokens are median 754 and p95 2,048, and 13 of 117 requests used the whole allowance, so those answers may have been cut off (for 9 of them, B028, B045, B070, B105, B130, B187, B195, B230 and B245, the step file records no final answer). The allowance is a limit on the output, not a cost of the prompt, but it must stay inside the window when the prompts are shortened or the allowance is raised.

Every MCP request is above the partner's 5,000-token guidance. The first request of a run is already 5,067 tokens at the median, before any tool result.

### Where the MCP prompt tokens go

| Component | Median per request | Share of all prompt tokens |
|---|---|---|
| Tool schemas (7 tools, sent every time) | 4,792 | 62.6 % |
| Tool results (all results in the request added together) | 455 (p95 9,740) | 28.7 % |
| Earlier tool results (resent) | 0 (p95 1,204) | 3.6 % |
| Chat template and wrappers | 225 (p95 276) | 3.0 % |
| Tool calls, system prompt, earlier turns, question | 21 to 41 | 2.0 % |

Of all MCP prompt tokens, 66.2 % is fixed text sent on every request (tool schemas, system prompt, template and wrappers), 6.5 % is messages of earlier requests resent (the question, earlier turns, tool calls and tool results) and 27.3 % is messages that are new in that request. The three parts add up to the prompt and agree with the component table. In baseline mode the split is 43.2 %, 6.6 % and 50.2 %.

Growth across the requests of a run (median prompt tokens, MCP mode):

| Kind of question | Request 1 | Request 2 | Request 3 | Request 4 |
|---|---|---|---|---|
| single turn, no tool call (9 questions) | 5,064 | | | |
| single turn, one tool call (49 questions) | 5,066 | 6,064 | | |
| single turn, two or more tool calls (30 questions) | 5,072 | 7,429 | 10,609 (11) | 13,757 (3) |
| multi-turn (14 conversations) | 5,060 | 5,745 | 5,959 | 10,371 (11) |

(Brackets: number of runs that reached that request, when it is below the first column; multi-turn conversations also reach requests 5 and 6, with 2 and 1 runs.) A request in a run grows because the model's tool call and the tool result are added to the next request; the last request of runs with several tool calls is the largest.

Tool schemas, per tool, as the template writes them (tokens in every request): daily solar and weather at a location 1,056, compare NASA POWER periods 959, seasonal cycle 802, annual PV potential at a location 784, compare PV potential between locations 610, area mean 304, list of sources 270. They add up to 4,785; the template's one newline per tool adds 7, which gives 4,792.

Tool results, one result at a time (distinct tool calls):

| Tool | Calls (in requests) | Median | p95 | Max |
|---|---|---|---|---|
| seasonal cycle | 44 (46) | 7,962 | 8,107 | 8,124 |
| compare NASA POWER periods | 10 (10) | 2,784 | 2,812 | 2,812 |
| compare PV potential between locations | 23 (28) | 1,570 | 1,578 | 1,584 |
| list of sources | 10 (14) | 1,195 | 1,452 | 1,452 |
| daily solar and weather | 19 (21) | 638 | 1,594 | 1,639 |
| area mean | 13 (14) | 589 | 589 | 589 |
| PV potential at a location | 66 (90) | 546 | 557 | 557 |

"In requests" counts a result once for every request that carries it in the current turn. The per-request sums in the component table and in `profile.md` (for example 32,193 for seasonal cycle) add up every result of a tool inside one request, so they are larger than a single result when the model made several calls of the same tool. All 41 requests over 10,000 tokens carry at least 4,000 tokens of tool results: 35 in the current turn, 4 in earlier results only (resent), and 2 only when the current and earlier results are added together.

### Reconciliation of the count with the server

Two checks compare the tokenizer count with the server's prompt-token count:

* **Components against the total.** The components, with "template and wrappers" as the remainder, add up to the server's total for every request (354 of 354), and no request has components above the server's total. The remainder is a median 15 tokens in baseline mode and 225 in MCP mode.
* **The whole prompt, rendered.** The model's own chat template (`tokenizer_config.json`) is rendered over each request and counted by the tokenizer (`--chat-template`). With the tool schemas as the server counts them, the difference from the server's prompt tokens is **0 tokens in all 354 requests** (117 baseline, 237 MCP). The schemas recorded in `tools_sent` carry an `additionalProperties` key that is not in the prompt the server counts, 5 tokens per tool; with 7 tools that is exactly the constant 35 tokens by which a first version of this check was too high in every MCP request (0.1 % to 0.7 %). The margin is 0 tokens.

A first version of this profile also paired the requests of the first turn of a multi-turn question with the messages of its last turn, so components of 67 requests (28 baseline, 39 MCP) came out above the server's total and the baseline shares added to 149.6 %. A review found it. It is fixed, and a test covers a two-turn question.

## Ranked reductions

These are measurements, not yet a change; each change is a separate card and is checked against the same sample. The ranking is by the effect on the number of requests over 10,000 tokens (the partner's upper guidance: 41 in the before sample), then by the total tokens removed. By total tokens alone the tool schemas come first.

| Rank | Reduction | Evidence | Tokens removed (before sample) | Requests over 10,000 after |
|---|---|---|---|---|
| 1 | Return a compact seasonal-cycle result | One result is a median 7,962 tokens (median of the 44 distinct calls; max 8,124). The saving counts every time a result is carried in a request: 50 times (46 in the current turn, 4 resent), median 7,971 | to about 450 tokens each, as measured offline: about 372,000 | 10 (from 41) |
| 2 | Shorten the tool schemas | 4,792 tokens in every MCP request, 62.6 % of all prompt tokens; the daily (1,056), compare-periods (959) and seasonal-cycle (802) schemas are the largest | a target below 3,000 removes about 1,790 per request: about 425,000; the schemas cannot be dropped, the model needs them | 33 (from 41) |
| 3 | Compact the compare-periods and compare-places results | median 2,784 and 1,570 per result | to about 860 and 240: about 27,000 and 42,000 | |
| 4 | Do not resend earlier tool results in full | 3.6 % of all prompt tokens; p95 1,204 | replace an earlier result by a short form once the model has used it: up to about 65,000, of which about 32,000 are resent seasonal-cycle results already counted in rank 1 (the two are not additive) | |
| 5 | Chat template text | about 225 tokens in every MCP request, fixed by the model's template | not reducible from our side; about 55,000 in total, reported so it is not mistaken for our schemas | |

Ranks 1 and 2 together bring the requests over 10,000 tokens from 41 to 2.

The list-of-sources result (median 1,195, 14 results in requests, about 15,500 tokens in all, 0.9 % of the prompt tokens) is not ranked: no compact form has been measured offline for it, and its total is below those of ranks 3 and 4. It is the next candidate once a target exists.

## Status

Script, tests and the before-sample results are committed. To do: run on Campaign 1 and on the optimised version, and re-run the exact method there.
