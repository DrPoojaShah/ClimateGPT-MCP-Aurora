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

Stacked on pull request 137, so the counts include its tests.

| Where | Commit | Command | Result |
|---|---|---|---|
| Aurora VM, worktree `~/draft-place-code-convention-wt`, `~/venv-full` | `d954898` | `pytest tests/unit tests/mcp -q` | 1672 passed, 2 skipped |
| Aurora VM | `d954898` | flake8 (`E9,F63,F7,F82`) and `black --check` on `src tests scripts/mcp_validation scripts/data` | 0; 111 files unchanged |
| Mac | `d954898` | `pytest tests/unit tests/mcp -q` | 1671 passed, 2 skipped, 1 failed |
| Mac | `d954898` | flake8 and black, same commands | 0; 111 files unchanged |

The VM run is kept as `vm-test-log.txt`.

- The two skipped tests are the `pycountry` checks (run separately: 2
  passed with `pycountry` 26.2.16).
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

- Tests that turn the setting on run in the normal `pytest tests/unit
  tests/mcp` of CI; each sets the variable inside the test
  (`monkeypatch.setenv`, or the environment of a server subprocess):

| Feature | Setting on | Setting off |
|---|---|---|
| Schemas and descriptions | `test_place_codes_switch.py::test_on_changes_only_the_place_arguments_of_the_schemas` | `::test_off_is_byte_identical_to_main` (unset and seven values) |
| Place ID, label and names, all 26 places | `::test_on_id_label_and_names_give_the_label_result`, `::test_on_label_results_equal_the_off_results` | `test_place_codes_no_effect.py::test_a_code_is_not_accepted_as_a_place` |
| Ambiguous, area and unknown names, every place tool | `::test_on_ambiguous_name_returns_the_matches_and_no_data`, `::test_on_areas_and_unknown_names_are_refused_by_every_place_tool` | `::test_off_after_on_in_one_process_is_unchanged` |
| Two-place comparison | `::test_on_comparison_accepts_ids_and_names_and_refuses_ambiguous` | byte-identical comparison with `main` |
| NASA POWER tools against a test store | `::test_on_nasa_tools_accept_ids_and_names` | byte-identical comparison with `main` |
| Unreadable codes, other arguments | `::test_on_unreadable_codes_are_reported_not_guessed`, `::test_on_other_arguments_are_still_checked` | `::test_off_does_not_load_the_codes_or_resolver_modules` |
| The real server process over stdio | `tests/mcp/test_place_codes_stdio.py::test_on_the_server_process_accepts_ids_and_names_and_refuses_the_rest` | `::test_off_the_server_process_accepts_labels_only` |
| Resolution rules and same-name cases | `test_place_resolver.py` (the resolver is used only when on) | not applicable |

- Not run: any model request. Whether answers improve with the setting on is
  not measured.

## No effect on results with the setting off

- `tests/unit/test_place_codes_no_effect.py`: tool list, schemas, NASA POWER
  place list and 47 call results are byte-identical to
  `tests/fixtures/mcp/place_codes_outputs_main.json`, written on `main`
  (`6dc9346`; it holds the SHA-256 of each tool and each result, so equal
  checksums mean byte-identical JSON) by `scripts/data/place_codes_outputs.py`.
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

## SQLite `places` table

This pull request is stacked on pull request 137 (`draft-sqlite-nasa-index`,
`bf665ce`). The store builder, `src/mcp/store_tables.py`, now creates the
`places` table with the eleven code columns after its nine original columns
and fills them from the place list it already reads and checksums.

- `tests/unit/test_place_codes_sqlite.py` builds the real store: all 26
  places carry every code, the first nine columns are unchanged, the table
  checksum covers the codes, and no lookup of the store names a code column.
- Codes must also mean what they say: the two country codes of a place
  must be one listed country and its subdivision a listed subdivision of
  it (`data/processed/place_areas.csv`). Madrid with `DEU` or `ES-ZZZ` is
  left out. Found by the first Astra round on the stacked branch.
- A roster without code columns stores none. Codes that are present but not
  valid, or only partly present, are left out with the reason in the
  manifest (`sources.nasa_places.place_codes`), so a wrong code never
  reaches the store.
- All tests of pull request 137 still pass, including its comparison of
  the default path with `main` and its tests with the store turned on.
- `tests/unit/test_place_codes_switch.py::test_on_together_with_the_sqlite_store`
  turns both settings on: names resolve and the values come from SQLite.
- A store built before this change has no code columns and is still
  accepted (the schema version is not changed, because no reader uses the
  codes). Rebuild a store to add them.
- The earlier helper, patch and trial merge are replaced by this; the patch
  and the trial log are archived.

## Criterion 4: every place tested, and the place questions replayed offline

Criterion 4 was checked by offline replay of the Campaign 1 place calls, with no live benchmark rerun (Matt's decision, 13 Nov 2026). No ClimateGPT or other model request was made.

- Tests: `tests/unit/test_place_resolver.py` checks, for each of the 26 places, the place ID, the old label, the name with country/subdivision names and codes, the reviewed aliases (`config/place_aliases.csv`), the name in a wrong country (`unknown`, listing the place) and the bare name once an invented same-named city exists (`ambiguous`, listing both). `tests/unit/test_place_codes_switch.py` repeats ID, label and names through every place tool.
- Replay: `scripts/data/place_codes_campaign1_replay.py` takes every tool call with a place argument from `docs/evaluation/01A-171/RUN-mcp-*-steps.json` and calls it on the MCP server with `TEAM_AURORA_PLACE_CODES` off and on. Run on the Aurora VM at `1a2af27`, `~/venv-full`, `NASA_POWER_STORE=/srv/team-aurora/data/nasa_power_sprint3`. Output: `campaign1-place-replay.json` (SHA-256 `8d480cee49e3eea368eeb8ed93e3b96b31058738cb15e00702e26e4bd2bbd8c4`).

| Measure | Count |
|---|---|
| Distinct place calls (229 questions; 199 of the 201 place questions in the bank) | 393 |
| Distinct place strings sent by the model | 28 |
| Calls that return data with the setting off | 376 |
| Same result off and on (byte-identical) | 389 |
| Now resolves (error off, data on) | 0 |
| Now a structured place error (`unknown`, listing the matches) | 4 |
| Regression | 0 |

- The 4 structured errors replace schema errors: `Virginia bounding box` in three comparisons (B235, B237, B238) and `Bristol, UK` (B190). Neither is a prepared place, so no data was lost.
- 13 NASA calls return an error in both modes; the errors are byte-identical off and on, so the setting does not change them.
- Rerun on 14 Nov after the stricter ambiguity rule (a bare name such as `Madrid` that is also an area is now `ambiguous`), on the Mac without the NASA store: the same verdicts, 389 same and 4 structured errors, 0 regressions. Campaign 1 sent only exact labels, so the rule does not touch it.

## Reviews

Independent review by ChatGPT Astra (low effort, read-only). Only the latest
reviews are summarised here; no review file is kept in the repository.

| Stage | Rounds | Defects found, all corrected with tests |
|---|---|---|
| Note only | 3 | Three wording errors in the first design note |
| Codes stored, not used | 3 | `nan` and infinite numbers passed validation; a rebuild did not check the recorded `pycountry` database and crosswalk; the match note claimed containment; `--check --download` could replace source files |
| Codes used behind the setting | 5, plus 1 after the evidence trim | Brackets were dropped (`Madrid (Germany)` resolved to Madrid); words in other scripts were dropped; a bracket could not choose between matches; a bracket that fits nothing gave the wrong error kind; an accent typed as a combining mark was refused |

The last round of each stage found no defect, and neither did the round
after the evidence trim. Every one of those rounds judged
criterion 2 not met for one reason: the real SQLite table could not be
filled on a branch without pull request 137. Stacking on 137 removes that
reason. Two rounds were run on the stacked branch: the first found that
codes with the right shape and the wrong meaning would be stored (fixed
with tests); the second found no defect and judged criteria 1 to 4 met.

On 14 Nov, after `main` was merged in, four more rounds were run. They found that a success turned into a place error would not be
counted as a regression by the replay script, and that a bare name such as
`Madrid` chose the city although the region has the same name. Both are
corrected with tests; the replay verdicts did not change. The last round
judged criteria 1 to 4 met and found no point. The verifier's review of the
same day then found that a bare `Bristol` (and other names that towns
elsewhere share) still resolved to our place; that is corrected with
`data/processed/place_name_clashes.csv` and tests.

## Archived evidence

Moved out of the repository on 11 November 2026 to keep the pull request
small. Nothing was deleted: each file was copied, its SHA-256 compared, and
only then removed. 16 of the 16 moved files are still in the repository's history; the table
[Where each moved file is in history](#where-each-moved-file-is-in-history) gives the
commit and path for each (read one with `git show <commit>:<path>`).

| File | What it is | SHA-256 |
|---|---|---|
| `docs/evaluation/archive/place-code-convention/astra-review-1.md` | Astra review, saved unedited | `0e0f955aff83d8f401968f4f2a4b8b7c3fa053d23f6a01f45afac39fc0103104` |
| `docs/evaluation/archive/place-code-convention/astra-review-2.md` | Astra review, saved unedited | `fdf7e6678dd0cebff28821ce2025d35197abebcdd20140fe060b812291fb88b4` |
| `docs/evaluation/archive/place-code-convention/astra-review-3.md` | Astra review, saved unedited | `a94b05d08477e07ce64b87a5dc58ae138e0fb32c26ea0c129fbf49ca5383e9b5` |
| `docs/evaluation/archive/place-code-convention/astra-review-4.md` | Astra review, saved unedited | `3ead704eaaa99f26f4f8b8404d2e572a8e8b930a9b1ceac462e925723b17fa13` |
| `docs/evaluation/archive/place-code-convention/astra-review-5.md` | Astra review, saved unedited | `d5433c53b6c7a38f222d3abfc171219cefe13431997af19d991f9517344b2521` |
| `docs/evaluation/archive/place-code-convention/astra-review-6-after-trim.md` | Astra review after the evidence trim, before stacking on 137 (was astra-review-latest.md) | `5cb1153227bdbbda25339f0e1bbd7c3c05c211155018e6d6b49be46a4f476a0b` |
| `docs/evaluation/archive/place-code-convention/astra-review-stacked-1.md` | Astra review, round 1 on the branch stacked on 137 | `f674170a23e6bc0f4854c68262bf8b38618fa3d9b5c540feab42a4cd244acc02` |
| `docs/evaluation/archive/place-code-convention/note-only-stage/astra-review-1.md` | Astra review, saved unedited | `add2105a7aac3fbac6db7178b1263090e6d37619b1e38af1342f4151e828edfb` |
| `docs/evaluation/archive/place-code-convention/note-only-stage/astra-review-2.md` | Astra review, saved unedited | `561e07534626b4aeda7c8a485e8cc374a2cbff85465a902dacb5d82a33017565` |
| `docs/evaluation/archive/place-code-convention/note-only-stage/astra-review-3.md` | Astra review, saved unedited | `912b972e3e2741fe27dccb6d101d1461b21e1720de069a1136dde37a576fdb9e` |
| `docs/evaluation/archive/place-code-convention/sqlite-merge-trial.txt` | log of the first Mac trial merge with pull request 137 | `799056b6043ddb022cf7b89fb59a14ddd209cc9f2cc3c5752501d0972dd604a4` |
| `docs/evaluation/archive/place-code-convention/sqlite-places-hook.patch` | the two-line call used before this pull request was stacked on 137 | `df9d9d5e13c6810642bacd7a2e973cce6971327f5f10f83bc9dd7e4f6950b06c` |
| `docs/evaluation/archive/place-code-convention/stored-codes-stage/astra-review-1.md` | Astra review, saved unedited | `de14a8a6afcfe42662b56d96a16f76835696c8388b100de747ed77f2c7ab778e` |
| `docs/evaluation/archive/place-code-convention/stored-codes-stage/astra-review-2.md` | Astra review, saved unedited | `57da1cdde69913645ab23cb4e44ef4baeb738b2c45e72cba952f09e131cda069` |
| `docs/evaluation/archive/place-code-convention/stored-codes-stage/astra-review-3.md` | Astra review, saved unedited | `ec460244066a572d9e2e887fb03543840b5ccc1b459e21b302bd073f54057574` |
| `tests/fixtures/mcp/place_codes_outputs_main.json` | full tool list and 47 results written on `main` (4,654 lines); the repository keeps the checksum file of the same name | `e8e02d1865e62b22c12dd70608aae3b3f46944d14d08385fe4de7355ee504988` |

Kept in the repository: this summary, `schema-tokens-vm.json`,
`vm-test-log.txt`, the
manifest with checksums (`docs/provenance/place_codes_manifest.json`) and
the GeoNames rows the codes were built from
(`docs/provenance/place_codes_sources/`, 57 lines). Those rows stay because
GeoNames republishes its files daily, so a new download is not the same
file, and the tests check the codes against them.

## Where each moved file is in history

File is relative to the experiment's original folder `docs/evaluation/draft-place-code-convention/`. Every commit listed is on `main`; read the file with `git show <commit>:<path>`. "Checksum only" means the file was never committed.

| File | Commit | Path in that commit | SHA-256 |
|---|---|---|---|
| `astra-review-1.md` | `fcf21bdeb89809e3d3b7075ac8ded3e3dad040db` | `docs/evaluation/draft-place-code-convention/astra-review-1.md` | `0e0f955aff83d8f401968f4f2a4b8b7c3fa053d23f6a01f45afac39fc0103104` |
| `astra-review-2.md` | `46ecd0ad50e68488b822f6e57c4dd4c581d8ee04` | `docs/evaluation/draft-place-code-convention/astra-review-2.md` | `fdf7e6678dd0cebff28821ce2025d35197abebcdd20140fe060b812291fb88b4` |
| `astra-review-3.md` | `f44b4ec55559085ced3cdb7bcb3cf9666bb30518` | `docs/evaluation/draft-place-code-convention/astra-review-3.md` | `a94b05d08477e07ce64b87a5dc58ae138e0fb32c26ea0c129fbf49ca5383e9b5` |
| `astra-review-4.md` | `8f6310ab82d59508d779f5b9a5d868888269e184` | `docs/evaluation/draft-place-code-convention/astra-review-4.md` | `3ead704eaaa99f26f4f8b8404d2e572a8e8b930a9b1ceac462e925723b17fa13` |
| `astra-review-5.md` | `1f0c201565830d2d2be318bb31c745af95a5cb1d` | `docs/evaluation/draft-place-code-convention/astra-review-5.md` | `d5433c53b6c7a38f222d3abfc171219cefe13431997af19d991f9517344b2521` |
| `astra-review-6-after-trim.md` | `e0b4eb3247865427b9170b8f6178a779d8f6a2ef` | `docs/evaluation/draft-place-code-convention/astra-review-latest.md` | `5cb1153227bdbbda25339f0e1bbd7c3c05c211155018e6d6b49be46a4f476a0b` |
| `astra-review-stacked-1.md` | `5ebca52dd07b41839b416b056312c90bd8d2f8a1` | `docs/evaluation/draft-place-code-convention/astra-review-latest.md` | `f674170a23e6bc0f4854c68262bf8b38618fa3d9b5c540feab42a4cd244acc02` |
| `note-only-stage/astra-review-1.md` | `2504280f0e2d0c723f2bff8d0aa56ffced034518` | `docs/evaluation/draft-place-code-convention/astra-review-1.md` | `add2105a7aac3fbac6db7178b1263090e6d37619b1e38af1342f4151e828edfb` |
| `note-only-stage/astra-review-2.md` | `2504280f0e2d0c723f2bff8d0aa56ffced034518` | `docs/evaluation/draft-place-code-convention/astra-review-2.md` | `561e07534626b4aeda7c8a485e8cc374a2cbff85465a902dacb5d82a33017565` |
| `note-only-stage/astra-review-3.md` | `2504280f0e2d0c723f2bff8d0aa56ffced034518` | `docs/evaluation/draft-place-code-convention/astra-review-3.md` | `912b972e3e2741fe27dccb6d101d1461b21e1720de069a1136dde37a576fdb9e` |
| `sqlite-merge-trial.txt` | `013da4a30571d6c3f155d70a2baa4c66bfefe6d7` | `docs/evaluation/draft-place-code-convention/sqlite-merge-trial.txt` | `799056b6043ddb022cf7b89fb59a14ddd209cc9f2cc3c5752501d0972dd604a4` |
| `sqlite-places-hook.patch` | `013da4a30571d6c3f155d70a2baa4c66bfefe6d7` | `docs/evaluation/draft-place-code-convention/sqlite-places-hook.patch` | `df9d9d5e13c6810642bacd7a2e973cce6971327f5f10f83bc9dd7e4f6950b06c` |
| `stored-codes-stage/astra-review-1.md` | `f093573d22177fab510fcdd8af101c7e617197dd` | `docs/evaluation/draft-place-code-convention/astra-review-1.md` | `de14a8a6afcfe42662b56d96a16f76835696c8388b100de747ed77f2c7ab778e` |
| `stored-codes-stage/astra-review-2.md` | `e66a0265623d069311ce8c8e11cf93a2fca9da2c` | `docs/evaluation/draft-place-code-convention/astra-review-2.md` | `57da1cdde69913645ab23cb4e44ef4baeb738b2c45e72cba952f09e131cda069` |
| `stored-codes-stage/astra-review-3.md` | `c9c535015d656b93e8e84f4b45cbf67556c9e568` | `docs/evaluation/draft-place-code-convention/astra-review-3.md` | `ec460244066a572d9e2e887fb03543840b5ccc1b459e21b302bd073f54057574` |
| `tests/fixtures/mcp/place_codes_outputs_main.json` | `c231ea0aa95c8f6b4618284f063d1c90b19b8d82` | `tests/fixtures/mcp/place_codes_outputs_main.json` | `e8e02d1865e62b22c12dd70608aae3b3f46944d14d08385fe4de7355ee504988` |
