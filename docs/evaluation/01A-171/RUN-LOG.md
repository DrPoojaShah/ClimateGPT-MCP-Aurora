# 01A-171 Campaign 1 — run log

> **Complete (2026-11-11 20:17:35 – 2026-11-12 00:43:42 UTC).** Filled during the
> campaign. Times in UTC (ISO 8601). Request counts come from `requests_sent`
> in each evidence file, cross-checked against the runner's final line.

## Campaign

| Field | Value |
|---|---|
| Operator | John Matthew Kope (`jkope`) |
| Host | `aurora` (`uname -srm`: `<…>`), Python `<…>`, MCP SDK `<…>`, venv `~/venv-mcp` |
| Worktree | `~/c1-wt` (tmux session `c1`, venv `~/venv-full`; outputs in `c1-run/`, log `c1-run/campaign1.log`) |
| Commit (`git rev-parse HEAD`) | `bc10701d0eb7cc7ff4a7ca93a542e3fb91cc4e39` — the 01A-224 re-freeze commit: yes (checked 20:17:35 and 22:55:23) |
| Clean tree (`git status --porcelain` empty) | yes (0 tracked changes at both checks) |
| NASA POWER store | path `<…>`, `dataset_version` `<…>` — must be `nasa-power-daily-20261027-r20261030T061501236256Z`: yes / no |
| Daily update and Sunday refresh still paused | yes / no (`crontab -l` checked at `<time>`) |
| GSA release | `gsa-v2.2.68-2026-05-06` |
| Question bank | `docs/testing/01A-151-question-generation/question_bank.csv`, 277 questions, sha256 `<…>` sha256 `c0df51151c5b8b50a3f87e1eadb8c8ae4e82cc49cad0a3022774b36ad1e98b59` — must start `c0df5115` (01A-224): yes |
| Tools offered (MCP) | `<7>`: `<names from tool_names_sent>` |
| Partner window | full bank allowed, sequential (Erasmus.ai, 28 October 2026); sessions `<dates>` |
| Grader version | `<GRADER_VERSION from evidence>` |

## Runs

Batch plan from 01A-170. Runs done and requests sent come from `summary` and
`requests_sent` in each evidence file. Add a row for every resumed batch.

| # | Mode | Batch (`--only`) | N | Evidence file | Start (UTC) | End (UTC) | Runs done / planned | Requests sent | `--max-requests` | Stopped early? why |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | baseline | B001–B139 | 139 | `RUN-baseline-B001-B139.json` | 2026-11-11T20:17:35Z | 2026-11-11T21:05:42Z | 417 / 417 | 423 | 501 | no (0 errors) |
| 2 | baseline | B140–B277 | 138 | `RUN-baseline-B140-B277.json` | 2026-11-11T21:05:42Z | 2026-11-11T22:03:29Z | 414 / 414 | 453 | 497 | no (0 errors) |
| 3 | mcp | B001–B069 | 69 | `RUN-mcp-B001-B069.json` | 2026-11-11T22:03:29Z | 2026-11-11T22:06:53Z | 22 / 207 | 49 | 828 | yes: `connection_error` at B022 repeat 1; file kept as is |
| 3a | mcp | B022–B069 (resume 1) | 48 | `RUN-mcp-B001-B069-resume1.json` | 2026-11-11T22:55:23Z | 2026-11-11T23:13:44Z | 144 / 144 | 314 | 576 | no (0 errors) |
| 3b | mcp | B001–B021, `--repeats 2` (resume 2) | 21 | `RUN-mcp-B001-B069-resume2.json` | 2026-11-11T23:13:45Z | 2026-11-11T23:19:45Z | 42 / 42 | 89 | 168 | no (0 errors) |
| 4 | mcp | B070–B139 | 70 | `RUN-mcp-B070-B139.json` | 2026-11-11T23:19:45Z | 2026-11-11T23:46:13Z | 210 / 210 | 429 | 840 | no (0 errors) |
| 5 | mcp | B140–B208 | 69 | `RUN-mcp-B140-B208.json` | 2026-11-11T23:46:13Z | 2026-11-12T00:09:58Z | 207 / 207 | 362 | 828 | no (0 errors) |
| 6 | mcp | B209–B277 | 69 | `RUN-mcp-B209-B277.json` | 2026-11-12T00:09:58Z | 2026-11-12T00:43:42Z | 207 / 207 | 534 | 828 | no (0 errors) |

Resume note: the runner runs repeat 1 of every question before repeat 2, so the stopped file holds repeat 1 of B001–B021 plus the B022 error row. Resume 1 runs B022–B069 × 3. Resume 2 runs B001–B021 with `--repeats 2`; its repeats are labelled 1–2 but are repeats 2–3 of those questions. The runner has no option to select a single repeat.

## Errors

Each HTTP 400/413, timeout, throttling or server error, against its question.

| Run # | Question | Repeat | Kind (HTTP code / timeout) | Time (UTC) | Continued or stopped | Resume run # |
|---|---|---|---|---|---|---|
| 3 | B022 | 1 | connection error (no HTTP status) | 2026-11-11T22:06:53Z | stopped (runner aborted) | 3a |

## Totals

| Mode | Requests | Runs done / planned | Errors | Wall time |
|---|---|---|---|---|
| Baseline (batches 1–2) | 876 | 831 / 831 | 0 | 1 h 46 min |
| MCP (batches 3–6) | 1,777 | 831 / 831 (+1 error row, B022 r1, in the stopped file) | 1 (`connection_error`) | 2 h 40 min incl. 48 min stop |
| **Total** | 2,653 | 1,662 / 1,662 | 1 | 4 h 26 min |

## Token counts per batch

Summed from `usage` of every request in each evidence file (server-counted). Per-request distributions: [token-time-summary.md](token-time-summary.md).

| Evidence file | Prompt tokens | Completion tokens |
|---|---|---|
| `RUN-baseline-B001-B139.json` | 24,736 | 351,135 |
| `RUN-baseline-B140-B277.json` | 35,794 | 427,489 |
| `RUN-mcp-B001-B069.json` | 318,531 | 18,433 |
| `RUN-mcp-B001-B069-resume1.json` | 1,965,333 | 114,968 |
| `RUN-mcp-B001-B069-resume2.json` | 552,202 | 37,556 |
| `RUN-mcp-B070-B139.json` | 2,663,518 | 166,797 |
| `RUN-mcp-B140-B208.json` | 2,111,482 | 156,761 |
| `RUN-mcp-B209-B277.json` | 3,483,735 | 208,445 |
| **Baseline total** | 60,530 | 778,624 |
| **MCP total** | 11,094,801 | 702,960 |

## Sessions

One session: 2026-11-11T20:17:35Z – 2026-11-12T00:43:42Z (tmux `c1`), with a stop from 22:06:53Z to 22:55:23Z (connection error, resumed in the same session, window `resume1`).

## Run configuration

As frozen in `docs/evaluation/01A-224/README.md`: `--repeats 3 --no-pause --timeout 90 --continue-on-client-error`, `--steps-out` in both modes, `--max-requests` per batch as in the table above, retry cooldown 120 s, `MAX_ROUNDS = 4`, token gate disabled (no tokenizer files), `NASA_POWER_STORE=/srv/team-aurora/data/nasa_power_sprint3`, venv `~/venv-full`.

## Post-run checks

- [x] Key searched for in every evidence file: 0 matches (2026-11-12, `grep -F` over `c1-run/`)
- [ ] Offline regrade written for each evidence file
- [ ] `SHA256SUMS` written
- [x] Store `dataset_version` re-read after the last batch: unchanged (`nasa-power-daily-20261027-r20261030T061501236256Z`; HEAD still `bc10701`, 0 tracked changes)
- [ ] `tool_names_sent` lists the same 7 tools in every MCP batch
- [ ] README tables filled from the evidence `summary`
