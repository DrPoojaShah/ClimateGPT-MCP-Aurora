# Astra review, round 2

Pull request 139, commit `57db29e`. Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 10 November 2026. Output saved unedited.

Update, 10 November 2026: where this review says the verifier is "to be assigned" or not assigned, the verifier has since been named: Bhuvan Damarla (YouTrack `bdamarla`, GitHub `Bdamarla26`). Independent verification is not yet done. The review text below is unchanged.

Reviewed commit `57db29e`. Only the two documentation files changed; no files were edited during this review.

| Exit criterion | Verdict | Evidence or missing work |
|---|---|---|
| 1. Committed design note covering handling, failures, options, recommendation and decision | **MET** | `docs/design/place-code-convention.md`: decision at line 9, recommendation at 14, current handling at 19, failures at 43, and options at 73. Committed in the reviewed branch. |
| 2. If needed: codes, stable IDs, old labels and aliases | **MET — conditional exemption** | The explicit “not needed” decision at line 9 makes this implementation conditional requirement inapplicable. No IDs or aliases were implemented; its checkbox should remain unticked as instructed. |
| 3. If needed: structured ambiguity/unknown-name errors listing candidates | **MET — conditional exemption** | Same decision at line 9. Lines 103–107 correctly distinguish current rejection from future candidate matching. |
| 4. If needed: complete resolution tests and benchmark nonregression | **MET — conditional exemption** | Same decision at line 9; no runtime behavior changes. This verdict does not claim the prospective tests exist. |
| 5. Adding-place documentation; unit tests passing in CI; review and merge after Campaign 1 | **NOT MET** | Adding-place instructions exist at lines 140–155, including prospective codes. The body reports passing CI and 1,214 VM tests, but I could not independently verify head-specific CI because GitHub authentication failed. Campaign 1 completion and review/merge after completion remain unverified; merge is explicitly pending. |
| 6. Verifier | **NOT MET** | The body still says “to be assigned.” No designated verifier’s completed sign-off is supplied. The recorded Astra review concerns earlier commit `229b629`. |

Correctness findings:

- **Minor documentation error — `docs/design/place-code-convention.md:92–94`:** `XX-YYY` suggests a fixed three-character subdivision suffix, contradicting the note’s own `US-VA` and `ES-MD` examples. ISO 3166-2 uses a country alpha-2 prefix followed by a suffix of **up to three characters**. State the variable-length format explicitly. [ISO specification overview](https://www.iso.org/iso-3166-country-codes.html)
- **No newly introduced runtime bugs found.** The diff is documentation-only. I confirmed byte-identical rosters with 26 unique labels, and schema rejection in `src/mcp/server.py:182–189`. The previous review’s two findings are addressed by the split rejection table and corrected candidate-resolution explanation.

Tests were not rerun; reported CI/VM results remain supplied evidence rather than independently observed results.

NOT DONE
