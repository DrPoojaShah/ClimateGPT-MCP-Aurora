# Astra review, round 4 (codes used behind the setting)

Pull request 139, commit `0b7eb4f`. Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 11 November 2026. Output saved unedited.

Reviewed local HEAD `0b7eb4f` and the supplied diff. No files edited. Locally confirmed 26 rows, no validation errors, and matching manifest output hashes. Full tests were not rerun. GitHub authentication failed for the active school account, so current CI and review status remain unverified.

| Exit criterion | Verdict | Evidence or missing work |
|---|---|---|
| 1. Codes for all 26 places from recorded sources; reproducible builder and manifest | **MET** | `data/processed/pilot_locations.csv:2`; source metadata and hashes at `docs/provenance/place_codes_manifest.json:4`; builder at `scripts/data/build_place_codes.py:288`, recorded-input enforcement at `:428`. Successful rebuild recorded in `docs/evaluation/draft-place-code-convention/README.md:11`. |
| 2. Codes in place list **and SQLite table**; gated resolution, structured errors, byte-identical behavior | **NOT MET** | **Actual SQLite integration is missing.** `src/mcp/store_tables.py` is absent; the call exists only in `docs/evaluation/draft-place-code-convention/sqlite-places-hook.patch:9`. The real-store test skips at `tests/unit/test_place_codes_sqlite.py:156`. The patched trial proves feasibility, not integration in this branch. Off-mode equivalence is covered at `tests/unit/test_place_codes_switch.py:74`; ID/name/label equivalence at `:168`, `:190`, `:279`, and `:303`. |
| 3. Validation tests: codes present and valid, unique IDs, distance limit | **MET** | `tests/unit/test_place_codes.py:45`, `:57`, `:72`, `:83`, `:89`, `:170`, and `:212` cover completeness, formats, distances, uniqueness, source agreement, invalid numbers and ISO existence. Separate successful `pycountry` validation is recorded in the evidence README at `:14`. |
| 4. Enterprise scaling README | **MET** | `docs/design/place-codes-and-scaling.md`, sections 2–7, covers gazetteer, resolution tool, data options, storage, client joins, rollout and tests. |
| 5. Unit tests passing in CI; reviewed and merged after Campaign 1 | **NOT MET** | VM results for `06b7e6d` are recorded at `docs/evaluation/draft-place-code-convention/README.md:20`. Missing verified passing `team-aurora/local-ci` status for the reviewed head, Campaign 1 completion evidence, and completed review/merge after that gate. |
| 6. Verifier: @bdamarla / @Bdamarla26 | **NOT MET** | Assignment exists, but independent verification is explicitly pending at `docs/design/place-codes-and-scaling.md:6`. Missing the designated verifier’s sign-off. |

Correctness bug:

- **Canonically equivalent accented names are rejected (P2)** — `src/mcp/place_resolver.py:47` and `:287`. `UNREADABLE` rejects Unicode combining marks before normalization can remove accents. Locally reproduced: precomposed `Reykjavík` resolves, but decomposed `Reykjavi\u0301k` returns `unknown`. Normalize Unicode before the unreadable-character check, or permit combining marks; add a regression test for both representations.

The previous `Washington (Germany)` and `Virginia (Germany)` classification defects are fixed: both now return `unknown`.

NOT DONE
