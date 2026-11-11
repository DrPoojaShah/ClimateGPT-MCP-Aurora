# Draft card: Move the NASA POWER Store Index to SQLite So the MCP Server Scales

Draft card (not yet on YouTrack, so it has no 01A id). Pull request:
[#137](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/137)
(draft) · Owner: John Matthew Kope (`jkope`) · Verifier: Pranavi Potnuru
(`ppotnuru`) · Related: 01A-219, 01A-205, 01A-202.

**Do not merge until Campaign 1 (01A-171) is complete.**

* The new reader is **off by default**. With no setting, the server behaves
  exactly as on `main` (in-memory index, 01A-219), so the frozen Campaign 1
  defaults are unchanged.
* All evidence here is offline. **No ClimateGPT or other model request was
  sent.**
* Partner guide: [`docs/mcp/nasa-power-sqlite-store.md`](../../mcp/nasa-power-sqlite-store.md).

## 1. Change

### SQLite store builder (`src/mcp/nasa_power_sqlite.py`)

* **One file per published version:**
  `versions/<version>/nasa_power_daily.sqlite`, beside the published CSV.
* **Built from the existing CSV**, with the Python standard-library `sqlite3`
  module. No new dependency.
* **Contents:**
  * table `nasa_power_daily`: every CSV column as text, plus `row_number`
    (the row's position in the CSV);
  * index `nasa_power_daily_place_parameter_date` on `(place, parameter, date)`;
  * table `places`: the place list;
  * table `store_meta`: dataset version, **row count**, **SHA-256 and size of
    the CSV**, column list, build time.
* **Manifest** `nasa_power_daily.sqlite.json` beside the file: the same facts
  plus the **SHA-256 and size of the SQLite file**.
* **Checks before the file appears:**
  * the CSV's row count and SHA-256 equal those in `current.json`;
  * the table's row count equals the CSV's;
  * SQLite's integrity check passes;
  * the CSV did not change during the build.
* **Atomic:** the file and its manifest are written under temporary names,
  then renamed as a pair. A failed build leaves nothing behind; a failed
  forced rebuild leaves the previous file and manifest in place.
* **Layouts it refuses** (the in-memory index then answers): a duplicate,
  missing or extra column, a row of the wrong length, column names SQLite
  cannot keep apart.
* **Commands:**
  * `python -m src.mcp.nasa_power_sqlite build --store <store>`;
  * `python -m src.mcp.nasa_power_sqlite verify --store <store>` compares
    every row with the CSV and both checksums.
* **At publication (optional):** `nasa_power_update --build-sqlite`, or
  `"build_sqlite": true` in the configuration file, builds the file in the
  staging folder, so a version appears with its SQLite file or not at all.
  Off by default.

### Reader (`src/mcp/nasa_power_data.py`)

* **Setting:** `NASA_POWER_SQLITE=on` (also `1`, `true`, `yes`). Unset or any
  other value means off.
* **Read-only:** the file is opened with `mode=ro&immutable=1`. The server
  cannot write to it and takes no lock.
* **Same rows:** `store_rows()` returns the same string dictionaries in the
  same file order as the in-memory index and the old scan. The conversion,
  checks, validation and error messages after it are unchanged.
* **Place list:** with SQLite on, the place list of a store set with
  `NASA_POWER_STORE` is read from the `places` table, not from the CSV.
* **Fallback to the in-memory index**, with one logged warning, when the file:
  * is missing for the current version;
  * was built for another version or a CSV of another size;
  * cannot be opened, has another layout or lacks the index;
  * fails during a query.
* **New version, no restart:** every call reads `current.json` and looks for
  the SQLite file beside the data file it names. A new version is opened on
  the next call and the previous file is closed, also when the new version
  has no usable SQLite file.
* **`NASA_POWER_INDEX=off`** still restores the old CSV scan and takes
  precedence.

### Other files

* `scripts/integration/climategpt_mcp_nl.py`: passes `NASA_POWER_SQLITE` to
  the server and records it in `mcp_server_settings`. No default changes.
* `docker-compose.mcp.yml`: passes `NASA_POWER_SQLITE` to the server (empty,
  so off, unless exported).
* `scripts/evaluation/replay_nasa_sqlite.py`: the replay (section 3).
* `scripts/evaluation/nasa_sqlite_benchmark.py`,
  `scripts/evaluation/scale_nasa_store.py`: the benchmark (section 4).

## 2. Tests

`tests/unit/test_nasa_power_sqlite.py` (56 tests) and four tests added to
`tests/unit/test_nasa_power_update.py`:

* **Builder:**
  * one file in the version folder; row count, CSV checksum and SQLite
    checksum recorded in the manifest and in `store_meta`;
  * the index is on `(place, parameter, date)`, and the tool query uses it
    (`EXPLAIN QUERY PLAN`, no table scan);
  * wrong pointer row count or checksum stops the build and leaves no file;
  * an existing file is not replaced without `--force`;
  * a manifest that cannot be written or renamed leaves the folder as it
    was: the previous pair after a forced rebuild, nothing after a first
    build;
  * seven layouts are refused;
  * `verify` detects a changed CSV;
  * the command line builds and verifies.
* **Same rows, same answers:**
  * 47 filters return exactly the rows of the index and of the old scan;
  * awkward text (quotes, commas, newlines, non-ASCII, empty and odd values,
    unsorted rows, case differences) is kept exactly;
  * daily, seasonal and period results, and errors, are identical from SQLite
    and from the index, also with missing and provisional days;
  * the place list is identical and is not read from the CSV.
* **Setting and fallback:**
  * off by default: the SQLite file is never opened;
  * on: the in-memory index is never built;
  * `NASA_POWER_INDEX=off` still wins;
  * missing file, other version, other CSV, not a database, truncated file,
    missing index, other layout, and a query error all fall back with
    identical answers;
  * the warning is logged once.
* **Read-only:** writes through the server's connection fail; the file's
  checksum is unchanged after use; no journal or lock file appears; a file in
  a read-only folder is served.
* **New version without a restart:**
  * a new version with a new place is served on the next call and the old
    file is closed;
  * a new version without a SQLite file uses the index until one is built;
  * a rebuilt file is reopened.
* **Through the server:** `call_tool` gives identical `isError`, structured
  content and text for five calls.
* **Publication:** not built unless asked; built and verified with
  `build_sqlite`; a failed build publishes nothing; the configuration key.
* **Benchmark material:** the scaled store has 10 times the places and the
  original rows unchanged; the scaler refuses to write into an existing
  folder.

| Where | Command | Result |
|---|---|---|
| Mac (Python 3.11.15, SQLite 3.50.4) | `pytest tests/unit tests/mcp` | 1274 passed at `e0bdb65` |
| Mac | `flake8 src tests scripts/mcp_validation --select=E9,F63,F7,F82` | 0 problems |
| Mac | `black --check src tests scripts/mcp_validation` | unchanged |
| Aurora VM (`~/venv-full`, Python 3.14.4, SQLite 3.46.1, worktree `~/draft-sqlite-nasa-index-wt`) | `pytest tests/unit tests/mcp` | 1274 passed at `e0bdb65` ([run-vm-e0bdb65.txt](run-vm-e0bdb65.txt)) and at `6005664`; 1273 at `fe6fbbe`, before the test added after review round 1 |
| Aurora VM | flake8 and black as above | 0 problems; unchanged |
| CI (`team-aurora/local-ci`) | flake8, black, `tests/unit`, `tests/mcp` | success on `e0bdb65` (11 November 2026, 00:06 UTC) and on `6005664`: flake8, black, pytest passed |

`main` at `1bc98e7` has 1214 tests; this branch adds 60.

CI failed on `fe6fbbe` and `e7f6282` with `No space left on device`: the new
tests filled CI's small temporary disk. Each test now removes its stores at
once (`44be5ec`).

## 3. Replay: every stored NASA POWER call, index against SQLite

[`scripts/evaluation/replay_nasa_sqlite.py`](../../../scripts/evaluation/replay_nasa_sqlite.py)
uses the 01A-219 replay set (the same evidence files and the same collection
code as `replay_nasa_tool_calls.py`): **453 stored calls, 170 distinct**
(127 daily, 35 seasonal cycle, 8 period comparison).

How it runs:

1. Pass 1 replays every distinct call through `server.call_tool` with the
   in-memory index (SQLite off).
2. The in-memory index is dropped.
3. Pass 2 replays every call with `NASA_POWER_SQLITE=on`.
4. For each call it compares `isError`, the full structured content (canonical
   JSON) and the text content.

It fails if any call differs, if the SQLite file is missing or does not match
the CSV row by row, if any call in pass 2 fell back, or if the in-memory index
was built during pass 2.

| Host and store version | Commit | Identical, index vs SQLite | Errors or statuses among them | Pass 2 answered by SQLite only |
|---|---|---|---:|---|
| Aurora VM, `…20261027-r20261030…` (the frozen version) | `fe6fbbe` | **170 of 170** | 54 | yes: 628 SQLite reads, 0 fallbacks, 0 index builds |
| Mac, `…20261021-r20261024…` | `fe6fbbe` | **170 of 170** | 56 | yes: 0 fallbacks, 0 index builds |

* Both runs used a clean tree.
* The SQLite file was first compared with its CSV: 1,713,972 of 1,713,972
  rows identical on the VM ([verify-vm.json](verify-vm.json)).
* The comparison with the results stored in the old evidence (14 of 38
  byte-identical on the VM) is reported but is not the criterion. Those
  differences are the same with the index and with SQLite; the likely cause
  is output changes merged after 01A-219 (01A-216), which was not checked.

* **Confirmation at the final code:** the VM replay was run again after the
  fixes of review round 1 (`6005664`) and of round 2 (`e0bdb65`). Both
  times: 170 of 170 identical, 628 SQLite reads, 0 fallbacks, 0 index builds
  ([replay-vm-6005664.json](replay-vm-6005664.json),
  [replay-vm-e0bdb65.json](replay-vm-e0bdb65.json)).

Evidence: [replay-vm.json](replay-vm.json), [replay-mac.json](replay-mac.json).

## 4. Benchmark on the Aurora VM (method of 01A-219 section 5)

[`scripts/evaluation/nasa_sqlite_benchmark.py`](../../../scripts/evaluation/nasa_sqlite_benchmark.py)
uses the same five calls as the 01A-219 benchmark, through `server.call_tool`
in process and through the runner's `open_mcp_session` over stdio. Each reader
runs in a fresh process.

* **Where:** Aurora VM (8 CPUs). The published store is
  `/srv/team-aurora/data/nasa_power_sprint3`, version
  `nasa-power-daily-20261027-r20261030T061501236256Z` (the frozen version).
* **How the store was read:** through a scratch store folder
  (`~/sqlite-bench/store`) whose data file is a symbolic link to the published
  CSV, so that the SQLite file is written outside the team store. Nothing was
  written to `/srv/team-aurora/data`.
* **10× store:** [`scripts/evaluation/scale_nasa_store.py`](../../../scripts/evaluation/scale_nasa_store.py)
  writes the published rows 10 times: once unchanged and 9 times with the
  place renamed `<place> [copy k]`. That gives 260 places, each with the full
  years, parameters and values ([scale-x10-vm.json](scale-x10-vm.json)).
* **When:** 10 November 2026, 22:58–23:15 UTC. Published store at `fe6fbbe`,
  10× store at `e7f6282` (which only lets the benchmark record a mode that
  fails). Clean tree both times.
* **Load:** load average 2.3–3.0; other team jobs were running.

| Store | Places | Rows | CSV | SQLite file | SQLite build, once per version |
|---|---:|---:|---:|---:|---:|
| Published (frozen version) | 26 | 1,713,972 | 268 MiB | 364 MiB | 13 s |
| Scaled to 10× the places | 260 | 17,139,720 | 2,817 MiB | 3,932 MiB | 125 s |

### The three numbers

| Measure | Index, published | SQLite, published | Index, 10× | SQLite, 10× |
|---|---:|---:|---:|---:|
| **Cold start**, in process (import + first call) | 12.05 s | **0.71 s** | 114.11 s | **0.71 s** |
| **Cold start**, over stdio (start + list tools + first call) | 12.75 s | **1.49 s** | failed: `tools/list` timed out | **1.58 s** |
| Cold load alone (index build / SQLite open, median of 3) | 5.57 s | 0.3 ms | 55.91 s | 0.3 ms |
| **Warm call**, daily 31 days (median of 20) | 0.018 s | 0.010 s | 0.018 s | 0.010 s |
| **Warm call**, seasonal cycle 24 years (median of 20) | 0.065 s | 0.130 s | 0.087 s | 0.111 s |
| **Peak memory** after all calls (VmHWM) | 131.8 MiB | **98.5 MiB** | 514.5 MiB | **98.7 MiB** |
| Peak memory after the first call | 131.8 MiB | 81.4 MiB | 514.5 MiB | 81.6 MiB |
| Memory after import, before any call | 79.3 MiB | 79.3 MiB | 79.3 MiB | 79.5 MiB |

* **Cold start.**
  * SQLite: 0.7 s in process and 1.5 s over stdio, the same on both stores.
    Nearly all of it is importing the server.
  * Index, published store: 12 s in process. The place list and the index
    each read the whole CSV once. This matches 01A-219 (11.25 s first call).
  * Index, 10× store: 114 s in process. Over stdio the server could not be
    used: listing the tools reads the place list from the CSV and passed the
    client's 30 s read timeout
    (`Request 'tools/list' timed out`, in [benchmark-vm-x10.json](benchmark-vm-x10.json)).
* **Peak memory.**
  * SQLite: 98.5 MiB and 98.7 MiB. It does not grow with the store. Opening
    the file adds about 2 MiB (81.4 MiB after the first call); the rest is the
    tool's own work on a 24-year request, which the index pays too.
  * Index: 131.8 MiB on the published store (01A-219 measured 130.5 MiB) and
    514.5 MiB on the 10× store, in every server process.
* **Warm calls.** All are between 0.01 s and 0.13 s with either reader.

### Warm call time, every benchmark call

In process (median of 20):

| Call | Index, published | SQLite, published | Index, 10× | SQLite, 10× |
|---|---:|---:|---:|---:|
| Daily, 31 days, 1 parameter | 0.018 s | 0.010 s | 0.018 s | 0.010 s |
| Daily, 7 days, 3 parameters | 0.013 s | 0.009 s | 0.022 s | 0.010 s |
| Seasonal cycle, 10 years | 0.050 s | 0.088 s | 0.061 s | 0.060 s |
| Seasonal cycle, 24 years | 0.065 s | 0.130 s | 0.087 s | 0.111 s |
| Period comparison, 2 × 10 years | 0.104 s | 0.088 s | 0.108 s | 0.098 s |

Over stdio (median of 5):

| Call | Index, published | SQLite, published | Index, 10× | SQLite, 10× |
|---|---:|---:|---:|---:|
| Daily, 31 days, 1 parameter | 0.024 s | 0.012 s | failed | 0.013 s |
| Daily, 7 days, 3 parameters | 0.025 s | 0.011 s | failed | 0.012 s |
| Seasonal cycle, 10 years | 0.056 s | 0.051 s | failed | 0.060 s |
| Seasonal cycle, 24 years | 0.057 s | 0.086 s | failed | 0.090 s |
| Period comparison, 2 × 10 years | 0.060 s | 0.086 s | failed | 0.090 s |

* Daily calls are faster from SQLite (about 0.010 s against 0.018 s).
* Calls that read 10 to 24 years of one place are up to about 0.07 s slower
  from SQLite (0.130 s against 0.065 s at worst). SQLite decodes 18 text
  columns for each of up to 8,766 rows; the index keeps them as shared
  strings. Model time per run is about 7 s, so this is not visible in a run.
* Warm times vary by about 0.03 s between runs under the VM load at the time
  (compare the two index columns for the same call).

### Builder cost (once per version, not in the server)

Measured with `/usr/bin/time` on the VM ([build-memory-vm.txt](build-memory-vm.txt)):

| Store | Build | Build peak memory | Verify | Verify peak memory |
|---|---:|---:|---:|---:|
| Published | 15 s | 138 MiB | 10 s | 27 MiB |
| 10× | 237 s | 139 MiB | 93 s | 26 MiB |

The 10× build took 125 s in the first run and 237 s here, while the benchmark
load was higher. Builder memory does not grow with the store.

**Confirmation after review round 1** (`6005664`, published store,
[benchmark-vm-6005664.json](benchmark-vm-6005664.json)): cold start 12.08 s
(index) against 0.73 s (SQLite) in process and 12.75 s against 1.51 s over
stdio; peak memory 131.8 MiB against 98.4 MiB. The benchmarks were not
repeated after that: the fixes of both review rounds change only how a file
is published, when an old file is closed, and the scaler's folder check.

Evidence: [benchmark-vm.json](benchmark-vm.json),
[benchmark-vm-x10.json](benchmark-vm-x10.json),
[benchmark-mac.json](benchmark-mac.json) (Mac, for comparison),
[build-vm.json](build-vm.json), [manifest-vm.json](manifest-vm.json),
[manifest-vm-x10.json](manifest-vm-x10.json), [run-vm.txt](run-vm.txt),
[run-vm-x10.txt](run-vm-x10.txt).

## 5. Partner documentation

[`docs/mcp/nasa-power-sqlite-store.md`](../../mcp/nasa-power-sqlite-store.md):

* section 2: how to build and verify the SQLite file, and how to build it at
  publication;
* section 3: how to turn it on, the fallback, new versions without a restart;
* section 4: how to add a place;
* section 5: memory and disk needed, from the measurements above.

Linked from `docs/mcp/01A-213-docker.md` (section 3) and
`docs/updates/01A-206-data-jobs-operations.md` (section 2.3).

## 6. Limits and open points

* **Adding a place needs a full load into a new store folder.** The update
  job requests only the days after the store's latest validated dates, so a
  place added to an existing store would get only the newest days. This was
  checked with the job's test double and is documented in the partner guide.
  A back-fill option for the update job would be a separate task.
* **A published CSV changed in place with the same size is not detected** by
  the server's quick check (recorded version and CSV size). Published files
  are never edited in place, and `verify` detects it. The in-memory index
  also checks the modification time; the SQLite check does not, so that a
  store copied to another machine without its timestamps is still served.
* **Long-range warm calls are up to about 0.07 s slower** (section 4).
* **Disk:** the SQLite file is about 1.4 times the size of the CSV, per
  version kept.
* **Scores are not affected by design** (identical tool results), but no
  model run was made with the setting on. A live run is possible only after
  Campaign 1.

## Exit criteria

Copied from the draft card. A box is ticked only when the executed evidence
and the independent review (ChatGPT Astra, `astra-review-<round>.md` in this
folder) agree.

* [x] SQLite store builder added: one `.sqlite` file per published store version, with an index on (place, parameter, date), built from the existing CSV, with row counts and a checksum recorded (sections 1 and 2; [manifest-vm.json](manifest-vm.json); Astra rounds 1 and 2: met)
* [x] NASA POWER tools read from SQLite (read-only) behind a setting, with the current in-memory index kept as a fallback; a new store version is picked up without a restart (sections 1 and 2; Astra rounds 1 and 2: met)
* [x] Replay shows identical results: every stored NASA POWER call (01A-219 replay set) returns the same `isError` and structured content from SQLite as from the current index (section 3: 170 of 170 on the VM and on the Mac; Astra rounds 1 and 2: met)
* [x] Benchmark on the Aurora VM, same method as 01A-219 §5: cold start, warm call time, peak memory, and the same three numbers on a store scaled to at least 10× the places, reported against the in-memory index (section 4; Astra rounds 1 and 2: met)
* [x] Partner documentation updated: how to build the SQLite file, how to add a place, and the memory and disk needed (section 5; Astra rounds 1 and 2: met)
* [ ] Unit tests added and passing in CI; pull request reviewed and merged after Campaign 1. **First half done:** 60 tests added, `team-aurora/local-ci` passed on `e0bdb65` (section 2). **Blocked:** review and merge must wait until Campaign 1 (01A-171) is complete, so the box stays open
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
python -m scripts.evaluation.replay_nasa_sqlite --out replay-vm.json
python -m scripts.evaluation.nasa_sqlite_benchmark --out benchmark-vm.json

python -m scripts.evaluation.scale_nasa_store --store ~/sqlite-bench/store \
  --out ~/sqlite-bench/store-x10 --factor 10 --sqlite
NASA_POWER_STORE=~/sqlite-bench/store-x10 \
  python -m scripts.evaluation.nasa_sqlite_benchmark --out benchmark-vm-x10.json
```

None of these commands sends a request to ClimateGPT. The scratch stores are in
`~/sqlite-bench` on the VM (6.6 GB for the 10× store) and can be deleted.
