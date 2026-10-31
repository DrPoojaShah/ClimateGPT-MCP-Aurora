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
| Commit (`git rev-parse HEAD`) | `<…>` — must be `7d2da23c1cd3d7d7a3162a6ec764d52eb202d346` (01A-170): yes / no |
| Clean tree (`git status --porcelain` empty) | yes / no |
| NASA POWER store | path `<…>`, `dataset_version` `<…>` — must be `nasa-power-daily-20261027-r20261030T061501236256Z`: yes / no |
| Daily update and Sunday refresh still paused | yes / no (`crontab -l` checked at `<time>`) |
| GSA release | `gsa-v2.2.68-2026-05-06` |
| Question bank | `docs/testing/01A-151-question-generation/question_bank.csv`, 277 questions, sha256 `<…>` — must be `0bf19f1f…818f01e53`: yes / no |
| Tools offered (MCP) | `<7>`: `<names from tool_names_sent>` |
| Partner window | full bank allowed, sequential (Erasmus.ai, 28 October 2026); sessions `<dates>` |
| Grader version | `<GRADER_VERSION from evidence>` |

## Runs

Batch plan from 01A-170. Runs done and requests sent come from `summary` and
`requests_sent` in each evidence file. Add a row for every resumed batch.

| # | Mode | Batch (`--only`) | N | Evidence file | Start (UTC) | End (UTC) | Runs done / planned | Requests sent | `--max-requests` | Stopped early? why |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | baseline | B001–B139 | 139 | `RUN-baseline-B001-B139.json` | | | / 417 | | 501 | |
| 2 | baseline | B140–B277 | 138 | `RUN-baseline-B140-B277.json` | | | / 414 | | 497 | |
| 3 | mcp | B001–B069 | 69 | `RUN-mcp-B001-B069.json` | | | / 207 | | 828 | |
| 4 | mcp | B070–B139 | 70 | `RUN-mcp-B070-B139.json` | | | / 210 | | 840 | |
| 5 | mcp | B140–B208 | 69 | `RUN-mcp-B140-B208.json` | | | / 207 | | 828 | |
| 6 | mcp | B209–B277 | 69 | `RUN-mcp-B209-B277.json` | | | / 207 | | 828 | |

## Errors

Each HTTP 400/413, timeout, throttling or server error, against its question.

| Run # | Question | Repeat | Kind (HTTP code / timeout) | Time (UTC) | Continued or stopped | Resume run # |
|---|---|---|---|---|---|---|

## Totals

| Mode | Requests | Runs done / planned | Errors | Wall time |
|---|---|---|---|---|
| Baseline (batches 1–2) | | / 831 | | |
| MCP (batches 3–6) | | / 831 | | |
| **Total** | | / 1,662 | | |

## Post-run checks

- [ ] Key searched for in every evidence file: 0 matches
- [ ] Offline regrade written for each evidence file
- [ ] `SHA256SUMS` written
- [ ] Store `dataset_version` re-read after the last batch: unchanged
- [ ] `tool_names_sent` lists the same 7 tools in every MCP batch
- [ ] README tables filled from the evidence `summary`
