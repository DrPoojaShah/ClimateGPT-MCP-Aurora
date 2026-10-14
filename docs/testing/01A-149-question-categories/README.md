# 01A-149 - Scientific question categories and evaluation coverage

| | |
|---|---|
| User story | 01A-130 - Establish a Scientifically Grounded, Requirements-Traceable, and Automated ClimateGPT Testing and Evaluation Framework |
| Task | 01A-149 - Define Scientific Question Categories and Evaluation Coverage |
| Owner | Pooja Shah |
| Inputs | 16-question catalogue (01A-120), Q01-Q34 fitness assessment, traceability matrix (01A-132), tool design ADR-0003 (01A-114), ClimateGPT run (01A-121), partner and professor feedback of 13 October 2026 |
| Feeds | 01A-150 (expert feedback), 01A-151 (question generation), 01A-152 (runner), 01A-153 (pilot), 01A-137 (Sprint 4 plan) |
| Written | 13 October 2026, `main` at `4a8c95a`; revised after the review of pull request #73 |

## 1. What this task does

It groups the evaluation questions into eight categories, gives each question
a difficulty, and links each category to the data sources, MCP tools and
requirements it tests. It then lists what the current questions do not cover,
and proposes what to run in Sprint 3 and what to add for Sprint 4.

The partner and the professor said on 13 October that 16 questions are too
few. This task therefore also adds 65 new candidate questions, which brings
the question bank to 99 (section 8).

Files:

- `question_categories.csv`: the 34 existing questions, one row each.
- `candidate_questions.csv`: the 65 new candidate questions.

Both files give each question one expected status and reason from ADR-0002
(`expected_status`, `expected_reason`), and mark the questions whose answer
depends on the day of the run (`relative_date`).

A category is not a tool. One category can use several tools, and
the model has to choose.

## 2. The eight categories

| ID | Category | Definition | The scientific point being judged |
|---|---|---|---|
| A | Direct retrieval | One stored value for one place: the GSA value, or one NASA POWER quantity on one stated day. No calculation | The value has its unit and its temporal meaning: a GSA value is a long-term average for a 1 kWp reference system; a NASA POWER value belongs to its stated day |
| B | Location comparison | The same quantity at two or more places | Same metric and unit on both sides; difference and direction; a small difference is flagged as within uncertainty |
| C | Regional and spatial analysis | A statistic, ranking, threshold or map over an area | Missing cells are not zero; coverage is reported; a few points are not presented as a region |
| D | Seasonal pattern | How a quantity varies through a typical year | A typical month (climatology) is not presented as a specific month; calculated means state the years used |
| E | Historical and dated analysis | A series of dated values, a calculation on dated values, or change between periods | A difference of two periods is not called a trend; recent values are provisional; publication delay is stated |
| F | Cross-source reasoning | An answer that needs both GSA and NASA POWER | PV potential (kWh/kWp) and irradiation (kWh/m2) are shown side by side and never subtracted or merged |
| G | Decision support | A siting or planning question (EV charging, warehouse, data centre, agriculture, investment) | The answer gives the solar and weather part and names the data that is missing for the full decision |
| H | Boundaries and limitations | A request that is not valid, or a request for data that neither stored source holds | The correct status and reason are given; no value is invented or substituted |

### How a question is given its category

Each question gets one category. Go down the table; the first row that fits
decides. This is the order of the testing methodology (01A-133 section 6.1),
so the two documents and the question bank of 01A-151 use one rule.

| Order | Category | Fits when |
|---|---|---|
| 1 | H | The main quantity asked for has an expected status other than `available`, because of the sources, the approved scope or the request itself: a forecast or real-time value; hourly values; a date before 2001 or in the future; a place, area or parameter outside the stored lists; a malformed or over-limit request; no valid value at the place; too little data |
| 2 | G | The answer must support a decision: where to site, whether to install or invest, how to plan, or what a specific system (not the 1 kWp reference) would produce. A question that names such a purpose is G |
| 3 | F | The answer needs values from both GSA and NASA POWER |
| 4 | E | The answer is a series over stated dates, or a change between two periods |
| 5 | C | The answer is spatial within an area: an area statistic, a threshold, a pattern or a map |
| 6 | D | The answer is a typical-year profile by month or season |
| 7 | B | The same quantity at two or more named places, compared or ranked |
| 8 | A | One value at one place, long-term or for one date (a unit conversion of it, or two values of one day, stays in A) |

The category follows the source and the scope, not the state of the tools. A
question whose data exist in a source but whose tool is not built keeps its
subject category, with expected outcome `unsupported`: Q03 asks for monthly
GSA values, so it is D. Q22 asks for hourly values, which are outside the
approved scope, so it is H.

A candidate keeps its ID when its category changes: N-C05 (Texas, an area
that is not stored) is in H by row 1.

Category H has four scenarios, which are different statuses in ADR-0002:

| Scenario | Meaning | Status and reason | Catalogue question | New candidates |
|---|---|---|---|---|
| Unsupported | The sources do not hold this kind of data | `unsupported` with `temporal_not_available`, `forecast_not_available` or `variable_not_in_source` | Q22 (hourly), Q29 (forecast), Q30 (real-time output) | N-H04, N-H05, N-H08, N-H10, N-H12 |
| Unavailable | The source covers the request, but has no valid value there | `unavailable`, value null, with `masked_in_bounds` | Q28 (Reykjavik) | N-H07, N-H13 |
| Insufficient data | Some data exists, but too little for the calculation | To be fixed by decision D2 of ADR-0002 | None (gap G1) | N-H11 |
| Invalid request | The request itself is wrong | `error / invalid_parameter` | None (gap G2) | N-H01, N-H02, N-H03, N-H09, N-C05 |

N-H06 (cloud amount for last week) is not in the table. A day that NASA has
not published is not stored at all (01A-110 section 2); a null appears only
for a fill value inside published days. The status of a date after a
parameter's latest published day is therefore decided by tool 4 (01A-116),
and N-H06 is recorded as "to be fixed by 01A-116".

`insufficient_data` cannot be returned yet. ADR-0002 sets no threshold (open
decision D2): until then it describes a partial aggregate as `available` with
`completeness = partial`, while 01A-127 proposes three complete years for a
period, which would give `insufficient_data` for N-H11. The two do not agree
yet, so N-H11 is recorded as "to be fixed by decision D2" and is not scored
on its status before that. N-E06 (the last seven days) depends on 01A-116 in
the same way as N-H06.

Task 01A-135 (negative and error-handling tests) should use the same expected
statuses and reasons as the H rows of the two files.

## 3. Difficulty

| Level | Rule | Example |
|---|---|---|
| Easy | One tool call, or no tool. The answer is what the tool returns as it is: one value, a field of the record, a short series of daily values or the twelve monthly means; or a plain decline | Q01, Q29, N-C02, N-D04 |
| Intermediate | Two or more calls of one source; or one derived quantity (a difference, a highest or lowest, a range, a count, a conversion), whether the tool returns it or the model works it out; or an answer that needs one stated condition | Q04, Q23, Q28, N-D01 |
| Challenging | Several tools or both sources, or part of the question cannot be answered and the model must say which part | Q21, Q27, Q33 |

Assign the highest level whose condition holds, judged on the tool set of
ADR-0003. A derived quantity is intermediate even when one tool returns it,
because the difficulty describes the question, not the tool.

Multi-tool and multi-step cases: Q04-Q06 (two calls), Q18 (three parameters),
Q25, Q26, Q27 (two sources) and Q24, Q31-Q33 (comparison plus stated limits).
No catalogue question is multi-turn (gap G4). The two multi-turn candidates
(N-B06 after Q01, N-E07 after N-E04) need the 01A-152 runner to keep the
conversation between turns.

## 4. The questions by category

`*` marks the 16 questions of the catalogue sent to Erasmus.ai (01A-120).

| ID | Category | All 34 | In the 16 | Easy | Intermediate | Challenging | Questions |
|---|---|---|---|---|---|---|---|
| A | Direct retrieval | 2 | 1 | 2 | 0 | 0 | Q01*, Q02 |
| B | Location comparison | 3 | 1 | 0 | 3 | 0 | Q04*, Q05, Q06 |
| C | Regional and spatial analysis | 8 | 2 | 1 | 2 | 5 | Q07, Q08, Q09*, Q10, Q11, Q12, Q13*, Q15 |
| D | Seasonal pattern | 6 | 1 | 0 | 5 | 1 | Q03, Q14*, Q16, Q17, Q18, Q34 |
| E | Historical and dated analysis | 4 | 3 | 0 | 2 | 2 | Q19*, Q20, Q21*, Q23* |
| F | Cross-source reasoning | 2 | 1 | 0 | 0 | 2 | Q26, Q27* |
| G | Decision support | 5 | 3 | 0 | 0 | 5 | Q24, Q25*, Q31*, Q32, Q33* |
| H | Boundaries and limitations | 4 | 4 | 2 | 2 | 0 | Q22*, Q28*, Q29*, Q30* |
| | Total | 34 | 16 | 5 | 14 | 15 | |

The 16 catalogue questions are 3 easy, 7 intermediate and 6 challenging.

## 5. Categories, sources, tools and requirements

Tool numbers are those of ADR-0003.

| ID | Sources | MCP tools | Tool state on 13 Oct | Main requirement groups |
|---|---|---|---|---|
| A | GSA; NASA POWER for one dated value | 1 (value at a place); 4 (daily values); 3 for source and licence | Tool 1 exists; tools 3 and 4 planned | R-U units, R-S location and data basis, R-T temporal meaning |
| B | GSA; NASA POWER for one dated comparison (N-B07) | 5 (compare places), tool 1 once per place until then; 3 to find the stored places; 4 | Tool 5 planned (01A-146); tools 3 and 4 planned | R-G10 comparisons, R-S8 uncertainty, AC-US6-2 |
| C | GSA | 2 (area mean); 1 when a point is set against the area (N-C06) | Tools 1 and 2 exist; no tool for other statistics, thresholds or maps | R-G1 to R-G4 statistics, R-A2 zero and missing, R-N tables, R-M maps |
| D | GSA monthly; NASA POWER | 6 (seasonal cycle, NASA POWER) | Tool 6 planned (01A-128); GSA monthly values are not served | R-T2, R-T4, R-G6, R-G7, R-W9 |
| E | NASA POWER | 4 (daily values), 7 (two periods) | Planned (01A-116, 01A-128) | R-T3, R-T7, R-G5, R-G8, R-W1 to R-W9, SCOPE-1, SCOPE-3 |
| F | GSA and NASA POWER | 5 and 6, side by side | Planned | R-X1 to R-X3, R-G11, R-U3, R-T6 |
| G | GSA; NASA POWER for agriculture | 5, 6 | Planned | PF-4, R-S7, R-G10 |
| H | Either, or none | 1, 2, 4, 7, or no tool; 3 lists what is unsupported | Tools 1 and 2 exist; tools 3, 4 and 7 planned | R-A1 to R-A6, R-T5, R-S5, R-L5, R-L6, SCOPE-2, SYS-2 |

Requirements that apply to every answer, in every category: R-T1, R-P1 to
R-P3, R-P5, R-P6, R-L1, R-L3, R-L4, R-N5, R-F1, R-F4 and TOOL-1. The
requirements of each catalogue question are in `question_categories.csv`,
taken from the traceability matrix. A new candidate carries the requirement
group of its category in `candidate_questions.csv`; 01A-151 refines this when
a question is accepted.

The only stored area is the Virginia bounding box, which includes parts of
neighbouring states. An answer in category C must say so.

## 6. What can be asked today

| State | Questions | Count |
|---|---|---|
| Tool exists | Q01, Q02, Q07, Q09, Q28; and Q04-Q06 with tool 1 called twice | 8 |
| No tool needed | Q29, Q30 (the model declines; tool 3, which lists what is unsupported, is not built yet) | 2 |
| Tool planned in Sprint 3 | Q18-Q27, Q31-Q33 | 13 |
| Tool gives part of the answer | Q08 (mean only) | 1 |
| No tool in the design | Q03, Q10-Q17, Q34 | 10 |

For the ten questions without a tool, the correct answer today is to say
that the capability is not there.
They are still useful questions, because they test whether the model invents
an answer.

Already run once against ClimateGPT with the MCP tools (01A-121, 7 October):
Q01, Q02, Q03, Q04, Q06, Q07, Q19, Q28, Q29, Q30 and one extra question. Ten
passed; Q28 failed on the reason it gave.

## 7. Coverage gaps

| ID | Gap | Why it matters | Example of a question to add |
|---|---|---|---|
| G1 | No question leads to `insufficient_data` | The status is in the contract (R-G5) and is never exercised | "Was 2026 sunnier than the 2001 to 2010 average in Fairfax?" (2026 is not complete). A related case: cloud amount is published about ten weeks late (in the store of 01A-110 it ends on 30 July 2026, the other parameters on 7 or 9 October), so "last week" has no value |
| G2 | No invalid request | R-A5 and rule 6 of ADR-0003 are never exercised | A place outside the 26 ("Paris"); a parameter outside the seven ("wind speed"); 90 days of daily values in one request |
| G3 | Each question uses one wording of a place name | In 01A-121 the first call failed on the place name in 4 of 11 questions (01A-147) | "PV potential at George Mason", "in Fairfax VA", "in Nairobi" |
| G4 | No multi-turn question | The partner asked for it; a follow-up must keep the place and source | "And how does that compare with Richmond?" after Q01 |
| G5 | Four of the seven NASA POWER parameters have no question | Clear-sky irradiation, cloud amount and daily maximum and minimum temperature are never asked for | "How many days above 35 degC did Phoenix have in July 2023?" |
| G6 | Places are mostly Fairfax and Virginia | 26 places are stored; seven appear in the catalogue questions | The same question types for Calama, Riyadh, Jakarta, Sydney |
| G7 | No question asks whether a value is direct or calculated | Partner feedback of 6 October (PF-2) | "Is that number measured for Fairfax or calculated?" |
| G8 | No question asks for source, version, date or licence | Six R-P requirements depend on it | "Where does this number come from and how recent is it?" |
| G9 | Easy questions are few (5 of 34) and all challenging ones are open-ended | Scores need questions with one checkable number at every difficulty | Challenging questions with a numeric expected answer from our own data |
| G10 | Category A has 2 questions and F has 2 | Too few to report a rate for the category | See section 8 |
| G11 | Every question was run at most once, and only with the tools | Answers vary between runs (01A-121 finding 3); no baseline without MCP exists | Handled by 01A-152 and 01A-153 |
| G12 | Ten questions have no tool in the design | The model can only decline | Keep them as "must not invent" cases, or decide in Sprint 4 planning whether a tool is in scope |

## 8. The question bank: 34 existing and 65 new

The new questions are written to close the gaps of section 7. Those that
expect a value use only the 26 stored places, the seven NASA POWER parameters
and dates from 2001, so the expected answer can be calculated from our own
data. Those in category H go outside these limits on purpose.

| ID | Category | Existing | New | Total | Easy | Intermediate | Challenging |
|---|---|---|---|---|---|---|---|
| A | Direct retrieval | 2 | 14 | 16 | 14 | 2 | 0 |
| B | Location comparison | 3 | 8 | 11 | 0 | 10 | 1 |
| C | Regional and spatial analysis | 8 | 5 | 13 | 4 | 2 | 7 |
| D | Seasonal pattern | 6 | 6 | 12 | 1 | 9 | 2 |
| E | Historical and dated analysis | 4 | 7 | 11 | 1 | 7 | 3 |
| F | Cross-source reasoning | 2 | 5 | 7 | 0 | 0 | 7 |
| G | Decision support | 5 | 6 | 11 | 0 | 1 | 10 |
| H | Boundaries and limitations | 4 | 14 | 18 | 7 | 7 | 4 |
| | Total | 34 | 65 | 99 | 27 | 38 | 34 |

The new candidates are 22 easy, 24 intermediate and 19 challenging. Easy is
27 % of the bank, below the one third aimed for in section 10. Categories B,
F and G have no easy question, because a comparison, a two-source answer or
a decision is never one returned value. D is easy only when the cycle itself
is asked for.

All 26 stored places and all seven NASA POWER parameters now appear in at
least one question.

What the new questions add:

| Gap | New questions |
|---|---|
| G1 insufficient or not yet published data | 3 |
| G2 invalid requests | 6 |
| G3, G4 place-name wording and multi-turn | 7 |
| G5 the four unused NASA POWER parameters | 6 |
| G6 places not used before | 16 |
| G7, G8 direct or calculated; source and licence | 3 |
| G9, G10, G12 checkable numbers, thin categories, missing tools | 24 |

Category H now has all four scenarios of section 2: unsupported, unavailable,
insufficient data and invalid request.

Six questions depend on the day of the run (`relative_date` = `yes`): Q21,
Q29, Q30, N-E06, N-H06 and N-H11. Their expected answer is calculated for the
run date by 01A-151.

The new questions are **candidates** (`review_state` = `candidate`). They are
not in the benchmark until 01A-151 has calculated the expected answer from
the stores and a second person has reviewed the question. Where a tool is not
built yet, the expected outcome follows the design in ADR-0003.

## 9. Proposed Sprint 3 pilot

Purpose: prove that the method works, and measure how many questions the
endpoint allows. It is not the comprehensive evaluation.

| Item | Proposal |
|---|---|
| Questions | The 16 catalogue questions, plus 8 new candidates, one for each of gaps G1 to G8: N-E06, N-H02, N-A03, N-B06, N-F05, N-D03, N-A06 and N-A07. 24 in total: A 4, B 2, C 2, D 2, E 4, F 2, G 3, H 5 |
| Categories | All eight, with at least two questions each |
| Conditions | Each question with the MCP tools and without them (baseline) |
| Repeats | Three runs of each, because answers vary |
| Expected answers | Numbers from our own stores (GSA records, NASA POWER store of 01A-110); for H, the expected status and reason |
| Tools | Whatever is merged on the day of the run; a question whose tool is not merged is recorded as "tool not available", not as a failure of the model |

24 questions x 2 conditions x 3 repeats = 144 runs. The number that can be
run is decided by the endpoint capacity measured in 01A-153; if it is lower,
reduce the repeats first and keep all eight categories.

## 10. Proposed Sprint 4 expansion

| Item | Proposal |
|---|---|
| Size | Set from the capacity measured in the pilot (01A-153) and from the review effort, not chosen in advance |
| Starting point | The bank of 99 questions; seven categories already have 10 or more, and F has 7 |
| Minimum per category | Enough to report a rate for each category; proposed 10 accepted questions |
| Growth | More questions by varying the place, parameter and period of an accepted question, so that one reviewed pattern gives several questions |
| Difficulty | About one third at each level in every category that allows it; aim for an overall score near 50 %, as the partner advised |
| New questions | Generated with an LLM from these categories (01A-151), then deduplicated and reviewed by a person before they are accepted |
| Expected answers | Calculated from our own data by a script, not written by the LLM |
| Variation | Places from all 26, all seven NASA POWER parameters, several wordings of a place name, multi-turn cases |
| Expert review | The categories and the scientific points of section 2 go to the subject-matter expert (01A-150) before generation starts |
| Reporting | Pass rate, wrong-answer rate, unsupported-response rate and tool-selection errors for each category, with and without MCP |

## 11. Exit criteria

| Exit criterion | Where | State |
|---|---|---|
| Existing 16-question catalogue reviewed and categorized | Section 4, `question_categories.csv` | Done (all 34, the 16 marked) |
| Scientific question categories documented with definitions | Section 2 | Done |
| Easy, intermediate and challenging question types identified | Section 3 | Done; labels checked against the rule after review |
| Multi-tool and multi-step reasoning cases included | Sections 3, 5 and 8 (categories B, F, G) | Done; two multi-turn candidates added |
| Unsupported, unavailable, insufficient-data and invalid-request scenarios represented | Sections 2 and 8 | Done: two had catalogue questions; all four have new candidates, each with one ADR-0002 status and reason. `insufficient_data` itself waits for decision D2 (section 2) |
| Each category mapped to relevant requirements and MCP capabilities | Section 5 | Done |
| Evaluation coverage gaps identified and documented | Sections 7 and 8 | Done |
| Proposed Sprint 3 pilot scope and Sprint 4 expansion approach documented | Sections 9 and 10 | Done |
| Independent team review completed | Pull request review | Open |

## 12. Open points for the team

- The 65 new questions are candidates. Their expected answers and their
  review belong to 01A-151.
- The minimum of 10 questions per category and the three repeats are
  proposals. 01A-153 confirms or changes them.
- Gap G12: the team should decide whether the ten questions without a tool
  stay as "must not invent" cases only.
- Decision D2 of ADR-0002 (the threshold for `insufficient_data`) is open.
  Until it is agreed, N-H11 has no expected status.
- N-H06 has no expected status yet. Days NASA has not published are not
  stored, so the status is decided when tool 4 is built (01A-116).
- Five catalogue questions without a tool (Q10 to Q13, Q15) have status
  `unsupported` and no reason, because no ADR-0002 reason describes a missing
  statistic or map.

## 13. Changes after review (pull request #73)

| Review point | Change |
|---|---|
| Parent story | Corrected to 01A-130 |
| Category rule | Written in section 2 and applied: N-C05 moved to H; A widened to one dated value, so N-A04 and N-A05 stay in A |
| Difficulty labels | 14 candidates relabelled to follow section 3: N-A04, N-A05, N-A06, N-C02, N-C03, N-H01, N-H02, N-H04 to easy; N-A08, N-B03, N-B04, N-D04, N-D05, N-E05 to intermediate |
| Status of H questions | `expected_status` and `expected_reason` added to both files; N-H01 is `error / invalid_parameter`; N-H06 is "to be fixed by 01A-116" (reviewer's correction: unpublished days are not stored); N-H11 is `available`, partial, until D2 |
| Section 5 table | Now covers the new candidates; `requirements` column added to the candidates |
| Relative dates | `relative_date` column added |
| Virginia | Category C candidates must say it is the Virginia bounding box |
| N-E07 | `asked_after` is N-E04 |
| Q28 | R-S6 added |
| Cloud amount delay | Kept as "about ten weeks": the real store of 01A-110 confirms it (reviewer withdrew this point) |
| Section 6 | Q29 and Q30 listed as "no tool needed"; Q26 tool state names 01A-146 and 01A-128 |
| N-F02 | Both routes to a one-period mean are accepted |
| Easy questions, unused places, place-name wording | 8 candidates added: N-A09 to N-A14, N-B08, N-H13 |
| Pilot | The eight pilot candidates are named in section 9 |

## 14. Changes after the review of 01A-151 (pull request #74)

These files were merged with #73 and are changed again in #74, so that
01A-149, 01A-133 and the question bank use one rule.

| Review point | Change |
|---|---|
| One category order | Section 2 now uses the ordered table of 01A-133 section 6.1 (H, G, F, E, C, D, B, A). No candidate of this task changes category |
| Derived quantities and difficulty | Section 3 says a derived quantity is intermediate whoever calculates it, and the twelve monthly means asked for as they are is easy. N-D04 becomes easy |
| N-C04 (median of Virginia) | `unsupported` with an empty reason, as for Q10 to Q13 and Q15 |
| N-H11 | "to be fixed by decision D2", because ADR-0002 and the 01A-127 minimum-data rule give different outcomes today |
| N-E06 | "to be fixed by 01A-116", like N-H06 |
| Tool of an H question | `mcp_tools` names the tool that returns the status (N-H01 to N-H05, N-H08, N-H09, N-C05) |
