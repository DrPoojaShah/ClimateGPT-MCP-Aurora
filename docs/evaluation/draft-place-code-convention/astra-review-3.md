# Astra review, round 3 (place codes scope)

Pull request 139, commit `9375b7c`. Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 10 November 2026. Output saved unedited.

Reviewed `9375b7c`; no files edited. Locally confirmed 26 rows, no validator errors, and matching manifest output hashes. Full tests were not rerun. `--check` could not complete because this environment lacks `pycountry`; GitHub authentication failed, preventing verification of current CI and review status.

| Exit criterion | Verdict | Evidence / missing work |
|---|---|---|
| Codes populated for all 26 places from recorded sources, with reproducible builder and manifest | **MET** | `data/processed/pilot_locations.csv:2`; source metadata and output hashes in `docs/provenance/place_codes_manifest.json:4`; builder and input enforcement in `scripts/data/build_place_codes.py:280` and `:398`. Successful rebuild is recorded in `docs/evaluation/draft-place-code-convention/README.md:11`. |
| Codes stored in place list **and SQLite table**; no tool reads them; byte-identical results tested | **NOT MET** | CSV storage and nonregression tests exist (`tests/unit/test_place_codes_no_effect.py:51`, `:64`, `:89`). **Missing actual store-builder integration:** the call exists only in `docs/evaluation/draft-place-code-convention/sqlite-places-hook.patch:9`; the real-store test skips at `tests/unit/test_place_codes_sqlite.py:156`. The documented deferral and patched trial establish readiness, not completed table storage. |
| Validation tests: codes present and valid, unique IDs, distance limit | **MET** | `tests/unit/test_place_codes.py:45`, `:57`, `:72`, `:83`, `:89`, `:170`, and `:212` cover completeness, formats, distances, uniqueness, source agreement, numeric validity and ISO existence. Separate ISO-test success is recorded at `docs/evaluation/draft-place-code-convention/README.md:14`. |
| Enterprise scaling README | **MET** | `docs/design/place-codes-and-scaling.md`, sections 3–7, covers gazetteer import, resolution, climate-data options, client joins, rollout, tests and measures. |
| Unit tests passing in CI; PR reviewed and merged after Campaign 1 | **NOT MET** | VM test results are recorded at `docs/evaluation/draft-place-code-convention/README.md:20`. Missing verified passing CI for the reviewed head, evidence of Campaign 1 completion, and completed review/merge after that gate. |
| Verifier: @bdamarla / @Bdamarla26 | **NOT MET** | Assignment exists, but independent verification is explicitly pending at `docs/design/place-codes-and-scaling.md:6`. Missing the designated verifier’s sign-off. |

**Correctness bugs:** No additional correctness bugs found in the reviewed implementation. The previously reported nonfinite-number, ISO-input enforcement, containment wording, and `--check --download` defects are addressed. The remaining SQLite integration gap is recorded under criterion 2.

NOT DONE
