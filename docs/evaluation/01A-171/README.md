# 01A-171 — Evaluation Campaign 1 (baseline and MCP, three repeats)

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-171

Owner: John Matthew Kope. Verifier: Pranavi Potnuru (`ppotnuru`).

> **Status: PREPARATION ONLY. The campaign has not been run.** This task is
> blocked by 01A-170 (version freeze and entry conditions, Pooja Jitendra
> Shah). This folder holds the exact commands, the run-log template and this
> README skeleton so the campaign can start as soon as 01A-170 is done. No
> ClimateGPT requests were sent for this preparation. Every `<…>` value below
> is filled from 01A-170 or from the run itself, never estimated.

## Exit criteria

- [ ] Baseline and MCP evidence files exist for every planned run — *not run; blocked by 01A-170*
- [ ] Errors (HTTP 400/413, timeouts) are recorded against their question, not dropped — *not run*
- [ ] Run log records commit, store version, start/end times and request counts — *template ready in [RUN-LOG.md](RUN-LOG.md); filled during the run*
- [ ] Evidence committed under `docs/evaluation/` with a short README of counts per mode — *skeleton below; counts filled after the run*
- [ ] Pull request reviewed and merged
- [ ] Verifier: @ppotnuru

## Inputs frozen by 01A-170

| Input | Value | Source |
|---|---|---|
| `main` commit | `<sha>` | 01A-170 campaign README |
| NASA POWER store version | `<dataset_version from current.json>` | 01A-170 |
| GSA data version | `gsa-v2.2.68-2026-05-06` | 01A-137 plan, section 6 |
| Question set | `<bank CSV path or --set name>`, `<N>` questions, sha256 `<…>` | 01A-170 |
| Expected answers | recalculated on the frozen store; `compute_expected_answers.py` reports 0 failed | 01A-170 |
| Partner run window | `<start – end, timezone>`; request allowance `<n>` | 01A-170 |
| Model | `climategpt4-moe36-int4` (enforced by the runner) | runner |
| Tools offered (MCP mode) | all seven tools of `src/mcp/server.py` at the frozen commit | checked in the run log |

## Entry checks (on the VM, before the first request)

Run in a separate worktree of the frozen commit; never in `~/team-aurora`
(it auto-syncs to `main`).

```bash
git -C ~/team-aurora fetch origin
git -C ~/team-aurora worktree add ~/campaign1-wt <sha>
cd ~/campaign1-wt
source ~/venv-mcp/bin/activate          # MCP SDK; same venv as the 01A-153 pilot
git rev-parse HEAD                       # must equal <sha>
ls -l data/processed/nasa_power_sprint3  # deployment link to the frozen store
python -c "import json; print(json.load(open('data/processed/nasa_power_sprint3/current.json'))['dataset_version'])"
sha256sum <question bank CSV>            # must equal the 01A-170 checksum
python - <<'PY'                          # the seven tools the MCP mode will send
import asyncio
from src.mcp.server import server
tools = asyncio.run(server.list_tools())
print(len(tools)); [print(t.name) for t in tools]
PY
```

Do not start if any value differs from 01A-170, if CI on `<sha>` is not green,
or if another ClimateGPT run is in progress (the runner's lock also refuses).

## Commands

The key is read silently by a wrapper outside the repository (`read -rs`) and
exported only into the runner process, as in 01A-153. Runs are strictly
sequential: baseline first, then MCP. One request at a time, 2-second pause,
no retries. `--continue-on-client-error` records an HTTP 400/413 against its
question and continues; throttling, server errors and timeouts still stop the
run, which is then resumed with `--only` for the questions not yet completed
(into a new output file; the runner never overwrites one).

`QSET` is the frozen question selection from 01A-170: either
`--bank <path/to/frozen_bank.csv>` or `--set <name>` (optionally with
`--only <ids…>` for a sampled subset).

```bash
D=docs/evaluation/01A-171
DAY=<YYYY-MM-DD>   # run date (UTC)

# 1. Baseline: no tools, no MCP server
python -m scripts.integration.climategpt_mcp_nl $QSET --mode baseline \
    --repeats 3 --pause 2 --timeout 90 --max-requests <cap> \
    --continue-on-client-error \
    --out $D/campaign1-baseline-$DAY.json

# 2. MCP: all seven tools offered
python -m scripts.integration.climategpt_mcp_nl $QSET --mode mcp \
    --repeats 3 --pause 2 --timeout 90 --max-requests <cap> \
    --continue-on-client-error \
    --steps-out $D/campaign1-mcp-$DAY-steps.json \
    --out $D/campaign1-mcp-$DAY.json
```

Request caps: the 01A-153 pilot needed 1.07 requests per question run in
baseline and 2.17–2.23 in MCP mode (at most 4 rounds). For `N` questions × 3
repeats set `--max-requests` to about `ceil(3N × 1.2)` for baseline and
`ceil(3N × 4)` for MCP, within the partner's allowance. The runner's ceiling is
1000 requests per invocation; a larger campaign is split into `--only` batches,
one evidence file per batch, each listed in the run log.

Offline checks after each run (no requests sent):

```bash
python -m scripts.integration.climategpt_mcp_nl --regrade $D/campaign1-baseline-$DAY.json \
    --out $D/regrade-campaign1-baseline-$DAY.json
python -m scripts.integration.climategpt_mcp_nl --regrade $D/campaign1-mcp-$DAY.json \
    --out $D/regrade-campaign1-mcp-$DAY.json
grep -c "$CLIMATEGPT_TEAM_A_KEY" $D/*.json   # must print 0 for every file (run inside the wrapper)
sha256sum $D/*.json > $D/SHA256SUMS
```

## Evidence files

*Filled after the run.*

| Run | Evidence | Commit | Time (UTC) | Runs | Requests | Errors |
|---|---|---|---|---|---|---|
| Baseline | `<file>` | `<sha>` | `<start–end>` | `<done> / <3N>` | `<n>` | `<n × kind>` |
| MCP (7 tools) | `<file>` | `<sha>` | `<start–end>` | `<done> / <3N>` | `<n>` | `<n × kind>` |

## Counts per mode

*Filled after the run, from `summary` in each evidence file.*

| Mode | Questions | Runs | Answer pass | Tool pass | Overall pass | HTTP 400/413 | Timeouts | Needs human review |
|---|---|---|---|---|---|---|---|---|
| Baseline | | | | n/a | | | | |
| MCP | | | | | | | | |

## Errors recorded against their questions

*Filled after the run. One row per error; nothing is dropped.*

| Mode | Question | Repeat | Error | Request index | Action |
|---|---|---|---|---|---|

## Notes and limitations

*Filled after the run.*

- Evidence location follows the card (`docs/evaluation/`); the 01A-137 plan
  named `docs/evaluation/01A-137/`. If the files are too large for the
  repository, the summaries, regrades and `SHA256SUMS` are committed and the
  full files stay on the VM under `/srv/team-aurora/`.
