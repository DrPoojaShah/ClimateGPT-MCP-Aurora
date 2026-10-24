# 01A-156 - Job-specific personas and persona-based questions

| | |
|---|---|
| Task | 01A-156 - Create job-specific personas, including risk evaluation and government policy, and persona-based questions |
| Owner | Pooja Shah |
| Delivered through | 01A-165 (personas and question-to-persona mapping, PR #97) and 01A-166 (question-bank expansion, PR #98) |
| Check | `scripts/validation/check_01A_156_personas_and_bank.py` (12 checks), result in `check_results.json` |
| Checked | 24 October 2026, `main` at `3aed452` plus the correction in section 3 |

## 1. What this task asked for

The 20 October partner and professor feedback found the four broad personas
(academic, business, government, nonprofit) too vague. The card asked for
job-specific personas, including a climate-risk analyst and a government policy
maker, persona-based questions with expected answers calculated from our data,
a bank grown toward about 250 questions with about 10-20 % deliberately hard or
negative questions (a correct refusal is a pass), and a persona and an
application family on every question.

The work was split into two subtasks. This record checks that their combined
result meets the card, and corrects one inconsistency found while checking.

## 2. Exit criteria

| Exit criterion | Evidence | Result |
|---|---|---|
| At least 6 job-specific personas, including a climate-risk analyst and a government policy maker | 8 personas in `docs/testing/01A-165-job-personas/personas.csv`; P1 government energy-policy analyst, P2 climate-risk analyst; every field filled | Met |
| Risk questions framed on historical frequency and extremes; future-risk questions are expected declines | Every persona's `risk_framing` is historical or long-term only; no question about the future is expected to be answered (B089, B131 future; B090 current year; all declines) | Met |
| Persona-based questions generated, reviewed and given expected answers calculated from our data | 89 new questions (B162-B250), all `accepted`; 89/89 have an answer specification and a calculated expected answer; 0 errors | Met |
| About 10-20 % of the bank deliberately hard or negative, including impossible questions | 48 of 250 (19.2 %) expected `unsupported`, including 20 impossible questions added by 01A-166; 60 of 250 not `available` in all | Met |
| Bank grown toward roughly 250 | 250 questions, 250 unique ids, no repeated wording | Met |
| Every question tagged with its persona | `question_persona_application_250.csv`: 250/250, all P1-P8 | Met |
| Every question tagged with its application family and category | 250/250 families from the eight agreed families; category in the bank | Met |
| Expert input from 01A-150 applied when available | Dr. Ortiz declined (20 Oct); second-wave replies due 29 Oct | Open |
| Independent review completed | 01A-165 verified by Pooja (PR #97); 01A-166 verified by Matthew (PR #98); this record by the reviewer of its PR | See PR |

## 3. Correction made in this task

The check found that the persona index from 01A-166
(`docs/testing/01A-166-question-bank-expansion/question_persona_application_250.csv`)
marked 46 questions as `expected_decline = yes` although the bank expects them to
be answered:

| Questions | Bank expectation | Was | Now |
|---|---|---|---|
| B182-B218 (37 policy questions) | `available` | yes | no |
| B242-B250 (9 policy questions) | available for the evidence, decline the policy decision or forecast | yes | partial |

The rule is the one 01A-165 uses: `yes` when the expected status is anything but
available, `partial` when only part of the question can be answered, otherwise
`no`. With the correction the index agrees with the bank for all 250 questions:
60 yes, 28 partial, 162 no (before: 106 / 19 / 125). Only the `expected_decline`
column of those 46 rows changed; personas, families and statuses are unchanged.

This matters because results will be reported by persona: with the old flags,
46 answerable questions would have been scored as refusals.

## 4. How to verify

```bash
python scripts/validation/check_01A_156_personas_and_bank.py
pytest tests/unit/test_check_01A_156_personas_and_bank.py
```

The script prints one line per check and `RESULT: PASS (12 of 12 checks)`. The
tests check the expected-decline rule on small examples, that the committed data
passes, and that an index which disagrees with the bank fails.

## 5. Open point

SME input on the government policy persona (01A-150): to be applied when a
second-wave reply arrives. The persona is revised only if the reply changes what
P1 would ask or must not be told.
