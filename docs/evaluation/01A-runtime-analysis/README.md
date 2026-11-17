# Where the run time goes: Campaign 1 and Campaign 2 (MCP mode)

Question from the 17 Nov partner meeting: run time stayed the same although requests were smaller. Why?

This note is computed offline from the stored evidence. No model was called and no campaign file was changed.

## Result

| Measure | Campaign 1 | Campaign 2 |
|---|---|---|
| Runs (matched, no errors) | 831 | 831 |
| Model requests with a response | 1776 | 1755 |
| Requests per run (mean) | 2.14 | 2.11 |
| Batch time (minutes, sum of batch start to finish) | 111.7 | 111.4 |
| Model time (minutes, sum of request latency) | 109.2 | 108.1 |
| Model time as share of batch time | 97.8% | 97.0% |
| Other time (minutes: tool calls and runner overhead) | 2.4 | 3.4 |
| Fixed pause between requests (seconds) | 0 | 0 |
| Median time per request (seconds) | 3.08 | 3.08 |
| Median prompt tokens per request | 5599 | 4269 |
| Median completion (answer) tokens per request | 316 | 313 |
| Total completion tokens | 702960 | 688350 |
| Correlation: time per request vs prompt tokens | 0.33 | 0.31 |
| Correlation: time per request vs completion tokens | 0.99 | 0.98 |
| Joint fit: seconds per 1,000 prompt tokens | 0.14 | 0.14 |
| Joint fit: seconds per 100 completion tokens | 0.77 | 0.76 |

## Main cause and what would reduce run time

- Main cause: about 97% of the run time is spent in model requests, and time per request is associated with answer length (correlation about 0.98), which was the same in both campaigns. This is an association, not proof of cause.
- To reduce run time: shorter answers (for example a tighter answer-length limit or prompt) or fewer requests per run. Prompts were about a quarter smaller in Campaign 2, yet model time fell by only about a minute, and Campaign 2 also had 21 fewer requests and 14,610 fewer answer tokens, which is enough to account for that minute.

## What it means

- About 97% of the batch time is the model working on a request. Fixed pauses were 0 and tool calls and overhead are about 2 to 3%.
- Time per request follows the length of the answer (correlation about 0.98 to 0.99), not the length of the prompt (about 0.3). Answers did not get shorter (median 316 vs 313 tokens), so the total hardly moved (111.7 vs 111.4 minutes here).
- Cutting the median prompt by about 1,330 tokens is worth roughly 0.2 seconds per request by the joint fit. The measured model time fell by about 1 minute, which is smaller than that estimate, so the fit should be read as a rough indication.
- To shorten the run, the answers must be shorter or there must be fewer requests. Smaller prompts alone do not do it.

## Limits

- Correlation and the fit show a pattern in the recorded requests. They do not prove cause.
- Campaign 2 batch time here is 111.4 minutes (the four batch durations add up to 6,686.8 seconds, which is 111.45 minutes); the Campaign 2 README quotes 111.5 minutes. Rounding each batch to 0.1 minute before adding gives 111.5 (27.5 + 28.0 + 22.7 + 33.3), and the time from the first batch start to the last batch finish is also 111.5 minutes. The two figures differ by about 4 seconds.
- Answer length means the completion tokens of each request, including requests that return a tool call. About half the requests are tool calls (910 of 1,776 in Campaign 1, 896 of 1,755 in Campaign 2); the finding holds in both groups (0.99 for tool-call requests, 0.97 to 0.99 for final answers).
- Other time is a difference of rounded totals: Campaign 1 shows 2.4 minutes (2.43 before rounding), although 111.7 minus 109.2 reads as 2.5.
- Multi-turn and single-turn requests are pooled. Error runs are excluded as in the campaign summaries.
- Campaign 2 is graded automatically only. This note says nothing about accuracy.

## Reproduce

Run from the repository root, with Python 3.10 or later:

    python3 docs/evaluation/01A-runtime-analysis/inputs/runtime_analysis.py .

The script reads `docs/evaluation/01A-171/` (Campaign 1) and `docs/evaluation/01A-174/evidence/campaign2/` (Campaign 2) and writes `summary.json` in this folder.

## Files

| File | Purpose |
|---|---|
| `inputs/runtime_analysis.py` | The analysis script (standard library only) |
| `summary.json` | The numbers in the table above |
