# 01A-99 — NASA POWER Data Update Workflow

**Task:** [01A-99](https://daencapstone.myjetbrains.com/youtrack/issue/01A-99) Define and Validate the NASA POWER Data Update Workflow
**Author:** Pooja Jitendra Shah · **Date:** 30 September 2026 · **Status:** Draft for team review
**Code:** [`src/preprocessing/nasa_power_update.py`](../../src/preprocessing/nasa_power_update.py) · **Tests:** [`tests/unit/test_nasa_power_update.py`](../../tests/unit/test_nasa_power_update.py) · **Evidence:** [`01A-99-evidence/`](01A-99-evidence/)
**Builds on:** 01A-100 parameter selection ([findings](../eda/nasa_power/findings.md) §14), [ADR-0002](../adr/0002-generic-output-schema.md) output schema, [01A-74](../requirements/01A-74-consumer-output-requirements.md) requirements R-W1–R-W9

---

## 1. What this workflow does

It keeps a local, validated copy of NASA POWER **daily** data up to date for the 26 pilot places, with no manual download.

Each run asks the NASA POWER Daily API only for the days that are new, checks every response, and publishes the result as a new dataset version. If anything fails, the last validated dataset stays exactly as it was.

It runs as a separate command, outside the MCP server. The server only reads the published version (R-W8).

## 2. Update mechanism: the NASA POWER Daily API

The **Daily API** is the primary programmatic update mechanism:

| Item | Value |
|---|---|
| Endpoint | `https://power.larc.nasa.gov/api/temporal/daily/point` |
| Method | HTTP GET, no API key or account |
| Request parameters | `parameters` (comma-separated, up to 20), `community`, `latitude`, `longitude`, `start` and `end` (`YYYYMMDD`), `format=JSON`, `time-standard=LST` |
| Requests per run | one per place × community (`RE`, `AG`) × calendar year in the range. Currently 26 × 2 = 52 |
| Response | JSON: `header` (API version, sources, fill value, time standard, start, end), `geometry` (point used), `parameters` (units), `properties.parameter` (one value per day) |
| Missing value | fill value `-999` |
| Licence | CC BY 4.0, credit NASA Langley Research Center POWER Project |

**Why daily:** it carries all 15 parameters selected in 01A-100, its values are in the units ADR-0002 documents, and it is updated continuously. The hourly and monthly endpoints are not used for updates.

**Parameters** (15, from 01A-100). The unit is checked on every response. The stored unit is a spelling change only; values are never converted.

| Community | Parameters | Unit returned → stored |
|---|---|---|
| RE | `ALLSKY_SFC_SW_DWN`, `CLRSKY_SFC_SW_DWN`, `ALLSKY_SFC_SW_DNI`, `ALLSKY_SFC_SW_DIFF` | `kW-hr/m^2/day` → `kWh/m2/day` |
| RE | `ALLSKY_KT` | `dimensionless` → `1` |
| RE | `T2M`, `T2M_MAX`, `T2M_MIN` | `C` → `degC` |
| RE | `RH2M`, `CLOUD_AMT` | `%` |
| RE | `PRECTOTCORR` | `mm/day` |
| RE | `WS10M` | `m/s` |
| AG | `ALLSKY_SFC_PAR_TOT` | `MJ/m^2/day` → `MJ/m2/day` |
| AG | `GWETTOP`, `GWETROOT` | `1` |

`ALLSKY_SFC_PAR_TOT` comes back in `kW-hr/m^2/day` if requested under `RE`. It is requested under `AG`, as 01A-100 recorded, and the unit check would reject the other form.

## 3. Finding: parameters are published with different delays

Measured against the live API on 30 September 2026, at Fairfax, Reykjavik and Sydney:

| Parameters | Latest day with data | Delay |
|---|---|---|
| `T2M`, `T2M_MAX`, `T2M_MIN`, `RH2M`, `PRECTOTCORR`, `WS10M`, `GWETTOP`, `GWETROOT` | 27 Sep 2026 | about 3 days |
| `ALLSKY_SFC_SW_DWN` | 25 Sep 2026 | about 5 days |
| `CLRSKY_SFC_SW_DWN` | 8–25 Sep 2026, with many gaps in recent weeks | patchy; gaps are filled later |
| `ALLSKY_SFC_SW_DNI`, `ALLSKY_SFC_SW_DIFF`, `ALLSKY_KT`, `CLOUD_AMT`, `ALLSKY_SFC_PAR_TOT` | 29 Jun 2026 | about 3 months |

Two consequences shape the design:

1. **There is no single "latest date".** The workflow records a latest validated date **per parameter**.
2. **Recent values are provisional.** Responses for recent days list near-real-time sources (`FLASHFLUX`, `GEOSIT`). NASA later replaces them with final products and fills gaps. Stored rows from such responses carry `provisional = true`.

## 4. How one run works

```mermaid
flowchart TD
    A[Start: take update.lock] --> B[Read current.json<br/>latest validated date per parameter]
    B --> C{Any day to request?}
    C -- no --> N[Outcome: no_update<br/>nothing requested]
    C -- yes --> D[Request new days from the Daily API<br/>per place and community]
    D --> E{Every response valid?}
    E -- no --> F[Outcome: failed<br/>nothing published]
    E -- yes --> G[Merge without duplicates<br/>drop days NASA has not published yet]
    G --> H{Any new or revised rows?}
    H -- no --> N2[Outcome: no_update]
    H -- yes --> I[Write new version in staging<br/>re-read and verify]
    I --> J[Move to versions/ and switch current.json]
    J --> K[Outcome: published]
    N --> R[Write run record, release lock]
    N2 --> R
    F --> R
    K --> R
```

### 4.1 Latest validated date

`current.json` holds `latest_validated_date`: for each parameter, the newest date with an **available** value in the published dataset. It is recomputed from the data on every publish, so it cannot drift from what is stored. A parameter that NASA has not published at all in the stored range has `null`.

### 4.2 Which days are requested

- The window is computed **per community group** (`RE`, `AG`), because each group is one request. **Start:** the day after the *oldest* latest validated date among that group's parameters. A parameter with `null` is requested from the `request_floor`, the `--initial-start` date of the first run, stored in `current.json`.
- **End:** yesterday (UTC), or `--end`.
- A group whose start is after the end is not requested at all. If no group has anything to request, the outcome is `no_update`. The run record keeps the overall `requested_range` and a `requested_range_by_community` breakdown.

Requests are split by calendar year, so each response's `sources` describe one year only.

### 4.3 Validation of each response

A response is accepted only if all of these hold:

| Check | Rule |
|---|---|
| Response structure | HTTP 200; valid JSON object; `header`, `geometry`, `parameters` and `properties.parameter` present |
| Header | `fill_value` is `-999.0`; `time_standard` is `LST`; `api.version` and `sources` present; `start`/`end` equal the request |
| Parameters | every requested parameter present; none unexpected |
| Units | each parameter's unit equals the expected unit in §2 |
| Dates | each parameter has exactly the requested days, in order, none missing or extra |
| Spatial context | the returned point matches the requested latitude/longitude (the API rounds to 3 decimals) |
| Values | each value is a finite number (never text or boolean) and either the fill value or within physical plausibility bounds (e.g. relative humidity 0–100, temperature −90 to 60 °C) |
| Missing values | the fill value is converted to `value = null`, `status = unavailable`, `reason = source_fill_value`; it is never 0 and never estimated |

**One failed response fails the whole run.** No partial update is published, so every place always shares the same dataset version.

### 4.4 Duplicates

The key of an observation is **(place, parameter, date)**.

- Duplicate keys inside the retrieved batch or the stored dataset stop the run.
- A retrieved row whose key is already stored is **skipped**, never appended, and counted as `duplicates_skipped`.
- Before publishing, the written file is re-read and its keys are checked for uniqueness.

### 4.5 Days NASA has not published yet

For each parameter, days after its newest available value are **not stored**. They are not "missing"; they are simply not published yet, and the next run requests them again (counted as `not_yet_published`).

A fill value on or before that date is a real gap in the provider's data and is stored as `unavailable`.

### 4.6 Provider revisions (optional refresh)

By default, values that were validated earlier are never changed. `--refresh-days N` re-requests the last N days before each parameter's watermark. Inside that window a changed value (including a gap NASA has since filled) replaces the stored one and is counted as `revised`. The replacement goes into a **new version**; the earlier version is kept.

A value that differs from the stored one **outside** the refresh window is kept as stored, but it is not hidden: it is counted as `revision_ignored` and the first 50 keys are listed in the run record, so an operator can decide to run with `--refresh-days`.

### 4.7 Publishing

1. The full dataset (existing + new rows) is written to `staging/<version>/`.
2. It is re-read and verified (row count, unique keys) and its SHA-256 is computed.
3. The folder is moved to `versions/<version>/` in one step.
4. `current.json` is replaced in one step (`os.replace`).

Published versions are never modified. A reader that opened the old version keeps reading a complete file; a reader that opens `current.json` afterwards sees the new one.

### 4.8 Failure behaviour

| Situation | Result |
|---|---|
| API unreachable, timeout, HTTP error | Bounded retries for timeouts, 429 and 5xx; then `failed` |
| Response fails any validation check | `failed`; problems listed in the run record |
| One place fails, others succeed | `failed`; nothing published |
| Crash or error while writing | `failed`; `staging/` is removed; `current.json` was never touched |
| Another update is running | `failed` immediately (`update.lock` exists); the other run is not disturbed |
| Nothing new published by NASA | `no_update`; dataset unchanged |

In every case `current.json` and the published version are byte-for-byte unchanged.

## 5. What is stored

Under `data/processed/nasa_power/` (git-ignored; not committed):

```text
current.json                      pointer to the validated version
versions/<dataset_version>/
    nasa_power_daily.csv          one row per place × parameter × day
runs/<run_id>.json                one record per run, including failed runs
update.lock                       present only while a run is active
```

**Dataset columns:** `place`, `query_lat`, `query_lon`, `grid_lat`, `grid_lon`, `parameter`, `date`, `value`, `status`, `reason`, `unit`, `source_unit`, `community`, `api_version`, `sources`, `time_standard`, `provisional`, `retrieved_at`.

`to_output_record()` turns a stored row into an ADR-0002 record (`source_id = nasa_power`, `temporal_interpretation = recent_provisional` or `historical_dated`, `resolution_arcsec` as the coarser axis of the source grid: 3600 for the 1° CERES solar parameters and 2250 for the MERRA-2 parameters, whose cells are 0.5° in latitude by 0.625° in longitude). The tests validate every converted row with `validate_record`.

**Run record (retrieval metadata):**

| Field | Content |
|---|---|
| `source` | NASA POWER Daily API, endpoint, format, time standard |
| `parameters` | each parameter and its community |
| `requested_range` | first and last day requested overall; `requested_range_by_community` gives the window of each group |
| `requests[]` | per request: place, full URL (all API parameters), start, end, `retrieved_at` (UTC), HTTP status, bytes, SHA-256 of the response, API version, sources, `validation` (passed/failed), problems |
| `validation_status` | `passed`, `failed` or `not_run` |
| `counts` | fetched, new, duplicates_skipped, revised, not_yet_published, unavailable_stored, revision_ignored (+ `revision_ignored_keys`, first 50) |
| `outcome` | `published`, `no_update` or `failed`, with `reason` |
| versions | `previous_version`, `new_version`, `current_version`, dataset SHA-256 and row count |
| `latest_validated_date_before` / `_after` | per parameter |

## 6. How to run it

From the repository root. Only the Python standard library is needed.

**First run** (creates the store; choose the first day to hold):

```bash
python -m src.preprocessing.nasa_power_update --initial-start 20260101
```

**Every later run** (requests only the new days):

```bash
python -m src.preprocessing.nasa_power_update
```

**Pick up NASA's revisions and filled gaps** (e.g. weekly):

```bash
python -m src.preprocessing.nasa_power_update --refresh-days 120
```

| Option | Meaning |
|---|---|
| `--initial-start YYYYMMDD` | first day to hold; required on the first run only |
| `--end YYYYMMDD` | last day to request (default: yesterday, UTC) |
| `--refresh-days N` | also re-request the N days before each parameter's latest date and accept revisions |
| `--parameters NAME ...` | restrict to some of the 15 parameters |
| `--places FILE` | places CSV (default `data/processed/pilot_locations.csv`) |
| `--store DIR` | store folder (default `data/processed/nasa_power`) |
| `--config FILE` | read store, places, start date, parameters and retention from a version-controlled file; a flag on the command line wins (added in 01A-109). Paths inside the file are relative to the repository root; `--store` and `--places` on the command line are relative to the current folder |
| `--keep-versions N` | after a successful publication, delete all but the newest N versions; the current version always stays. N must be 1 or more; anything else is refused before the run starts (added in 01A-109; default: keep every version) |

The command prints the outcome and exits with code 0 for `published` or `no_update`, and 1 for `failed`.

**Scheduling.** Run it from a scheduler outside the MCP server container, for example daily with cron:

```text
15 6 * * *  cd /path/to/repo && python -m src.preprocessing.nasa_power_update >> logs/nasa_power_update.log 2>&1
```

**After a failure.** Read `reason` and `requests[].problems` in the newest file under `runs/`, fix the cause, and run the command again. Nothing needs to be cleaned up. If a run was killed and left `update.lock` behind, check that no update is running and delete the file.

**Tests:**

```bash
python -m pytest tests/unit/test_nasa_power_update.py -q
```

## 7. Evidence

### 7.1 Live runs, 1 October 2026 (UTC), 26 places, 15 parameters

Run records are in [`01A-99-evidence/`](01A-99-evidence/).

| Run | Command | Outcome | Details |
|---|---|---|---|
| 1 | `--initial-start 20260901` | **published** | 52 requests, all HTTP 200 and valid. 11,700 values fetched; 6,916 stored (534 of them unavailable); 4,784 not yet published. Version `nasa-power-daily-20260927-r20261001T003104976058Z`. |
| 2 | (no options), 6 seconds later | **no_update** | 52 requests, all valid. 0 new; 6,916 duplicates skipped. Same version and SHA-256. |
| 3 | `--api-url …/does-not-exist` | **failed** | 52 requests, all HTTP 404. Nothing published. Same version and SHA-256 (`current-after-run-3.json`). |

Dataset SHA-256 after all three runs: `aab6c8cf9a37f623b62116b7dbb36982d14c2a5e7890d9c9f1f7023c85eac79c`.

Latest validated dates after run 1: 27 Sep 2026 for the eight meteorology and soil parameters; 25 Sep 2026 for `ALLSKY_SFC_SW_DWN` and `CLRSKY_SFC_SW_DWN`; `null` for the five parameters NASA publishes about three months late, because the store starts on 1 September.

### 7.2 Automated tests (no network)

30 tests in `tests/unit/test_nasa_power_update.py` use a fake Daily API (the three `http_fetch` tests use a fake `urlopen`):

| Scenario | Test |
|---|---|
| Successful first load; per-parameter latest dates | `test_first_load_publishes_and_records_latest_validated_dates` |
| Successful incremental update; old version kept | `test_update_requests_only_the_new_range_and_appends` |
| No update: nothing new published | `test_no_update_when_nothing_new_is_published` |
| No update: already current, no requests made | `test_no_requests_when_already_up_to_date` |
| Per-group window: a current group is not re-requested while another lags | `test_current_group_is_not_re_requested_while_another_lags` |
| Provider revisions outside the refresh window are counted, not hidden | `test_revisions_outside_the_refresh_window_are_counted_not_hidden` |
| HTTP retries: transient errors then success; bounded 5xx retries; no retry on 4xx | `test_http_fetch_retries_connection_errors_then_succeeds`, `test_http_fetch_returns_503_after_bounded_retries`, `test_http_fetch_does_not_retry_client_errors` |
| Duplicates skipped / rejected | `test_duplicates_are_skipped_not_appended`, `test_duplicate_observations_in_a_batch_are_rejected` |
| HTTP failure leaves the dataset untouched | `test_http_failure_leaves_the_validated_dataset_untouched` |
| Incomplete retrieval publishes nothing | `test_incomplete_retrieval_publishes_nothing` |
| Invalid responses: wrong unit, missing parameter, missing day, wrong location, text value, impossible value, wrong fill value, no header, non-JSON | `test_invalid_responses_are_rejected_and_nothing_is_published` (8 cases), `test_non_json_response_is_rejected` |
| Fill values stay unavailable | `test_fill_values_become_unavailable_never_zero` |
| Provider revisions only inside the refresh window | `test_refresh_window_records_provider_revisions` |
| Retrieval metadata | `test_run_record_holds_the_retrieval_metadata` |
| Concurrent update blocked | `test_a_running_update_blocks_a_second_one` |
| ADR-0002 compliance of stored rows | `test_stored_rows_convert_to_valid_adr_0002_records` |

## 8. Exit-criteria check

| Exit criterion | Where addressed | Status |
|---|---|---|
| Daily API documented as the primary programmatic update mechanism | §2 | Drafted |
| Records the latest successfully validated data date in local storage | §4.1; `current.json` → `latest_validated_date` | Drafted |
| Determines the new date range and retrieves new observations programmatically | §4.2; `plan_range`, `run_update` | Drafted |
| Validates parameters, units, dates, spatial context, missing values, response structure | §4.3; `validate_response` | Drafted |
| Duplicates detected and prevented | §4.4; `merge`, `publish` | Drafted |
| Retrieval metadata: source, API parameters, date range, timestamp, validation status | §5 run record | Drafted |
| New data published only after validation succeeds | §4.3, §4.7 | Drafted |
| Failed, incomplete or invalid retrieval does not modify the validated dataset | §4.8; evidence run 3 | Drafted |
| One successful update and one no-update/failure scenario demonstrated | §7 | Drafted |
| Workflow and run instructions documented | this document, §6 | Drafted |

"Drafted" means written and tested. It still needs a pull request and independent review.

## 9. Limits and follow-ups

- **Start date and slow parameters.** If the store starts later than about four months ago, the five slow parameters stay `null` and every run re-requests their group from the start date until NASA publishes them. Because windows are per community group, the `AG` group (PAR and soil wetness) is re-requested while `RE` is current; `RE` still re-requests its own lagging solar components (DNI, diffuse, clearness, cloud) together with the current meteorology, since they share one request. Initialising from an earlier date (e.g. 1 January) avoids the repeated catch-up.
- **Provisional values.** `provisional` is set per response, from its `sources`, not per value. A scheduled `--refresh-days` run is needed to pick up NASA's later corrections; the default run never changes validated values.
- **Whole-dataset copy per version.** Each version holds the full table. That is simple and safe at the current size (about 142,000 rows per year for 26 places); partitioning by year is the next step if the history grows.
- **Old versions are pruned only on request.** By default every version stays. `--keep-versions N` (or `keep_versions` in a configuration file) removes the oldest ones after a successful publication; see `01A-109-nasa-power-sprint3-configuration.md`.
- **Daily only.** Hourly and monthly updates would need their own unit table (hourly solar is `Wh/m^2`; the monthly endpoint returns an extra annual value, see ADR-0002).
- **MCP server.** The server does not read this store yet; that belongs to the NASA POWER tool work.
- **End date is "yesterday in UTC",** while NASA POWER days are in local solar time. The trimming rule in §4.5 makes this harmless: a day that is not published yet is never stored.
