# 01A-179 — Correct Grader Rules and Question Wording Found in Campaign 1

## Scope

This change implements the grader/question-bank corrections identified by
01A-177 for Campaign 1.

### Grader corrections

- Accept displayed rounding for percentage measures such as B196.
- Recognise Campaign 1 decline wording including:
  - `no available ... data`
  - `outside the prepared data bounds`
  - reversed invalid-range wording such as `the date range ... is invalid`
  - `not sufficient to determine ...`
  - Do not require numeric values or units when the question does not ask for
  them (B041, B052).
- Accept the sources-list tool for source/version/licence questions (B041).
- Preserve compare-tool alternatives for B264, B269 and B275.
- Do not raise `decline_and_value_both_present` when the decline concerns a
  policy decision, map or ranking.
- Remove the obsolete B024 `SEASONAL_NOT_SERVED` checklist item.

### Question-bank corrections

- B016 and B017 changed from unsupported to available/qualified using the NASA
  POWER seasonal tool. NASA irradiance is treated as sunlight evidence and is
  not represented as GSA PVOUT.
- B025 now explicitly names Fairfax, Virginia.
- Persona/application index metadata for B016/B017 was updated consistently.

## Validation

Question-bank/persona validation:

- 12 of 12 checks PASS.
- 277 question-bank rows and 277 unique IDs.
- B016/B017 bank and persona-index status/decline metadata agree.

Focused unit tests:

- 157 passed.
- Includes regressions for new decline wording, percentage rounding,
  non-numeric metadata/weighting questions, comparison-tool alternatives and
  policy/map/ranking review flags.

## Campaign 1 runner-only regrade

Frozen evidence:

`docs/evaluation/01A-223/01A-223-mcp-20261103.json`

The same runner-only `regrade()` path used for the existing 01A-216 control was
used for the before/after comparison.

| Metric | Before | After |
|---|---:|---:|
| Runner grader | 01A-216.1 | 01A-216.2 |
| Overall pass | 83 / 102 | 91 / 102 |
| Answer pass | 83 / 102 | 91 / 102 |
| Tool pass after regrade | 100 / 102 | 101 / 102 |

Eight Campaign 1 runs changed from fail to pass:

- B016
- B017
- B041
- B052
- B086
- B088
- B188
- B196

Relevant unchanged cases:

- B024: pass -> pass
- B025: pass -> pass
- B275: pass -> pass
- B264: fail -> fail
- B269: fail -> fail

B264 and B269 remain outside 01A-179 because their missing period-mean
capability is tracked under 01A-178.


## Known limitation

The `decision_context` matching used by `_review_flags` is intentionally broad
and currently matches questions containing terms such as `policy`, `decision`,
`decide`, `target`, `map`, `rank`, or `ranking`.

This prevents false `decline_and_value_both_present` flags for the diagnosed
Campaign 1 decision-support cases, but may match broader question wording than
intended. A more structured context classification can be considered in a
future refinement.

## Versions recorded for Campaign 2

- Runner grader: `01A-216.2`
- Checklist: `01A-154.2`
- Checklist grader: `01A-154.2`
- Campaign grading workflow remains `01A-172.3`

## Evidence

- `question-bank-validation.json`
- `campaign1-before-after.csv`
- `01a-223-mcp-runner-01A-216.2.json`
