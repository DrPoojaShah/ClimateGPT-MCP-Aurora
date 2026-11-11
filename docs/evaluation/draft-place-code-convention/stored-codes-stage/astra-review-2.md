# Astra review, round 2 (place codes scope)

Pull request 139, commit `a32c3f9`. Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 10 November 2026. Output saved unedited.

Reviewed `a32c3f9`; no files edited. Locally confirmed 26 rows, no validator errors, and matching manifest output hashes. Full tests were not rerun; `--check` could not complete because this Python environment lacks `pycountry`. GitHub authentication failed, so live CI and review status remain unverified.

| Exit criterion | Verdict | Evidence or missing work |
|---|---|---|
| Codes populated for all 26 places from recorded sources, reproducible builder and manifest | **MET** | `data/processed/pilot_locations.csv:2`; source records and hashes in `docs/provenance/place_codes_manifest.json:4`; builder at `scripts/data/build_place_codes.py:280`, including recorded ISO-input enforcement at `:398`. Successful rebuild and `--check` are recorded in `docs/evaluation/draft-place-code-convention/README.md:11`. |
| Codes stored in the place list **and SQLite `places` table**; no tool reads them; byte-identical results proven | **NOT MET** | CSV and nonregression coverage exist: `tests/unit/test_place_codes_no_effect.py:51`, `:64`, `:89`, `:107`. **Missing actual store-builder integration:** the call exists only in `docs/evaluation/draft-place-code-convention/sqlite-places-hook.patch:9`; the real-store test skips without PR 137 (`tests/unit/test_place_codes_sqlite.py:156`). The documented deferral and patched trial demonstrate readiness, not completed table storage. |
| Validation tests: codes present and valid, IDs unique, distance limit | **MET** | `tests/unit/test_place_codes.py:45`, `:57`, `:72`, `:83`, `:89`, `:170`, `:212` cover completeness, shapes, distances, uniqueness, source agreement, invalid numeric inputs and ISO existence. Separate successful ISO validation is recorded in the evidence README at `:14`. |
| Enterprise scaling README | **MET** | `docs/design/place-codes-and-scaling.md` covers gazetteer import (§3), resolution tool (§4), climate-data options (§5), client joins (§6), and rollout with tests and measures (§7). |
| Unit tests passing in CI; PR reviewed and merged after Campaign 1 | **NOT MET** | VM results for `86b33ef` are recorded in `docs/evaluation/draft-place-code-convention/README.md:20`; the subsequent commit changes only that evidence document. Missing independently verified passing CI for the PR head, evidence of Campaign 1 completion, and completed review/merge after that gate. |
| Verifier: @bdamarla / @Bdamarla26 | **NOT MET** | The verifier is named, but completed independent verification is explicitly absent at `docs/design/place-codes-and-scaling.md:6`. Missing Bhuvan’s sign-off. |

Correctness bug:

- **`--check --download` writes files despite the “write nothing” contract.** `scripts/data/build_place_codes.py:436` calls `download()` before checking `args.check` at `:468`. `download()` overwrites the recorded source files at `:126`. This combination can replace the reproducible inputs while leaving the old manifest intact. Reject this flag combination or compare downloads without replacing the recorded files.

The earlier nonfinite-number, ISO-input enforcement and containment-claim defects are corrected in the supplied implementation.

NOT DONE
