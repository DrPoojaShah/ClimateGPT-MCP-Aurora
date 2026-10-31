# 01A-171 — Evaluation Campaign 1 (baseline and MCP, three repeats)

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-171

Owner: John Matthew Kope. Verifier: Pranavi Potnuru (`ppotnuru`).

> **Status: PREPARATION ONLY. The campaign has not been run.** The 01A-170
> freeze is merged (pull request 110). This folder holds the exact commands
> for the 01A-170 batch plan, the run-log template and this README skeleton.
> No ClimateGPT requests were sent for this preparation. Every `<…>` value
> below is filled from the run itself, never estimated.

## Exit criteria

- [ ] Baseline and MCP evidence files exist for every planned run — *not run; 6 batch files planned (below)*
- [ ] Errors (HTTP 400/413, timeouts) are recorded against their question, not dropped — *not run*
- [ ] Run log records commit, store version, start/end times and request counts — *template ready in [RUN-LOG.md](RUN-LOG.md); filled during the run*
- [ ] Evidence committed under `docs/evaluation/` with a short README of counts per mode — *skeleton below; counts filled after the run*
- [ ] Pull request reviewed and merged
- [ ] Verifier: @ppotnuru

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

*Filled after the run.*

| # | Mode | Batch | Evidence | Commit | Time (UTC) | Runs | Requests | Errors |
|---|---|---|---|---|---|---|---|---|
| 1 | baseline | B001–B139 | `RUN-baseline-B001-B139.json` | `7d2da23` | | / 417 | | |
| 2 | baseline | B140–B277 | `RUN-baseline-B140-B277.json` | `7d2da23` | | / 414 | | |
| 3 | mcp | B001–B069 | `RUN-mcp-B001-B069.json` | `7d2da23` | | / 207 | | |
| 4 | mcp | B070–B139 | `RUN-mcp-B070-B139.json` | `7d2da23` | | / 210 | | |
| 5 | mcp | B140–B208 | `RUN-mcp-B140-B208.json` | `7d2da23` | | / 207 | | |
| 6 | mcp | B209–B277 | `RUN-mcp-B209-B277.json` | `7d2da23` | | / 207 | | |

## Counts per mode

*Filled after the run, from `summary` in each evidence file, summed over the batches.*

| Mode | Questions | Runs | Answer pass | Tool pass | Overall pass | HTTP 400/413 | Timeouts | Needs human review |
|---|---|---|---|---|---|---|---|---|
| Baseline | 277 | / 831 | | n/a | | | | |
| MCP | 277 | / 831 | | | | | | |

## Errors recorded against their questions

*Filled after the run. One row per error; nothing is dropped.*

| Mode | Batch | Question | Repeat | Error | Request index | Action |
|---|---|---|---|---|---|---|

## Notes and limitations

*Filled after the run.*

- Evidence location follows the card (`docs/evaluation/`); the 01A-137 plan
  named `docs/evaluation/01A-137/`. If the files are too large for the
  repository, the summaries, regrades and `SHA256SUMS` are committed and the
  full files stay on the VM under `/srv/team-aurora/`.
- File names follow the 01A-170 examples (`RUN-<mode>-<batch>.json`), written
  into this folder.
