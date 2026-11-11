# Astra review, round 3 (codes used behind the setting)

Pull request 139, commit `2700dac`. Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 11 November 2026. Output saved unedited.

Reviewed local HEAD `2700dac` and the supplied diff. No files edited. Locally confirmed 26 rows, no validator errors, and matching manifest output hashes. Full tests were not rerun. GitHub authentication failed; cmux access was denied, preventing independent CI/VM verification.

| Exit criterion | Verdict | Evidence or missing work |
|---|---|---|
| 1. Codes populated for all 26 places from recorded sources, with reproducible builder and manifest | **MET** | `data/processed/pilot_locations.csv:2`; recorded sources and hashes in `docs/provenance/place_codes_manifest.json:4`; builder at `scripts/data/build_place_codes.py:288`, with recorded-input enforcement at `:428`. Successful rebuild evidence: `docs/evaluation/draft-place-code-convention/README.md:11`. |
| 2. Codes in place list **and SQLite table**; gated resolution, structured errors, byte-identical behavior | **NOT MET** | **Actual SQLite integration remains missing.** `src/mcp/store_tables.py` is absent; the hook exists only in `docs/evaluation/draft-place-code-convention/sqlite-places-hook.patch:9`. The real-store test skips at `tests/unit/test_place_codes_sqlite.py:156`. The patched trial establishes feasibility, not completed integration. Gated resolution and equivalence tests exist in `tests/unit/test_place_codes_switch.py:74`, `:168`, `:190`, `:279`, and `:303`; the remaining error-classification bug is below. |
| 3. Validation tests: every code present and valid, IDs unique, distance limit | **MET** | `tests/unit/test_place_codes.py:45`, `:57`, `:72`, `:83`, `:89`, `:170`, and `:212` cover completeness, formats, distance, uniqueness, source agreement, invalid numbers and ISO existence. Separate successful `pycountry` validation is recorded in the evidence README at `:14`. |
| 4. Enterprise scaling README | **MET** | `docs/design/place-codes-and-scaling.md`, sections 2–7, covers gazetteer, resolution tool, data options, store, client joins, rollout and tests. |
| 5. Unit tests passing in CI; reviewed and merged after Campaign 1 | **NOT MET** | VM results for `45574fe` are recorded at `docs/evaluation/draft-place-code-convention/README.md:20`. Missing verified passing `team-aurora/local-ci` evidence for the reviewed head, confirmation of Campaign 1 completion, and completed review/merge after that gate. |
| 6. Verifier: @bdamarla / @Bdamarla26 | **NOT MET** | Assignment is present, but independent verification is explicitly pending at `docs/design/place-codes-and-scaling.md:6`. Missing the designated verifier’s sign-off. |

**Correctness bug — contradictory bracket qualifiers produce incorrect error kinds and candidates (P2).** At `src/mcp/place_resolver.py:311`, when qualifiers eliminate every candidate, the resolver rethrows the original ambiguity instead of returning `unknown`. Locally reproduced: `Washington (Germany)` returns `ambiguous` with Washington, DC and Washington state, while `Washington, Germany` correctly returns `unknown`. At `:284`, area errors bypass qualifier validation altogether: `Virginia (Germany)` reports Virginia as a matching area. No data is returned, but these responses contradict the “every word must fit” contract and suggest candidates excluded by the query. Validate qualifiers for area candidates too, and return `unknown` when none survives; update tests that currently assert the incorrect ambiguity.

NOT DONE
