# Software-testing practices for Team Aurora: research note

Task [01A-131](https://daencapstone.myjetbrains.com/youtrack/issue/01A-131) - Research Software Testing Best Practices for the Project (subtask of story 01A-130, Establish the Detailed Testing Methodology and Sprint 4 End-to-End Test Plan). Owner: Bhuvan Sri Sai Damarla. Reviewer: John Matthew Kope. Version 1.1, October 2026 (v1.1: test counts recounted on main 415c7c9, CI evidence claim corrected, 01A-121 run referenced, 8 October).

This note feeds two tasks: the requirements-to-test traceability matrix (01A-132, Pooja) and the detailed testing methodology (01A-133, Matthew). It records what we researched, which practices fit this project and which do not, and the approach we propose to adopt. It does not itself define test cases; those follow in 01A-134 and 01A-135.

## 1. What we are testing

Team Aurora's system has four parts with different testing needs:

| Part | What it is | What can go wrong | Repository today |
|---|---|---|---|
| Data pipeline | Acquires GSA archives and NASA POWER responses, validates them, writes processed records with manifests and versions | Wrong values, silent NoData-as-zero, mixed versions, undetected provider changes | `src/preprocessing/`, `src/validation/`, `src/schema/`; 504 unit tests in `tests/unit/`, 6 real-data tests in `tests/integration/`, 4 acquisition tests in `tests/test_acquire_gsa.py` |
| MCP server | Exposes the processed records through three named tools over stdio with strict argument schemas | Unknown arguments accepted, wrong status for unavailable data, text and structured output disagreeing | `src/mcp/`; 46 tests in `tests/mcp/` plus the architecture probe in `scripts/mcp_validation/` |
| ClimateGPT integration | The partner's LLM endpoint calling our tools through function calling | Authentication failure, tool never selected, wrong tool chosen, arguments hallucinated, answers that misstate what the data means | `scripts/climategpt_validation/probe.py` (01A-119, 12 offline tests) and `scripts/integration/climategpt_mcp_nl.py` (01A-121, 10 offline tests); the 01A-121 run of 7 October sent 11 catalogue questions through ClimateGPT to our MCP server, 10 of 11 correct (`docs/integration/01A-121/`), as the Sprint 3 integration-level run, not the Sprint 4 acceptance campaign |
| Error handling | Explicit, non-numeric responses for unavailable, unsupported, insufficient and failed cases | A number returned when the honest answer is "unavailable"; a stack trace leaking to the client; a secret in a log | Status and reason vocabulary in ADR 0002; `_status_response` / `_error_response` in the server; redaction tests in the CI controller |

Supporting infrastructure: the team CI controller on the aurora VM runs `tests/unit` and `tests/mcp` offline on every pull request (GitHub Actions is disabled for the organization); `tests/integration/` and `tests/test_acquire_gsa.py` are not part of the CI run (see section 4, item 4); 25 tests in `tests/ci/` cover the controller itself.

## 2. Testing levels and the test pyramid

The ISTQB Foundation Level syllabus defines four test levels: component (unit) testing of individually testable parts, component integration testing of interfaces between components, system testing of the whole system against its requirements, and acceptance testing by users or stakeholders. The levels differ in their objective, test basis, test object, typical defects and who performs them [1].

Martin Fowler's practical test pyramid adds the economic argument: many fast, isolated unit tests at the base, fewer integration tests in the middle, and few slow end-to-end tests at the top. Higher levels are more realistic but slower and harder to diagnose, so a failure should be caught at the lowest level that can see it [2].

**How this maps to Team Aurora.** The project already follows the pyramid shape without having named it:

| Level (ISTQB) | Team Aurora test object | Examples in the repository | Count today |
|---|---|---|---|
| Component (unit) | One module with synthetic inputs | Schema validation, NoData decoding, manifest checksums, versioning rules, update-workflow outcomes, ClimateGPT probe and runner logic (`tests/unit/`, `tests/test_acquire_gsa.py`) | 508 (1) |
| Component integration | Two or more modules on real or realistic data | Pipeline output validated against independent reads of the raster (`tests/integration/`); server records checked against pipeline records (`test_gsa_server_vs_pipeline.py`, counted under unit, note 1) | 6 |
| System | The MCP server over stdio, as a client sees it | `tests/mcp/` connection, GSA server, renamed-tool and probe tests; the 01A-94 architecture probe with six cases | 46 |
| Acceptance | ClimateGPT answering catalogue questions through our tools; partner review | No acceptance tests yet. The 01A-121 run of 7 October (11 catalogue questions through ClimateGPT and our MCP server, 10 of 11 correct, 1.0-2.7 s each) is the Sprint 3 integration-level rehearsal; the Sprint 4 end-to-end campaign (01A-137) is the acceptance test | 0 |

The 25 tests in `tests/ci/` test the CI controller itself and sit outside the product pyramid. Counts are from `pytest --collect-only -q` per directory at main commit 415c7c9 (8 October 2026; Python 3.12 with requirements, requirements-dev and requirements-mcp installed): `tests/unit` 504, `tests/test_acquire_gsa.py` 4, `tests/integration` 6, `tests/mcp` 46, `tests/ci` 25, 585 in total. An incomplete environment (for example Python 3.14 without the pinned pyarrow wheel) gives collection errors and lower counts.

(1) Counted where the files live. `tests/unit/test_gsa_server_vs_pipeline.py` (6 tests) checks server records against pipeline records and is component-integration by nature, but it runs with the unit suite in CI and is counted there.

The Sprint 2 limitations record already separates "proposed" from "implemented and tested" behaviour, which is the ISTQB point that the system test and the acceptance test have different bases.

## 3. Practices researched

### 3.1 Practices that apply, and how

| Practice | Source | Why it fits | How we use it |
|---|---|---|---|
| Define expected results before running the test | ISTQB test process (test analysis and design precede execution) [1] | The professor's requirement for Sprint 3 and the partner's request to explain our reasoning | Every test case in 01A-134 states input, precondition, expected outcome and evidence before implementation is judged |
| Requirements traceability | ISTQB: traceability between test basis and test cases supports coverage and impact analysis [1] | We have numbered requirements (R-G, R-T, R-W, R-N, R-X in 01A-74) and 34 catalogue questions | 01A-132 maps each material requirement and question to tests or to a documented Sprint 4 validation |
| Test pyramid | Fowler [2] | Our unit tests run in seconds offline; real-data and server tests need fixtures; ClimateGPT tests cost partner API calls | Keep most tests at unit level; one integration test per interface; a small, fixed set of end-to-end questions |
| Negative and error-path testing | ISTQB black-box techniques, syllabus section 4.2: equivalence partitioning (invalid partitions must be tested) and boundary value analysis; experience-based error guessing, section 4.4 [1] | Most of our contract is about what the system must not do: not return zero for NoData, not accept unknown arguments, not answer a dated question from a climatology | 01A-135 designs tests for every status and reason value and for every "must not" in the requirements; the existing `gsa_fault_server.py` fixture is the pattern |
| Contract tests for the tool interface | MCP Inspector documentation: tools tab lists schemas, allows calls with custom inputs and shows results; used to verify a server before connecting a client [3] | ClimateGPT sees only the tool name, description, schema and output; a contract test guards exactly that surface | Tests assert the advertised schema (`additionalProperties: false`), that text and structured content agree, and that each tool name follows the 01A-113 naming rule |
| Data validation as tests | Data-validation frameworks such as Great Expectations express checks as declarative "expectations" on columns and tables (ranges, nulls, uniqueness, row counts) and produce a validation report [5] | Our pipeline already validates physical bounds, fill values, duplicates and counts; the idea of a named, reusable expectation with a report is what we adopt | Keep the checks in plain pytest and the update workflow rather than adding the framework (see 3.2), but write each as a named expectation with the evidence it produces |
| Reproducible fixtures and parametrized cases | pytest documentation: fixtures for shared setup, `parametrize` for one test over many inputs [6] | the update-workflow tests (`tests/unit/test_nasa_power_update.py`) already use parametrization; the 01A-78 delivery snapshot is a hash-pinned fixture | Pin every real-data fixture by checksum; parametrize catalogue questions so one test runs over the whole table |
| Deterministic, offline CI | Fowler on fast and independent tests [2]; our own CI runbook | The aurora controller runs in an offline container with hash-locked dependencies | Any test that needs the network or a key is marked opt-in and excluded from the default run; the ClimateGPT probe already follows this |
| Evaluating tool calling separately from answer quality | Tool-calling evaluation guides measure whether the model selects the right tool, passes valid arguments and handles errors, before judging the final text [4] | ClimateGPT may answer well while calling the wrong tool, or call the right tool and then misstate the result | Sprint 3 and 4 question tests record three things per question: tool selected, arguments, final answer against the expected outcome |
| Secret-safe diagnostics | Our CI (01A-95) and the ClimateGPT probe | Logs and status messages reach GitHub and Teams | Failure output is redacted and bounded; tests exist for this and stay |

### 3.2 Practices considered and not adopted

| Practice | Why not now |
|---|---|
| Adopting a data-validation framework (Great Expectations, Pandera) | Our checks are already implemented and tested in plain Python; adding a framework in Sprint 3 would add a dependency to the offline CI image for no new coverage. Reconsider if the parameter set grows beyond NASA POWER. |
| Mutation testing, code-coverage targets | Useful signals but not required by the course; coverage numbers can be reported, not enforced. |
| Property-based testing (Hypothesis) | Good fit for the schema module later; out of scope for Sprint 3 because the test basis (requirements and catalogue) is still being traced. |
| LLM-as-judge scoring of answers | Our catalogue has objective expected outcomes (a value with unit, or a status with reason), so a rule-based check is clearer and reproducible. Human review covers wording. |
| Performance and load testing | The partner has not set latency or volume requirements; record the single-call latency from the probe and leave load tests to a later sprint if requested. |
| UI or browser testing | There is no user interface in scope. |

## 4. Proposed Team Aurora testing approach

1. **Four levels, named consistently** (unit, component integration, system, acceptance) in every test plan, card and report section, with the ISTQB definitions above.
2. **Expected result first.** A test case is not written until its expected outcome is stated and traced to a requirement or catalogue question.
3. **Pass/fail rules.** A numeric result passes only if value, unit and status match; a non-numeric result passes only if status and reason match. Partial aggregates must carry counts and coverage. There is no "approximately passed".
4. **Evidence.** Each test level has a defined evidence artefact: pytest output in CI for unit and system (`tests/unit` and `tests/mcp` are what the aurora controller runs); a recorded local or VM pytest run for component integration (`tests/integration/`, `tests/test_acquire_gsa.py`), because CI does not run them; probe JSON in `docs/mcp/evidence/` for the system probe; a question-by-question results table (as in `docs/integration/01A-121/`) for acceptance. Follow-up for the CI runbook: add `tests/integration/` to the controller once it runs on fixtures only, so integration evidence also comes from CI.
5. **Negative tests are first-class.** Every status (`available`, `unavailable`, `unsupported`, `insufficient_data`, `error`) and every reason value has at least one test that forces it. Example from the 01A-121 run: four of eleven questions were first rejected with `invalid_parameter` because ClimateGPT sent a paraphrased place name ("Reykjavik" instead of the catalogue name); the negative test for `invalid_parameter` must cover the paraphrase case and the retry or alias behaviour chosen for it, not only a nonsense name.
6. **Sprint boundaries.** Sprint 3 executes unit and component tests and one rehearsal run of catalogue questions against ClimateGPT; Sprint 4 executes the end-to-end campaign from user question to verified evidence. The rehearsal is reported as a rehearsal.
7. **Offline by default.** The CI run stays deterministic and offline; network tests are opt-in and record their own evidence.

## 5. Sources

[1] ISTQB, *Certified Tester Foundation Level Syllabus*, v4.0, Section 2.2 "Test Levels and Test Types" (summary at https://astqb.org/2-2-test-levels-and-test-types/).
[2] H. Vocke, "The Practical Test Pyramid," martinfowler.com, 2018. https://martinfowler.com/articles/practical-test-pyramid.html
[3] Model Context Protocol, "Inspector" (tools documentation). https://modelcontextprotocol.io/docs/tools/inspector
[4] EvalScope, "A Guide to Agent Tool Calling Evaluation." https://evalscope.readthedocs.io/en/latest/best_practice/general_fc.html
[5] Great Expectations documentation and overview. https://docs.greatexpectations.io/
[6] pytest documentation: "How to use fixtures" and "How to parametrize fixtures and test functions." https://docs.pytest.org/en/stable/how-to/fixtures.html , https://docs.pytest.org/en/stable/how-to/parametrize.html
[7] Team Aurora repository: `docs/mcp/01A-83-test-plan.md`, `docs/mcp/architecture-validation.md`, `docs/ci/01A-95/README.md`, `docs/requirements/01A-74-consumer-output-requirements.md`, `docs/adr/0002-generic-output-schema.md`, `docs/integration/01A-121/README.md` (ClimateGPT natural-language integration run, 7 October 2026).

## 6. Exit criteria

| Exit criterion | Where it is met |
|---|---|
| Relevant testing levels/practices researched | Sections 2 and 3 |
| Sources/notes retained for report use | Section 5; this file |
| Applicable practices distinguished from irrelevant ones | Sections 3.1 and 3.2 |
| Team-specific approach summarized | Section 4 |
| Independent review completed | Reviewer checklist below |

## 7. Reviewer checklist (Matthew)

- [ ] Test counts in Sections 1 and 2 match `pytest --collect-only -q` per directory on main (585 collected at commit 415c7c9 on 8 October 2026: `tests/unit` 504, `tests/test_acquire_gsa.py` 4, `tests/integration` 6, `tests/mcp` 46, `tests/ci` 25).
- [ ] The four levels in Section 2 match the ISTQB definitions in source [1].
- [ ] Nothing in Section 3.1 contradicts the CI runbook (`docs/ci/01A-95/README.md`) or the 01A-83 test plan.
- [ ] Section 4 is specific enough for 01A-132 and 01A-133 to build on without re-deciding anything.
