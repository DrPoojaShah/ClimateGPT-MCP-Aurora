# Astra review, latest (round 6, after the evidence trim)

Pull request 139, commit `a7db22e`. Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 11 November 2026. Output saved unedited.

Reviewed local HEAD `a7db22e`. No files edited.

| Exit criterion | Verdict | Evidence or missing work |
|---|---|---|
| 1. All 26 places coded from recorded sources; reproducible builder and manifest | **MET** | `data/processed/pilot_locations.csv:2`; source metadata and output hashes in `docs/provenance/place_codes_manifest.json:4`; builder at `scripts/data/build_place_codes.py:288`, input verification at `:445`. Local source-row and checksum tests passed. Successful rebuild recorded in `docs/evaluation/draft-place-code-convention/README.md:11`. |
| 2. Codes in place list **and SQLite table**; gated resolution, structured errors, byte-identical results | **NOT MET** | **Actual SQLite integration is missing.** `src/mcp/store_tables.py` is absent; the builder call exists only in `docs/evaluation/draft-place-code-convention/sqlite-places-hook.patch:14`. The real-store test skips at `tests/unit/test_place_codes_sqlite.py:156`. A patched trial merge does not satisfy implementation on this branch. Other portions have coverage in `tests/unit/test_place_codes_switch.py:74`, `:175`, `:197`, `:206`, `:250`, `:286` and `:310`. |
| 3. Validation: codes present and valid, unique IDs, distance limit | **MET** | `tests/unit/test_place_codes.py:45`, `:57`, `:72`, `:83`, `:89` and `:170`; these checks passed locally. ISO existence test at `:212` has a separate successful run recorded in the evidence README at `:14`. |
| 4. Enterprise scaling README | **MET** | `docs/design/place-codes-and-scaling.md:193`, `:310`, `:352`, `:389`, `:405` and `:413` cover gazetteer, resolution, data options, storage, client joins, rollout and tests. |
| 5. Unit tests passing in CI; reviewed and merged after Campaign 1 | **NOT MET** | `docs/evaluation/draft-place-code-convention/vm-test-log.txt:1` records 1,556 passed at `0a65851`, not the reviewed HEAD. Current-head CI success remains unverified because GitHub authentication failed. Campaign 1 completion and the required subsequent review/merge are not established. |
| 6. Designated verifier @bdamarla / @Bdamarla26 | **NOT MET** | Missing the designated verifier’s sign-off; explicitly pending in `docs/design/place-codes-and-scaling.md:6`. This review does not substitute for it. |

**Correctness bugs:** No additional runtime correctness bugs found in the inspected implementation and focused checks. The missing SQLite integration remains a blocking functional gap.

Local verification: **235 passed, 1 skipped, 1 deselected**. `pycountry` is unavailable, so its ISO test skipped and the rebuild check could not complete. The temporary-file test was deselected for this read-only review; the full suite was not rerun.

NOT DONE
