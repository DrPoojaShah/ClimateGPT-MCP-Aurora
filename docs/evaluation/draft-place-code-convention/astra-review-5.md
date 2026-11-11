# Astra review, round 5 (codes used behind the setting)

Pull request 139, commit `fca451d`. Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 11 November 2026. Output saved unedited.

Reviewed local HEAD `fca451d` and the supplied diff. No files edited.

| Exit criterion | Verdict | Evidence or missing work |
|---|---|---|
| 1. Codes populated for all 26 places from recorded sources; reproducible builder and manifest | **MET** | `data/processed/pilot_locations.csv:2`; sources and checksums in `docs/provenance/place_codes_manifest.json:4`; builder at `scripts/data/build_place_codes.py:288`, input enforcement at `:445`. Locally confirmed 26 valid rows and matching output hashes. Successful rebuild recorded in `docs/evaluation/draft-place-code-convention/README.md:11`. |
| 2. Codes in place list **and SQLite table**; gated resolution, structured errors, byte-identical behavior | **NOT MET** | **Missing actual SQLite integration:** `src/mcp/store_tables.py` is absent. The call exists only in `docs/evaluation/draft-place-code-convention/sqlite-places-hook.patch:9`; the real-store test skips at `tests/unit/test_place_codes_sqlite.py:156`. The patched trial does not implement storage in this branch. Resolution and equivalence coverage exists at `tests/unit/test_place_codes_switch.py:74`, `:168`, `:190`, `:243`, `:279`, and `:303`. |
| 3. Validation tests: codes present and valid, unique IDs, distance limit | **MET** | `tests/unit/test_place_codes.py:45`, `:57`, `:72`, `:83`, `:89`, and `:170`. ISO existence check at `:212`, with its separate successful run recorded in the evidence README at `:14`. |
| 4. Enterprise scaling README | **MET** | `docs/design/place-codes-and-scaling.md`, sections 2–7, covers gazetteer, resolution tool, data options, storage, client joins, rollout and tests. |
| 5. Unit tests passing in CI; reviewed and merged after Campaign 1 | **NOT MET** | Recorded VM results cover `4a5677b` (`docs/evaluation/draft-place-code-convention/README.md:20`). Missing independently verified passing CI for the reviewed head, evidence of Campaign 1 completion, and completed review/merge after that gate. GitHub authentication failed; cmux access was denied. |
| 6. Verifier: @bdamarla / @Bdamarla26 | **NOT MET** | Assignment exists, but independent verification remains explicitly pending at `docs/design/place-codes-and-scaling.md:6`. Missing the designated verifier’s sign-off. |

**Correctness bugs:** No additional runtime correctness bugs found. The earlier contradictory-qualifier, non-Latin-text, bracket-disambiguation and decomposed-accent defects are fixed in the cases checked. The SQLite integration gap remains blocking under criterion 2.

Local focused tests: **235 passed, 1 skipped, 1 deselected**. The ISO test skipped because `pycountry` is unavailable; that also prevented `--check` from completing. Full-suite and Aurora results were not independently rerun.

NOT DONE
