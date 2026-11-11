# Astra review, round 8 (PR #138 at fbb835f)

Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 11 November 2026. Unedited output.

1. **Medium — `scripts/evaluation/prompt_schema_variants.py:1042`:** Token-based decisions use only benchmark metrics. Missing usage in relative-date runs still permits a “fewer prompt tokens” recommendation, contradicting `docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:274`. Expected: require complete usage across both batches before recommending token savings; test missing relative-date usage.

2. **Low — `docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:343`:** Verification incorrectly calls `7ffc256` the last code/test commit; `fbb835f` changes the runner, comparison harness and tests. The comparison-test count at line 356 is also stale. Expected: label results as historical and identify current changes not covered by that evidence.

Criterion 1 — **MET**: opt-in prompts/evidence (`scripts/integration/climategpt_mcp_nl.py:159`, `:2133`); tests (`tests/unit/test_system_prompt_date.py:262`).
Criterion 2 — **MET**: fixed-clock and cross-request tests (`tests/unit/test_system_prompt_date.py:141`, `:191`).
Criterion 3 — **MET**: date-dependent answers tested (`tests/unit/test_relative_dates.py:95`, `:152`).
Criterion 4 — **MET**: transformation (`src/mcp/model_facing.py:227`), qualification/value tests (`tests/mcp/test_model_facing_variants.py:185`, `:299`), stepwise measurements (`docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:149`).
Criterion 5 — **BLOCKED**: live comparison correctly deferred (`docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:335`); harness defect above remains.
Criterion 6 — **NOT MET**: current CI completion unconfirmed; review/merge pending (`docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:337`, `:376`). Local pytest could not start without writable temporary storage.
Criterion 7 — **BLOCKED**: designated verifier pending (`docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:339`).

NOT DONE