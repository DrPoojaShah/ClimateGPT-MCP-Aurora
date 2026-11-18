# 01A-271: Run time per question, Campaign 1 vs Campaign 2

Card: https://daencapstone.myjetbrains.com/youtrack/issue/01A-271 (subtask of 01A-256)

This note compares the run time of each of the 277 questions across Campaign 1 baseline (no tools), Campaign 1 MCP and Campaign 2 MCP. All numbers come from the stored step files. No ClimateGPT requests were sent and no campaign file was changed.

## Files

| File | What it is |
|---|---|
| `inputs/per_question_runtime.py` | Standard-library script. Reads the evidence files and does not write to them. |
| `per_question_runtime.csv` | One row per question (277 rows): median run time and model seconds over the 3 repeats, requests, prompt/answer tokens, largest prompt, pass counts, category, single/multi-turn, and the request vs answer-length split |
| `summary.json` | Totals, reconciliation with 01A-257, slowest questions, biggest C1 → C2 changes, category and turn medians, cross-check result |
| `crosscheck_pr172.json` | Column-by-column comparison with #172's `per_question_comparison.csv` (medians) |
| `crosscheck_pr172_means.json` | Comparison with #172's `per_question.csv` (means, all 3 modes), `per_question_summary.json` totals and pass counts, and its slowest list |

To reproduce from the repository root:

```
python3 -I docs/evaluation/01A-271/inputs/per_question_runtime.py .
```
The script reads #172's merged files on main (`docs/evaluation/01A-runtime-analysis/`) to run the cross-check. It writes to `01A-271/` only.

## Definitions

- **Run time** is the wall time of a run, from `step_1_user_query.timestamp` to `step_10_final_response.timestamp`, given as the median over the 3 repeats.
- **Model seconds** is the sum of `latency_seconds` over the run's ClimateGPT requests (median over the repeats). **Requests** counts the ClimateGPT requests (tool rounds), as in 01A-257.
- Runs are paired by question id and repeat. Resume 2 of Campaign 1 is labelled repeats 1–2 in the file, but it holds repeats 2–3 (see RUN-LOG), so it is shifted the same way `graded.json` does it. The one Campaign 1 error run (B022 r1, connection error, 0.1 s) is dropped because resume 1 reran it.
- Pass counts: Campaign 1 has final verdicts (`final.verdict` in `01A-172/campaign1/graded.json`) and automatic verdicts. Campaign 2 has automatic verdicts only.

## Totals and reconciliation with 01A-257

| | C1 baseline | C1 MCP | C2 MCP |
|---|---|---|---|
| Questions × repeats | 277 × 3 = 831 | 277 × 3 = 831 | 277 × 3 = 831 |
| ClimateGPT requests | 876 | 1,776 | 1,755 |
| Model time (min) | 105.9 | **109.2** | **108.1** |
| Batch time (min) | 105.9 | **111.7** | **111.4** |
| Median run time per run (s) | 6.5 | 6.5 | 6.6 |
| Passes (final / automatic) | 137 / 187 | 663 / 688 | — / 701 |

- The bold totals match 01A-257's `summary.json` exactly (`reconcile_01A_257` in `summary.json`). Batch time is computed the same way as in 01A-257 (sum of batch-file start to finish).
- Campaign 2 sends 21 fewer requests and 14,610 fewer answer tokens than Campaign 1, so model time drops by 1.1 min. The question mix of fast and slow runs barely changes.

## Slowest questions (median run time over 3 repeats)

Driver = which part of the per-request fit (`latency = a + b·prompt + c·answer tokens`) explains most of the gap from the median question. "Requests" means the per-request cost plus prompt size. "Answer length" means completion tokens. #175 (`01A-runtime-analysis/per_question_comparison.csv`, column `change_driver`) labels the same changes with a different rule that checks requests first. The two describe the same questions in different ways: a question whose request count changed is "requests" there, but often "answer length" here, because each extra request also brings a longer answer.

**Campaign 1 MCP**

| Question | Cat | Run s (median) | Model s (median) | Requests | Answer tokens | Largest prompt | Driver |
|---|---|---|---|---|---|---|---|
| B124 | F | 24.5 | 24.3 | 3 | 2,840 | 14,626 | answer length |
| B153 | E | 24.0 | 23.9 | 2 | 2,936 | 9,663 | answer length |
| B265 | F | 23.7 | 23.4 | 4 | 2,520 | 15,652 | answer length |
| B015 | C | 23.4 | 22.8 | 4 | 2,429 | 16,666 | answer length |
| B269 | F | 20.3 | 20.0 | 4 | 2,148 | 13,957 | answer length |
| B024 | G | 20.0 | 15.8 | 4 | 1,619 | 25,061 | answer length |

**Campaign 2 MCP**

| Question | Cat | Run s (median) | Model s (median) | Requests | Answer tokens | Largest prompt | Driver |
|---|---|---|---|---|---|---|---|
| B272 | F | 29.9 | 29.5 | 4 | 3,227 | 19,766 | answer length |
| B015 | C | 27.9 | 27.2 | 4 | 2,857 | 17,951 | answer length |
| B273 | F | 26.6 | 26.0 | 4 | 2,946 | 12,098 | answer length |
| B024 | G | 25.9 | 25.2 | 4 | 2,569 | 18,725 | answer length |
| B026 | F | 22.2 | 21.6 | 3 | 2,331 | 14,199 | answer length |
| B107 | G | 20.6 | 20.3 | 2 | 2,385 | 8,332 | answer length |

**Campaign 1 baseline:** the slowest are the multi-turn questions B257, B253, B260 and B251 (17–25 s), plus single questions that hit the 2,048-token output limit (B235, B117). All are explained by answer length.

- Why they are slow: every slowest question writes long answers (about 2,100–3,200 tokens against a typical 300–600). Most also make 3–4 requests with large prompts, but at about 0.14 s per 1,000 prompt tokens that adds only 3–5 s. The fitted cost is about 0.77 s per 100 answer tokens in all three modes.
- Per question, median model time correlates 0.99 with answer tokens and only 0.62–0.65 with the number of requests (MCP modes).
- The slowest 10% of questions account for 21% (baseline), 22% (C1) and 23% (C2) of the summed median run time. Category F (cross-source) is the slowest MCP category (median 14.1 s in C1, 12.7 s in C2). The 14 multi-turn questions take a median of 12.1 s in C1 and 10.9 s in C2, against 6.2 and 6.1 s for single-turn questions.

## Biggest changes, Campaign 1 → Campaign 2 (median run time)

| Question | Cat | C1 s | C2 s | Change | Requests C1→C2 | Answer tokens C1→C2 | Driver |
|---|---|---|---|---|---|---|---|
| B124 | F | 24.5 | 13.7 | −10.8 | 3 → 2 | 2,840 → 1,511 | answer length |
| B032 | G | 15.6 | 4.9 | −10.7 | 3 → 1 | 1,609 → 576 | answer length |
| B141 | B | 7.0 | 17.1 | +10.1 | 2 → 3 | 783 → 1,829 | answer length |
| B272 | F | 20.0 | 29.9 | +9.9 | 2 → 4 | 2,247 → 3,227 | answer length |
| B273 | F | 17.1 | 26.6 | +9.5 | 2 → 4 | 1,848 → 2,946 | answer length |
| B003 | D | 17.1 | 7.8 | −9.3 | 2 → 2 | 1,347 → 633 | answer length |
| B082 | H | 6.5 | 15.4 | +8.9 | 1 → 3 | 800 → 1,490 | both |
| B153 | E | 24.0 | 15.1 | −8.9 | 2 → 2 | 2,936 → 1,799 | answer length |
| B274 | F | 16.1 | 7.8 | −8.3 | 4 → 2 | 1,349 → 701 | both |
| B269 | F | 20.3 | 12.1 | −8.2 | 4 → 2 | 2,148 → 1,269 | answer length |

- 69 questions got at least 1 s faster, 72 got at least 1 s slower, and 136 stayed within 1 s, so the changes cancel out in the total.
- Of the 77 questions whose median model time changed by 2 s or more, the change is explained by answer length in 69, by both factors in 7, and by requests alone in 1. Even when the request count changes, the extra requests matter mainly because they come with a longer final answer.
- B003's run time falls more than its model time (−9.3 s against −3.8 s), because one Campaign 1 run spent extra time in tool calls.

## Independent cross-check with #172 (merged, 21ea75c)

#172 (Pooja, merged 17 Nov 19:36 UTC as `21ea75c`) is on main in `docs/evaluation/01A-runtime-analysis/`. This script was written separately: it recomputes everything from the step files and reads her files only to compare them.

| What was compared (277 questions) | Result |
|---|---|
| `per_question_comparison.csv`: C1/C2 median model time, requests, answer tokens, pass final / automatic, category, turns (11 columns) | 0 disagreements |
| `per_question.csv`: mean model s, mean requests, mean answer tokens, runs, for C1 baseline, C1 MCP, C2 MCP (12 columns) | 0 disagreements |
| Model-time totals (`per_question_summary.json`) | 105.9 / 109.2 / 108.1 min on both sides |
| Pass totals | 663 final, 688 / 701 automatic on both sides |
| Slowest by mean model s (her README) | Same: C1 baseline B257 22.4, B253 21.7; C1 MCP B153 23.4, B024 21.9; C2 MCP B272 25.4, B024 24.9, B273 23.7, B277 23.3 |

How this relates to #172 and #175: #172 on main gives the per-question medians and means. #175 (open) adds the Campaign 1 baseline columns, the time change per question, a rule-based `change_driver` (requests first) and the slowest / biggest-mover tables. This PR is the independent recomputation and cross-check of those numbers. It also adds what neither has: wall-clock median run time, prompt-token medians and the largest prompt across repeats, and a fit-based driver split (per-request cost and prompt size vs answer tokens). The baseline pass total (137 of 831) agrees with #175.

## Limits

- The driver split comes from a linear fit per request. It shows association, not proof of cause.
- Campaign 2 has automatic verdicts only. This note does not judge accuracy.
