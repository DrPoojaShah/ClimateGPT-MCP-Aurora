# Astra review, round 1 (place codes scope)

Pull request 139, commit `83f3fa3`. Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 10 November 2026. Output saved unedited.

Reviewed `83f3fa3`; no files edited. I confirmed 26 populated rows, no reported validation problems for the committed data, and matching manifest output hashes. Full tests were not rerun. GitHub authentication failed for the active school account, so current CI and review status remain unverified.

| Exit criterion | Verdict | Evidence / exactly what is missing |
|---|---|---|
| Codes populated for all 26 places from recorded sources, reproducible script and manifest | **MET** | `data/processed/pilot_locations.csv:2` contains the 26 coded rows; source extracts and hashes are recorded in `docs/provenance/place_codes_manifest.json:4`. Builder: `scripts/data/build_place_codes.py:274`. Recorded successful rebuild and `--check`: `docs/evaluation/draft-place-code-convention/README.md:11`. Reproducibility caveat below. |
| Codes stored in place list **and SQLite `places` table**; no tool reads them; byte-identical results tested | **NOT MET** | CSV storage and nonregression tests exist (`tests/unit/test_place_codes_no_effect.py:51`, `:64`, `:89`). However, the actual store integration is absent from this branch. The hook exists only as `docs/evaluation/draft-place-code-convention/sqlite-places-hook.patch:9`; the real-store test skips without PR 137 (`tests/unit/test_place_codes_sqlite.py:156`). A successful trial with an additional patch does not complete the submitted implementation. |
| Validation tests: codes present and valid, unique IDs, distance limit | **MET** | `tests/unit/test_place_codes.py:45`, `:57`, `:72`, `:83`, `:89`, and `:200` cover completeness, shapes, distances, uniqueness, source agreement and ISO existence. The separate ISO test pass is recorded in the evidence README. Validator defects below remain. |
| Enterprise scaling README | **MET** | `docs/design/place-codes-and-scaling.md` covers gazetteer import (§3), resolution (§4), data options (§5), client joins (§6), and rollout/tests/measures (§7). |
| Unit tests passing in CI; PR reviewed and merged after Campaign 1 | **NOT MET** | VM results are recorded at `docs/evaluation/draft-place-code-convention/README.md:21`, but current-head CI could not be verified. Missing: verified passing CI for the reviewed head, evidence of Campaign 1 completion, and the required subsequent review/merge. |
| Verifier: @bdamarla / @Bdamarla26 | **NOT MET** | Assignment is documented, but completed independent verification is explicitly absent (`docs/design/place-codes-and-scaling.md:6`). Missing the designated verifier’s sign-off. |

Correctness bugs:

- **Invalid numeric data passes validation — `src/mcp/place_codes.py:127–140`.** Reproduced: replacing either `distance_to_store_point_km` or `query_lat` with `"nan"` makes `problems()` return `[]`. NaN comparisons bypass both distance checks, allowing invalid data through `add_to_places_table()`. Require finite coordinates/distances and validate query-coordinate ranges.
- **Recorded ISO inputs are not enforced on rebuild — `scripts/data/build_place_codes.py:396–410`.** Only GeoNames source hashes are checked. The recorded `pycountry` database hash/version and crosswalk hash are not checked before rebuilding and replacing the manifest. A changed ISO installation or crosswalk can silently produce different codes under the documented reproducible-rebuild command. Validate these inputs or require an explicit input-update mode.
- **Proximity is incorrectly recorded as containment — `scripts/data/build_place_codes.py:246`.** Every qualified label receives `codes=containing_city`, although matching establishes only name, state/country and distance within 25 km. No boundary containment is checked. Record a label-city association/proximity relationship, or supply containment evidence.

NOT DONE
