# 01A-222: One-hour evaluation sample

Status: **frozen**. Created 2026-11-03T16:41:51Z (UTC), before any Campaign 1 result was read. The question bank is the only input.

This page defines a fast evaluation that finishes in about one hour. It does not replace Campaign 1 (frozen, full bank) or Campaign 2 (full bank, three repeats), which stay the evidence for the report.

Review: Matthew voted for this design on 3 November 2026 and asked for two changes, both adopted: 6 extra "should decline" questions (102 in total), and a repeat panel that includes decline and error cases.

## Fixed inputs

| Item | Value |
|---|---|
| Question bank | `docs/testing/01A-151-question-generation/question_bank.csv`, 277 rows |
| Bank SHA-256 | `0bf19f1f8a1b0a172d0fd8040b71586bb1d055828eea8305e60baef818f01e53` |
| Seed | 20261103 |
| Manifest | `manifest.json`, SHA-256 `d091e75042fedf97196b434f526e33b5c8d62bd1b1b94ba94074c619b49be0bc` |
| Sample list | `sample.csv`, SHA-256 `3372c1f461b9aa664f4a37f24128bd2ebe0a4dd302a1dae948b29c1af6ba7a0c` |
| Script | `scripts/evaluation/make_one_hour_sample.py` |

Check it any time: `python3 -m scripts.evaluation.make_one_hour_sample --check`. It recomputes the sample from the bank and the seed and compares it with `manifest.json`.

## Design

- **Not eligible: 3 questions** that wait on a fix or a decision and cannot be graded yet: B067, B085, B090. The other 274 are eligible.
- **102 paired questions.** Each runs once in baseline and once in MCP mode.
- **Census (all taken, weight 1):** the 14 multi-turn cases (B048, B068, B251, B252, B253, B254, B255, B256, B257, B258, B259, B260, B261, B262) and the 9 cases expected to end in an error or in unavailable data (B028, B054, B080, B081, B082, B086, B088, B099, B134). 23 questions.
- **Drawn:** the other 79 questions are drawn within each category (target A 13, B 11, C 9, D 11, E 10, F 9, G 15, H 18 before the extra declines; census cases count toward their category). Declines (expected status "unsupported") and the other questions are drawn separately, and **6 extra declines** are added, spread over the categories in proportion to their decline pool. Each stratum is drawn systematically from the cases ordered by difficulty and then by the SHA-256 of `seed:bank_id`, so difficulty is spread evenly and every case in a stratum has the same inclusion probability. A hash is used instead of a random number generator, so the result cannot change with the Python version. Every non-empty stratum has at least one case.
- **Repeat panel: 24 questions**, run two more times in MCP mode: 4 multi-turn cases (B048, B252, B253, B256), 2 error or unavailable cases (B080, B134), 2 declines (B170, B179) and 16 others spread over the categories in proportion. The panel measures how much a result varies between runs, including when the model should stop. It is not 48 new questions.
- **User turns:** the sample has 117 user turns (the multi-turn cases have follow-ups) and the panel 29.

Panel: B026, B041, B043, B048, B052, B066, B077, B078, B080, B101, B109, B115, B117, B130, B134, B170, B179, B187, B205, B230, B252, B253, B256, B275.

## Coverage

| Category | In the bank | In the sample |
|---|---|---|
| A | 38 | 13 |
| B | 31 | 11 |
| C | 26 | 10 |
| D | 32 | 11 |
| E | 30 | 10 |
| F | 27 | 9 |
| G | 42 | 15 |
| H | 51 | 23 |

| Difficulty | In the bank | In the sample |
|---|---|---|
| challenging | 114 | 42 |
| easy | 74 | 23 |
| intermediate | 89 | 37 |

| Expected status | In the bank | In the sample |
|---|---|---|
| available | 215 | 75 |
| error | 6 | 6 |
| to be fixed by 01A-116 | 2 | 0 |
| to be fixed by decision D2 | 1 | 0 |
| unavailable | 3 | 3 |
| unsupported | 50 | 18 |

| Sources | In the bank | In the sample |
|---|---|---|
| GSA | 104 | 41 |
| GSA + NASA POWER | 26 | 9 |
| NASA POWER | 106 | 39 |
| NASA POWER + GSA | 1 | 1 |
| both | 10 | 2 |
| none | 30 | 10 |

| Relative date | In the bank | In the sample |
|---|---|---|
| no | 266 | 101 |
| yes | 11 | 1 |

| Conversation history | In the bank | In the sample |
|---|---|---|
| multi-turn (census) | 14 | 14 |
| single turn | 263 | 88 |

All 14 multi-turn cases, all 6 "error" cases and all 3 "unavailable" cases are in the sample, and 18 of the 50 "should decline" cases. Category H is larger than its target (23 instead of 18) because most of its questions are declines.

## Timing and the gate

Per-request times come from the token and runtime brief (3 November) and are projections, not measurements. Baseline needs 1 request per user turn, MCP about 2.

| Part | Requests | Optimised speed (3.25 s per MCP request, 6.66 s per baseline request) | Current speed (7.35 s per MCP request, 9.2 s per baseline request) |
|---|---|---|---|
| Baseline, 117 user turns | 117 | 13.0 min | 17.9 min |
| MCP, primary pass | 234 | 12.7 min | 28.7 min |
| MCP, repeat panel × 2 extra passes | 116 | 6.3 min | 14.2 min |
| **Total** | 467 | **31.9 min (39.9 min with 25 % reserve)** | **60.8 min** |

**The one-hour result depends on the runtime fixes (01A-219).** At today's speed the primary pass alone takes about 47 minutes, and the panel does not fit.

**Gate (decided before the run).** The budget is 2,880 s (48 min), with 720 s reserved. Run the baseline and the MCP primary pass first. Before the repeat panel, predict its time from the measured primary-pass MCP time of the 24 panel questions: `predicted_panel_s = 2 × Σ(q in panel) t_mcp_primary(q)` (about 116 × the measured mean time per MCP request). Run the panel only if `elapsed_s + predicted_panel_s <= 2,880`. Otherwise record it as "not run". Never replace the panel with easier questions, and never report a partial panel as a full one.

## Relative dates

11 questions in the bank use a relative date ("last week", "last seven days"): B021, B029, B030, B067, B085, B090, B131, B156, B157, B158, B159. 8 are eligible and **1 is in the sample** (B157), so relative-date behaviour is thinly covered here. The full-bank campaigns cover all of them. One run is the baseline pass, the MCP primary pass and the repeat panel together. Its date anchor is the UTC date of the first request of that run, written in the run log, and both modes use that same anchor. A baseline result is reused for a later run only if its anchor, prompt, model settings and question are the same.

## Human review

14 questions in the bank have no calculated answer (empty `answer_spec`) and are reviewed by people: B018, B020, B021, B023, B024, B025, B026, B031, B032, B033, B034, B067, B085, B090. 3 of them are in this sample (B024, B025, B026), 3 are not eligible (B067, B085, B090), and the other 8 are not in the sample. The hour covers running and automatic scoring only. Human review is done afterwards.

## Analysis plan

- Estimates for the whole eligible bank use the stratum weights in `manifest.json` (`weight` = 1 / inclusion probability). The weights add up to 274. Census cases have weight 1.
- The headline comparison is the paired difference MCP minus baseline on the same question IDs, with the raw numerators and denominators shown.
- Questions from the same template or conversation are correlated. The bank has no template field (`origin_id` is unique per question), so the resampling unit, the question family, is the category (`category_id`). It is fixed here before any result is read. Uncertainty is computed by resampling families, not repeats. A repeat is not a new question.
- Repeat agreement is reported on the panel only.
- Results are shown per category, with how many questions of each category were run.

## What this sample cannot claim

- It cannot show a precise gain of one or two points. A simple random sample of 102 out of 277 has a margin of about 8 percentage points at worst, and this design has its own uncertainty.
- It says nothing about the questions that were not run, and nothing about the 3 questions that are not eligible.
- It does not replace the full-bank campaigns.

## Rules

- This sample is frozen. Nobody changes the seed, the targets or the question IDs after a Campaign 1 result has been read.
- A change needs a new version of this page and the script, with the date and the reason, and a new SHA-256 in the table above.
- Request construction never reads expected answers or bank labels.
- 3 Nov 2026: documentation and CSV header order only. The sample is unchanged and the manifest SHA-256 is unchanged.

## Exit criteria of 01A-222

- [x] Manifest committed with seed, question IDs, strata, sampling probabilities and creation time
- [x] Reproducible sampling script and coverage table
- [x] All 14 multi-turn cases in the sample; the allocation is shown
- [x] Repeat panel (24 questions, two extra MCP passes) fixed
- [x] Timing gate written as a formula
- [x] Date anchor for relative-date questions documented
- [x] Analysis plan documented
- [x] Questions needing human review listed
- [ ] Documentation reviewed and merged (verifier: Matthew, YouTrack `jkope` / GitHub Matt2434)
