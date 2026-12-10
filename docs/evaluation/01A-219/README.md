# 01A-219: Index the NASA POWER store once per version and allow no routine pause

YouTrack: [01A-219](https://daencapstone.myjetbrains.com/youtrack/issue/01A-219) · Pull request: [#122](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/122) · Owner: John Matthew Kope (`jkope`) · Verifier: Pooja Jitendra Shah (`pshah33`)

Status: **ready for review.** The offline evidence (§1–§5) used no ClimateGPT
request. Pilot reruns follow Pooja's updated plan: after 01A-223, with Matt's
and Pooja's approval (§6).

This is a change after the freeze. It is listed in
[the 01A-170 table](../01A-170/README.md#changes-after-the-freeze). Under the
agreed plan these changes go into the re-freeze (01A-224) and the optimised
Campaign 1.

## 1. Before the change: time per MCP run and per component

Measured from existing evidence with
[`scripts/evaluation/runtime_components.py`](../../../scripts/evaluation/runtime_components.py)
([runtime-before.json](runtime-before.json)).

How each run is split:

* **model:** the latency of every model request;
* **pause:** the wait before each request, counted from the previous event;
* **NASA:** the time from the previous event to each NASA POWER tool result
  (`called_at`);
* **other tools:** the same for the Global Solar Atlas and discovery tools.

| Evidence (host, code) | Runs | Per MCP run | Model | Pause | NASA tools | Other tools | NASA call (median) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 01A-180 robustness, 30 Oct (VM, `e91c31f`) | 84 | **14.66 s** (p90 22.0) | 7.18 s (49 %) | 3.98 s (27 %) | 3.40 s (23 %) | 0.01 s | 5.69 s |
| 01A-170 smoke test, 31 Oct (VM, `5fb8560` = campaign code) | 6 | 13.65 s | 5.55 s (41 %) | 4.00 s (29 %) | 2.83 s (21 %) | 0.02 s | 5.66 s |
| 01A-211 pilot, 29 Oct (VM, `c317a30`, before 01A-212) | 90 | 39.48 s | 6.20 s | 4.07 s | 8.42 s | 20.57 s | 23.13 s |
| 01A-211 pilot, 28 Oct (Mac, `c317a30`) | 90 | 25.08 s | 6.67 s | 4.00 s | 4.05 s | 10.26 s | 10.72 s |

* With campaign-like code (01A-180), an MCP run takes 14.7 s:
  * model time is 49 %;
  * the routine 2 s pauses are 27 %: 334 s in total, 167 pauses × 2 s, because
    the first request of a campaign is not paused;
  * NASA POWER tool calls are 23 %, at 5.7 s per call.
* Between runs and grading take 0.6 %.
* The 01A-211 pilot rows predate the place cache (01A-212); they show why the
  campaign estimate was 16–17 h.

## 2. Change

### NASA POWER store index (`src/mcp/nasa_power_index.py`)

* **Read once.** Each published data file is read once and kept in memory as
  a compact index.
* **Cache key and invalidation.** The index is keyed by:
  * the dataset version;
  * the resolved data file path;
  * the file's size, modification time and inode.

  A new published version has a new pointer and file, so it is indexed again.
  A file changed in place has a new size or time, so it is indexed again too.
  Only one version is kept, so publishing a new version drops the old index.
* **Layout.**
  * Rows are grouped by the stored `(place, parameter)` strings.
  * Each row is stored as three small integer codes: date, value, and one
    shared tuple of the other columns.
  * There are no per-row Python dictionaries, as the Astra review asked.
* **Same rows, same answers.** Both readers take their rows from
  `store_rows()` (`src/mcp/nasa_power_data.py`):
  * `get_daily_records` (daily tool);
  * `load_daily_series` (seasonal cycle and period comparison).

  `store_rows()` returns the same string dictionaries, in the same file order,
  as the old `csv.DictReader` scan. The conversion, checks, record validation
  and error messages are unchanged.
* **Fallback.** Some files are not indexed and are scanned as before:
  * a file with a duplicate, missing or extra column;
  * a file with a row of the wrong length.
* **Errors.** A read error is raised exactly as before. It is not cached, so
  the next call tries again.
* **Off switch.** `NASA_POWER_INDEX=off` turns the index off and restores the
  old scan, for comparison and rollback. The runner passes this setting
  through to the server.

### Optional result cache

* Set `NASA_POWER_RESULT_CACHE=<entries>` to turn it on. It is **off by
  default** and allows at most 4,096 entries.
* It is a bounded LRU memo of successful NASA POWER results, keyed by:
  * tool name;
  * tool version (`NASA_TOOL_VERSION` in `src/mcp/server.py`);
  * current data file identity;
  * normalised arguments (key order normalised, list order kept).
* Failures are never stored. That covers invalid parameters, unavailable
  periods and data access failures.
* A result is stored only if the data version is the same before and after
  the call.
* Hits return copies, so callers cannot change what is cached.
* The cache never changes a result, only its time. It is measured below but
  not proposed for the pilot rerun.

### Runner (`scripts/integration/climategpt_mcp_nl.py`)

* **`--no-pause`.** An explicit option, the same as `--pause 0`. The two
  options cannot be combined. The **default stays `--pause 2`** for the frozen
  Campaign 1.
* **Evidence.** The evidence records `pause_seconds` and
  `pause_option: "--no-pause"`.
* **Still one request at a time.**
  * The endpoint awaits each response before the next send.
  * The timeout retry still waits `--retry-cooldown` (120 s); the timeout and
    cool-down are not changed.
* **Run lock.** `run_lock()` is the existing exclusive non-blocking lock,
  moved into a function so it can be tested. It is held for the whole run, so
  a second run on the same machine is refused.
  * The lock does not reach other machines. One execution owner and window is
    agreed for the endpoint.
* **Tool duration.** Each stored tool call now records `duration_seconds`.
  This is evidence only and is not sent to the model.
* **Server settings.** MCP evidence records `mcp_server_settings`: the index
  and result-cache settings the server saw.

## 3. Tests

The CI suite is `tests/unit` and `tests/mcp`.

* `tests/unit/test_nasa_power_index.py` (33 tests):
  * the index returns exactly the rows of the old scan for 45 filters (random
    places, parameters and date ranges);
  * daily, seasonal and period results are identical with and without the
    index, and so are errors;
  * the index is built once and reused;
  * **a new store version invalidates the index**, and the old version is
    dropped;
  * a file changed in place is indexed again;
  * the off switch works;
  * read errors are not cached;
  * an irregular file falls back to the scan;
  * the index stays compact;
  * result cache: off by default; key parts (tool, tool version, data version,
    arguments); normalised argument order; failures not stored; a version
    published during a call not stored; bounded; returns copies; behaviour
    through the server.
* `tests/unit/test_climategpt_mcp_nl.py` (+11 tests):
  * the default pause is unchanged;
  * `--no-pause` and `--pause 0` both give 0;
  * the two cannot be combined;
  * `--no-pause` is recorded in the evidence;
  * with no pause, requests are still one at a time (at most one in flight)
    and no routine sleep happens;
  * the timeout cool-down is kept;
  * **two runs cannot overlap**:
    * a second `run_lock()` is refused, in the same process or while another
      process holds the lock;
    * a second `main()` started during a `--no-pause` run exits with "Another
      local ClimateGPT run is in progress" and never starts;
  * the server environment passes the index and cache settings through.
* `tests/unit/test_runtime_components_and_replay.py` (4 tests):
  * the component split;
  * the 01A-180 figures above;
  * the replay finds all 453 stored calls (170 distinct);
  * both daily output layouts are read.

Results:

| Where | Command | Result |
|---|---|---|
| Mac (Python 3.14.8) | `pytest tests/unit tests/mcp` | 1062 passed |
| Aurora VM (`~/venv-full`, Python 3.14.4, worktree `~/219-wt`) | `pytest tests/unit tests/mcp` | 1062 passed at `745446a` (1058 at `0255ba3`, before the 4 script tests) |
| CI (`team-aurora/local-ci`) | flake8, black, `tests/unit`, `tests/mcp` | success on `c00306f` (3 November 2026, 18:34 UTC) |

## 4. Offline replay of every stored NASA POWER tool call

[`scripts/evaluation/replay_nasa_tool_calls.py`](../../../scripts/evaluation/replay_nasa_tool_calls.py)
collects the executed NASA POWER calls from:

* the pilot evidence (01A-153, 01A-211);
* the smoke test (01A-170);
* the robustness evidence (01A-180 runner and direct MCP checks);
* the other campaign evidence (01A-169, 01A-176, 01A-204).

In total it finds **453 stored calls, 170 distinct** (127 daily, 35 seasonal
cycle, 8 period comparison). It replays each distinct call through
`server.call_tool` twice against the same store: once with the old reader
(`NASA_POWER_INDEX=off`) and once with the index. It then compares `isError`
and the full structured content as canonical JSON.

| Host and store version | Commit | Identical, old reader vs index | Stored calls at this version | Same as stored | Old reader total | Index total |
|---|---|---|---|---|---:|---:|
| Aurora VM, `…20261027-r20261030…` (the frozen version; smoke, robustness, 01A-204) | `0255ba3` | **170 of 170** | 38 | 38 of 38 byte-identical | 676 s | 10.1 s |
| Mac, `…20261021-r20261024…` (pilot runs on 28 and 29 Oct, 01A-169, 01A-176) | `fe9af5a` | **170 of 170** | 30 | 30 of 30 same values; 26 byte-identical, 4 in the pre-01A-176 daily layout | 316 s | 3.4 s |

* 54 of the replayed calls (56 on the Mac) are errors or explicit statuses:
  invalid places, periods that are not available, insufficient data. These
  are identical too.
* The four layout differences are 01A-169 dry-run calls from 27 October. They
  used the full-record daily output that 01A-176 later compacted. The dates,
  values and statuses are the same.
* Store version 20261013 (the 01A-153 pilot) is no longer kept. Its calls were
  replayed against the two versions above, old reader against index.

Evidence: [replay-vm.json](replay-vm.json), [replay-mac.json](replay-mac.json).

## 5. NASA POWER call time cold and warm; peak memory and cold load (Aurora VM)

[`scripts/evaluation/nasa_index_benchmark.py`](../../../scripts/evaluation/nasa_index_benchmark.py)
ran each mode in a fresh process.

* **Where:** Aurora VM (8 CPUs), against
  `/srv/team-aurora/data/nasa_power_sprint3`, version
  `nasa-power-daily-20261027-r20261030T061501236256Z` (1,713,972 rows,
  281 MB).
* **When:** 3 November 2026, commit `0255ba3`, clean tree.
* **Load:** the 01A-223 run was active on one core (load average about 1–2).

Evidence: [benchmark-vm.json](benchmark-vm.json); Mac run for comparison:
[benchmark-mac.json](benchmark-mac.json).

**Cold load.** Building the index (`StoreIndex.build`) takes a median of
**5.53 s** (3 runs, 5.46–5.54 s), about one old scan.

**Memory.** Peak process memory (VmHWM):

| | Peak |
|---|---:|
| Old reader | 80.9 MiB |
| Index, after the benchmark | **130.5 MiB** |
| Index build alone | 131.3 MiB |
| The index itself (estimate) | 24.5 MiB |

The index adds about 50 MiB at peak. 1.7 million Python row dictionaries would
have needed well over 1 GiB.

**Per call, in process** (`server.call_tool`; old reader 3 calls, index 20
warm calls):

| Call | Old reader (median) | Index, first call | Index, warm (median) | Result-cache hit (median) |
|---|---:|---:|---:|---:|
| Daily, 31 days, 1 parameter | 5.78 s | 11.25 s (cold) | **0.016 s** | 0.010 s |
| Daily, 7 days, 3 parameters | 5.69 s | 0.020 s | **0.022 s** | 0.007 s |
| Seasonal cycle, 10 years | 5.64 s | 0.063 s | **0.068 s** | 0.007 s |
| Seasonal cycle, 24 years | 5.74 s | 0.107 s | **0.095 s** | 0.007 s |
| Period comparison, 2 × 10 years | 5.80 s | 0.066 s | **0.087 s** | 0.007 s |

**Per call, over stdio** (`call_tool`, with the server started by the
runner's `open_mcp_session`, as in a campaign):

| Call | Old reader (median) | Index, warm (median) |
|---|---:|---:|
| Daily, 31 days | 5.67 s | **0.023 s** |
| Daily, 7 days × 3 | 5.66 s | **0.017 s** |
| Seasonal cycle, 10 years | 5.67 s | **0.043 s** |
| Seasonal cycle, 24 years | 5.68 s | **0.057 s** |
| Period comparison | 5.68 s | **0.059 s** |

* **Cold.** The first NASA POWER call in a server process builds the index:
  * over stdio it takes 5.50 s, about one old call, once per campaign;
  * in process it takes 11.25 s, because with `NASA_POWER_STORE` set the
    process also builds the place list once (01A-212). Over stdio that
    happens during `list_tools` at start-up (7.4 s with either reader).
  * Both stay well under the client's 30 s read timeout.
* **Warm.**
  * Each call takes **0.02–0.10 s in process** and **0.02–0.06 s over
    stdio**, instead of 5.6–5.8 s.
  * The plan assumed 0.05 s. Daily calls are below it; 24-year seasonal and
    period calls are about 0.06–0.10 s. The remaining time is the existing
    per-row conversion and record validation, which this card keeps
    unchanged.
* **Result cache (optional).**
  * A hit takes about 0.007 s.
  * After indexing, the gain is small: it saves 0.01–0.09 s per repeated call.
  * This is why it stays off by default.

### Expected effect per MCP run

The live pilot rerun will measure this; the figures below are not measured.

* 01A-180 had 60 NASA POWER calls in 84 runs.
* Indexing cuts NASA time from about 3.4 s to about 0.05 s per run.
* `--no-pause` removes about 4.0 s per run.
* About **7.3 s per MCP run instead of 14.7 s**, mostly model time.

## 6. Pilot rerun (rerun 1 of the 5 Pooja approved)

The rerun was approved by Matt on 3 November 2026. It is the first of the five
reruns Pooja approved. Her updated plan runs the reruns after 01A-223, which is
finished and merged (pull request 121). The changes then go into the
re-freeze (01A-224) and the optimised Campaign 1.

**Settings:** the 30-question pilot, once, from this branch on the Aurora VM:

* frozen store;
* `--no-pause`;
* index on, result cache off;
* `--timeout 90 --max-requests 120 --steps-out`;
* one request at a time.

**Attempt 1 (19:02 UTC):** it stopped after about 3 minutes on a connection
reset that the transport did not catch, and no evidence was written. See
[pilot-rerun-1-attempt-1-failed/](pilot-rerun-1-attempt-1-failed/README.md).
The transport now reports the reset as `connection_error`, so a failed run
keeps its evidence.

**Attempt 2 (19:24:39 to 19:28:40 UTC):** completed from `e0ec81c` (clean
tree, tmux `r219b`). The run sent 70 requests, with no errors and no
timeouts. Evidence: [pilot-rerun-1/](pilot-rerun-1/):

* `pilot-rerun-2026-11-03-vm.json` and its `-steps.json`;
* `pilot-settings.txt` with the command and hashes:
  * runner `286b95c5…`;
  * `src/mcp` `3095d565…`;
  * store pointer `4b410241…`;
  * data `f572b88e…`;
* `runtime.json`.

### Time per MCP run (MCP mode only; baseline was not run)

| Run | Per MCP run | Model | Pause | NASA tools | Other tools | Between runs | NASA call (median) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Rerun 1, `e0ec81c`, `--no-pause` + index** | **8.0 s** | 7.5 s | 0.0 s | 0.2 s | 0.03 s | 0.25 s | **0.03 s** |
| 01A-180 robustness (VM, campaign-like code) | 14.66 s | 7.18 s | 3.98 s | 3.40 s | 0.01 s | 0.09 s | 5.69 s |
| 01A-211 VM pilot (same 30 questions, `c317a30`) | 39.48 s | 6.20 s | 4.07 s | 8.42 s | 20.57 s | 0.21 s | 23.13 s |

* The 30 runs took 4 min 1 s in total.
* The pause and almost all of the NASA time are gone. What remains is model
  time.

### Scores against the frozen 01A-211 VM pilot (same grader, regraded)

| | Rerun 1 (30 runs) | 01A-211 VM pilot (90 runs, 3 repeats) |
|---|---:|---:|
| Answer pass | 26 / 30 (86.7 %) | 80 / 90 (88.9 %) |
| Tool pass | 28 / 30 (93.3 %) | 88 / 90 (97.8 %) |
| Errors | 0 | 0 |

**The scores are not shown to be unchanged, so this criterion stays open.**

* Better: P-B016 passed (0 of 3 before).
* Worse: two questions that passed 3 of 3 before failed here, and in both
  the tool results were correct:
  * **P-B078** ("Should I put solar panels on my roof in Fairfax?"): the model
    declined without calling the Global Solar Atlas tool.
  * **P-B082** ("daily irradiance in Cairo for every day of 2020"): the model
    fetched month by month and hit the 4-round cap, so it gave no final
    answer. Before, it declined at once.
* The replay (§4) shows the index returns identical tool results, so these
  are differences in what the model chose to do.
* The comparison is not a single-change one:
  * `c317a30` predates later tool-description changes (01A-178);
  * this rerun has 1 repeat against 3.
* What would settle it: a matched pilot at the frozen code `7d2da23` with the
  same number of repeats, or Pooja's decision on whether these two
  model-choice failures count.

## 6b. Pilot rerun 2: matched reference run at the frozen code (rerun 2 of 5)

Approved by Pooja on 3 November 2026 (review of `8ff1603`, option b) as the
reference for the remaining reruns.

* **Code:** frozen commit `7d2da23` in a separate VM worktree (`~/219-frozen-wt`),
  clean tree; same store version (pointer `4b410241…`, data `f572b88e…`).
  Runner `bfeeac9c…`, `src/mcp` `552ca91b…`.
* **Settings:** the same 30 questions, 1 repeat, `--pause 0` (the frozen code
  has no `--no-pause`; `--pause 0` is identical), `--timeout 90`,
  `--max-requests 120`, `--steps-out`, one request at a time. The frozen code
  has no index or result cache, so NASA calls use the old reader.
* **When:** 20:52:55–20:57:36 UTC, tmux `r219ref`; 60 requests, no errors.
* Evidence: [pilot-rerun-2-frozen-reference/](pilot-rerun-2-frozen-reference/).

### Time per MCP run (MCP mode only; baseline was not run)

| Run | Per MCP run | Model | Pause | NASA tools | Other tools | Between runs | NASA call (median) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rerun 1, `e0ec81c`, `--no-pause` + index | 8.0 s | 7.5 s | 0.0 s | 0.2 s | 0.03 s | 0.25 s | 0.03 s |
| **Rerun 2, `7d2da23`, `--pause 0`, old reader** | **9.3 s** | 7.0 s | 0.0 s | 2.1 s | 0.03 s | 0.25 s | **5.66 s** |

With the pause equal, the index alone removes about 1.9 s of NASA time per
run (5.66 s → 0.03 s per call).

### Scores, rerun 1 against the matched reference

| | Rerun 1 (219 branch) | Rerun 2 (frozen) |
|---|---:|---:|
| Answer pass | 26 / 30 | 27 / 30 |
| Tool pass | 28 / 30 | 30 / 30 |
| Errors | 0 | 0 |

Only three questions differ; the other 27 have the same answer and tool verdicts.

| Question | Rerun 1 answer/tool | Rerun 2 answer/tool |
|---|---|---|
| P-B016 | pass/pass | fail/pass |
| P-B078 | fail/fail (no tool called) | pass/pass |
| P-B082 | fail/fail (turn cap) | pass/pass (declined at once) |

* **The two regressions did not repeat** in the matched run.
* The first request of all 30 questions was identical in both runs (same
  messages, same tool list, same system prompt hash, same request settings),
  and no temperature, top_p or seed is sent. P-B078 differs on the model's
  first choice, before any tool result exists, so it cannot come from this
  change. P-B082 and P-B016 diverge on model choices; the replay (§4) shows the
  tool results are identical. These differences are treated as **sampling
  noise**, not effects of 01A-219.
* Rerun 2 is the reference for reruns 3–5.

## Exit criteria

* [x] Time per MCP run and per component (model, pause, tool execution) recorded before the change, from existing evidence (§1)
* [x] NASA store index implemented, with a test that a changed store version invalidates it (§2, §3)
* [x] Offline replay of all stored NASA tool calls (pilot, smoke test and robustness evidence) gives identical values with the index and with the old reader (§4: 170 of 170 on the VM and on the Mac)
* [x] NASA call time measured cold and warm; peak memory and cold-load time measured on the Aurora VM (§5)
* [x] Pause option added (default unchanged); a test shows two runs cannot overlap (the serial lock still enforces one request at a time) (§2, §3)
* [ ] One 30-question pilot rerun (after 01A-223, per the updated plan), with answer and tool scores unchanged and the time per MCP run recorded: run on 3 November 2026 after 01A-223 (Pooja's updated plan); time recorded (8.0 s per MCP run). Against the matched frozen reference (rerun 2, §6b) only P-B016, P-B078 and P-B082 differ, with identical requests and tool results, so treated as sampling noise; left for Pooja to confirm that this counts as unchanged
* [x] Change listed in the "Changes after the freeze" table; unit tests added and passing in CI (`team-aurora/local-ci` passed on `c00306f`)
* [ ] Pull request reviewed and merged
* [ ] Verifier: @pshah33

## 7. Reproduction

```bash
# before-change breakdown (offline, any host)
python -m scripts.evaluation.runtime_components \
  docs/evaluation/01A-180/climategpt-mcp-2026-10-30.json \
  docs/evaluation/01A-170/smoke-test-2026-10-31/smoke-20261031-mcp.json \
  docs/evaluation/01A-211/pilot-mcp-2026-10-29-vm-c317a30.json \
  docs/evaluation/01A-211/pilot-mcp-2026-10-28-local-run3-c317a30.json \
  --out docs/evaluation/01A-219/runtime-before.json

# on the Aurora VM, in a separate worktree (never in ~/team-aurora)
export NASA_POWER_STORE=/srv/team-aurora/data/nasa_power_sprint3
~/venv-full/bin/python -m pytest tests/unit tests/mcp -q
~/venv-full/bin/python -m scripts.evaluation.replay_nasa_tool_calls --out ~/219-out/replay-vm.json
~/venv-full/bin/python -m scripts.evaluation.nasa_index_benchmark --out ~/219-out/benchmark-vm.json
```

None of these commands sends a request to ClimateGPT.

## Redaction (10 December 2026)

For the final submission the `node` field (the name of the Mac that ran these files) was replaced with `team-mac`. The values the evidence reports are unchanged. SHA-256 before and after:

| File | Before | After |
|---|---|---|
| `benchmark-mac.json` | `2a0e7ac01cfcbdaa95460bfb60b56af0684f743ceb3b1a90d4d450f3fe07af87` | `8354cbbf84f71547c536815beebca53301f1bd8b26b1ec185db365523e90652d` |
| `replay-mac.json` | `d0284cb8e0d569179f2c5f2397e82882b5c238f46863f59e8329121b6a73117e` | `6f7ff26fcf851feb6f8680c20e5e4a22b042328a858d6b0d210c79c3aaedd412` |
