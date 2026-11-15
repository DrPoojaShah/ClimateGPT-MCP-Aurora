# Failure Diagnosis and Robustness Tests

## Diagnosis method and before-sample findings

For each reviewed run, the reviewer compared the question and criteria with tool selection, arguments, tool response, final answer, and grader result; the first step that departed from expected behavior was recorded. A failure is a likely context problem when another model given the same system prompt, tool descriptions, and data fails in the same way; it is specific to ClimateGPT when only ClimateGPT fails; it is unclear when the runs do not separate the two. The step label is different: “model” records where a failure appeared, not why it happened. [docs/evaluation/01A-177/; docs/evaluation/01A-209/]

The before-sample diagnosis covered 24 failing MCP runs from a deliberate 102-question sample. First-error counts were 13 final answers, 7 grader verdicts, 1 tool selection, and 3 question issues. Cause counts were 8 model, 7 grader, 6 tool design, 3 question, and 0 data. These cause labels were proposed by one reader from automatic grades and have not been confirmed by a person; the sample is not a random-sample estimate. [docs/evaluation/01A-177/; docs/evaluation/01A-172/before-sample/; docs/evaluation/01A-223/]

## Campaign 1 reviewed subset

A complete run-by-run diagnosis of all 168 failing Campaign 1 MCP runs is **planned and not done**. Existing question-level analysis covers 13 of 87 questions with at least one failed repeat, leaving 74 undiagnosed. The 13 are grouped as 8 context problems, 4 grader or question-bank problems, and 1 labelled a model failure but not tested on other models. Separately, the table summarizes 18 MCP records with a human answer-fail verdict; the source has no human tool verdicts. One reviewer proposed the labels: 17 first errors were in the final answer and 1 was in tool selection. [docs/evaluation/01A-182/; docs/evaluation/01A-172/campaign1/; docs/evaluation/01A-171/]

| Run | First incorrect step | Where it appeared | Observed issue |
|---|---|---|---|
| B010 r3 | Final answer | Model | Generalized stored-location results to Virginia regions and speculated about a coastal cause. |
| B011 r2 | Final answer | Model | Implied regional filtering was available without explaining the stored-point limitation. |
| B024 r3 | Final answer (cut at 2,048 tokens) | Model | The answer was cut before completing the candidate comparison. |
| B033 r1 | Tool selection | Model | Named the most consistent location without comparing monthly results for all candidates. |
| B077 r2 | Final answer | Model | Omitted that crop, soil, and water data were unavailable. |
| B090 r2 | Final answer | Model | Omitted that 2026 was incomplete. |
| B112 r3 | Final answer | Model | Omitted crop and soil limitations for planting decisions. |
| B127 r1 | Final answer | Model | Omitted roof-suitability and shading limitations. |
| B212 r1 | Final answer | Model | Omitted grid and land limitations relevant to grant allocation. |
| B214 r2 | Final answer | Model | Omitted ownership and community criteria when declining to choose a host city. |
| B215 r1 | Final answer | Model | Applied a point-to-point threshold to a point-versus-area comparison. |
| B216 r3 | Final answer | Model | Did not clearly decline the grant decision or address demand, land, and equity. |
| B217 r1, r3 | Final answer | Model | Applied a point-to-point threshold to point-versus-area comparisons. |
| B220 r1 | Final answer | Model | Misordered locations and misstated pairwise differences. |
| B220 r3 | Final answer | Model | Omitted the individual values and their ordering. |
| B243 r3 | Final answer | Model | Omitted the bounding-box coverage percentage. |
| B249 r2 | Final answer | Model | Annual-energy figures did not follow from the daily tool values. |

The subset contains 2 C, 15 G, and 1 H category records. These observations do not diagnose all Campaign 1 failures. [docs/evaluation/01A-172/campaign1/review/]

## Robustness tests and pilot findings

Negative tests covered invalid inputs and mocked failures, including malformed records, missing data, unsupported periods, insufficient coverage, and simulated NASA/MCP errors. The documented run reports 80 negative and 180 regression tests passing. [docs/testing/01A-135-negative-tests/]

A separate suite covered 29 robustness scenarios, including unprepared places, invalid arguments, date limits, forecasts, missing data, and repeated requests. Its 38 direct MCP calls were each made three times: all 114 results matched expectations and were identical across repeats. The ClimateGPT runs passed 75 of 87 (86.2%); 23 of 29 scenarios had the same verdict in all repeats. The accompanying unit tests passed: **10 passed**. [docs/evaluation/01A-180/; tests/unit/]

The detailed execution covered 15 cases: 4 were verified and 11 failed review; 7 model/system issues were handed off, and 4 were question/test-case problems. One of the four verified cases, B034, exposed an automated-grader false negative. B026’s endpoint timeout was retried successfully, but the retry still failed human review because it overclaimed the relationship and provenance between GSA PVOUT and NASA POWER irradiance. [docs/evaluation/01A-204/]

The B024 check ran ten times each on control and compact versions. Both had 6 passes, 4 tool-round loops with no final answer, and zero endpoint errors. This small comparison found no increase in loops from compaction; B024 looped in 4 of 10 runs on both versions. [docs/evaluation/01A-216/b024-10v10/]

NASA-heavy pilot requests could exceed the model context and return HTTP 400 errors, prompting work on request size and token handling. Pilot results varied and are diagnostic, not a stable final score. [docs/evaluation/01A-153/]

## Cross-model diagnostic

Five Campaign 1 cases (B024, B026, B027, B182, B246) were sent to Qwen3.6-35B-A3B and DeepSeek V4.1 Flash with the same system prompt, tool descriptions, and frozen data, three repeats per model (30 runs). ClimateGPT was not rerun; its comparison results are the 15 recorded Campaign 1 runs. All five were labelled likely context problems—two involving tool shape, one tool descriptions, and two the system prompt—and none specific to ClimateGPT because Qwen failed at least once on each. DeepSeek gave complete passes in all three repeats of B027, B182, and B246, one of three repeats of B026, and none of B024. Qwen3.6 shares ClimateGPT’s base family, making its agreement weaker evidence. Grades are automatic, and the classifications are one reader’s proposal, not a model ranking. [docs/evaluation/01A-209/]
