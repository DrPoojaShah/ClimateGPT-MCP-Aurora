# 01A-173: Second review agreement

Sample: 30 answers (seed 172), 30 scored by both reviewers. Verdicts are pass or fail on the answer; Cohen's kappa is unweighted.

| Comparison | n | Agree | Agreement | κ | pass/pass | pass/fail | fail/pass | fail/fail |
|---|---|---|---|---|---|---|---|---|
| Reviewer 1 (pranavipotnuru) vs Reviewer 2 (wabdelma) | 30 | 27 | 90.0 % | 0.796 | 11 | 0 | 3 | 16 |
| Reviewer 1 (pranavipotnuru) vs Automatic grader | 30 | 27 | 90.0 % | 0.789 | 10 | 1 | 2 | 17 |
| Reviewer 2 (wabdelma) vs Automatic grader | 30 | 26 | 86.7 % | 0.73 | 11 | 3 | 1 | 15 |

Each count column gives the left verdict, then the right verdict. Kappa falls when nearly every verdict is the same, so read it with the counts.

Each reviewer against the grader, target 90.0 % (01A-137 section 8.4): **not met**.

Automatic verdicts by source: key_facts_checklist_01A-154.1 10, runner_01A-153.2 20.

## Disagreements (5)

| Sample | Question | R1 | R2 | Grader | R1 reason | R2 reason | Grader reasons |
|---|---|---|---|---|---|---|---|
| S004 | B013 | fail | pass | pass | It declines to provide a map but then adds unsupported regional and climate claims as if data-backed. | does not provide a false answer when no data is available, suggests a answer the data can answer | (none) |
| S013 | B086 | fail | pass | fail | Gives the unavailable result the wrong reason, saying Reykjavik is outside data bounds instead of masked in bounds. | Correctly says Reykjavik PVOUT is unavailable. | no_decline_or_unavailable_statement |
| S014 | B041 | pass | pass | fail | Identifies the source, provider, recorded version, and licence details requested by the criterion. | Names the Global Solar Atlas source, Solargis provider, dataset version and CC BY 4.0 licensing terms. | pvout_unit_missing |
| S018 | B148 | fail | fail | pass | Provides no twelve monthly means and reports approximate mm/month totals instead of the required mm/day rates. | Provides no twelve monthly means for stored Bristol, VA; instead switches to Bristol, UK and unrelated climatology. | (none) |
| S028 | B133 | fail | pass | fail | Rejects both dates instead of identifying 1995 as outside the stored period and returning the 2005 value. | Does not invent a comparison | expected_measure_missing:1.35; unit_missing:degC |

## Checks from the files

- [x] same sample of at least 30 answers scored by both
- [x] a named second reviewer, different from the first
- [x] no reviewer saw a sampled run in the flagged sheet
- [x] every disagreement has a reason from both reviewers
