# Astra review, round 6 (PR #138 at 20a38c3)

Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 10 November 2026. Unedited output. Extra round asked for by Matt, on the requirement that the default path does not change any result.

1. **Medium — `scripts/evaluation/prompt_schema_variants.py:724`:** Invariant matching omits `token_gate_01A_220`, including enforcement mode, limits and tokenizer/template hashes. Runs with different request-blocking behaviour can remain comparable. Expected: compare all result-affecting settings. The single-relative-date guard is fixed; invariant matching remains incomplete.

2. **Medium — `tests/mcp/default_path_snapshot.py:165–198`:** The runner snapshot uses two questions, dummy tools and immediate answers; it never exercises a tool round trip. Missing coverage includes multi-turn requests, failures/retries/budgets, nonzero exits, steps evidence, regrading, empty environment values and older direct callers. Recursive exclusions at line 115 also conceal removed or changed volatile fields. Expected: differential coverage of these paths; this test can pass despite default-path differences.

3. **Low — `tests/mcp/default_path_snapshot.py:188`:** The snapshot explicitly detects and calls branch-only `run_clock`; `test_default_path_matches_main.py:49` merely checks that `"model_facing"` is absent. Expected: invoke `runner.main(argv)` identically on both revisions. The fixture checksum establishes file integrity, **not** that main generated it; that provenance remains unverified in this read-only review.

4. **Low — `docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:40`:** “Uses nothing this branch added” is false, and the proof overstates coverage. The evidence-row description also omits that explicitly setting a server variable to its **default**, such as `frozen`, enables extra evidence keys (`climategpt_mcp_nl.py:231`). Expected: describe the actual trigger and bounded snapshot coverage.

(1) **MET** — Inspection found no default result, prompt, payload, grading or exit-status regression; older callers and regrading remain compatible, while empty variables are newly forwarded but resolve to frozen behaviour and ordinary provenance/timing values naturally differ.

(2) **NOT MET** — This is useful sampled regression coverage, not proof of complete equivalence or independently established fixture provenance.

(3) **NOT MET** — Feature defaults and the Campaign 2 instruction are accurate, but the proof and evidence-trigger descriptions need correction; the frozen control’s `--record-variant-settings` wiring is correct.

NOT DONE