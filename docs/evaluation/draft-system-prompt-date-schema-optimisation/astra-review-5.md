# Astra review, round 5 (PR #138 at 0732b7a)

Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 10 November 2026. Unedited output. This was the last of the five agreed rounds.

The PR is **not complete**: the live comparison remains outstanding independently of verifier assignment and merge. Review was read-only; I inspected code and evidence and ran two in-memory reproductions. I did not rerun the full test suite.

Every exit criterion:

1. **MET — Run date, both tool families and evidence settings, within the documented opt-in scope.** `scripts/integration/climategpt_mcp_nl.py:155` defines both-family wording; `:188` builds dated prompts; `:2622` captures the run clock once. Date, prompt text and hashes are recorded at `:2035`.

2. **MET — Date tests.** `tests/unit/test_system_prompt_date.py:104` checks the ISO date sentence; `:112` checks UTC conversion; `:141` verifies five requests share one clock reading and prompt; `:191` covers multi-turn consistency.

3. **MET — Relative-date benchmark and date-dependent expected answers.** `docs/evaluation/draft-system-prompt-date-schema-optimisation/benchmark/relative_date_questions.csv:2` begins nine tagged questions covering all three phrases. `scripts/evaluation/relative_dates.py:72` resolves windows; `:149` constructs expected answers. `tests/unit/test_relative_dates.py:152` checks calculated answers across run dates.

4. **MET — Qualification relocation, compaction and per-step token measurement, within the opt-in scope.** `src/mcp/model_facing.py:219` implements compaction and `:228` qualification removal; `src/mcp/tool_descriptions.py:410` maps qualification coverage. `tests/mcp/test_model_facing_variants.py` checks retained values, daily reconstruction and unchanged errors. Both `token-replay-*/token-replay-requests.csv` contain 237 per-request measurements across individual and cumulative variants, including the negative qualification result.

5. **NOT MET — Executed comparison on the expanded benchmark.** Live answer-pass, tool-pass and runtime evidence is absent, explicitly acknowledged in the evidence `README.md:229`. Offline replay does not execute the expanded benchmark. `docs/mcp/01A-178-metadata-iterations/CHANGELOG.csv:9` begins six pending rows; completed live outcomes remain required after Campaign 1 and approval.

6. **NOT MET — Passing CI and review/merge after Campaign 1.** `docs/evaluation/draft-system-prompt-date-schema-optimisation/vm/tests-2b2d5d2.log:1` records **1294 passed**, with commit `2b2d5d2` at line 4. This manual-run log does not establish successful CI status for the reviewed head. Campaign 1 completion and subsequent review/merge are also unevidenced (`README.md:230`).

7. **NOT MET — Verifier.** The evidence `README.md:232` still says “to be assigned”; designated-verifier sign-off is missing.

Correctness bugs:

- **P2 — Matching date sets can hide mismatched dates for individual questions.** `scripts/evaluation/prompt_schema_variants.py:716` reduces relative-run dates to a set, compared at `:915`; transitions at `:740` aggregate solely by question ID. When control and candidate both span November 20 and December 1, but run each question on opposite dates, all coverage checks pass despite different expected windows. An in-memory reproduction returned no blockers and a **“keep”** recommendation. Require matching dates/windows per question and repeat, or require a single common date.

- **P2 — Other experimental settings can change without invalidating the comparison.** `scripts/evaluation/prompt_schema_variants.py:835` validates only prompt settings and three server flags. It does not require matching `request_settings` between control and candidate. A reproduction with control temperature 0 and candidate temperature 1 returned no blockers and **“keep”**, attributing a confounded improvement to the prompt variant. Validate shared sampling settings and other experiment invariants before issuing recommendations.

NOT DONE
