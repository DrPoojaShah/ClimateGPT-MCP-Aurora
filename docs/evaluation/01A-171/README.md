# 01A-171 — Evaluation Campaign 1 (baseline and MCP, three repeats)

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-171

Owner: John Matthew Kope. Verifier: Pranavi Potnuru (`ppotnuru`).

> **Status: RUN COMPLETE (2026-11-11 20:17:35 – 2026-11-12 00:43:42 UTC).**
> Campaign 1 ran on the **01A-224 re-freeze**, not the 01A-170 inputs below:
> commit `bc10701d0eb7cc7ff4a7ca93a542e3fb91cc4e39`, question bank SHA-256
> `c0df51151c5b8b50a3f87e1eadb8c8ae4e82cc49cad0a3022774b36ad1e98b59`, `--no-pause`,
> `--steps-out` in both modes, token gate disabled, from worktree `~/c1-wt` in VM
> tmux session `c1` with `~/venv-full`. The commands and caps are those of
> `docs/evaluation/01A-224/README.md`. The 01A-170 sections below are kept as the
> preparation record. Results are in [Evidence files](#evidence-files) and
> [RUN-LOG.md](RUN-LOG.md).

## Exit criteria

Copied from the live YouTrack card 01A-171 on 2026-11-12; the card is the authority. The preparation-stage checklist ("not run", "template ready", "skeleton below") is superseded by this one.

- [x] Campaign started only after 01A-170 is Done, from the frozen clean commit (tracked_files_clean: true), the frozen store version, and after the question-bank checksum was checked
- [x] The set-up does not change during the campaign; any change after the re-freeze is listed in the ‘Changes after the freeze’ table
- [x] Tokens per request and time per run compared with the before sample on the same 102 question IDs
- [x] All 277 questions × 2 modes × 3 repeats = 1,662 runs sent sequentially (one request at a time); the batches used and any split into sessions are recorded in the evidence
- [x] Baseline AND MCP evidence files and step records (--steps-out in both modes) exist for every planned run
- [x] Every HTTP error (400/413), timeout or request over the 65,536-token limit is recorded against its question, not dropped; the total number of errors is reported (target: zero)
- [x] Run log records commit, store version, run configuration, start and end time of each session, and request and token counts
- [x] Token and time data kept for every request (prompt tokens, completion tokens, request size, time), with a summary per mode: median and 95th percentile prompt tokens, requests per run, time per run, and tool calls per question
- [x] Time per run recorded for every batch (model, pause and tool-execution time, by mode); the first batch’s time is posted to the team the same day, and the time estimate is corrected in the freeze README, the decks and the partner email
- [x] The Campaign 1 set-up is unchanged from the freeze: no change from the 3 November optimisation brief is applied during the campaign
- [x] The Campaign 1 preparation pull request (#105) is updated to the frozen plan: the batches, --steps-out in both modes, and the corrected time estimate
- [x] No key, token or original tool-call ID in any output file
- [x] Evidence committed under docs/evaluation/ with a short README of counts per mode, sessions, errors and the token and time summary
- [x] Any change to commands or settings after the freeze (including adding --steps-out to the baseline commands) is listed in the "Changes after the freeze" table in docs/evaluation/01A-170/README.md
- [ ] Pull request reviewed and merged
- [ ] Verifier: @ppotnuru, @pshah33

> **Superseded.** The sections from here to [Evidence files](#evidence-files) are the 01A-170 preparation record (commit `7d2da23`, bank `0bf19f1f…`, `--pause 2`). Campaign 1 ran on the 01A-224 re-freeze instead: commit `bc10701d0eb7cc7ff4a7ca93a542e3fb91cc4e39`, bank SHA-256 `c0df51151c5b…`, `--no-pause`, `--steps-out` in both modes, with the commands in [`docs/evaluation/01A-224/README.md`](../01A-224/README.md). Do not run the commands below.

## Inputs frozen by 01A-170

Copied from [`docs/evaluation/01A-170/README.md`](../01A-170/README.md); that
file is the authority if anything differs.

| Input | Value |
|---|---|
| Campaign commit | `7d2da23c1cd3d7d7a3162a6ec764d52eb202d346` (merge of pull request 110). Its code is identical to `5fb8560`, where the smoke test ran |
| NASA POWER store version | `nasa-power-daily-20261027-r20261030T061501236256Z` (SHA-256 `f572b88ec9868d9755f427f9ff18488f9321d3c7af3e133e87f8bdaa105ad13d`); daily update and Sunday refresh paused since 30 October 2026 |
| GSA release | `gsa-v2.2.68-2026-05-06` |
| Question set | `docs/testing/01A-151-question-generation/question_bank.csv`, read with `--bank`: 277 questions, `B001`–`B277`; SHA-256 `0bf19f1f8a1b0a172d0fd8040b71586bb1d055828eea8305e60baef818f01e53` |
| Questions without `answer_spec` | 14 (run and recorded; reviewed by people) |
| Model / endpoint | `climategpt4-moe36-int4`, models.climategpt.app `/v1/chat/completions` (enforced by the runner) |
| Tools offered (MCP mode) | all 7 MCP tools |
| Modes, repeats | baseline and MCP, 3 repeats per question and mode |
| Request order | sequential, one at a time, `--pause 2`, `--timeout 90` |
| Safety net | `--continue-on-client-error`; every error recorded against its question |
| Key | Team A key from `/etc/team-aurora/.env`; never on the command line, printed or stored |
| Partner window | full bank allowed, requests sequential (Erasmus.ai, 28 October 2026); start Monday 2 November 2026 |

## Entry checks (on the VM, before the first request)

Run in a separate worktree of the campaign commit; never in `~/team-aurora`
(it auto-syncs to `main`).

```bash
git -C ~/team-aurora fetch origin
git -C ~/team-aurora worktree add ~/campaign1-wt 7d2da23c1cd3d7d7a3162a6ec764d52eb202d346
cd ~/campaign1-wt
source ~/venv-mcp/bin/activate          # MCP SDK; same venv as the 01A-153 pilot
git rev-parse HEAD                       # must print 7d2da23c1cd3d7d7a3162a6ec764d52eb202d346
git status --porcelain                   # must print nothing
ls -l data/processed/nasa_power_sprint3  # deployment link to the frozen store
python -c "import json; print(json.load(open('data/processed/nasa_power_sprint3/current.json'))['dataset_version'])"
                                         # must print nasa-power-daily-20261027-r20261030T061501236256Z
sha256sum docs/testing/01A-151-question-generation/question_bank.csv
                                         # must print 0bf19f1f8a1b0a172d0fd8040b71586bb1d055828eea8305e60baef818f01e53
grep -c "@server.tool" src/mcp/server.py # must print 7 (the tools the MCP mode sends)
crontab -l | grep -i nasa                # the update lines must still be commented out (paused)
```

After each MCP batch, `config.tool_names_sent` in the evidence must list the
same seven names; the run log records them.

Do not start if any value differs from 01A-170, or if another ClimateGPT run
is in progress (the runner's lock also refuses).

## Batch plan (01A-170)

The runner stops at 1,000 requests per invocation, so each mode runs in
batches by bank id. 277 questions × 2 modes × 3 repeats = 1,662 runs, about
16–17 hours; batches may be spread over sessions of about 8 hours. Request
caps: `ceil(3N × 1.2)` for baseline and `3N × 4` for MCP (N = questions in the
batch).

| # | Mode | Batch | N | Runs (3N) | `--max-requests` |
|---|---|---|---|---|---|
| 1 | baseline | B001–B139 | 139 | 417 | 501 |
| 2 | baseline | B140–B277 | 138 | 414 | 497 |
| 3 | mcp | B001–B069 | 69 | 207 | 828 |
| 4 | mcp | B070–B139 | 70 | 210 | 840 |
| 5 | mcp | B140–B208 | 69 | 207 | 828 |
| 6 | mcp | B209–B277 | 69 | 207 | 828 |
| | **Total** | | | **1,662** | **4,322** (ceiling, not an estimate) |

## Commands

> **Superseded by the 01A-224 re-freeze** (commit `bc10701`, bank `c0df5115…`). Kept as the preparation record only.

From the repository root of `~/campaign1-wt`. The key is loaded from
`/etc/team-aurora/.env` into the environment of the runner process only (as
in 01A-170); it never appears on the command line. Batches run strictly in
the order above: both baseline batches, then the four MCP batches. Output
files are never overwritten (the runner refuses an existing path).

```bash
BANK=docs/testing/01A-151-question-generation/question_bank.csv
D=docs/evaluation/01A-171
ids() { printf 'B%03d ' $(seq "$1" "$2"); }

# 1. Baseline B001-B139 (N = 139, cap 501)
python3 -m scripts.integration.climategpt_mcp_nl --mode baseline --bank "$BANK" \
  --only $(ids 1 139) \
  --repeats 3 --pause 2 --timeout 90 --max-requests 501 \
  --continue-on-client-error --out $D/RUN-baseline-B001-B139.json

# 2. Baseline B140-B277 (N = 138, cap 497)
python3 -m scripts.integration.climategpt_mcp_nl --mode baseline --bank "$BANK" \
  --only $(ids 140 277) \
  --repeats 3 --pause 2 --timeout 90 --max-requests 497 \
  --continue-on-client-error --out $D/RUN-baseline-B140-B277.json

# 3. MCP B001-B069 (N = 69, cap 828)
python3 -m scripts.integration.climategpt_mcp_nl --mode mcp --bank "$BANK" \
  --only $(ids 1 69) \
  --repeats 3 --pause 2 --timeout 90 --max-requests 828 \
  --continue-on-client-error --out $D/RUN-mcp-B001-B069.json \
  --steps-out $D/RUN-mcp-B001-B069-steps.json

# 4. MCP B070-B139 (N = 70, cap 840)
python3 -m scripts.integration.climategpt_mcp_nl --mode mcp --bank "$BANK" \
  --only $(ids 70 139) \
  --repeats 3 --pause 2 --timeout 90 --max-requests 840 \
  --continue-on-client-error --out $D/RUN-mcp-B070-B139.json \
  --steps-out $D/RUN-mcp-B070-B139-steps.json

# 5. MCP B140-B208 (N = 69, cap 828)
python3 -m scripts.integration.climategpt_mcp_nl --mode mcp --bank "$BANK" \
  --only $(ids 140 208) \
  --repeats 3 --pause 2 --timeout 90 --max-requests 828 \
  --continue-on-client-error --out $D/RUN-mcp-B140-B208.json \
  --steps-out $D/RUN-mcp-B140-B208-steps.json

# 6. MCP B209-B277 (N = 69, cap 828)
python3 -m scripts.integration.climategpt_mcp_nl --mode mcp --bank "$BANK" \
  --only $(ids 209 277) \
  --repeats 3 --pause 2 --timeout 90 --max-requests 828 \
  --continue-on-client-error --out $D/RUN-mcp-B209-B277.json \
  --steps-out $D/RUN-mcp-B209-B277-steps.json
```

`--continue-on-client-error` records an HTTP 400/413 against its question and
continues; throttling, server errors and timeouts still stop the batch. A
stopped batch is resumed with `--only` for the questions not yet completed,
into a new file named `RUN-<mode>-<first>-<last>-resume<k>.json`, and listed in
the run log.

Offline checks after each batch (no requests sent):

```bash
for f in $D/RUN-*.json; do
  case $f in *-steps.json) continue;; esac
  python3 -m scripts.integration.climategpt_mcp_nl --regrade "$f" \
    --out $D/regrade-$(basename "$f")
done
grep -c "$CLIMATEGPT_TEAM_A_KEY" $D/*.json   # must print 0 for every file (run with the key loaded)
sha256sum $D/*.json > $D/SHA256SUMS
```

## Evidence files

All files are in this folder. Commit `bc10701` for every batch. `regrade-<file>` is the offline regrade of each
evidence file with the frozen grader; `SHA256SUMS` covers every file; `campaign1.log` is the launcher log.

| # | Mode | Batch | Evidence (+ `-steps.json`) | Time (UTC) | Runs | Requests | Endpoint errors |
|---|---|---|---|---|---|---|---|
| 1 | baseline | B001–B139 | `RUN-baseline-B001-B139.json` | 20:17:35–21:05:42 | 417 / 417 | 423 | 0 |
| 2 | baseline | B140–B277 | `RUN-baseline-B140-B277.json` | 21:05:42–22:03:29 | 414 / 414 | 453 | 0 |
| 3 | mcp | B001–B069 (stopped) | `RUN-mcp-B001-B069.json` | 22:03:29–22:06:53 | 21 + 1 error row | 49 | 1 |
| 3a | mcp | B022–B069 (resume 1) | `RUN-mcp-B001-B069-resume1.json` | 22:55:23–23:13:44 | 144 / 144 | 314 | 0 |
| 3b | mcp | B001–B021, `--repeats 2` (resume 2) | `RUN-mcp-B001-B069-resume2.json` | 23:13:45–23:19:45 | 42 / 42 | 89 | 0 |
| 4 | mcp | B070–B139 | `RUN-mcp-B070-B139.json` | 23:19:45–23:46:13 | 210 / 210 | 429 | 0 |
| 5 | mcp | B140–B208 | `RUN-mcp-B140-B208.json` | 23:46:13–00:09:58 | 207 / 207 | 362 | 0 |
| 6 | mcp | B209–B277 | `RUN-mcp-B209-B277.json` | 00:09:58–00:43:42 | 207 / 207 | 534 | 0 |

Batch 3 coverage: the runner runs repeat 1 of every question before repeat 2. The stopped file holds repeat 1 of
B001–B021 and the error row for B022 repeat 1. Resume 1 holds B022–B069 × 3. Resume 2 holds repeats 2–3 of
B001–B021 (labelled 1–2 in the file; the runner cannot select a single repeat). Every one of the 207 planned runs
is recorded exactly once, plus the error row.

**Grading and analysis must remap resume 2:** in `RUN-mcp-B001-B069-resume2.json` (and its steps file), repeat `1` is repeat 2 and repeat `2` is repeat 3 of B001–B021. `scripts/evaluation/campaign1_token_time_summary.py` already does this: it never treats resume 2 rows as repeat 1.

Tool schemas sent (MCP): 7 tools in every steps file, SHA-256 `029072d476adaf43…`, equal to the 01A-224 recorded
hash. Key search over every file: 0 matches. Store `dataset_version` and HEAD unchanged after the last batch.

## Counts per mode

From `summary` in each evidence file, summed over the batches (runner grader `01A-216.2`).

| Mode | Questions | Runs | Answer pass | Tool pass | Overall pass | Endpoint errors | Flagged for human review | Requests | Wall time |
|---|---|---|---|---|---|---|---|---|---|
| Baseline | 277 | 831 / 831 | 215 | n/a | 215 | 0 | 363 | 876 | 1 h 46 min |
| MCP | 277 | 831 / 831 (+1 error row) | 726 | 806 | 720 | 1 | 306 | 1,777 | 1 h 52 min running (2 h 40 min incl. the 48 min stop) |

Pass counts are the automatic grade only; grading (01A-172) and the token and time profile (01A-225) are separate.

## Token and time summary

Full tables: [token-time-summary.md](token-time-summary.md) (data: `token-time-summary.json`), generated offline by
`python3 scripts/evaluation/campaign1_token_time_summary.py`. Error rows are excluded and listed separately.

| Measure | Baseline median / p95 | MCP median / p95 |
|---|---|---|
| Prompt tokens per request | 58.5 / 95 | 5,599 / 9,470 (max 25,061) |
| Requests per run | 1 / 1.5 | 2 / 4 |
| Time per run, wall (s) | 6.5 / 16.2 | 6.5 / 18.3 |
| Tool calls per question (mean of 3 repeats) | 0 / 0 | 1 / 5.3 |

- No request exceeded the 65,536-token context limit. 4.2 % of MCP requests were over 10,000 prompt tokens; every
  MCP request was over 5,000, since the seven tool schemas alone are about 4,800 tokens.
- Time per run splits into model time and tool and overhead time (MCP mean about 0.1 s per run); pause time is 0
  (`--no-pause`). Per-batch values are in the summary file.
- Compared with the before sample (01A-223 on `7d2da23`, same 102 question ids, repeat 1): MCP first-request prompt
  tokens are unchanged (median 5,067); MCP prompt tokens over all requests fall at the 95th percentile from 20,743 to
  10,424 (compact tool results); MCP model time per run falls from a median 7.9 s to 7.0 s. Baseline is unchanged.
- Whole campaign: 4 h 26 min wall time including a 48 min stop, against the 3-hour projection in the re-freeze card.

## Errors recorded against their questions

| Mode | Batch | Question | Repeat | Error | Request index | Action |
|---|---|---|---|---|---|---|
| mcp | B001–B069 | B022 | 1 | `connection_error` (no HTTP status) | 49 | runner aborted at 22:06:53 UTC; resumed with `--only` into resume 1 (B022–B069) and resume 2 (B001–B021, repeats 2–3) |

## Notes and limitations

*Filled after the run.*

- Evidence location follows the card (`docs/evaluation/`); the 01A-137 plan
  named `docs/evaluation/01A-137/`. If the files are too large for the
  repository, the summaries, regrades and `SHA256SUMS` are committed and the
  full files stay on the VM under `/srv/team-aurora/`.
- File names follow the 01A-170 examples (`RUN-<mode>-<batch>.json`), written
  into this folder.
