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

## Run time per question

`per_question.csv` has one row per question (277) with, for Campaign 1 without the tools, Campaign 1 with the tools and Campaign 2 with the tools: the number of runs, the mean model time per run in seconds (the sum of the request latencies of each run, averaged over the repeats), the mean number of requests and the mean answer tokens. `per_question_summary.json` has totals and the mean by category. Script: `inputs/per_question.py`.

| | Campaign 1, no tools | Campaign 1, MCP | Campaign 2, MCP |
|---|---|---|---|
| Runs | 831 | 831 | 831 |
| Model time, all runs (minutes) | 105.9 | 109.2 | 108.1 |
| Median per run (seconds) | 6.5 | 6.4 | 6.4 |
| Share of the time in the slowest 10% of questions | 19.5% | 21.8% | 22.5% |
| Slowest questions (mean seconds per run) | B257 22.4, B253 21.7 | B153 23.4, B024 21.9 | B272 25.4, B024 24.9, B273 23.7, B277 23.3 |
| Categories with the largest share of the time | G 18.2%, F 13.3% | G 18.5%, F 16.7% | G 18.6%, F 17.5% |

`per_question_comparison.csv` pairs the two MCP campaigns question by question, as asked in the review: for each of the 277 questions the category, single or multi-turn, the median over the three repeats of the run time (model time, seconds), the requests (tool rounds), the largest request's prompt tokens and the answer tokens in Campaign 1 and Campaign 2, and the passes out of three repeats (Campaign 1 after human review, Campaign 1 automatic, Campaign 2 automatic). The pass totals equal the known figures (663, 688 and 701 of 831), which checks the pairing.

### Slowest questions and the questions whose time changed most

Median model time per run over three repeats, with the median number of requests (tool rounds) and answer tokens per run.

| Campaign | Slowest questions (seconds, requests, answer tokens) |
|---|---|
| Campaign 1 | B124 24.3 s (3, 2,840); B153 23.9 s (2, 2,936); B265 23.4 s (4, 2,520); B015 22.8 s (4, 2,429); B269 20.0 s (4, 2,148) |
| Campaign 2 | B272 29.5 s (4, 3,227); B015 27.2 s (4, 2,857); B273 26.0 s (4, 2,946); B024 25.2 s (4, 2,569); B026 21.6 s (3, 2,331) |

| Question | Campaign 1 to Campaign 2 | Requests | Answer tokens | Driver |
|---|---|---|---|---|
| B272 (slower) | 19.7 to 29.5 s | 2 to 4 | 2,247 to 3,227 | requests |
| B141 (slower) | 6.9 to 16.5 s | 2 to 3 | 783 to 1,829 | requests |
| B024 (slower) | 15.8 to 25.2 s | 4 to 4 | 1,619 to 2,569 | answer length |
| B273 (slower) | 16.8 to 26.0 s | 2 to 4 | 1,848 to 2,946 | requests |
| B124 (faster) | 24.3 to 13.4 s | 3 to 2 | 2,840 to 1,511 | requests |
| B032 (faster) | 15.3 to 4.9 s | 3 to 1 | 1,609 to 576 | requests |
| B153 (faster) | 23.9 to 15.0 s | 2 to 2 | 2,936 to 1,799 | answer length |
| B269 (faster) | 20.0 to 11.9 s | 4 to 2 | 2,148 to 1,269 | requests |

The `change_driver` column of `per_question_comparison.csv` applies one rule to every question: `unchanged` if the median time moved by less than 1 second; `requests` if the median number of requests differs by at least 1 in the same direction as the time; `answer length` if the median answer tokens differ by at least 15% in the same direction as the time and the requests do not explain it; `other` otherwise. Of the 277 questions, 144 are unchanged, 82 are answer length, 32 are requests and 19 are other. Of the 21 questions whose time moved by 5 seconds or more on the unrounded medians, 14 are requests and 7 are answer length (the column `time_change_s` is rounded, and B123 at +4.974 s reaches 5.0 only after rounding; on the rounded column it is 22: 14 requests and 8 answer length). A request adds both a round trip and answer tokens, so the two are not independent; the rule checks the requests first. This is a description of the pattern, not proof of cause, and the model is not deterministic, so part of a question's change may be variation between repeats.

`per_question_comparison.csv` also has the Campaign 1 run without the tools (run time, requests, answer tokens and passes of three after human review); the baseline pass total is 137 of 831, as in the final results.

- The mean time per run is slowest in category F (14.0 seconds in Campaign 2) and fastest in H (4.8 seconds).
- Across questions, the model time follows the answer tokens closely (correlation 0.99 for both MCP campaigns, 1.0 without tools). This is an association, not proof of cause.
- Running without the tools takes about as long as running with them (105.9 against 109.2 minutes of model time), so the tools do not explain the long run time.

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
