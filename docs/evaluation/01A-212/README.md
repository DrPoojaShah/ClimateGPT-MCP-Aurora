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

### On the VM (29 October 2026)

The measurement ran on the Aurora VM (`aurora`) against the deployment store
`/srv/team-aurora/data/nasa_power_sprint3`, store version
`nasa-power-daily-20261021-r20261024T061501681212Z`. Both runs used the same
store version. Each run made 105 calls: four tools for each of the 26 places,
plus discovery once.

* **before:** `main` at `c2ee606`;
* **after:** this branch at `c85b883`.

Evidence:

* [vm-before.json](vm-before.json)
* [vm-after.json](vm-after.json)
* [vm-comparison.json](vm-comparison.json)

| Tool (26 calls each) | Before (median, s) | After (median, s) | Faster |
|---|---|---|---|
| NASA POWER daily | 23.11 | 5.64 | 4.1 × |
| NASA POWER seasonal cycle | 23.21 | 5.68 | 4.1 × |
| NASA POWER period comparison | 23.00 | 5.57 | 4.1 × |
| Global Solar Atlas at location | 17.53 | 0.006 | about 3,000 × |
| Discovery (1 call) | 23.03 | 5.77 | 4.0 × |
| **Results identical** | | | **yes: 105 of 105 calls, all 26 places** |

Before the change, every NASA POWER call took about **23 s**: the server read
the store three times to build the schema, then once more for the tool's own
data. After the change it takes about **5.6 s**, which is only the tool's own
read. A Global Solar Atlas call went from 17.5 s, three reads it did not
need, to under 0.02 s.

For the campaign, this saves about 17.5 s on every tool call. A campaign of
several hundred MCP runs, each with one or more tool calls, therefore saves
hours.

The remaining 5.6 s per NASA POWER call is the tool reading its own rows from
the CSV. A place index would be a separate change if the campaign needs it.

Commands used, from two checkouts of the repository:

```bash
S=/srv/team-aurora/data/nasa_power_sprint3
T=~/work/after/scripts/mcp_validation/compare_nasa_tool_calls.py
D=~/work/after/docs/evaluation/01A-212
python $T measure --repo ~/work/before --store $S --out $D/vm-before.json   # main
python $T measure --repo ~/work/after  --store $S --out $D/vm-after.json    # this branch
python $T compare $D/vm-before.json $D/vm-after.json --out $D/vm-comparison.json
```

## Exit criteria

* [x] `list_places()` no longer scans the store on every call when `NASA_POWER_STORE` is set. It reads it once per store version and keeps the result.
* [x] Time per NASA POWER tool call measured before and after on the VM: 23.1 s → 5.6 s median, 4.1 times faster (table above).
* [x] Tool results identical before and after for the 26 places, with the comparison saved: 105 of 105 identical ([vm-comparison.json](vm-comparison.json)).
* [ ] Unit tests updated and passing in CI (`team-aurora/local-ci`). *They pass locally: 65 tests in the two NASA POWER test files. The CI result for this PR is still to be checked.*
* [ ] Pull request reviewed and merged before the version freeze (01A-170). Verifier: @jkope.
