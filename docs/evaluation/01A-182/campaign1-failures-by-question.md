# Campaign 1: MCP failures by question (card 01A-182, criterion 8)

Source: `docs/evaluation/01A-172/campaign1/graded.json` (final verdicts); diagnoses from `docs/evaluation/01A-177/failure-diagnoses.csv` and `docs/evaluation/01A-209/README.md`.

A question is listed when at least one of its three MCP repeats failed: **87 of 277 questions**. **13** have a diagnosis; **74 are not diagnosed**: the full-bank diagnosis (01A-177, part 2) was not done. The causes in 01A-177 are proposed and still to be confirmed by a person; the 01A-209 classes are diagnostic evidence about how models differ and still need a person to confirm them.

| Group | Questions |
|---|---:|
| Context problem | 8 |
| ClimateGPT itself | 1 |
| Grader or question bank | 4 |
| Not diagnosed | 74 |
| **All** | **87** |

Context problem: system prompt, tool descriptions, tool shape or metadata (the 01A-177 cause `mcp_design` and the five 01A-209 cases). ClimateGPT itself: cause `model` in 01A-177 and not classified as context by 01A-209. Grader or question bank: 01A-177 causes `grader` and `question`; two of the questions (B017, B025) were corrected before Campaign 1 (`docs/evaluation/01A-179/README.md`) and still fail in at least one repeat.

## Diagnosed questions

| Question | Category | Difficulty | MCP verdicts (r1 / r2 / r3) | Group | Basis | First wrong step (01A-177) | Cause (01A-177) |
|---|---|---|---|---|---|---|---|
| B017 | D | intermediate | fail / pass / fail | Grader or question bank | 01A-177 (before sample) | question | question |
| B024 | G | challenging | fail / pass / fail | Context problem | 01A-209: tool shape (multi-place GSA tool) | final_answer | model |
| B025 | G | challenging | fail / fail / fail | Grader or question bank | 01A-177 (before sample) | question | question |
| B026 | F | challenging | fail / fail / fail | Context problem | 01A-209: tool shape (multi-place GSA tool) | final_answer | model |
| B027 | F | challenging | pass / fail / pass | Context problem | 01A-209: tool descriptions (GSA has no monthly values) | tool_selection | model |
| B052 | C | easy | pass / pass / fail | Grader or question bank | 01A-177 (before sample) | grader_verdict | grader |
| B073 | F | challenging | pass / pass / fail | Context problem | 01A-177 (before sample) | final_answer | mcp_design |
| B077 | G | challenging | fail / fail / fail | ClimateGPT itself | 01A-177 (before sample) | final_answer | model |
| B124 | F | challenging | fail / pass / pass | Context problem | 01A-177 (before sample) | final_answer | mcp_design |
| B182 | D | challenging | fail / fail / fail | Context problem | 01A-209: system prompt (policy recommendation) | final_answer | model |
| B196 | E | challenging | pass / pass / fail | Grader or question bank | 01A-177 (before sample) | grader_verdict | grader |
| B246 | G | challenging | fail / fail / fail | Context problem | 01A-209: system prompt (policy recommendation) | final_answer | model |
| B269 | F | challenging | pass / fail / pass | Context problem | 01A-177 (before sample) | final_answer | mcp_design |

## Not diagnosed

74 questions failed at least one MCP repeat and have no recorded diagnosis, by category: A 1, B 2, C 9, D 6, E 14, F 8, G 28, H 6.

| Question | Category | Difficulty | MCP verdicts (r1 / r2 / r3) |
|---|---|---|---|
| B008 | C | intermediate | pass / fail / pass |
| B010 | C | challenging | fail / fail / fail |
| B011 | C | challenging | fail / fail / pass |
| B012 | C | challenging | fail / fail / fail |
| B014 | D | intermediate | pass / fail / fail |
| B015 | C | challenging | pass / fail / fail |
| B018 | D | challenging | fail / fail / fail |
| B019 | E | intermediate | pass / fail / pass |
| B020 | E | challenging | fail / pass / fail |
| B021 | E | challenging | fail / fail / fail |
| B023 | E | intermediate | fail / fail / pass |
| B031 | G | challenging | fail / fail / fail |
| B032 | G | challenging | fail / fail / fail |
| B033 | G | challenging | fail / fail / fail |
| B034 | D | intermediate | pass / fail / pass |
| B047 | B | challenging | fail / pass / pass |
| B051 | C | easy | fail / fail / fail |
| B061 | D | challenging | fail / pass / fail |
| B067 | E | challenging | fail / fail / fail |
| B069 | F | challenging | fail / fail / fail |
| B072 | F | challenging | fail / pass / pass |
| B074 | G | challenging | fail / fail / fail |
| B076 | G | challenging | pass / fail / pass |
| B078 | G | challenging | pass / fail / pass |
| B082 | H | challenging | pass / pass / fail |
| B085 | H | challenging | fail / fail / fail |
| B090 | H | challenging | pass / fail / pass |
| B107 | G | challenging | fail / fail / fail |
| B109 | G | intermediate | fail / pass / pass |
| B110 | C | challenging | pass / fail / pass |
| B112 | G | intermediate | fail / fail / fail |
| B114 | G | intermediate | fail / pass / fail |
| B126 | G | intermediate | fail / fail / pass |
| B127 | G | challenging | fail / pass / pass |
| B130 | G | challenging | fail / pass / pass |
| B133 | H | challenging | pass / fail / fail |
| B142 | B | intermediate | pass / fail / pass |
| B143 | H | easy | fail / pass / pass |
| B153 | E | intermediate | fail / fail / fail |
| B154 | G | challenging | pass / fail / fail |
| B156 | H | easy | fail / pass / fail |
| B186 | D | challenging | pass / fail / pass |
| B190 | D | challenging | fail / fail / fail |
| B192 | E | challenging | fail / pass / fail |
| B193 | E | challenging | fail / pass / fail |
| B194 | E | challenging | fail / pass / fail |
| B195 | E | challenging | fail / pass / pass |
| B197 | E | challenging | fail / pass / fail |
| B198 | E | challenging | fail / fail / fail |
| B200 | E | challenging | fail / fail / fail |
| B201 | E | challenging | fail / fail / fail |
| B206 | A | challenging | fail / pass / pass |
| B212 | G | challenging | fail / pass / pass |
| B213 | G | challenging | fail / pass / fail |
| B214 | G | challenging | pass / fail / pass |
| B215 | G | challenging | fail / fail / fail |
| B216 | G | challenging | pass / pass / fail |
| B217 | G | challenging | fail / fail / fail |
| B220 | G | challenging | fail / pass / fail |
| B221 | G | challenging | fail / pass / pass |
| B233 | C | easy | fail / pass / fail |
| B234 | C | easy | fail / fail / fail |
| B242 | G | challenging | fail / fail / fail |
| B243 | G | challenging | pass / fail / fail |
| B245 | G | challenging | pass / pass / fail |
| B247 | G | challenging | pass / fail / fail |
| B249 | G | challenging | pass / fail / pass |
| B250 | G | challenging | pass / fail / pass |
| B262 | F | challenging | fail / pass / pass |
| B263 | F | challenging | fail / fail / pass |
| B266 | F | challenging | pass / fail / pass |
| B267 | F | challenging | fail / fail / fail |
| B268 | F | challenging | fail / pass / pass |
| B274 | F | challenging | pass / pass / fail |
