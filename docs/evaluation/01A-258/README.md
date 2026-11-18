# 01A-258: Campaign 2 grading and Campaign 1 human-review data


## Campaign 2 results are automatic


Campaign 2 was graded automatically with the 01A-172.4 checklist pipeline. The result was 701 of 831 MCP runs passing (84.4%), with 363 of 831 runs flagged and no grading errors. This is an automatic checklist score; it is not a human-reviewed result and must not be presented as a proven accuracy improvement. The separate 01A-216.2 runner-verdict comparison is also automatic and is reported separately in the [Campaign 2 evidence](../01A-174/README.md).


Campaign 2 completed 831 runs across 277 questions and three repeats, with 1,755 model requests. Its batch runtime was 111.5 minutes. Those execution and token/runtime measures are distinct from the automatic grading score.


## Campaign 1 human-review record


Campaign 1’s final verdict record contains 59 runs scored directly by people: 38 in review part 2 and 21 in part 3. Those human-scored reviews changed 20 answer verdicts (17 pass to fail and 3 fail to pass); see the [changed-verdict comparison](../01A-grader-improvements/changed_verdicts.csv) and [cause summary](../01A-grader-improvements/cause_summary.json). The 43 part 1 verdicts were drafted by a language model and adopted by a reviewer; they are recorded separately as model-drafted and are not included in the 59 or the 20 changes above.


The recorded causes were: missing required limit or decision criterion (7); required value, count or ordering missing or wrong (4); grader too strict, correct answer failed (3); point-versus-area comparison judged with the 5% threshold (3); unsupported or incorrect added content (3). See the [cause summary](../01A-grader-improvements/cause_summary.json). Reviewers recorded the human answer verdict, any human tool verdict, a note, and their reviewer login. The original automatic reasons remain in the evidence, so the change and rationale can be traced by run.


The two scorings of the 30-answer blind sample agreed on 23 answers (76.7%, Cohen’s κ = 0.53). This is inter-reviewer agreement, not a pass rate. The second reviewer’s report and the agreement summaries give the comparisons with the automatic and AI-agreed verdicts.


## Evidence files and fields


- [Final graded Campaign 1 runs](../01A-172/campaign1/graded.json): source labels automatic, human, human_model_drafted, and ai_agreed; nested human verdicts and notes; final verdict and source.
- [Final Campaign 1 result table](../01A-172/campaign1/results.md): final totals by mode and verdict source.
- [Review part 2](../01A-172/campaign1/review/review-2-part2.csv) and [review part 3](../01A-172/campaign1/review/review-2-part3.csv): person-scored rows, human_answer_verdict, human_tool_verdict, human_note, reviewer, and retained automatic reasons.
- [Review part 1](../01A-172/campaign1/review/review-2-part1.csv): 43 model-drafted verdicts, marked in verdict_drafted_by.
- [First blind scoring](../01A-172/campaign1/blind-sample.csv), [second blind scoring](../01A-172/campaign1/blind-sample-second.csv), [second-review report](../01A-172/campaign1/second-review.md), and [agreement summaries](../01A-172/campaign1/agreement.json) and [second-review agreement](../01A-172/campaign1/agreement-second-review.json).
- [Review process and final verdict explanation](../01A-172/README.md) and [01A-173 independent second-review record](../01A-173/README.md).


## Report and presentation audit


On 18 November 2026, I checked the updated Sprint 4 report and both updated presentation decks against the Campaign 2 evidence. The report is in Teams `REPORTS/`: [TeamAurora_ProjectReport_Sprint4_2026-11-18.docx](https://gmuedu.sharepoint.com/:w:/r/sites/Fall-2026-DAEN-690-001-GRP-TeamA2/Shared%20Documents/REPORTS/TeamAurora_ProjectReport_Sprint4_2026-11-18.docx?d=w2dd9d3603a354b8d9187eb3eb6ae22ac&csf=1&web=1&e=CMkPwo). The decks are in Teams `PROJECT PRESENTATION/SPRINT 5/Week 1 Presentations/`: [TeamAurora_PartnerMeeting_2026-11-17_2026-11-18.pptx](https://gmuedu.sharepoint.com/:p:/r/sites/Fall-2026-DAEN-690-001-GRP-TeamA2/Shared%20Documents/PROJECT%20PRESENTATION/SPRINT%205/Week%201%20Presentations/TeamAurora_PartnerMeeting_2026-11-17_2026-11-18.pptx?d=w590d71a49b524648998561bfd78323c1&csf=1&web=1&e=wuwcSY) and [TeamAurora_InClass_Status_2026-11-16_2026-11-18.pptx](https://gmuedu.sharepoint.com/:p:/r/sites/Fall-2026-DAEN-690-001-GRP-TeamA2/Shared%20Documents/PROJECT%20PRESENTATION/SPRINT%205/Week%201%20Presentations/TeamAurora_InClass_Status_2026-11-16_2026-11-18.pptx?d=w9f0fb2e5d4954920a0cbe45269953054&csf=1&web=1&e=dreup4). The updated files label Campaign 2 figures as automatic with denominators and remove wording that suggests Campaign 2 human review is pending; Campaign 1 human-review figures remain separate.

