# Place codes: verification evidence

Draft card "Adopt a Standard Place-Code Convention" (pull request 139).
Design and scaling: `docs/design/place-codes-and-scaling.md`. No model
request was sent for any of this.

## Build

| Command | Result |
|---|---|
| `python scripts/data/build_place_codes.py --download` (Mac, 11 November 2026 03:21 UTC) | 26 places; sources and SHA-256 in `docs/provenance/place_codes_manifest.json` |
| `python scripts/data/build_place_codes.py` (rebuild from the recorded files) | same `pilot_locations.csv` SHA-256 as the manifest |
| `python scripts/data/build_place_codes.py --check` | `{"check": "same"}` |
| `pytest tests/unit/test_place_codes.py -k pycountry` in an environment with `pycountry` 26.2.16 | 1 passed: every ISO 3166-1 and ISO 3166-2 code exists |

## Tests

| Where | Commit | Command | Result |
|---|---|---|---|
| Aurora VM, worktree `~/draft-place-code-convention-wt`, `~/venv-full` | `4a5677b` | `pytest tests/unit tests/mcp -q` | 1552 passed, 2 skipped |
| Aurora VM | `4a5677b` | flake8 (`E9,F63,F7,F82`) and `black --check` on `src tests scripts/mcp_validation scripts/data` | 0; 104 files unchanged |
| Mac | `4a5677b` | `pytest tests/unit tests/mcp -q` | 1551 passed, 2 skipped, 1 failed |
| Mac | `4a5677b` | flake8 and black, same commands | 0; 104 files unchanged |

- The two skipped tests: the `pycountry` check (run separately, above) and the
  real SQLite store check (the store is not on this branch; see the trial
  below).
- The Mac failure is
  `tests/unit/test_token_budget.py::test_real_tokenizer_and_template_files_are_loaded_and_rendered`:
  `tokenizers` is not installed in that environment. It passes on the VM and
  in CI and is not touched by this branch.

## The setting `TEAM_AURORA_PLACE_CODES` (off by default)

- Off is byte-identical to `main`: `tests/unit/test_place_codes_switch.py`
  (`test_off_is_byte_identical_to_main`, eight values of the setting) and
  `tests/unit/test_place_codes_no_effect.py`.
- On: `tests/unit/test_place_codes_switch.py` (every place by ID, label and
  names through the server; ambiguous, area and unknown names refused by
  every place tool; the comparison tool; the NASA POWER tools against a test
  store) and `tests/unit/test_place_resolver.py` (the 26 places and an
  invented list with Paris, Springfield, Georgia, Singapore, Luxembourg,
  Mexico and Washington).
- Schema tokens, Aurora VM, pinned tokenizer (SHA-256 `5f9e4d49…`, the one
  `scripts/evaluation/run_campaign_2.sh` requires), commit `d989cd4`,
  `schema-tokens-vm.json`:

| | Off | On | Difference |
|---|---|---|---|
| Tokens of the seven tool schemas | 4,785 | 3,959 | -826 |
| Request with a one-word question | 5,004 | 4,178 | -826 |

- Not run: any model request. Whether answers improve with the setting on is
  not measured.

## No effect on results with the setting off

- `tests/unit/test_place_codes_no_effect.py`: tool list, schemas, NASA POWER
  place list and 47 call results are byte-identical to
  `tests/fixtures/mcp/place_codes_outputs_main.json`, written on `main`
  (`1bc98e7`) by `scripts/data/place_codes_outputs.py`.
- Replay on the Aurora VM against the published NASA POWER store
  (`/srv/team-aurora/data/nasa_power_sprint3`), `main` (`1bc98e7`) against
  this branch (`c003eb7`; the later commits do not change what the tools
  read), with
  `scripts/data/place_codes_outputs.py --replay`:

| Stored run replayed | Calls | SHA-256 of results, `main` | SHA-256 of results, branch | Tool list |
|---|---|---|---|---|
| `docs/evaluation/01A-211/pilot-mcp-2026-10-29-vm-c317a30.json` | 137 | `6bbf9d00…d4b4aa41` | `6bbf9d00…d4b4aa41` | same (`eeb55920…`) |
| `docs/evaluation/01A-219/pilot-rerun-2-frozen-reference/pilot-rerun-2-frozen-2026-11-03-vm.json` | 49 | `c4e234e5…303d3244` | `c4e234e5…303d3244` | same (`eeb55920…`) |

  `cmp` of the tool list and results of the two checkouts reported no
  difference for either run. The replay files were written to `/tmp` on the
  VM and are not kept. With a store setting the NASA POWER place list comes
  from the store, so the place-list path that reads the changed file is the
  one covered by the unit test above.

## SQLite `places` table (pull request 137)

- On this branch the store does not exist.
  `tests/unit/test_place_codes_sqlite.py` checks `add_to_places_table` on a
  table with pull request 137's layout: 26 rows filled, other rows NULL,
  existing columns unchanged.
- Trial merge of this branch with `origin/draft-sqlite-nasa-index`
  (`36da1ee`) plus `sqlite-places-hook.patch`, not pushed anywhere:

| Where | Command | Result |
|---|---|---|
| Aurora VM | `pytest tests/unit tests/mcp -q` | 1420 passed, 1 skipped (`pycountry`) |
| Aurora VM | `pytest tests/unit/test_place_codes_sqlite.py -q` | 7 passed, including the real built store |
| Mac | see `sqlite-merge-trial.txt` | 1419 passed, 1 skipped, 1 failed (`tokenizers`, as above) |

- Repeated on the Mac on 11 November 2026 with the setting's code (`21b70ca`
  merged with `36da1ee` and the patch): 1584 passed, 1 skipped, 1 failed
  (`tokenizers`, as above). The merge had no conflict.
- Without the patch, the same merge fails only
  `test_the_built_sqlite_store_carries_the_codes`. That is the intended
  guard: whichever pull request merges second must include the two-line call.

## Reviews

- Stored-codes stage, round 1 found three defects, all corrected in `86b33ef`
  with tests: `nan`
  and infinite numbers passed validation; a rebuild did not check the
  recorded `pycountry` database and crosswalk file; the match note claimed
  the stored point is inside the city, which the match does not show.
- Round 2 found one more: `--check --download` together would have replaced
  the source files. The combination is now refused, with a test.
- Round 3 found no further defect. It judges criteria 1, 3 and 4 met and
  criterion 2 not met, because the real SQLite table is filled only once
  pull request 137 and the two-line call are in the same checkout.
- Current scope, round 1 found one defect, corrected in `ceea236` with tests:
  text in brackets was dropped before matching, so `Madrid (Germany)`
  resolved to Madrid, Spain. A bracketed qualifier must now agree with the
  place, and no word of a name is dropped.
- Current scope, round 2 found two defects, corrected in `45574fe` with
  tests: words in other scripts were dropped (`Madrid 德国` resolved to
  Madrid), and a bracketed qualifier could not choose between matches
  (`Washington (DC)` was refused).
- Current scope, round 3 found one defect, corrected in `06b7e6d` with
  tests: a bracketed qualifier that fits nothing now gives `unknown`
  (`Washington (Germany)`, `Virginia (Germany)`). The same commit refuses
  names with symbols the resolver cannot read (a flag emoji, `≠`, `[ ]`).
- Current scope, round 4 found one defect, corrected in `4a5677b` with a
  test: an accent typed as a separate combining mark was refused.
- Current scope, round 5 (the last of five) found no further defect. It
  judges criteria 1, 3 and 4 met, and the setting's behaviour and the
  byte-identical tests present; it holds criterion 2 not met only because
  the real SQLite table is filled once pull request 137 and the two-line
  call are in the same checkout.
- `astra-review-<round>.md`: ChatGPT Astra (low effort, read-only) reviews of
  the current scope (codes used behind the setting), saved unedited.
- `stored-codes-stage/`: the three reviews of the stored-but-unused scope,
  which found the four defects described here.
- `note-only-stage/`: the three reviews of the earlier, note-only scope.
