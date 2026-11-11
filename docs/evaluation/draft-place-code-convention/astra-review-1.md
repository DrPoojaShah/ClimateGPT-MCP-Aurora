# Astra review, round 1 (codes used behind the setting)

Pull request 139, commit `fb4930b`. Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 11 November 2026. Output saved unedited.

Reviewed local head `fb4930b` and the supplied diff. No files edited. Locally confirmed 26 rows, no reported validation problems, and matching manifest output hashes. Full tests were not rerun. GitHub authentication failed for the active school account, so current CI and review status remain unverified.

| Exit criterion | Verdict | Evidence or missing work |
|---|---|---|
| 1. Codes populated for all 26 places from recorded sources; reproducible script and manifest | **MET** | `data/processed/pilot_locations.csv:2` contains the coded rows. Sources and hashes: `docs/provenance/place_codes_manifest.json:4`. Builder and input checks: `scripts/data/build_place_codes.py:288` and `:428`. Successful rebuild evidence: `docs/evaluation/draft-place-code-convention/README.md:11`. |
| 2. Codes in place list **and SQLite table**; gated ID/label/alias resolution; structured refusals; byte-identical off behavior | **NOT MET** | **Actual SQLite integration is missing:** the hook exists only in `docs/evaluation/draft-place-code-convention/sqlite-places-hook.patch:9`; `src/mcp/store_tables.py` is absent, and the integration test skips at `tests/unit/test_place_codes_sqlite.py:156`. Resolution also silently discards meaningful qualifiers, as reproduced below. Byte-equivalence coverage exists at `tests/unit/test_place_codes_switch.py:74`, `:168`, `:190`, `:303` and `tests/unit/test_place_codes_no_effect.py:57`. |
| 3. Validation tests: completeness, validity, unique IDs, distance limit | **MET** | `tests/unit/test_place_codes.py:45`, `:57`, `:72`, `:83`, `:89`, `:170`, and `:212` cover these requirements. The separate successful `pycountry` check is recorded in the evidence README at `:14`. |
| 4. Enterprise scaling README | **MET** | `docs/design/place-codes-and-scaling.md`, sections 2–7, covers the gazetteer, resolution tool, climate-data options, store, client joins, rollout and tests. |
| 5. Unit tests passing in CI; reviewed and merged after Campaign 1 | **NOT MET** | VM results for `d989cd4` are recorded at `docs/evaluation/draft-place-code-convention/README.md:20`, but these do not establish current-head CI. Missing verified passing `team-aurora/local-ci` status for the reviewed head, Campaign 1 completion evidence, and subsequent completed review/merge. |
| 6. Verifier: @bdamarla / @Bdamarla26 | **NOT MET** | The verifier is assigned, but independent verification is explicitly pending at `docs/design/place-codes-and-scaling.md:6`. Missing the designated verifier’s sign-off. |

**Correctness bug:**

- **Meaningful location qualifiers are silently discarded — `src/mcp/place_resolver.py:270`.** The resolver removes every parenthesized substring before matching. Locally reproduced: `Madrid (Germany)` resolves to **Madrid, Spain**, `Bristol (Tennessee)` resolves to **Bristol, VA**, and `Fairfax, VA (not GMU)` resolves to **Fairfax, VA (GMU)**. With the setting on, these yield another location’s data instead of a structured refusal. Preserve and validate qualifiers; only explicitly supported label qualifiers should be accepted. Add regression tests for contradictory and unknown parenthetical regions.

NOT DONE
