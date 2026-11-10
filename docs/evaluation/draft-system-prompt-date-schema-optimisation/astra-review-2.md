# Astra review, round 2 (PR #138 at bfd53f5)

Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 10 November 2026. Unedited output.

The PR is **not complete**. The live comparison remains missing independently of verifier assignment and merge. Review was read-only; I inspected code and stored evidence but did not rerun tests.

**Exit criteria**

1. **MET — Run date, both tool families and evidence settings, under the documented opt-in scope.** `scripts/integration/climategpt_mcp_nl.py:155` defines both-family wording; `:188` constructs dated prompts; `:2616` captures the run clock once. Date, prompt text and hashes are recorded at `:2035`.

2. **MET — Date tests.** `tests/unit/test_system_prompt_date.py:104` checks the date sentence; `:112` checks UTC conversion; `:141` verifies five requests use one clock reading and identical dated prompts; `:191` covers multi-turn consistency.

3. **MET — Relative-date benchmark with date-dependent expected answers.** `docs/evaluation/draft-system-prompt-date-schema-optimisation/benchmark/relative_date_questions.csv:2` begins nine tagged questions covering all three phrases. `scripts/evaluation/relative_dates.py:72` resolves windows and `:149` builds expected answers. `tests/unit/test_relative_dates.py:152` checks calculated answers across run dates.

4. **MET — Qualification relocation, result compaction and per-step token measurement, under the opt-in scope.** `src/mcp/model_facing.py:219` applies compaction and `:228` applies qualification removal. `src/mcp/tool_descriptions.py:387` maps qualification coverage. `tests/mcp/test_model_facing_variants.py` checks retained information, reconstruction and unchanged errors. Both `token-replay-*/token-replay-requests.csv` contain 237 request measurements across individual and cumulative variants; the qualification token increase is explicitly reported.

5. **NOT MET — Executed comparison on the expanded benchmark.** Live answer-pass, tool-pass and runtime evidence is missing. Offline replay does not execute the expanded benchmark under each variant. The evidence `README.md:209` explicitly marks this blocked; `docs/mcp/01A-178-metadata-iterations/CHANGELOG.csv:9` begins six pending rows. Campaign 1 completion and Matt’s approval remain prerequisites.

6. **NOT MET — Passing CI, review and merge after Campaign 1.** `docs/evaluation/draft-system-prompt-date-schema-optimisation/vm/tests-4b61868.log:3` records **1284 passed**, but the abbreviated manual-run log does not establish a successful CI status for the reviewed head. Campaign 1 completion and subsequent review/merge are not evidenced; `README.md:212` leaves this open.

7. **NOT MET — Verifier.** `README.md:214` still says “to be assigned”; no designated verifier’s completed sign-off is supplied.

**Correctness bugs**

- **P2 — An unscored control can produce a false improvement recommendation.** `scripts/evaluation/prompt_schema_variants.py:824` records missing control date-bank coverage globally, but `:846` blocks decisions only for missing banks belonging to the candidate. With an unscored control and a correctly scored candidate, control results become failures and the candidate can receive a fabricated fail-to-pass and “keep” recommendation. Propagate control scoring failures into every candidate’s comparison blockers.

- **P2 — Invalid settings still generate actionable recommendations.** At `prompt_schema_variants.py:834`, setting mismatches populate `problems`, but they never enter `gaps`; `:860` can still recommend retention and `:888` writes that recommendation into change-log rows. The CLI’s eventual nonzero exit does not prevent those invalid artifacts. Suppress decisions for mismatched candidates, and all decisions when the control settings are invalid.

- **P2 — Matching incomplete inputs can pass the coverage check.** `prompt_schema_variants.py:676` validates only candidate/control agreement. If both omit the relative-date batch—or both contain the same truncated question set and repeat count—the comparison can report comparable results and recommend retention. Validate against the intended benchmark IDs, all nine relative questions and required repeat count.

- **P2 — Bank generation and runner date can disagree at UTC midnight.** `scripts/evaluation/run_prompt_schema_variants.sh:84` captures the bank date before resolving its answers; the runner independently captures its date at `climategpt_mcp_nl.py:2616`. Crossing midnight between these operations grades new-date prompts against old-date answers. Later date-window scoring cannot repair those answer verdicts. Bind bank resolution and prompt construction to the same captured run date, or reject a mismatch before sending requests.

NOT DONE
