# 01A-83 — Response-test preparation

Status: In Progress. Prepared September 23, 2026 EDT.

This branch prepares response assertions for later GSA MCP/data-access testing.
It does not implement a GSA tool or claim successful real data access. Connection
validation lives separately in [PR #20](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/20).
This branch starts from main and does not require PR #20 to merge first.

## Provisional cases

| Case | Question | Checks to apply to the actual tool later |
|---|---|---|
| Point | What is long-term PVOUT at a validated pilot point? | Value, unit, source/version, resolution and temporal meaning |
| Comparison | How much higher is PVOUT at A than B? | Difference, direction, compatible units and temporal meaning |
| Area aggregation | What is the area mean with incomplete coverage? | Statistic, method, valid/total/missing counts and coverage |
| NoData | What does a source NoData point return? | Explicit unavailable status and null, distinct from valid zero |
| Unsupported time | What was GSA solar potential last week? | Explicit unsupported status; no fabricated dated value |
| Invalid coordinates | What happens for latitude 100? | Explicit error, no misleading numerical result |

01A-73 is currently To Verify and links a spreadsheet in YouTrack. These are
provisional questions derived from 01A-83's exit criteria, not a verified selection
from that spreadsheet. `catalogue_id` stays null until actual rows are reviewed
and mapped. See [01A-73](https://daencapstone.myjetbrains.com/youtrack/issue/01A-73).

## What runs now

`tests/fixtures/mcp/gsa_response_cases.json` contains six clearly labelled
synthetic expected responses. Values 2 and 4, a mean of 3, and the fixture's
250 m resolution/version are test inputs, not measured GSA findings. The proposed
field names and statuses are not an approved replacement for the 01A-76 schema.
The helper permits additional fields but checks all listed required fields.

`tests/unit/test_gsa_response_contract.py` checks the proposed assertions against
valid examples and deliberately corrupted results. It catches wrong values,
NaN, booleans masquerading as numbers, wrong/missing metadata, comparison sign
errors, invalid counts/coverage, numeric NoData and misleading error responses.
Additional tests distinguish valid zero and an entirely unavailable aggregate.

These are tests of the test assertions. They do not call MCP or read GSA data.
The fixture tolerance is 1e-9 for arithmetic examples; select scientifically
justified tolerances against native/processed values during actual validation.

Run with the team's existing pytest environment:

```sh
python -m pytest tests/unit/test_gsa_response_contract.py -q
python -m pytest tests/unit -q
```

Local result: 23 new tests and six existing tests passed (29 total). Fatal-error
Flake8 passed. The new test file passes Black. Full-tree Black still flags the
inherited `extract_pilot_pvout.py` and `validate_pilot_pvout.py` files. These tests
are under `tests/unit`, so the existing runner will discover them; a PR CI result
must be observed separately rather than inferred from local execution.

## Steps to complete the task

1. Map the six cases to reviewed 01A-73 catalogue rows.
2. Agree response fields/statuses with 01A-76/79 and the 01A-81 server owner.
   Update the proposed contract rather than requiring the production server to
   adopt this draft automatically.
3. Replace synthetic numeric expectations with independent 01A-78 evidence,
   recording location, source/processed version, manifest and tolerance.
4. Call the real data-access/MCP tool and pass its decoded result to the
   assertions. Keep the synthetic assertion tests as negative controls.
5. Expand comparison/aggregation checks for coordinates, source alignment,
   weighting and temporal metadata according to the agreed schema.
6. Record real results and failures, run in CI, summarize for the presentation,
   and obtain independent verification before moving 01A-83 to To Verify.

No YouTrack exit criteria are marked complete by synthetic preparation alone.
NASA POWER is not needed for this phase.
