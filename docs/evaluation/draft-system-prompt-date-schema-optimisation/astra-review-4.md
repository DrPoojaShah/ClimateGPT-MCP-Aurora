# Astra review, round 4 (PR #138 at ae062d1)

Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 10 November 2026. Unedited output.

The PR is **not complete**: the live comparison remains missing independently of verifier assignment and merge. Review was read-only; I inspected code and stored evidence but did not rerun tests.

Every exit criterion:

1. **MET — Run date, both tool families and evidence settings, within the documented opt-in scope.** `scripts/integration/climategpt_mcp_nl.py:155` defines both-family wording; `:188` constructs dated prompts; `:2622` captures the run clock once. Prompt text, hash and run date are recorded at `:2035`.

2. **MET — Date tests.** `tests/unit/test_system_prompt_date.py:104` checks the ISO date sentence; `:112` checks UTC conversion; `:141` verifies five requests share one clock reading and prompt; `:191` covers multi-turn consistency.

3. **MET — Relative-date benchmark and date-dependent expected answers.** `docs/evaluation/draft-system-prompt-date-schema-optimisation/benchmark/relative_date_questions.csv:2` begins nine tagged questions covering all three phrases. `scripts/evaluation/relative_dates.py:72` resolves dates and `:149` builds expected answers. `tests/unit/test_relative_dates.py:152` checks calculated answers across run dates.

4. **MET — Qualification relocation, compaction and per-step token measurements, within the opt-in scope.** `src/mcp/model_facing.py:219` implements compaction and `:228` qualification removal; `src/mcp/tool_descriptions.py:410` maps qualification coverage. `tests/mcp/test_model_facing_variants.py` checks preserved values, daily reconstruction and unchanged errors. Both `token-replay-*/token-replay-requests.csv` contain 237 per-request measurements across individual and cumulative variants, including the negative qualification result.

5. **NOT MET — Executed comparison on the expanded benchmark.** Live answer-pass, tool-pass and runtime evidence is absent, explicitly acknowledged in the evidence `README.md:225`. Offline replay does not execute the expanded benchmark. `docs/mcp/01A-178-metadata-iterations/CHANGELOG.csv:9` begins six pending rows; completed live outcomes are still required after Campaign 1 and approval.

6. **NOT MET — Passing CI and review/merge after Campaign 1.** No successful CI status for reviewed head `ae062d1` is established by the supplied evidence. The newest committed VM log, `vm/tests-e36e73c.log:1`, reports **1290 passed** for an earlier commit; it does not substantiate the README’s current **1292 passed** claim. Campaign 1 completion and subsequent review/merge are also unevidenced (`README.md:226`).

7. **NOT MET — Verifier.** `README.md:228` still says “to be assigned”; designated-verifier sign-off is missing.

Correctness bugs:

- **P2 — Different date windows can produce misleading improvement recommendations.** `scripts/evaluation/prompt_schema_variants.py:747` scores each run against its own date’s bank, but `:722` compares outcomes solely by question ID. The run script resolves a fresh date for each variant (`run_prompt_schema_variants.sh:84`). Across a month boundary, the control can answer about October and the candidate about November, yet their difference becomes a fail-to-pass attributed to the variant. Require matching resolved windows and expected-answer/data versions for paired comparisons, or report these runs as incomparable.

- **P2 — Duplicate repeats satisfy the intended coverage check.** `scripts/evaluation/prompt_schema_variants.py:667` counts records by question ID without validating repeat identity; `:709` accepts any count equal to the requested repeats. Three copies of repeat 1 therefore satisfy `--repeats 3`, potentially turning one passing observation into a majority and a retention recommendation. Validate unique question/repeat identities and reject duplicate evidence before calculating transitions.

NOT DONE
