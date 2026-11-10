# Astra review, round 1 (PR #138 at 014176d)

Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 10 November 2026. Unedited output.

The PR is **not complete**: the live comparison is missing, independently of verifier assignment and merge. Review was read-only; I inspected code and stored evidence but did not rerun tests.

**Exit criteria**

1. **MET — Run date, both tool families, evidence settings.** Opt-in wording and date construction are in `scripts/integration/climategpt_mcp_nl.py:155–207`; the clock is captured once at line 2616. Date, prompt text and hashes are recorded at lines 2035–2053.

2. **MET — Date tests.** `tests/unit/test_system_prompt_date.py:104` checks ISO date text; line 112 checks UTC conversion; line 141 exercises the real campaign loop with an injected ticking clock and verifies five requests share one date and hash. Line 191 covers multi-turn consistency.

3. **MET — Relative-date benchmark and dependent expected answers.** `benchmark/relative_date_questions.csv:2–10` supplies nine tagged questions. `scripts/evaluation/relative_dates.py:72` resolves date windows, and line 149 builds expected answers from the store. `tests/unit/test_relative_dates.py:152` verifies values change with the run date.

4. **MET — Qualifications, compaction and before/after token measurement, under the documented opt-in scope.** `src/mcp/model_facing.py:219–237` applies result transformations; `src/mcp/tool_descriptions.py:387` supplies qualification coverage. `tests/mcp/test_model_facing_variants.py` checks coverage, retained values, daily reconstruction and unchanged errors. Both `token-replay-*/token-replay-requests.csv` provide 237 per-request measurements, including cumulative steps. The qualification increase is reported explicitly.

5. **NOT MET — Executed comparison on the expanded benchmark.** Live answer pass, tool pass and runtime evidence is absent, explicitly acknowledged in the evidence `README.md:209–211`. Offline replay covers stored questions, not executed expanded-benchmark variants. `docs/mcp/01A-178-metadata-iterations/CHANGELOG.csv:9–14` contains pending rows, not completed live outcomes. Campaign 1 completion and Matt’s approval remain prerequisites.

6. **NOT MET — CI passing, review and merge after Campaign 1.** `vm/tests-4b61868.log:3` records **1284 passed**, but this abbreviated manual-run evidence does not establish a successful CI status for the reviewed PR head. Campaign 1 completion and the subsequent review/merge are not evidenced; `README.md:212–213` leaves this criterion open.

7. **NOT MET — Verifier.** Still “to be assigned” at `README.md:214`; no designated verifier’s completed sign-off is supplied.

**Correctness bugs**

- **P1 — Incomplete or unmatched runs can receive a retention recommendation.** `scripts/evaluation/prompt_schema_variants.py:648–654` compares only intersecting question IDs. `compare()` at lines 753–775 never requires matching questions, repeats or relative-date coverage. A variant that omits a control-passing question can report zero regressions and receive “no quality change; fewer prompt tokens.” Validate matching coverage and sufficient graded repeats before generating decisions.

- **P2 — Crossing UTC midnight discards valid date-resolution evidence.** `scripts/evaluation/run_prompt_schema_variants.sh:84–91` generates a bank per variant but passes only the final bank to comparison. `prompt_schema_variants.py:684–690` consequently skips earlier runs whose dates differ from that final bank—even when they correctly used their own bank. Load each run’s corresponding resolved bank; prevent comparisons from silently treating different date windows as equivalent.

- **P2 — Wrong-date answers can still drive “keep” decisions.** `prompt_schema_variants.py:769–775` calculates date resolution separately, then derives quality transitions exclusively from existing verdicts. The existing tool grader (`climategpt_mcp_nl.py:965`) checks tool names and success, not date arguments. Thus a wrong-window call followed by an acceptable decline can count as an overall pass despite failing date resolution. Incorporate the relative-date requirements into grading or block retention recommendations when they fail.

NOT DONE
