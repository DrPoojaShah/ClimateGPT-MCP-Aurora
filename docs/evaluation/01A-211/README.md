# 01A-211 — Root cause of the HTTP 400 errors in the 01A-153 pilot

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-211 (subtask of 01A-175, relates to 01A-176)

Owner: John Matthew Kope. Verifier: Pranavi Potnuru (@ppotnuru).

Status: root cause confirmed by replay, logging added, threshold measured (27 October 2026). The fix (01A-176, compact NASA POWER results) is merged, and the full pilot rerun passed locally and on the VM (28–29 October 2026). The findings were emailed to the partner on 29 October 2026 at 21:39 UTC (copy on the team SharePoint: [01A-211 Partner Email 2026-10-29](https://gmuedu.sharepoint.com/sites/Fall-2026-DAEN-690-001-GRP-TeamA2/Shared%20Documents/DRAFTS/JOHN%20MATTHEW%20KOPE/01A-211%20Partner%20Email%202026-10-29.docx?d=w60e76d0401b84caa941a82a6dd8389ce)); their answer on which log was checked is pending.

## Finding

The three HTTP 400 errors were **context-window rejections by the model server**. They were not rate limits, and they were not errors in our MCP server. Replaying the exact failed requests returned this body (captured for the first time, [P-B056](replays/P-B056-exact.json)):

> `litellm.ContextWindowExceededError: litellm.BadRequestError: ContextWindowExceededError: Hosted_vllmException - "This model's maximum context length is 65536 tokens. However, you requested 2048 output tokens and your prompt contains at least 63489 input tokens, for a total of at least 65537 tokens. Please reduce the length of the input prompt or the number of requested output tokens. (parameter=input_tokens, value=63489)"`

| | |
|---|---|
| **Failing stage** | Client → model request: the request that carries the tool results back to the model |
| **Component** | vLLM, which serves `climategpt4-moe36-int4`. It rejects the request while checking its length, before any token is generated. LiteLLM passes the error on as `ContextWindowExceededError`, and Cloudflare returns it as HTTP 400 |
| **Rule** | prompt tokens + `max_tokens` ≤ 65,536. The runner sends `max_tokens: 2048`, so the prompt may be at most 63,488 tokens |
| **Why the prompt got that large** | Each NASA POWER daily result for one month and one parameter is about 38 KB of JSON, about 14,700 tokens. In all three runs the model requested 4–12 of them in one round, and the next request carried all the results back |

vLLM stops counting at the limit, so "at least 63489" is the same in all three bodies. The real prompts of P-B016 and P-B082 (about 515 KB) were far larger.

## Why the partner's logs show the requests as successful

The rejection happens in vLLM's length check, before the request is scheduled for generation. No tokens are generated or billed. The 400s came back in 1.1–1.8 s, whereas successful requests of similar size took 7–19 s. A log of completed generations or of token usage therefore has no failed entry for these requests. A request log further up (LiteLLM or Cloudflare) would show the request as received.

This explanation is based on the error chain in the body above and on the timing. We have not seen the partner's logs. To confirm it, we asked the partner on 29 October ([email](https://gmuedu.sharepoint.com/sites/Fall-2026-DAEN-690-001-GRP-TeamA2/Shared%20Documents/DRAFTS/JOHN%20MATTHEW%20KOPE/01A-211%20Partner%20Email%202026-10-29.docx?d=w60e76d0401b84caa941a82a6dd8389ce)) which log they checked, and whether LiteLLM's failure log (`ContextWindowExceededError`) shows the three timestamps below.

| Run | Original 400 (UTC) | Evidence file |
|---|---|---|
| P-B016 repeat 2 | 16 Oct 2026 00:07:21 | [`01A-153/pilot-mcp-2026-10-15.json`](../01A-153/pilot-mcp-2026-10-15.json) |
| P-B056 repeat 1 | 16 Oct 2026 00:56:00 | [`01A-153/pilot-mcp-2026-10-16-symlink.json`](../01A-153/pilot-mcp-2026-10-16-symlink.json) |
| P-B082 repeat 2 | 16 Oct 2026 01:07:21 | same |

## Reproduction

The pilot stored every tool call with its arguments and full MCP result. [`scripts/diagnostics/replay_http_400.py`](../../../scripts/diagnostics/replay_http_400.py) rebuilds the failed request from that evidence: the same system prompt, question, tool calls and tool results, plus the 5 tool schemas of the pilot commit `c7101dd` ([`tools-c7101dd.json`](tools-c7101dd.json)). It sends the request once and records the status, request size, number of messages, token usage and the full error body.

The old evidence does not record which request each tool call came from, so the rounds were taken from the stored prompt-token counts (for example, P-B082's second request grew by 15k tokens, which is one NASA result). Tool-call IDs are ordinals because the originals were never stored. Neither changes the size of the request.

All replays were sent one at a time on 27 October 2026 with the Team A key.

| Replay | Tool results | Request bytes | Messages | Status | Prompt tokens |
|---|---|---|---|---|---|
| [P-B016 exact](replays/P-B016-exact.json) | 14 (12 in the last round) | 518,067 | 19 | **400** | ≥ 63,489 |
| [P-B056 exact](replays/P-B056-exact.json) | 5 (4 in the last round) | 183,372 | 9 | **400** | ≥ 63,489 |
| [P-B082 exact](replays/P-B082-exact.json) | 12 (11 in the last round) | 513,983 | 16 | **400** | ≥ 63,489 |
| [P-B056 without the tool schemas](replays/P-B056-no-tools.json) | 5 | 177,259 | 9 | 200 | 61,736 |

All three failures reproduce with the same error. P-B056 exceeded the limit by one token. Without the 5 tool schemas (about 1,750 tokens), the same conversation fits.

### Threshold

P-B082's last round replayed with only the first 1–4 of its NASA results:

| NASA results in the last round | Request bytes | Status | Prompt tokens |
|---|---|---|---|
| [1](replays/P-B082-keep1.json) | 89,830 | 200 | 30,856 |
| [2](replays/P-B082-keep2.json) | 132,785 | 200 | 45,789 |
| [3](replays/P-B082-keep3.json) | 174,387 | 200 | 60,249 |
| [4](replays/P-B082-keep4.json) | 217,346 | **400** | > 63,488 |

- The limit is a token count: 63,488 prompt tokens with `max_tokens` 2048. For this NASA JSON it falls at about 180 KB of request, which is about 2.9 bytes per token.
- **Each 38 KB NASA daily result costs about 14,700 tokens**, so four of them already fill the window.
- For 01A-176, at the target of under 4 KB per result (about 1,400 tokens), twelve results would take about 17,000 tokens.

### Current `main`

The three questions were also run live once each on the VM at `7c1be1e` (current `main` plus the logging below; store via the deployment symlink): [`current-main-3q-2026-10-27.json`](current-main-3q-2026-10-27.json).

| Question | Tools called | Largest request | Largest prompt | HTTP errors |
|---|---|---|---|---|
| P-B016 | seasonal cycle (tool 6) | 40,403 bytes | 12,993 tokens | 0 |
| P-B056 | seasonal cycle (tool 6) | 40,419 bytes | 13,018 tokens | 0 |
| P-B082 | data sources and locations (tool 3) | 20,670 bytes | 5,793 tokens | 0 |

- Since 01A-128 added the seasonal-cycle and period tools, these questions no longer fetch month by month, so they stay far below the limit.
- The cause is still present for any question that makes the model fetch several months of daily data: the daily result is unchanged at about 38 KB.
- A seasonal-cycle result is about 23 KB (about 8,200 tokens), which is also worth compacting in 01A-176.
- P-B016 and P-B056 are graded `fail` because the 01A-153 pilot cases still expect a decline from before tool 6 existed. This is a grader expectation, not an endpoint problem; the 01A-151 bank cases (01A-210) expect the tool-6 answer.

### Full pilot rerun after 01A-176

The full 01A-153 MCP pilot (30 questions × 3 repeats, `--repeats 3 --pause 2 --max-requests 400 --timeout 90`) was rerun after 01A-176 was merged, without `--continue-on-client-error`. Locally the store was read via `NASA_POWER_STORE` from a copy of the VM store.

| Run | Commit | Evidence | Time (UTC) | Runs | Requests | HTTP 400/413 | Timeouts (retried) | Score | Outcome |
|---|---|---|---|---|---|---|---|---|---|
| Attempt 1 (Mac) | `69c41e5` | [`pilot-mcp-2026-10-28-local.json`](pilot-mcp-2026-10-28-local.json) | 28 Oct 05:39–05:50 | 22 / 90 | 44 | 0 | 1 (not retried; before the retry existed) | 17 / 22 | Stopped on a model-request timeout |
| Attempt 2 (Mac) | `69c41e5` | [`pilot-mcp-2026-10-28-local-run2.json`](pilot-mcp-2026-10-28-local-run2.json) | 28 Oct 05:51–06:22 | 61 / 90 | 126 | 0 | 1 (not retried; before the retry existed) | 52 / 61 | Stopped on a model-request timeout |
| Run 3 (Mac) | `c317a30` | [`pilot-mcp-2026-10-28-local-run3-c317a30.json`](pilot-mcp-2026-10-28-local-run3-c317a30.json) | 29 Oct 00:11–00:49 | 90 / 90 | 181 | 0 | 0 | **81 / 90** | **Pass** |
| VM verification (Aurora VM) | `c317a30` | [`pilot-mcp-2026-10-29-vm-c317a30.json`](pilot-mcp-2026-10-29-vm-c317a30.json) | 29 Oct 01:00–02:00 | 90 / 90 | 184 | 0 | 0 | **78 / 90** | **Pass** |

- **Attempt 1 was not caused by host sleep.** The macOS power log (`pmset -g log`) shows a single 4-second lid-close DarkWake (`Clamshell Sleep`) at 05:47:31–05:47:35 UTC, then full wake. The request that timed out (P-B075 repeat 1, request 2: 22,937 bytes, 6 messages) was sent at 05:48:37, 62 seconds after the Mac was fully awake again, and timed out at 05:50:08. The log has no sleep or wake event during that wait. The cause is a server or network stall, not sleep.
- **Attempt 2** stopped the same way with the Mac awake throughout: P-B035 repeat 3, request sent 06:20:59 (19,653 bytes, 4 messages), no reply within 90 seconds. The power log has no sleep or wake event in this window either. (The evidence's `aborted.http_status` shows 200: the runner reports the last non-empty status of the run, which here is the earlier successful request, not a status from the timed-out one.)
- Both stalls were a single request getting no reply. Neither had an HTTP error, and the largest requests were 41,060 and 49,040 bytes. Both runs are kept as evidence and are not counted toward the pass criteria.
- **Timeout retry (`c317a30`).** The runner now resends a model request that times out exactly once. Each timeout is recorded in `execution.timeouts_retried` (question, repeat, request index, time, request bytes, retry outcome), and on the request entry and per-step round as `timeout_retry`. A second timeout still stops the run. HTTP 400/413 and all other errors are never retried. Run 3 needed no retry: no request timed out. Before the retry the runner now waits a cool-down (`RETRY_COOLDOWN_SECONDS`, 120 s by default, `--retry-cooldown` to change it) instead of only the usual 2 s pause, and records it as `timeout_retry.cooldown_seconds`. The partner allows one request at a time, and we cannot confirm that our client disconnecting stops generation upstream, so a timed-out request may still be running on their server; the cool-down gives it time to finish before we send again. The 120 s is a risk-control measure chosen from our observed response times (successful requests 7–19 s, the HTTP 400s 1.1–1.8 s, `max_tokens` 2048). It is not a confirmed Cloudflare, LiteLLM or vLLM server-side timeout, and it does not guarantee that the first generation has stopped. We can ask the partner for their LiteLLM/vLLM request timeout to confirm or adjust it.
- **Run 3 meets the pass criterion.** 0 HTTP 400/413 (all 181 requests returned 200), 81 / 90 overall (≥ 77), tool selection 90 / 90, largest request 84,539 bytes. All 9 failures are P-B016, P-B056 and P-B065 (3 repeats each), graded `no_decline_or_unavailable_statement`. The 01A-153 cases expect a decline because the seasonal-cycle and period-comparison tools did not exist then. The model now calls those tools and reports the values, so these are stale grader expectations (see the P-B016/P-B056 note above), not failures caused by the compact format.
- **The VM verification also passes.** 0 HTTP 400/413 (all 184 requests returned 200), no timeouts, 78 / 90 overall (≥ 77), tool selection 88 / 90, largest request 41,060 bytes. Besides the same 9 stale-expectation failures (P-B016, P-B056, P-B065), it has three more, none caused by the compact format: P-B049 repeat 1 gave the correct answer from the NASA daily tool (Riyadh 44.62 °C vs Phoenix 41.74 °C) but missed the grader's expected wording (`expected_statement_missing`), and P-B158 repeats 2 and 3 called the Global Solar Atlas tool for an out-of-scope forecast question before declining (`tool_called_for_out_of_scope_question`); that tool does not use the compact NASA format, and the local run called no tool for P-B158. The VM evidence has `git_head: null` because the runner's git lookup returned nothing on the VM; the run script checked that the worktree was at `c317a30` before starting.
- A VM run started at 29 Oct 00:57:45 UTC was stopped by hand after about 3 minutes, while the run script was being switched to load the key from the shared VM file. It saved no evidence and is not counted.
- **Largest request in the rerun, against the 65,536-token limit.** Mac (run 3): 25,947 tokens (25,639 prompt + 308 completion), P-B047-B048 repeat 1, request 5, 84,539 bytes, sent 29 Oct 00:24:45 UTC. VM: 13,719 tokens (13,101 prompt + 618 completion), P-B016 repeat 2, request 2, 40,950 bytes, sent 29 Oct 01:27:20 UTC. Both are from the `usage` field of the evidence files. The largest request is at most 40% of the limit, and the prompt is at most 40% of the 63,488 tokens allowed with `max_tokens` 2048. This is the 01A-176 criterion on the largest pilot conversation, kept here under 01A-211.
- The partner confirmed on 28 October 2026 that the context window is 65,536 tokens, input and output together, which matches the limit in the captured HTTP 400 bodies.

## Logging added to the runner

`scripts/integration/climategpt_mcp_nl.py` now logs, for every model request (on by default):

| Field | Content |
|---|---|
| `request_bytes` | Size of the JSON request body |
| `messages` | Number of messages in the request |
| `usage` | Prompt, completion and total tokens (on success; already logged before) |
| `error_body` | Full response body of any HTTP error, up to 64,000 characters, with the key removed if the server echoed it (`error_body_truncated` says if it was cut) |
| `error_kind`, `context_limit_tokens`, `requested_output_tokens`, `prompt_tokens_at_least` | Extracted from a vLLM context-window error |

The 01A-119 probe (`scripts/climategpt_validation/probe.py`) still drops error bodies by default. The runner turns them on with `error_body=True`. Successful response bodies, keys, headers and tool-call IDs are still never stored.

## Exit criteria (card 01A-211)

Mirrors the live card wording (rewritten 28 October 2026).

- [ ] Root cause documented with evidence: the failing stage (client → model request), the component, and why the partner's logs show success. Stage and component are confirmed by replay; the partner-log explanation is reasoned (rejection before generation, fast 400s) and not yet confirmed against their logs.
- [x] Runner logs, for every model request: request size in bytes, number of messages, token usage, and the full response body on any HTTP error
- [x] P-B016, P-B056 and P-B082 reproduced; the request size and token count at which the 400 occurs recorded and compared with the 65,536-token limit
- [x] Raw HTTP 400 response body from each reproduction attached as evidence
- [x] Full 01A-153 MCP pilot (30 questions × 3 repeats) rerun after 01A-176 is merged, without `--continue-on-client-error`: zero HTTP 400/413, and overall score no lower than 77 of 90 with no failure caused by the compact format (Mac 81/90, VM 78/90, see above)
- [x] Findings and timestamps sent to the partner (29 October 2026, 21:39 UTC; [copy on the team SharePoint](https://gmuedu.sharepoint.com/sites/Fall-2026-DAEN-690-001-GRP-TeamA2/Shared%20Documents/DRAFTS/JOHN%20MATTHEW%20KOPE/01A-211%20Partner%20Email%202026-10-29.docx?d=w60e76d0401b84caa941a82a6dd8389ce))
- [ ] Unit tests pass in CI; pull request reviewed and merged before the version freeze (01A-170)
- [ ] Verifier: @ppotnuru

## Verification

- `python3 -m pytest tests/unit -q`: 853 passed. `tests/unit/test_http_400_diagnostics.py` adds 10 tests: error bodies dropped by default in the probe and kept with the key removed by the runner, truncation, parsing the captured vLLM body, size and message logging per request, an HTTP 400 recorded with its body, replay rebuild/trim/pad, and the committed replays checked against the finding.
- At `c317a30` (timeout retry): full suite `pytest -q` passed on the Aurora VM (`~/venv-full`: 1001 passed, 19 skipped). Locally it passed apart from the step-record template test, which `c317a30` fixes, and `tests/unit` then passed (880). Three new tests in `tests/unit/test_http_400_diagnostics.py` cover one timeout then success (retried, recorded in the evidence and per-step round), two timeouts (run stops), and no retry on HTTP 400 or 413.
- `flake8 src tests --select=E9,F63,F7,F82` and `black --check src tests`: clean.
- No key appears in any file in this folder.

## Reproduce

```bash
# One replay (sends one request). Key in the environment, never on the command line.
python3 -m scripts.diagnostics.replay_http_400 \
  --evidence docs/evaluation/01A-153/pilot-mcp-2026-10-16-symlink.json \
  --run P-B056 --repeat 1 --rounds 1,4 \
  --tools docs/evaluation/01A-211/tools-c7101dd.json --out NEW-replay.json

# P-B016: --evidence docs/evaluation/01A-153/pilot-mcp-2026-10-15.json --run P-B016 --repeat 2 --rounds 1,1,12
# P-B082: --run P-B082 --repeat 2 --rounds 1,11   (add --keep N for the threshold)
```
