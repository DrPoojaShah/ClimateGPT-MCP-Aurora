# Evaluation index

Every folder below holds one evaluation task's write-up and its evidence (run JSON, logs, grading tables). Folders are named after their YouTrack task (project 01A).

**Start here for the final results:** [01A-182](01A-182/README.md) (Campaign 1 results), [01A-174](01A-174/README.md) (Campaign 2), [01A-258](01A-258/README.md) (Campaign 2 grading and Campaign 1 human-review data) and [01A-218](01A-218/README.md) (tokens and optimization case study). The repository [README](../../README.md#results) summarises the numbers.

Status: **final** = source of a number in the final report; **supporting** = method, preparation or diagnosis behind the final results; **experiment** = measured option that was not adopted, or adopted off by default.

## Setup and pilot

| Folder | What it is | Status |
|---|---|---|
| [01A-152](01A-152/README.md) | ClimateGPT with and without the MCP tools: runner and smoke set | supporting |
| [01A-153](01A-153/README.md) | Controlled evaluation pilot and capacity check | supporting |
| [01A-154](01A-154/README.md) | Acceptable-answer rules for open-ended and cross-tool answers | supporting |
| [01A-169](01A-169/README.md) | Multi-turn evaluation conversations | supporting |
| [01A-170](01A-170/README.md) | Smoke test and freeze of the evaluation version and question set | supporting |
| [01A-210](01A-210/README.md) | Recording end-to-end steps and model reasoning for every run | supporting |
| [01A-224](01A-224/README.md) | Re-freeze of the evaluation version before Campaign 1 | supporting |

## Campaign 1

| Folder | What it is | Status |
|---|---|---|
| [01A-171](01A-171/README.md) | Campaign 1 runs (baseline and MCP, three repeats) | final |
| [01A-172](01A-172/README.md) | Campaign 1 grading and first results table | final |
| [01A-173](01A-173/README.md) | Second independent review and grader agreement | final |
| [01A-182](01A-182/README.md) | Campaign 1 results by configuration, category, difficulty and persona | final |
| [01A-179](01A-179/README.md) | Grader-rule and question-wording corrections found in Campaign 1 | supporting |
| [01A-grader-improvements](01A-grader-improvements/README.md) | Grader improvements from the Campaign 1 human reviews | supporting |

## Campaign 2

| Folder | What it is | Status |
|---|---|---|
| [01A-174](01A-174/README.md) | Campaign 2: short tool descriptions, today's date and memory | final |
| [01A-258](01A-258/README.md) | Campaign 2 grading and Campaign 1 human-review data | final |
| [01A-221](01A-221/README.md) | Client-side conversation memory used in Campaign 2 | supporting |
| [01A-222](01A-222/README.md) | One-hour evaluation sample | supporting |
| [01A-223](01A-223/README.md) | Frozen version on the 102-question sample | supporting |
| [01A-271](01A-271/README.md) | Run time per question, Campaign 1 vs Campaign 2 | final |
| [01A-runtime-analysis](01A-runtime-analysis/README.md) | Where the run time goes in both campaigns | final |

## Request size, context limit and performance

| Folder | What it is | Status |
|---|---|---|
| [01A-211](01A-211/README.md) | Root cause of the pilot HTTP 400 errors (context limit) | final |
| [01A-215](01A-215/README.md) | Token profile of every ClimateGPT request | final |
| [01A-218](01A-218/README.md) | Tokens and optimization case study | final |
| [01A-220](01A-220/README.md) | Pre-send token gate and offline token replay | supporting |
| [01A-176](01A-176/README.md) | Compact NASA POWER tool results | supporting |
| [01A-216](01A-216/README.md) | Compact the remaining large tool results | supporting |
| [01A-217](01A-217/README.md) | Limits on tool-call rounds and repeated calls | supporting |
| [01A-212](01A-212/README.md) | Stop the NASA POWER store scan in `list_places()` | supporting |
| [01A-219](01A-219/README.md) | Index the NASA POWER store once per version | supporting |
| [01A-token-size-experiment](01A-token-size-experiment/README.md) | Profile of requests above 8,000 tokens | experiment |

## Failure diagnosis, robustness and comparison

| Folder | What it is | Status |
|---|---|---|
| [01A-155](01A-155/README.md) | Diagnosis of evaluation failures by cause | supporting |
| [01A-177](01A-177/README.md) | Failures by first incorrect step and cause | supporting |
| [01A-209](01A-209/README.md) | Cross-model diagnostic of Campaign 1 failures | supporting |
| [01A-233](01A-233/README.md) | Failure diagnosis and robustness tests | supporting |
| [01A-180](01A-180/README.md) | Robustness and reliability tests | supporting |
| [01A-204](01A-204/README.md) | Remaining detailed test execution | supporting |
| [01A-183](01A-183/README.md) | Comparison with existing approaches | supporting |
| [01A-268](01A-268/evidence/docker-clean-main-20261119T024928Z/README.md) | Clean Docker run of `main` (evidence only) | supporting |

## Archive: experiments not used in the final configuration

| Folder | What it is | Status |
|---|---|---|
| [archive/place-code-convention](archive/place-code-convention/README.md) | GeoNames / ISO place codes (`TEAM_AURORA_PLACE_CODES`, off by default) | experiment |
| [archive/sqlite-nasa-index](archive/sqlite-nasa-index/README.md) | One indexed SQLite store (`NASA_POWER_SQLITE`, off by default) | experiment |
| [archive/system-prompt-date-schema-optimisation](archive/system-prompt-date-schema-optimisation/README.md) | Prompt and schema variants; the short descriptions and date were adopted in Campaign 2 | experiment |
