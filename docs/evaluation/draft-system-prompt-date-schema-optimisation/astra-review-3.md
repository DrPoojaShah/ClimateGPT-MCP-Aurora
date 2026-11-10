# Astra review, round 3 (PR #138 at e36e73c)

Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 10 November 2026. Unedited output.

The PR is **not complete**: the live comparison is missing independently of verifier assignment and merge. Review was read-only; I inspected code and stored evidence but did not rerun tests.

**Exit criteria**

1. **MET — Run date, both tool families and evidence settings, within the documented opt-in scope.** `scripts/integration/climategpt_mcp_nl.py:155` defines both-family wording; `:188` constructs dated prompts; `:2622` captures the clock once. Prompt text, hash and run date are recorded at `:2035`.

2. **MET — Date tests.** `tests/unit/test_system_prompt_date.py:104` checks the ISO date sentence; `:112` checks UTC conversion; `:141` verifies five requests share one clock reading and prompt; `:191` covers multi-turn consistency.

3. **MET — Relative-date benchmark and date-dependent answers.** `docs/evaluation/draft-system-prompt-date-schema-optimisation/benchmark/relative_date_questions.csv:2` begins nine tagged questions covering all three phrases. `scripts/evaluation/relative_dates.py:72` resolves dates and `:149` constructs expected answers. `tests/unit/test_relative_dates.py:152` checks calculated answers across run dates.

4. **MET — Qualification relocation, result compaction and per-step token measurement, within the opt-in scope.** `src/mcp/model_facing.py:219` implements compaction and `:228` qualification removal; `src/mcp/tool_descriptions.py:410` maps qualification coverage. `tests/mcp/test_model_facing_variants.py` checks preserved values, reconstructed daily rows and unchanged errors. Both `token-replay-*/token-replay-requests.csv` provide 237 per-request measurements across individual and cumulative variants, including the negative qualification result.

5. **NOT MET — Executed comparison on the expanded benchmark.** Live answer-pass, tool-pass and runtime measurements are missing, explicitly acknowledged in the evidence `README.md:225`. Offline replay does not execute the expanded benchmark. `docs/mcp/01A-178-metadata-iterations/CHANGELOG.csv:9` begins six pending rows; completed comparison outcomes must replace them after Campaign 1 and approval.

6. **NOT MET — Passing CI and review/merge after Campaign 1.** Stored manual VM test logs do not establish successful CI for the reviewed head. Campaign 1 completion and subsequent review/merge are not evidenced. The evidence `README.md:226` leaves this criterion open.

7. **NOT MET — Verifier.** The evidence `README.md:228` still says “to be assigned”; designated-verifier sign-off is missing.

**Correctness bugs**

- **P2 — Truncated relative-date banks bypass intended coverage validation.** `scripts/evaluation/prompt_schema_variants.py:845` derives required relative IDs from the supplied banks themselves. If the banks and runs contain only R001, `:869` accepts that as complete and can recommend retention despite R002–R009 being absent. Validate against the canonical template’s nine IDs independently of supplied evidence.

- **P2 — Missing benchmark batch crashes comparison instead of reporting incompleteness.** A candidate containing only `<variant>--relative.json` receives coverage blockers, but `prompt_schema_variants.py:941` unconditionally accesses `run["bank"][0]`, raising `IndexError`. Handle the empty batch when constructing change-log metadata so the promised “no decision” report is actually written.

- **P2 — Reported relative-date overall passes ignore failed date resolution.** `prompt_schema_variants.py:592` computes metrics from original verdicts, and `:888` uses those metrics after date scoring. Consequently, a wrong-month answer can appear as an `overall_pass` even though `question_passes()` correctly rejects it for retention decisions. Apply the date requirement to reported overall-pass counts too; preserve original grader counts under explicitly separate labels if needed.

NOT DONE
