# 01A-228: Move All MCP Server Data into One Indexed SQLite Store So the Server Scales

YouTrack: [01A-228](https://daencapstone.myjetbrains.com/youtrack/issue/01A-228). Pull request:
[#137](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/137)
· Owner: John Matthew Kope (`jkope`) · Verifier: Pranavi Potnuru
(`ppotnuru`) · Related: 01A-219, 01A-205, 01A-202, 01A-77.

**Campaign 1 (01A-171) is complete (12 Nov 2026); waiting on Pranavi's review, then merge.**

* **Scope change (10 November 2026).** The card first covered the NASA POWER
  store only. It now covers all data the MCP server reads. The evidence and
  the three review rounds of the first stage (`nasa-power-only-stage/`) are
  archived outside the repository (section 8); everything below is for the new
  scope and was measured again.
* All evidence here is offline. **No ClimateGPT or other model request was
  sent.**
* Partner guide: [`docs/mcp/nasa-power-sqlite-store.md`](../../../mcp/nasa-power-sqlite-store.md).

## No effect on results

This pull request is to be merged after Campaign 1 and must not change any
result. It does not:

| New behaviour | Default | How to turn it on |
|---|---|---|
| All tools read the SQLite store | **off** | `NASA_POWER_SQLITE=on` in the server's environment (also `1`, `true`, `yes`) |
| The update job builds the SQLite file when it publishes a version | **off** | `--build-sqlite`, or `"build_sqlite": true` in the job's configuration file |
| Another GSA place roster | **off** (the repository roster) | `GSA_PLACES_PATH=<file>` (used by the benchmark for the scaled store) |

* **With nothing set, the server takes the same path as `main`.** The GSA
  lookups check the setting first and do not touch the SQLite code; the NASA
  POWER reader does the same. The runner writes the new setting into its
  evidence only when it is set, so evidence files are unchanged too.
* **Proof:** `tests/unit/test_default_path_same_as_main.py` runs 23 calls over
  all seven tools (results, errors and unavailable values) and the advertised
  place lists, and requires them to be byte-identical to the outputs written
  on `main` at `1bc98e7`
  (`tests/fixtures/mcp/default_path_outputs_main.json`, written there by
  `scripts/evaluation/default_path_outputs.py`). It does so with the setting
  unset, with six values that are not "on", and with a SQLite file lying
  beside the data.
* **Turned on, results are identical too** (section 3), but that is not what
  protects the campaigns: the default is.
* **Both sides run in CI's normal `pytest`:** the default as above, and every
  switch turned on inside the tests (`tests/unit/test_switches_on.py` and the
  tests named in section 2).
* **Campaign 2 runs with it off** (nothing set), as Campaign 1 does. Turning
  it on for a campaign would be a separate decision.

## 1. Change

### One SQLite file per published data version

`versions/<version>/nasa_power_daily.sqlite`, beside the published CSV, built
with the Python standard-library `sqlite3` module (no new dependency).

| Table | Built from | Index |
|---|---|---|
| `nasa_power_daily` | the published CSV: every column as text, plus `row_number` | `(place, parameter, date)` |
| `gsa_records` | the GSA PVOUT records JSON the server serves (`GSA_RECORDS_PATH`, else `data/processed/gsa_pvout_records.json`, else the validated snapshot): one row per record, unchanged | `(record_kind, area_key)` |
| `gsa_pilot_values` | `data/processed/pilot_pvout_values.csv`, every column as text | primary key |
| `places` (shared) | every place of the NASA POWER data, of the NASA POWER roster (`pilot_locations.csv`) and of the GSA roster (`pilot-places.csv`), with the GSA record each GSA place resolves to | `place` (primary key), `place_key` |
| `provenance_manifests` | `docs/provenance/gsa_manifest.json`, `processed_manifest.json`, as text | primary key |
| `store_meta` | dataset version; **row count and SHA-256 of the rows of every table**; size and SHA-256 of every source file | |

* **Builder:** `src/mcp/nasa_power_sqlite.py` (file, NASA POWER table,
  publication) and `src/mcp/store_tables.py` (the other tables).
* **Manifest** `nasa_power_daily.sqlite.json` beside the file: the same facts
  plus the SHA-256 and size of the SQLite file.
* **Checks before the file appears:** the CSV's row count and SHA-256 equal
  those in `current.json`; the table holds the same number of rows; the GSA
  records pass the file reader's validation; SQLite's integrity check passes;
  no source changed during the build.
* **Atomic:** file and manifest are renamed into place as a pair; a failed
  build leaves the folder as it was.
* **A source the file reader would refuse is left out** and named in the
  manifest (`"stored": false` and the reason), so the file reader keeps
  reporting the problem itself.
* **Commands:** `python -m src.mcp.nasa_power_sqlite build --store <store>`
  and `verify --store <store>`. `verify` compares every NASA POWER row with
  the CSV, recomputes every table's row count and checksum, and checks that
  the files the server would read now are the ones stored.
* **Layout version 2.** A file built in the first stage (version 1) is not
  used; rebuild with `--force`.

### Readers

* **One setting for all tools:** `NASA_POWER_SQLITE=on`. The name is kept from
  the first stage.
* **Read-only:** opened with `mode=ro&immutable=1`; no lock, no writes.
* **NASA POWER tools** (`src/mcp/nasa_power_data.py`): rows and place list
  from SQLite, as in the first stage; the roster place list from the shared
  `places` table.
* **GSA tools** (`src/mcp/gsa_pilot_data.py`): the four lookups (place list,
  point record, area list, area record) are answered from `places` and
  `gsa_records` with the file readers' matching rules. With no records file,
  the older source is answered from `gsa_pilot_values` and the stored
  manifest through the same record-building code.
* **Fallback to the current readers**, with one logged warning:
  * the SQLite file is missing, belongs to another version or CSV, is older
    than a change to the CSV (size or modification time), has the old layout,
    or cannot be read: all tools;
  * a GSA, roster or manifest file on disk is not byte-for-byte the stored
    one (size, then SHA-256, computed once per file state): the tools that
    use that file. This is why results cannot differ: a table answers only
    for the exact file it was built from.
* **New version, no restart:** every call reads `current.json` and opens the
  SQLite file beside the data file it names.
* **`NASA_POWER_INDEX=off`** still restores the pre-01A-219 readers and takes
  precedence.

### Other files

* `scripts/integration/climategpt_mcp_nl.py`, `docker-compose.mcp.yml`: pass
  the setting to the server. No default changes.
* `src/preprocessing/nasa_power_update.py`: optional `--build-sqlite`.
* `scripts/evaluation/replay_nasa_sqlite.py` (section 3),
  `nasa_sqlite_benchmark.py`, `scale_nasa_store.py` (section 4),
  `default_path_outputs.py` (above).

## 2. Tests

103 tests added (`main` at `1bc98e7` has 1214; this branch has 1317):

* `tests/unit/test_nasa_power_sqlite.py` (58) and four in
  `tests/unit/test_nasa_power_update.py`: the first stage (builder, same
  rows, setting, fallback, read-only, new version, publication, scaler), plus
  two for a CSV changed after the build (same size, other content; other
  modification time).
* `tests/unit/test_store_tables.py` (21):
  * the file holds every dataset; each table's row count and checksum are
    recorded and can be recomputed; records, CSV rows and manifests are stored
    unchanged;
  * the shared `places` table joins both rosters and the NASA POWER places;
    the GSA lookup uses its index;
  * `verify` finds a changed table and a changed source file;
  * all GSA tools, the source list and the tool list give identical output
    from SQLite, **with no file reader called**;
  * lookups return the same objects and the same error messages;
  * fallbacks: setting off, `NASA_POWER_INDEX=off`, no file, no store, old
    layout, changed records file (also same size), changed roster, another
    legacy CSV, stored content that cannot be used;
  * sources the file reader refuses (duplicate coordinates, duplicate names,
    missing or invalid files) are left out and the tool output stays the same;
  * the older GSA source (pilot CSV and manifest);
  * the NASA POWER roster from `places`;
  * the replay collects stored calls of every tool; the benchmark calls cover
    every tool.
* `tests/unit/test_default_path_same_as_main.py` (11): see "No effect on
  results".
* `tests/unit/test_switches_on.py` (9): each switch set inside the test.

| Switch, turned on in the test | Tests |
|---|---|
| `NASA_POWER_SQLITE` = `on`, `1`, `true`, `yes`, ` ON ` | `test_switches_on.py`: all three tool families answered by SQLite, 0 fallbacks, no index build. Also most of `test_nasa_power_sqlite.py` and `test_store_tables.py`, and `test_turned_on_the_output_is_still_the_same_as_main` (same bytes as `main`) |
| `--build-sqlite`, `"build_sqlite": true` | `test_switches_on.py`: the flag and the configuration key reach the update job (off without them); `test_nasa_power_update.py`: the version is published with a verified SQLite file, and a failed build publishes nothing |
| `GSA_PLACES_PATH` | `test_switches_on.py`: the named roster is used by the file readers, and is stored and served with SQLite on; `test_store_tables.py`: a roster changed after the build |
| Runner evidence record | `test_switches_on.py`: `mcp_server_settings` holds `NASA_POWER_SQLITE` only when it is set |

| Where | Command | Result |
|---|---|---|
| Mac (Python 3.11.15) | `pytest tests/unit tests/mcp` | 1383 passed, 19 skipped at `685b05c` (12 November, after merging current `main`; no source or evaluation-code change since `91c4931`); 1317 at `8f74fdd` |
| Mac | `flake8 src tests scripts/mcp_validation --select=E9,F63,F7,F82`; `black --check src tests scripts/mcp_validation` | 0 problems; unchanged |
| Aurora VM (`~/venv-full`, Python 3.14.4, worktree `~/draft-sqlite-nasa-index-wt`) | same three commands | 1383 passed, 19 skipped, 0 flake8 problems, black unchanged at `685b05c` ([run-vm-685b05c.txt](run-vm-685b05c.txt)) and at `9eff38f`; 1317 at `8f74fdd` (log archived, section 8) and at `87c4b28`; 1308 at `a0658ba`, 1306 at `6bdbba4` and 1294 at `b6f7ff6`, before the later tests were added (those logs are archived, section 8) |
| CI (`team-aurora/local-ci`) | flake8, black, `tests/unit`, `tests/mcp` | success on `685b05c` (12 November 2026, 23:10 UTC), `91c4931` and `9eff38f` (merge with current `main`), which hold all 1383 tests; on `8f74fdd` (11 November 2026, 05:48 UTC), and earlier on `a0658ba` (the last behaviour change in the SQLite code), `6bdbba4` and `b6f7ff6`. It failed once in between, on `bf665ce`: a new switch-on test ran out of temporary space in the CI sandbox; the tests now delete their stores (`8f74fdd`): flake8, black, pytest passed |

## 3. Replay: every stored call of every tool, current readers against SQLite

[`scripts/evaluation/replay_nasa_sqlite.py`](../../../../scripts/evaluation/replay_nasa_sqlite.py)
collects every executed tool call stored under `docs/evaluation`: the 19
files of the 01A-219 replay set and 42 more evidence files that store executed
calls (which add the Global Solar Atlas and discovery calls). **5,310 stored
calls in 61 files, 731 distinct** at the current head (the merge with `main`
added evidence files; the earlier run at `a0658ba` found 3,708 calls in 52
files, 526 distinct, all identical).

1. Pass 1 replays every distinct call through `server.call_tool` with the
   current readers (SQLite off).
2. The in-memory index is dropped and the file-read counters are reset.
3. Pass 2 replays every call with `NASA_POWER_SQLITE=on`.
4. For each call it compares `isError`, the full structured content
   (canonical JSON) and the text content. The advertised tool list is
   compared the same way.

It fails if any call differs, if the SQLite file does not pass `verify`, if
any lookup in pass 2 fell back, if the in-memory index was built in pass 2,
or if a GSA file reader ran in pass 2.

Aurora VM, frozen store version
`nasa-power-daily-20261027-r20261030T061501236256Z`, GSA source: the validated
snapshot (the one the server serves there), commit `b2e4d6d` (13 November
2026, 02:48 UTC; no source or evaluation-code change since `91c4931`,
where the SQLite file was built), clean tree:

| Tool family | Stored calls | Distinct | Identical | Errors or statuses among them |
|---|---:|---:|---:|---:|
| NASA POWER (3 tools) | 2,358 | 526 | **526** | 101 |
| of which the 01A-219 replay set | | 170 | **170** | |
| Global Solar Atlas (3 tools) | 2,739 | 201 | **201** | 51 |
| Discovery (source list) | 213 | 4 | **4** | 1 |
| **All** | **5,310** | **731** | **731** | |
| Advertised tool list | | | identical | |

* **Pass 2 was answered by SQLite only:** 5,084 SQLite lookups (2,451 GSA,
  2,198 place lists, 435 NASA POWER row reads), 0 fallbacks, 0 index builds,
  0 GSA file reads. Pass 1 read the GSA records file 2,451 times.
* 32 stored calls are to two tools the server no longer offers
  (`get_solar_forecast`, `list_global_solar_atlas_available_pv_power_potential_geographies`);
  they are counted and not replayed.
* The comparison with the results stored in the old evidence (237 of 364
  identical at this store version) is reported but is not the criterion.
  The differences are the same with both readers; the likely cause is output
  changes merged after those runs, which was not checked.
* Same result in the verifier's own replay at `b2e4d6d` (731 of 731, review
  of 13 November). The earlier VM run at `a0658ba` (526 of 526) is archived,
  section 8.
* Mac (store version `…20261021-r20261024…`, at `a2b25713`, before the merge
  with `main`): 526 of 526 identical, 0 fallbacks
  ([replay-mac-summary.json](replay-mac-summary.json)). Not rerun: the Mac's
  SQLite file is no longer present.

Evidence: [replay-vm-summary.json](replay-vm-summary.json) (settings, store,
checksums, counters and totals; the 731 per-call comparisons are in the
archived full file `rerun-b2e4d6d/replay-vm-b2e4d6d.json`, section 8),
[verify-vm.json](verify-vm.json).

## 4. Benchmark on the Aurora VM (method of 01A-219 section 5)

[`scripts/evaluation/nasa_sqlite_benchmark.py`](../../../../scripts/evaluation/nasa_sqlite_benchmark.py):
offline calls through `server.call_tool`, and through the runner's
`open_mcp_session` over stdio. Each reader and each tool family runs in a
fresh process.

* **Readers:** "current" is the default (in-memory index for NASA POWER, file
  readers for GSA); "SQLite" is `NASA_POWER_SQLITE=on`.
* **Families and calls:** NASA POWER (the five 01A-219 calls); Global Solar
  Atlas (point value, area mean, comparison); discovery (source list, tool
  list).
* **Where:** Aurora VM (8 CPUs), 12 November 2026, 22:34–23:05 UTC, commit
  `91c4931`, clean tree. There is no source or evaluation-code change since
  `91c4931` (`a0658ba` was the last behaviour change; `91c4931` itself edited
  a docstring in `src/mcp/nasa_power_sqlite.py`, and the `main` merge brought
  other teams' changes),
  so the CSV modification-time check of `a0658ba` and the setting check of
  `6bdbba4` are in these numbers. Both SQLite files were rebuilt and verified
  at `91c4931` (the manifests, `verify` reports and build times here are from
  that run). The first run, at `b6f7ff6` (11 November), gave the same
  conclusions; its summaries are archived (section 8).
* **Published store:** the frozen version, read through a scratch store folder
  (`~/sqlite-bench/store`) whose data file is a symbolic link to the published
  CSV. Nothing was written to `/srv/team-aurora/data`.
* **10× store:** the published rows 10 times (9 copies with the place renamed
  `<place> [copy k]`), and the GSA records and roster 10 times the same way
  (each copy 0.001° further east, so every point keeps its own coordinates):
  260 NASA POWER places, 260 GSA places, 270 GSA records.

| Store | Places | NASA POWER rows | GSA records | CSV | SQLite file | Build, once per version |
|---|---:|---:|---:|---:|---:|---:|
| Published (frozen version) | 26 | 1,713,972 | 27 | 268 MiB | 364 MiB | 25 s |
| Scaled to 10× the places | 260 | 17,139,720 | 270 | 2,817 MiB | 3,932 MiB | 250 s |

### Cold start (new process to first answer of the family) and peak memory

| Family | Measure | Current, published | SQLite, published | Current, 10× | SQLite, 10× |
|---|---|---:|---:|---:|---:|
| NASA POWER | Cold start, in process | 11.87 s | **0.71 s** | 115.35 s | **0.71 s** |
| NASA POWER | Peak memory | 132.1 MiB | **98.5 MiB** | 514.8 MiB | **98.6 MiB** |
| Global Solar Atlas | Cold start, in process | 6.58 s | **0.70 s** | 59.20 s | **0.69 s** |
| Global Solar Atlas | Peak memory | 81.0 MiB | 81.5 MiB | 82.7 MiB | 81.9 MiB |
| Discovery | Cold start, in process | 6.48 s | **0.70 s** | 59.08 s | **0.70 s** |
| Discovery | Peak memory | 80.9 MiB | 81.8 MiB | 82.6 MiB | 81.7 MiB |
| All (stdio) | Start and list the tools | 7.25 s | **1.46 s** | failed | **1.47 s** |
| All (stdio) | Start to first NASA POWER answer | 12.71 s | **1.48 s** | failed | **1.48 s** |
| All (stdio) | Start to first GSA answer | 7.27 s | **1.48 s** | failed | **1.49 s** |

* Memory after import, before any call, is 79.3–79.6 MiB in every case.
* **Why GSA and discovery are slow to start with the current readers:** the
  first call of any tool checks the advertised place lists, and the NASA
  POWER place list of a store named with `NASA_POWER_STORE` is read from the
  whole CSV (about 6 s; 59 s at 10×). The GSA files themselves are small. With
  SQLite the place lists come from the `places` table.
* **Over stdio at 10×, the current readers cannot start:** listing the tools
  passes the client's 30 s read timeout (`Request 'tools/list' timed out`).
* **Peak memory:** SQLite stays at about 99 MiB for NASA POWER whatever the
  store size; the current index needs 132 MiB and 515 MiB. GSA and discovery
  need about 81 MiB with either reader.

### Warm call time, in process (median of 20)

| Family | Call | Current, published | SQLite, published | Current, 10× | SQLite, 10× |
|---|---|---:|---:|---:|---:|
| NASA POWER | Daily, 31 days, 1 parameter | 0.018 s | 0.009 s | 0.026 s | 0.009 s |
| NASA POWER | Daily, 7 days, 3 parameters | 0.020 s | 0.008 s | 0.030 s | 0.009 s |
| NASA POWER | Seasonal cycle, 10 years | 0.069 s | 0.073 s | 0.106 s | 0.070 s |
| NASA POWER | Seasonal cycle, 24 years | 0.104 s | 0.114 s | 0.141 s | 0.089 s |
| NASA POWER | Period comparison, 2 × 10 years | 0.108 s | 0.115 s | 0.141 s | 0.096 s |
| Global Solar Atlas | Point value | 0.008 s | 0.005 s | 0.048 s | 0.006 s |
| Global Solar Atlas | Area mean | 0.006 s | 0.004 s | 0.049 s | 0.005 s |
| Global Solar Atlas | Comparison of two places | 0.010 s | 0.006 s | 0.090 s | 0.006 s |
| Discovery | Source and location list | 0.015 s | 0.007 s | 0.123 s | 0.010 s |
| Discovery | Tool list | 0.002 s | 0.001 s | 0.017 s | 0.002 s |

Over stdio (median of 5; the current readers failed at 10×):

| Family | Call | Current, published | SQLite, published | SQLite, 10× |
|---|---|---:|---:|---:|
| NASA POWER | Daily, 31 days, 1 parameter | 0.025 s | 0.011 s | 0.011 s |
| NASA POWER | Seasonal cycle, 24 years | 0.060 s | 0.081 s | 0.083 s |
| NASA POWER | Period comparison, 2 × 10 years | 0.059 s | 0.081 s | 0.085 s |
| Global Solar Atlas | Point value | 0.017 s | 0.016 s | 0.017 s |
| Global Solar Atlas | Comparison of two places | 0.009 s | 0.011 s | 0.011 s |
| Discovery | Source and location list | 0.011 s | 0.013 s | 0.015 s |

* **GSA and discovery calls** are about 1.5 to 2 times as fast from SQLite on
  the published store and 8 to 15 times as fast at 10×: the file readers read and
  validate every record on every call; SQLite looks one record up.
* **NASA POWER daily calls** are faster from SQLite.
* **NASA POWER calls that read 10 to 24 years** are up to about 0.01 s slower
  from SQLite on the published store in process (0.114 s against 0.104 s;
  over stdio up to about 0.02 s, 0.081 s against 0.059 s) and faster at
  10×. Model time per run is about 7 s, so this is not visible in a run.
* Warm times vary by a few hundredths of a second between runs on the shared
  VM.

### Builder cost (once per version, not in the server)

| Store | Build | Build peak memory |
|---|---:|---:|
| Published | 25 s | 138 MiB |
| 10× | 248 s (5 min 35 s including writing the 10× CSV) | 139 MiB |

The build takes about twice as long as in the first stage (13 s, 125 s)
because it now also computes the checksum of every table. Builder memory does
not grow with the store.

Evidence: [benchmark-vm-summary.json](benchmark-vm-summary.json),
[benchmark-vm-x10-summary.json](benchmark-vm-x10-summary.json) (every number
in the tables above; the per-mode detail is in the archived full files),
[manifest-vm.json](manifest-vm.json), [verify-vm.json](verify-vm.json),
[manifest-vm-x10.json](manifest-vm-x10.json),
[verify-vm-x10.json](verify-vm-x10.json),
[scale-gsa-x10-vm.json](scale-gsa-x10-vm.json),
[build-time-vm.txt](build-time-vm.txt),
[build-time-vm-x10.txt](build-time-vm-x10.txt),
[benchmark-mac-summary.json](benchmark-mac-summary.json) (Mac, for
comparison). The full outputs and logs of the 12 November run are archived
under `rerun-91c4931/`, and the replaced 11 November summaries, manifests,
`verify` reports and build times under `superseded-b6f7ff6-benchmarks/`
(section 8). `scale-gsa-x10-vm.json` is from the 11 November run; the
12 November 10× store was scaled with the same script (its GSA counts, 270
records and 260 places, are the same).

## 5. Partner documentation

[`docs/mcp/nasa-power-sqlite-store.md`](../../../mcp/nasa-power-sqlite-store.md):

* section 1: what the file holds;
* section 2: how to build and verify it, and how to build it at publication;
* section 3: how to turn it on, the fallback, new versions without a restart;
* section 4: how to add a place and its data, for NASA POWER (4.1) and for
  Global Solar Atlas (4.2);
* section 5: memory and disk needed, from the measurements above.

Linked from `docs/mcp/01A-213-docker.md` (section 3) and
`docs/updates/01A-206-data-jobs-operations.md` (section 2.3).

## 6. Limits and open points

* **The source files must stay in place.** A table answers only while the
  file it was built from is still there, unchanged. This is what guarantees
  identical results; it means the SQLite file does not replace the files.
* **The builder must run with the server's settings and checkout**, because it
  stores the GSA and roster files that checkout would serve. If they differ,
  the server reads its own files (correct, without the SQLite benefit).
* **The GSA source in every run here is the validated snapshot**
  (`tests/fixtures/mcp/gsa_pvout_records_snapshot.json`): the worktrees have no
  `data/processed/gsa_pvout_records.json`. The processed file and the older
  pilot CSV source are covered by unit tests, not by the VM replay.
* **Adding a NASA POWER place needs a full load into a new store folder**
  (the update job requests only the days after the store's latest validated
  dates). A back-fill option would be a separate task.
* **A store copied without its timestamps is not served from SQLite** until
  the file is rebuilt: the server requires the CSV's size and modification
  time to be those recorded at the build (Astra round 1 found that a same-size
  edit of the CSV was otherwise served stale; fixed in `a0658ba`). This is
  the same test of "unchanged" as the in-memory index on `main` uses. The
  default readers answer meanwhile, and `verify` reports it.
* **Long-range NASA POWER warm calls are up to about 0.05 s slower** on
  today's store (section 4).
* **Disk:** the SQLite file is about 1.4 times the size of the CSV, per
  version kept. **Build time** is 25 s for today's store.
* **The setting's name** (`NASA_POWER_SQLITE`) now covers all tools.
* **The default-path fixture was written on `main` at `1bc98e7`.** If `main`
  later changes a tool's output on purpose, regenerate it there
  (`scripts/evaluation/default_path_outputs.py`).
* **No model run was made with the setting on.** A live run is possible only
  after Campaign 1.

## Exit criteria

Copied from YouTrack card 01A-228. A box is ticked only when the executed evidence
and the independent review (ChatGPT Astra, `astra-review-<round>.md` in this
folder; the round count restarted with the new scope) agree. Round 4 (after
the evidence trim and the switch-on tests, at `bf665ce`): criteria 1 to 5 met,
no bug; it ended "NOT DONE" only because CI had not yet run with the nine new
tests, which is now recorded in section 2. Rounds 1 to 3 are archived.

* [x] SQLite store builder added: one `.sqlite` file per published data version holding every dataset the MCP server reads (NASA POWER store, GSA PVOUT values and records, place list, provenance manifests), with indexes on (place, parameter, date) and a shared places table, built from the existing files, with row counts and a checksum per table recorded (sections 1 and 2; [manifest-vm.json](manifest-vm.json), [verify-vm.json](verify-vm.json); Astra rounds 1 to 3: met)
* [x] All MCP tools (NASA POWER and Global Solar Atlas) read from SQLite (read-only) behind one setting, with the current file readers kept as a fallback; a new data version is picked up without a restart (sections 1 and 2; Astra rounds 1 to 3: met)
* [x] Replay shows identical results: every stored tool call for every tool (01A-219 replay set plus the GSA tool calls) returns the same `isError` and structured content from SQLite as from the current readers (section 3: 731 of 731 on the VM at `b2e4d6d`, 526 of 526 earlier on the VM and on the Mac; Astra rounds 1 to 3: met)
* [x] Benchmark on the Aurora VM, same method as 01A-219 §5: cold start, warm call time and peak memory for each tool family, plus the same numbers on a store scaled to at least 10× the places, reported against the current readers (section 4; Astra rounds 1 to 3: met)
* [x] Partner documentation updated: how to build the SQLite file, how to add a place and its data, and the memory and disk needed (section 5; Astra rounds 1 to 3: met)
* [ ] Unit tests added and passing in CI; pull request reviewed and merged after Campaign 1. Tests done (103 added, local-ci passed on 8f74fdd and 9eff38f). Campaign 1 is complete; waiting on Pranavi's review, then merge.
* [ ] Verifier: @ppotnuru (requested as reviewer on the pull request; not asked to review yet)

## 7. Reproduction

```bash
# any host: tests
python -m pytest tests/unit tests/mcp -q

# on the Aurora VM, in a separate worktree (never in ~/team-aurora)
source ~/venv-full/bin/activate
SRC=/srv/team-aurora/data/nasa_power_sprint3
V=$(python -c "import json;print(json.load(open('$SRC/current.json'))['dataset_version'])")
mkdir -p ~/sqlite-bench/store/versions/$V
ln -s $SRC/versions/$V/nasa_power_daily.csv ~/sqlite-bench/store/versions/$V/
cp $SRC/current.json ~/sqlite-bench/store/
python -m src.mcp.nasa_power_sqlite build  --store ~/sqlite-bench/store
python -m src.mcp.nasa_power_sqlite verify --store ~/sqlite-bench/store

export NASA_POWER_STORE=~/sqlite-bench/store
python -m scripts.evaluation.replay_nasa_sqlite --out replay-vm.json      # full output
python -m scripts.evaluation.nasa_sqlite_benchmark --out benchmark-vm.json

# 10x store: NASA POWER rows, GSA records and roster, and its SQLite file
python -m scripts.evaluation.scale_nasa_store --store ~/sqlite-bench/store \
  --out ~/sqlite-bench/store-x10 --factor 10 --sqlite
NASA_POWER_STORE=~/sqlite-bench/store-x10 \
  python -m scripts.evaluation.nasa_sqlite_benchmark --out benchmark-vm-x10.json
```

For the 10× store, `verify` and the benchmark run with `GSA_RECORDS_PATH` and
`GSA_PLACES_PATH` naming its `gsa` folder (`gsa_pvout_records.json`,
`pilot-places.csv`); without them `verify` compares the scaled GSA tables
with the published GSA files and reports `"ok": false`. The 12 November run
(`91c4931`) built every store from scratch this way
(`~/run-228-bench.sh` on the VM). None of these commands sends a
request to ClimateGPT. The scratch stores were in `~/sqlite-bench` on the VM
(6.6 GB for the 10× store). That folder was no longer there on 11 November
2026, 05:15 UTC, so repeating the VM replay or benchmark starts with the
build commands above.

## 8. Archived evidence

To keep the pull request small, the bulky evidence was moved out of the
repository on 11 November 2026. Nothing was deleted: every file below was
copied, compared byte for byte, and only then removed from the branch. It is
also still in the repository's history, except the files marked below.

* **Where now:** 46 of the 53 moved files are still in the repository's history; the table
  [Where each moved file is in history](#where-each-moved-file-is-in-history) gives the
  commit and path for each (read one with `git show <commit>:<path>`). The others were never committed; the repository keeps only their checksums.
* **What stays in the repository:** this README, the summaries of the replay
  and the benchmarks (each names the SHA-256 of its full file), the manifests
  and `verify` reports with the checksums, the latest Astra review and the
  latest VM test log.
* Paths are under `docs/evaluation/archive/sqlite-nasa-index/`.

| Archived file | SHA-256 |
|---|---|
| `astra-review-1.md` | `5f53b4d0548e7cb1a4f32e1f9461861200ba5bd13db534240d2ecd2c4ce9ca07` |
| `astra-review-2.md` | `3f753d16be5588f7a50d0944261740d36879a30afbf4c4fba80e177c6be6d45c` |
| `astra-review-3.md` | `21c576a6febe64d3167ea88855e8c8d9afc5716579b0a0623b12e2c406ea4c4d` |
| `benchmark-mac.json` | `d8a7fa7b65a8736ae35343e43a467a9095d58d37dc9d3466ee70924743012c61` |
| `benchmark-vm-x10.json` | `f737cce2e632ef751f9607cc1bd95979930fb1e1c3cbdd4b1cccef3c9a7d5030` |
| `benchmark-vm.json` | `8ed122c0b8643af90a5443501cfadc984ad8940d86a42be5e72e54068634eae9` |
| `build-vm-x10.json` | `0940b8af500de3a85524fd7c16a33002f1852ee6d8f9bc440d46e5b5d4c751ac` |
| `build-vm.json` | `6b3992f42d79d1dc37994c702cb032365becc7f93f7342a835efc75a76539dea` |
| `nasa-power-only-stage/astra-review-1.md` | `80f16f782527936bf459bd26a92a4563dff91281f2f31e80550c888d0afe8f67` |
| `nasa-power-only-stage/astra-review-2.md` | `91c0b050f7bef4bda114b86e996f3079ec9bc176d711732ae4fb35b46729439e` |
| `nasa-power-only-stage/astra-review-3.md` | `7b4f6f32ccdb420fb4bb90dc02cff9225e6008e52890531bec5e4d76f937d4d2` |
| `nasa-power-only-stage/benchmark-mac.json` | `f82344d7064f66a5a3b58eb57a596b8d26641818230232b4a3c09c46f2b9a77d` |
| `nasa-power-only-stage/benchmark-vm-6005664.json` | `f5952c563d40fcca57de48a6894ae9cfda34f324dd38b1f822f7469edb767e92` |
| `nasa-power-only-stage/benchmark-vm-x10.json` | `3225b7e66de261fa3a15dcc6c14ffd796c4be7ce136dad6d11b92b4d518f830e` |
| `nasa-power-only-stage/benchmark-vm.json` | `a22e29679ccc77534e23d65c0062fb8cdc54672f87a12882ce409b1836dcde10` |
| `nasa-power-only-stage/build-memory-vm.txt` | `577add8a1d9092a5098fa4ba068fc14fe9015c28a4528f55e9acca88ec0db13e` |
| `nasa-power-only-stage/build-vm.json` | `69aa01cd4d8c3c0978101ece0510ce092099f3daeae8f1533d30c66fd5219f97` |
| `nasa-power-only-stage/manifest-vm-x10.json` | `77eb75e2652b0b80a019328851873b31888da488bcab45f62ed27206f621cbb1` |
| `nasa-power-only-stage/manifest-vm.json` | `69aa01cd4d8c3c0978101ece0510ce092099f3daeae8f1533d30c66fd5219f97` |
| `nasa-power-only-stage/replay-mac.json` | `c87456b350e600caff2577a443af6e8555a6611b55139e63a60d05f62ed3c055` |
| `nasa-power-only-stage/replay-vm-6005664.json` | `7d71e5afea30cd97e3fca5f4d05ecdf0f58636084fb2a69813c4f4775fbb1f6b` |
| `nasa-power-only-stage/replay-vm-e0bdb65.json` | `70ed6a076d1f6ac6f7e19aff1f556939d5ef64f463003d3116877877f6179994` |
| `nasa-power-only-stage/replay-vm.json` | `5a3d05af275df934b6dc848ae2ad4a440ae547b89b65c850b246c8878eb2def1` |
| `nasa-power-only-stage/run-vm-6005664.txt` | `c8f5d2bd2e6c435da845c04212dd7acdd249fed7417040cecbccb521414805d4` |
| `nasa-power-only-stage/run-vm-e0bdb65.txt` | `6ffebc86b95e299153b2fb6a2a3737bebcaab20ede509b38226a04f4947bb2c9` |
| `nasa-power-only-stage/run-vm-x10.txt` | `eee8be80ab874a5df13ce98b55e276348ff25f6536d88e4cc3350a82ed8e4ef2` |
| `nasa-power-only-stage/run-vm.txt` | `6da9a416d01a89d2c3fbb9082268a25ec3c190c6d1d889f5c3863932d7ca17e6` |
| `nasa-power-only-stage/scale-x10-vm.json` | `85c79ba8eb90f724bee2b720b69784ef69dae66e89399c240a43fa64d1d12c8d` |
| `nasa-power-only-stage/verify-vm.json` | `68361a0e57b7d6d6c4ccccedb87fcc3424857dec840e2a4c151a8b6e9fce83e4` |
| `replay-mac.json` | `d1186b833d1b25cab43cb68bcca265895c64f1520c8888b1b103f7c3655d0608` |
| `replay-vm.json` | `3d1c6006be93d20dbfcaf40213055395594b8b0f8bc6f1efbdeb4aec2468c612` |
| `replay-vm-summary-a0658ba.json` (the 526-call summary) | `01a6d4c2376aa0f919545b0df049bac89087a67a9e19eae30a9f25221bc0b088` |
| `rerun-b2e4d6d/replay-vm-b2e4d6d.json` (the 731-call run) | `87e11f88fb3e6efc751328d67686a5e64a852506bdb886d553907cced3f526f1` |
| `run-vm-6bdbba4.txt` | `571497c08a4a4a3d1bf3fe385989cce55e3c65963828737501200560d92e8a84` |
| `run-vm-87c4b28.txt` | `5656c88a264e0fcdc0ba96e3ea01d78be4dbc1b8fd34c47e3ccbc4a59f559304` |
| `run-vm-a0658ba.txt` | `133ddf2e57a16e84d4567d6b42e1cec282ba43f7c0c624316f8eb3eaf43a2ab6` |
| `run-vm-b6f7ff6.txt` | `4e8da6b55a2aec45f6ddaad0db22045abcc9ca786c40c6bf46a4f37a910813e4` |
| `rerun-91c4931/benchmark-vm.json` | `5ee04adebbe0c272ec2379e79adba426081fea6fb6c047ca893cbfdc029a116f` |
| `rerun-91c4931/benchmark-vm-x10.json` | `7af2a70ad93bbcff730f0d8c9121db230e59e7a9850e0bb63dc234108d5e7240` |
| `rerun-91c4931/bench-pub.log` | `ba35ee1b89341be43e18ebdb1fea5e403949b97e39f66576c4f0ca3094f5b7d3` |
| `rerun-91c4931/bench-x10.log` | `263a1667076a11e005f4cac447c85145ef8bbda3fe286111db90d245a4eff1ef` |
| `rerun-91c4931/scale-x10-vm.json` | `13a56cd43b04543084379b24366c7384bc0a2d477667b82120acbcd2fc63a678` |
| `superseded-b6f7ff6-benchmarks/benchmark-vm-summary.json` | `9ce0e6fc15d286c8fd6a285f508f7e15ebf673e514b984bde909eb710ffeb5e6` |
| `superseded-b6f7ff6-benchmarks/benchmark-vm-x10-summary.json` | `9bde05f6dfb7cbff0e7f0b66f2d37b5ccac380b8239f718dde51f30a23310e11` |
| `superseded-b6f7ff6-benchmarks/manifest-vm.json` | `6b3992f42d79d1dc37994c702cb032365becc7f93f7342a835efc75a76539dea` |
| `superseded-b6f7ff6-benchmarks/manifest-vm-x10.json` | `0940b8af500de3a85524fd7c16a33002f1852ee6d8f9bc440d46e5b5d4c751ac` |
| `superseded-b6f7ff6-benchmarks/verify-vm.json` | `4f34242f532ac7438a8bc72a715e83ec67bd2288fdcc9cc12d26f2e8d01cef1d` |
| `superseded-b6f7ff6-benchmarks/verify-vm-x10.json` | `c3bdab3aed29a582131260a90ef81d60ce2bf1c15db22ce8c77d991ac63bc1cd` |
| `superseded-b6f7ff6-benchmarks/build-time-vm.txt` | `ed366e875dbb1990e16d6990367817726bd70e1883a9773c21875b510ef494d6` |
| `superseded-b6f7ff6-benchmarks/build-time-vm-x10.txt` | `ec7013c4cfd2f8c02db3bcd0aeccfe3bfcbc42ab03c3d86cda97c151ac4b4d9b` |
| `run-vm-8f74fdd.txt` | `4a7cedd740d9dbe647c66bfe40f9c88f96aeea3dd36696cb24ba4ee02aa06fcd` |

## Redaction (10 December 2026)

For the final submission the `node` field (the name of the Mac that ran these files) was replaced with `team-mac`. The values the evidence reports are unchanged. SHA-256 before and after:

| File | Before | After |
|---|---|---|
| `benchmark-mac-summary.json` | `99e2e14684c7b3a6d6a49fb130b5f1d2b6f012f8a8c6e5943ca082dbcc06ea89` | `d23f30e8b7fe3171aca4d0252914e0672c07c5cb639c13557c4ee7b9cfec29e4` |
| `replay-mac-summary.json` | `0aa3600af6d75c3ab5a2634da82a9c84be1f026206e1799fc3dea8ab84dc83d3` | `29b4454a2f7acb43eec391ecbe74923a782bff9d174228c220685d279bbc7721` |

## Where each moved file is in history

File is relative to the experiment's original folder `docs/evaluation/draft-sqlite-nasa-index/`. Every commit listed is on `main`; read the file with `git show <commit>:<path>`. "Checksum only" means the file was never committed.

| File | Commit | Path in that commit | SHA-256 |
|---|---|---|---|
| `astra-review-1.md` | `a0658ba030f4e5860a117f9c539bfc45d2d34a9b` | `docs/evaluation/draft-sqlite-nasa-index/astra-review-1.md` | `5f53b4d0548e7cb1a4f32e1f9461861200ba5bd13db534240d2ecd2c4ce9ca07` |
| `astra-review-2.md` | `ccaf2b0aae2f5697dd6c512707277c280383a8eb` | `docs/evaluation/draft-sqlite-nasa-index/astra-review-2.md` | `3f753d16be5588f7a50d0944261740d36879a30afbf4c4fba80e177c6be6d45c` |
| `astra-review-3.md` | `36da1ee6d85eeece5d27ea2e9ac73a2350281505` | `docs/evaluation/draft-sqlite-nasa-index/astra-review-3.md` | `21c576a6febe64d3167ea88855e8c8d9afc5716579b0a0623b12e2c406ea4c4d` |
| `astra-review-4.md` | `8f74fdd6440a5397550d704eddcf508ea562f8b4` | `docs/evaluation/draft-sqlite-nasa-index/astra-review-4.md` | `91f356ab59d179846402f083602ad99d516c391d724dbb5df71852073a44f8dc` |
| `benchmark-mac.json` | `2709edd59999d9cb3f86fcabba03a47b0d284987` | `docs/evaluation/draft-sqlite-nasa-index/benchmark-mac.json` | `d8a7fa7b65a8736ae35343e43a467a9095d58d37dc9d3466ee70924743012c61` |
| `benchmark-vm-x10.json` | `2709edd59999d9cb3f86fcabba03a47b0d284987` | `docs/evaluation/draft-sqlite-nasa-index/benchmark-vm-x10.json` | `f737cce2e632ef751f9607cc1bd95979930fb1e1c3cbdd4b1cccef3c9a7d5030` |
| `benchmark-vm.json` | `2709edd59999d9cb3f86fcabba03a47b0d284987` | `docs/evaluation/draft-sqlite-nasa-index/benchmark-vm.json` | `8ed122c0b8643af90a5443501cfadc984ad8940d86a42be5e72e54068634eae9` |
| `build-vm-x10.json` | `57e3b9952e95bdacc3c915b6b278f99b2eadcf7b` | `docs/evaluation/draft-sqlite-nasa-index/build-vm-x10.json` | `0940b8af500de3a85524fd7c16a33002f1852ee6d8f9bc440d46e5b5d4c751ac` |
| `build-vm.json` | `57e3b9952e95bdacc3c915b6b278f99b2eadcf7b` | `docs/evaluation/draft-sqlite-nasa-index/build-vm.json` | `6b3992f42d79d1dc37994c702cb032365becc7f93f7342a835efc75a76539dea` |
| `nasa-power-only-stage/astra-review-1.md` | `03da21f4b9192634bb7101733fa17bc5c346e03a` | `docs/evaluation/draft-sqlite-nasa-index/astra-review-1.md` | `80f16f782527936bf459bd26a92a4563dff91281f2f31e80550c888d0afe8f67` |
| `nasa-power-only-stage/astra-review-2.md` | `e0bdb65d50923427b44a6b0f45828b4512f9bb9d` | `docs/evaluation/draft-sqlite-nasa-index/astra-review-2.md` | `91c0b050f7bef4bda114b86e996f3079ec9bc176d711732ae4fb35b46729439e` |
| `nasa-power-only-stage/astra-review-3.md` | `8b4fac9be5ea2959a4cef97f35b302b4bfc0aff1` | `docs/evaluation/draft-sqlite-nasa-index/astra-review-3.md` | `7b4f6f32ccdb420fb4bb90dc02cff9225e6008e52890531bec5e4d76f937d4d2` |
| `nasa-power-only-stage/benchmark-mac.json` | `9d8b8c26903780c23dd56c0abaa4d6298191fa62` | `docs/evaluation/draft-sqlite-nasa-index/benchmark-mac.json` | `f82344d7064f66a5a3b58eb57a596b8d26641818230232b4a3c09c46f2b9a77d` |
| `nasa-power-only-stage/benchmark-vm-6005664.json` | `03da21f4b9192634bb7101733fa17bc5c346e03a` | `docs/evaluation/draft-sqlite-nasa-index/benchmark-vm-6005664.json` | `f5952c563d40fcca57de48a6894ae9cfda34f324dd38b1f822f7469edb767e92` |
| `nasa-power-only-stage/benchmark-vm-x10.json` | `9d8b8c26903780c23dd56c0abaa4d6298191fa62` | `docs/evaluation/draft-sqlite-nasa-index/benchmark-vm-x10.json` | `3225b7e66de261fa3a15dcc6c14ffd796c4be7ce136dad6d11b92b4d518f830e` |
| `nasa-power-only-stage/benchmark-vm.json` | `9d8b8c26903780c23dd56c0abaa4d6298191fa62` | `docs/evaluation/draft-sqlite-nasa-index/benchmark-vm.json` | `a22e29679ccc77534e23d65c0062fb8cdc54672f87a12882ce409b1836dcde10` |
| `nasa-power-only-stage/build-memory-vm.txt` | `9d8b8c26903780c23dd56c0abaa4d6298191fa62` | `docs/evaluation/draft-sqlite-nasa-index/build-memory-vm.txt` | `577add8a1d9092a5098fa4ba068fc14fe9015c28a4528f55e9acca88ec0db13e` |
| `nasa-power-only-stage/build-vm.json` | `9d8b8c26903780c23dd56c0abaa4d6298191fa62` | `docs/evaluation/draft-sqlite-nasa-index/build-vm.json` | `69aa01cd4d8c3c0978101ece0510ce092099f3daeae8f1533d30c66fd5219f97` |
| `nasa-power-only-stage/manifest-vm-x10.json` | `9d8b8c26903780c23dd56c0abaa4d6298191fa62` | `docs/evaluation/draft-sqlite-nasa-index/manifest-vm-x10.json` | `77eb75e2652b0b80a019328851873b31888da488bcab45f62ed27206f621cbb1` |
| `nasa-power-only-stage/manifest-vm.json` | `9d8b8c26903780c23dd56c0abaa4d6298191fa62` | `docs/evaluation/draft-sqlite-nasa-index/build-vm.json` | `69aa01cd4d8c3c0978101ece0510ce092099f3daeae8f1533d30c66fd5219f97` |
| `nasa-power-only-stage/replay-mac.json` | `9d8b8c26903780c23dd56c0abaa4d6298191fa62` | `docs/evaluation/draft-sqlite-nasa-index/replay-mac.json` | `c87456b350e600caff2577a443af6e8555a6611b55139e63a60d05f62ed3c055` |
| `nasa-power-only-stage/replay-vm-6005664.json` | `03da21f4b9192634bb7101733fa17bc5c346e03a` | `docs/evaluation/draft-sqlite-nasa-index/replay-vm-6005664.json` | `7d71e5afea30cd97e3fca5f4d05ecdf0f58636084fb2a69813c4f4775fbb1f6b` |
| `nasa-power-only-stage/replay-vm-e0bdb65.json` | `c52181755367de0f197d7d097bbfe342392e8be9` | `docs/evaluation/draft-sqlite-nasa-index/replay-vm-e0bdb65.json` | `70ed6a076d1f6ac6f7e19aff1f556939d5ef64f463003d3116877877f6179994` |
| `nasa-power-only-stage/replay-vm.json` | `9d8b8c26903780c23dd56c0abaa4d6298191fa62` | `docs/evaluation/draft-sqlite-nasa-index/replay-vm.json` | `5a3d05af275df934b6dc848ae2ad4a440ae547b89b65c850b246c8878eb2def1` |
| `nasa-power-only-stage/run-vm-6005664.txt` | `03da21f4b9192634bb7101733fa17bc5c346e03a` | `docs/evaluation/draft-sqlite-nasa-index/run-vm-6005664.txt` | `c8f5d2bd2e6c435da845c04212dd7acdd249fed7417040cecbccb521414805d4` |
| `nasa-power-only-stage/run-vm-e0bdb65.txt` | `c52181755367de0f197d7d097bbfe342392e8be9` | `docs/evaluation/draft-sqlite-nasa-index/run-vm-e0bdb65.txt` | `6ffebc86b95e299153b2fb6a2a3737bebcaab20ede509b38226a04f4947bb2c9` |
| `nasa-power-only-stage/run-vm-x10.txt` | `03da21f4b9192634bb7101733fa17bc5c346e03a` | `docs/evaluation/draft-sqlite-nasa-index/run-vm-x10.txt` | `eee8be80ab874a5df13ce98b55e276348ff25f6536d88e4cc3350a82ed8e4ef2` |
| `nasa-power-only-stage/run-vm.txt` | `03da21f4b9192634bb7101733fa17bc5c346e03a` | `docs/evaluation/draft-sqlite-nasa-index/run-vm.txt` | `6da9a416d01a89d2c3fbb9082268a25ec3c190c6d1d889f5c3863932d7ca17e6` |
| `nasa-power-only-stage/scale-x10-vm.json` | `9d8b8c26903780c23dd56c0abaa4d6298191fa62` | `docs/evaluation/draft-sqlite-nasa-index/scale-x10-vm.json` | `85c79ba8eb90f724bee2b720b69784ef69dae66e89399c240a43fa64d1d12c8d` |
| `nasa-power-only-stage/verify-vm.json` | `9d8b8c26903780c23dd56c0abaa4d6298191fa62` | `docs/evaluation/draft-sqlite-nasa-index/verify-vm.json` | `68361a0e57b7d6d6c4ccccedb87fcc3424857dec840e2a4c151a8b6e9fce83e4` |
| `replay-mac.json` | `57e3b9952e95bdacc3c915b6b278f99b2eadcf7b` | `docs/evaluation/draft-sqlite-nasa-index/replay-mac.json` | `d1186b833d1b25cab43cb68bcca265895c64f1520c8888b1b103f7c3655d0608` |
| `replay-vm-summary-a0658ba.json` | `87c4b284720faea31046534bcab1639f152b8d44` | `docs/evaluation/draft-sqlite-nasa-index/replay-vm-summary.json` | `01a6d4c2376aa0f919545b0df049bac89087a67a9e19eae30a9f25221bc0b088` |
| `replay-vm.json` | `57e3b9952e95bdacc3c915b6b278f99b2eadcf7b` | `docs/evaluation/draft-sqlite-nasa-index/replay-vm.json` | `3d1c6006be93d20dbfcaf40213055395594b8b0f8bc6f1efbdeb4aec2468c612` |
| `rerun-91c4931/bench-pub.log` | checksum only | | `ba35ee1b89341be43e18ebdb1fea5e403949b97e39f66576c4f0ca3094f5b7d3` |
| `rerun-91c4931/bench-x10.log` | checksum only | | `263a1667076a11e005f4cac447c85145ef8bbda3fe286111db90d245a4eff1ef` |
| `rerun-91c4931/benchmark-vm-x10.json` | checksum only | | `7af2a70ad93bbcff730f0d8c9121db230e59e7a9850e0bb63dc234108d5e7240` |
| `rerun-91c4931/benchmark-vm.json` | checksum only | | `5ee04adebbe0c272ec2379e79adba426081fea6fb6c047ca893cbfdc029a116f` |
| `rerun-91c4931/scale-x10-vm.json` | checksum only | | `13a56cd43b04543084379b24366c7384bc0a2d477667b82120acbcd2fc63a678` |
| `rerun-b2e4d6d/replay-vm-b2e4d6d.json` | checksum only | | `87e11f88fb3e6efc751328d67686a5e64a852506bdb886d553907cced3f526f1` |
| `run-vm-6bdbba4.txt` | `d136df45980ece9b915a0b0e18e72479ecfb1e14` | `docs/evaluation/draft-sqlite-nasa-index/run-vm-6bdbba4.txt` | `571497c08a4a4a3d1bf3fe385989cce55e3c65963828737501200560d92e8a84` |
| `run-vm-87c4b28.txt` | `bf665ce2e4c891937587e52110e7dff6f59591ec` | `docs/evaluation/draft-sqlite-nasa-index/run-vm-87c4b28.txt` | `5656c88a264e0fcdc0ba96e3ea01d78be4dbc1b8fd34c47e3ccbc4a59f559304` |
| `run-vm-8f74fdd.txt` | `96a6b1fd709f183b6a964f1200ad291e58f2ac8a` | `docs/evaluation/draft-sqlite-nasa-index/run-vm-8f74fdd.txt` | `4a7cedd740d9dbe647c66bfe40f9c88f96aeea3dd36696cb24ba4ee02aa06fcd` |
| `run-vm-a0658ba.txt` | `57e3b9952e95bdacc3c915b6b278f99b2eadcf7b` | `docs/evaluation/draft-sqlite-nasa-index/run-vm-a0658ba.txt` | `133ddf2e57a16e84d4567d6b42e1cec282ba43f7c0c624316f8eb3eaf43a2ab6` |
| `run-vm-b6f7ff6.txt` | `2709edd59999d9cb3f86fcabba03a47b0d284987` | `docs/evaluation/draft-sqlite-nasa-index/run-vm-b6f7ff6.txt` | `4e8da6b55a2aec45f6ddaad0db22045abcc9ca786c40c6bf46a4f37a910813e4` |
| `superseded-b6f7ff6-benchmarks/SHA256SUMS` | checksum only | | `eaafb3f46c634a7cdbb79faebca71ef302c2ed5cf10d7e70f6b4af1baf63f611` |
| `superseded-b6f7ff6-benchmarks/benchmark-vm-summary.json` | `87c4b284720faea31046534bcab1639f152b8d44` | `docs/evaluation/draft-sqlite-nasa-index/benchmark-vm-summary.json` | `9ce0e6fc15d286c8fd6a285f508f7e15ebf673e514b984bde909eb710ffeb5e6` |
| `superseded-b6f7ff6-benchmarks/benchmark-vm-x10-summary.json` | `87c4b284720faea31046534bcab1639f152b8d44` | `docs/evaluation/draft-sqlite-nasa-index/benchmark-vm-x10-summary.json` | `9bde05f6dfb7cbff0e7f0b66f2d37b5ccac380b8239f718dde51f30a23310e11` |
| `superseded-b6f7ff6-benchmarks/build-time-vm-x10.txt` | `57e3b9952e95bdacc3c915b6b278f99b2eadcf7b` | `docs/evaluation/draft-sqlite-nasa-index/build-time-vm-x10.txt` | `ec7013c4cfd2f8c02db3bcd0aeccfe3bfcbc42ab03c3d86cda97c151ac4b4d9b` |
| `superseded-b6f7ff6-benchmarks/build-time-vm.txt` | `57e3b9952e95bdacc3c915b6b278f99b2eadcf7b` | `docs/evaluation/draft-sqlite-nasa-index/build-time-vm.txt` | `ed366e875dbb1990e16d6990367817726bd70e1883a9773c21875b510ef494d6` |
| `superseded-b6f7ff6-benchmarks/manifest-vm-x10.json` | `57e3b9952e95bdacc3c915b6b278f99b2eadcf7b` | `docs/evaluation/draft-sqlite-nasa-index/build-vm-x10.json` | `0940b8af500de3a85524fd7c16a33002f1852ee6d8f9bc440d46e5b5d4c751ac` |
| `superseded-b6f7ff6-benchmarks/manifest-vm.json` | `57e3b9952e95bdacc3c915b6b278f99b2eadcf7b` | `docs/evaluation/draft-sqlite-nasa-index/build-vm.json` | `6b3992f42d79d1dc37994c702cb032365becc7f93f7342a835efc75a76539dea` |
| `superseded-b6f7ff6-benchmarks/verify-vm-x10.json` | `57e3b9952e95bdacc3c915b6b278f99b2eadcf7b` | `docs/evaluation/draft-sqlite-nasa-index/verify-vm-x10.json` | `c3bdab3aed29a582131260a90ef81d60ce2bf1c15db22ce8c77d991ac63bc1cd` |
| `superseded-b6f7ff6-benchmarks/verify-vm.json` | `57e3b9952e95bdacc3c915b6b278f99b2eadcf7b` | `docs/evaluation/draft-sqlite-nasa-index/verify-vm.json` | `4f34242f532ac7438a8bc72a715e83ec67bd2288fdcc9cc12d26f2e8d01cef1d` |
