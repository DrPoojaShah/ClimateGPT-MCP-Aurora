# Astra review, round 1

Pull request 139, commit `229b629`. Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 10 November 2026. Output saved unedited.

Update, 10 November 2026: where this review says the verifier is "to be assigned" or not assigned, the verifier has since been named: Bhuvan Damarla (YouTrack `bdamarla`, GitHub `Bdamarla26`). Independent verification is not yet done. The review text below is unchanged.

The note is committed as `229b629`. No files were edited. GitHub authentication failed, so current CI, requested reviewers, and Campaign 1 completion could not be verified.

| Exit criterion | Verdict | Evidence or missing work |
|---|---|---|
| 1. Committed design note covering handling, failures, options, recommendation and decision | **MET** | `docs/design/place-code-convention.md:9` gives the decision; handling at :19, failures at :43, options at :72, recommendation at :14. Accuracy issues are listed below. |
| 2. If needed: codes, stable IDs, labels and aliases | **MET — conditional exemption** | The explicit “not needed” decision at :9 makes implementation unnecessary under the supplied criterion. This does not mean IDs or aliases were implemented. |
| 3. If needed: structured ambiguity/unknown-name errors | **MET — conditional exemption** | Same decision at :9. Candidate-resolution behavior is not required for this change. |
| 4. If needed: comprehensive resolution tests and benchmark regression checks | **MET — conditional exemption** | Same decision at :9; this commit changes only documentation. |
| 5. Adding-place documentation; unit tests passing in CI; review and merge after Campaign 1 | **NOT MET** | Instructions exist at :133–148, including prospective code fields. Missing: passing CI evidence for this commit and evidence of review/merge after Campaign 1. The supplied Verification section is still pending. |
| 6. Verifier | **NOT MET** | No verifier is assigned and no independent verification is recorded. |

Correctness findings:

- **Misleading rejection metric — `docs/design/place-code-convention.md:48–60,106–107`.** The table defines its metric as rejected place labels but reports zero for November 3. That run contains four rejected `Virginia bounding box` place arguments, confirmed in the cited JSON at lines 3874, 3892, 3910 and 3928. The note acknowledges these separately, but must explicitly label the zero metric as *naming errors excluding area-as-place errors*, or report four total rejections.
- **Overstated candidate-resolution behavior — `docs/design/place-code-convention.md:98–102`.** Rule 5 promises matching candidates and then says it is already implemented. `src/mcp/server.py:182–189` instead rejects invalid enum values with a schema-validation message containing the allowed roster. Returning all allowed labels is not identifying matching candidates. Describe current rejection behavior separately from the future candidate-search requirement.

No runtime code changes or newly introduced runtime bugs were found. The two rosters are byte-identical, with 26 unique labels.

NOT DONE
