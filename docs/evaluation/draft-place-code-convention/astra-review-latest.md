# Astra review, latest (round 2, stacked on pull request 137)

Pull request 139, commit `7d9d0b3`. Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 11 November 2026. Output saved unedited.

Reviewed `7d9d0b3` without editing anything. **No new correctness bugs confirmed.** The previous ISO-validation defect is addressed by `area_problems()` and regression tests for incorrect country/subdivision codes.

1. **MET — Codes for all 26 places, recorded sources, reproducible builder and manifest.** Evidence: `data/processed/pilot_locations.csv:1`, `scripts/data/build_place_codes.py:290`, and `docs/provenance/place_codes_manifest.json`. Tests verify the saved GeoNames rows and output hashes. Recorded rebuild evidence reports `{"check": "same"}`.

2. **MET — SQLite storage, opt-in resolution, structured errors and byte-identical results.** `src/mcp/store_tables.py:408` loads and inserts the eleven code columns; `tests/unit/test_place_codes_sqlite.py:81` checks the real built table. `src/mcp/server.py:108` defaults the setting off. `test_place_codes_switch.py`, `test_place_codes_no_effect.py` and `tests/mcp/test_place_codes_stdio.py` cover IDs, labels, aliases, refusals, unchanged schemas/descriptions, and result equality. The committed VM log records passing coverage on the implementation commit.

3. **MET — Completeness, validity, uniqueness and distance tests.** `tests/unit/test_place_codes.py:46` onward checks all 26 records, saved-source agreement, unique IDs and the 25-km limit. My read-only run of the code/resolver tests produced **238 passed, 2 skipped, 1 deselected**. The skips require `pycountry`; the deselected test requires temporary-file access. Separate passing ISO checks are recorded in the evidence.

4. **MET — Enterprise scaling README.** `docs/design/place-codes-and-scaling.md` covers gazetteer tiers, resolution, climate-data options, storage, client joins, rollout and tests. Estimates and unverified claims are explicitly identified.

5. **NOT MET — Passing CI and review/merge after Campaign 2.** `docs/evaluation/draft-place-code-convention/vm-test-log.txt:1` records **1672 passed, 2 skipped** at `d954898`, but does not establish the current PR’s `team-aurora/local-ci` status. GitHub authentication failed, and sandbox restrictions blocked Aurora access through cmux. Current successful CI evidence, completion of the Campaign 2 gate, and merge after #137 remain unverified/outstanding. Also reconcile the README’s Campaign 1 language (`docs/design/place-codes-and-scaling.md:118`) with the explicit Campaign 2 gate.

6. **NOT MET — Designated verifier.** No completed verification by `@Bdamarla26` is supplied; `docs/design/place-codes-and-scaling.md:7` explicitly says it is not yet done.

I could not independently rerun the full store/stdio suite under the read-only sandbox, or reproduce the build locally because `pycountry` is unavailable. Those verdicts rely on inspected tests and committed execution evidence.

NOT DONE
