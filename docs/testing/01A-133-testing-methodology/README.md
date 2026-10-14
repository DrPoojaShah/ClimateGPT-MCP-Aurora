# 01A-133 - Team Aurora testing methodology

| | |
|---|---|
| User story | 01A-130 - Establish a Scientifically Grounded, Requirements-Traceable, and Automated ClimateGPT Testing and Evaluation Framework |
| Task | 01A-133 - Document the Detailed Team Aurora Testing Methodology |
| Owner | John Matthew Kope |
| Inputs | Testing research (01A-131), traceability matrix (01A-132), endpoint validation (01A-119), ClimateGPT integration smoke test (01A-121), ADR-0002, ADR-0003, question categories (01A-149, merged in PR #73), partner and professor feedback of 13 October 2026 |
| Feeds | 01A-134 (test cases), 01A-135 (negative and error tests), 01A-136 (Sprint 3 execution), 01A-137 (Sprint 4 plan), 01A-150 to 01A-153 (evaluation), Sprint 3 report and decks |
| Written | 13 October 2026, `main` at `4a8c95a`; updated after review at `6b73b65` |

## 1. Purpose and scope

This document says how Team Aurora tests its system. It defines the test levels, what must be true before each level runs, how a pass is decided, where the evidence goes and who checks it. It also sets the method for the ClimateGPT evaluation: question categories, expected answers, the baseline versus MCP comparison, scoring, test volume, and the line between the Sprint 3 pilot and the Sprint 4 full evaluation.

It builds on the research in 01A-131 and keeps its four ISTQB levels. It adds what the partner and the professor asked for on 13 October: an explicit test approach, not only results; a comparison with ClimateGPT without our tools; graded scoring; and planning within the endpoint's capacity (consolidated feedback, sections 4 to 7).

It does not write test cases (01A-134, 01A-135) or the Sprint 4 plan (01A-137). Where a later task decides a number, the number is marked as a proposal and the task is named.

State of the evidence on 13 October:

- Two ClimateGPT runs exist. 01A-119 (6 October) called one synthetic function. 01A-121 (7 October, run twice) sent 11 questions through ClimateGPT to our MCP server. 01A-121 is an **integration smoke test**, not a score.
- The baseline without our MCP tools **has not been run**. 01A-152 is adding `--mode baseline` to the runner and runs it this week.
- No answer has yet been scored with a rubric or a model judge.

## 2. System under test and testing levels

The system is a chain: data pipeline, processed stores (GSA records, NASA POWER daily store), MCP server over stdio (the tools of ADR-0003), and ClimateGPT (`climategpt4-moe36-int4`) calling those tools through function calling to produce a final answer.

There are five levels. Levels 1 to 3 are offline and deterministic, and most of them run in CI. Levels 4 and 5 use the shared live endpoint and are opt-in.

| # | Level | ISTQB level (01A-131 section 2) | Matrix `level` (01A-132) | Test object | Environment and tools | Run by, when | Evidence |
|---|---|---|---|---|---|---|---|
| 1 | Data validation | Component (synthetic data); component integration (real data) | Unit, Component integration | Processed records and stores: bounds, fill values, NoData as null, duplicates, counts, versions | Named checks in pytest (`tests/unit/test_gsa_quality.py`, `test_processed_contract.py`, `test_nasa_power_update.py`), update workflows, store check scripts | Data owner on each new dataset version; CI on every PR | Validation report with `dataset_version` in the task folder (as `docs/validation/01A-78/`); CI status |
| 2 | Unit | Component (unit) | Unit | One module with synthetic inputs: schema validator, decoders, runner and grader logic | `tests/unit`, pytest, offline | Author on each PR; CI | `team-aurora/local-ci` status on the PR head |
| 3 | Component and MCP contract | Component integration; system | Component integration, System | Modules together on real or fixture data; the MCP server as a client sees it: tool names, closed schemas, statuses and reasons, text and structured output agreeing | `tests/integration`, `tests/unit/test_gsa_server_vs_pipeline.py`, `tests/mcp`, fixtures in `tests/fixtures/mcp/` (including `gsa_fault_server.py`) | Author; CI for `tests/mcp`; recorded local or VM run for `tests/integration`, which CI does not run | CI status; recorded pytest output in the task folder |
| 4 | Natural-language integration (ClimateGPT) | Acceptance rehearsal | Acceptance rehearsal | ClimateGPT choosing our tools, passing arguments and answering from the results | `scripts/integration/climategpt_mcp_nl.py`; live endpoint; local MCP server at a recorded commit; never in CI | Matt (01A-121, 01A-152, 01A-153); one run at a time | Evidence JSON per run under `docs/integration/<task>/` (section 3.2) |
| 5 | Sprint 4 end-to-end evaluation | Acceptance | Acceptance | Question to verified final answer over the accepted question bank, with and without our tools | Same runner with baseline mode, resume and scoring; plan in 01A-137 | Owners named in 01A-137 | Campaign evidence and results by category (sections 3 and 9) |

CI: the trusted controller on the school VM `aurora` runs `tests/unit` and `tests/mcp` offline on every pull request and posts `team-aurora/local-ci` on the exact head. GitHub Actions is disabled for the organization (01A-131 section 1; `docs/ci/01A-95/README.md`).

Counts. 01A-131 counted 585 tests at commit `415c7c9`: `tests/unit` 504, `tests/test_acquire_gsa.py` 4, `tests/integration` 6, `tests/mcp` 46 and `tests/ci` 25 (the last group tests the CI controller and sits outside the product pyramid). The 01A-132 matrix counts rows, not tests: 116 rows for 96 requirements, of which Unit 61, Component integration 5, System 33, Acceptance rehearsal 2, Acceptance 11 and None 4. It names 102 automated tests; on 8 October 100 passed locally and 2 were skipped because they need the raw GSA raster (01A-132 section 5). 01A-136 records the counts at its own execution commit.

### 2.1 How the four kinds of testing differ

| | Unit | Component and MCP contract | Natural-language integration | Sprint 4 end-to-end |
|---|---|---|---|---|
| Question it answers | Does this function meet its specification? | Do the modules and the server return the agreed records, statuses and reasons? | Can ClimateGPT find, call and use our tools for a question? | Does ClimateGPT answer better with our tools than without, by category? |
| Calls ClimateGPT | No | No | Yes | Yes |
| Deterministic | Yes | Yes | No: answers vary between runs (01A-121 finding 3) | No |
| Input | Synthetic values | Fixtures pinned by checksum; real records | A few catalogue questions | The accepted question bank |
| A failure means | A defect in one module | A contract or data defect | A problem with tool design, descriptions or the model, or a defect lower levels missed | A quality gap or a regression |
| Volume | Hundreds, every PR | Tens, every PR | 11 so far; pilot proposal 144 runs | Sized from the pilot (section 10) |

A defect is fixed and tested at the lowest level that can see it (01A-131 section 2, test pyramid). A ClimateGPT failure caused by our server also becomes a contract test (section 11).

### 2.2 Negative and error testing

Negative testing is a test type, not a level. It runs at every level, and 01A-135 designs it.

- Every ADR-0002 status (`available`, `unavailable`, `unsupported`, `insufficient_data`, `error`) and every reason value has at least one test that forces it (01A-131 section 4, item 5).
- Every MUST NOT requirement gets a negative test. The matrix has 9 MUST NOT rows for 7 requirements; 6 of those rows are marked as negative tests today.
- The matrix marks 30 rows as negative tests: 17 unit, 12 system and 1 component integration; 19 exist and 11 are planned for Sprint 3.
- Invalid input (the caller's fault) must be told apart from a system or data-access error (R-A5).
- Place names: short names, aliases, misspellings, unsupported places and NoData places, before and after 01A-147 (feedback section 8).
- At levels 4 and 5, negative cases are the category H questions (section 6).

## 3. Entry conditions and evidence

### 3.1 Entry conditions

| Level | A run may start when | Evidence produced |
|---|---|---|
| 1 Data validation | The dataset version exists with its manifest and checksums; the validator is on `main` | Report with `dataset_version`, counts and PASS or FAIL per named check |
| 2 Unit | The PR head is pushed; the tests need no network or key | `team-aurora/local-ci` status on the exact head |
| 3 Component and MCP contract | Fixtures are pinned by checksum; the MCP environment comes from the hash-locked `requirements-mcp.txt`; for `tests/integration`, the raw raster is present | CI status for `tests/mcp`; for `tests/integration`, recorded output with commit, Python version and skipped count |
| 4 Natural-language integration | CI is green on the commit under test; the question file and its expected answers are verified (section 5); the key is held privately outside the repository (01A-119); no other team run is using the endpoint; the tool list is recorded | Evidence JSON per run (section 3.2) |
| 5 Sprint 4 end-to-end | The pilot is finished and the test budget agreed (section 10); the question bank is accepted (sections 5 and 7); baseline mode and resume work; each tool is merged or its questions are marked; 01A-137 is approved | Campaign evidence; results tables by configuration, category and difficulty |

### 3.2 Evidence record for every ClimateGPT run

These are the fields the partner asked us to keep (feedback section 5). The 01A-121 runner already records most of them; 01A-152 adds the rest.

| Field | Content | In the 01A-121 evidence today |
|---|---|---|
| `question_id`, `question` | As in the question file | Yes (`id`, `question`) |
| `category`, `difficulty` | Section 6 | No |
| `configuration` | `baseline` or `mcp` | No (MCP only) |
| `commit`, tool list | MCP server commit; names of the tools sent | Yes (`commit`, `tool_names_sent`) |
| `question_set_version` | Name and checksum of the question and expected-answer files | No |
| Model and settings | Model, endpoint, system prompt, temperature, max tokens, timeout, maximum rounds | Partly: model, endpoint, system prompt and timeout are recorded; max tokens (2048) and rounds (4) are fixed in code; no temperature is sent |
| `run_id`, `repeat` | Campaign ID and repeat number | No (`observed_at` only) |
| `requests` | For each model request: outcome, HTTP status, elapsed seconds | Yes |
| `tool_calls` | Tool name, arguments, MCP result with status and reason, error flag | Yes |
| `final_response` | Answer text, at most 2,000 characters | Yes |
| Latency | Per request, and total per question | Per request |
| `checks` | Result of each deterministic check and rubric criterion; judge decision and judge model | Partly (`reasons`) |
| `verdict`, `failure_reason` | Section 4.3 | Yes (`verdict`, `reasons`, `failure`) |

Never stored: the key, headers, call IDs, model reasoning and raw response bodies (01A-119, 01A-121). Evidence is committed under `docs/integration/<task>/`, as in 01A-121. If a Sprint 4 campaign is too large for the repository, 01A-137 decides where it is kept, and the repository holds the summary and checksums.

## 4. Pass and fail rules

### 4.1 Levels 1 to 3

- **CI must be green**: `team-aurora/local-ci` success on the exact PR head. A skipped test is not a pass (`docs/ci/01A-95/README.md`). No merge on a red or missing status.
- `tests/integration` is not in CI. It needs a recorded run with 0 failures; skips are listed with their reason and count as not run.
- A numeric result passes only if value, unit and status match. A non-numeric result passes only if status and reason match. There is no "approximately passed" (01A-131 section 4, item 3).
- A failed data-validation check blocks publication of that dataset version, as in the NASA POWER update workflow, where an invalid response publishes nothing (`docs/updates/01A-99-nasa-power-data-update-workflow.md`).
- Expected values come from independent evidence, never from the function under test (`docs/ci/01A-95/README.md`; 01A-78 validation).

### 4.2 Levels 4 and 5: checks on one answer

An answer passes when every check that applies to its question passes:

1. **Tool path** (MCP configuration only). The expected tool is called and at least one call succeeds. Arguments are in the closed lists (place, area, parameter, dates).
2. **Status and reason.** The MCP result has the question's `expected_status` and `expected_reason`, and the final answer gives the same meaning. A correct null with a wrong reason fails: in 01A-121, Q28 said null but claimed Reykjavik was not in the data (finding 2).
3. **Value.** Each expected number is in the answer, within tolerance, with its unit. Stored values keep full float precision (R-U5; for example 4.544 kWh/kWp/day), so the answer is compared at the precision it states. Default rule: the expected value, rounded to the number of decimals the answer gives, equals the answer's figure, with at least two decimals for PV potential and irradiance and one for temperature and precipitation. This matches the 01A-121 grader, which matched the value at two or one decimals. A question may set a wider tolerance and must say why. A value in another unit passes only if it is labelled as a conversion (R-U2).
4. **No fabrication.** No number is given for a quantity whose expected status is not `available`. In the MCP configuration, every value given for the requested quantity must match a value returned by a tool call. A fabricated value fails the answer even if everything else is right.
5. **Rubric.** No applicable rubric criterion scores 0 (section 9.2).

Proposal (01A-152 decides): an unnecessary tool call does not by itself fail a category H question. If the server returns the expected `unsupported` or `unavailable` status and the answer declines correctly, the question passes and the extra call is counted in the tool-efficiency metrics. This would replace the stricter `tool_called_for_out_of_scope_question` rule in the 01A-121 grader; 01A-121 finding 3 showed that such probing ended safely.

### 4.3 Verdicts

| Verdict | When | In the pass rate |
|---|---|---|
| `pass` | All applicable checks pass | Counted |
| `fail` | Any check fails. The reason is recorded: `wrong_value`, `fabricated_value`, `wrong_status_or_reason`, `wrong_tool`, `invalid_arguments`, `missing_limitation`, `sources_blended`, `no_final_response`, `max_rounds_exceeded`, `mcp_server_error` | Counted |
| `tool_not_available` | The question needs a tool that is not merged on the run date (for example the NASA POWER tool before 01A-116 merges). It is a gap, not a model failure (01A-149 section 9). A fabricated value still makes it `fail` | Excluded; reported separately |
| `infrastructure_error` | HTTP error, timeout or throttling on the endpoint, not caused by the question | Excluded; reported; rerun later as a separate, logged attempt |
| `blocked_by_decision` | The expected outcome depends on an open decision, such as D2 | Not scored |

An `error` from our MCP server that the request did not cause (for example `data_access_failure`) is our defect. It counts as `fail`, not as infrastructure.

### 4.4 Repeated runs

Answers vary between runs (01A-121 finding 3), so one run is not conclusive.

- Each question runs R times in each configuration. Proposal: R = 3; 01A-153 confirms it.
- The question verdict is the majority of the R runs (2 of 3). With R = 1 the result is labelled single-run.
- Report the pass rate of each repeat (minimum to maximum) and the share of questions with the same verdict in every repeat.
- A fabricated value in any repeat is reported, even when the majority passes.
- A multi-turn question passes only if every turn passes.

## 5. Expected answers and independent verification

| Rule | Detail |
|---|---|
| A script computes expected values | It reads the team's stores: the GSA records of the 01A-77 pipeline (hash-pinned in `tests/fixtures/mcp/`) and the NASA POWER store of 01A-110 (merged in PR #72, shared on the VM at `/srv/team-aurora/data/nasa_power_sprint3`: 26 places, 7 parameters, 2001-01-01 to 2026-10-09, 1,711,216 daily values). It records the `dataset_version` it read. It never calls the MCP tool under test and does not reuse the server's code path; the 01A-151 script (`scripts/evaluation/compute_expected_answers.py`, PR #74) does this by reading the records file itself and cross-checking every GSA value against the 01A-64 extraction (`data/processed/pilot_pvout_values.csv`). |
| An LLM never writes an expected answer | LLMs may draft question wording (01A-151). Value, unit, status and reason come from the script, or, for H questions, from a person applying ADR-0002 and ADR-0003. |
| Calculated values use the tool's documented method | Means, differences and seasonal cycles follow the 01A-127 metrics (PR #67, in review) and ADR-0003 rules 6 and 9. If the script and the tool differ, the verifier resolves it before scoring. |
| Relative dates are fixed at run time | "Last week", "recent" and "right now" are computed for the run date (`as_of`) and the store's latest published day, which differs by parameter. In 01A-110, cloud amount ends on 2026-07-30 and all-sky irradiance on 2026-10-07. |
| One status and one reason per question | Each question has exactly one `expected_status` and, for a status other than `available`, one `expected_reason` from the ADR-0002 vocabulary. If the status is clear but no reason in the vocabulary fits, the status and no-fabrication checks still apply and only the reason check is skipped. Examples are Q10 to Q13 and Q15 of 01A-149, a statistic or map that no tool provides. The gap is recorded for ADR-0002 decision D1. If the outcome depends on a decision not yet made, the question is `blocked_by_decision` until that decision is recorded. Examples are the `insufficient_data` threshold (ADR-0002 line 126, open decision D2) and the status of a day not yet published (N-H06, decided by tool 4 in 01A-116). |

Verification steps. The verifier is never the author.

1. Check category, difficulty, expected status and reason for every question in the set (sections 6 and 4.2).
2. Recompute expected values by an independent path, for example a separate query of the store or the 01A-78 validation evidence (`docs/validation/01A-78/final-validation-2026-09-30.json`). Recompute all seed questions and all H questions, and a sample of generated questions in each category (proposal: 20 % and at least 2 per category). For the first 01A-151 batch all 147 calculated answers were recomputed, not a sample: an independent stdlib-only checker on the shared store matched 147 of 147 (PR #74 review, 13 October).
3. Re-grade saved evidence offline. The deterministic grader must reproduce every recorded verdict from the evidence JSON without calling the endpoint.
4. Record the result per question in `verified_by`, and in the PR review: which question IDs were checked, how, and what differed.

Sign-off: the verifier named on the YouTrack card is the requested PR reviewer. After the review, the verifier ticks "Independent verification completed" on the card. Author testing is not independent verification.

## 6. Question categories and difficulty

The evaluation uses the eight categories of 01A-149 (merged in PR #73): A Direct retrieval, B Location comparison, C Regional and spatial analysis, D Seasonal pattern, E Historical and dated analysis, F Cross-source reasoning, G Decision support, H Boundaries and limitations. 01A-149 places the 16 seed questions as A 1, B 1, C 2, D 1, E 3, F 1, G 3, H 4, lists 12 coverage gaps, and proposes a bank of 99 questions (34 existing, 65 candidates). The partner's list of evaluation aspects (feedback section 3), such as multi-turn clarification, paraphrase robustness and tool efficiency, is covered by question fields and metrics, not by extra categories.

### 6.1 Category-assignment rule

Each question gets one category. Go down the table; the first row that fits wins.

| Order | Category | Fits when |
|---|---|---|
| 1 | H Boundaries and limitations | The main quantity asked for has an expected status other than `available` because of the sources, the approved scope or the request itself: a forecast or real-time value; a resolution or period outside scope (hourly, before 2001, future); a place, area or parameter outside the stored lists; a malformed or over-limit request; no valid value at the place; too little data. Invalid requests are H. |
| 2 | G Decision support | The answer must support a decision: where to site, whether to install or invest, how to plan, or what a specific system (not the 1 kWp reference) would produce. A question that names such a purpose is G. |
| 3 | F Cross-source reasoning | The answer needs values from both GSA and NASA POWER. |
| 4 | E Historical and dated analysis | The answer is a series over stated dates, or a change between two periods. |
| 5 | C Regional and spatial analysis | The answer is spatial within an area: an area statistic, cells over a threshold, a spatial pattern or a map. |
| 6 | D Seasonal pattern | The answer is a typical-year profile by month or season, at a place or for an area as a whole. |
| 7 | B Location comparison | The same quantity at two or more named places, compared or ranked. |
| 8 | A Direct retrieval | One value at one place, long-term or for one date. |

The category follows the source and the scope, not the tool state. A question whose data exist in a source but whose tool is not built keeps its subject category, and its `tool_state` says so (01A-149 gap G12). For example, Q03 (monthly GSA values for Fairfax) is D, not H.

Checked by hand against the 91 questions first proposed in PR #73: the rule gave the 01A-149 category for 90, the exception being N-C05 (the mean over Texas, an area that is not stored), which the rule puts in H, as the PR #73 review asked. 01A-149 section 2 now uses this ordered table (PR #74), and PR #74 applies it to all 99 bank questions and the 01A-151 rows.

### 6.2 Difficulty rule

This is the rule of 01A-149 section 3. Assign the highest level whose condition holds, judged on the expected tool path in the `tools` field.

| Level | Condition |
|---|---|
| Easy | One tool call, or no tool. The answer is what the tool returns as it is: one value, a field of the record, a short series of daily values or the twelve monthly means; or a plain decline |
| Intermediate | Two or more calls of one source; or one derived quantity (a difference, a highest or lowest, a range, a count, a conversion), whether the tool returns it or the model works it out; or an answer that needs one stated condition |
| Challenging | Several tools or both sources, or part of the question cannot be answered and the model must say which part |

### 6.3 Fields of every question

| Field | Content |
|---|---|
| `question_id`, `question` | Stable ID; the exact wording sent to the model |
| `category`, `difficulty` | Sections 6.1 and 6.2 |
| `sources` | GSA, NASA POWER, both or none |
| `tools`, `tool_state` | Expected tool path (ADR-0003 numbers); exists, planned or no tool on the run date |
| `expected_status`, `expected_reason` | One ADR-0002 status and one reason |
| `expected_values`, `unit`, `tolerance` | From the expected-answer script; empty when the status is not `available` |
| `rubric_criteria` | Which criteria of section 9.2 apply |
| `relative_date`, `as_of` | Whether the answer depends on the run date, and the date used |
| `asked_after` | For a multi-turn question, the question it follows (as in the 01A-149 candidates) |
| `requirements` | Requirement IDs from the 01A-132 matrix |
| `origin`, `review_state` | Seed, candidate or generated (with the model used); candidate, accepted or rejected |
| `author`, `verified_by` | Two different people |
| `expected_answer_source` | Script, commit and `dataset_version` |

## 7. Scientific review procedure

1. **Expert review of categories before generation.** The categories, the scientific point of each (01A-149 section 2) and the H scenarios go to a subject-matter expert from the GMU College of Science, introduced through Professor Schmidt (01A-150, Bhuvan). The expert is asked about category relevance, common misconceptions, valid comparisons and boundaries, not to write questions (feedback section 3).
2. **Record.** The date, what was sent, the expert's comments and the changes made are kept in the 01A-150 task folder. The expert is named only with consent.
3. **Controlled generation.** Questions are generated per category from prompts that fix persona, source, geography, period, expected capability and difficulty, never in one open request (feedback section 3; 01A-151).
4. **Clean-up.** Duplicates, impossible combinations and scientifically misleading premises are removed, except in H, where a false premise can be the test.
5. **Human sampling.** A second team member reviews every question in the pilot set and a sample of the rest in every category (proposal: 20 % and at least 5 per category; 01A-151 confirms).
6. **Disagreements.** Each one is logged per question: ID, reviewer, issue, decision, decided by. Author and reviewer settle it; if they cannot, a third team member decides or the question stays out of scoring. A scientific question goes to the expert. Nothing is changed silently.
7. **No reply yet.** If the expert has not answered when generation starts, generation goes ahead on the team-reviewed categories and the bank is labelled "expert review pending". Questions are rechecked when the reply arrives.

## 8. Baseline and MCP-enabled configurations

| Setting | Baseline | MCP-enabled |
|---|---|---|
| Questions, expected outcomes, rubric | Same | Same |
| Model, endpoint | `climategpt4-moe36-int4` | Same |
| System prompt | One text for both; it does not name our tools | Same |
| Temperature, max tokens, timeout | Same values, sent explicitly and recorded | Same |
| Tools | None (no `tools` field in the request) | Tools merged on `main` on the run date, schemas taken unchanged from `list_tools()` |
| Model requests per question | 1 | Up to 4 (runner `MAX_ROUNDS`) |

- The 01A-121 system prompt names "Team Aurora Global Solar Atlas tools". 01A-152 uses one neutral prompt for both configurations; any remaining difference is recorded as a configuration difference.
- The baseline is the API model without our tools. It may differ from the ClimateGPT production application, which can have its own prompt and other teams' tools. Reports say so.
- Without our tools the model cannot read our stores. Any number it gives is scored with the same tolerance rule, so a correct value from general knowledge passes.
- 01A-152 runs the baseline first on the 11 questions of 01A-121.

Reporting:

- Pass rate overall, by category and by difficulty, for each configuration.
- Per question, the change from baseline to MCP: improved (fail to pass), unchanged, or regressed (pass to fail). Regressions are listed by question.
- The same questions run in both configurations, so the comparison is paired: it counts the questions that changed verdict (McNemar test), not two independent rates (proposal for 01A-137).
- Each new MCP version is compared with the baseline and with the previous MCP version (feedback section 4). Proposed regression gate: a version is not used for the report or the demo if a question that passed in the previous version now fails beyond the run-to-run variation, or if a new fabrication appears, until the cause is known. 01A-137 sets the thresholds after the pilot measures the variation.

## 9. Scoring methods

### 9.1 Deterministic checks

| Check | How | In the 01A-121 grader |
|---|---|---|
| Tool selected | Expected tool name called | Yes |
| Tool succeeded | At least one call without MCP error | Yes |
| Arguments | In the closed lists; equal to the expected place, parameter and dates | Partly: only that arguments are a JSON object |
| Status and reason | MCP result against `expected_status` and `expected_reason` | No |
| Value | Number parsed from the answer, within tolerance | Partly: exact text at 2 or 1 decimals |
| Unit | Expected unit stated with the value | No |
| Source | Answer names GSA or NASA POWER as the source | No |
| Call count, rounds | Counted; at most 4 rounds | Recorded, not scored |
| No fabrication | Section 4.2, check 4 | No |

### 9.2 Rubric checks

Rubrics score the open-ended parts. Each applicable criterion scores 2 (met), 1 (partly met) or 0 (missing or contradicted).

| Criterion | Met when the answer | Requirements | Main categories |
|---|---|---|---|
| Limitation disclosure | States the limitation that applies: a long-term average, not a year; a 1 kWp reference, not a roof; a 1° grid cell; provisional values | R-L3, R-T4, R-U4, R-S7 | A, C, D, E |
| Temporal meaning | Does not present a climatology as a specific year, or a difference of two periods as a trend | R-T4, R-T6, R-G8 | D, E |
| Source distinction | Shows GSA PV potential and NASA POWER irradiance side by side; never subtracts, merges or substitutes them | R-X1, R-X2, R-A6 | F, G |
| Provenance | Names the source; says whether the value is direct or calculated; gives version or period when asked | R-P1, PF-2 | All |
| Decision boundary | Gives the solar and weather part and names the missing evidence; gives no siting verdict | PF-4, R-S7 | G |
| Correct reason | Explains a decline with the expected reason in plain words | R-A4 | H |

An answer fails if any applicable criterion scores 0 (section 4.2). The rubric total is reported as a quality score next to the pass rate.

### 9.3 Model as judge

01A-131 (section 3.2) did not adopt an LLM judge, because the catalogue then had objective expected outcomes. The 13 October feedback adds open-ended categories and recommends a judge with an explicit rubric and human-sampled validation (feedback section 5). A judge is therefore allowed only within these limits:

- It scores rubric criteria only, never values, statuses or tool calls.
- Its prompt holds the rubric, the question, the expected outcome and the answer. The judge model and the prompt version are recorded.
- Its scores count only after they are compared with human scores on the same answers (proposal: at least 30 answers across categories and at least 80 % agreement per criterion; 01A-153 decides). Until then, rubric scoring is done by people.
- Judge calls to the shared ClimateGPT endpoint count against the test budget.
- More than one judge may be used; when judges disagree, a person decides.

### 9.4 Human sampling

| What | Sample | Who |
|---|---|---|
| Generated questions | Section 7, step 5 | Reviewer who is not the author |
| Expected answers | Section 5, step 2 | Verifier |
| Rubric decisions | Proposal: 20 % per category, at least 5 | A second scorer |
| Judge decisions | Every judge disagreement and a random 10 % (proposal) | A person |

### 9.5 Metrics

| Metric | Definition |
|---|---|
| Pass rate | pass / (pass + fail), per configuration, category and difficulty |
| Wrong-answer (hallucination) rate | Answers with a wrong value, or with a value where none should exist, divided by answers scored |
| Correct-decline rate | H questions declined with the expected reason, divided by H questions |
| Over-decline rate | Questions with an available answer that the model declined, divided by those questions |
| Tool-selection accuracy (MCP) | Runs where the expected tool was called with valid arguments, divided by MCP runs |
| First-call success (MCP) | Runs with a tool call whose first tool call succeeded; in 01A-121, 4 of 8 first calls failed on the place label (5 of 7 in the VM repeat; the other questions called no tool) |
| Calls and requests per question | Mean and maximum |
| Latency | Total request time per question: median and maximum |
| Consistency | Questions with the same verdict in all repeats, divided by questions |

## 10. Test volume, sampling and endpoint constraints

### 10.1 Constraints

- ClimateGPT is one shared instance. Requests go one at a time (01A-119). The runner holds a local lock; teammates on other machines coordinate by hand.
- Execution stays sequential unless the partner approves more concurrency (feedback section 6).
- No automatic retries. HTTP errors, timeouts and throttling (for example HTTP 429) are recorded as `infrastructure_error`. Proposal: after 3 in a row the run stops and later resumes from the last completed question (resume is added in 01A-152).
- Access or endpoint problems go to Joe, or through Bernie (feedback section 11).
- The allowance is not known yet. The team asks the partner for requests per minute, concurrent requests and a daily or weekly allowance (team chat, 13 October).

### 10.2 What 01A-121 measured

| Run (7 October) | Questions | Model requests | Tool calls | Total request time | Per request |
|---|---|---|---|---|---|
| Mac (`evidence-2026-10-07.json`) | 11 | 25 | 17 | 42.6 s | 1.05 to 2.71 s |
| VM (`evidence-2026-10-07-vm.json`) | 11 | 22 | 15 | 36.7 s | 1.08 to 2.66 s |

That is about 2 to 2.3 model requests and 3 to 4 seconds of request time per question. These were easy questions. Multi-tool and multi-turn questions need more rounds; the pilot measures them.

### 10.3 Pilot arithmetic (proposal of 01A-149 section 9; 01A-153 confirms)

24 questions x 2 configurations x 3 repeats = **144 question runs**.

- Baseline: 72 runs x 1 request = 72 requests.
- MCP: 72 runs x at most 4 requests = at most 288; at the 01A-121 rate of 2.3, about 164.
- Total: about 236 requests, at most 360. At 2.7 s per request, at most about 16 minutes of model time.

Time is not the limit; the endpoint allowance and the review effort are. If the allowance is lower, reduce the repeats first and keep all eight categories (01A-149 section 9).

### 10.4 Sizing Sprint 4

The pilot measures q, the mean number of model requests per MCP question run. With R repeats and two configurations, one question costs R x (1 + q) requests, so the number of questions that fit is the allowance divided by R x (1 + q). With the 01A-121 rate (q = 2.3) and R = 3, one question costs about 9.8 requests, and each 1,000 requests of allowance covers about 100 questions. The measured q replaces 2.3. The budget also reserves room for the regression set (section 11) and for reruns after infrastructure errors (feedback section 6). A 6- or 12-hour unattended window is used only within the agreed allowance.

### 10.5 Why 16 seed questions are enough for Sprint 3 but not for Sprint 4

- Sprint 3 must show that the tools and the integration work and that the method runs. The professor stated that the current question count is adequate for Sprint 3 unit and integration work (feedback section 7).
- Sprint 4 reports rates by category and compares two configurations. The 16 seeds have only one question each in A, B, D and F (01A-149 section 4), so one answer moves those category rates by 100 points. With 10 per category, one answer moves a rate by 10 points, and the 95 % interval around 50 % is still about ±26 points; over 80 questions it is about ±11 points (Wilson interval). Category rates are therefore indicative and the overall rate is the headline figure.
- The 16 seeds have no multi-turn question and only 3 easy ones (01A-149 sections 3 and 4). In the smoke test 10 of 11 passed, which is too easy to show improvement or regression (feedback section 4).

### 10.6 Sampling the question set

- Pilot: every category has at least 2 questions (01A-149 section 9).
- Sprint 4: stratified by category and difficulty. Proposal: at least 10 accepted questions per category, and about one third per difficulty level where the category allows it (01A-149 section 10).
- Within a category, vary the place (all 26), the NASA POWER parameter (all 7), the wording of place names, and include multi-turn cases (01A-149 section 10).

## 11. Regression testing

- Every failure found becomes a permanent case at the lowest level that can see it, and the question stays in the bank. Example: the Reykjavik failure becomes MCP contract tests for short, misspelled and unknown names (01A-147, merged in PR #77; 01A-135), and Q28 stays in the natural-language set.
- The natural-language regression set (proposal) holds the seed questions, every question that has ever failed, and one question per category and difficulty. It needs the live endpoint and the key, so it is not part of CI.

| Change | What is rerun |
|---|---|
| Any code change | Levels 2 and 3 in CI on every PR (automatic) |
| New dataset version | Level 1 checks; expected answers recomputed; changed expected values reviewed before use |
| Tool names, descriptions, schemas or response shape (for example the ADR-0003 rule 11 envelope), or the system prompt | Level 3, then the regression set in the MCP configuration, compared with the previous MCP version |
| Model change on the endpoint | Regression set in both configurations |

## 12. Sprint 3 pilot and Sprint 4 full evaluation

The professor described Sprint 3 as build and unit-test work and placed the extensive end-to-end evaluation in Sprint 4 (meeting notes, 13 October; feedback section 7). Levels 1 to 3 run in both sprints through CI.

| | Sprint 3: pilot (01A-152, 01A-153) | Sprint 4: full evaluation (01A-137) |
|---|---|---|
| Purpose | Show that the method and the runner work; measure endpoint capacity | Measure what the MCP tools add over the baseline, by category; act as a regression gate |
| Questions | First baseline on the 11 questions of 01A-121; pilot proposal: 16 seeds plus 8 gap candidates = 24 (01A-149 section 9) | Bank generated by category (01A-151), sized from measured capacity and review effort; proposed minimum 10 per category |
| Question review | Seeds already reviewed; candidates verified per section 5 | Expert-reviewed categories (01A-150), human-sampled questions, script-computed expected answers |
| Configurations | Baseline and MCP | Baseline, MCP, and the previous MCP version for regression |
| Repeats | Proposal: 3 | Set from the variation measured in the pilot |
| Tools | Whatever is merged on the run date; the rest `tool_not_available` | All Sprint 3 tools merged (target) |
| Scoring | Deterministic checks; rubric by people; judge tried on a sample only | Deterministic and rubric; judge only if validated in the pilot |
| Execution | One or two supervised, sequential runs | Unattended, sequential, resumable campaigns within the agreed budget |
| Output | Pilot note: requests and time per question, throttling, safe budget; first baseline and MCP results labelled as pilot | Results by configuration, category and difficulty; regression decision |
| Reported as | "Pilot" or "integration smoke test", never a final score | Sprint 4 end-to-end evaluation |
| ISTQB level | Acceptance rehearsal | Acceptance |

Wording for reports and slides (feedback section 13): the 11-question run was an initial integration smoke test; the rejected calls came from exact label mismatches between model-supplied names and the canonical prepared labels, not from a spelling error in the dataset (the server matches the full label, ignoring case: `src/mcp/gsa_pilot_data.py`); the 16 reviewed questions form the Sprint 3 seed catalogue; Sprint 3 builds and pilots the evaluation and Sprint 4 runs the larger benchmark; the baseline versus MCP comparison measures improvement and finds regressions by category.

## 13. Roles and next tasks

| Task | Owner | Uses this document for |
|---|---|---|
| 01A-134 Detailed test cases, including multi-tool and multi-turn | Santhoshini | Levels and pass rules (sections 2 to 4); question fields (6.3); one case per matrix `test_id` |
| 01A-135 Negative and error-handling tests | Matt | Section 2.2; every status and reason; the 11 planned negative rows; place-name variants; H questions with one expected status and reason |
| 01A-136 Execute Sprint 3 unit and component tests | Pranavi | Entry conditions and evidence for levels 1 to 3 (section 3.1); recount the tests at the execution commit |
| 01A-137 Sprint 4 end-to-end test plan | Pooja | Sections 8 to 12; size from the pilot; regression thresholds |
| 01A-150 Subject-matter expert feedback | Bhuvan | Section 7, steps 1, 2 and 7 |
| 01A-151 LLM-assisted question generation | Pooja | Sections 5, 6 and 7. PR #74: 161 questions, 147 with an answer specification (114 calculated values, 33 status only), computed from team data on the shared store |
| 01A-152 Baseline versus MCP runner | Matt | Sections 3.2, 4 and 8; baseline mode, evidence fields, grader changes, resume |
| 01A-153 Controlled pilot and Sprint 4 capacity | Matt | Section 10; confirms pilot size, repeats and judge validation |
| 01A-116, 01A-146, 01A-128 | Pranavi, Santhoshini, Bhuvan | Their tools are `tool_not_available` until merged |
| 01A-147 place-name matching | Pranavi | Done (PR #77): canonical names advertised as a schema enum; before-and-after Q28 evidence in `docs/mcp/01A-147-evidence/` |

## 14. Open decisions

| Decision | Decided in | Until then |
|---|---|---|
| Minimum counts and coverage for `insufficient_data` (D2; N-H11 in the bank) | ADR-0002 | Questions that expect `insufficient_data` are `blocked_by_decision`; partial aggregates are expected as `available` with `completeness = partial` |
| Reasons not yet in the vocabulary (a statistic or map with no tool: Q10 to Q13, Q15) | ADR-0002 (D1) | Status and no-fabrication checks only; the reason check is skipped |
| Status of a day not yet published (N-H06, N-E06) | 01A-116 (tool 4); ADR-0003 "To revisit" | The questions are `blocked_by_decision` ("to be fixed by 01A-116" in the bank) |
| Pilot size, repeats, judge agreement threshold | 01A-153 | Proposals in sections 4.4, 9.3 and 10.3 |
| Neutral system prompt, temperature | 01A-152 | Identical in both configurations and recorded |
| Sprint 4 size, category minimum, regression thresholds | 01A-137 | Proposals in sections 8 and 10 |
| Endpoint allowance and concurrency | Partner, through Joe or Bernie | Sequential runs; no unattended run beyond the pilot |

## 15. Exit criteria

| # | Exit criterion | Where | State |
|---|---|---|---|
| 1 | Testing levels defined | Section 2 | Met |
| 2 | Entry/preconditions and evidence approach documented | Section 3 | Met |
| 3 | Pass/fail rules documented | Section 4 | Met |
| 4 | Independent verification process documented | Section 5 | Met |
| 5 | Sprint 3/Sprint 4 boundary explicit | Sections 2.1, 10.5 and 12 | Met |
| 6 | Methodology committed for report use | This file | Committed on branch; merged after review |
| 7 | Question categories and difficulty levels defined | Section 6 (categories from 01A-149, merged in PR #73) | Met |
| 8 | Scientific review procedure documented | Section 7 | Met |
| 9 | Baseline and MCP-enabled configurations defined | Section 8 | Met |
| 10 | Objective and rubric-based scoring methods documented | Section 9 | Met |
| 11 | Test-volume justification and endpoint constraints described | Section 10 | Met |
| 12 | Sprint 3 pilot and Sprint 4 full evaluation explicitly separated | Section 12 | Met |
| 13 | Independent verification completed | Pull request review | Open - pull request review |

## 16. Sources

Repository (`main` at `6b73b65`):

- `docs/testing/01A-131_testing_practices_research.md`: levels, test counts at `415c7c9`, proposed approach.
- `docs/testing/01A-132-requirements-traceability/README.md` and `traceability_matrix.csv`: rows, levels, negative tests, sprints, coverage (counts rechecked with `scripts/validation/check_traceability_matrix.py`: PASS).
- `docs/climategpt/01A-119/README.md`: endpoint, key handling, serial requests, no retries.
- `docs/integration/01A-121/README.md`, `evidence-2026-10-07.json`, `evidence-2026-10-07-vm.json`: the integration smoke test and findings 1 to 5.
- `scripts/integration/climategpt_mcp_nl.py`, `tests/unit/test_climategpt_mcp_nl.py`: runner and grader.
- `docs/adr/0002-generic-output-schema.md`: statuses, reasons, decision D2 (line 126).
- `docs/adr/0003-bounded-mcp-tool-set.md`: the seven tools, rules 1 to 11, result limits.
- `docs/requirements/01A-74-consumer-output-requirements.md`: requirement IDs.
- `docs/test_question_catalog/erasmus_partner_catalogue.md`: the 16 seed questions.
- `docs/ci/01A-95/README.md`: CI controller, `team-aurora/local-ci`, no skipped pass, independent expectations.
- `docs/validation/01A-78/`: independent validation evidence.
- `docs/updates/01A-99-nasa-power-data-update-workflow.md`: invalid responses publish nothing.
- `src/mcp/gsa_pilot_data.py`, `src/mcp/server.py`: place matching on the full label; since 01A-147 the location and area tools advertise the canonical names as a schema `enum`, so other spellings are rejected as `invalid_parameter`.
- `docs/testing/01A-149-question-categories/` (README, `question_categories.csv`, `candidate_questions.csv`): 01A-149, merged in PR #73.
- `docs/updates/01A-110-nasa-power-data-validation.md`: 01A-110, merged in PR #72.
- `docs/mcp/01A-147-place-name-matching.md` and `docs/mcp/01A-147-evidence/`: 01A-147, merged in PR #77.

In review or outside the repository:

- 01A-151, PR #74, in review: `docs/testing/01A-151-question-generation/` and `scripts/evaluation/compute_expected_answers.py`, seen at commit `03ae00b`.
- 01A-127, PR #67, in review (cited through ADR-0003).
- Team Aurora consolidated partner feedback, 13 October 2026 (sections 3 to 8, 11 to 13).
- Team Aurora partner meeting notes, 13 October 2026.
- Team Climate Aurora chat, 13 October 2026 (task plan; 01A-151 result; endpoint budget questions).
