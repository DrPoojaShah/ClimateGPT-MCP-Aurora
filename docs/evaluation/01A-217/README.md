# 01A-217: Limiting tool-call rounds per question, and repeated tool calls

Card: [01A-217](https://daencapstone.myjetbrains.com/youtrack/issue/01A-217). Status: **preparation for Campaign 2**. Every new limit is opt-in. With no limit options the runner behaves exactly as it did at the Campaign 1 freeze.

## Agreed turn limit (3 November 2026 partner meeting)

The partner agreed at the 3 November 2026 partner meeting to "fail after about five turns, as a limit on conversation length", which means **5 user turns**.

- **Campaign 2 applies it.** `scripts/evaluation/run_campaign_2.sh` passes `--max-user-turns 5` in both modes (`CAMPAIGN2_LIMIT_ARGS`). It keeps the existing cap of 4 model requests per user turn (`MAX_ROUNDS`) and passes no cap on model requests per case, because a cap of 5 would stop B253 and B256, which both pass.
- The script refuses to run until the 01A-224 re-freeze fills in the frozen commit and the batch plan (`FROZEN_COMMIT`, `MAX_REQUESTS`, `ONLY`).
- The runner default stays off, so Campaign 1 is unchanged, with all limits off.
- **Still a proposal, not agreed:** leave `--max-tool-calls-per-response` off and report calls per response as a tool-design signal (see section 3). The token target is tracked separately and is not covered here.

> **Pre-Campaign-1 data.** Campaign 1 has not run yet. The analysis below uses evidence already on `main`: the 01A-223 before-sample (102 questions, both modes), the 01A-169 multi-turn dry run, the 01A-153 and 01A-211 pilots, the 01A-180 robustness run and the 01A-204 pending-14 runs. The same analysis will be rerun on the Campaign 1 step files once they exist and added here as a separate section.

## 1. Current limit in the runner

`scripts/integration/climategpt_mcp_nl.py`:

- `MAX_ROUNDS = 4` is a limit **per user turn**, not per question. `_mcp_turn` sends at most 4 model requests for each user turn. If the 4th response still asks for tools, those tools run and the run fails with `failure = "max_tool_rounds_exceeded"`. No 5th request is sent to read those results.
- There is **no limit per question**. A multi-turn case with *n* user turns can use up to 4 × *n* model requests.
- There is no limit on the number of tool calls in one model response, and no check for identical repeated calls.
- Baseline mode sends exactly one request per user turn.
- A timeout is resent once after `--retry-cooldown` (01A-211). The retry is stored on the same request entry (`timeout_retry`), and it counts towards the campaign-wide `--max-requests` cap.
- The config records this as `max_model_requests_per_question: 4`, which really means per user turn.

## 2. Offline analysis (pre-Campaign-1)

Regenerate with:

```bash
python -m scripts.evaluation.round_limit_analysis \
  docs/evaluation/01A-223/01A-223-mcp-20261103.json docs/evaluation/01A-223/01A-223-baseline-20261103.json \
  docs/evaluation/01A-169/dry-run-mcp-2026-10-27-evidence.json \
  docs/evaluation/01A-153/pilot-mcp-2026-10-15-full.json docs/evaluation/01A-153/pilot-mcp-2026-10-15.json \
  docs/evaluation/01A-153/pilot-baseline-2026-10-15.json \
  docs/evaluation/01A-211/pilot-mcp-2026-10-29-vm-c317a30.json docs/evaluation/01A-211/pilot-mcp-2026-10-28-local-run3-c317a30.json \
  docs/evaluation/01A-180/climategpt-mcp-2026-10-30.json \
  docs/evaluation/01A-204/pending-14-evidence-part1.json docs/evaluation/01A-204/pending-14-evidence-part2.json \
  --json docs/evaluation/01A-217/analysis-pre-campaign-1.json --markdown docs/evaluation/01A-217/analysis-pre-campaign-1.md
```

The full tables are in [`analysis-pre-campaign-1.md`](analysis-pre-campaign-1.md), with per-run detail in [`analysis-pre-campaign-1.json`](analysis-pre-campaign-1.json). "Requests" means model requests; a timeout retry is counted separately (there were none in these files).

| Evidence | Mode | Runs / questions | >3 requests (runs/questions) | >5 | >8 | >5 user turns |
|---|---|---|---|---|---|---|
| 01A-223 before-sample | MCP | 102 / 102 | 14 / 14 | 1 / 1 (B253) | 0 | 0 |
| 01A-223 before-sample | baseline | 102 / 102 | 0 | 0 | 0 | 0 |
| 01A-169 multi-turn dry run | MCP | 14 / 14 | 12 / 12 | 2 / 2 (B253, B256) | 0 | 0 |
| 01A-153 pilot (full) | MCP | 90 / 30 | 6 / 4 | 0 | 0 | 0 |
| 01A-153 pilot (first, partial) | MCP | 43 / 30 | 3 / 3 | 1 / 1 (P-T01) | 0 | 0 |
| 01A-153 pilot | baseline | 90 / 30 | 0 | 0 | 0 | 0 |
| 01A-211 pilot (VM) | MCP | 90 / 30 | 5 / 2 | 0 | 0 | 0 |
| 01A-180 robustness | MCP | 84 / 28 | 3 / 3 | 0 | 0 | 0 |
| 01A-204 pending-14 (2 parts) | MCP | 14 / 14 | 3 / 3 | 0 | 0 | 0 |

- **No stored case has more than 5 user turns** (the longest has 3). A 5-user-turn limit would stop nothing in this data.
- **No run used more than 8 model requests.** The maximum is 6.
- **B253 and B256 use 6 requests in the 01A-169 dry run (2 of the 14 multi-turn cases), as the brief says.** Both pass. In the 01A-223 before-sample, B253 again uses 6 requests and B256 uses 4. A global cap of 5 requests per question would therefore have stopped passing runs. This is why the proposed definition counts user turns and keeps the per-turn cap of 4.
- Tool-call patterns of the longest runs:
  - B253 (3 turns, 6 requests): `at_location → answer → at_location → answer → compare → answer`. This is normal: one lookup and one answer per turn.
  - B256 (2 turns, 6 requests, 01A-169): `nasa_daily → answer → nasa_daily → nasa_daily → nasa_daily → answer`. The same precipitation call for 2023-07-26 is made three times with identical arguments.
  - 01A-223 MCP runs over 3 requests: 11 of the 14 are multi-turn cases. The other three are single-turn cases with 4 requests: B024 (13 tool calls), B070 and B221.

## 3. Runs the proposed limits would stop

These estimates are offline. "Would stop" means the run reaches the limit as the runner now implements it.

| Limit | 01A-223 MCP | Other evidence | Comment |
|---|---|---|---|
| Max 5 user turns | 0 | 0 | Safe. No case is longer than 3 turns. |
| Max 4 requests per turn (already enforced) | 0 | B024, B033, B067 (01A-204) | These runs already fail with `max_tool_rounds_exceeded`. |
| Global max 5 requests (not proposed) | B253 | B253, B256 (01A-169); P-T01 (01A-153) | Would stop multi-turn runs that pass. |
| Max 4 tool calls per response (proposed) | **B024, B110, B130, all passing** | P-B110 ×6 and P-B047-B048 ×5 (01A-211), B032 (01A-204), all passing | **Would fail correct multi-place answers.** See below. |
| Max 2 identical calls (duplicate_loop) | 0 | B256 (01A-169), R26 (01A-180), both passing | This catches real repetition, but those runs still reached the right answer. |

**Recommendation for the partner discussion:** keep the 5-user-turn limit. Do not enable `--max-tool-calls-per-response 4` as a failure rule as proposed. Multi-place questions request 5–10 `at_location` calls (or several `compare` calls) in one response and still answer correctly. Either log tool calls per response as a metric only, or set the cap at 10 or more. If `duplicate_loop` is used, report it as a review flag before treating it as a failure.

## 4. Looping and repeated tool calls, and what they say about the tools

| Pattern | Runs | Reading |
|---|---|---|
| The same call with identical arguments is repeated | B256 (precipitation for Phoenix, 2023-07-26, three times), R26 (Richmond irradiance, three times), B045 (four places, each fetched twice), B070, B120, B209, B221 | No tool is missing: the model already had the result. The model may not be reading the earlier result, which could mean the response is long or hard to read (**the response may be too broad**). This needs checking against the step-7 tool responses. |
| Many single-place calls in one response | B024 (8 `at_location`), P-B047-B048 (10 `at_location`), B110 and P-B110 (4 `at_location` + `area_mean`) | `at_location` is **too granular** for multi-place questions. `compare_…_between_locations` takes a `places` list, but the model often skips it or calls it once per pair (P-B047-B048 run 1: 11 `compare` calls). The compare tool description may need to say that it accepts many places. |
| The same daily call with shifted dates until the cap | B067 (Fairfax "last week": 3 `nasa_daily` calls, one returns `temporal_not_available`), B033, and B024 in 01A-204 | The model searches for the latest available date. A "latest available date" field or tool **seems to be missing**: `list_sources` does not answer it directly enough for the model to use. |
| Seasonal-cycle calls for each place | B024, B032, B130 | The same granularity issue as `at_location`, for NASA seasonal data. |

## 5. New runner options (opt-in, Campaign 2 only)

| Option | Stop reason | Effect |
|---|---|---|
| `--max-user-turns N` | `max_turns` | User turns after N are not sent. |
| `--max-model-requests-per-case N` | `budget` | A total across all turns. The per-turn cap of 4 stays. Tool calls in the last allowed response are not run. |
| `--max-tool-calls-per-response N` (proposed 4) | `budget` | The first N calls run; the rest are not run. |
| `--max-duplicate-calls N` | `duplicate_loop` | A call identical in name and arguments to one already run N times is not run. |
| `--max-network-retries N` | (stays a `timeout` error) | A campaign-wide ceiling on timeout retries, counted apart from model requests. |

When a limit is reached:

- The run is recorded as **failed**: `failure = "limit_reached:<reason>"`, `stop_reason`, `limit_reached` (limit name, value, requests and tool calls so far), and no final answer.
- **All steps are kept**: requests, executed tool calls, earlier turns and the recorded context.
- Every pending tool call gets a structured tool message, `{"error": {"type": "evaluation_budget_reached", "stop_reason", "limit", "limit_value", "message"}}`, so the conversation stays well formed. The call is also listed in `skipped_tool_calls`. It is not added to `tool_calls`, so tool grading only sees calls that actually ran.
- The campaign continues with the next case.
- When any limit is on, a timeout gets `stop_reason = "timeout"`, the per-turn cap gets `stop_reason = "budget"`, and the evidence records `execution.model_requests`, `execution.network_retries` and `execution.stopped_by_limit`. The config records the limits as `limits_01A_217`.
- **The timeout and retry policy is unchanged.** There is still one retry after the cooldown, and a second timeout still stops the campaign. `--max-network-retries` only adds a ceiling, and it is off by default.

## 6. Open items

- [x] Definition agreed with the partner: 5 user turns (3 November 2026 partner meeting). Applied in `scripts/evaluation/run_campaign_2.sh`, keeping the cap of 4 model requests per user turn.
- [ ] Tool-calls-per-response limit decided. Proposed: off, reported as a metric only. Pending.
- [ ] Frozen commit and batch plan filled into `run_campaign_2.sh` at the 01A-224 re-freeze.
- [ ] Rerun section 2 on the Campaign 1 step files once Campaign 1 has run.
- [ ] Partner to confirm cancellation behaviour before any change to the timeout and retry policy.
