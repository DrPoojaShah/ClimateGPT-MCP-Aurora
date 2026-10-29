# 01A-212: Stop the NASA POWER store scan in list_places()

YouTrack: [01A-212](https://daencapstone.myjetbrains.com/youtrack/issue/01A-212) · Owner: Bhuvan Sri Sai Damarla · Verifier: John Matthew Kope (`jkope`)

## Cause

The server checks every tool call against the advertised schema, and the
schema lists the NASA POWER places. To build it, `TeamAuroraServer.call_tool`
calls `list_tools()`, and `list_tools()` calls `list_places()` once for each of
the three NASA POWER tools. When `NASA_POWER_STORE` is set, as it is on the VM,
`list_places()` read the whole published data file each time. So every tool
call read the full store three times before the tool ran, and that included
the Global Solar Atlas tools, which never use NASA POWER data. This is the
01A-153 pilot finding (recommendation 1).

## Change

`list_places()` reads the place names from a published data file once and
keeps them in memory (`src/mcp/nasa_power_data.py`, `_store_places`):

* The memory is keyed by the data file's path, size and modification time.
* A new store version is a new data file named in `current.json`, so it is
  read once again.
* A file changed in place has a new size or time, so it is read again too.
* The result is the same list the full read gives, and a copy is returned so a
  caller cannot change what is kept.
* Errors (unreadable file, no places) are raised as before and are not kept.
* Without `NASA_POWER_STORE`, the prepared roster is read as before; that path
  is unchanged.

No tool, schema, description or result changes. The deployment symlink is no
longer needed for speed; it can stay.

## Tests

There are 7 new tests in `tests/unit/test_nasa_power_mcp_data.py`:

* the store is read once for repeated calls;
* the same holds with `NASA_POWER_STORE` set;
* a changed data file is read again;
* a new store version is read again;
* the returned list cannot change what is kept;
* errors are still raised;
* three server tool calls read the store once.

With these, the NASA POWER test files pass (65 tests).

## Measurement

`scripts/mcp_validation/compare_nasa_tool_calls.py` imports the server from a
given checkout and points it at a store. It then calls four tools for every
place of the roster through `server.call_tool`:

* NASA POWER daily values;
* the seasonal cycle;
* the period comparison;
* the Global Solar Atlas value at the location.

It also calls the discovery tool once. For each call it records the time and a
SHA-256 of the result. `compare` checks that every result is identical and
reports the median time per tool. No ClimateGPT request is sent.

### Local check on a full-size test store (29 October 2026; not the VM)

The test store is synthetic: 26 places × 7 parameters, 2001-01-01 to
2026-09-30, about 1.7 million rows (271 MB). It ran in a cloud sandbox with
the first 2 places (`--limit 2`, 9 calls), comparing the old file with the new
one. Result: [local-synthetic-comparison.json](local-synthetic-comparison.json).

| Tool | Before (median, s) | After (median, s) |
|---|---|---|
| NASA POWER daily | 36.8 | 8.3 |
| NASA POWER seasonal cycle | 36.5 | 8.9 |
| NASA POWER period comparison | 35.6 | 9.0 |
| Global Solar Atlas at location | 25.8 | 0.01 |
| Results identical | | **yes, 9 of 9** |

The sandbox reads this file in about 9 s, slower than the VM (about 5.85 s).
The ratio matters, not the seconds. Each NASA POWER call is about 4 times
faster; it now costs one read of the store, by the tool itself, instead of
four. Global Solar Atlas calls no longer touch the store.

The remaining time per NASA POWER call is the tool reading its own rows from
the CSV, which this card does not change. If the campaign needs it faster
still, an index by place is a separate change.

### On the VM (to fill in)

Run this on the VM with the deployment store, using two worktrees: `main`
before the merge and this branch.

```bash
cd ~ && git -C ~/team-aurora fetch origin
git -C ~/team-aurora worktree add ~/wt-212-before origin/main
git -C ~/team-aurora worktree add ~/wt-212-after origin/01A-212-cache-nasa-power-places
S=$(readlink -f ~/team-aurora/data/processed/nasa_power_sprint3)
source ~/venv-mcp/bin/activate
T=~/wt-212-after/scripts/mcp_validation/compare_nasa_tool_calls.py
D=~/wt-212-after/docs/evaluation/01A-212
python $T measure --repo ~/wt-212-before --store $S --out $D/vm-before.json
python $T measure --repo ~/wt-212-after  --store $S --out $D/vm-after.json
python $T compare $D/vm-before.json $D/vm-after.json --out $D/vm-comparison.json
```

The "before" run reads the store four times per call. On the VM that is about
26 × (3 × 24 + 24) s, roughly 45 minutes; add `--limit 5` for a shorter
check. Commit the three JSON files and fill in this table:

| Tool | Before (median, s) | After (median, s) |
|---|---|---|
| NASA POWER daily | | |
| NASA POWER seasonal cycle | | |
| NASA POWER period comparison | | |
| Global Solar Atlas at location | | |
| Results identical for the 26 places | | |

## Exit criteria

* [x] `list_places()` no longer scans the store on every call when `NASA_POWER_STORE` is set. It reads it once per store version and keeps the result.
* [ ] Time per NASA POWER tool call measured before and after on the VM. *The script is ready and was checked locally (about 4 times faster); the VM run is the next step.*
* [ ] Tool results identical before and after for the 26 places, with the comparison saved. *Identical in the local check (9 of 9 calls); the VM comparison covers all 26 places.*
* [ ] Unit tests updated and passing in CI (`team-aurora/local-ci`). *They pass locally: 65 tests in the two NASA POWER test files.*
* [ ] Pull request reviewed and merged before the version freeze (01A-170). Verifier: @jkope.
