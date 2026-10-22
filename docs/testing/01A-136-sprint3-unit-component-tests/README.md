# 01A-136: Sprint 3 Unit and Component Test Execution

## Scope

This task executes and records developer-level unit and component tests for the
implemented Sprint 3 NASA POWER, Global Solar Atlas, MCP, validation and
analysis scope.

This is not comprehensive Sprint 4 end-to-end validation. It does not replace
the planned ClimateGPT evaluation campaign, open-ended answer judging or
failure-cause analysis.

Manual tests were executed on the Team Aurora VM against commit
`452c3b5f6a1e2101c13ed5bf6d070fdc052b2356` using Python 3.14.4. The supported VM CI environment uses Python 3.12.

## Result summary

| Outcome | Count |
|---|---:|
| Passed tests | 856 |
| Skipped tests | 8 |
| Blocked product tests | 0 |
| Remaining implemented-code failures | 0 |
| Defects found and fixed in this branch | 1 |

The counts above avoid double-counting targeted suites that were later included
in the full regression run.

The supported Python 3.12 CI result includes the passing Parquet test. The
manual Python 3.14 run produced 851 unit/MCP passes, two skips and one
non-executed PyArrow test. Four acquisition tests also passed, and six
opt-in real-data integration tests were skipped.

## Executed areas

- Formal 01A-134 catalogue validation.
- Requirements traceability validation.
- Negative and error-handling behavior.
- NASA POWER update, store and MCP behavior.
- Published NASA POWER store integrity.
- GSA retrieval, comparisons and response contracts.
- Real stdio MCP behavior.
- Location, seasonal and historical analysis metrics.
- Independent scientific calculation.
- Full unit/MCP regression.
- Acquisition and opt-in integration tests.
- Formatting and critical lint checks.

Detailed expected-versus-actual results are in
`execution_results.csv`. Raw evidence is retained in
`docs/testing/01A-136-evidence/`.

## Negative and boundary coverage

The executed tests include:

- canonical, shortened, misspelled and unknown geographies;
- invalid MCP arguments and unknown tools;
- unsupported parameters and temporal resolutions;
- unavailable GSA NoData;
- insufficient analysis data;
- NASA timeout, HTTP error, rate-limit and update-failure simulations;
- malformed and duplicate records;
- missing source files;
- source-specific unit and temporal-meaning preservation; and
- status/reason and null-value behavior.

The negative suites use mocks, temporary files and controlled stdio servers.
They do not call the live NASA POWER or ClimateGPT services.

## Defect found and corrected

The first traceability validation failed because two matrix rows referenced
tests that had been renamed by later work.

Updated references:

- `test_mcp_server_registers_gsa_tools_with_closed_schemas` became
  `test_mcp_server_registers_bounded_tools_with_closed_schemas`.
- `test_grade_passes_when_tool_succeeds_and_value_reported` was replaced with
  `test_evidence_has_config_and_per_run_fields_and_no_key`.

The three referenced tests then passed, and the traceability validator passed
on rerun. The initial failure was not hidden.

## Independent scientific verification

The Fairfax and Richmond GSA records were read directly from the hash-pinned
record snapshot without calling MCP or the analysis implementation.

- Fairfax: 4.010000228881836 kWh/kWp/day
- Richmond: 4.136000156402588 kWh/kWp/day
- Fairfax minus Richmond: -0.12599992752075195 kWh/kWp/day
- Relative difference: -3.0464%
- Five-percent uncertainty threshold: 0.20680000782012942
- Classification: within uncertainty

The values, units, available status and `long_term_climatology` interpretation
all matched the expected contract.

## Environment limitations and deferred work

`test_parquet_has_typed_nulls_and_same_records` passed in the supported
Python 3.12 `team-aurora/local-ci` environment with `pyarrow==21.0.0` at
commit `6ce2f66`. The separate manual Python 3.14.4 environment lacked
PyArrow, so its initial failure and exclusion rerun are retained only as
environment diagnostics. This is not a product blocker.

Six real-data integration tests were skipped because their opt-in external-data
prerequisites were not enabled. Sprint 4 end-to-end ClimateGPT evaluation is
also deferred by design.

The traceability validator reports four requirements with no test documented,
eight requirements still planned for Sprint 3 pending 01A-128, eight
requirements planned for Sprint 4, and nine requirements whose existing
tests cover only part of the requirement. These remain visible in the
traceability output and are not counted as Sprint 3 passes.

## Exit criteria

| Exit criterion | Status |
|---|---|
| Unit/component tests executed for implemented scope | Satisfied |
| Negative cases executed where safe and feasible | Satisfied |
| Expected and actual results recorded | Satisfied |
| Failures exposed and corrected or classified | Satisfied |
| Regression tests rerun after fixes | Satisfied |
| NASA, GSA, validation and analysis components covered | Satisfied |
| Test ID, build, verdict and evidence recorded | Satisfied |
| Representative scientific calculation independently verified | Satisfied |
| Passed, failed, skipped, environment-limited and deferred cases summarized | Satisfied |
| Source-specific units, temporal meaning, status and reason verified | Satisfied |
| Traceability validation completed and gaps identified | Satisfied |
| Work labelled as component testing, not Sprint 4 E2E | Satisfied |
| Independent teammate verification | Pending |

## Evidence

- `docs/testing/01A-136-evidence/negative-error-tests.txt`
- `docs/testing/01A-136-evidence/nasa-power-tests.txt`
- `docs/testing/01A-136-evidence/nasa-power-store-validation.json`
- `docs/testing/01A-136-evidence/gsa-mcp-tests.txt`
- `docs/testing/01A-136-evidence/analysis-metrics-validation/`
- `docs/testing/01A-136-evidence/independent-scientific-calculation.json`
- `docs/testing/01A-136-evidence/full-unit-mcp-regression.txt`
- `docs/testing/01A-136-evidence/full-unit-mcp-rerun-excluding-blocked-pyarrow.txt` (retained Python 3.14 diagnostic)
- `docs/testing/01A-136-evidence/pyarrow-ci-verification.json`
- `docs/testing/01A-136-evidence/acquisition-integration-tests.txt`
- `docs/testing/01A-136-evidence/test-catalogue-validation.txt`
- `docs/testing/01A-136-evidence/traceability-validation.txt`
- `docs/testing/01A-136-evidence/pre-commit.txt`
- `docs/testing/01A-136-evidence/critical-lint.txt`
