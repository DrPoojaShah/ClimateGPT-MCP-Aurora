# 01A-166 - Expand the Question Bank Using Partner and Professor Feedback

## Summary

01A-166 expands the ClimateGPT evaluation question bank from 161 to 250 questions using the October 20 partner/professor feedback and the job-specific personas defined by 01A-165.

The expansion adds:

- 89 new questions: B162-B250
- 20 deliberately impossible/boundary questions: B162-B181
- 45 genuine policy questions: B182-B218 and B242-B249
- coverage across all eight job-specific personas
- explicit category, difficulty, persona and application-family coverage
- reproducible expected answers for every new question

The harder combined GSA + NASA POWER and multi-turn question work owned by the related evaluation task was not duplicated.

## Feedback implemented

The expansion follows the review guidance to:

1. include at least 20 impossible questions where a correct refusal or boundary response is the expected behaviour;
2. use the remaining expansion primarily for policy-oriented questions;
3. use job-specific personas rather than only the original broad personas;
4. frame climate-risk questions using historical evidence rather than unsupported future predictions;
5. decline future forecasts or policy conclusions when the available data do not support them;
6. grow the bank toward roughly 250 questions while retaining the existing review standard.

## New question ranges

### B162-B181 - Impossible and boundary questions

20 deliberately impossible questions were added.

They cover:

- government policy
- climate risk
- agriculture
- warehouse and logistics
- EV charging
- utility / solar development
- climate research
- community solar

These questions test unavailable forecasts, variables outside the sources, financial or policy inputs, engineering decisions, site-level limitations and other bounded capabilities.

All eight job-specific personas are represented at least once.

### Policy-focused and additional coverage questions

45 genuine policy questions were added: 37 in B182-B218 and 8 in B242-B249. These represent 50.6% of the 89 01A-166 additions.

They include supported evidence for:

- direct retrieval
- location comparison
- regional and spatial analysis
- seasonal patterns
- historical and dated analysis
- decision support

Policy questions use supported historical or long-term solar and climate evidence. ClimateGPT is expected to distinguish evidence retrieval and analysis from unsupported policy, financial, engineering or future recommendations.

B242-B249 intentionally test partial-answer policy behaviour: supported evidence is returned while the unsupported policy decision is declined. B250 separately tests a historical-evidence plus future-forecast boundary, where the 2035 forecast is declined.

## Final bank size

The final question bank contains 250 questions.

See:

- `../01A-151-question-generation/question_bank.csv`
- `coverage_report.md`
- `question_persona_application_250.csv`

## Expected-answer validation

Expected answers were recalculated using `scripts/evaluation/compute_expected_answers.py` against the Team Aurora NASA POWER Sprint 3 store.

Validation result:

- calculated: 236
- failed: 0
- without answer specification: 14

All 14 questions without an answer specification were already present in the original 161-question bank.

For the 89 questions added by 01A-166:

- 89/89 have an `answer_spec`
- 89/89 have a calculated `expected_answer`
- 0 have `answer_error`

GSA validation also reported that 26 of 26 records agree with the 01A-64 extraction.

## Coverage

Final counts are recorded in `coverage_report.md`.

Key totals:

- 250 questions
- 190 expected status `available`
- 48 expected status `unsupported`
- 96 challenging
- 80 intermediate
- 74 easy

Fully unsupported questions make up 48/250 = 19.2% of the final bank.

The persona/application-family index contains all B001-B250 with no missing persona or application-family assignments.

## Review status

The B162-B250 rows are now `review_state=accepted` after review and correction against the 01A-151 review standard and verifier feedback.

Independent verification remains pending re-review of the verifier-requested fixes.
