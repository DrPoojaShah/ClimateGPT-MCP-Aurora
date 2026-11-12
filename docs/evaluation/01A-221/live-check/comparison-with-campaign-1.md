# 01A-221 live check of the multi-turn questions, compared with Campaign 1

Live check: 42 runs of 14 multi-turn questions with the memory on (`01A-221-live-mcp.json`), compared with the 42 Campaign 1 MCP runs of the same questions. Both sides were graded again offline with the same grader (`01A-216.2`). Automatic verdicts only; the answers are reviewed by the verifiers.

| | Campaign 1 (memory off) | Live check (memory on) |
|---|---|---|
| Runs | 42 | 42 |
| Endpoint errors | 0 | 0 |
| Answer pass | 41 of 42 | 42 of 42 |
| Tool pass | 42 of 42 | 42 of 42 |
| Overall pass | 41 of 42 | 42 of 42 |
| Largest request (prompt tokens) | 13,386 | 10,931 |
| All prompt tokens | 1,147,100 | 1,035,716 |

Questions with a lower overall pass rate than in Campaign 1: none. With a higher one: B262. Runs that carried the memory evidence: 42 of 42.

Campaign 1 files: `RUN-mcp-B001-B069.json`, `RUN-mcp-B001-B069-resume1.json`, `RUN-mcp-B001-B069-resume2.json`, `RUN-mcp-B209-B277.json`.

## Per question

Passes are out of the runs without an endpoint error.

| Question | Turns | C1 answer | Live answer | C1 tool | Live tool | C1 overall | Live overall | Change | C1 largest prompt | Live largest prompt | C1 requests per run | Live requests per run | C1 tool calls per run | Live tool calls per run |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B048 | 2 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | same | 6,831 | 6,408 | 4 | 4 | 2 | 2 |
| B068 | 2 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | same | 9,345 | 9,060 | 4 | 4 | 2 | 2 |
| B251 | 2 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | same | 7,712 | 6,382 | 4 | 4 | 2 | 2 |
| B252 | 2 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | same | 6,374 | 5,597 | 3 | 3 | 1 | 1 |
| B253 | 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | same | 7,478 | 6,457 | 6 | 6 | 3 | 3 |
| B254 | 2 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | same | 10,171 | 10,931 | 4 | 4 | 3 | 4 |
| B255 | 2 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | same | 6,485 | 6,053 | 4 | 4 | 2 | 2 |
| B256 | 2 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | same | 7,439 | 6,541 | 4 | 4 | 2 | 2 |
| B257 | 2 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | same | 12,126 | 9,755 | 5 | 5 | 3 | 3 |
| B258 | 2 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | same | 13,386 | 7,693 | 5 | 4 | 3 | 2 |
| B259 | 2 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | same | 8,740 | 7,364 | 4 | 4 | 2 | 2 |
| B260 | 2 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | same | 5,894 | 5,598 | 3 | 3 | 1 | 1 |
| B261 | 2 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | same | 6,661 | 6,233 | 3 | 4 | 1 | 2 |
| B262 | 2 | 2 of 3 | 3 of 3 | 3 of 3 | 3 of 3 | 2 of 3 | 3 of 3 | higher | 7,577 | 7,693 | 4 | 4 | 2 | 2 |

## Live runs that did not pass, or ended with an error

None.

## Campaign 1 runs of the same questions that did not pass

* B262 repeat 1: answer fail, tool pass. no_final_response; expected_value_missing:6.125; pvout_unit_missing; expected_measure_missing:7.166; unit_missing:kWh/m2/day
