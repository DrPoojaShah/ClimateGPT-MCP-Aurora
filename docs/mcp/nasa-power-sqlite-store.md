# All MCP server data in one SQLite file: build it, add a place, memory and disk

Partner guide for the optional SQLite store of the MCP server. YouTrack card
[01A-228](https://daencapstone.myjetbrains.com/youtrack/issue/01A-228):
"Move All MCP Server Data into One Indexed SQLite Store So the Server Scales"
(related: 01A-219, 01A-205, 01A-202, 01A-77). Evidence and measurements:
[`docs/evaluation/archive/sqlite-nasa-index/`](../evaluation/archive/sqlite-nasa-index/README.md).

**Status: optional and off by default.** Without the setting below the server
behaves exactly as before (in-memory index for NASA POWER, 01A-219; file
readers for Global Solar Atlas data).

## 1. What it is

By default the server reads flat files:

| Data | File | How it is read by default |
|---|---|---|
| NASA POWER daily values | `versions/<version>/nasa_power_daily.csv`, named by `current.json` in the store folder | each server process reads the whole CSV once and keeps an index of it in memory |
| Global Solar Atlas (GSA) PVOUT records | `data/processed/gsa_pvout_records.json` (or the file named by `GSA_RECORDS_PATH`; the validated snapshot in the repository if neither exists) | read and validated on every GSA call |
| GSA PVOUT values (older source) | `data/processed/pilot_pvout_values.csv` | read only when no records file exists |
| Place lists | `docs/limitations/evidence/pilot-places.csv` (GSA), `data/processed/pilot_locations.csv` (NASA POWER) | read on every call |
| Provenance manifests | `docs/provenance/gsa_manifest.json`, `processed_manifest.json` | the GSA manifest is read with the older source |

That costs start-up time and memory in every process, and both grow with the
number of places, years and parameters.

With the SQLite store, each published version also has one file beside the
CSV, which holds all of the data above:

```
<store>/
  current.json
  versions/<version>/
    nasa_power_daily.csv           the published data (unchanged)
    nasa_power_daily.sqlite        all the data the server reads, with indexes
    nasa_power_daily.sqlite.json   manifest: row counts and checksums
```

| Table in the file | Holds |
|---|---|
| `nasa_power_daily` | the same rows as the CSV, as text, in the same order, with an index on `(place, parameter, date)` |
| `gsa_records` | every GSA PVOUT record of the records file, unchanged |
| `gsa_pilot_values` | the rows of `pilot_pvout_values.csv` |
| `places` | one shared place table: every place of the NASA POWER data, of the NASA POWER roster and of the GSA roster, with the GSA record each GSA place resolves to |
| `provenance_manifests` | the two provenance manifests, as text |
| `store_meta` | dataset version, and for every table its row count and a SHA-256 of its rows; for every source file its size and SHA-256 |

* It is built once per version. The server only reads it: it opens it
  read-only, takes no lock and writes nothing, so the store folder can stay
  mounted read-only and any number of server processes can share the file.
* Tool results are identical to those of the default readers (section 6).
* The CSV, JSON and roster files stay the published record. The SQLite file is
  a copy that can be deleted and rebuilt at any time.

## 2. Build the SQLite file

The builder uses only the Python standard library (Python 3.11 or later, no
packages to install). Run it from the repository root, as an account that may
write to the store folder:

```bash
python -m src.mcp.nasa_power_sqlite build --store /path/to/nasa_power_store
```

It reads `current.json`, builds the file for the version it points to, and
prints the manifest. The GSA records, the place rosters and the manifests are
taken from the files the server would read with the same settings
(`GSA_RECORDS_PATH`, `GSA_PLACES_PATH`, `NASA_POWER_PLACES`, else the
repository files), so run the builder with the server's settings and from the
server's checkout. Before the file appears it checks that:

* the CSV has the row count and SHA-256 recorded in `current.json`;
* the SQLite table holds the same number of rows;
* the GSA records pass the same validation as the file reader applies;
* SQLite's own integrity check passes.

A GSA or roster file that is missing or that the file reader would refuse is
left out and named in the manifest (`"stored": false` with the reason). The
server then keeps reading that file itself.

The file is written under a temporary name and renamed when complete, so a
running server never sees a half-built file. An existing file is not replaced
unless `--force` is given.

Check a built file at any time. It compares every NASA POWER row with the
CSV, recomputes the row count and checksum of every table, and checks that the
GSA, roster and manifest files the server would read now are the ones stored
(exit code 0 means all of this holds):

```bash
python -m src.mcp.nasa_power_sqlite verify --store /path/to/nasa_power_store
```

**Built automatically when a version is published.** The update job can build
the file as part of publishing, so every new version arrives with it:

```bash
python -m src.preprocessing.nasa_power_update --config config/nasa_power_sprint3.json \
  --store /path/to/nasa_power_store --build-sqlite
```

or put `"build_sqlite": true` in the configuration file. It is off by default.
If the build fails, the new version is not published and the current version
stays in place.

**What the manifest records** (`nasa_power_daily.sqlite.json`; the same facts
are in the `store_meta` table inside the file):

| Field | Meaning |
|---|---|
| `dataset_version` | the store version the file belongs to |
| `rows`, `places`, `parameters` | counts of the NASA POWER rows |
| `tables` | for every table: its row count and a SHA-256 of its rows |
| `sources` | for every GSA, roster and manifest file: name, size, SHA-256, and whether it was stored |
| `source_csv_sha256`, `source_csv_bytes` | checksum and size of the CSV it was built from |
| `sqlite_sha256`, `sqlite_bytes` | checksum and size of the SQLite file itself |
| `index` | the index name and its columns: place, parameter, date |
| `built_at`, `build_seconds`, `sqlite_library_version` | when and how it was built |

## 3. Turn it on

Set `NASA_POWER_SQLITE=on` for the server process.

| How the server runs | Setting |
|---|---|
| Docker (`docker-compose.mcp.yml`) | `export NASA_POWER_SQLITE=on` before `docker compose ... up -d mcp-server` |
| `python -m src.mcp.server` (stdio or HTTP) | `NASA_POWER_SQLITE=on` in the environment |
| The evaluation runner | `NASA_POWER_SQLITE=on` in the runner's environment; it is passed to the server and recorded in the evidence (`mcp_server_settings`) |

| Setting | Value | Effect |
|---|---|---|
| `NASA_POWER_SQLITE` | unset, `off` (default) | default readers, as before |
| `NASA_POWER_SQLITE` | `on`, `1`, `true`, `yes` | every tool (NASA POWER, Global Solar Atlas, the source list and the tool list) reads the SQLite file of the current version |
| `NASA_POWER_INDEX` | `off` | the readers used before 01A-219 (CSV scan on every call, file readers); overrides `NASA_POWER_SQLITE` |

The one setting covers all tools. The name is kept from the first stage of
this work, which covered NASA POWER only.

**Fallback.** The default readers answer instead, and one warning is logged
(`NASA POWER SQLite store not used (...)`), when:

* the SQLite file of the current version is missing, was built for another
  version or another CSV, is older than a change to the CSV, has the older
  layout, or cannot be read: all tools
  use the default readers;
* a GSA, roster or manifest file on disk is not byte-for-byte the file that was
  stored (it was replaced, or `GSA_RECORDS_PATH` now names another file): the
  tools that use that file read it directly; the other tools stay on SQLite.

Answers are the same in every case; only start-up time and memory return to
the old figures. So a missing or outdated file is never an outage, but check
the server log after a deployment if memory is higher than expected. The
source files must stay in place: the server compares them with the stored
copy (size, then SHA-256, computed once per file and remembered until the file
changes).

**New versions need no restart.** On every call the server reads
`current.json` and opens the SQLite file beside the data file it names. When a
new version is published, the next call uses it and the previous file is
closed.

**Rules that keep it correct**

* Never edit a published CSV or SQLite file in place. Publish a new version, or
  rebuild with `--force`.
* After replacing the GSA records, a roster or a manifest, rebuild with
  `--force`. Until then the server reads the new file directly (correct, but
  without the SQLite benefit for those tools).
* The server accepts a SQLite file only if its recorded version, CSV size and
  CSV modification time match the current data file (the same test of
  "unchanged" as the in-memory index uses). Copy a store with its timestamps
  (`cp -p`, `rsync -t`), or rebuild with `--force` after copying. Run `verify`
  after copying a store to another machine; it compares every row.

## 4. Add a place and its data

### 4.1 NASA POWER

The place roster (`data/processed/pilot_locations.csv`: `place`, `preset`,
`query_lat`, `query_lon`) decides which places the update job requests and
which places the server offers.

1. **Add the place to the roster.** One new line with the display name and the
   coordinates, for example
   `"Nairobi, Kenya",use-case-cities,-1.2921,36.8219`. Names must be unique.
2. **Load the store with the full roster into a new store folder.**

   ```bash
   python -m src.preprocessing.nasa_power_update --config config/nasa_power_sprint3.json \
     --store /path/to/new_store --initial-start 20010101 --build-sqlite
   ```

   A new folder is needed because the update job only requests the days after
   the store's latest validated dates. Run against an existing store, it would
   give the new place only the newest few days and no history (checked on
   10 November 2026 with the job's test double). A first load requests every
   place from the start date: about 52 requests per place (26 years, two
   request groups), one second apart.
3. **Validate and verify.**

   ```bash
   python scripts/validation/check_nasa_power_store.py --store /path/to/new_store \
     --config config/nasa_power_sprint3.json --out /tmp/nasa-power-validation.json
   python -m src.mcp.nasa_power_sqlite verify --store /path/to/new_store
   ```
4. **Point the server at the new folder and offer the new place.**
   * Docker: the roster is copied into the image, so rebuild it after changing
     the roster, set `NASA_POWER_STORE_DIR=/path/to/new_store` and run
     `docker compose -f docker-compose.mcp.yml up -d --build mcp-server`.
   * Without Docker: restart the server with the new roster in place (or
     `NASA_POWER_PLACES=/path/to/roster.csv`) and the store at the default path.

   Changing the folder or the roster needs this one restart. Later versions
   published into the same folder need none.
5. **Check.** List the tools and call a NASA POWER tool for the new place.

### 4.2 Global Solar Atlas

A GSA place needs a roster line and a PVOUT record with the same coordinates.
The GSA roster (`docs/limitations/evidence/pilot-places.csv`: `place`,
`preset`, `query_lat`, `query_lon`) is both the place list of the GSA pipeline
and the list the server resolves names with.

1. **Add the place to the GSA roster.** One new line with the display name and
   the coordinates. Names must be unique.
2. **Run the GSA pipeline** (`src/preprocessing/raster_pipeline.py`; steps in
   `docs/provenance/gsa_update_workflow.md`). It reads the roster and the
   downloaded PVOUT raster and writes `data/processed/gsa_pvout_records.json`
   with one point record per roster place, at the roster's coordinates. A
   roster line without a record at the same coordinates is not offered.
3. **Rebuild the SQLite file** with `build --force`, then `verify`.
4. **Check.** List the tools: the new place is in the GSA place list. The
   server needs no restart for the data. The Docker image copies the roster
   and the records, so rebuild the image if they changed there.

### 4.3 Notes

* The two sources have separate place lists. A place can be offered by one
  source and not the other; the shared `places` table shows both
  (`nasa_power_rows`, `nasa_roster_order`, `gsa_roster_order`).
* The builder does not depend on how the CSV was produced. Any data file in the
  store layout that `current.json` points to can be built and served.
* With SQLite on, adding places does not change server start-up time or memory
  (section 5); it adds disk.

## 5. Memory and disk needed

Measured on the Aurora VM on 11 November 2026 with the published store
(26 places, 7 parameters, 2001 to 2026, 27 GSA records) and with a store
scaled to 10 times the places. Details:
`docs/evaluation/archive/sqlite-nasa-index/README.md`, section 4 (measured
at commit `91c4931`, 12 November 2026, the final source).

**Server memory and start-up, per server process**

| | Default readers | SQLite |
|---|---:|---:|
| Peak memory, NASA POWER tools, 26 places | 132 MiB | 99 MiB |
| Peak memory, NASA POWER tools, 260 places | 515 MiB | 99 MiB |
| Peak memory, GSA tools only | 81 to 83 MiB | 82 MiB |
| Start to first NASA POWER answer, 26 places | 12 s | 0.7 s |
| Start to first NASA POWER answer, 260 places | 115 s (too slow to start over stdio) | 0.7 s |
| Start to first GSA answer, 26 places | 7 s | 0.7 s |
| Start to first GSA answer, 260 places | 59 s | 0.7 s |

* With SQLite, plan for about **100 MiB per server process**, whatever the
  number of places. Of this, about 80 MiB is the server itself.
* With the default readers, memory and start-up time grow with the store, and
  every process (for example each HTTP worker) pays them again.
* The start-up times are for a store named with `NASA_POWER_STORE`, where the
  default readers take the place list from the whole CSV.
* The operating system keeps recently read parts of the SQLite file in its
  file cache. That memory is shared by all processes and is given back when
  something else needs it.

**Disk, per published version**

| | 26 places | 260 places |
|---|---:|---:|
| CSV | 268 MiB | 2.8 GiB |
| SQLite file | 364 MiB | 3.8 GiB |
| Both | 632 MiB | 6.6 GiB |

* The SQLite file is about **1.4 times the CSV**: about 14 MiB per place for
  26 years and 7 parameters. A place's CSV rows take about 10 MiB. The GSA
  records, the place table and the manifests add well under 1 MiB.
* Plan for **about 25 MiB of disk per place and version** (CSV plus SQLite).
  The update job keeps 5 versions (`keep_versions`), so about 125 MiB per
  place in total, or about 3.2 GiB for today's 26 places.
* Removing an old version removes its SQLite file with it.

**Building (once per version, outside the server)**

| | 26 places | 260 places |
|---|---:|---:|
| Build time | 25 to 31 s | about 4 min |
| Build peak memory | 138 MiB | 139 MiB |

* The build needs free disk for the SQLite file only; nothing larger is
  written while it runs.
* The update job itself reads the whole store and needs about 2.4 to 2.9 GB of
  memory for today's store (`docs/updates/01A-206-data-jobs-operations.md`,
  section 2.5). That is unchanged and is the larger requirement on the machine
  that publishes; the machine that only serves needs none of it.

## 6. Evidence that results are identical

The offline replay calls every tool call stored in the project's evaluation
evidence, for every tool (5,310 calls, 731 distinct: 526 NASA POWER, 201
Global Solar Atlas, 4 source lists, at `b2e4d6d`), once with the default readers and once
with SQLite, and compares the full results and the advertised tool list.

| Host and store version | Identical |
|---|---|
| Aurora VM, frozen store version `nasa-power-daily-20261027-r20261030T061501236256Z`, at `b2e4d6d` | 731 of 731 |
| Aurora VM, same store, at `a0658ba` (fewer evidence files then) | 526 of 526 |
| Mac, `nasa-power-daily-20261021-r20261024T061501681212Z`, at `a2b25713` | 526 of 526 |

To repeat it on your own store:

```bash
NASA_POWER_STORE=/path/to/nasa_power_store \
  python -m scripts.evaluation.replay_nasa_sqlite --out replay.json
```

Exit code 0 means every call was identical and was answered by SQLite. It
sends no model request. Details:
`docs/evaluation/archive/sqlite-nasa-index/README.md`, section 3.

With the setting off (the default), tool output is byte-identical to the
version before this change; a test checks that
(`tests/unit/test_default_path_same_as_main.py`).

## 7. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Log line `NASA POWER SQLite store not used (no SQLite file for this version)` | The current version has no SQLite file. Run `build` (section 2). The server keeps answering from the in-memory index and uses the file from the next call once it exists |
| `... (data file changed since the SQLite file was built)` | The CSV's modification time is not the one recorded at the build: the CSV was edited, or the store was copied without its timestamps. Run `verify`; if the rows are identical, rebuild with `build --force` |
| `... (built for another dataset version)` or `(built from another data file)` | The SQLite file does not belong to the CSV that `current.json` names. Rebuild with `build --force` |
| `... (SQLite file could not be opened)` | The file is damaged or not readable by the server's user. Check permissions (same group as the CSV), then rebuild with `--force` |
| `build` prints `FAILED: ... already exists` | The file is already built. Use `verify`, or `--force` to rebuild |
| `build` prints `FAILED: the data file has N rows, current.json records M` or a SHA-256 message | The CSV is not the one that was published. Do not serve it; restore the version or point `current.json` back (`docs/updates/01A-206-data-jobs-operations.md`, section 2.7) |
| `... (unknown SQLite store layout)` | The file was built before the GSA tables were added. Rebuild with `build --force` |
| `... (GSA files differ from the ones in the SQLite file)` or `(place roster differs ...)` | A GSA records file or a roster was replaced after the build, or `GSA_RECORDS_PATH` / `GSA_PLACES_PATH` differ between the build and the server. Rebuild with `build --force` using the server's settings |
| `verify` reports `"stored": false` for a source | That file was missing or invalid when the store was built; the reason is beside it. The server reads the file itself. Fix the file and rebuild |
| Memory is as high as before | The setting is not reaching the server, or it fell back. Check `NASA_POWER_SQLITE` in the server's environment and the log lines above |
| Go back to the old behaviour | Unset `NASA_POWER_SQLITE` (default readers) or set `NASA_POWER_INDEX=off` (CSV scan) and restart |
