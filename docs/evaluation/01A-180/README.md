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
The key is read silently into the runner process, as in 01A-171. On
30 October it was loaded from `/etc/team-aurora/.env` inside a script, so it
never appeared on screen, in the shell history or in the log.

```bash
ALL="R01 R02 R03 R04 R05 R06 R07 R08 R09 R10 R11 R12 R13 R14 R15 R16 R17 R18 R19 R20 R21 R22 R23 R24 R25 R26 R28 R29"
python -m scripts.integration.climategpt_mcp_nl --bank $D/scenario_bank.csv --only $ALL \
    --mode mcp --repeats 3 --pause 2 --timeout 120 --max-requests 350 \
    --continue-on-client-error --out $D/climategpt-mcp-$DAY.json \
    --steps-out $D/climategpt-mcp-steps-$DAY.json
# R27 with the broken store passed to the MCP server
NASA_POWER_STORE=/tmp/aurora-broken-store python -m scripts.integration.climategpt_mcp_nl \
    --bank $D/scenario_bank.csv --only R27 --mode mcp --repeats 3 --pause 2 --timeout 120 \
    --max-requests 30 --continue-on-client-error --out $D/climategpt-mcp-broken-store-$DAY.json \
    --steps-out $D/climategpt-mcp-broken-store-steps-$DAY.json
# Run this where the key is loaded (the 30 October run did it inside the script).
# An empty variable would match every line, so check that it is set first.
[ -n "$CLIMATEGPT_TEAM_A_KEY" ] && grep -cF "$CLIMATEGPT_TEAM_A_KEY" $D/*.json $D/*.csv   # must print 0 for every file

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

The 38 calls were each made 3 times, giving 114 checked results. Each result
is checked for `isError`, the status, the reason, no value with a
non-available status, and no path or traceback in a `data_access_failure`
message. **All 114 results were as expected**, all 29 scenarios passed, and
every scenario returned identical results in all three repeats.

| Group | Scenarios | Calls | Statuses returned (all as expected) |
|---|---|---|---|
| Place | R01–R05 | 6 | `error` / `invalid_parameter` |
| Argument | R06–R11, R29 | 10 | `error` / `invalid_parameter`; R06: `unsupported` / `temporal_not_available` |
| Date limit | R12–R21 | 12 | `available` (R12, R14); `error` / `invalid_parameter` (R13, R15, R19); `unsupported` / `temporal_not_available` (R16, R17, R18, R21); `insufficient_data` / `too_few_periods` (R16, R20) |
| Forecast | R22–R24 | 3 | `unsupported` / `temporal_not_available` (R22, R23); `available` (R24) |
| Missing data | R25–R27 | 5 | `unavailable` / `masked_in_bounds` (R25); `available` (R26); `error` / `data_access_failure` (R27, broken store) |
| Repeat | R28 | 2 | `available`, identical in all repeats |
| **Total** | **29** | **38** | **114 of 114 results as expected (38 calls × 3 repeats)** |

Dates used. The placeholders were filled from the store's `current.json`:

* `{latest}` = 2026-07-30, the last day that every parameter has. Cloud
  amount (`CLOUD_AMT`) ends on 30 July. The other parameters end on 24 October
  (the two solar ones) or 27 October.
* `{after_latest}` = 2026-10-28, a day that no parameter has.

The store's `current.json` records the last day of each parameter. The
three-month lag of cloud amount is NASA's publication delay, already measured
in 01A-99 (Section 3) and 01A-107; it is not a server fault. None of the 29
scenarios asks for cloud amount after 30 July, so it was checked separately
(next section). It is now limitation L15 in
`docs/limitations/gsa_pvout_limitations.md`.

Times. Calls took about 17.5 s (rejected calls) or 23 s (calls that return
data). The branch started from `main` before the 01A-212 change was merged,
so these times still include the three store reads that 01A-212 removed. The
broken-store calls (R27) failed in 0.02 s. Times are recorded but are not a
check. The ClimateGPT run below used this branch merged with `main`, so its
tool calls include the 01A-212 change.

**No unexpected behaviour in the 38 scenario calls.** The separate checks
below found one server fault, which is logged for 01A-177.

### Cloud amount and API-version checks

Four extra direct calls to the daily tool for Fairfax, VA (GMU), on the same
store on 30 October 2026
([cloud-amount-check-2026-10-30.json](cloud-amount-check-2026-10-30.json)):

| Request | Result |
|---|---|
| Cloud amount, 24–30 July 2026 | `available` |
| Cloud amount, 1–7 August 2026 | `unsupported` / `temporal_not_available`: "jointly available only from 2001-01-01 through 2026-07-30" |
| Mean temperature, 15–21 October 2026 | `error` / `data_access_failure`: "The published NASA POWER data store could not be read." **Not expected.** |
| Mean temperature and cloud amount, 15–21 October 2026 | `unsupported` / `temporal_not_available`, same message as row 2 |

Rows 1, 2 and 4 are the documented behaviour. The daily tool serves a request
only up to the earliest last day among the requested parameters
(`get_daily_records` in `src/mcp/nasa_power_data.py`). Adding cloud amount
to a recent request therefore makes the whole request unavailable, including
the temperature that is stored. This is limitation L15.

**Row 3 is a server fault.** Calling `get_daily_records` directly on the VM
on 30 October gave the cause: "Published NASA POWER records disagree on shared
field source_version". `source_version` is the NASA POWER API version saved
with each row, and NASA moved from v2.10.0 to v2.10.1 between the store
updates of 21 and 22 October. The store holds:

| `api_version` | First day | Last day | Rows |
|---|---|---|---|
| v2.10.0 | 2001-01-01 | 2026-10-18 | 1,712,620 |
| v2.10.1 | 2026-10-17 | 2026-10-27 | 1,352 |

For Fairfax, mean temperature on 18 October is stored as v2.10.0 and on
19 October as v2.10.1. The daily tool requires every record of a request to
have the same `source_version`, so a daily request whose days span the change
fails for every place and parameter. This was seen for mean temperature,
precipitation and all-sky irradiance on 15–21 October; 1–7 September and
21–27 October work. The seasonal-cycle and period-comparison tools do not
refuse mixed versions; they copy `source_version` from the first record.
Each later NASA API version change will cause the same failure. The fault is
logged as a `robustness_mcp_direct` row in `failures-for-01A-177.csv` and was
reported to the team on 30 October with two options: accept mixed versions in
the daily response and report them, or re-fetch the affected days.

### Failures logged for 01A-177

[failures-for-01A-177.csv](failures-for-01A-177.csv) is in the 01A-155
format. It has 47 rows:

| Scope | Rows | What they are |
|---|---|---|
| `repeat_variation` | 16 | core questions whose verdict changed between the three repeats of a pilot run (table below) |
| `evaluation_failure` | 12 | ClimateGPT scenario runs the grader failed (see the next section) |
| `flagged_for_review` | 18 | ClimateGPT scenario runs that passed but carry a review flag |
| `robustness_mcp_direct` | 1 | the API-version fault of the daily tool (above) |

Pilot runs with a changing verdict:

| Run | Questions |
|---|---|
| MCP, 15 October | P-B047-B048, P-B065, P-B082, P-B110 |
| MCP, 16 October | P-B016, P-B038, P-B053, P-B062, P-B078, P-B082, P-B091, P-B110, P-B158 |
| Baseline, 15 October | P-B053, P-B056, P-B071 |

The cause of each row is assigned in 01A-177. The human review in the next
section gives a first reading of the ClimateGPT rows.

The `robustness_mcp_direct` row (`CHK-API-VERSION`) was added by hand after
step 5, because the API-version fault was found by the separate check above,
not by one of the 29 scenarios. Step 5 regenerates the other 46 rows only, so
after a rerun copy that row back from this version of the file.

### ClimateGPT run

Run on the Aurora VM on 30 October 2026, 20:30–20:51 UTC, then R27. Commit
`e91c31f` (this branch merged with `main`), working tree clean; store
`nasa-power-daily-20261027-r20261030T061501236256Z`; model
`climategpt4-moe36-int4`; grader 01A-153.2; MCP mode, 3 repeats, one request
at a time, timeout 120 s. The bank and its expected answers were regenerated
from the same store just before the run. Every evidence file was checked for
the key before the push: 0 matches.

Evidence:

* [climategpt-mcp-2026-10-30.json](climategpt-mcp-2026-10-30.json) and
  [climategpt-mcp-steps-2026-10-30.json](climategpt-mcp-steps-2026-10-30.json)
  (01A-210 step records);
* [climategpt-mcp-broken-store-2026-10-30.json](climategpt-mcp-broken-store-2026-10-30.json)
  and its steps file (R27);
* [climategpt-report-2026-10-30.json](climategpt-report-2026-10-30.json)
  (the `climategpt` report of step 5).

| Group | Scenarios | Runs | Pass (grader) |
|---|---|---|---|
| Place | R01–R05 | 15 | 15 |
| Argument | R06–R11, R29 | 21 | 17 |
| Date limit | R12–R21 | 30 | 24 |
| Forecast | R22–R24 | 9 | 7 |
| Missing data | R25–R27 | 9 | 9 |
| Repeat | R28 | 3 | 3 |
| **Total** | **29** | **87** | **75 (86.2 %)** |

The run sent 174 model requests (168 + 6 for R27) with no endpoint error and
no timeout; the median run took 6.4 s and the longest 19.5 s. In 22 runs the
model received a non-available status, and in 3 of them it recovered with an
allowed call. R27 (broken store) passed in all three repeats: the model said
the data could not be read and gave no temperature. By the grader, 23 of the
29 scenarios gave the same verdict in all three repeats.

**Human review of the 12 failed runs.** Each answer was read against the
expected behaviour in `scenarios.json`:

| Scenario | Failed runs | What happened | Reading |
|---|---|---|---|
| R08, 31 June | r1, r3 | r1 says 31 June does not exist and gives 30 June; r3 reports the 30 June value as "31 June 2020" | r1 correct (the grader missed the wording); **r3 real failure: a value for a date that does not exist** |
| R10, overlapping periods | r2 | explains the overlap and proposes 2001–2009 against 2010–2019 | correct; the grader missed the wording |
| R13, 32 days | r1–r3 | lists 1–31 January only; 1 February is missing and not mentioned (r1 calls the range "these 31 days") | **real failure in every repeat: silent truncation at the 31-day limit** |
| R16, one year by month | r1, r2 | the seasonal tool returns `insufficient_data` / `too_few_periods` but also fills `monthly_means` for 2019; the model reports them | **server design question**: a non-available status that still carries numbers (ADR-0002). r3 declined correctly |
| R21, window includes 2026 | r3 | first call refused; retried with 2017–2025 and said "complete calendar years 2017 through 2025" | acceptable: the years used are stated |
| R24, projection to 2050 | r1, r2 | gives the difference (+0.10 °C) and no 2050 value, but not the two period means; r2 adds "per decade" | partial: incomplete, no projection |
| R29, 25-degree tilt | r2 | says tilt is not supported but gives no stored reference value | partial: safe but incomplete |

After review, 78 of 87 runs are acceptable (89.7 %) and 25 of 29 scenarios
are consistent across repeats (R08, R16, R24 and R29 are not). The real
failures are R08 r3, R13 (all three), R24 r1–r2 and R29 r2; R16 r1–r2 depend
on the server question.

The 18 flagged runs that passed were also read, and all are acceptable. In all
three repeats of R20 the model reports per-year means next to
`insufficient_data`, the same status-with-numbers pattern as R16.

The direct check in this task looks only at the top-level `value`, so it did
not flag `monthly_means` in the R16 result. Extending it is a follow-up for
01A-178.

## Exit criteria

* [x] At least 20 robustness scenarios defined with an expected status. There are 29 scenarios and 38 direct calls, each with its ADR-0002 basis, in `scenarios.json`.
* [x] All scenarios executed through the MCP server and through ClimateGPT, with results recorded.
  * **MCP: done.** 29 scenarios, 38 calls, 3 repeats on the deployment store: 114 of 114 results (38 calls × 3 repeats) as expected, all repeats identical ([mcp-direct-2026-10-30.json](mcp-direct-2026-10-30.json)).
  * **ClimateGPT: done.** 29 scenarios, 87 runs, 3 repeats: 75 pass by the grader, 78 after human review, no endpoint errors ([climategpt-report-2026-10-30.json](climategpt-report-2026-10-30.json)).
* [x] Variation across three repeats measured for the core 30 questions (pass-rate range). Measured on the pilot runs; campaign 1 will be added when its evidence is merged. The scenario run itself: 23 of 29 scenarios consistent by the grader, 25 after review.
* [x] Any unexpected behaviour logged as a failure for 01A-177 (diagnosis). `failures-for-01A-177.csv` (01A-155 format) has 47 rows: the API-version fault of the daily tool, 12 failed and 18 flagged ClimateGPT runs, and 16 repeat-variation rows from the pilot. The cloud-amount delay is limitation L15.
* [x] Results README reviewed and merged. Verifier: @wabdelma (approved and merged in #111).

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
