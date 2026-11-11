# Astra review, round 1 (stacked on pull request 137)

Pull request 139, commit `6679baf`. Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 11 November 2026. Output saved unedited.

Found one correctness bug. No files were edited.

**Correctness bug — P2:** The SQLite builder accepts incorrect ISO codes and reports them as valid. At [store_tables.py:310](/Users/matt/Desktop/Capstone/wt-draft-place-code-convention/src/mcp/store_tables.py:310), validation relies on `problems()`, which checks code shapes and country prefixes but not ISO membership or alpha-2/alpha-3 agreement ([place_codes.py:112](/Users/matt/Desktop/Capstone/wt-draft-place-code-convention/src/mcp/place_codes.py:112)). In an in-memory reproduction, changing Madrid’s `country_iso3` to `DEU` and `subdivision_iso` to `ES-ZZZ` produced no validation errors; `_place_codes()` returned both incorrect codes with `stored=True`. Add semantic validation and regression tests. The committed 26 rows themselves do not exhibit this defect.

Exit-criterion verdicts:

1. **MET — All 26 places populated from recorded sources, with reproducible builder and manifest.** Evidence: `data/processed/pilot_locations.csv`, `docs/provenance/place_codes_manifest.json`, saved GeoNames rows, and `scripts/data/build_place_codes.py`. The manifest pins source hashes, ISO inputs and output hashes. Recorded rebuild evidence reports `{"check": "same"}`.

2. **MET — Codes stored; opt-in resolution; structured errors; unchanged off-path output.** The SQLite integration is implemented at `src/mcp/store_tables.py:402`, with real-store coverage in `tests/unit/test_place_codes_sqlite.py`. `test_place_codes_switch.py`, `test_place_codes_no_effect.py` and `tests/mcp/test_place_codes_stdio.py` cover IDs, labels, aliases, refusals and byte-identical comparisons. This verdict covers the stated criterion for the prepared dataset; the invalid-input guard has the correctness bug above.

3. **MET — Validation tests for completeness, validity, uniqueness and distance.** `tests/unit/test_place_codes.py` checks all 26 rows against saved sources, manifest hashes, unique IDs and the 25-km limit. ISO membership has a separate recorded passing `pycountry` check. My read-only run of the resolver and code tests returned **235 passed, 1 skipped, 1 deselected**; the skip was `pycountry`, and the deselected test requires temporary-file writes.

4. **MET — Enterprise scaling README.** `docs/design/place-codes-and-scaling.md` covers gazetteer tiers, resolution, climate-data options, client joins, storage, rollout and tests, with estimates and unverified claims identified.

5. **NOT MET — CI, review and gated merge.** The committed VM log records **1664 passed, 1 skipped** at `b48c485`, but it is not evidence of the current PR’s CI status. GitHub authentication failed, so I could not verify that status. Merge remains outstanding. Also reconcile the criterion’s **“after Campaign 2”** with the body’s **Campaign 1** gate; the literal criterion requires Campaign 2.

6. **NOT MET — Designated verifier.** No completed verification by `@Bdamarla26` is supplied; `docs/design/place-codes-and-scaling.md:7` explicitly says independent verification is not yet done.

NOT DONE
