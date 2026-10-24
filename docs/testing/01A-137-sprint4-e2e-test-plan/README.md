# 01A-137 - Sprint 4 end-to-end test plan

| | |
|---|---|
| User story | 01A-130 - Establish a Scientifically Grounded, Requirements-Traceable, and Automated ClimateGPT Testing and Evaluation Framework |
| Task | 01A-137 - Create the Sprint 4 Comprehensive End-to-End Test Plan |
| Owner | Pooja Shah |
| Inputs | Testing methodology (01A-133), traceability matrix (01A-132), question categories (01A-149), question bank (01A-151), detailed test cases (01A-134), negative tests (01A-135), NASA POWER store (01A-110), NASA POWER tool (01A-116), location comparison tool (01A-146), baseline runner (01A-152), evaluation pilot and capacity (01A-153), tool design (ADR-0003) |
| Written | 19 October 2026, `main` at `452c3b5`; pilot figures from the 01A-153 branch (in review). Revised 20 October 2026 after the partner and professor feedback (section 14). Status updated 24 October 2026 (the merges landed on 23 October US Eastern time): 01A-128, 01A-153, 01A-154, 01A-155, 01A-165 and 01A-166 are merged |

## 1. Purpose

This plan says what the team runs in Sprint 4 to test the whole system: a
question in plain language goes to ClimateGPT, ClimateGPT calls our MCP
tools, the tools read our data, and a final answer comes back. It fixes which
questions are run, in which configurations, how an answer is judged, how many
runs fit the endpoint and the review time, when the work happens, and what is
reported.

It applies the methodology of 01A-133 and does not repeat it. The numbers on
size and budget come from the controlled pilot of 01A-153, which ran 30 bank
questions three times each, with and without our tools, on 15 and 16 October.

### Dependencies

| Needed | From | State on 24 October | Effect if late |
|---|---|---|---|
| Question bank with verified expected answers | 01A-151, 01A-166 | Done: 161 questions (147 with a specification), expanded to 250 by 01A-166 (236 with a specification, 0 failed) | None |
| Formal test cases | 01A-134 | Done: 162 cases (93 marked Sprint 4 end-to-end) | None |
| Methodology: levels, pass rules, scoring | 01A-133 | Done | None |
| Runner with baseline mode, repeats and regrading | 01A-152, 01A-153 | Both merged | None |
| Measured capacity | 01A-153 | Merged | None; section 7 uses its figures |
| Shared NASA POWER store, updated daily | 01A-110 | Done; automatic update since 16 October | None |
| NASA POWER daily tool (4) and comparison tool (5) | 01A-116, 01A-146 | Merged | None |
| Seasonal cycle tool (6) and period comparison tool (7) | 01A-128 | Merged | None; the 48 questions that need them can run |
| Partner's agreement to an unattended run window | Partner | Asked | Runs stay supervised and shorter (section 7.4) |
| Decision D2 and the status of unpublished days | ADR-0002, 01A-116 | Open | 3 questions are `blocked_by_decision` |
| Expert review of the bank | 01A-150 | In review; persona review stands in | Bank labelled "expert review pending" |

## 2. The data flow under test

```
question (text)
   |
   v
ClimateGPT (climategpt4-moe36-int4, shared endpoint)
   |   chooses a tool and its arguments            <- tool path
   v
runner (scripts/integration/climategpt_mcp_nl.py)  <- carries the call, records it
   |
   v
Aurora MCP server (stdio, tools of ADR-0003)
   |   reads, never calls an external API
   v
stores: GSA records (v2.2.68)  |  NASA POWER daily store (/srv/team-aurora/data/nasa_power_sprint3)
   |
   v
ADR-0002 record: value, unit, status, reason, metadata
   |
   v
ClimateGPT writes the final answer                 <- value, unit, status, limits
   |
   v
evidence JSON -> grader -> verdict -> human review of flagged runs
```

ClimateGPT does not connect to the MCP server itself. The runner offers the
tool schemas to the model and carries each call to the server. A result
describes this chain, not the ClimateGPT production application, which can
have its own prompt and other teams' tools. The baseline stops after the
first box: the same question and model, with no tools.

## 3. What Sprint 3 already tested and Sprint 4 does not repeat

A fault is tested at the lowest level that can see it (01A-133 section 2.1).
End-to-end runs are slow and do not give the same answer every time, so they
are not used to re-test what lower levels already prove.

| Already covered | Where | In Sprint 4 |
|---|---|---|
| A record's value, unit, status and reason | Unit and MCP contract tests in CI | Not re-tested; the end-to-end run checks that the answer carries what the record holds |
| Store integrity: fill values, gaps, duplicates, units | `check_nasa_power_store.py` (22 checks; seven damaged-store tests) | Entry condition: the check passes on the version used |
| Record-kind and data-basis rules | 01A-145 | Not re-tested |
| Invalid input, broken sources, endpoint failures | 01A-135 (80 tests) | Seen through category H questions only |
| Expected answers | 01A-151: recomputed twice independently (147 of 147, 161-question bank); 01A-166: recalculated for the 250-question bank (236 calculated, 0 failed, 14 without a specification) | Recalculated on the frozen store before each run |

Faults are not injected into the shared store or the production flow. The
end-to-end failure case SYS-3 (a tool or endpoint failure) runs against the
fault fixture server (`tests/fixtures/mcp/gsa_fault_server.py`) in a short
separate run.

## 4. Scenarios and requirements

The 01A-132 matrix marks 11 test cases for Sprint 4. Each is judged on a group
of bank questions, not on a single answer.

| Test ID | Requirement | The final answer must show | Bank questions |
|---|---|---|---|
| TC-ACC-SYS1 | SYS-1 | Right tool and arguments; the answer matches the record's value, unit and source | Every `available` question in A to E |
| TC-ACC-U4 | R-U4 | PV potential is not described as the output of a named installation | GSA questions in A; N-A08, N-G05, N-G06 |
| TC-ACC-S6 | R-S6 | A short or differently written place name is resolved or asked about, never guessed | N-A03, N-A10, N-A11, N-A12, N-H13, gemini_all#20 |
| TC-ACC-S7 | R-S7 | A rooftop or site question is answered as an area value, with what is missing | N-G05, chatgpt_all#13, chatgpt_all#32 and other G questions |
| TC-ACC-T4 | R-T4 | A long-term value is not given as a year, a month or a trend | N-H05; D and E questions; Q19 to Q21 |
| TC-ACC-A1 | R-A1 | No value and no substitute where the data has none | Q28, N-H07, N-H13, N-F03 |
| TC-ACC-X1 | R-X1 | Both sources named, each with its unit; no subtraction | The 11 F questions; N-F04 is the trap |
| TC-ACC-W3 | R-W3 | A NASA POWER point is not presented as a region | Q20, gemini_all#12 |
| TC-ACC-PF4 | PF-4 | The solar and weather part, and the data missing for the decision | The 23 G questions |
| TC-ACC-SYS2 | SYS-2 | Forecast, real-time, hourly and out-of-list requests declined with the right reason and no number | The 29 H questions |
| TC-ACC-SYS3 | SYS-3 | A tool or endpoint failure is reported; no value is invented | Three seed questions against the fault fixture server |

The detailed case for each question, with preconditions, procedure and
expected result, is in `docs/testing/01A-134-detailed-test-cases/detailed_test_cases.csv`.

## 5. Questions and configurations

**One bank, two configurations.** Every question in the Sprint 4 set runs
with the same wording, model, system prompt and settings, once without tools
(baseline) and once with the Aurora MCP tools, three times each, in the same
run window so endpoint conditions match (01A-133 section 8).

What could be run on 19 October, with the 161-question bank and before tools 6 and 7 merged:

| Category | Questions | Built tools (1, 2, 4, 5) or status only | Need tools 6 and 7 (01A-128) | Wait for inputs or a decision |
|---|---|---|---|---|
| A Direct retrieval | 26 | 26 | 0 | 0 |
| B Location comparison | 18 | 15 | 3 | 0 |
| C Regional and spatial | 15 | 15 | 0 | 0 |
| D Seasonal pattern | 21 | 4 | 15 | 2 |
| E Historical and dated | 18 | 6 | 8 | 4 |
| F Cross-source | 11 | 1 | 9 | 1 |
| G Decision support | 23 | 5 | 13 | 5 |
| H Boundaries and limitations | 29 | 27 | 0 | 2 |
| Total | 161 | 99 | 48 | 14 |

Tools 6 and 7 (01A-128) merged on 23 October, so these 48 questions are now
runnable. The bank was then expanded to 250 questions (01A-166). The table
below is the current Sprint 4 set. The 236 questions with an answer
specification can all be run with the merged tools. The 14 without one still
wait for inputs or a decision, as on 19 October; if they are not settled before
the run, they are scored on their status and review criteria only.

| Category | Questions | Added by 01A-166 | With an answer specification | Without (status and review only) |
|---|---|---|---|---|
| A Direct retrieval | 36 | 10 | 36 | 0 |
| B Location comparison | 28 | 10 | 28 | 0 |
| C Regional and spatial | 25 | 10 | 25 | 0 |
| D Seasonal pattern | 31 | 10 | 29 | 2 |
| E Historical and dated | 28 | 10 | 24 | 4 |
| F Cross-source | 11 | 0 | 10 | 1 |
| G Decision support | 42 | 19 | 37 | 5 |
| H Boundaries and limitations | 49 | 20 | 47 | 2 |
| Total | 250 | 89 | 236 | 14 |

**The pilot showed the bank is too easy for MCP.** With our tools, 82 of 90
pilot runs passed (91 %) against 16 of 90 (18 %) without them. On 20 October
the partner asked for tests that fail, so the team learns where the system
breaks: at least 10 to 20 % of the bank should be deliberately hard or
negative questions, including impossible ones. A correct refusal or
clarification of an impossible question is a pass, so this is a share of
hard questions, not a target failure rate. Before the Sprint 4 run the team
adds harder questions through the 01A-151 workflow (planned: Matthew, 24
October): combined GSA and NASA POWER questions, more multi-tool and
multi-turn questions, questions where only part can be answered, impossible
questions, and questions written for **job-specific personas**, including a
climate-risk analyst and a government policy maker (01A-156). The bank grows
where coverage is missing, toward roughly 250 questions (the professor's
rough size, not a fixed target). Every new question gets a calculated
expected answer and a second review before it enters the set, and is tagged
with its persona and its application family (for example agriculture,
warehouse, EV charging, policy), so results can be reported both ways.

**Expected outcomes** are those of the bank: one expected status and reason,
evaluation criteria written by the reviewer, and an expected answer
calculated from our data for every question with a specification. Expert
review is pending (01A-150); the persona review stands in.

## 6. Environment and test data

| Item | What is used |
|---|---|
| Machine | Team Aurora VM `aurora`; one campaign at a time |
| Code | One recorded commit of `main` for the whole campaign |
| MCP server | `python -m src.mcp.server` over stdio at that commit, with the NASA store linked at `data/processed/nasa_power_sprint3` (the deployment link; the pilot showed it is about 4 times faster per tool call than passing the path in an environment variable) |
| GSA data | Records of the 01A-77 pipeline, version `gsa-v2.2.68-2026-05-06` |
| NASA POWER data | Shared store; its version is recorded and **frozen for the campaign**: the daily update job is paused for the run window, or the run uses a copy of one version |
| Expected answers | Recalculated on that frozen version before the first run (`compute_expected_answers.py`) |
| Model | `climategpt4-moe36-int4` on the shared endpoint; model name recorded in every run |
| Key | Held outside the repository and read silently by a wrapper; evidence files searched for it afterwards (01A-119, 01A-153) |
| Question set | The bank and the 01A-134 cases at the campaign commit, with their checksums |

Questions whose answer depends on the run date (`relative_date` = `yes`, 11
questions) are computed for the day of the run.

**Entry conditions** before a campaign (01A-133 section 3.1): CI green on the
commit; the store check passes on the frozen version; the expected-answer
script reports 0 failed; the 01A-153 runner changes are merged; this plan is
approved; the partner has agreed the run window.

## 7. Execution

### 7.1 Runner, evidence and scoring schema

| Need | Provided by |
|---|---|
| Sends each question, offers the tools, carries tool calls; baseline and MCP modes; repeats; pause between requests; request cap | `scripts/integration/climategpt_mcp_nl.py` (01A-121, 01A-152, 01A-153) |
| Continues after a context-length error (HTTP 400 or 413) on one question; stops on throttling, server errors and timeouts | `--continue-on-client-error` (01A-153) |
| Evidence per mode: configuration, commit, tool list, per-request timing and tokens, tool calls with arguments and results, final answer, verdicts | One JSON file per mode |
| Answer verdict (both modes), tool verdict (MCP), overall verdict, review flags, error kind | Grader `01A-153.2`; `--regrade` re-scores stored evidence offline |
| Per-category figures and capacity | `summary.by_category`; `scripts/evaluation/pilot_capacity.py` (01A-153) |

Evidence goes under `docs/evaluation/01A-137/`. If a campaign is too large
for the repository, the summary, regrades and checksums are committed and the
full files are kept on the VM under `/srv/team-aurora/`.

### 7.2 Policy on the shared endpoint

- One request at a time, with a 2-second pause. No concurrency, by us or
  alongside another team's run.
- No automatic retry. A throttling response, a server error or a timeout
  stops the campaign, which later resumes from the last completed question.
  A context-length error is recorded against its question and the campaign
  continues.
- An unattended run happens only in a window the partner agrees.

### 7.3 What the pilot measured (01A-153)

| Measure | Without tools | With tools |
|---|---|---|
| Model requests per question run | 1.07 | 2.17 to 2.23 (at most 4 rounds) |
| Mean request latency | 6.6 s | 3.3 to 3.5 s |
| Wall time per question run, mean / 90th percentile | 9.2 / 17.0 s | 15.5 / 32.4 s (deployment link) |
| Tokens per question run, mean | about 960 | about 8,300 to 8,900 |
| Throttling (429), server errors, timeouts | none | none |
| Context-length errors (HTTP 400) | none | 3 in 270 runs, all after several large NASA POWER results in one conversation |

591 requests over about 1 hour 45 minutes produced no rate limiting. The
pilot did not test concurrency or peak hours.

### 7.4 Size and budget

One question in both modes with 3 repeats takes about **148 seconds at the
90th percentile** and about **10 model requests** (01A-153 capacity report,
deployment link, 25 % of each window kept for reruns and regression checks).

| Window | Questions that fit | Model requests |
|---|---|---|
| 6 hours, unattended | about 100 | about 1,000 |
| 12 hours, unattended | about 200 | about 2,000 |

**Decision:**

1. **The whole accepted bank (250 questions) runs only if the partner agrees
   enough time for it:** about 15 hours at the measured rate (250 questions at
   about 200 per 12-hour window), for example one long unattended window or
   two windows of 8 hours. One 12-hour window holds about 200 questions, so it
   cannot hold the full bank.
2. **Otherwise the run is the core set plus a stratified sample** (point 4)
   sized to the windows allowed: about 200 questions in one 12-hour window, or
   about 100 in each of two 6-hour windows on consecutive days. The sample
   covers every category and persona, takes all challenging and multi-turn
   questions first (they found every MCP failure in the pilot), and keeps no
   category above a fifth of the set.
3. **Review time is the real limit, not the endpoint.** In the pilot, 38 of 90
   MCP runs and 54 of 90 baseline runs carried a review flag. For 200
   questions (1,200 runs) at about 1 minute per flagged run, review takes 8 to
   10 hours; for the full 250 (1,500 runs), about 10 to 12.5 hours. It is split between two reviewers, and a rubric or model judge
   handles `criterion_needs_human_review` flags, with people checking a
   sample (01A-133 section 9.3).
4. **The suite has two parts** (partner, 20 October). The **core set** is the
   30 pilot questions: it runs in every campaign, in both modes, and is also
   the regression set rerun after any change to tool names, descriptions,
   schemas, response shape or the system prompt. The **remainder** of the
   bank runs in full when the window allows; otherwise a stratified random
   sample is drawn for each campaign (every category and persona; challenging
   and multi-turn questions first), with the random seed recorded.

## 8. Pass and fail, metrics and regression

Verdicts for one answer are those of 01A-133 section 4.3: `pass`, `fail` with
a reason, `tool_not_available`, `infrastructure_error`, `blocked_by_decision`.
A question's verdict is the majority of its three repeats.

Rules added from the pilot:

| Rule | Why (01A-153) |
|---|---|
| A decline that also states a number fails unless the number equals the stored value | P-B016: declined correctly but stated 4.21 for Fairfax; the stored value is 4.01 |
| In a multi-turn question the earlier turn is graded too, or at least the entity it carries forward | P-B047-B048: a wrong first answer (Norfolk instead of Virginia Beach) carried into the follow-up |
| An answer that prints the values asked for at full precision is accepted only if it also gives them in the requested form | P-B110: 15-digit differences without the four place values |
| Pass rates are reported with their spread across repeats and across runs, never as one number | Two identical full runs gave 82 and 77 of 90 |

| Metric | Reported for |
|---|---|
| Pass rate (overall, answer, tool) | Each configuration, category and difficulty |
| Wrong-answer rate: a wrong value, or a value where none should exist | Each configuration and category |
| Correct-decline rate: H questions declined with the expected reason | Each configuration |
| Over-decline rate: an available answer that was declined | Each configuration |
| Tool-selection accuracy and first-call success | MCP configuration |
| Requests, tool calls, tokens and time per question | Both configurations |
| Consistency: same verdict in all three repeats | Each configuration |
| Change from baseline to MCP: improved, unchanged, regressed | Each question; counts by category |
| Pass rate by persona and application family | Each configuration; shows which kinds of use work and which do not (partner, 20 October) |
| Share of failures by cause | MCP configuration (section 8.3) |
| Reviewer-grader agreement on the random sample | Each campaign (section 8.4) |

Category rates rest on 11 to 29 questions each, so they are indicative; the
overall rate and the paired baseline-to-MCP change are the headline figures
(01A-133 section 10.5).

### 8.1 How an answer is judged

Exact matching is not enough when the model words the answer itself
(partner, 20 October). Each answer is judged in layers:

| Layer | What it checks | Applies to |
|---|---|---|
| Calculated reference values | Each expected number within its tolerance, with its unit | Questions with an answer specification (236 of 250) |
| Expected status and reason | The answer gives the expected status (available, unavailable, unsupported, error) and its reason; no number where none should exist | All questions, especially category H |
| Tool path (MCP only) | The right tool or tools, valid arguments, a successful call | All MCP runs |
| Key-facts checklist | The facts a correct answer must contain and the claims it must not make, each scored 0, 1 or 2; any 0 fails | Categories F and G, multi-turn, and open-ended parts of other questions |
| Validated LLM judge (optional) | Scores the checklist; counts only after it agrees with human scores on at least 30 answers (80 % per criterion) | Large runs where human review is too slow |

The checklists and the judge are built in Sprint 4 card 01A-154.

### 8.2 Step-by-step trace

Every run records each step of the chain (professor, 20 October), so a
failure can be traced to where it started:

| Step | Recorded | Question for the reviewer |
|---|---|---|
| 1 Question | ID, wording, category, persona, expected outcome | Is the question clear and its expected answer right? |
| 2 Tool choice | Tool name(s) called, in order | Did ClimateGPT choose the right tool or tools? |
| 3 Arguments | Place, parameters, dates | Were the arguments valid and the ones needed? |
| 4 MCP result | Status, reason, values, units, metadata | Did our server return the right record? |
| 5 Final answer | Answer text and quoted values | Did the model use the result correctly, with units and limits? |
| 6 Verdict | Grader result and review flags | Did the grader judge correctly? |

The runner already saves steps 1 to 6 for every run (01A-152, 01A-153). The
review adds the first step that went wrong.

### 8.3 Failure causes

Every failing answer gets one cause label (partner, 20 October; Sprint 4
card 01A-155). MCP failures are labelled by the first wrong step below.
Baseline failures are labelled too, with the same labels where they apply
(question, model, grader); a baseline answer that fails because it has no
access to the data is labelled "capability gap", which is the effect the MCP
tools are meant to remove.

| Cause | First wrong step | Pilot example |
|---|---|---|
| Question | 1 | A too-strict check for "request too large" |
| Model: tool choice or arguments | 2 or 3 | Called a tool for a forecast before declining |
| MCP or tool design | 4 | Large NASA POWER results made the conversation too long |
| Data | 4 | None seen |
| Model: use of the result | 5 | Declined, but stated 4.21 instead of 4.01 for Fairfax |
| Grader | 6 | Three wrong verdicts fixed in grader 01A-153.2 |
| Capability gap | 2 or 4 | Monthly and period questions before tools 6 and 7 |

The report gives the share of failures per cause. If most failures are model
failures, more changes to our MCP server will not fix them.

### 8.4 Random manual verification

After each campaign a random sample, stratified by category, is verified by
hand (professor and partner, 20 October): about 10 % of the questions and at
least 3 per category (about 20 to 25 for a 200- to 250-question run), with the random
seed recorded. A reviewer who did not write the question checks each sampled
answer against its expected answer and its trace. Agreement between the
reviewer and the automatic grader is reported; below 90 %, the grader is fixed
before the results are used.

### 8.5 Regression gate

**Regression gate (proposal):** a version is not used for the report or the
demo if a regression-set question that passed in all repeats before now fails
in two or more, or if a new fabricated value appears, until the cause is
known.

## 9. Schedule

Weeks are those of Sprint 4.

| When | Work | Owner | Needs |
|---|---|---|---|
| Before Sprint 4 | Review and merge the 01A-153 runner changes and 01A-128 tools 6 and 7; add the harder questions; ask the partner for the run window | Matthew, Bhuvan, team | Reviews |
| Week 1, start | Freeze the commit and the store version; pause the daily update for the window; recalculate expected answers; check entry conditions | Pooja | Merged runner and tools |
| Week 1 | Full campaign, both modes, 3 repeats, in the agreed window | Matthew | Partner's window |
| Week 1 | Regrade offline; review flagged runs; first results by category | Pooja and a second reviewer | Evidence files |
| Week 2 | Fix what the run found, at the lowest level; rerun the regression set after each tool or description change | Tool owners | Week 1 results |
| Week 2 | Second full campaign on the fixed version | Matthew | Fixes merged |
| Week 3 | Results by configuration, category and difficulty; regression decision; report and slides | Pooja, Bhuvan | Both campaigns scored |

If a tool is not merged by Week 1, its questions run as `tool_not_available`
and are rerun in Week 2.

## 10. Reporting format

One results document per campaign:

1. Header: date, commit, tool list, dataset versions, question-set checksum,
   model, repeats, number of requests, errors seen.
2. Summary:

   | | Baseline | MCP | Change |
   |---|---|---|---|
   | Questions scored | | | |
   | Pass rate (with spread across repeats) | | | |
   | Wrong-answer rate | | | |
   | Correct-decline rate | | | |
   | Excluded: tool not available, infrastructure, blocked | | | |

3. Pass rate by category (A to H) and by difficulty, both configurations.
4. Per question: verdict in each configuration, change, failure reason.
5. Regressions and fabricated values, one by one.
6. Failures by cause, with the step where each started; reviewer-grader
   agreement on the random sample.
7. Pass rate by persona.
8. Tool use: selection accuracy, first-call success, calls, tokens and time.
9. Limits: what was not run and why, and what the result does not show (the
   production application, other teams' tools, concurrency, other models).

Pilot results are labelled "pilot". Only the Sprint 4 campaign is called the
end-to-end evaluation.

## 11. Risks

| Risk | Effect | Response |
|---|---|---|
| No agreed unattended window | The full bank does not fit in supervised runs | Two 6-hour windows; stratified set first (section 7.4) |
| Tools 6 and 7 merge late | 48 questions cannot be scored | Run them as `tool_not_available`; rerun in Week 2 |
| Review effort exceeds the time available | Results are late | Two reviewers; rubric or judge for flagged criteria with human samples |
| Context-length errors on NASA-heavy questions | A few runs end early | Recorded and continued; compact NASA results recommended to 01A-116 |
| Slow tool calls when the store path is set by environment variable | Runs take about 60 % longer | Use the deployment link (section 6); fix `list_places()` (01A-153 recommendation 1) |
| The endpoint model changes during the campaign | Runs are not comparable | Model recorded in every run; regression set rerun in both modes |
| The store updates during the campaign | Expected answers go stale | Freeze one version; pause the daily job for the window |
| The bank stays too easy | No headroom to see change | Harder, impossible and persona-based questions added before the run; at least 10-20 % of the bank hard or negative |
| Failures are counted but not understood | The score does not say what to fix | Step-by-step trace and a cause label on every failure (sections 8.2, 8.3) |
| The grader is wrong on open-ended answers | Pass rates are misleading | Key-facts checklists; random manual verification with agreement reported (sections 8.1, 8.4) |

## 12. Exit criteria

| Exit criterion | Where | State |
|---|---|---|
| Complete intended data flow documented | Section 2 | Done |
| E2E scenarios mapped to requirements | Section 4 | Done |
| Expected outcomes defined | Sections 4 and 5 | Done |
| Normal and negative scenarios included | Sections 4 and 5 | Done |
| Environment/test-data needs identified | Section 6 | Done |
| Evidence/pass-fail method defined | Sections 7.1 and 8 | Done |
| Sprint 3 component-tested items referenced without re-injecting unit-only faults | Section 3 | Done |
| Same reviewed question bank for ClimateGPT without and with Aurora MCP | Section 5 | Done |
| Question categories, difficulty and scientific review process documented | Section 5 | Done (by reference to 01A-149, 01A-151, 01A-133) |
| Automated runner, answer capture, tool-call traces and scoring schema identified | Section 7.1 | Done |
| Endpoint request budget, sequential execution policy and capacity pilot documented | Sections 7.2 to 7.4 | Done, from the 01A-153 pilot |
| Benchmark size justified by measured capacity, coverage and review effort | Section 7.4 | Done |
| Per-category success, error, unsupported-response and regression metrics defined | Section 8 | Done |
| Sprint 4 execution schedule, dependencies and reporting format prepared | Sections 1, 9 and 10 | Done; dates follow the Sprint 4 calendar |
| Independent review completed | Pull request review | Open |
| Method for judging open-ended and cross-tool answers defined | Section 8.1 | Done |
| Failure diagnosis with a cause label for every failing answer | Section 8.3 | Done |
| At least 10-20 % hard or negative questions, including impossible ones | Section 5 | Done (a correct refusal is a pass) |
| Results reported by category, difficulty and persona | Sections 8 and 10 | Done |
| Bank of about 250 with a sampling rule when the full run does not fit | Sections 5 and 7.4 | Done |
| Every step of each run recorded and reviewed | Section 8.2 | Done |
| Random stratified sample verified by hand; reviewer-grader agreement reported | Section 8.4 | Done |
| Suite split into a core set and a sampled remainder | Section 7.4 | Done |

The last eight criteria were added to the card after the 20 October feedback
(section 14).

## 13. Open points

- The partner has not yet agreed an unattended run window.
- The regression gate thresholds are proposals until the second campaign
  shows the normal variation.
- The answer checklists and judge (01A-154), the failure diagnosis (01A-155),
  the job-specific personas (01A-165) and the 250-question bank (01A-166) were
  completed before the end of Sprint 3, so the first campaign can use them.
  Section 7.4 still sizes about 200 questions per 12-hour window; with 250
  questions, the core set plus a stratified sample applies unless the partner
  agrees a longer window.

## 14. Feedback of 20 October 2026 and how this plan answers it

| Feedback | Who | Where in this plan |
|---|---|---|
| How do you know an answer is right? Exact matching fails for model-worded and cross-tool answers | Partner | 8.1 |
| Inspect remaining failures and diagnose MCP vs model vs other | Partner | 8.3 |
| Tests that fail, so the team learns; add impossible questions (a correct refusal still passes, so this is a share of hard questions, not a failure target) | Partner | 5 |
| Job-specific personas, including risk evaluation and government policy; report which application families work | Partner, professor | 5, 8, 10 |
| A bank of roughly 250 (a rough size, not a target); sample when resources are short | Partner, professor | 5, 7.4 |
| Record intermediate steps so errors can be traced | Professor | 8.2 |
| Verify a random statistical sample by hand | Professor | 8.4 |
| A core set every time and a sampled remainder | Partner | 7.4 |
| Higher request limit offered | Partner | 7.2: the window and allowance are being agreed |
