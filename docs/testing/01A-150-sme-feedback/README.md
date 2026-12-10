# 01A-150 - Subject-matter expert feedback on the question categories

| | |
|---|---|
| User story | 01A-130 - Establish a Scientifically Grounded, Requirements-Traceable, and Automated ClimateGPT Testing and Evaluation Framework |
| Task | 01A-150 - Obtain Solar/Climate Subject-Matter Expert Feedback |
| Owner | Bhuvan Sri Sai Damarla |
| Inputs | Partner and professor feedback of 13 October 2026; question categories (01A-149); question bank and persona review (01A-151, `../01A-151-question-generation/personas/README.md` section 4) |
| Feeds | 01A-149 (category revisions), 01A-151 (expert score overrides in `personas/persona_question_scores.csv`), 01A-137 (Sprint 4 plan), Sprint 3 report |
| Written | 17 October 2026; last updated 12 November 2026 |

## 1. Why this task exists

At the partner meeting on 13 October 2026, Erasmus.ai (Petrus) reviewed the 16 representative questions and found them reasonable, but said he is not a solar-domain expert and could not rank solar questions by importance. Professor Schmidt recommended that the team ask George Mason College of Science faculty about realistic categories of solar questions, and offered to be referenced as the introduction. Both were explicit that the expert is not asked to write questions; the team generates and verifies those within validated categories.

What the expert is asked to validate, in the words of the meeting record:

1. the scientifically meaningful categories of solar and climate questions, and any that are missing;
2. which questions a real researcher, planner or analyst would ask (realistic analytical questions);
3. the interpretation of the solar and climate variables;
4. appropriate comparisons and common user misconceptions;
5. the boundaries that the two datasets cannot support.

## 2. Candidates

Candidates come from the persona review in 01A-151 (12 GMU faculty). Each person below was re-checked on an official gmu.edu page on 16 October 2026; titles and addresses are copied from those pages.

| # | Name | Title and unit | Why they fit | Categories | Source page |
|---|---|---|---|---|---|
| 1 | Luis E. Ortiz | Assistant Professor, Atmospheric, Oceanic and Earth Sciences (College of Science); COLA; co-director, Virginia Climate Center and Virginia State Climate Office | Urban climate and energy; turns climate science into decisions for Virginia localities; energy demand | G, C, D; realism of planner and government questions | science.gmu.edu/directory/luis-ortiz; vaclimate.gmu.edu/virginia-state-climate-office |
| 2 | Paul A. Dirmeyer | Distinguished University Professor, AOES (College of Science); COLA | Land-atmosphere interaction, hydrologic cycle, climate variability and predictability | D, E, H (NASA POWER); variable interpretation | science.gmu.edu/directory/paul-dirmeyer |
| 3 | Liling Huang | Associate Professor, Electrical and Computer Engineering; Dominion Energy Faculty Fellow; Virginia Climate Center faculty affiliate | Power and energy systems; supports renewable-energy projects at Mason as a subject-matter expert | A, B, G (solar engineering) | ece.gmu.edu/profiles/lhuang20; vaclimate.gmu.edu/team |
| 4 | James L. Kinter | Professor, AOES; Director, COLA; co-director, Virginia Climate Center and Virginia State Climate Office | Climate variability and predictability; partnerships with local decision-makers | E, H | AOES faculty list; vaclimate.gmu.edu |
| 5 | Daniel Q. Tong | Associate Professor, Atmospheric Chemistry and Aerosols, AOES; CSER | Clouds and aerosols: the difference between all-sky and clear-sky irradiance | A, F | science.gmu.edu/directory/daniel-tong |
| 6 | Paul Houser | Professor, Geography and Geoinformation Science (College of Science); former NASA GSFC Hydrological Sciences branch head | Remote sensing, data assimilation, decision-support tool design; limits of gridded products | H, C | science.gmu.edu/directory/paul-houser |
| 7 | Jennifer F. Sklarew | Assistant Professor, Environmental Science and Policy (College of Science) | Energy and sustainability policy; food-energy-water-climate nexus | G, nonprofit and agriculture personas | science.gmu.edu/directory/jennifer-sklarew |
| 8 | John Kotcher | Research Associate Professor, Communication; Director, Center for Climate Change Communication (Mason 4C) | How the public understands and asks about climate; misconceptions the answers should guard against | realism of questions across personas; misconceptions (point 5) | communication.gmu.edu/people/jkotcher (checked 22 October 2026) |

First wave (sent): Ortiz, Kinter and Dirmeyer, the climate-science side. All three declined (see section 4), so the second wave was chosen from different units: Kotcher (public questions and misconceptions), Houser (NASA gridded data and its limits) and Sklarew (energy and policy decision support). Huang (solar engineering) and Tong remain available for a third wave. Also noted: Alice Fox, Associate Director for Community Engagement, Virginia State Climate Office, whose role is to shape climate questions with Virginians; reachable through Ortiz or the Center's contact form.

Changes from the 01A-151 list: Ortiz and Tong added; Zhang (Schar School) and Yang (GGS) kept as back-ups.

## 3. What was sent

First wave: each expert received the same email (Professor Schmidt in copy) with one personalised sentence and one attachment, the expert review sheet (`expert_review_sheet.md` in this folder; sent as a three-page PDF). The email asks for about 30 minutes, by email or a short call, on the six points in section 1, and states that comments will be recorded with the expert's name and date, or as anonymous faculty input if preferred.

Second wave (22 October, Professor Schmidt in copy): one short email to the three experts together, asking only for about 30 minutes of help with the evaluation and naming Professor Schmidt's suggestion; the review sheet and the six points are sent to whoever agrees. The shorter form was chosen after three declines of the full request.

Change of framing (22 October): Professor Schmidt asked that the request be about the kinds of questions researchers and practitioners would naturally ask a system like ClimateGPT, not a review or validation of the team's work, and that each outreach email be read by a teammate first and copy him. Later emails follow this. `expert_review_sheet.md` is kept as the record of what the first wave received and is not sent again.

Reply to Dr. Houser (after his acceptance on 23 October, same thread, Professor Schmidt and the team in copy, no attachment), asking four questions:

1. which questions someone working on solar energy or local climate usually starts with for a specific place;
2. what a state or county energy planner or policy analyst would want to ask;
3. what someone assessing climate risk for communities or infrastructure would want to know about past conditions, such as extreme heat or heavy rainfall;
4. which questions a system like this should decline or answer with caution (for example forecasts or costs), and the common misunderstandings behind them.

It offered a short email reply or a 20 to 30 minute conversation, in person or on Teams.

The review sheet contains: what the two datasets hold and what the team does not claim; the eight categories with what each answer is judged on; eleven sample questions (one or two per category) with the expected behaviour; and how the feedback will be used.

## 4. Outreach log

| Date | Person | Channel | Status | Reply date | Notes |
|---|---|---|---|---|---|
| 2026-10-14 | Professor Schmidt | email | sent | | permission to reference him as the source of the suggestion |
| 2026-10-15 | Luis Ortiz | email, full request with sheet | declined | before 22 Oct | unable to help |
| 2026-10-15 | James Kinter | email, full request with sheet | declined | before 22 Oct | unable to help |
| 2026-10-15 | Paul Dirmeyer | email, full request with sheet | declined | before 22 Oct | unable to help |
| 2026-10-22 | John Kotcher, Paul Houser, Jennifer Sklarew (one email) | email, short request, no attachment | sent | | reply requested |
| 2026-10-22 | Paul Houser | reply to the second-wave email | accepted | 2026-10-23 | "happy to help" |
| 2026-10-22 | John Kotcher | second-wave email | no reply | | |
| 2026-10-22 | Jennifer Sklarew | second-wave email | no reply | | |
| after 2026-10-23 | Paul Houser | reply in the same thread, four questions (section 3), Professor Schmidt in copy | sent | | no answer as of 12 November 2026 |
| 2026-11-04 | Paul Houser | short follow-up in the same thread | prepared | | asks for a reply on any one question, or a 15-minute call |

Result of the second wave: Dr. Houser accepted; Kotcher and Sklarew did not reply. In total, one of six experts contacted agreed to help, and none answered the questions. Final result on 12 November 2026: no expert feedback was received. Liling Huang and Daniel Tong, the third-wave reserve, were not contacted.

## 5. Feedback received

For each reply: date, name (or "anonymous faculty input"), channel, and the feedback against the six points. Verbatim where the expert wrote, paraphrased where it was a call, marked as such.

Dr. Paul Houser (Geography and Geoinformation Science) agreed to help on 23 October 2026. No answers to the four questions had arrived by 12 November 2026.

**Final result: no expert feedback was received.** Six experts were contacted, one agreed to help, and none answered the questions. Any later answer, and any change it leads to, is recorded by 01A-184 (Sprint 4 expert feedback); this file stays the record of the outreach.

## 6. Revisions made from the feedback

Each change names the file it touched: category definitions in `../01A-149-question-categories/README.md` and `question_categories.csv`; expert score overrides in `../01A-151-question-generation/personas/persona_question_scores.csv`; question wording in `../01A-151-question-generation/question_bank.csv`.

_None: no expert feedback was received._

## 7. Unresolved scientific questions and limitations

Points raised by an expert that the team cannot resolve in Sprint 3, with the reason and where they are carried (Sprint 4 plan, limitations register).

No expert raised a point, because no expert feedback was received. The limitation is the missing input itself: the question categories, the personas and the question bank have no review by an outside expert. It is stated in the limitations section of the Sprint 4 report.

## 8. Exit criteria

| Criterion | Status | Evidence |
|---|---|---|
| Potential experts identified | done | section 2 |
| Outreach prepared and initiated, with Professor Schmidt's guidance | done: first wave sent and declined, second wave sent 22 October | sections 3 and 4 |
| Categories and representative questions shared | with the first-wave email; to the second wave on acceptance | `expert_review_sheet.md` |
| Feedback on relevance, missing categories, realistic use cases requested | in the email, points 1-3 | section 3 |
| Feedback on dataset interpretation and limitations requested | in the email, points 4-6 | section 3 |
| Feedback documented, or unsuccessful attempts recorded | done for 01A-150: five experts did not take part, and one accepted but had not answered by 12 November 2026, so no expert feedback was received; any later answer is carried by 01A-184 | sections 4 and 5 |
| Categories and assumptions updated | carried to 01A-184 (no feedback received) | section 6 |
| Unresolved questions and limitations documented | carried to 01A-184; the lack of external expert input is stated as a limitation in the Sprint 4 report | section 7 |
| Independent team review | 01A-150 verified by Pooja (closed 25 October 2026); this record through its pull request | card and pull request |

## Redaction (10 December 2026)

For the final submission the contact line of `expert_review_sheet.md` no longer gives a personal email address; nothing else changed. SHA-256 before: `948fc9354c5728307d822d9e4cfaec401c1ba9e96ed3192375c5558c9d13855e`; after: `920cbb3687bc8375e745fd3531a86414c721826edbbc8a32ac134dc8ec868fa9`.
