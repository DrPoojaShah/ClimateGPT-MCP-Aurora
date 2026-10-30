# 01A-168 — Harder Cross-Source Evaluation Questions

## Purpose

Expand the ClimateGPT evaluation bank with harder questions that require
evidence from both Global Solar Atlas (GSA) and NASA POWER while preserving
the different meaning, units, provenance, and temporal basis of each source.

## Changes

Added 15 new cross-source questions:

- B263-B277
- Category F
- Difficulty: challenging
- All reviewed and accepted
- All mapped to a best-fit persona and application family
- All have deterministic answer specifications
- All have computed expected answers
- All have key-facts checklists

The question bank increased from 262 to 277 questions.

Cross-source Category F increased from 12 to 27 questions.

The combined F/G checklist evaluation scope increased from 54 to 69 questions.

## Cross-source coverage

The new questions include:

- two-location GSA PVOUT plus NASA POWER irradiance comparisons
- GSA PVOUT plus cloud amount
- GSA PVOUT plus temperature
- GSA PVOUT plus precipitation
- historical-period comparisons alongside long-term GSA evidence
- clear-sky irradiance comparisons
- three-location rankings
- monthly seasonal-cycle comparisons
- single-day NASA POWER evidence alongside long-term GSA PVOUT
- GSA NoData handling for Reykjavik
- cases where rankings differ between the two sources

The evaluation explicitly keeps GSA PVOUT and NASA POWER variables separate.
PVOUT is not subtracted from or treated as equivalent to irradiance,
temperature, precipitation, or cloud amount. NASA POWER is also not treated
as independent validation of GSA.

## Existing rows without answer specifications

Fourteen pre-existing questions still do not have deterministic answer
specifications.

These rows are documented in:

`missing_answer_spec_disposition.csv`

Each is explicitly excluded with a reason, including underspecified
locations, unspecified historical periods, relative-date wording, or
decision questions requiring data outside the served ClimateGPT sources.

No new 01A-168 question is missing an answer specification.

## Ground-truth computation

Ground truth was recomputed using:

- GSA version: `gsa-v2.2.68-2026-05-06`
- NASA POWER version:
  `nasa-power-daily-20261021-r20261024T061501681212Z`

Result:

- calculated: 263
- failed: 0
- without answer_spec: 14

All 15 new B263-B277 questions computed successfully with zero answer errors.

## Evaluation checklists

After 01A-168:

- 84 key-facts checklists
- 415 checklist items

The new checklists verify numerical ground truth and important interpretation
boundaries including:

- source-specific units
- source-specific temporal meaning
- no cross-unit arithmetic
- no unsupported causal claims
- no false independent-validation claims
- preservation of Reykjavik GSA NoData
- correct handling of ties and source-ranking disagreement

## Persona and bank validation

`check_01A_156_personas_and_bank.py`:

- 12 of 12 checks passed
- 277 questions
- 277 unique IDs
- 277 persona/application mappings
- 0 repeated question wordings
- 18.1% deliberately unsupported questions
- original 161 mappings unchanged
- expected-status mapping consistent

## Test status

`git diff --check` passes.

Repository CI passes after the verifier fixes. The `team-aurora/local-ci`
check completed successfully with flake8, black, and pytest passing.

The F/G count assertion in `tests/unit/test_acceptable_answer.py` was updated
from 54 to 69 to reflect the 15 new Category F questions.

## Exit-criteria status

- At least 15 harder cross-source questions: complete
- Both GSA and NASA POWER required by new questions: complete
- Expected statuses and deterministic answer specifications: complete
- Ground-truth expected answers computed: complete
- Key-facts checklists added: complete
- Persona/application mappings added: complete
- Existing rows without answer specifications dispositioned: complete
- Persona/question-bank validation: pass
- Final repository CI: pending PR checks
- Independent verifier review: pending
