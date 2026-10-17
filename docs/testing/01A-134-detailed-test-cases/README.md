# 01A-134 — Detailed Test Cases and Expected Results

## 1. Purpose

01A-134 converts the accepted 01A-151 evaluation question bank into formal,
reviewable test cases with explicit expected results and traceability.

The detailed cases are derived from:

- `docs/testing/01A-151-question-generation/question_bank.csv`
- `docs/testing/01A-132-requirements-traceability/traceability_matrix.csv`
- `docs/testing/01A-133-testing-methodology/README.md`
- `docs/testing/01A-149-question-categories/candidate_questions.csv`

The generated catalogue is:

`docs/testing/01A-134-detailed-test-cases/detailed_test_cases.csv`

The generator is:

`scripts/evaluation/generate_01A_134_test_cases.py`

## 2. Test-case inventory

The generated catalogue contains 162 formal test cases: 161 cases derived from every accepted
01A-151 question plus one supplemental component case required to cover the
`insufficient_data` response path.

| Item | Count |
|---|---:|
| Total formal test cases | 162 |
| Verified ground truth | 147 |
| Pending ground truth | 15 |
| Sprint 3 component | 69 |
| Sprint 4 end-to-end | 93 |
| Multi-turn cases | 2 |

Difficulty coverage:

| Difficulty | Count |
|---|---:|
| Easy | 51 |
| Intermediate | 63 |
| Challenging | 48 |

Category coverage:

| Category | Count |
|---|---:|
| Direct retrieval | 26 |
| Location comparison | 18 |
| Regional and spatial analysis | 15 |
| Seasonal pattern | 21 |
| Historical and dated analysis | 18 |
| Cross-source reasoning | 11 |
| Decision support | 23 |
| Boundaries and limitations | 30 |

## 3. Formal test-case fields

Each row contains:

- stable test ID;
- question-bank ID and original question ID;
- `wording_origin`, preserving the 01A-151 bank origin so model-generated
  and catalogue wording are visible;
- exact question wording;
- category and difficulty;
- expected source and MCP tool path;
- requirement IDs from 01A-132;
- multi-turn predecessor when applicable;
- relative-date indicator;
- preconditions;
- inputs;
- execution procedure;
- expected outcome;
- expected status and reason;
- verified expected answer;
- extracted expected numeric values;
- unit;
- numeric tolerance rule;
- scoring method;
- evaluation criteria;
- ground-truth state and source;
- dataset version;
- Sprint 3 or Sprint 4 execution scope; and
- blank fields for actual result, verdict, evidence, reviewer and review notes.

Actual-result fields are intentionally blank because 01A-134 defines the
formal cases. Execution evidence is populated by the evaluation campaign.

## 4. Expected-result and scoring rules

The scoring rules follow 01A-133.

For an available numeric answer:

1. the expected tool path is followed;
2. status and reason have the expected meaning;
3. each expected value is present within the applicable precision rule;
4. the correct unit is stated;
5. no unsupported or unavailable value is fabricated; and
6. no applicable rubric criterion scores zero.

Default numeric precision:

- PV potential and solar irradiance: at least two decimal places;
- temperature and precipitation: at least one decimal place;
- other numeric quantities use the 01A-133 default precision rule unless a
  question explicitly documents a wider tolerance.

For non-available responses, status/reason, no-fabrication and applicable
rubric checks are used.

## 5. Ground truth

The 01A-151 expected-answer process produced verified answers by reading the
Team Aurora data stores independently of the MCP function under test.

147 cases currently contain both an answer specification and verified expected
answer.

Those cases have:

`ground_truth_state = verified`

Fourteen source-bank questions do not yet have a verified answer specification
and expected answer. 01A-134 does not invent answers for them. Together with
the supplemental TC-134-162 insufficient-data case, this gives 15 pending
cases in the full 01A-134 catalogue.

They have:

`ground_truth_state = pending`

and:

`scoring_method = not_scored_until_ground_truth_verified`

These rows remain useful as formally defined test cases but must not contribute
to a scored pass rate until their expected result is independently established.

### Ground-truth policy for exit criterion 7

01A-134 never uses an LLM-generated answer as ground truth.

- 147 cases contain computed `expected_answer` values from the 01A-151
  expected-answer workflow and retain its independent verification provenance.
- 14 accepted 01A-151 cases do not yet contain a computed answer specification.
  Their expected outcome, status and evaluation criteria come from the accepted
  01A-151 bank, but they remain `pending` and are excluded from scored pass-rate
  results until independently resolved.
- TC-134-162 covers the required `insufficient_data` component behavior.
  Repository unit tests exercise the `too_few_periods` response, while the
  formal case remains pending/non-scoring because ADR-0002 decision D2 is open.
- Model-assisted generation may be used for question wording and paraphrases,
  but generated answer text is never used as `expected_answer` ground truth.

This preserves the distinction between an accepted test definition and
verified scoring ground truth.

Status/reason handling follows the 01A-133 vocabulary. Three pending cases are
explicitly marked `blocked_by_decision`: TC-134-067 and TC-134-085 use reason
`01A-116`, and TC-134-090 uses reason `decision D2`. Seven intentional
`unsupported` cases retain an empty reason where 01A-133 §6.3 / decision D1
does not require a more specific reason value.

## 6. Coverage of required behavior

The formal catalogue includes:

- direct retrieval;
- derived calculations;
- location and period comparisons;
- regional/spatial requests;
- seasonal analysis;
- historical and dated analysis;
- multi-tool requests;
- GSA plus NASA POWER cross-source reasoning;
- decision-support questions;
- multi-turn clarification/follow-up behavior;
- unsupported requests;
- unavailable/NoData responses;
- invalid-parameter/error responses;
- difficult and deliberately challenging questions; and
- generated/paraphrased question wording from multiple model-assisted batches.

Criterion 6 is evidenced directly in the catalogue by `difficulty` and
`wording_origin`. The `wording_origin` field preserves the accepted 01A-151
origin value (for example `claude`, `chatgpt`, `gemini`, or `catalogue`);
TC-134-162 uses `01A-134-supplemental`. This makes model-generated/paraphrased
wording visible instead of relying only on the source bank.

The catalogue includes explicit negative paths such as unsupported temporal
resolution, forecasts, unsupported variables, invalid geography or request
shape, and GSA NoData.

## 7. Supplemental insufficient-data coverage

### Status and reason coverage

The catalogue uses only the approved status vocabulary:
`available`, `unsupported`, `unavailable`, `insufficient_data`, `error`, and
`blocked_by_decision`.

Three rows are intentionally `blocked_by_decision`:

- TC-134-067: reason `01A-116`;
- TC-134-085: reason `01A-116`; and
- TC-134-090: reason `decision D2`.

Seven `unsupported` rows intentionally have an empty `expected_reason`.
This follows the 01A-133 §6.3 / D1 treatment where `unsupported` is sufficient
and no narrower reason value has been agreed.


The accepted 01A-151 bank does not yet contain a finalized scored
`insufficient_data` case because ADR-0002 decision D2 remains open.

01A-134 therefore includes one supplemental component case:

- `TC-134-162`
- requirements: `R-G5` and `AC-US6-3`
- expected status: `insufficient_data`
- expected reason: `too_few_periods`
- ground-truth state: `pending`
- scoring: `not_scored_until_ground_truth_verified`

The case preserves the required response-path coverage without inventing a
final D2 threshold or treating unresolved ground truth as scored truth. Its
component behavior is already exercised by the repository unit tests.

## 8. Multi-turn cases

Two accepted candidate questions preserve an explicit conversation dependency:

| Question | Asked after |
|---|---|
| N-B06 | Q01 |
| N-E07 | N-E04 |

A multi-turn test passes only when every required turn passes.

## 9. Sprint boundary

Cases that the accepted question bank marks as currently executable are
labelled:

`Sprint 3 component`

The remaining cases are labelled:

`Sprint 4 end-to-end`

The formal definition of a case does not imply that the case has already been
executed end to end.

## 10. Evidence and execution fields

The following fields remain blank until execution:

- `actual_result`
- `pass_fail`
- `actual_evidence`
- `reviewer`
- `review_notes`

This prevents design-time expected results from being confused with observed
test evidence.

Execution evidence should identify the run, model/configuration, MCP tool calls,
responses and final answer needed to reproduce the verdict.

## 11. Reproducibility

Regenerate the catalogue with:

```bash
python scripts/evaluation/generate_01A_134_test_cases.py

```

The generator verifies that every requirement ID referenced by a question is
present in the 01A-132 traceability matrix before writing the output.

## 12. Matthew deck handoff

Multi-tool and multi-turn deck examples are documented in:

`docs/testing/01A-134-detailed-test-cases/matthew_deck_examples.md`

The artifact contains two verified multi-tool examples and both accepted
multi-turn examples.

The artifact is prepared before the Oct 17, 6 PM deadline. Actual delivery to
Matthew must be confirmed before the YouTrack handoff criterion is marked
complete.

## 13. Independent verification

Author checks are not independent verification.

A second reviewer must confirm the formal cases and expected-result mappings
before the YouTrack exit criterion for independent verification is completed.
