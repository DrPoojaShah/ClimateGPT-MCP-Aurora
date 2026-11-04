| File | Mode | Runs | Questions | Multi-turn runs | Max requests | >3 req (runs/questions) | >5 | >8 | >5 user turns | Network retries |
|---|---|---|---|---|---|---|---|---|---|---|
| `docs/evaluation/01A-223/01A-223-mcp-20261103.json` | mcp | 102 | 102 | 14 | 6 | 14/14 | 1/1 | 0/0 | 0 | 0 |
| `docs/evaluation/01A-223/01A-223-baseline-20261103.json` | baseline | 102 | 102 | 14 | 3 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| `docs/evaluation/01A-169/dry-run-mcp-2026-10-27-evidence.json` | mcp | 14 | 14 | 14 | 6 | 12/12 | 2/2 | 0/0 | 0 | 0 |
| `docs/evaluation/01A-153/pilot-mcp-2026-10-15-full.json` | mcp | 90 | 30 | 6 | 4 | 6/4 | 0/0 | 0/0 | 0 | 0 |
| `docs/evaluation/01A-153/pilot-mcp-2026-10-15.json` | mcp | 43 | 30 | 2 | 6 | 3/3 | 1/1 | 0/0 | 0 | 0 |
| `docs/evaluation/01A-153/pilot-baseline-2026-10-15.json` | baseline | 90 | 30 | 6 | 2 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| `docs/evaluation/01A-211/pilot-mcp-2026-10-29-vm-c317a30.json` | mcp | 90 | 30 | 6 | 5 | 5/2 | 0/0 | 0/0 | 0 | 0 |
| `docs/evaluation/01A-211/pilot-mcp-2026-10-28-local-run3-c317a30.json` | mcp | 90 | 30 | 6 | 5 | 5/2 | 0/0 | 0/0 | 0 | 0 |
| `docs/evaluation/01A-180/climategpt-mcp-2026-10-30.json` | mcp | 84 | 28 | 0 | 4 | 3/3 | 0/0 | 0/0 | 0 | 0 |
| `docs/evaluation/01A-204/pending-14-evidence-part1.json` | mcp | 7 | 7 | 0 | 4 | 1/1 | 0/0 | 0/0 | 0 | 0 |
| `docs/evaluation/01A-204/pending-14-evidence-part2.json` | mcp | 7 | 7 | 0 | 4 | 2/2 | 0/0 | 0/0 | 0 | 0 |

Runs over 5 model requests and runs the proposed limits stop:

| File | Question | Rep | Turns | Requests | Tool calls | Pattern | Would stop | Result |
|---|---|---|---|---|---|---|---|---|
| `01A-223-mcp-20261103.json` | B024 | 1 | 1 | 4 | 13 | list_sources → at_location+at_location+at_location+at_location+at_location+at_location+at_location+at_location → get_nasa_power_seasonal_cycle_at_location+get_nasa_power_seasonal_cycle_at_location+get_nasa_power_seasonal_cycle_at_location+get_nasa_power_seasonal_cycle_at_location → answer | tool_calls_per_response>4 | pass |
| `01A-223-mcp-20261103.json` | B110 | 1 | 1 | 2 | 5 | area_mean+at_location+at_location+at_location+at_location → answer | tool_calls_per_response>4 | pass |
| `01A-223-mcp-20261103.json` | B130 | 1 | 1 | 2 | 6 | at_location+at_location+at_location+get_nasa_power_seasonal_cycle_at_location+get_nasa_power_seasonal_cycle_at_location+get_nasa_power_seasonal_cycle_at_location → answer | tool_calls_per_response>4 | pass |
| `01A-223-mcp-20261103.json` | B253 | 1 | 3 | 6 | 3 | at_location → answer → at_location → answer → compare → answer | global_requests>5 (rejected option) | pass |
| `dry-run-mcp-2026-10-27-evidence.json` | B253 | 1 | 3 | 6 | 3 | at_location → answer → at_location → answer → compare → answer | global_requests>5 (rejected option) | pass |
| `dry-run-mcp-2026-10-27-evidence.json` | B256 | 1 | 2 | 6 | 4 | nasa_daily → answer → nasa_daily → nasa_daily → nasa_daily → answer | duplicate_call>2, global_requests>5 (rejected option) | pass |
| `pilot-mcp-2026-10-15.json` | P-T01 | 1 | 2 | 6 | 4 | at_location → at_location → area_mean → area_mean | global_requests>5 (rejected option) | pass |
| `pilot-mcp-2026-10-29-vm-c317a30.json` | P-B110 | 1 | 1 | 2 | 5 | area_mean+at_location+at_location+at_location+at_location → answer | tool_calls_per_response>4 | pass |
| `pilot-mcp-2026-10-29-vm-c317a30.json` | P-B110 | 2 | 1 | 2 | 5 | area_mean+at_location+at_location+at_location+at_location → answer | tool_calls_per_response>4 | pass |
| `pilot-mcp-2026-10-29-vm-c317a30.json` | P-B047-B048 | 2 | 2 | 4 | 11 | at_location+at_location+at_location+at_location+at_location+at_location+at_location+at_location+at_location+at_location → answer → compare → answer | tool_calls_per_response>4 | pass |
| `pilot-mcp-2026-10-29-vm-c317a30.json` | P-B110 | 3 | 1 | 2 | 5 | area_mean+at_location+at_location+at_location+at_location → answer | tool_calls_per_response>4 | pass |
| `pilot-mcp-2026-10-29-vm-c317a30.json` | P-B047-B048 | 3 | 2 | 3 | 10 | at_location+at_location+at_location+at_location+at_location+at_location+at_location+at_location+at_location+at_location → answer → answer | tool_calls_per_response>4 | pass |
| `pilot-mcp-2026-10-28-local-run3-c317a30.json` | P-B110 | 1 | 1 | 2 | 5 | area_mean+at_location+at_location+at_location+at_location → answer | tool_calls_per_response>4 | pass |
| `pilot-mcp-2026-10-28-local-run3-c317a30.json` | P-B047-B048 | 1 | 2 | 5 | 16 | compare+compare+compare+compare+compare → compare+compare+compare+compare+compare+compare → at_location+at_location+at_location+at_location+at_location → answer → answer | tool_calls_per_response>4 | pass |
| `pilot-mcp-2026-10-28-local-run3-c317a30.json` | P-B110 | 2 | 1 | 2 | 5 | at_location+at_location+at_location+at_location+area_mean → answer | tool_calls_per_response>4 | pass |
| `pilot-mcp-2026-10-28-local-run3-c317a30.json` | P-B047-B048 | 2 | 2 | 3 | 10 | at_location+at_location+at_location+at_location+at_location+at_location+at_location+at_location+at_location+at_location → answer → answer | tool_calls_per_response>4 | pass |
| `pilot-mcp-2026-10-28-local-run3-c317a30.json` | P-B110 | 3 | 1 | 2 | 5 | area_mean+at_location+at_location+at_location+at_location → answer | tool_calls_per_response>4 | pass |
| `pilot-mcp-2026-10-28-local-run3-c317a30.json` | P-B047-B048 | 3 | 2 | 4 | 11 | at_location+at_location+at_location+at_location+at_location+at_location+at_location+at_location+at_location+at_location → answer → compare → answer | tool_calls_per_response>4 | pass |
| `climategpt-mcp-2026-10-30.json` | R26 | 1 | 1 | 4 | 3 | nasa_daily → nasa_daily → nasa_daily → answer | duplicate_call>2 | pass |
| `pending-14-evidence-part1.json` | B024 | 1 | 1 | 4 | 11 | list_sources → compare+get_nasa_power_seasonal_cycle_at_location+get_nasa_power_seasonal_cycle_at_location+get_nasa_power_seasonal_cycle_at_location → compare+compare+compare → compare+compare+compare | per_turn_cap_4 (already enforced) | max_tool_rounds_exceeded |
| `pending-14-evidence-part2.json` | B032 | 1 | 1 | 3 | 9 | list_sources → compare+compare+compare+compare+get_nasa_power_seasonal_cycle_at_location+get_nasa_power_seasonal_cycle_at_location+get_nasa_power_seasonal_cycle_at_location+get_nasa_power_seasonal_cycle_at_location → answer | tool_calls_per_response>4 | pass |
| `pending-14-evidence-part2.json` | B033 | 1 | 1 | 4 | 8 | list_sources → compare+compare+compare+compare → get_nasa_power_seasonal_cycle_at_location+get_nasa_power_seasonal_cycle_at_location → get_nasa_power_seasonal_cycle_at_location | per_turn_cap_4 (already enforced) | max_tool_rounds_exceeded |
| `pending-14-evidence-part2.json` | B067 | 1 | 1 | 4 | 4 | list_sources → nasa_daily → nasa_daily → nasa_daily | per_turn_cap_4 (already enforced) | max_tool_rounds_exceeded |
