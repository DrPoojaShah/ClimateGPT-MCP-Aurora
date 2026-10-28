# 01A-171 Campaign 1 — run log

> **Template — not yet run (preparation).** One copy is filled during the
> campaign. Times in UTC (ISO 8601). Request counts come from `requests_sent`
> in each evidence file, cross-checked against the runner's final line.

## Campaign

| Field | Value |
|---|---|
| Operator | John Matthew Kope (`jkope`) |
| Host | `aurora` (`uname -srm`: `<…>`), Python `<…>`, MCP SDK `<…>`, venv `~/venv-mcp` |
| Worktree | `~/campaign1-wt` |
| Commit (`git rev-parse HEAD`) | `<sha>` — matches 01A-170: yes / no |
| CI on commit (`team-aurora/local-ci`) | `<success / link>` |
| NASA POWER store | path `<…>`, `dataset_version` `<…>` — matches 01A-170: yes / no |
| Daily store update paused for the window | yes (how: `<…>`) / using a copy |
| GSA data version | `gsa-v2.2.68-2026-05-06` |
| Question set | `<--bank path / --set name>`, `<N>` questions, sha256 `<…>` |
| Tools offered (MCP) | `<7>`: `<names from tool_names_sent>` |
| Partner window | `<start – end>`; allowance `<n>` requests |
| Grader version | `<GRADER_VERSION from evidence>` |

## Runs

| # | Mode | Batch (`--only`) | Command (as run) | Evidence file | Start (UTC) | End (UTC) | Runs done / planned | Requests sent | Max-requests | Stopped early? why |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | baseline | all | | | | | / | | | |
| 2 | mcp | all | | | | | / | | | |

## Errors

Each HTTP 400/413, timeout, throttling or server error, against its question.

| Run # | Question | Repeat | Kind (HTTP code / timeout) | Time (UTC) | Continued or stopped | Resume run # |
|---|---|---|---|---|---|---|

## Totals

| Mode | Requests | Runs | Errors | Wall time |
|---|---|---|---|---|
| Baseline | | | | |
| MCP | | | | |
| **Total** | | | | |

## Post-run checks

- [ ] Key searched for in every evidence file: 0 matches
- [ ] Offline regrade written for each evidence file
- [ ] `SHA256SUMS` written
- [ ] Store `dataset_version` re-read after the run: unchanged
- [ ] README tables filled from the evidence `summary`
