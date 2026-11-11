# Astra review, round 2 (codes used behind the setting)

Pull request 139, commit `630d019`. Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 11 November 2026. Output saved unedited.

Reviewed local HEAD `630d019` and the supplied diff. No files edited. I confirmed 26 rows, no validator errors, and matching manifest output hashes. Full tests were not rerun. GitHub authentication failed for the active school account, so current CI and review status could not be independently verified.

| Exit criterion | Verdict | Evidence or exactly what is missing |
|---|---|---|
| 1. All 26 places have codes from recorded sources, with reproducible builder and manifest | **MET** | `data/processed/pilot_locations.csv:2`; source metadata and hashes at `docs/provenance/place_codes_manifest.json:4`; builder at `scripts/data/build_place_codes.py:288`, with recorded-input checks at `:428`. Successful rebuild evidence: `docs/evaluation/draft-place-code-convention/README.md:11`. |
| 2. Codes in the place list **and SQLite table**; gated resolution and structured errors; byte-identical results | **NOT MET** | Actual SQLite integration remains absent: the call exists only in `docs/evaluation/draft-place-code-convention/sqlite-places-hook.patch:9`; the real-store test skips at `tests/unit/test_place_codes_sqlite.py:156`. The patched trial does not complete this branch’s integration. Resolution also has the bugs below. Off-mode equivalence is covered at `tests/unit/test_place_codes_switch.py:74`; on-mode equivalence at `:168`, `:190`, `:279`, and `:303`. |
| 3. Validation tests: codes present and valid, IDs unique, distance limit | **MET** | `tests/unit/test_place_codes.py:45`, `:57`, `:72`, `:83`, `:89`, `:170`, and `:212` cover completeness, formats, distances, uniqueness, source agreement, invalid numbers and ISO existence. Separate successful `pycountry` validation is recorded at `docs/evaluation/draft-place-code-convention/README.md:14`. |
| 4. Enterprise scaling README | **MET** | `docs/design/place-codes-and-scaling.md`, sections 2–7, covers gazetteer, resolution tool, data options, store, client joins, rollout and tests. |
| 5. Unit tests passing in CI; reviewed and merged after Campaign 1 | **NOT MET** | VM results for `ceea236` are recorded at `docs/evaluation/draft-place-code-convention/README.md:20`. Missing verified passing `team-aurora/local-ci` status for the reviewed head, evidence of Campaign 1 completion, and completed review/merge after that gate. |
| 6. Verifier: @bdamarla / @Bdamarla26 | **NOT MET** | Assignment exists, but independent verification is explicitly pending at `docs/design/place-codes-and-scaling.md:6`. Missing the designated verifier’s sign-off. |

Correctness bugs:

- **Non-Latin words are silently discarded — `src/mcp/place_resolver.py:57`.** Locally reproduced: `Madrid 德国` and `Madrid, Spain 德国` both resolve to **Madrid, Spain**. The ASCII-only normalization removes the additional text entirely, violating the requirement that every word fit the place. Preserve those characters for matching or reject unsupported text instead of deleting it.
- **Parenthetical qualifiers cannot disambiguate — `src/mcp/place_resolver.py:279`.** Locally reproduced: `Washington (DC)` returns `ambiguous`, although `Washington, DC` resolves. The unqualified name raises before the qualifier is considered. Filter candidates using the qualifiers before deciding ambiguity; add tests for `Washington (DC)` and same-name cities such as `Paris (France)`.

The previous contradictory-parentheses examples, `Madrid (Germany)` and `Fairfax, VA (not GMU)`, now correctly return `unknown`.

NOT DONE
