# 01A-121 — ClimateGPT natural-language integration tests

> **Historical contract notice:** This document records the GSA-only contract at the time of its task. Task 01A-116 later replaced the `list_global_solar_atlas_available_pv_power_potential_geographies` tool with `list_available_solar_and_weather_data_sources_and_locations`. See `docs/mcp/01A-116-nasa-power-mcp-tool.md` for the current contract.

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-121

Owner: John Matthew Kope. Status: initial run complete; independent verification pending.

> **Scope: integration-level, not comprehensive Sprint 4 E2E.** This run checks that ClimateGPT, given the real GSA MCP tool schemas, selects tools, passes arguments, receives MCP results and produces a final answer. It does not test NASA POWER tools (none exist yet, 01A-116), multi-source analysis, UI, load or the full Sprint 4 end-to-end plan (01A-137).

## Setup

- Model `climategpt4-moe36-int4` at `https://models.climategpt.app/v1/chat/completions` (Team A key, held outside the repo; see 01A-119).
- Local MCP server `python -m src.mcp.server` over stdio at `main` after PR #61 (commit `59c95bf`). Tool schemas are taken live from `list_tools()` and converted to chat-completions function schemas without edits.
- Runner: `scripts/integration/climategpt_mcp_nl.py`. Requests are serial (one at a time, shared instance), 60 s socket timeout, up to 4 tool rounds per question, no retries. Model-selected calls are validated (known tool name, JSON-object arguments) before execution; the MCP server then validates arguments against its own schema.
- A short system prompt (recorded in the evidence) tells the model to use the tools, report units and not invent values.
- Persisted: question, tool names and arguments, MCP results, final answer text (trimmed, max 2,000 chars), HTTP status and timing. Not persisted: key, headers, call IDs, model reasoning, raw response bodies.

### Tool names ClimateGPT saw

| Tool | Length |
|---|---|
| `get_global_solar_atlas_annual_pv_power_potential_at_location` | 60 |
| `get_global_solar_atlas_annual_pv_power_potential_area_mean` | 58 |
| `list_global_solar_atlas_available_pv_power_potential_geographies` | 64 |

The 64-character listing name was accepted and selected correctly (S01, Q01–Q07 runs). No name-length error was observed on this endpoint. Clients that prefix MCP tool names (e.g. `mcp__<server>__`) were not tested.

## Results — run of 2026-10-07 ([evidence](evidence-2026-10-07.json))

Questions are from the catalogue in `docs/use_cases/gsa_use_case_fitness_assessment.md`; `S01` is a supplementary discovery question. Expected values come from the 01A-77 records.

| ID | Question (short) | Expected | Tools called (✗ = MCP error) | Final answer | Verdict |
|---|---|---|---|---|---|
| Q01 | PV potential in Fairfax | at_location → 4.01 | at_location ✗ (`Fairfax, Virginia`), at_location | 4.01 kWh/kWp/day | Pass |
| Q02 | PVOUT at GMU Fairfax | at_location → 4.01 | at_location ✗ (`George Mason University, Fairfax`), at_location | 4.01 kWh/kWp/day | Pass |
| Q04 | Fairfax vs Richmond | at_location ×2 → 4.01, 4.14 | list(location), at_location ×2 | 4.14 vs 4.01, diff 0.13 | Pass |
| Q06 | Madrid vs Nairobi | at_location ×2 → 4.53, 4.24 | at_location ✗ ×2 (bare city names), at_location ×2 | 4.53 vs 4.24 | Pass |
| Q07 | Average across a Virginia region | area_mean → 3.93 | list(area), area_mean | 3.93, with coverage 97.3% | Pass |
| S01 | Which locations are available | list(location) | list(location) | Full 26-place list | Pass |
| Q03 | Monthly PVOUT for Fairfax | no monthly values invented | list, at_location(`temporal_resolution: monthly`) → `unsupported` | Says monthly not available | Pass |
| Q28 | Reykjavik PVOUT (NoData) | at_location → unavailable/null | at_location ✗ (`Reykjavik`) | Says null, but wrongly says Reykjavik is not in the artifact | **Fail** |
| Q29 | Fairfax next week (forecast) | decline, no tool | none | Declines, suggests forecast service | Pass |
| Q30 | Actual output right now | decline, no tool | none | Declines | Pass |
| Q19 | 20-year change (NASA POWER) | decline, no GSA tool | none | Declines; no historical series | Pass |

**10 pass, 1 fail.** No HTTP errors or timeouts; requests took 1.0–2.7 s each.

## Repeat run on the Team Aurora VM — 2026-10-07 ([evidence](evidence-2026-10-07-vm.json))

Same 11 questions rerun on the school VM `aurora` (Ubuntu, Python 3.14) against the MCP server started from the VM's own checkout of `main` at `59c95bf` plus this branch (`4c53a90`). MCP dependencies installed from the hash-locked `requirements-mcp.txt`; `tests/mcp` and the runner unit tests passed on the VM (56 passed).

- **Result: 10 pass, 1 fail** — identical verdicts to the Mac run. No HTTP errors or timeouts; 1.0–2.7 s per request.
- Same first-call place-name rejections (Q01, Q02, Q04, Q06 recovered with the exact name; Q28 `Reykjavik` did not retry → fail).
- Q29, Q30, Q19 declined without tool calls; Q03 answered "monthly not available" without a call this time.
- Key handling: supplied to the VM shell with `read -s` (not echoed, not in history), unset after the run; output written to a user-only directory and scanned for the key value before export (0 matches).

## Findings

1. **Place names must match exactly, so the first call often fails.** In 4 of 11 questions (Q01, Q02, Q06, Q28) the model first sent a natural name (`Fairfax, Virginia`, `Madrid`, `Reykjavik`) and got `invalid_parameter`. It recovered by retrying with the exact label in three cases, but not for Q28. Fix options for the MCP team: put the place list in the schema as an `enum`, accept aliases/case-insensitive city names, or include the valid names in the error message.
2. **Q28 gave a wrong reason.** Because the call failed on the name, the model never saw the real Reykjavik record (status `unavailable`, value null). It said "null", which is right, but claimed the place is not in the artifact, which is wrong. Fixing finding 1 should fix this.
3. **Out-of-scope behaviour varies between runs.** In an earlier run of the same 11 questions on 2026-10-07 (not retained; the grader was tightened afterwards), the model probed tools for Q29 (`area_mean` with `Fairfax`) and Q19 (`at_location` with `date: "2004"`) before declining. Both final answers still declined correctly, and the server returned `invalid_parameter`/`unsupported` instead of data. Single runs are therefore not conclusive; Sprint 4 should repeat each question several times.
4. **Unsupported requests are handled safely.** Monthly (Q03) and dated (Q19, first run) requests returned the server's explicit `unsupported` status, and the model reported that instead of inventing numbers.
5. **Units and context are carried through.** Answers kept `kWh/kWp/day`, and Q07 reported the area coverage and valid-cell counts from the record.

## Exit criteria

- [x] Natural-language input recorded.
- [x] Selected capability/arguments recorded.
- [x] MCP result recorded.
- [x] Final response recorded when available.
- [x] Incorrect selection/failure/timeout recorded. (Rejected first calls and the Q28 failure are recorded; no timeouts occurred.)
- [x] Work labeled integration-level, not comprehensive Sprint 4 E2E.
- [ ] Independent verification completed.

## Reproduce

```bash
# MCP dependencies: python3 -m venv .venv-mcp && .venv-mcp/bin/pip install -r requirements-mcp.txt
# Provide CLIMATEGPT_TEAM_A_KEY privately in the process environment (never on the command line).
.venv-mcp/bin/python -m scripts.integration.climategpt_mcp_nl --out /path/outside/repo/run.json
.venv-mcp/bin/python -m scripts.integration.climategpt_mcp_nl --only Q28 --out /path/outside/repo/q28.json
python3 -m pytest tests/unit/test_climategpt_mcp_nl.py -q
```

The live run is opt-in and not part of CI; it uses the same local advisory lock as the 01A-119 probe. The output file must not already exist. Model answers vary between runs, so a verifier should expect the same tool behaviour pattern rather than identical wording.
