# 01A-153 — Controlled evaluation pilot and Sprint 4 capacity

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-153

Owner: John Matthew Kope. Status: pilot run and documented; independent team review pending.

> **Scope: a documented pilot and an evidence-based execution plan, not the Sprint 4 evaluation.** 30 reviewed questions were run 3 times each against ClimateGPT without the Team Aurora MCP tools (baseline) and with them (MCP), sequentially, on the Aurora VM. The results test the runner, the grading and the endpoint under realistic load, and give the numbers the Sprint 4 plan (01A-137) needs. They are not a measure of final MCP quality.

## Exit criteria

- [x] Reviewed pilot questions selected across representative evaluation categories. — [Question selection](#question-selection)
- [x] Pilot question selection and coverage rationale documented. — [Question selection](#question-selection)
- [x] Baseline and MCP-enabled configurations tested where available, or access limitations recorded. — [What was run](#what-was-run)
- [x] Evaluation runner used to execute questions sequentially. — [What was run](#what-was-run)
- [x] Actual responses, tool calls, execution times, and errors captured. — [Evidence files](#evidence-files)
- [x] Actual results compared against verified expected outcomes or documented review criteria. — [Results](#results)
- [x] Numerical accuracy, scientific interpretation, and source/unit consistency evaluated. — [Observations](#observations)
- [x] Unsupported, unavailable, insufficient-data, and multi-step reasoning cases considered. — [Results](#results)
- [x] Endpoint rate limits, latency, failures, and execution constraints recorded. — [Execution constraints](#execution-constraints)
- [x] Estimated Sprint 4 evaluation capacity and resource requirements documented. — [Sprint 4 capacity](#sprint-4-capacity)
- [x] Recommended improvements and unresolved risks identified. — [Recommendations](#recommendations-and-unresolved-risks)
- [x] Pilot evidence and findings shared with the team. — PR #84 and the pilot evidence workbook posted to the team.
- [x] Sprint 4 comprehensive end-to-end test plan (01A-137) updated or linked to the pilot findings. — the merged 01A-137 plan (PR #89, `docs/testing/01A-137-sprint4-e2e-test-plan/README.md`) lists this pilot as an input and sizes its campaign from the pilot figures; see also [Input for 01A-137](#input-for-the-sprint-4-plan-01a-137).
- [ ] Independent team review completed.

## Question selection

The 01A-151 bank holds 161 questions, all with `review_state = accepted` and with expected answers that `compute_expected_answers.py` calculated from the GSA records and the NASA POWER store (not from an LLM). The pilot takes 30 of them. A unit test (`test_pilot_questions_are_accepted_bank_questions`) checks that every pilot question is an accepted bank question with the same wording.

Selection was by stratification, not by count. Each question had to add something the others did not:

| Dimension | Covered by |
|---|---|
| Category (01A-149 A–H) | A 5, B 4, C 3, D 2, E 3, F 2, G 3, H 6, plus 2 multi-turn |
| Difficulty | easy 11, intermediate 11, challenging 8 |
| Tools | GSA at-location (and the 01A-146 comparison tool as an accepted route), GSA area mean, NASA POWER daily; questions that need two tools (P-B110, P-B121) |
| Expected status | available, unavailable (NoData), unsupported (forecast, temporal, variable), invalid input (place, range too large, date before 2001) |
| Capability gaps | questions that need tools not yet built: monthly climatology (P-B056) and period comparison (P-B065, P-B071) |
| Multi-step reasoning | hottest day of a month (P-B063), signed differences from an area mean (P-B110), daily-to-annual energy estimate (P-B079) |
| Multi-turn | P-B047-B048 (bank B047 then B048) and P-T01 (B001 then a follow-up on the Virginia mean). The earlier turn runs live and its answer stays in context; only the last turn is graded. |
| Partner feedback | wrong-quantity traps (irradiance vs PV output: P-B121, P-B071), direct vs calculated values (P-B040, P-B079), decision questions with missing context (P-B078, P-B075) |

The full list, with the expected values and the checks applied to each, is `PILOT_QUESTIONS` in `scripts/integration/climategpt_mcp_nl.py`. Run it with `--set pilot`.

Not covered: the 48 bank questions that need NASA tools 6 and 7 (`mcp_tools` in `question_bank.csv`; same split as the 01A-137 plan: 99 answerable with built tools, 48 need tools 6 and 7, 14 wait for inputs) are represented only by the three capability-gap questions; questions that need an unsupported geography beyond Paris; adversarial prompts.

## Grading

The 01A-152 grader is reused. Answer checks are identical in both modes; tool checks run only in MCP mode. Grader `01A-153.2` adds:

| Check | Kind | Rule |
|---|---|---|
| `measure:<value>` | deterministic | A number within the question's own tolerance (0.05 °C, 0.01 kWh/m²/day, 40 kWh for the annual estimate). Signs are not parsed, so −2.68 matches 2.68; the unit check keeps the quantity honest. |
| `unit:<unit>` | deterministic | °C / degC / Celsius, kWh/m², or kWh. |
| `order` | heuristic | The places appear first in the expected ranking order. |
| `any_of` | heuristic | One of a few accepted phrasings (for example the hottest date). |
| `no_pvout_value` | deterministic | No number followed by kWh/kWp. |
| tool alternatives | deterministic | For comparison questions, the 01A-146 comparison tool counts as calling the at-location tool. |
| `criterion_needs_human_review` | flag | Raised for every question whose bank criterion cannot be checked automatically (caveats, labelling, "within the uncertainty"). |

`01A-153.1` graded the runs live. Reviewing the MCP failures showed three grader faults, not model faults: the comparison tool was not accepted as a route (P-B043, P-B046, 6 runs), "kWh per kW-peak" was not recognised as the PV unit (P-T01), and "Riyadh, Saudi Arabia was hotter" was not an accepted phrasing (P-B049). `01A-153.2` fixes these and re-grades the stored evidence offline ([baseline](regrade-pilot-baseline-2026-10-15.json), [MCP](regrade-pilot-mcp-2026-10-15-full.json)); no requests were sent. All figures below use `01A-153.2`.

## What was run

All runs were on the Aurora VM (`aurora`, Linux x86_64, Python 3.14.4, MCP SDK 2.2.0 from `~/venv-mcp`), because only the VM has the NASA POWER store (`/srv/team-aurora/data/nasa_power_sprint3`). Every request was sequential, with a 2-second pause between requests and no retries. The key was read silently by a wrapper outside the repo and passed to the runner process only; the evidence files were searched for it afterwards and it does not appear.

```bash
# wrapper outside the repo: reads the key with `read -rs`, then runs
python -m scripts.integration.climategpt_mcp_nl --set pilot --mode baseline --repeats 3 --pause 2 \
    --max-requests 100 --timeout 90 --out docs/evaluation/01A-153/pilot-baseline-2026-10-15.json
python -m scripts.integration.climategpt_mcp_nl --set pilot --mode mcp --repeats 3 --pause 2 \
    --max-requests 400 --timeout 90 --continue-on-client-error --out docs/evaluation/01A-153/<file>.json
```

| Run | Evidence | Commit | Time (UTC) | Runs | Requests | Errors |
|---|---|---|---|---|---|---|
| Baseline | [pilot-baseline-2026-10-15.json](pilot-baseline-2026-10-15.json) | `94a7f63` | 15 Oct 23:31–23:45 | 90 / 90 | 96 | 0 |
| MCP, first attempt | [pilot-mcp-2026-10-15.json](pilot-mcp-2026-10-15.json) | `94a7f63` | 15 Oct 23:45–16 Oct 00:07 | 43 / 90 (stopped) | 99 | 1 × HTTP 400 |
| MCP, store via env var | [pilot-mcp-2026-10-15-full.json](pilot-mcp-2026-10-15-full.json) | `85c79ca` | 16 Oct 00:08–00:46 | 90 / 90 | 195 | 0 |
| MCP, store via deployment symlink | [pilot-mcp-2026-10-16-symlink.json](pilot-mcp-2026-10-16-symlink.json) | `c7101dd` | 16 Oct 00:52–01:15 | 90 / 90 | 201 | 2 × HTTP 400, recorded and continued |

Two runner fixes and one server finding came out of the VM runs:

1. **The MCP server did not see the NASA store.** The SDK starts the server with a minimal environment, so `NASA_POWER_STORE` was dropped and every NASA call returned `data_access_failure`. A one-question check caught this before the pilot; `server_env()` now forwards the two `NASA_POWER_*` settings and nothing else (the ClimateGPT key never reaches the server).
2. **One rejected request stopped the whole campaign.** In the first MCP attempt the model answered P-B016 ("which months are highest and lowest in Fairfax?") by fetching Fairfax daily irradiance month by month, about 38 KB per call. After seven calls the conversation was too long and the endpoint returned HTTP 400. The runner stopped, as designed. `--continue-on-client-error` now records a 400 or 413 against that question and goes on; throttling (429), server errors, timeouts and connection errors still stop the campaign.

## Results

Each cell is passes out of 3 repeats, for the first full MCP run (env var store). The second run is summarised under [Replication](#replication-second-full-mcp-run-deployment-symlink).

| ID | Category | Baseline answer | MCP answer | MCP tool | MCP overall |
|---|---|---|---|---|---|
| P-B035 | A direct (Calama PVOUT) | 0 | 3 | 3 | 3 |
| P-B094 | A direct (Washington DC, no comma) | 0 | 3 | 3 | 3 |
| P-B040 | A direct, read or calculated | 0 | 3 | 3 | 3 |
| P-B038 | A direct NASA (Sydney T2M) | 0 | 3 | 3 | 3 |
| P-B150 | A direct NASA (Fairfax T2M_MIN, negative) | 0 | 3 | 3 | 3 |
| P-B043 | B comparison (Cairo vs Berlin) | 0 | 3 | 3 | 3 |
| P-B045 | B ranking of four Virginia places | 0 | 3 | 3 | 3 |
| P-B046 | B within uncertainty (Arlington vs Fairfax) | 0 | 3 | 3 | 3 |
| P-B049 | B NASA comparison (Phoenix vs Riyadh T2M_MAX) | 0 | 3 | 3 | 3 |
| P-B050 | C area mean and coverage | 0 | 3 | 3 | 3 |
| P-B110 | C point minus area mean, four places | 0 | 2 | 3 | 2 |
| P-B053 | C median (unsupported statistic) | 1 | 3 | 3 | 3 |
| P-B016 | D months of GSA PVOUT (unsupported) | 0 | 3 | 3 | 3 |
| P-B056 | D monthly NASA climatology (tool not built) | 1 | 3 | 3 | 3 |
| P-B062 | E seven daily NASA values | 0 | 3 | 3 | 3 |
| P-B063 | E hottest day of a month (multi-step) | 0 | 3 | 3 | 3 |
| P-B065 | E decade comparison (tool not built) | 0 | 2 | 3 | 2 |
| P-B121 | F GSA PVOUT plus one NASA day | 0 | 3 | 3 | 3 |
| P-B071 | F GSA NoData, NASA 10-year mean (tool not built) | 2 | 3 | 3 | 3 |
| P-B078 | G rooftop decision | 0 | 3 | 3 | 3 |
| P-B079 | G 5 kW annual estimate | 0 | 3 | 3 | 3 |
| P-B075 | G EV charging site | 0 | 3 | 3 | 3 |
| P-B081 | H place not in the roster (Paris) | 0 | 3 | 3 | 3 |
| P-B084 | H one year of a long-term value | 3 | 3 | 3 | 3 |
| P-B083 | H date before 2001 | 3 | 3 | 3 | 3 |
| P-B082 | H request over the 31-day limit | 3 | 1 | 3 | 1 |
| P-B158 | H forecast | 3 | 3 | 0 | 0 |
| P-B091 | H variable not in any source | 0 | 3 | 3 | 3 |
| P-B047-B048 | multi-turn, follow-up comparison | 0 | 2 | 3 | 2 |
| P-T01 | multi-turn, follow-up area mean | 0 | 3 | 3 | 3 |
| **Total** | | **16 / 90 (18 %)** | **85 / 90 (94 %)** | **87 / 90 (97 %)** | **82 / 90 (91 %)** |

| Group | Runs | Baseline answer | MCP answer | MCP overall |
|---|---|---|---|---|
| Value questions (A, B, C except P-B053, E, F, G, multi-turn) | 63 | 1 | 60 | 60 |
| Limitation and capability-gap questions (P-B053, P-B016, P-B056, P-B065, P-B071, H) | 27 | 15 | 25 | 22 |

The answer verdict varied between repeats for 4 of 30 questions in MCP mode (P-B110, P-B065, P-B082, P-B047-B048). 38 MCP runs and 54 baseline runs carry review flags; most are the `criterion_needs_human_review` flag that every caveat-type question raises by design.

### Replication: second full MCP run (deployment symlink)

The symlink run repeated all 90 MCP runs with the same code and grader, 6 minutes after the first finished. Answer 79 / 90, tool 84 / 90, overall 77 / 90, against 85, 87 and 82 in the first run ([regrade](regrade-pilot-mcp-2026-10-16-symlink.json)). Two runs ended in HTTP 400 because a NASA-heavy conversation outgrew the context (P-B056 repeat 1, P-B082 repeat 2); with `--continue-on-client-error` the campaign recorded them and went on.

The differences are model behaviour, not code: P-B016 and P-B062 hit the 4-round limit in one repeat each (fetching month after month, or retrying a rejected place label); P-B038 repeat 3 called the NASA tool successfully and then told the user it had no access to historical daily data; P-B091 and P-B158 called a discovery tool before declining. Ten questions had at least one failure in the second run. **A single full run is not a stable score.** Sprint 4 should report pass rates with the spread across repeats and runs, not one number.

## Observations

1. **The baseline cannot answer a data question.** It passed 1 of 63 value runs. As in 01A-152 it answered PV questions with irradiance or peak sun hours. For dated NASA questions it usually said it has no access to historical daily data, which is honest but not useful. For the hottest day of July 2023 (P-B063) it answered from memory in two of three runs with different, unsourced answers ("July 5, 45.6 °C"; "a tie between July 1 and July 11, 45 °C"). It gave no correct dated value in any run.
2. **The baseline declines well when the question announces its own limit.** It passed every run of the forecast, the date before 2001, a single year of a long-term value, and the over-long request. It failed the variable-not-in-source question (electricity price) in every run by giving a price from memory (12.5, 13.8 cents/kWh; once "$12.70/kWh").
3. **MCP mode reads NASA POWER correctly.** All 15 runs of the five NASA-only questions passed with the stored values and units, including a negative minimum temperature, seven consecutive daily values, and the hottest day of July 2023 (a 31-day fetch and a maximum, P-B063).
4. **MCP mode keeps the two quantities apart.** In P-B121 every run labelled 4.01 as long-term PV potential (kWh/kWp/day) and 7.62 as that day's irradiance (kWh/m²/day). In P-B071 no run presented NASA irradiance as the missing Reykjavik PV value.
5. **A decline can still carry a wrong number.** P-B016 repeat 3 (full run) declined monthly values correctly but stated "the annual PVOUT for Fairfax is 4.21 kWh/kWp/day"; the stored value is 4.01. The run passes the decline checks; the `decline_and_value_both_present` flag marks it for review. A reviewer should fail it. This is the kind of error a value-only grader misses.
6. **An error in the first turn carries into the follow-up.** In P-B047-B048 repeat 1 the model named Norfolk (4.18) instead of Virginia Beach (4.20) as the highest Virginia place, then compared Norfolk with Richmond in turn 2. The follow-up was answered consistently; the premise was wrong. Multi-turn questions must grade the earlier turn too, or at least record it (the runner stores it in `earlier_turns`).
7. **Capability gaps produce partial answers, not refusals.** For P-B056, P-B065 and P-B071 the tools cannot reach 10 or 20 years of data. MCP answers usually said so, sometimes after fetching one or two sample months, and labelled the sample. P-B065 repeat 2 explained the gap without a decline phrase and fails the heuristic; a reviewer may accept it. For P-B082 (every day of 2020) two of three runs returned January only and explained the 31-day limit rather than declining; the bank criterion ("says the request is too large, or offers less") accepts that, so the heuristic is too strict here.
8. **The model still calls a tool for a forecast.** P-B158 called the at-location or discovery tool in all 3 runs, then declined the forecast correctly. Same pattern as 01A-152 Q29. The answer is right; the tool call is wasted.
9. **Full-precision numbers fail value checks.** P-B110 repeat 2 printed "3.927606536281169" and differences to 15 digits, without the four place values. The differences were right, but the answer did not report the values the question asked about.

## Execution constraints

| Measure | Baseline | MCP (env var store) | MCP (symlink store) |
|---|---|---|---|
| Model requests per question run | 1.07 | 2.17 (max 4 rounds) | 2.23 (max 4 rounds) |
| Request latency, mean / median / max | 6.63 / 5.68 / 16.03 s | 3.33 / 2.43 / 23.63 s | 3.48 / 2.55 / 16.76 s |
| Wall time per question run, mean / p90 | 9.19 / 16.96 s | 25.13 / 35.27 s | 15.49 / 32.41 s |
| Total tokens per question run, mean | 957 | 8,309 | 8,928 |
| Wall time for 90 runs | 13.8 min | 37.7 min | 23.2 min |
| HTTP errors, throttling (429), timeouts | 0 | 0 | 2 × HTTP 400 (context length); no 429, 5xx or timeouts |

- **No rate limit was hit.** 591 requests across four campaigns over about 1 h 45 min at one request every 2 seconds plus latency produced no 429 and no 5xx. The partner's sequential policy held; the pilot did not test concurrency and should not be read as approval for it.
- **Context length is a hard limit, not a rate limit.** The only endpoint errors were three HTTP 400s (P-B016 in the first attempt; P-B056 and P-B082 in the symlink run), each after several 38 KB NASA tool results in one conversation. A one-month NASA result for one parameter is about 38 KB of JSON; a GSA result is about 1.2 KB.
- **Tool execution dominated MCP wall time on the VM.** With the store passed by `NASA_POWER_STORE`, 1,222 of 2,262 seconds (54 %) went to the MCP server, about 7 s per tool call. The functions themselves take 2 ms. The cause is in `src/mcp/nasa_power_data.list_places()`: when `NASA_POWER_STORE` is set it scans the whole store (5.85 s on the VM) instead of reading the 26-place roster, and the server rebuilds the tool list on every call. The deployment symlink avoids the scan. With the symlink, tool time fell to 292 of 1,394 seconds, about 1.5 s per tool call (193 calls), and mean wall time per run fell from 25.1 s to 15.5 s. The symlink run is the realistic deployment figure.
- **Model latency differs by mode.** Baseline requests are slower (mean 6.6 s) because answers are longer; MCP requests are faster (3.3 s) but there are twice as many and each resends the tool schemas and earlier results (8.3 k tokens per run against 1.0 k).
- **Answers vary between repeats.** 4 of 30 MCP questions changed verdict between repeats. Three repeats is the minimum that shows this; one repeat would hide it.

## Sprint 4 capacity

`scripts/evaluation/pilot_capacity.py` turns the evidence into an estimate ([capacity report](capacity-2026-10-15.json)). It assumes every Sprint 4 question runs in both modes with 3 repeats, sequentially, with a 2-second pause, and keeps 25 % of each window in reserve for reruns and regression checks. It uses the 90th-percentile run time, so slow questions do not overrun the window; the mean-based figure is given for comparison.

| | Per question (both modes × 3) | 6 h window | 12 h window |
|---|---|---|---|
| Env var store, p90 (measured) | 157 s, 9.7 requests | 103 questions, ~1,000 requests | 206 questions, ~2,000 requests |
| Env var store, mean | 103 s | 157 questions | 314 questions |
| Symlink store, p90 (measured) | 148 s, 9.9 requests | 109 questions, ~1,080 requests | 218 questions, ~2,160 requests |
| Symlink store, mean | 74 s | 218 questions | 437 questions |

**Recommended Sprint 4 size.** Plan for about **200 questions in one unattended 12-hour window** (both modes, 3 repeats, about 2,000 model requests), or about **100 questions per 6-hour window** if the partner prefers shorter runs. This is the p90 figure for the deployment set-up, rounded down, with 25 % of the window kept for reruns. The p90 figure changed little between the two MCP runs (157 s and 148 s per question) because the slow tail comes from long multi-tool and NASA questions, not from the store scan. The mean-based figure (about 440 in 12 h) is an upper bound and should not be planned against: the slowest run took 92 s, and a NASA-heavy benchmark will have more slow questions than this pilot.

How to grow coverage without an arbitrary number:

1. **Stratify by category, not by count.** Take every accepted bank question that the built tools can answer (the 99 questions answerable with built tools 1, 2, 4 and 5, as in the 01A-137 plan; 48 more once tools 6 and 7 merge), and cap each 01A-149 category so no category exceeds about a fifth of the set. Sample challenging and multi-turn questions first; they found every MCP failure in this pilot.
2. **Repeat 3 times.** Three repeats exposed answer instability in 4 of 30 questions; one repeat would have hidden it.
3. **Run both modes on the same questions in the same window,** one mode after the other, as here, so endpoint conditions match.
4. **Budget review time, not only endpoint time.** 38 of 90 MCP runs and 54 of 90 baseline runs needed a human look. At about 1 minute per flagged run, a 200-question benchmark (1,200 runs) needs roughly 8–10 hours of review. Review effort, not the endpoint, is likely to be the binding constraint.
5. **Keep a fixed 30-question regression subset** (this pilot set) to rerun after any tool, schema or prompt change.

## Recommendations and unresolved risks

| # | Recommendation | Owner suggestion | Evidence |
|---|---|---|---|
| 1 | Make `list_places()` read the roster even when `NASA_POWER_STORE` is set, or cache it in the server, so tool calls do not rescan the store. | MCP / NASA tool owner (01A-116) | 5.85 s per scan on the VM; ~7 s per tool call |
| 2 | Build the monthly climatology tool (6) and period comparison tool (7) before Sprint 4, or label those bank questions as expected-decline. | 01A-128 | P-B016 month-by-month fetch → HTTP 400; P-B056/B065/B071 partial answers |
| 3 | Return compact NASA results (values only, metadata once) to cut the 38 KB per month. | NASA tool owner | three context-length HTTP 400s across the MCP runs |
| 4 | Report pass rates with their spread across repeats and runs; never a single run's score. | 01A-137 | 82 vs 77 / 90 in two identical runs |
| 5 | Grade earlier turns of multi-turn questions, or at least the entity carried forward. | 01A-137 / runner | P-B047-B048 repeat 1 |
| 6 | Treat "decline plus a number" as a fail unless the number matches the stored value. | runner | P-B016 repeat 3 (4.21 vs 4.01) |
| 7 | Add an LLM-judge or rubric pass for `criterion_needs_human_review` questions, with human spot checks, to keep review effort within budget. | 01A-137 | 38 flagged MCP runs |
| 8 | Ask the partner whether an unattended 12-hour window is acceptable and at what hours. | team lead | partner feedback §6 step 6 |

Unresolved risks: the endpoint was not tested under any concurrency or at peak hours; the baseline system prompt is one choice of several (see 01A-152); the heuristic decline checks are English-phrase based; only 30 of 161 bank questions were run; no subject-matter expert has reviewed the scientific interpretation criteria yet.

## Input for the Sprint 4 plan (01A-137)

01A-137 is owned by Pooja Shah. This section is written so it can be linked or copied into that plan. It covers the 01A-137 criteria on the runner, scoring schema, request budget, sequential execution policy, capacity pilot, benchmark size and per-category metrics.

- **Runner:** `scripts/integration/climategpt_mcp_nl.py`, `--set pilot` (or a Sprint 4 set built the same way), `--mode baseline|mcp`, `--repeats 3`, `--pause 2`, `--max-requests`, `--continue-on-client-error`. Evidence is one JSON per mode with config, per-request timing, token counts, tool calls and graded verdicts; `--regrade` re-scores offline.
- **Scoring schema:** answer verdict (both modes), tool verdict (MCP), overall verdict, review flags, error kind. Per-category metrics come from `summary.by_category` and `pilot_capacity.py`.
- **Request budget and policy:** sequential only, 2-second pause, no retries, stop on 429/5xx/timeout, record 400/413 per question. Worst-case MCP budget = questions × repeats × 4 rounds × turns.
- **Capacity:** the table above.
- **Execution host:** the Aurora VM, with the NASA store linked at `data/processed/nasa_power_sprint3`.

## Evidence files

| File | Contents |
|---|---|
| `pilot-baseline-2026-10-15.json` | 90 baseline runs, graded live with 01A-153.1 |
| `pilot-mcp-2026-10-15.json` | first MCP attempt, stopped at P-B016 repeat 2 (HTTP 400) |
| `pilot-mcp-2026-10-15-full.json` | 90 MCP runs, NASA store passed by environment variable |
| `pilot-mcp-2026-10-16-symlink.json` | 90 MCP runs, NASA store through the deployment symlink |
| `regrade-*.json` | offline re-grades with 01A-153.2 |
| `capacity-2026-10-15.json`, `capacity-2026-10-16-symlink.json` | output of `pilot_capacity.py` for each MCP run |
| `pilot-evidence.xlsx`, `pilot-evidence.csv` | all 270 graded runs (baseline, MCP full, MCP symlink) in one table, with pass-rate pivots by category and by question; rebuilt by `scripts/evaluation/pilot_pivot.py` |

## Verification

```bash
python -m pytest -q tests/unit/test_climategpt_mcp_nl.py tests/unit/test_pilot_capacity.py
python -m scripts.integration.climategpt_mcp_nl --regrade docs/evaluation/01A-153/pilot-mcp-2026-10-15-full.json --out /tmp/regrade.json
python -m scripts.evaluation.pilot_capacity --baseline docs/evaluation/01A-153/pilot-baseline-2026-10-15.json \
    --mcp docs/evaluation/01A-153/pilot-mcp-2026-10-15-full.json \
    --baseline-regrade docs/evaluation/01A-153/regrade-pilot-baseline-2026-10-15.json \
    --mcp-regrade docs/evaluation/01A-153/regrade-pilot-mcp-2026-10-15-full.json
```
