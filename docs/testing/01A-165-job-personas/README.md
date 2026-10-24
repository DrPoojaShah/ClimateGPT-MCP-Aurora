# 01A-165 — Job-specific personas, including government policy and climate risk

| | |
|---|---|
| Task | 01A-165 — Define job-specific personas, including government policy and climate-risk |
| Builds on | 01A-149 (categories A–H), 01A-151 (161-question bank, four customer personas), 01A-150 (SME outreach) |
| Personas | `personas.csv` — eight personas, one row each |
| Mapping | `question_persona_fit.csv` — every bank question with a 1–5 fit score per persona, best-fit persona, application family and expected-decline flag |
| Rules | `score_persona_fit.py` — the scoring rules, reproducible from the repository root |
| Prepared | 23 October 2026 |

## 1. What this task does

01A-151 scored the bank against four *customer* personas (academic, business,
government, nonprofit). Those say who pays for ClimateGPT; they do not say what
job the person asking has, what decision the answer feeds, or what the tool
must refuse to tell them. This task defines eight *job-specific* personas,
assigns every one of the 161 bank questions to the persona most likely to ask
it and to an application family, and records which of those questions the
sources cannot answer. The card asked for at least six personas including a
government policy analyst and a climate-risk analyst, plus agriculture,
warehouse/logistics, EV charging and utility/solar developer; a researcher
persona (the 01A-151 primary) and a community-solar coordinator (who fields the
bank's homeowner questions) complete the set.

Nothing here changes the bank, the tools or the expected answers. The output is
a second lens on the same 161 questions, meant for test selection (one worked
example per persona), for the partner conversation about who the MCP server
serves, and for the SME request described in section 5.

## 2. The personas

All eight share one rule inherited from the sources: Global Solar Atlas gives a
long-term average, NASA POWER gives dated historical daily values from 2001.
No persona is told about the future, about prices, costs or incentives, or
about a single roof or field. The two risk-facing personas (P2 and, in part,
P1) work on historical data only; every future-risk question they would
naturally ask is an expected decline, and that is what the tool should return.

| Id | Persona | Organisation | Decisions the answer feeds | Core categories | Family |
|---|---|---|---|---|---|
| P1 | Government energy-policy analyst | State energy office, county or city planning | Which jurisdictions to prioritise in a solar programme; how to describe the resource and recent climate in a public briefing | C, B, E, D, A | public_policy_planning |
| P2 | Climate-risk analyst | Insurer, infrastructure owner, utility | How often hot or heavy-rain days occurred at an asset; how one period compares with another; whether a dated event is in the record | E, D, B, H | climate_risk |
| P3 | Agricultural extension agent | Extension service, farm cooperative | When wet and dry months fall; how a season compared with earlier years; whether a barn or field is a reasonable solar site | D, E, G, A | agriculture |
| P4 | Warehouse and logistics site manager | Logistics, cold storage, data centres | Which candidate site has the better resource and milder temperature profile; whether the average supports a rooftop array | G, B, F, D | warehouse_logistics |
| P5 | EV-charging network planner | Charging-network or fleet operator | Which corridor or town has the stronger resource for solar canopies; how a site compares with the network | G, B, D, F | ev_charging |
| P6 | Utility or solar-developer resource analyst | Utility, developer, consultancy | Whether a site is worth a feasibility study; how GSA PVOUT and NASA POWER irradiance relate; how sites compare | A, B, C, F, D | utility_solar_developer |
| P7 | Climate and atmospheric researcher | University department, research centre | Whether a stored value is suitable to cite; how it was calculated and from which version; what the tools cannot answer | E, D, F, C, H, A | solar_climate_reference |
| P8 | Community-solar programme coordinator | Nonprofit or local-government solar programme | How to answer a resident asking whether solar makes sense at home; which neighbourhoods have the better resource | A, B, D, G | residential_community_solar |

`personas.csv` holds the full record for each: role, organisation type,
decisions, the bank ids of the questions it was assigned (`typical_questions`),
the bank ids of its expected declines (`expected_decline_examples`), the tools
it would use (`sources_tools`), what it must not be told
(`must_not_be_told`), its categories, family and risk framing.

What each persona must not be told, in one line each:

- P1: no ranking presented as a policy recommendation; no costs, incentives or
  prices; nothing about future resource or policy outcomes; no advice for one
  address.
- P2: no future risk, return period or probability; no loss, damage or premium
  estimate; no attribution to climate change; no two-period difference called a
  trend.
- P3: no yield or planting recommendation; no forecast or "this week" answer;
  no irrigation schedule; irradiance is not the output of a specific installation.
- P4: no payback or electricity cost; no roof-structure or engineering advice;
  a resource difference alone does not justify a site choice.
- P5: no charger count, utilisation or demand; no price or incentive; no hourly
  or time-of-day generation.
- P6: no yield guarantee or bankable estimate; no tariff or LCOE; GSA PVOUT and
  NASA POWER irradiance are not numerically interchangeable.
- P7: no value without version, unit and method; no interpolation presented as
  a measurement; no answer outside the stored coverage without an explicit
  decline.
- P8: no site-level advice for one roof; no cost, saving or incentive; no
  installer recommendation — residents are referred to a qualified installer.

## 3. How every question was scored

`score_persona_fit.py` reads `../01A-151-question-generation/question_bank.csv`
and `personas.csv` and writes `question_persona_fit.csv`. The rules are
deliberately simple so that a reviewer can reproduce or argue with any single
score:

1. **Base score by category.** Each persona has a 1–5 score for each of the
   eight categories (5 = core of the job, 1 = would not ask). For example
   category C (regional statistics) is 5 for the policy analyst and 2 for the
   warehouse manager; category E (historical, dated) is 5 for the climate-risk
   analyst and the researcher.
2. **Keyword rules.** Twelve wording rules adjust the scores and may set the
   application family: `ev_charging` (+2 P5), `warehouse_logistics` (+2 P4;
   includes data centres), `agriculture` (+2 P3; "solar farm" excluded),
   `solar_project` (+2 P6: investor, kWp, N kW system), `residential` (+2 P8:
   rooftop, my home), `extremes` (+1 P2, +1 P7: hottest, wettest, increase or
   decrease, change between periods), `future_risk` (+2 P2: 2027 onwards,
   "will be"), `current_year` (+2 P2: 2026, the current incomplete year),
   `jurisdiction` (+1 P1: Virginia, region, map, rank),
   `dated_day` (+1 P7, +1 P2, −1 P6: a single dated day), `provenance` (+2 P7:
   area-weighted, NoData, version, licence, read directly or calculated) and
   `prices_policy` (+1 P1).
3. **Expected decline.** Taken from the bank's own `expected_status`
   (01A-151), not re-derived: `yes` when the expected status is anything but
   available, `partial` when the status is available but only for part of the
   question or with a qualification, otherwise `no`. For a `yes` question every
   score is capped at 2 — nobody gets a useful answer — but the family persona
   is kept at 2 so the question still has an owner.
4. **Best fit.** The highest score wins; ties go to the persona implied by the
   application family, then to persona order.

Scores are clamped to 1–5. The `rules_fired` column names the rules that
touched each row; 36 rows are category base only.

## 4. Results

| Persona | Questions | of which expected declines |
|---|---|---|
| P1 Government energy-policy analyst | 21 | 8 |
| P2 Climate-risk analyst | 16 | 3 |
| P3 Agricultural extension agent | 7 | 2 |
| P4 Warehouse and logistics site manager | 6 | 1 |
| P5 EV-charging network planner | 5 | 1 |
| P6 Utility or solar-developer resource analyst | 38 | 0 |
| P7 Climate and atmospheric researcher | 61 | 24 |
| P8 Community-solar programme coordinator | 7 | 1 |
| Total | 161 | 40 (plus 19 partial) |

| Application family | Questions |
|---|---|
| solar_climate_reference | 84 |
| utility_solar_developer | 19 |
| public_policy_planning | 17 |
| climate_risk | 16 |
| residential_community_solar | 7 |
| agriculture | 7 |
| warehouse_logistics | 6 |
| ev_charging | 5 |

Reading the mapping:

- The bank is heavy on reference lookups (categories A, D, H), so the
  researcher persona takes 61 questions, 24 of them the boundary cases that
  only a researcher checking coverage would ask on purpose.
- All 15 category C (regional) questions go to the policy analyst, 6 of them
  expected declines (map, geographic distribution, threshold, median), plus the
  two electricity-price questions from category H — the policy analyst is the
  persona most exposed to what the area tool cannot do yet.
- The climate-risk analyst owns the period-change and extremes questions
  (B019–B021, B063–B068, B117, B119, B149, B151, B153), the two future-risk
  questions (B089 "Will 2030 be sunnier", B131 "What will the precipitation be
  on 2026-11-15"), both expected declines as the card requires, and the one
  current-year question (B090 "Was 2026 sunnier than the 2001 to 2010
  average"), which asks about the current, incomplete year rather than the
  future and is an expected decline until the bank's decision D2 settles how
  an incomplete year is reported.
- The four applied personas (P3, P4, P5, P8) are small (5–7 each) because the
  bank has few decision-support questions in their wording; each still has at
  least four questions with an available or partial answer and one expected
  decline, which is enough for one worked example and one refusal per persona
  in the test plan.
- Against the 01A-151 customer personas: 46 of 81 "academic" questions stay
  with the researcher, 16 move to the utility/developer analyst and 14 to the
  climate-risk analyst; 14 of 21 "government" questions go to the policy
  analyst; "business" splits across developer (16), warehouse (6), EV (5) and
  others; "nonprofit" splits across researcher (8), community solar (6) and
  agriculture (6). The `previous_customer_persona` column keeps the old label
  on every row.

## 5. SME feedback on the policy persona

The card asks that Dr. Luis E. Ortiz (01A-150) be invited to comment on the
government policy persona. Record so far:

| Date | Step | Result |
|---|---|---|
| 15 Oct 2026 | First outreach to Dr. Ortiz under 01A-150 (also Dr. Kinter and Dr. Dirmeyer) | Declined 20 Oct (Kinter declined 21 Oct; Dirmeyer no reply) |
| 22 Oct 2026 | Second wave under 01A-150: Dr. Kotcher, Dr. Houser, Dr. Sklarew; Prof. Schmidt and the team in cc | Replies awaited by 29 Oct |
| 22 Oct 2026 | Prof. Schmidt set the objective for all faculty contact: we ask what questions researchers and practitioners would naturally put to ClimateGPT; we do not ask anyone to review or validate our work | Governs this request |

The policy-persona request has therefore not been sent yet. It will go to
whichever faculty member accepts under 01A-150, and only as a short question
in Prof. Schmidt's framing: "what would a state or county energy-policy analyst
naturally ask about solar resource and recent climate?" — not a review of the
persona or of this mapping. The text will be read by a teammate before sending
and Prof. Schmidt copied, as agreed on 22 Oct. The reply, or its absence by the
01A-150 deadline, will be recorded in this section and in the 01A-150 log; the
persona will be revised only if the reply changes what P1 would ask or must
not be told.

## 6. Files

- `personas.csv` — eight personas, all fields.
- `question_persona_fit.csv` — 161 rows: `bank_id`, `category_id`, `question`,
  `P1_score`…`P8_score`, `best_fit_persona`, `best_fit_persona_name`,
  `application_family`, `expected_decline` (yes / partial / no),
  `expected_status` (copied from the bank), `rules_fired`,
  `previous_customer_persona`.
- `score_persona_fit.py` — regenerates the mapping:
  `python docs/testing/01A-165-job-personas/score_persona_fit.py` from the
  repository root. No dependencies beyond the standard library.

## 7. Exit criteria

| Criterion (card) | Status | Where |
|---|---|---|
| At least six job-specific personas, including a government policy analyst and a climate-risk analyst | Done — eight personas, P1 and P2 are the two named ones; agriculture (P3), warehouse/logistics (P4), EV charging (P5) and utility/solar developer (P6) included | `personas.csv`, section 2 |
| Each persona documented with role and organisation, decisions, typical questions, sources and tools, what it must not be told, and categories A–H | Done — all fields filled for all eight | `personas.csv` |
| Risk personas defined on historical data; future-risk questions are expected declines | Done — P2 risk framing recorded; the future questions B089 and B131 (and the current-year question B090) mapped to P2 as expected declines | `personas.csv` (`risk_framing`), section 4 |
| Every bank question re-scored for best-fit persona and application family | Done — 161 of 161 rows, reproducible by the script | `question_persona_fit.csv` |
| SME feedback on the policy persona requested and recorded | Open — Dr. Ortiz declined under 01A-150 on 20 Oct; request will go to the faculty member who accepts, in the agreed framing, with teammate review and Prof. Schmidt in cc; outcome to be recorded here | section 5 |
| Reviewed pull request | Open — PR opened for review | PR |
| Independent verification | Open — verifier runs the script and checks that the CSV is reproduced unchanged (LF line endings, as `.gitattributes` requires for `*.csv`) and that the counts in section 4 match | this README |

## 8. Limits

- The scores are rule-based and were tuned by reading all 161 assignments once;
  they are a defensible first mapping, not a survey of real practitioners. The
  SME step in section 5 is the only external check planned.
- Personas P3, P4, P5 and P8 have few questions because the bank has few in
  their wording; adding questions is a 01A-151 change, not part of this task.
- The bank's `expected_status` is taken as given; where 01A-151 marks a status
  "to be fixed by decision D2" or "by 01A-116", this mapping records it as an
  expected decline and will follow the bank when those are settled.
