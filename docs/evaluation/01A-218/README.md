<!-- Source: report section "Tokens and Optimization, Including the ClimateGPT Context-Limit Case Study" (Team Aurora, Sprint 4 project report, 15 November 2026). Evidence paths are relative to the repository root. -->
# Tokens and Optimization, Including the ClimateGPT Context-Limit Case Study

## Why tokens are a budget in this project

The model behind ClimateGPT can read and write at most 65,536 tokens in one request: the prompt (everything we send) and the answer together. Each request also reserves 2,048 tokens for the answer, so a prompt may use at most 63,488 tokens. A request above that is refused before the model produces anything. Most student projects never come near such a limit. Ours did, because a tool that returns real data can return a lot of it.

## The problem: three HTTP 400 errors

During the pilot, three requests failed with HTTP 400: all three on the evening of 15 October (US Eastern time; 16 October 00:07, 00:56 and 01:07 UTC). At first our own client hid the error text, so we could not tell why they failed. On 27 October we replayed the three failed requests one at a time and, for the first time, captured the error body of the model server: the context window was exceeded. On 28 October the partner confirmed by email that the context window is 65,536 tokens, input and output together.

The cause was one kind of tool result: a daily NASA POWER result for one month and one parameter is about 38 KB, about 14,700 tokens. In all three runs the model asked for 4 to 12 of them in one round, and the next request carried all of them back to the model. A prompt may use at most 63,488 tokens, and these requests were far above it. The model server stops counting at the limit, so the real prompts were larger than the limit shows (two were about 515 KB). Four such results already fill the window.

This is probably why the partner’s logs showed no failure: the server rejects a too-long prompt before any text is generated, so nothing is logged as a completion. This is our explanation. The partner has not yet confirmed which log they checked. The rejections also came back in 1.1 to 1.8 seconds, while normal requests of similar size took 7 to 19 seconds.

**Table 1: Replay of the three failed requests on 27 October (the original failures were P-B016 repeat 2 at 00:07:21 UTC, P-B056 repeat 1 at 00:56:00 UTC and P-B082 repeat 2 at 01:07:21 UTC on 16 October) and of P-B082 with fewer NASA results in the last round (docs/evaluation/01A-211/README.md).**

| Replay | NASA results in the last request | HTTP status | Prompt tokens |
|---|---|---|---|
| P-B016 as it failed | 14 (12 in the last round) | 400 | at least 63,489 |
| P-B056 as it failed | 5 (4 in the last round) | 400 | at least 63,489 |
| P-B082 as it failed | 12 (11 in the last round) | 400 | at least 63,489 |
| P-B056 without the tool schemas | 5 | 200 | 61,736 |
| P-B082, last round with 1 result | 1 | 200 | 30,856 |
| P-B082, last round with 2 results | 2 | 200 | 45,789 |
| P-B082, last round with 3 results | 3 | 200 | 60,249 |
| P-B082, last round with 4 results | 4 | 400 | over 63,488 |

We fixed the cause (compact results, below) and added a counter so that the same failure cannot pass unnoticed again. The table below gives the timeline with its evidence (docs/evaluation/01A-211/README.md).

**Table 2: Timeline of the HTTP 400 problem.**

| Date (2026) | What happened |
|---|---|
| 15 Oct (ET) | Three pilot requests fail with HTTP 400; the error text is hidden by our client (docs/evaluation/01A-211/README.md). |
| 27 Oct | The three requests are replayed one at a time; the error body is captured for the first time: context window exceeded (docs/evaluation/01A-211/replays/). |
| 28 Oct | The partner confirms the 65,536-token window (input and output together) (docs/evaluation/01A-211/README.md). |
| 28 and 29 Oct | Daily results are made compact (about 89 % smaller); the pilot rerun on two machines shows no HTTP 400 or 413 (docs/evaluation/01A-211/README.md; docs/evaluation/01A-176/README.md). |
| 29 Oct | Findings are sent to the partner; the answer on which log they checked is still pending (docs/evaluation/01A-211/README.md). |
| 11 and 12 Nov | Campaign 1 (1,662 runs): no HTTP 400; the largest request has 25,061 tokens (docs/evaluation/01A-215/campaign-1/README.md; docs/evaluation/01A-171/README.md). |

## Where the tokens go

We counted every request of the frozen “before” sample (102 questions, 354 requests) with the model’s own tokenizer and chat template. The count matches the server’s own count exactly for all 354 requests (docs/evaluation/01A-215/README.md).

**Table 3: Prompt size per request in the before sample, without and with the Aurora MCP tools (docs/evaluation/01A-215/README.md).**

|  | Without Aurora MCP | With Aurora MCP |
|---|---|---|
| Prompt tokens per request, median | 60 | 5,678 |
| Largest prompt | 870 | 43,836 |

With the tools, a median request has about 5,700 tokens. Two parts make up almost all of it:

**Table 4: Components of an MCP request in the before sample (docs/evaluation/01A-215/README.md).**

| Part of a request | Median tokens | Share of all prompt tokens |
|---|---|---|
| Tool descriptions (7 tools, sent in every request) | 4,792 | 62.6 % |
| Tool results (all results in the request) | 455 (95th percentile 9,740) | 28.7 % |
| Everything else (system text, question, earlier turns, wrappers) |  | about 9 % |

Two things follow. First, the tool descriptions cost the same in every request, however simple the question. Second, the tool results are small in the median but very large in a few requests, and those few requests are the ones that hit the limit. Every MCP request is above the target of under 5,000 tokens per request that the partner gave us at the 3 November meeting, together with a maximum of 8,000 tokens and an evaluation of about an hour. On 10 November the partner explained that the 5,000 is the input prompt of one request (tool descriptions, instructions, question and tool results) and called it a guide and not a limit: go below it where we can, and report where the quality starts to fall. We state the 8,000 and the hour as the partner’s guidance, not as a threshold that was agreed. Even the first request of a run is already 5,067 tokens before any tool is called. The tool descriptions alone are about 4,800 tokens.

A third thing follows from how the model server works: it keeps no memory between requests, so each request carries the whole conversation again (the system prompt, the tool descriptions, the question and every earlier tool call and result). A run with several tool calls therefore sends its earlier results again in every later request, which is why the largest requests are the later rounds of a run. The run time has other causes. Before optimization we estimated a full evaluation at 16 to 17 hours. The optimized Campaign 1 took 4 hours 26 minutes against the partner’s expected hour, because its 2,652 requests were sent one at a time (3.58 hours of model time) and one connection error stopped the run for 48 minutes (docs/evaluation/01A-182/README.md).

## What we changed

1. Compact results. The largest results were rewritten into a compact form that keeps the values the answer needs. A median seasonal-cycle result went from about 8,000 to about 1,600 tokens (80 % less). Comparison results shrank by 33 % to 45 % (the table below). Each change was checked against the evaluation questions that use the tool, so that a smaller result did not give worse answers.

**Table 5: Median tokens of one tool result, in the before sample and in Campaign 1 (after compaction) (docs/evaluation/01A-215/campaign-1/README.md).**

| Tool result | Before (median tokens) | After |
|---|---|---|
| Seasonal cycle at a location | 7,962 | 1,615 |
| Comparison of two periods | 2,784 | 1,855 |
| Comparison of two places (solar atlas) | 1,570 | 867 |

2. A pre-send token gate. Before each request is sent, the runner renders it exactly as the model will see it and counts the tokens. It can log the count or refuse a request that is over a configured limit (default 8,000, the partner’s guidance maximum, with a 2,048 answer allowance and a small safety margin). The count equals the server’s count to the token. In the evaluation campaigns the gate only logs, because refusing requests would change what the model sees. The gate turns a surprise failure into a number we can read before sending.

3. Limits on looping. The runner stops a question turn after four model requests and reports calls that loop, so one stuck question cannot fill the window.

4. Error handling. The full error text of a failed request is now kept. A request that timed out is sent once more after a 120-second pause. A request that the server refuses as too large (HTTP 400 or 413) is never retried, because the same request would fail again. What is not in the code is a refusal before sending in the evaluation campaigns: the token gate only logs there. (Campaign 1 counted tokens afterwards.)

Where the safeguards are in the code: the runner (scripts/integration/climategpt_mcp_nl.py) keeps the full error text and logs the token counts, never retries an HTTP 400 or 413 and retries a timed-out request once after a 120-second pause; the pre-send token gate is in scripts/integration/token_budget.py; and the server (src/mcp/nasa_power_data.py) limits a daily result to 31 days and three parameters. What is not in the code: in the evaluation campaigns nothing refuses a request before it is sent, because the gate only logs, so a request over the window would still fail with HTTP 400.

## What is inside a tool result

A single lookup for one place returns a record of 44 fields. About a quarter of the characters belong to fields that are empty, and about a quarter is a limitations text that repeats in every result. Only the value, its unit, the status and a few source fields are needed to answer. The median result among requests that carry one is about 1,570 tokens; a simple lookup costs about 550 (docs/handoff/01A-205-partner-deployment-guide.md).

This matters for cost in a specific way. A provider can reuse (cache) the work for tool descriptions, because they are identical in every request. Tool results are different every time and are processed again in every request. So compact results are worth more than their share of the tokens suggests.

## What is still open, and the next experiment

On 10 November the partner asked us to reduce tool results further and to find out how far we can go before the answers get worse. Part of this is already measured. Compact results cut the seasonal-cycle result from 7,962 to 1,615 tokens (−80 %) and reduced requests above 10,000 tokens by about three quarters (docs/evaluation/01A-215/campaign-1/README.md). Offline, with no model request, the short tool descriptions cut the first request from 5,056 to 3,905 tokens; with today’s date added it is 3,923, and with all five changes together 4,247. The short descriptions keep all 40 of 40 statements of what the tools cannot answer (docs/evaluation/archive/system-prompt-date-schema-optimisation/README.md; docs/evaluation/01A-174/README.md). Campaign 2 (14 November) measured the short descriptions, today’s date and memory on the full benchmark (see below). The tool descriptions were the largest part of every request in Campaign 1 (4,792 tokens). Removing empty fields, moving the repeated limitations text into the tool description, and trimming the largest results further have not been measured, so the lower limit of the request size is still unknown. The partner asked us to report negative results too, because their first step with the evaluations will be to reuse them.

## Results after the optimization

We ran the full campaign (277 questions, both modes, three repeats: 1,662 runs) on the optimized version and counted every request again with the same tokenizer and chat template. The count matches the server’s own count exactly for all 876 baseline and 1,776 MCP requests. For a fair comparison with the before sample we use the same 102 questions, with all three repeats. The question bank changed in four rows between the two measurements, so the question numbers are the same but not every question is word for word identical.

**Table 6: Prompt tokens, tool results and time per run in MCP mode, before sample and Campaign 1 (same 102 questions) (docs/evaluation/01A-215/campaign-1/README.md).**

| Measure (MCP mode) | Before sample | Campaign 1 | Change |
|---|---|---|---|
| Runs / model requests | 102 / 237 | 306 / 708 |  |
| Prompt tokens, median | 5,678 | 5,609 | −1 % |
| Prompt tokens, 90th percentile | 13,181 | 8,528 | −35 % |
| Prompt tokens, 95th percentile | 20,743 | 9,586 | −54 % |
| Largest request | 43,836 | 25,061 | −43 % |
| Requests over 8,000 tokens | 22.4 % | 12.4 % | −45 % |
| Requests over 10,000 tokens | 17.3 % | 4.5 % | −74 % |
| Tool descriptions: tokens (share of all prompt tokens) | 4,792 (62.6 %) | 4,792 (75.8 %) | unchanged |
| Tool results per request: median / 95th percentile (share) | 455 / 9,740 (28.7 %) | 222 / 4,042 (15.4 %) | 95th percentile −58 % |
| Time per run, median | 7.9 s | 6.8 s | −14 % |

Three conclusions. First, the compaction removed most of the tail: the largest request fell by 43 %, the 95th percentile by 54 %, and the share of requests over 10,000 tokens by about three quarters. Second, the median request did not move (5,678 to 5,609). It is almost entirely the 4,792 tokens of tool descriptions, which did not change, and their share of a request rose from 62.6 % to 75.8 % because the results got smaller. Third, every MCP request is still above the partner’s 5,000-token guidance: the first request alone is about 5,060 tokens. Against the partner’s maximum of 8,000 tokens, the share of requests above it fell from 22.4 % to 12.4 %, so about one request in eight is still above it.

The baseline is a control: without tools the median prompt is 60 tokens before and after, and no request comes near any limit. So the differences above come from the tool side.

How much of the estimated saving did each reduction deliver? In the before sample we ranked four possible reductions with an estimate for each. Two were made and two were not:

**Table 7: The ranked reductions of the before sample, checked against Campaign 1 (docs/evaluation/01A-215/campaign-1/README.md).**

| Reduction | Estimate (before sample) | Measured in Campaign 1 |
|---|---|---|
| Compact seasonal-cycle result | 7,962 to about 450 tokens per result | Done: to 1,615 (−80 %); about 85 % of the estimated saving, because the final format keeps more information |
| Compact comparison results | to about 860 and 240 tokens | Done: to 1,855 and 867; about half of the estimated saving |
| Shorter tool descriptions | below 3,000 tokens | Not done in Campaign 1 (still 4,792 tokens). Done in Campaign 2: the first request fell from 5,067 to 3,934 tokens (−22 %); see the next section |
| Do not resend earlier results in full | up to about 65,000 tokens | Not done: the share fell from 3.6 % to 2.5 % only because the results are smaller |

Why are some requests still large? In the whole campaign 75 of 1,776 MCP requests (4.2 %) are above 10,000 tokens. All of them are later rounds of a run in which the model called several tools: every result is sent again in the next request, so the results of earlier rounds add up. In these requests the tool results are a median 56 % of the prompt. The largest request is 25,061 tokens, far below the limit of 65,536. The question that loops in about 4 of 10 runs is among those that appear most often.

Time: a run took a median 6.8 seconds against 7.9 seconds before. The whole campaign of 1,662 runs, sent one request at a time as the partner required, took 4 hours 26 minutes, including a 48-minute stop after one connection error (docs/evaluation/01A-182/README.md).

## Campaign 2: shorter tool descriptions, today’s date and memory

On 14 November we ran a second full campaign in MCP mode (831 runs, 1,755 requests, no request errors) on the merged version with the shorter tool descriptions and schemas, today’s date in the system prompt and conversation memory. It used the same 277 questions and the same NASA POWER data version as Campaign 1 (docs/evaluation/01A-174/README.md). Compact results, moving the limitations text into the descriptions and standard place codes were not used (all three are merged but off by default).

**Table 8: Prompt tokens per request, Campaign 1 and Campaign 2, all requests of the matched runs.**

| Questions | Campaign | Median | 95th percentile | Above 5,000 | Above 8,000 |
|---|---|---|---|---|---|
| Single-turn | Campaign 1 | 5,397 | 9,469 | 100.0 % | 11.6 % |
| Single-turn | Campaign 2 | 4,069 | 8,304 | 31.7 % | 6.7 % |
| Multi-turn | Campaign 1 | 5,867 | 9,454 | 100.0 % | 14.3 % |
| Multi-turn | Campaign 2 | 4,465 | 6,381 | 27.2 % | 0.0 % |

The first request of a question fell from a median of 5,067 to 3,934 tokens. For single-turn questions the share of requests above the partner’s target of 5,000 tokens fell from every request to about a third, and the share above the maximum of 8,000 almost halved. For multi-turn questions no request was above 8,000. The automatic pass rate did not fall (734 of 831 runs, against 720 in Campaign 1; provisional until the human review is final).

Speed did not follow. The model’s request time was 6,553.6 seconds in Campaign 1 and 6,485.2 seconds in Campaign 2, and the batches ran for 111.7 and 111.5 minutes, about 52 minutes more than the partner’s hour (docs/evaluation/01A-182/README.md). A likely explanation is that the time goes into the model writing its answer and the tool rounds, not into reading the prompt (a median request carries about 5,600 prompt tokens, and the model writes a median of about 316). We did not test this. In five of the runs that got worse the model named a tool that does not exist; we did not count these in Campaign 1, so we cannot say whether the shorter descriptions caused them.

## What we learned

Count tokens from the first day, and keep the counter in the runner. A limit that is never measured is found by a failure.

A benchmark is a safe way to cut tokens: the evaluation questions tell us whether a smaller result still gives the right answer. Two configurations that look similar can give very different benchmark results.

Put the text that is the same for every call (limitations, definitions) in the tool description, and keep results to the values.

Shorter tool descriptions cut the first request by about a fifth without lowering the automatic pass rate, but they did not make the runs faster. Measure the time as well as the tokens before promising a speed-up.

Report what did not work as well as what did.

## Indexing the Data Store

The NASA POWER data we serve is one published CSV file of about 1.7 million rows. It is not a relational database. In the first version, every tool call read the whole file to find the rows of one place and one parameter. A call took about 5.7 seconds, and most of an evaluation run’s time was spent reading the same file again and again.

The fix is the old database lesson: build an index once. On the first NASA call the server reads the file once and keeps the rows in memory, grouped by place and parameter. The index is rebuilt automatically when the data version, the file path, or the file’s size, modification time or identity changes, so a new data version is never answered from an old index; nobody rebuilds it by hand. The cost is paid once per server process: building the index takes about 5.5 seconds, about the time of one old scan (the cold first call took 11.3 seconds in the benchmark), and memory rises from about 81 to about 131 MiB. After that, a warm call takes about 0.02 to 0.1 seconds, against 5.6 to 5.8 seconds with the old reader. We replayed 170 recorded tool calls through both versions and got identical answers in all 170 (docs/evaluation/01A-219/README.md).

Together with removing the routine two-second pause between requests, this brought the time of an MCP run from 39.5 seconds in the pilot of 29 October (before the place cache and the index) to 8.0 seconds in the pilot rerun of 3 November (docs/evaluation/01A-219/README.md), so a full campaign takes hours instead of a day.

Lesson: when data is read on every request, index it. Modern hardware hides the cost until you run hundreds of evaluation questions.
