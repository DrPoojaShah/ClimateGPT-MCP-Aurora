# 01A-132 - Requirements-to-test traceability matrix

| | |
|---|---|
| User story | 01A-130 - Establish the Detailed Testing Methodology and Sprint 4 End-to-End Test Plan |
| Task | 01A-132 - Build the Requirements-to-Test Traceability Matrix |
| Owner | Pooja Shah |
| Reviewer | John Matthew Kope (verified on PR #71, 8 October 2026) |
| Depends on | 01A-131 (testing practices research) |
| Feeds | 01A-133 (methodology), 01A-134 (test cases), 01A-135 (negative tests), 01A-136 (execution), 01A-137 (Sprint 4 plan) |
| Built on | 2026-10-08, `main` at `4d95c86` |
| Matrix | `traceability_matrix.csv` (116 rows, 96 requirements) |

## 1. Purpose

The matrix links every requirement to the test that proves it. It shows which
requirements are already tested, which tests must be written in Sprint 3, and
which checks belong to the Sprint 4 end-to-end campaign.

## 2. Where the requirements come from

| Source | IDs | Count |
|---|---|---|
| Consumer and output requirements (`docs/requirements/01A-74-consumer-output-requirements.md`) | `R-U`, `R-S`, `R-T`, `R-P`, `R-A`, `R-G`, `R-X`, `R-W`, `R-L`, `R-N`, `R-M`, `R-F` | 75 |
| Sprint 2 task exit criteria for the data update workflows (01A-93, 01A-98, 01A-99) | `UPD-N1`, `UPD-N2`, `UPD-G1`, `UPD-G2` | 4 |
| Partner feedback of 6 October 2026 | `PF-1` to `PF-4` | 4 |
| Sprint 3 acceptance criteria for new capabilities (stories 01A-108, 01A-112, 01A-126) | `AC-US2-1`, `AC-US3-2`, `AC-US6-2`, `AC-US6-3` | 4 |
| Sprint 3 decisions: bounded NASA POWER scope (01A-107) and workflow configuration (01A-109) | `SCOPE-1` to `SCOPE-3`, `CFG-1`, `CFG-2` | 5 |
| Bounded MCP tool set, ADR-0003 (01A-114, proposed, in review) | `TOOL-1` | 1 |
| System behaviour, for the Sprint 4 end-to-end plan (01A-137) | `SYS-1` to `SYS-3` | 3 |

**Catalogue questions are test inputs, not requirements.** The column
`catalogue_questions` links each requirement to the questions that exercise
it. The catalogue has 34 questions: Q01 to Q30 are in
`docs/limitations/evidence/Usecases_updated.csv` and Q31 to Q34 are in
`docs/use_cases/gsa_use_case_fitness_assessment.md`. All 34 are linked.

**Sprint 1 requirements have no separate rows.** They are in the Sprint 1
report, not in the repository. They were refined into the 75 requirements of
01A-74 in Sprint 2 and are traced through those. The Sprint 1 report is in
the team SharePoint folder and is not in this repository.

## 3. Test levels

The levels are the four adopted in the testing research (01A-131, section 2),
plus a label for the Sprint 3 rehearsal.

| Level | What it tests | Where it runs | Evidence |
|---|---|---|---|
| Unit | One module with synthetic inputs | `tests/unit` | CI run |
| Component integration | Two or more modules on real or realistic data | `tests/integration`; server-against-pipeline checks | Recorded local or VM run (`tests/integration` is not in CI) |
| System | The MCP server over stdio, as a client sees it | `tests/mcp` | CI run |
| Acceptance rehearsal | Catalogue questions sent through ClimateGPT in Sprint 3 | ClimateGPT endpoint (01A-119, 01A-121) | Question-by-question results table |
| Acceptance | Question to final answer against the Sprint 4 plan | Sprint 4 | Sprint 4 end-to-end record |

The level of a row is the highest level reached by the tests it names. The
column `negative_test` marks a test of a failure path, such as missing data,
an invalid request or a failed download.

## 4. Columns of the matrix

| Column | Meaning |
|---|---|
| `req_id`, `source`, `strength` | Requirement ID, where it comes from, and MUST / MUST NOT / SHOULD |
| `requirement` | The requirement in one line |
| `catalogue_questions` | Catalogue questions that exercise it |
| `test_id` | Test case ID: `TC-<level>-<requirement>`, with `UNIT`, `INT`, `SYS`, `REH` or `ACC` |
| `level`, `negative_test` | Test level from section 3; `yes` for a failure-path test |
| `automated_tests` | Existing pytest tests that implement the test case |
| `expected_result` | What must be observed for the test to pass |
| `execution_sprint` | 3 or 4 |
| `coverage_status` | See below |
| `partly_covered` | `yes` when the existing tests cover only part of the requirement; the gap is in `notes` |
| `evidence` | Where the result is or will be recorded |
| `notes` | Gaps, dependencies and limits |

| `coverage_status` | Meaning |
|---|---|
| `existing` | An automated test exists in the repository |
| `executed_recorded` | Run by hand in Sprint 3 with recorded evidence; not an automated CI test |
| `planned_sprint_3` | To be written and run in Sprint 3 |
| `planned_sprint_4` | Part of the Sprint 4 end-to-end campaign |
| `no_test_documented` | No test, with the reason in `notes` |

One requirement can have several rows, for example a unit test now and an
acceptance check in Sprint 4.

## 5. Result

| Coverage of the 96 requirements | Requirements |
|---|---|
| At least one existing automated test | 65 |
| ...of which the tests cover only part of the requirement | 9 |
| Executed by hand in Sprint 3 with recorded evidence | 1 |
| No test yet; test planned for Sprint 3 | 23 |
| Sprint 4 end-to-end only | 3 |
| No test, with a documented reason | 4 |

| Rows | By status | | Rows | By level |
|---|---|---|---|---|
| `existing` | 68 | | Unit | 61 |
| `executed_recorded` | 2 | | Component integration | 5 |
| `planned_sprint_3` | 31 | | System | 33 |
| `planned_sprint_4` | 11 | | Acceptance rehearsal | 2 |
| `no_test_documented` | 4 | | Acceptance | 11 |
| | | | None | 4 |

- **65 is not full coverage.** A requirement counts as having an existing
  test if any of its rows does. For nine of the 65 the existing tests cover
  only part of the requirement: `R-U2`, `R-S3`, `R-S5`, `R-S6`, `R-A4`,
  `R-G7`, `R-G10`, `R-M2` and `R-F2`. They are marked `partly_covered` and the
  missing part is in `notes`. So 56 requirements are covered in full by
  existing tests.
- **The matrix names 102 automated tests, and all 102 exist** in the
  repository. On 8 October 2026, 100 of them were run locally and passed; the
  other 2 are integration tests that need the raw GSA raster and were skipped.
- **30 rows are negative tests.**
- **101 rows are executed in Sprint 3 and 11 in Sprint 4.**

### Requirements with no test, and why

| Requirement | Reason |
|---|---|
| `R-U5` precision (SHOULD) | Full float precision is kept and documented; there is no behaviour to test |
| `R-S8` uncertainty class (SHOULD) | The field is null in all current records; it has not been assigned |
| `R-X3` independent-validation wording (MUST NOT) | A wording rule for reports and slides, not a system output. It is to be checked as a checklist item in the testing methodology (01A-133) and in the Sprint 3 report review |
| `R-L5` describe-source capability (SHOULD) | Not implemented; ADR-0003 proposes one discovery tool for both sources |

### Gaps the matrix exposed

These requirements are untested or only partly tested today. Each has a
planned Sprint 3 test.

| Requirement | Gap | Task |
|---|---|---|
| `R-P5` licence and attribution | The licence is in the records metadata block, but the MCP tools return only the record | 01A-114 design, 01A-115 |
| `R-L3` limitations list | Records have no limitations field | 01A-114 design, 01A-115 |
| `R-S2` data basis | The validator accepts records whose kind, data basis and aggregation fields disagree | 01A-145 |
| `R-S6` place names | In the ClimateGPT rehearsal, 4 of 11 first calls failed on a paraphrased place name, and one question (Q28) failed | 01A-135; rule proposed in ADR-0003 |
| `R-G5`, `R-G8`, `R-G11`, `R-T6`, `R-W9`, `R-X2` | No real tool produces comparisons or multi-period statistics yet | 01A-127, 01A-146, 01A-128, 01A-135 |
| `R-W6`, `R-X1`, `SCOPE-1`, `SCOPE-2` | The NASA POWER MCP tool does not exist yet | 01A-116, 01A-117 |
| `SCOPE-3` | The full NASA POWER load from 2001 has not been run | 01A-110 |
| `R-S3`, `R-W3` for NASA POWER | Resolution is set in the code but no test checks it | 01A-134 |
| `TOOL-1` | No test asserts the bounded tool set; the decision is still in review | 01A-114, 01A-136 |

Two further points for the Sprint 4 plan:

- **Six catalogue questions (Q03, Q14 to Q17, Q34) need GSA monthly values.**
  The processed records hold annual values only, so no tool can answer them.
- **The rehearsal showed that one run is not enough.** Tool selection varied
  between runs of the same question (01A-121, finding 3).

## 5a. Sprint 4 update (01A-203, 28 October 2026)

Section 5 is the matrix as built and verified on 8 October. Task 01A-203
brings it up to date with the work merged since, on `main` at `1f2704f`.
Sprint 4 campaign rows are not changed here: they wait for Campaign 1
(01A-171).

| Coverage of the 96 requirements | 8 Oct | 28 Oct |
|---|---|---|
| At least one existing automated test | 65 | 79 |
| ...of which the tests cover only part of the requirement | 9 | 6 |
| Executed by hand with recorded evidence | 1 | 7 |
| No test yet; test planned for Sprint 3 | 23 | 0 |
| Sprint 4 end-to-end only | 3 | 7 |
| No test, with a documented reason | 4 | 3 |

Rows: 86 `existing`, 12 `executed_recorded`, 0 `planned_sprint_3`, 15
`planned_sprint_4`, 3 `no_test_documented`. The matrix names 123 automated
tests and the check finds all of them.

**The eight `planned_sprint_3` rows are closed.** `R-G5`, `AC-US6-3`, `R-G8`,
`R-W9` and `AC-US6-2` are covered by the NASA POWER seasonal-cycle and
period-comparison tests of 01A-128 (PR #87). `R-G11` and `R-X2` are covered by
the GSA location comparison of 01A-146 (PR #83), which refuses a NASA POWER
operand, a different layer or unit, and a different temporal interpretation.
01A-203 adds two tests in `tests/unit/test_nasa_power_analysis.py`: one checks
that each side of a period comparison carries its own temporal interpretation
(`R-T6`), the other that period records state their years, statistic,
weighting, valid and missing counts and native resolution (`R-G8`, `R-W9`,
`AC-US6-2`).

**The four no-test rows.**

| Requirement | Result |
|---|---|
| `R-L5` describe-source capability | Now tested. The discovery tool exists (ADR-0003); a new test in `tests/unit/test_nasa_power_mcp_data.py` checks locations, period, unit, resolution and declined request types for both sources |
| `R-U5` precision | Reason kept: full precision is stored; answer rounding is scored by the 01A-133 tolerance rule in Campaign 1 |
| `R-S8` uncertainty class | Reason kept: still null in every GSA and NASA POWER record; a test is added when a class is assigned |
| `R-X3` independent-validation wording | Reason kept: a wording rule, not a system output. It is a rubric criterion on the cross-source cases TC-134-026 and TC-134-069 to TC-134-072, run in Campaign 1 |

**The nine partly covered requirements.**

| Requirement | Result | Why |
|---|---|---|
| `R-S3` | Fully covered | The new period test asserts NASA POWER resolution: 3600 arcsec (solar), 2250 arcsec (temperature) |
| `R-S5` | Fully covered | `outside_bounds` and `masked_in_bounds` are both asserted in CI (unit test and MCP case N-10) |
| `R-G10` | Fully covered | A real MCP comparison tool exists (01A-146); its test asserts direction, units and `within_uncertainty` |
| `R-U2` | Still partly | The optional (MAY) yearly conversion is not implemented |
| `R-S6` | Still partly | Unknown names return the place list, but there is no geocoding or candidate ranking |
| `R-A4` | Still partly | The plain-language sentence (SHOULD) is only on unsupported and error responses |
| `R-G7` | Still partly | GSA monthly values are not served by any tool |
| `R-M2` | Still partly | No raster output is produced, so the NoData declaration cannot be tested |
| `R-F2` | Still partly | The GSA update workflow writes no Parquet |

**01A-203 exit criteria (partial: the 15 `planned_sprint_4` rows wait for
Campaign 1, 01A-171).**

- [ ] No row has coverage_status planned_sprint_3 or planned_sprint_4 (0 `planned_sprint_3`; 15 `planned_sprint_4` remain)
- [x] Each of the 4 no-test rows has a test or a written reason
- [x] Each partly covered requirement re-assessed and its status explained
- [ ] Every evidence path in the matrix exists on main (all exist on this branch; true on main after merge)
- [ ] Traceability validation script passes; pull request reviewed and merged (script passes locally and on the VM)
- [ ] Verifier: Pooja Shah

## 6. How to check the matrix

From the repository root:

```bash
python scripts/validation/check_traceability_matrix.py docs/testing/01A-132-requirements-traceability/traceability_matrix.csv
```

The script confirms that all 75 requirements of 01A-74 are in the matrix,
that every automated test named in the matrix exists, that test IDs are
unique, that levels and statuses use the agreed vocabulary, and that all 34
catalogue questions are linked. It also lists the partly covered requirements. It prints the coverage summary and exits with
1 on any problem.

## 7. How to keep it current

- When a planned test is written, add its pytest name to `automated_tests`
  and change `coverage_status` to `existing`.
- When a requirement is added or changed, add or edit its rows and rerun the
  check.
- `test_id` values are stable. 01A-134 writes the detailed test case for each
  ID.
- `TOOL-1` and the notes that cite ADR-0003 depend on a decision still in
  review (pull request #70). Update them if the decision changes.

## 8. Limits

- **The mappings are a judgment.** Tests were matched to requirements by what
  their names and assertions cover. A reviewer should sample rows.
- **A named test may cover only part of a requirement.** The `notes` column
  says so where this is known, for example a rule tested on sample records
  only.
- **The matrix does not show that planned tests will pass.** It shows where a
  test is missing.

## 9. Exit criteria

| Exit criterion | Status | Evidence |
|---|---|---|
| Requirement IDs/sources recorded | Met | Columns `req_id`, `source`; section 2 |
| Mapped test IDs recorded | Met | Columns `test_id`, `automated_tests` |
| Testing level identified | Met | Column `level`; section 3, levels from 01A-131 |
| Expected evidence identified | Met | Columns `expected_result`, `evidence` |
| Sprint 3 vs Sprint 4 execution identified | Met | Column `execution_sprint` |
| Material unmapped requirements resolved or explicitly documented | Met | Section 5 |
| Independent verification completed | Met | John Matthew Kope, PR #71: checker passed, 102 tests run (182 passed, 2 skipped), 14 mappings sampled |
