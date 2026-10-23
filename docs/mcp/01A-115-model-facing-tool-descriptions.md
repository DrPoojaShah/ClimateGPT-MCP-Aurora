# 01A-115: Model-Facing Tool and Parameter Descriptions

## Purpose

ClimateGPT chooses and calls a tool using only the tool name, the tool
description and the parameter schema. Before this task the descriptions were
written for developers (for example "Records are served unchanged from the
processed 01A-77 artifact"), and no parameter had a description. This task
rewrites them for the model. The tool names, parameters and responses are
unchanged (ADR-0003).

## What changed

All model-facing text is in `src/mcp/tool_descriptions.py`, so it can be
reviewed in one place. `src/mcp/server.py` passes each tool its description
and each parameter its description through `Field(description=...)`. The
valid place and area names stay in the schema `enum` that the server builds
from the prepared data (01A-147), so the text never repeats a list that could
go out of date.

| | Before | After |
|---|---|---|
| Tool descriptions | Developer docstrings, no examples | Source, operation, unit, temporal meaning, statuses, examples |
| Parameter descriptions | 0 of 11 | 11 of 11 |
| Place parameters | Enum only | Enum plus "use the exact label" and when to call the discovery tool |
| Description length (5 tools) | about 1,700 characters | about 4,300 characters (6,100 before the review changes) |

Every tool description follows the same order:

1. **What it returns**: source, quantity and unit in the first sentence.
2. **Meaning and limits**: temporal meaning (long-term climatology or dated
   daily values), what the value is not (a specific year, current or forecast
   generation, a specific roof), and whether it is a stored value or a value
   calculated by Team Aurora.
3. **When to use another tool**: for example NASA irradiance is not GSA PVOUT.
4. **Result status**: `available`, `unavailable` (no value exists, do not
   estimate), `unsupported` with `temporal_not_available`, and
   `error / invalid_parameter`.
5. **Examples**: a valid request, an unsupported request and an
   unavailable-data response, with the real values.

Licence and attribution are returned by the discovery tool (ADR-0003 rule 11).
Its description says so, and every place parameter names it.


## Earlier ClimateGPT failures the descriptions address

| Failure | Evidence | Change |
|---|---|---|
| Short place names rejected (`Fairfax, Virginia`, `Madrid`, `Reykjavik`): 18 rejected calls in 13 of 33 runs | 01A-152, observation 8 | Place parameters say to use the exact label with state or country, with two examples |
| Model gave up after a rejected name instead of retrying (Q06 repeat 1) | 01A-152 `mcp-2026-10-13.json` | Place parameters say to call the discovery tool when a name is ambiguous or not accepted |
| Reykjavik described as absent instead of "no data" (Q28) | 01A-121, 01A-147 | GSA tool explains `unavailable / masked_in_bounds` with the Reykjavik example |
| Tools called for forecast, live-output and 20-year questions (Q29, Q30, Q19) | 01A-152, tool verdicts | Discovery tool says those requests are outside every tool and are answered without a tool call |
| Irradiance reported as PV potential in baseline answers | 01A-152, observation 1 | GSA and NASA tools state their units and that the two quantities are not interchangeable |

## Tests

`tests/mcp/test_tool_descriptions.py` starts the real server over stdio and
checks:

- every tool has a description with its source, unit and temporal meaning and
  an example, and every parameter has a description;
- value tools name their statuses;
- place parameters explain exact labels and the discovery tool, and still
  carry the `enum`;
- the discovery tool says forecasts are answered without a tool call;
- the examples in the descriptions return what they say (Fairfax 4.01,
  Reykjavik `unavailable / masked_in_bounds`, a dated request `unsupported`,
  the Virginia area 3.93, Madrid minus Nairobi 0.29, `Fairfax` rejected);
- the three NASA POWER examples return what they say (Richmond, 2 parameters,
  7 days -> 14 records; `monthly` -> `unsupported / temporal_not_available`;
  a 2-month range -> `invalid_parameter`). They run against a small temporary
  store passed through `NASA_POWER_STORE`, so they need no published store.

Results on macOS 15 (x86_64), Python 3.12, MCP SDK 2.2.0, final descriptions:

```sh
.venv/bin/python -m pytest tests/mcp/test_tool_descriptions.py -q   # 5 passed
.venv/bin/python -m pytest tests/mcp -q     # 105 passed, with and without the NASA POWER store
.venv/bin/python -m pytest tests/unit -q    # 536 passed, 2 skipped
```

The unit run also had 8 collection errors and 1 failure, all from data-pipeline
packages (numpy, duckdb, pyarrow, requests) that are not in the MCP-only
environment. They do not involve the MCP server.

## ClimateGPT evaluation

### Method

The 01A-152 runner, questions and grader (`01A-152.2`) were used unchanged: the
11 smoke questions and the 5 multi-tool questions, 3 repeats each, in MCP mode.

**Control.** The same questions were run against `main` (`40faa35`): the same
5 tools and place `enum`, with the old descriptions. This separates the effect
of the descriptions from the other changes since the 13–14 October 01A-152 runs
(3 tools, no `enum`). `main` has had no change to `src/mcp` or the runner since
`40faa35`.

**NASA POWER store.** The team's published store is on the VM at
`/srv/team-aurora/data/nasa_power_sprint3`; the repository copies (VM and Mac)
do not contain it. `current.json` and the current version were copied, read
only, to `data/processed/nasa_power_sprint3` on the Mac (git-ignored), the
default path the server reads. The control worktree links to the same copy.

| | |
|---|---|
| Version | `nasa-power-daily-20261019-r20261022T061501185915Z` (published 2026-10-22 06:16 UTC) |
| File | `nasa_power_daily.csv`, 1,712,776 rows, SHA-256 `4b9ad7f4…c232fb`, matches `current.json` |
| Latest validated date | 2026-10-17 (all-sky and clear-sky irradiance), 2026-10-19 (temperature, precipitation), 2026-07-30 (cloud amount) |

**Commands**, on this branch (`801fa44`) and from the `40faa35` worktree for the
control, writing the `control-main-*` files:

```sh
# key read from the macOS Keychain at run time; never written to a file
export CLIMATEGPT_TEAM_A_KEY="$(security find-generic-password -s climategpt-team-a -w)"
E=docs/mcp/01A-115-evidence/evaluation-with-nasa-store
.venv/bin/python -m scripts.integration.climategpt_mcp_nl --mode mcp --repeats 3 --pause 2 \
    --max-requests 132 --out $E/branch-smoke.json
.venv/bin/python -m scripts.integration.climategpt_mcp_nl --mode mcp --set multi_tool \
    --repeats 3 --pause 2 --max-requests 60 --out $E/branch-multi-tool.json
```

All 197 requests returned HTTP 200; no run was aborted or hit the 4-round
limit.

### Results

Passes out of 3 repeats, shown as answer / tool verdict.

| ID | Question type | Control: main | This branch |
|---|---|---|---|
| Q01, Q02 | direct retrieval | 3/3, 3/3 | 3/3, 3/3 |
| Q04, Q06 | comparison | 3/0, 3/0 | 3/0, 3/0 |
| Q07, S01, Q03 | area, discovery, monthly | all 3/3 | all 3/3 |
| Q28 | no data | 3/3 | 3/2 |
| Q29 | forecast | **1/0** | **3/2** |
| Q30 | live output | 1/1 | 2/1 |
| Q19 | 20-year history | 2/1 | **3/3** |
| B055, B108, B109, B110 | multi-tool | all 3/3 | all 3/3 |
| B047 | highest Virginia city | 3/0 | 3/0 |

| | Control | This branch |
|---|---|---|
| Answers passed (48 runs) | 43 | **47** |
| Tool verdicts passed | 32 | **35** |
| NASA POWER daily-tool calls | 6, in 3 runs | 0 |
| Wrong place label (`Fairfax, VA`) | 4 | **0** |
| Other rejected calls | 2 (discovery tool with `source: "None"`) | 6 (area name passed to the comparison tool) |
| Prompt tokens per request, smoke / multi-tool | 2,476 / 2,930 | 3,433 / 4,237 |

### Findings

1. **Out-of-scope questions and NASA POWER data.** With the old descriptions,
   real NASA POWER data turns out-of-scope questions into wrong answers. In 3
   control runs the model called the NASA POWER tool for a forecast or "right
   now" question (first with `Fairfax, VA`, which was rejected, then with the
   exact label), received real values and reported them: Q29 repeat 1 gave
   daily irradiance for 27 May – 2 June 2024 as "projected" values for next
   week, Q29 repeat 2 gave 30 October – 5 November 2023, and Q30 repeat 1 gave
   18 June 2024 as a stand-in for current output. Without the store these calls
   failed and the model declined, which hid the problem. This branch never
   called the NASA POWER daily tool for these questions and declined in every
   Q29 and Q19 run. It still sometimes calls the discovery tool before
   declining; it never gave an invented value from it.
2. **Place labels.** The control still sends short labels (`Fairfax, VA`,
   earlier also `Madrid, Germany`); this branch sent no wrong place label in
   any run. Its only rejected calls were the Virginia bounding box passed to
   the comparison tool (B108, B109 and B110, one run each); the model then used
   the area tool, and every one of those answers passed. The comparison tool's
   description could say that it takes places only, not the area; this was not
   changed in this task. Most of the drop since 13 October (33 rejected calls)
   comes from the 01A-147 `enum`, not from this task.
3. **Tool-verdict failures that are grader expectations.** In Q04 and Q06 the
   model used the comparison tool, as its description and ADR-0003 direct, and
   every answer was correct; the 01A-152 cases still expect the point tool. In
   B047 the model read the place list from the schema instead of calling the
   discovery tool. The grader also counts any tool call on Q29, Q30 and Q19 as
   a failure, including a discovery call before a correct refusal. In Q28
   repeat 3 the model answered "unavailable / masked_in_bounds" from the
   description's Reykjavik example without calling the tool. These happen in
   the control too; the cases need updating in the runner (owner: 01A-152).
4. **Answers.** 47 of 48 answers passed (control 43). The one failure was Q30
   repeat 1, which gave the GSA long-term value (4.01) for a "right now"
   question while saying it is not current output.
5. **Cost.** The final descriptions add about 960 prompt tokens per request on
   the smoke set (+39 %) and 1,310 on the multi-tool set (+45 %). The review
   changes cut the first version's cost by about a third (see Description
   versions).
6. **Limit: NASA POWER retrieval is not tested by ClimateGPT.** None of the
   01A-152 smoke or multi-tool questions needs a NASA POWER value; the NASA
   POWER tool can only appear in the out-of-scope questions, where calling it
   counts as a failure. The three NASA POWER description examples are verified
   by the stdio test (see Tests). A NASA POWER retrieval question set is needed
   to evaluate that tool end to end.

With 3 repeats a difference of one run is within normal variation. The result
is: the descriptions removed the remaining wrong place labels and stopped
NASA POWER values being reported for forecast and live-output questions,
without making any answer worse, at a clear token cost.

### Description versions

The first version (`a1f1a23`) and the shortened version (`35261c3`) were also
run before the NASA POWER store was in place, so every NASA POWER call in those
runs returned `data_access_failure`. They are kept to compare the versions.

Smoke set, 33 runs:

| | NASA POWER store | Answers | Tool verdicts | Rejected calls | Prompt tokens per request |
|---|---|---|---|---|---|
| Control: main | no | 32 | 22 | 3 | 2,252 |
| First version (`a1f1a23`) | no | 31 | 23 | 0 | 3,994 (+77 %) |
| Shortened (`35261c3`) | no | 33 | 23 | 0 | 3,379 (+50 %) |
| Control: main | yes | 28 | 20 | 6 | 2,476 |
| Final (`801fa44`, same text as `35261c3`) | yes | 32 | 23 | 0 | 3,433 (+39 %) |

Smoke and multi-tool sets, 48 runs, without the store:

| | 13–14 Oct (3 tools) | Control: main | First version |
|---|---|---|---|
| Answers passed | 45 | 45 | 46 |
| Tool verdicts passed | 43 | 34 | 35 |
| Rejected place or argument calls | 33 | 3 | 1 |
| Runs that hit the 4-round limit | 0 | 1 | 0 |
| Prompt tokens per request, smoke / multi-tool | 1,091 / 1,762 | 2,252 / 2,868 | 3,994 / 4,715 |

In these runs the first version passed Q30 (live output) in all 3 repeats
(control 1 of 3) and B110 in all 3 (control 2 of 3). The shortened text kept
the same results and cut the added prompt tokens from about 1,740 to about
1,130 per request.

## Evidence

All files are in `docs/mcp/01A-115-evidence/`.

| File | Contents |
|---|---|
| `evaluation-with-nasa-store/branch-smoke.json`, `branch-multi-tool.json` | Final descriptions, with the NASA POWER store (22 October) |
| `evaluation-with-nasa-store/control-main-smoke.json`, `control-main-multi-tool.json` | Control, with the NASA POWER store (22 October) |
| `earlier-runs-without-nasa-store/first-version-smoke.json`, `first-version-multi-tool.json` | First version `a1f1a23` (21 October) |
| `earlier-runs-without-nasa-store/shortened-smoke.json` | Shortened version `35261c3` (22 October) |
| `earlier-runs-without-nasa-store/control-main-smoke.json`, `control-main-multi-tool.json` | Control without the store (21 October) |
