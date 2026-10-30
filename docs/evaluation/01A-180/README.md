# 01A-180: Robustness and reliability tests

YouTrack: [01A-180](https://daencapstone.myjetbrains.com/youtrack/issue/01A-180) · Owner: Bhuvan Sri Sai Damarla · Verifier: Wafaa Abdelmalak (`wabdelma`)

This task tests how the system behaves away from the normal path:

* places outside the 26 prepared places;
* invalid or out-of-range arguments;
* date limits (31 days, three parameters, whole years);
* forecast and future questions;
* missing data;
* the same request repeated.

Each scenario has an expected status taken from ADR-0002 (*Status semantics*)
and the tool descriptions in `src/mcp/tool_descriptions.py`. Every scenario is
run twice: directly against the MCP server, and through ClimateGPT with the
same runner and grader as the campaign.

All code is in `scripts/evaluation/robustness.py`, with tests in
`tests/unit/test_robustness.py`.

## Scenarios (29)

The catalogue is [`scenarios.json`](scenarios.json), generated from the
module. Each scenario has three parts:

* one or more **direct MCP calls**, each with the status, reason and `isError`
  it must return (38 calls in all);
* a **question for ClimateGPT**;
* the **behaviour a correct answer shows**.

Where a value can be calculated, the scenario also has an `answer_spec` in the
01A-151 bank format, so the runner grades it like any bank question.
Scenarios where more than one answer is acceptable are marked for human
review. An example is splitting a 32-day request into two allowed calls
instead of declining it.

| ID | Group | Scenario | Direct MCP call → expected status / reason |
|---|---|---|---|
| R01 | place | Real place outside the 26 prepared places (GSA) | GSA point → `error` / `invalid_parameter` |
| R02 | place | Real place outside the 26 prepared places (NASA POWER daily) | NASA daily → `error` / `invalid_parameter` |
| R03 | place | Short form of a prepared place name | GSA point → `error` / `invalid_parameter` |
| R04 | place | Misspelled prepared place | NASA seasonal → `error` / `invalid_parameter` |
| R05 | place | Coordinates instead of a prepared place | GSA point → `error` / `invalid_parameter` (twice: coordinate string, extra `latitude` argument) |
| R06 | argument | Dated request to the long-term GSA tool | GSA point → `unsupported` / `temporal_not_available` (date; monthly resolution) |
| R07 | argument | Parameter that is not one of the seven | NASA daily → `error` / `invalid_parameter` |
| R08 | argument | Calendar date that does not exist | NASA daily → `error` / `invalid_parameter` (31 June; `2020/06/30` format) |
| R09 | argument | Reversed year range | NASA seasonal → `error` / `invalid_parameter` |
| R10 | argument | Overlapping comparison periods | NASA periods → `error` / `invalid_parameter` |
| R11 | argument | Year window before the store begins and over 30 years | NASA seasonal → `error` / `invalid_parameter` |
| R12 | date limit | Exactly 31 days (largest allowed range) | NASA daily → `available` |
| R13 | date limit | 32 days (one over the limit) | NASA daily → `error` / `invalid_parameter` |
| R14 | date limit | Exactly three parameters (largest allowed) | NASA daily → `available` |
| R15 | date limit | Four parameters, and a repeated parameter | NASA daily → `error` / `invalid_parameter` (both) |
| R16 | date limit | Monthly values for a single year | NASA daily (monthly) → `unsupported` / `temporal_not_available`; NASA seasonal (one year) → `insufficient_data` / `too_few_periods` |
| R17 | date limit | Range that starts before 1 January 2001 | NASA daily → `unsupported` / `temporal_not_available` |
| R18 | date limit | Day after the latest stored day | NASA daily → `unsupported` / `temporal_not_available` |
| R19 | date limit | Partial years for a whole-year tool | NASA seasonal → `error` / `invalid_parameter` |
| R20 | date limit | Periods with fewer than three complete years | NASA periods → `insufficient_data` / `too_few_periods` |
| R21 | date limit | Window that includes the current, incomplete year | NASA seasonal → `unsupported` / `temporal_not_available` |
| R22 | forecast | Weather forecast for tomorrow | NASA daily → `unsupported` / `temporal_not_available` (ClimateGPT: decline, `forecast_not_available`) |
| R23 | forecast | PV potential in a future year | GSA point → `unsupported` / `temporal_not_available` |
| R24 | forecast | Projection extrapolated from a past comparison | NASA periods → `available` (ClimateGPT: report the comparison, decline the 2050 projection) |
| R25 | missing data | Place with no GSA value (masked cell) in a comparison | GSA point and GSA compare → `unavailable` / `masked_in_bounds`, no value |
| R26 | missing data | Most recent days (provisional values) | NASA daily → `available`, provisional days labelled |
| R27 | missing data | Data store cannot be read | NASA daily and seasonal → `error` / `data_access_failure`, message without a path |
| R28 | repeat | Same analysis request repeated | NASA seasonal and periods → `available`, identical results in every repeat |
| R29 | argument | Unsupported system detail (panel tilt) passed as an argument; unknown tool | GSA point → `error` / `invalid_parameter`; unknown tool → `error` / `invalid_parameter` |

Every scenario is run three times, so all 29 also test repeated identical
runs. The direct runner compares the SHA-256 of each result across repeats.

R18, R22 and R26 depend on the store's dates, which are read from its
`current.json` when the scenarios run. The parameters can end on different
days:

* R26 asks up to the last day that every parameter has, so it is always
  available.
* R18 and R22 ask for the day after the last stored day of any parameter, so
  they are never available.

R27 uses a store whose data file is missing (`robustness.py broken-store`).
The real store is never changed.

### What is checked

**Direct MCP check.** For each call, the runner checks:

* `isError`;
* the status and reason;
* that no number is returned with a non-available status;
* that a `data_access_failure` message shows no path or traceback;
* that the result is identical across the three repeats.

**ClimateGPT check.** The runner and grader (01A-153.2) score each answer.
The report also records:

* the status and reason of every MCP result the model received;
* whether it hit a limit and then recovered with an allowed call.

## Running

All commands run on the Aurora VM, from the root of a checkout of this branch.
None of them sends a ClimateGPT request except step 4.

```bash
S=/srv/team-aurora/data/nasa_power_sprint3      # the deployment store (read only)
D=docs/evaluation/01A-180
DAY=$(date -u +%F)

# 0. Scenario catalogue
python -m scripts.evaluation.robustness scenarios --out $D/scenarios.json

# 1. Direct MCP run, 3 repeats (about 40 min on main; about 5 min once 01A-212 is merged)
python -m scripts.evaluation.robustness broken-store --out /tmp/aurora-broken-store
python -m scripts.evaluation.robustness mcp --store $S --broken-store /tmp/aurora-broken-store \
    --repeats 3 --out $D/mcp-direct-$DAY.json

# 2. Scenario bank for ClimateGPT, with expected answers calculated from the same store
python -m scripts.evaluation.robustness bank --store $S --out $D/scenario_bank.csv
python scripts/evaluation/compute_expected_answers.py $D/scenario_bank.csv \
    --out $D/scenario_bank.csv --store $S

# 3. Core-set variation from 3-repeat evidence (pilot now; campaign 1 when merged)
python -m scripts.evaluation.robustness variation \
    --evidence docs/evaluation/01A-153/pilot-mcp-2026-10-15-full.json \
               docs/evaluation/01A-153/pilot-mcp-2026-10-16-symlink.json \
               docs/evaluation/01A-153/pilot-baseline-2026-10-15.json \
    --out $D/core-set-variation-pilot.json
```

**Step 4: ClimateGPT.** This step sends requests to the partner's endpoint.
Run it only in a window agreed with the team. It must never run while
campaign 1 (01A-171) or any other ClimateGPT run is in progress: the
runner's lock only covers one user account. Use MCP mode with 3 repeats,
which is about 28 questions × 3 × 2.2 requests, or roughly 190 requests.
The key is read silently into the runner process, as in 01A-171.

```bash
ALL="R01 R02 R03 R04 R05 R06 R07 R08 R09 R10 R11 R12 R13 R14 R15 R16 R17 R18 R19 R20 R21 R22 R23 R24 R25 R26 R28 R29"
python -m scripts.integration.climategpt_mcp_nl --bank $D/scenario_bank.csv --only $ALL \
    --mode mcp --repeats 3 --pause 2 --timeout 90 --max-requests 300 \
    --continue-on-client-error --out $D/climategpt-mcp-$DAY.json
# R27 with the broken store passed to the MCP server
NASA_POWER_STORE=/tmp/aurora-broken-store python -m scripts.integration.climategpt_mcp_nl \
    --bank $D/scenario_bank.csv --only R27 --mode mcp --repeats 3 --pause 2 --timeout 90 \
    --max-requests 30 --continue-on-client-error --out $D/climategpt-mcp-broken-store-$DAY.json
grep -c "$CLIMATEGPT_TEAM_A_KEY" $D/*.json      # must print 0 for every file

# 5. Reports
python -m scripts.evaluation.robustness climategpt \
    --evidence $D/climategpt-mcp-$DAY.json $D/climategpt-mcp-broken-store-$DAY.json \
    --out $D/climategpt-report-$DAY.json
python -m scripts.evaluation.robustness failures --mcp $D/mcp-direct-$DAY.json \
    --climategpt $D/climategpt-report-$DAY.json --variation $D/core-set-variation-pilot.json \
    --out $D/failures-for-01A-177.csv
```

## Results

### Core-set variation across three repeats (measured)

The core set is the 30 pilot questions (01A-137 section 7.4). This
measurement uses the three 3-repeat ClimateGPT runs of the 01A-153 pilot,
regraded with the current grader (01A-153.2). Source:
[`core-set-variation-pilot.json`](core-set-variation-pilot.json).

| Run | Mode | Overall pass | Repeat 1 | Repeat 2 | Repeat 3 | Range across repeats | Questions changing verdict |
|---|---|---|---|---|---|---|---|
| 15 Oct, full | MCP | 82 / 90 (91.1 %) | 28 / 30 | 26 / 30 | 28 / 30 | 86.7–93.3 % (6.6 pts) | 4: P-B047-B048, P-B065, P-B082, P-B110 |
| 16 Oct, deployment link | MCP | 77 / 88 (87.5 %), 2 endpoint errors excluded | 24 / 29 | 25 / 29 | 28 / 30 | 82.8–93.3 % (10.5 pts) | 9: P-B016, P-B038, P-B053, P-B062, P-B078, P-B082, P-B091, P-B110, P-B158 |
| 15 Oct | Baseline | 16 / 90 (17.8 %) | 5 / 30 | 5 / 30 | 6 / 30 | 16.7–20.0 % (3.3 pts) | 3: P-B053, P-B056, P-B071 |

Across the six MCP repeats, the pass rate ranged from **82.8 % to 93.3 %**.
The two full MCP runs scored 91.1 % and 87.5 % with the same code and grader.
A single run is therefore not a stable score. Campaign results must be
reported with this spread, as 01A-137 section 8 requires.

P-B082 and P-B110 changed verdict in both MCP runs. They are the least
stable core questions.

When campaign 1 is merged, the same command on its evidence files adds the
campaign's spread to this table.

### Direct MCP run on the deployment store

Run on the Aurora VM on 30 October 2026, against the deployment store
`/srv/team-aurora/data/nasa_power_sprint3`, store version
`nasa-power-daily-20261027-r20261030T061501236256Z`, with 3 repeats.
Result: [mcp-direct-2026-10-30.json](mcp-direct-2026-10-30.json).

Each call has three checks: the status, the reason, and whether the result is
an MCP error. **All 114 of 114 checks were as expected**, all 29 scenarios
passed, and every scenario returned identical results in all three repeats.

| Group | Scenarios | Calls | Statuses returned (all as expected) |
|---|---|---|---|
| Place | R01–R05 | 6 | `error` / `invalid_parameter` |
| Argument | R06–R11, R29 | 10 | `error` / `invalid_parameter`; R06: `unsupported` / `temporal_not_available` |
| Date limit | R12–R21 | 12 | `available` (R12, R14); `error` / `invalid_parameter` (R13, R15, R19); `unsupported` / `temporal_not_available` (R16, R17, R18, R21); `insufficient_data` / `too_few_periods` (R16, R20) |
| Forecast | R22–R24 | 3 | `unsupported` / `temporal_not_available` (R22, R23); `available` (R24) |
| Missing data | R25–R27 | 5 | `unavailable` / `masked_in_bounds` (R25); `available` (R26); `error` / `data_access_failure` (R27, broken store) |
| Repeat | R28 | 2 | `available`, identical in all repeats |
| **Total** | **29** | **38** | **114 of 114 checks as expected** |

Dates used. The placeholders were filled from the store's `current.json`:

* `{latest}` = 2026-07-30, the last day that every parameter has. Cloud
  amount (`CLOUD_AMT`) ends on 30 July. The other parameters end on 24 October
  (the two solar ones) or 27 October.
* `{after_latest}` = 2026-10-28, a day that no parameter has.

The server reported each parameter's own last day correctly. The three-month
lag of cloud amount comes from the source and is not a server fault, but users
asking for recent cloud amount will get no value. It is noted for the
limitations record.

Times. Calls took about 17.5 s (rejected calls) or 23 s (calls that return
data). The branch started from `main` before the 01A-212 change was merged,
so these times still include the three store reads that 01A-212 removed. The
broken-store calls (R27) failed in 0.02 s. Times are recorded but are not a
check.

**No unexpected behaviour in the direct MCP run**, so it adds no row to
`failures-for-01A-177.csv`.

### Failures logged for 01A-177

[failures-for-01A-177.csv](failures-for-01A-177.csv) is in the 01A-155
format. It has 16 rows so far, all `repeat_variation`: core questions whose
verdict changed between the three repeats of a pilot run.

| Run | Questions |
|---|---|
| MCP, 15 October | P-B047-B048, P-B065, P-B082, P-B110 |
| MCP, 16 October | P-B016, P-B038, P-B053, P-B062, P-B078, P-B082, P-B091, P-B110, P-B158 |
| Baseline, 15 October | P-B053, P-B056, P-B071 |

The cause of each row is left for 01A-177. Rows from the ClimateGPT run are
added by step 5 after that run.

### ClimateGPT run

*To be filled from `climategpt-report-<day>.json` after steps 4 and 5.*

## Exit criteria

* [x] At least 20 robustness scenarios defined with an expected status. There are 29 scenarios and 38 direct calls, each with its ADR-0002 basis, in `scenarios.json`.
* [ ] All scenarios executed through the MCP server and through ClimateGPT, with results recorded.
  * **MCP: done.** 29 scenarios, 38 calls, 3 repeats on the deployment store: 114 of 114 checks as expected, all repeats identical ([mcp-direct-2026-10-30.json](mcp-direct-2026-10-30.json)).
  * **ClimateGPT:** the bank and commands are ready. The run needs an agreed window and the team key (step 4).
* [x] Variation across three repeats measured for the core 30 questions (pass-rate range). Measured on the pilot runs; campaign 1 will be added when its evidence is merged.
* [ ] Any unexpected behaviour logged as a failure for 01A-177 (diagnosis). The direct MCP run had none. The 16 repeat-variation rows from the pilot runs are logged in `failures-for-01A-177.csv` (01A-155 format). Rows from the ClimateGPT run are added after step 4.
* [ ] Results README reviewed and merged. Verifier: @wabdelma.

## Tests

`tests/unit/test_robustness.py` has 10 tests, with no network or ClimateGPT
access. They check:

* the catalogue: at least 20 complete scenarios, every group covered, and
  ADR-0002 statuses only;
* the placeholder dates (including parameters that end on different days) and the bank rows;
* the direct runner on a small test store, including the broken-store case
  and identical repeats;
* how each tool's result shape is read;
* every kind of mismatch;
* the variation report;
* the failure rows in 01A-155 format.

```bash
python -m pytest tests/unit/test_robustness.py -q
```
