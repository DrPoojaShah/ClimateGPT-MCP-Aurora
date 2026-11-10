# NASA POWER store as a SQLite file: build it, add a place, memory and disk

Partner guide for the optional SQLite reader of the NASA POWER store. Draft
card "Move the NASA POWER Store Index to SQLite So the MCP Server Scales"
(related: 01A-219, 01A-205, 01A-202). Evidence and measurements:
[`docs/evaluation/draft-sqlite-nasa-index/`](../evaluation/draft-sqlite-nasa-index/README.md).

**Status: optional and off by default.** Without the setting below the server
behaves exactly as before (in-memory index, 01A-219).

## 1. What it is

The NASA POWER tools read one published data file,
`versions/<version>/nasa_power_daily.csv`, named by `current.json` in the store
folder. By default each server process reads that whole CSV once and keeps an
index of it in memory. That costs start-up time and memory in every process,
and both grow with the number of places, years and parameters.

With the SQLite reader, each published version also has one file beside the
CSV:

```
<store>/
  current.json
  versions/<version>/
    nasa_power_daily.csv           the published data (unchanged)
    nasa_power_daily.sqlite        the same rows, with an index
    nasa_power_daily.sqlite.json   manifest: row count and checksums
```

* The SQLite file holds the same rows as the CSV, as text, in the same order,
  with an index on `(place, parameter, date)`.
* It is built once per version. The server only reads it: it opens it
  read-only, takes no lock and writes nothing, so the store folder can stay
  mounted read-only and any number of server processes can share the file.
* Tool results are identical to those of the in-memory index (section 6).
* The CSV stays the published record. The SQLite file is a copy that can be
  deleted and rebuilt at any time.

## 2. Build the SQLite file

The builder uses only the Python standard library (Python 3.11 or later, no
packages to install). Run it from the repository root, as an account that may
write to the store folder:

```bash
python -m src.mcp.nasa_power_sqlite build --store /path/to/nasa_power_store
```

It reads `current.json`, builds the file for the version it points to, and
prints the manifest. Before the file appears it checks that:

* the CSV has the row count and SHA-256 recorded in `current.json`;
* the SQLite table holds the same number of rows;
* SQLite's own integrity check passes.

The file is written under a temporary name and renamed when complete, so a
running server never sees a half-built file. An existing file is not replaced
unless `--force` is given.

Check a built file at any time (compares every row with the CSV and both
checksums; exit code 0 means identical):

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
| `rows`, `places`, `parameters` | counts of what is in the file |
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
| `NASA_POWER_SQLITE` | unset, `off` (default) | in-memory index, as before |
| `NASA_POWER_SQLITE` | `on`, `1`, `true`, `yes` | read the SQLite file of the current version |
| `NASA_POWER_INDEX` | `off` | scan the CSV on every call (the pre-01A-219 reader); overrides `NASA_POWER_SQLITE` |

**Fallback.** If the SQLite file of the current version is missing, was built
for another version or another CSV, or cannot be read, the server answers from
the in-memory index instead and logs one warning
(`NASA POWER SQLite store not used (...)`). Answers are the same; only start-up
time and memory return to the old figures. So a missing file is never an
outage, but check the server log after a deployment if memory is higher than
expected.

**New versions need no restart.** On every call the server reads
`current.json` and opens the SQLite file beside the data file it names. When a
new version is published, the next call uses it and the previous file is
closed.

**Rules that keep it correct**

* Never edit a published CSV or SQLite file in place. Publish a new version, or
  rebuild with `--force`.
* The server accepts a SQLite file only if its recorded version and CSV size
  match the current data file. Run `verify` after copying a store to another
  machine; it compares every row.

## 4. Add a place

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

Notes:

* The new place is offered by the NASA POWER tools only. The Global Solar Atlas
  tools use their own records (`docs/mcp/01A-213-docker.md`, section 2).
* The builder does not depend on how the CSV was produced. Any data file in the
  store layout that `current.json` points to can be built and served.
* With SQLite on, adding places does not change server start-up time or memory
  (section 5); it adds disk.

## 5. Memory and disk needed

Measured on the Aurora VM on 10 November 2026 with the published store
(26 places, 7 parameters, 2001 to 2026) and with a store scaled to 10 times
the places. Details: `docs/evaluation/draft-sqlite-nasa-index/README.md`,
section 4.

**Server memory and start-up, per server process**

| | In-memory index (default) | SQLite |
|---|---:|---:|
| Peak memory, 26 places | 132 MiB | 99 MiB |
| Peak memory, 260 places | 515 MiB | 99 MiB |
| Start to first answer, 26 places | 12 s | 0.7 s |
| Start to first answer, 260 places | 114 s (too slow to start over stdio) | 0.7 s |

* With SQLite, plan for about **100 MiB per server process**, whatever the
  number of places. Of this, about 80 MiB is the server itself.
* With the in-memory index, memory and start-up time grow with the store, and
  every process (for example each HTTP worker) pays them again.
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
  26 years and 7 parameters. A place's CSV rows take about 10 MiB.
* Plan for **about 25 MiB of disk per place and version** (CSV plus SQLite).
  The update job keeps 5 versions (`keep_versions`), so about 125 MiB per
  place in total, or about 3.2 GiB for today's 26 places.
* Removing an old version removes its SQLite file with it.

**Building (once per version, outside the server)**

| | 26 places | 260 places |
|---|---:|---:|
| Build time | 13 to 15 s | 2 to 4 min |
| Build peak memory | 138 MiB | 139 MiB |
| Verify time | 10 s | 93 s |

* The build needs free disk for the SQLite file only; nothing larger is
  written while it runs.
* The update job itself reads the whole store and needs about 2.4 to 2.9 GB of
  memory for today's store (`docs/updates/01A-206-data-jobs-operations.md`,
  section 2.5). That is unchanged and is the larger requirement on the machine
  that publishes; the machine that only serves needs none of it.

## 6. Evidence that results are identical

The offline replay calls every NASA POWER tool call stored in the project's
evaluation evidence (453 calls, 170 distinct) once with the in-memory index and
once with SQLite, and compares the full results.

| Host and store version | Identical |
|---|---|
| Aurora VM, frozen store version `nasa-power-daily-20261027-r20261030T061501236256Z` | 170 of 170 |
| Mac, `nasa-power-daily-20261021-r20261024T061501681212Z` | 170 of 170 |

To repeat it on your own store:

```bash
NASA_POWER_STORE=/path/to/nasa_power_store \
  python -m scripts.evaluation.replay_nasa_sqlite --out replay.json
```

Exit code 0 means every call was identical and was answered by SQLite. It
sends no model request. Details:
`docs/evaluation/draft-sqlite-nasa-index/README.md`, section 3.

## 7. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Log line `NASA POWER SQLite store not used (no SQLite file for this version)` | The current version has no SQLite file. Run `build` (section 2). The server keeps answering from the in-memory index and uses the file from the next call once it exists |
| `... (built for another dataset version)` or `(built from another data file)` | The SQLite file does not belong to the CSV that `current.json` names. Rebuild with `build --force` |
| `... (SQLite file could not be opened)` | The file is damaged or not readable by the server's user. Check permissions (same group as the CSV), then rebuild with `--force` |
| `build` prints `FAILED: ... already exists` | The file is already built. Use `verify`, or `--force` to rebuild |
| `build` prints `FAILED: the data file has N rows, current.json records M` or a SHA-256 message | The CSV is not the one that was published. Do not serve it; restore the version or point `current.json` back (`docs/updates/01A-206-data-jobs-operations.md`, section 2.7) |
| Memory is as high as before | The setting is not reaching the server, or it fell back. Check `NASA_POWER_SQLITE` in the server's environment and the log lines above |
| Go back to the old behaviour | Unset `NASA_POWER_SQLITE` (in-memory index) or set `NASA_POWER_INDEX=off` (CSV scan) and restart |
