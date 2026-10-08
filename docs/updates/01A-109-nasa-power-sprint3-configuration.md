# 01A-109 - NASA POWER update workflow: Sprint 3 configuration

| | |
|---|---|
| User story | 01A-108 - Operationalize NASA POWER for Sprint 3 MCP Access |
| Task | 01A-109 - Configure Existing NASA POWER Update Workflow |
| Owner | Pooja Shah |
| Reviewer | Matthew Kope (review on PR #68) |
| Depends on | 01A-106 (parameter map), 01A-107 (bounded parameter set), 01A-99 (update workflow) |
| Feeds | Production of the MCP-ready NASA POWER data, and the NASA POWER MCP tool |
| Built on | 2026-10-08, `main` at `bdcf56e` |

## 1. What this task does

The update workflow from 01A-99 is kept as it is. This task gives it one
version-controlled configuration for Sprint 3: which parameters, which
places, which dates and how many old versions to keep. It also checks that the
workflow can carry 25 years of data, because the Sprint 2 runs held one month.

## 2. The configuration

File: `config/nasa_power_sprint3.json`

| Setting | Value | Why |
|---|---|---|
| `parameters` | `ALLSKY_SFC_SW_DWN`, `T2M`, `PRECTOTCORR`, `CLRSKY_SFC_SW_DWN`, `CLOUD_AMT`, `T2M_MAX`, `T2M_MIN` | The bounded set approved in 01A-107. All seven are in the `RE` community, so one request covers them. |
| `initial_start` | `2001-01-01` | Required by 01A-107 section 3.4: covers the 20-year question (Q19) with margin. |
| End date | Yesterday (UTC), on every run | The workflow default; not a setting. Days NASA has not published yet are never stored. |
| `places` | `data/processed/pilot_locations.csv` | The 26 pilot places used for GSA (section 3). |
| `store` | `data/processed/nasa_power_sprint3` | A new store. The Sprint 2 store starts on 1 September 2026, and the workflow refuses to change a store's start date. |
| `keep_versions` | `5` | Each version is a full copy of about 270 MB (section 6). |

Run it:

```bash
python -m src.preprocessing.nasa_power_update --config config/nasa_power_sprint3.json
```

The same command serves the first load and every later run. A flag on the
command line overrides the file, for example `--store` for a test folder.

## 3. Locations

26 places: 10 Virginia cities and 16 use-case cities. Coordinates are sent to
the API as written here.

| Place | Group | Latitude | Longitude |
|---|---|---|---|
| Richmond, VA | virginia-cities | 37.5407 | -77.436 |
| Virginia Beach, VA | virginia-cities | 36.8529 | -75.978 |
| Norfolk, VA | virginia-cities | 36.8508 | -76.2859 |
| Arlington, VA | virginia-cities | 38.8816 | -77.091 |
| Fairfax, VA (GMU) | virginia-cities | 38.8304 | -77.3078 |
| Charlottesville, VA | virginia-cities | 38.0293 | -78.4767 |
| Roanoke, VA | virginia-cities | 37.271 | -79.9414 |
| Blacksburg, VA | virginia-cities | 37.2296 | -80.4139 |
| Harrisonburg, VA | virginia-cities | 38.4496 | -78.8689 |
| Bristol, VA | virginia-cities | 36.5951 | -82.1887 |
| Washington, DC | use-case-cities | 38.9072 | -77.0369 |
| Phoenix, US | use-case-cities | 33.4484 | -112.074 |
| Seattle, US | use-case-cities | 47.6062 | -122.3321 |
| Nairobi, Kenya | use-case-cities | -1.2921 | 36.8219 |
| Lagos, Nigeria | use-case-cities | 6.5244 | 3.3792 |
| Cairo, Egypt | use-case-cities | 30.0444 | 31.2357 |
| Berlin, Germany | use-case-cities | 52.52 | 13.405 |
| Madrid, Spain | use-case-cities | 40.4168 | -3.7038 |
| New Delhi, India | use-case-cities | 28.6139 | 77.209 |
| Beijing, China | use-case-cities | 39.9042 | 116.4074 |
| Santiago, Chile | use-case-cities | -33.4489 | -70.6693 |
| Calama, Chile (Atacama) | use-case-cities | -22.456 | -68.929 |
| Sydney, Australia | use-case-cities | -33.8688 | 151.2093 |
| Reykjavik, Iceland | use-case-cities | 64.1466 | -21.9426 |
| Riyadh, Saudi Arabia | use-case-cities | 24.7136 | 46.6753 |
| Jakarta, Indonesia | use-case-cities | -6.2088 | 106.8456 |

NASA POWER has no coverage limit, so Reykjavik returns values here although
GSA has none there. The two sources stay separate records.

## 4. Date ranges

| Range | Value |
|---|---|
| First day held | 1 January 2001 |
| Last day requested | Yesterday (UTC) on each run |
| Last day stored, per parameter | The newest day NASA has published for that parameter |
| Expected delay | About 3 days for temperature and precipitation, about 5 days for all-sky radiation, patchy recent weeks for clear-sky radiation, about 3 months for cloud amount |
| Requests | Split by calendar year: 26 places x 26 years = 676 for the first load |

The first day cannot be changed after the first run. A different start date
needs a new store folder.

## 5. Decision: collect the seven parameters, not all fifteen

01A-107 section 4 suggested that the store keep collecting all fifteen Sprint 2
parameters while the MCP tool exposes seven. This configuration collects only
the seven. Reasons:

| | Seven parameters | Fifteen parameters |
|---|---|---|
| Rows from 2001 to today | 1.71 million (measured) | about 3.7 million (estimated) |
| Size of one version | 270 MB (measured) | about 580 MB (estimated) |
| Peak memory for one run | about 2.4 to 2.9 GB (measured) | about 5 to 6 GB (estimated) |
| Requests for the first load | 676 | 1,352 (two communities) |

- The fifteen-parameter store would not fit comfortably in the memory of a
  laptop or a small virtual machine.
- No Sprint 3 question or tool uses the other eight parameters.
- Nothing is lost. If a parameter is added to the configuration later, the
  workflow requests it from the store's first day automatically, because it
  has no stored value yet.

The fifteen-parameter figures are scaled from the seven-parameter
measurements and were not run.

## 6. Scale check

The workflow was run at full size with a local stand-in for the API (no
network), using this configuration: 26 places, seven parameters, 1 January
2001 to 6 October 2026. Script: `scripts/validation/nasa_power_scale_check.py`.
Result: `01A-109-evidence/scale-check.json`.

| Run | Requests | Rows in dataset | New rows | Duplicates skipped | Processing time | Peak memory |
|---|---|---|---|---|---|---|
| Initial load | 676 | 1,709,760 | 1,709,760 | 0 | 14 s | 2.4 GB |
| Daily run (one new day) | 26 | 1,709,942 | 182 | 14,248 | 14 s | 2.4 GB |
| Weekly refresh run (120 days) | 26 | 1,710,124 | 182 | 36,088 | 14 s | 2.9 GB |

What this shows:

- **The workflow handles the full history without code changes** to its
  retrieval, validation, merge or publication logic.
- **A daily run makes 26 requests, not 676.** It asks again for about the last
  three months, because cloud amount is published about three months late and
  shares a request with the current parameters. Those repeated values are
  recognised as duplicates and skipped.
- **Each version is a full 270 MB copy.** Without a retention rule a daily
  schedule would add about 8 GB a month. This is why `keep_versions` was added
  (section 7).
- **The machine needs about 3 GB of free memory** and about 1.6 GB of disk for
  five versions plus one being written.

Processing times exclude the network. A real request for one place and one
year took about 1 second on 8 October 2026, and the workflow pauses 1 second
between requests, so the first load should take roughly 25 minutes. That
figure is an estimate; the full live load belongs to the next task.

## 7. What was reused and what was added

Reused unchanged from 01A-99:

| Behaviour | How it applies here |
|---|---|
| Refresh | `--refresh-days 120` re-requests the last 120 days and accepts NASA's revisions in a new version; a normal run never changes validated values |
| Deduplication | Key (place, parameter, date); repeated values are skipped and counted; duplicate keys stop the run |
| Provenance | Every run writes a run record with each request URL, time, HTTP status, size, SHA-256, API version and sources; every version has a SHA-256 |
| Validation | Structure, units, dates, location, value range and fill value on every response; one failed response fails the run |
| Failure safety | A failed run publishes nothing and leaves the current version untouched |

Added in this task (`src/preprocessing/nasa_power_update.py`):

| Addition | What it does | Default behaviour |
|---|---|---|
| `--config FILE` | Reads store, places, start date, parameters and retention from a JSON file. Unknown keys, unknown parameters and malformed values are errors. | Without it, nothing changes |
| `--keep-versions N` | After a successful publication, deletes all but the newest N versions. N must be 1 or more; any other value is refused before the run starts. The current version is never deleted, a failed run deletes nothing, and removed versions are listed in the run record. | Every version is kept |

No retrieval, validation, merge or publication logic was changed. The 23
existing tests pass unchanged, and 13 tests were added (36 test functions,
57 cases).

## 8. Live check

The configuration was run three times against the real NASA POWER Daily API
on 8 October 2026, into a scratch store with an early end date so the check
stayed small. Result: `01A-109-evidence/live-config-check.json`.

| Run | End date | Outcome | Requests | Result |
|---|---|---|---|---|
| 1 | 31 January 2001 | published | 26, all HTTP 200 and valid | 5,642 rows (26 places x 7 parameters x 31 days) |
| 2 | 10 February 2001 | published | 26, all HTTP 200 and valid | 1,820 new rows; only 1 to 10 February requested |
| 3 | 10 February 2001 | no update | 0 | Already up to date; version unchanged |

The final dataset held 7,462 rows for 26 places and the seven parameters, all
available, with the expected units and no duplicate keys.

## 9. Operation

| Step | Command | When |
|---|---|---|
| First load | `python -m src.preprocessing.nasa_power_update --config config/nasa_power_sprint3.json` | Once |
| Daily update | The same command | Daily, from a scheduler outside the MCP server |
| Revisions | The same command with `--refresh-days 120` | Weekly |

If the first load fails, run the command again; nothing needs cleaning up. A
slow or unreliable connection can load in stages with `--end`, for example
`--end 20051231`, then `--end 20101231`, and so on. Each stage publishes a
version and the next stage requests only later days.

Example schedule (cron, UTC):

```text
15 6 * * 1-6  cd /path/to/repo && python -m src.preprocessing.nasa_power_update --config config/nasa_power_sprint3.json >> logs/nasa_power_update.log 2>&1
15 6 * * 0    cd /path/to/repo && python -m src.preprocessing.nasa_power_update --config config/nasa_power_sprint3.json --refresh-days 120 >> logs/nasa_power_update.log 2>&1
```

## 10. Limits

- **The full live load has not been run.** The scale check used a stand-in API
  and the live check covered 41 days. The full load is the next task.
- **The schedule is not installed.** Section 9 gives the commands; nobody has
  set up the scheduler on the Aurora VM.
- **Memory grows with history.** Each run reads the whole dataset. Storing by
  year would remove this, and is not needed at the current size.
- **Deleted versions cannot be traced to their data.** Their names stay in the
  run records, but the files are gone. Keep more versions if older data must
  stay reproducible.
- **Peak memory was measured on one laptop (macOS).** It will differ on other
  machines.

## 11. How to verify

From the repository root:

```bash
python -m pytest tests/unit/test_nasa_power_update.py -q
python scripts/validation/nasa_power_scale_check.py --out /tmp/scale-check.json
python -m src.preprocessing.nasa_power_update --config config/nasa_power_sprint3.json --store /tmp/nasa_check --end 20010131
```

The first command needs no network (57 passed). The second needs about 3 GB of
memory and no network. The third makes 26 real requests and should print
`published` with 5,642 new rows.

## 12. Exit criteria

| Exit criterion | Status | Evidence |
|---|---|---|
| Approved parameters configured | Met | Section 2; a test checks the file against the 01A-107 set |
| Locations/date ranges documented | Met | Sections 3 and 4 |
| Refresh/deduplication/provenance behavior reused | Met | Section 7; sections 6 and 8 show them working with this configuration |
| Configuration version-controlled | Met | `config/nasa_power_sprint3.json` |
| Independent verification completed | Open | Reviewer to run section 11 |
