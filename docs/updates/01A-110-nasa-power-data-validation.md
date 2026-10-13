# 01A-110 - Produce and validate the MCP-ready NASA POWER data

| | |
|---|---|
| User story | 01A-108 - Operationalize NASA POWER for Sprint 3 MCP Access |
| Task | 01A-110 - Produce and Validate MCP-Ready NASA POWER Data |
| Owner | Pooja Shah |
| Depends on | 01A-109 (Sprint 3 configuration), 01A-99 (update workflow) |
| Feeds | 01A-116 (NASA POWER MCP data access) |
| Run on | Team Aurora VM (`aurora`), 10 and 13 October 2026 |

## 1. What this task does

It runs the update workflow with the Sprint 3 configuration to produce the real
NASA POWER store, and checks that store with a script that anyone can re-run.

## 2. The data produced

Current version: `nasa-power-daily-20261009-r20261013T153357919187Z`

| | |
|---|---|
| Places | 26 (`data/processed/pilot_locations.csv`) |
| Parameters | 7 |
| Dates | 2001-01-01 to 2026-10-09 |
| Daily values | 1,711,216 |
| Available | 1,709,744 |
| Unavailable (stored as null with a reason) | 1,472 |
| Valid zero values | 85,016 |
| Provisional values (near-real-time sources) | 49,374 |
| Source | NASA POWER Daily API v2.10.0, `RE` community, local solar time |
| Licence | CC BY 4.0; credit NASA Langley Research Center POWER Project |

Per parameter:

| Parameter | Unit | Values | Unavailable | Latest published day |
|---|---|---|---|---|
| `ALLSKY_SFC_SW_DWN` | kWh/m2/day | 244,686 | 24 | 2026-10-07 |
| `CLRSKY_SFC_SW_DWN` | kWh/m2/day | 244,686 | 1,448 | 2026-10-07 |
| `CLOUD_AMT` | % | 242,892 | 0 | 2026-07-30 |
| `T2M` | degC | 244,738 | 0 | 2026-10-09 |
| `T2M_MAX` | degC | 244,738 | 0 | 2026-10-09 |
| `T2M_MIN` | degC | 244,738 | 0 | 2026-10-09 |
| `PRECTOTCORR` | mm/day | 244,738 | 0 | 2026-10-09 |

The store holds only NASA POWER irradiance and meteorology (kWh/m2/day, degC,
mm/day, %). Every record names NASA POWER as its source. It holds no GSA
PVOUT values and is served only by the NASA POWER tools (ADR-0003 rule 2), so
irradiance is never mixed with PV power potential.

The 1,448 unavailable clear-sky values and the 24 all-sky values are fill
values that NASA returned inside published days. They are not an error.
01A-107 describes the cause: the solar parameters are patchy in recent weeks
and the gaps are filled later. The refresh run of section 3 shows this
happening: it recovered 647 values that had been unavailable. The dates of
the remaining 1,472 were not analysed in this task.

The parameters end on different days because NASA publishes them with
different delays. Cloud amount is about ten weeks behind. A day that NASA has
not published is not stored; it is never filled with a guess.

## 3. The runs

| Run | When (UTC) | Kind | Outcome | Requests | Result |
|---|---|---|---|---|---|
| `r20261010T224527143593Z` | 10 Oct, 22:45 to 23:04 | First load, 2001 to today | published | 676 | 1,710,098 new values |
| `r20261013T152027493173Z` | 13 Oct, 15:20 | Forced failure (section 5) | failed | 0 | Store unchanged |
| `r20261013T152139129694Z` | 13 Oct, 15:21 to 15:22 | Normal update | published | 26 | 1,118 new values |
| `r20261013T153357919187Z` | 13 Oct, 15:33 to 15:35 | Refresh, `--refresh-days 120` | published | 26 | 1,612 values revised |

The first load took 19 minutes. All 728 requests of the published runs returned
HTTP 200 and passed validation, and each one has its URL, retrieval time and
checksum in the run record.

The counts of the first load add up: 1,713,166 fetched = 1,710,098 stored +
3,068 not yet published. The normal update fetched 19,110 values (26 places x
7 parameters x 105 days): 1,118 new, 13,884 identical to stored values, 2,496
not yet published, and 1,612 that differed from the stored value.

### Revised values

NASA first publishes recent days from near-real-time sources and later replaces
them. The normal update found 1,612 stored values that NASA had since changed
and left them as they were, as designed. The refresh run then took them. After
it, 647 values that had been unavailable were available (2,119 unavailable
before, 1,472 after). This is the weekly refresh run described in 01A-109,
shown here on real data.

## 4. Validation

Script: `scripts/validation/check_nasa_power_store.py`

```bash
python scripts/validation/check_nasa_power_store.py --out evidence.json
```

It reads the current version of the store and runs 22 checks. It was run three
times: after the first load, after the normal update and after the refresh.
All 22 checks passed each time.

| Exit criterion | Checks | Result |
|---|---|---|
| Real data generated | File checksum and row count equal the recorded ones; every configured place and parameter is present and no other; every place has every parameter; the current version was produced by a recorded run | PASS |
| Schema and contract checks pass | Every row converts to a valid ADR-0002 output record (1,711,216 records); status and reason use the agreed vocabulary; no duplicate place, parameter and date | PASS |
| Units and temporal and spatial context validated | Every row has the expected unit and source unit; every row has the local solar time standard; every row is at its configured point; every series starts on 2001-01-01 and has no missing or repeated day; no day is stored after a parameter's latest published day; every value is inside its physical range | PASS |
| Provenance and attribution retained | Every row carries API version, sources and retrieval time; every published run has complete request provenance; the licence and credit line are in the version pointer | PASS |
| Missing distinct from valid zero | A missing value is null with a reason, never a number; the fill value (-999) is never stored as a value. The store holds 1,472 unavailable values and 85,016 valid zeros | PASS |
| Independent verification completed | Matthew Kope, 13 October 2026 (pull request #72): rebuilt the store on the VM from the documented command in a separate worktree. 22 of 22 checks passed and every count equals this version; only the file checksum differs, because the retrieval times differ | Done |

A PASS is not automatic. `tests/unit/test_check_nasa_power_store.py` builds a
small store, checks that it passes, and then damages it in seven ways (a
duplicate row, a removed day, a wrong unit, a temperature of 99 degC, the
fill value stored as a value, a missing row that keeps a number, and a
changed file). Each one fails on the matching check. The reviewer ran the
same kind of test by hand with the same result.

## 5. A failed update does not change the data

An update was run against an address that does not exist
(`--api-url https://power.invalid/api`).

- The run was recorded as `failed` with the reason `Name or service not known`.
- The SHA-256 of `current.json` was the same before and after
  (`before_failure.txt`, `after_failure.txt`).
- The current version stayed `nasa-power-daily-20261007-r20261010T224527143593Z`.

## 6. Where the data is

`data/processed/nasa_power_sprint3` in the repository folder on the VM. The
`data` folder is not in git (a version is about 270 MB), so the store is
produced by running the workflow, not by cloning.

Open point for 01A-116: the store is now under one user's home folder on the
VM. Before the MCP tool reads it, the team should agree on a shared path, or
each user produces the store with the command in 01A-109 (19 minutes).

## 7. Evidence

Folder: `docs/updates/01A-110-evidence/`

| File | What it is |
|---|---|
| `nasa_power_load.log` | Output of the first load |
| `nasa_power_store_check.json` | Validation after the first load |
| `before_failure.txt`, `after_failure.txt` | Checksum of `current.json` around the forced failure |
| `nasa_power_failure.log` | Output of the forced failure |
| `nasa_power_update.log` | Output of the normal update |
| `nasa_power_store_check_after_update.json` | Validation after the normal update |
| `nasa_power_refresh.log` | Output of the refresh run |
| `nasa_power_store_check_after_refresh.json` | Validation of the current version |
