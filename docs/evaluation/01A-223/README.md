# 01A-223: Frozen version on the 102-question sample (before measurement)

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-223

The frozen evaluation version run once on the 01A-222 sample, in baseline and MCP mode. This is the "before" side of the 01A-182 comparison. Nothing from the 3 November optimisation brief was applied. Run on the Aurora VM on **3 November 2026**, with approval from Matthew and Pooja for this run only.

## Inputs (checked before the first request)

| Item | Value |
|---|---|
| Commit | `7d2da23c1cd3d7d7a3162a6ec764d52eb202d346`, separate worktree, clean tree (`git status --porcelain` empty) |
| NASA POWER store | `nasa-power-daily-20261027-r20261030T061501236256Z` (`/srv/team-aurora/data/nasa_power_sprint3`, data SHA-256 `f572b88e…a105ad13d`) |
| Question bank SHA-256 | `0bf19f1f8a1b0a172d0fd8040b71586bb1d055828eea8305e60baef818f01e53` |
| Manifest (PR #119, commit 9135ee7) | `d091e75042fedf97196b434f526e33b5c8d62bd1b1b94ba94074c619b49be0bc` |
| Sample list `sample.csv` | `3372c1f461b9aa664f4a37f24128bd2ebe0a4dd302a1dae948b29c1af6ba7a0c` |
| ID list `inputs/sample-ids.txt` (102 IDs, manifest order) | `be512e5165ed9dfc60bd5b84685320e5b6a3dad6061eaa5d173e20463f61bfd2` |
| Date anchor (UTC date of the first request) | **2026-11-03** (first request 17:18:01Z) |
| Settings | as frozen in 01A-170: `--pause 2 --timeout 90 --repeats 1 --continue-on-client-error --bank --steps-out`, one request at a time |

**How the 102 IDs were passed.** The runner takes question IDs with `--only`, so nothing in the frozen tree changed. The manifest and sample list were read with `git show 9135ee7:…` into a folder outside the worktree. The wrapper [`inputs/run-01A-223.sh`](inputs/run-01A-223.sh) checks every hash above, loads the Team A key from `/etc/team-aurora/.env` without printing it, and calls the frozen runner, baseline first and then MCP. It ran inside tmux. Request caps follow the freeze formula (baseline ceil(1.2 n), MCP 4 n), with n = 117 user turns, because each multi-turn case sends one request per turn: 141 and 468. The caps only stop a runaway run, and neither was reached.

## Results

| | Baseline | MCP |
|---|---|---|
| Questions run | 102 / 102 | 102 / 102 |
| Requests (all HTTP 200) | 117 | 237 |
| Tool calls | 0 | 185 |
| **Run time** | **18.4 min** (17:18:01–17:36:23Z) | **31.0 min** (17:36:23–18:07:26Z) |
| Model time | 869.8 s | 970.0 s |
| Pause time (2 s between requests) | 232.2 s | 472.6 s |
| Tool execution | 0 s | 411.2 s |
| Other (client, MCP server start) | 0.1 s | 8.4 s |
| Time per question, mean / p90 | 10.8 / 18.0 s | 18.2 / 34.2 s |
| Time per request (all components) | 9.4 s | 7.9 s |
| Tokens, prompt / completion / total | 9,840 / 109,597 / 119,437 | 1,812,883 / 90,786 / 1,903,669 |
| Largest request (total tokens) | 2,160 | 44,441 |
| Requests over 65,536 tokens | 0 | 0 |
| HTTP 400/413, timeouts, retries | 0 | 0 |
| Runner score (answer pass) | 24 / 102 | 83 / 102 (tool pass 97, overall 82) |

**Both modes together: 49.4 minutes, 354 requests, 0 errors.** The 01A-222 projection at today's speed was about 47 minutes (17.9 + 28.7). The measured time is 2.8 minutes over that, mostly in MCP: tool execution took 411 s, about 2.2 s per call.

Grading (01A-172) and diagnosis (01A-177) use the evidence files. The runner scores above are the automatic ones only.

Notes:
- 13 baseline answers stopped at the 2,048-token output limit (`finish_reason: length`). They are kept as recorded.
- **Repeat panel: not run.** It does not fit the 2,880 s gate at today's speed (the primary pass alone took 2,965 s), and the approved scope was the primary pass only.

## Files

| File | What it is | SHA-256 |
|---|---|---|
| `01A-223-baseline-20261103.json` | Baseline evidence (runner output) | `1324023d…3d5d0773` |
| `01A-223-baseline-20261103-steps.json` | Baseline step records | `0e4489f7…03cdf324` (raw on VM `cd2a2d32…edaf1101`) |
| `01A-223-mcp-20261103.json` | MCP evidence (runner output) | `02a3ac2a…666d14bf` |
| `01A-223-mcp-20261103-steps.json` | MCP step records | `5fd8faa1…412c052e` (raw on VM `5d4ee77b…9ef884f3`) |
| `requests.csv` | One row per request: time, gap, model and tool seconds, tokens, status | `4465dc03…a6ee2d2d` |
| `runs.csv` | One row per question and mode: time per component, tokens, errors, verdicts | `85e788dc…8d71fc09` |
| `summary.json` | Summary per mode | `96427adc…60f40392` |
| `run-log.txt` | Run log: commit, hashes, store, caps, start and end times, request counts | `52ff19fd…21be878b` |
| `inputs/` | ID list, wrapper and analysis script | |

Full hashes are in `SHA256SUMS`. The only edit after the run: in the two step records, the local folder in `evidence_file` was replaced with the file name, as in the 01A-170 smoke test. The evidence files themselves are unchanged.

How the time components are computed (`inputs/analyze_01A223.py`): model = request latency; tool = from the response that asked for tools to each tool call's completion time; pause = the remaining gap before each request; other = the rest of the run time.

## Secret and ID check

Every output file was searched for the Team A key and the other key in the shared file, using `grep -c -F` with the value loaded in the shell and never printed: 0 matches. There were also 0 matches for `Bearer`, `Authorization`, `sk-…` and `chatcmpl`. Every tool-call ID is a runner ordinal (`call_N`).

## Exit criteria

- [x] Run started from the frozen commit 7d2da23 with a clean tree, the frozen store version, and the question-bank checksum checked
- [x] All 102 sample questions run in baseline and MCP mode, one run each, one request at a time; the repeat panel is recorded as "not run" with the reason
- [x] Evidence files and step records (--steps-out in both modes) exist for every run
- [x] Every HTTP error (400/413), timeout or request over the 65,536-token limit is recorded against its question; the total number of errors is reported (0)
- [x] Time per run and per component (model, pause, tool execution) recorded, with token and time data for every request and a summary per mode
- [x] Run log records the commit, store version, manifest and sample-list hashes, date anchor, start and end times, and request counts
- [x] No key, token or original tool-call ID in any output file
- [x] The set-up is unchanged from the freeze (no optimisation applied)
- [x] Evidence committed under docs/evaluation/ with a short README of counts per mode, errors and the time summary
- [ ] Pull request reviewed and merged
- [ ] Verifier: @ppotnuru
