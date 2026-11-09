# 01A-216 follow-up: B024 10-versus-10 rerun

Status: run complete on 8 November 2026. Verdict: **no regression** (control 4 loops, compact 4 loops). The compaction part of the risk is closed. B024 still ends without an answer in about 4 of 10 runs in both versions; that is carried to the 01A-224 re-freeze and the round limits.

## Why

The agreed 01A-216 regression rule (see "Agreed regression rule for criterion 5"
in `../README.md`) treats B024 as an open risk: in the five-repeat comparison the
compact format ended without a final answer twice (one stop after an unknown tool,
one tool-round loop), and the pre-compaction control never did. The verifiers
added this condition: before Campaign 1, run B024 10 times on the pre-compaction
control and 10 times on the compact version. **If the compact side shows more
stops or loops than the control, that counts as a regression and the seasonal
compact format is changed.**

Applied to the stored five-repeat files, the same comparison gives control 0 and
compact 2 stops or loops (`tests/unit/test_compare_stop_loop.py`). The ten-repeat
run decides whether that difference holds.

## Exit criteria

- [x] Run script and offline comparison committed, with unit tests passing in CI
- [x] B024 run 10 times at the control commit `802b34e` and 10 times at the compact commit, on the Aurora VM, MCP mode, one request at a time, from clean worktrees, with zero endpoint errors; result and step files committed here
- [x] Stops and loops counted for both sides with `scripts/evaluation/compare_stop_loop.py`, and the comparison JSON committed
- [x] Disposition recorded under the agreed rule in `../README.md` and in the 01A-178 change log: no regression (compaction part of the risk closed), or regression (seasonal format change opened before Campaign 1)
- [ ] Result passed to the 01A-224 re-freeze before Campaign 1
- [ ] Pull request reviewed and merged

## Definitions

| Class | Meaning |
|---|---|
| stop | No final answer and no runner limit hit (for example `unknown_tool_selected`) |
| loop | No final answer and the runner stopped the run on a limit (`max_tool_rounds_exceeded` or a `stop_reason`) |
| pass / fail | A final answer was given and graded |
| invalid | Missing runs, a worktree not recorded as clean, or any endpoint error; rerun instead of deciding |

Wrong answers are not stops or loops. They are judged under the main rule, not
under the 10-versus-10 condition.

## Settings

Same as the earlier five-repeat comparison, so the results are comparable: MCP
mode, `--only B024`, pause 2 s, timeout 90 s, `--continue-on-client-error`,
no 01A-217 turn limits and no token gate. Control commit `802b34e` (parent of the
first compaction commit). Compact commit: `049d478` (main at the time of the run,
which includes 01A-216, 01A-217, 01A-219 and 01A-220). No 01A-224 freeze commit
existed yet, so main was used, as the task allowed.

## How to run (Aurora VM)

```bash
cd ~/b024-wt   # a checkout of this branch (or main once merged); the script and comparison run from here
COMPACT_COMMIT=<sha> scripts/evaluation/run_b024_10v10.sh
```

The script refuses to start without a commit, a clean worktree, the bank checksum
or the Team A key, and holds a lock so two runs cannot overlap. Outputs go to
`~/01A-216-b024-10v10/`. Copy `b024-control-10x.json`, `b024-compact-10x.json`,
their `-steps.json` files and `b024-10v10-comparison.json` into this folder.

Offline check of the comparison only:

```bash
python -m scripts.evaluation.compare_stop_loop \
  docs/evaluation/01A-216/b024-5x-control/precomp-5x.json \
  docs/evaluation/01A-216/b024-5x-control/compact-5x.json --repeats 5
```

## Results

Run on the Aurora VM on 8 November 2026, 04:01 to 04:09 UTC, with
`COMPACT_COMMIT=049d478e165cfd5ac443d49fcd5bea195d0ab4da scripts/evaluation/run_b024_10v10.sh`
from this branch at `7b76084`. Both worktrees were recorded clean, the bank
checksum matched, and each side sent 37 requests with zero request errors,
zero retried timeouts and 10 of 10 runs recorded.

| Side | Commit | Runs | Pass | Fail | Stop | Loop | Stops + loops | Endpoint errors |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Control | `802b34e` | 10 | 6 | 0 | 0 | 4 | 4 | 0 |
| Compact | `049d478` | 10 | 6 | 0 | 0 | 4 | 4 | 0 |

Per run (P pass, L loop: no final answer, `max_tool_rounds_exceeded`):

| Repeat | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Control | P | P | L | L | P | P | P | L | P | L |
| Compact | L | P | P | L | P | P | P | P | L | L |

`compare_stop_loop.py` verdict: `no_regression` (exit code 0), no problems.

### Disposition

Under the agreed rule, the compact side does not show more stops or loops than
the control (4 versus 4), so this is **not a regression**. The compaction part
of the B024 risk is closed and the seasonal compact format is kept.

The B024 risk itself is not closed. B024 still ends without an answer (tool-round
loop, `max_tool_rounds_exceeded`) in about 4 of 10 runs in **both** versions.
That is carried to the 01A-224 re-freeze as a Campaign 1 risk and to the 01A-217
round limits.

### What 10 runs each can detect

Ten runs per side is a small sample, so 4 versus 4 shows that the compact format
does not loop *clearly* more often; it cannot rule out a small difference.

- The 95% interval for each side's loop rate (Wilson, 4 of 10) is about 17% to 69%.
  The 95% interval for the difference between the two sides (Newcombe) is about
  -37 to +37 percentage points.
- With the control at 4 of 10, a one-sided Fisher exact test at the 5% level would
  only call the compact side worse at 9 or more loops in 10 (8 of 10 gives p = 0.085).
- If the true control loop rate is 40%, the chance of detecting a worse compact
  format is about 13% at a true rate of 60%, 42% at 80%, and 66% at 90%; it only
  reaches about 95% when the compact format loops every time.

The agreed rule is stricter than a significance test: any excess (for example 5
versus 4) would have counted as a regression. The tie therefore passes the rule,
but differences of 10 to 20 points in either direction remain possible. Campaign 1
gives more B024-type evidence; if the seasonal questions loop more on the compact
format there, this should be reopened.

The five-repeat gap (control 0, compact 2) did not hold up. The control loops on
B024 at the same rate as the compact format (4 of 10), so the loops come from
the model's tool-round behaviour on this question, not from compaction. This is
passed to 01A-224 as a note for Campaign 1: B024 loops about 40% of the time in
both versions, which bears on the 01A-217 round limits rather than on 01A-216.

### Files

- `b024-control-10x.json`, `b024-control-10x-steps.json`
- `b024-compact-10x.json`, `b024-compact-10x-steps.json`
- `b024-10v10-comparison.json`
