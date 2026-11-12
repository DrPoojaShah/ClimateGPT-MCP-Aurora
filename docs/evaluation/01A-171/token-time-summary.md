# Campaign 1 token and time summary

Generated offline by `scripts/evaluation/campaign1_token_time_summary.py` from the result files in this folder (commit `bc10701`). Error rows are excluded from the distributions and listed separately. Time per run is wall time from `started_at` to `finished_at`; model time is the sum of request latencies; tool and overhead time is the difference. Pause time is 0 (`--no-pause`). Request counts here are requests **with a response**: the B022 attempt that failed with a connection error is excluded, so MCP shows 1,776 (2,652 in total), while RUN-LOG.md counts requests **sent** (MCP 1,777, 2,653 in total).

## Per mode

| Measure | Baseline median | Baseline p95 | Baseline max | MCP median | MCP p95 | MCP max |
|---|---|---|---|---|---|---|
| Prompt tokens per request | 58.5 | 95.0 | 638 | 5599.0 | 9470.25 | 25061 |
| Completion tokens per request | 772.0 | 2048.0 | 2048 | 316.5 | 950.25 | 2048 |
| Request size (bytes) | 330.5 | 458.0 | 2938 | 20674.0 | 33356.75 | 86317 |
| Requests per run | 1.0 | 1.5 | 3 | 2.0 | 4.0 | 6 |
| Time per run (s) | 6.515 | 16.241 | 31.801 | 6.496 | 18.272 | 36.832 |
| Model time per run (s) | 6.515 | 16.241 | 31.8 | 6.394 | 17.806 | 36.051 |
| Tool and overhead time per run (s) | 0.0 | 0.001 | 0.001 | 0.048 | 0.289 | 6.024 |
| Tool calls per run | 0.0 | 0.0 | 0 | 1.0 | 5.0 | 23 |
| Tool calls per question (mean of 3 repeats) | 0.0 | 0.0 | 0.0 | 1.0 | 5.333 | 13.0 |

| Mode | Requests with a response | Share over 5,000 prompt tokens | Share over 10,000 | Requests over 65,536 tokens |
|---|---|---|---|---|
| baseline | 876 | 0.0% | 0.0% | 0 |
| mcp | 1776 | 100.0% | 4.2% | 0 |

## Time per run by batch

| Batch file | Mode | Runs | Median time per run (s) | p95 (s) | Mean model time (s) | Mean tool and overhead time (s) | Pause (s) |
|---|---|---|---|---|---|---|---|
| `RUN-baseline-B001-B139.json` | baseline | 417 | 6.073 | 15.949 | 6.92 | 0.0 | 0 |
| `RUN-baseline-B140-B277.json` | baseline | 414 | 7.26 | 16.507 | 8.373 | 0.0 | 0 |
| `RUN-mcp-B001-B069-resume1.json` | mcp | 144 | 5.473 | 18.484 | 7.47 | 0.122 | 0 |
| `RUN-mcp-B001-B069-resume2.json` | mcp | 42 | 6.376 | 22.269 | 8.186 | 0.217 | 0 |
| `RUN-mcp-B001-B069.json` | mcp | 21 | 6.664 | 22.274 | 8.951 | 0.383 | 0 |
| `RUN-mcp-B070-B139.json` | mcp | 210 | 5.782 | 16.675 | 7.417 | 0.103 | 0 |
| `RUN-mcp-B140-B208.json` | mcp | 207 | 6.273 | 12.877 | 6.766 | 0.081 | 0 |
| `RUN-mcp-B209-B277.json` | mcp | 207 | 8.308 | 20.42 | 9.604 | 0.13 | 0 |

## Errors

| Mode | File | Question | Repeat | Error |
|---|---|---|---|---|
| mcp | `RUN-mcp-B001-B069.json` | B022 | 1 | connection_error |

## Compared with the before sample (same question ids, repeat 1)

Before = the 01A-223 run on the first freeze (`7d2da23`), as profiled in `docs/evaluation/01A-215/before-sample/requests.csv`. Campaign 1 = repeat 1 of the same ids.

| Mode | Questions | Measure | Before median | Before p95 | Campaign 1 median | Campaign 1 p95 |
|---|---|---|---|---|---|---|
| baseline | 102 | Prompt tokens, first request | 57.0 | 82.0 | 57.0 | 82.0 |
| baseline | 102 | Prompt tokens, all requests | 60.0 | 208.8 | 60.0 | 201.0 |
| baseline | 102 | Requests per run | 1.0 | 2.0 | 1.0 | 2.0 |
| baseline | 102 | Model time per run (s) | 7.063 | 16.234 | 7.236 | 16.148 |
| mcp | 102 | Prompt tokens, first request | 5067.0 | 5092.0 | 5067.0 | 5092.0 |
| mcp | 102 | Prompt tokens, all requests | 5678.0 | 20743.2 | 5633.5 | 10424.2 |
| mcp | 102 | Requests per run | 2.0 | 4.0 | 2.0 | 4.0 |
| mcp | 102 | Model time per run (s) | 7.882 | 21.743 | 6.993 | 19.857 |
