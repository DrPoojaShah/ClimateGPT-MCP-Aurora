# Astra review, round 9 (PR #138 at e04f451)

Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 11 November 2026. Unedited output.

1. **Low — `docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:390–395`:** Review history stops at round 5 and says its fixes remain unreviewed, although rounds 6–8 are saved alongside it. Expected: update the summary to include those reviews and subsequent fixes.

Criterion 1 — **MET**: opt-in prompts and evidence (`scripts/integration/climategpt_mcp_nl.py:159`, `:2133`); tests (`tests/unit/test_system_prompt_date.py:141`, `:262`).

Criterion 2 — **MET**: fixed-clock and cross-request consistency tests (`tests/unit/test_system_prompt_date.py:141`, `:191`).

Criterion 3 — **MET**: date-dependent bank resolution (`scripts/evaluation/relative_dates.py:148`); tests (`tests/unit/test_relative_dates.py:95`, `:152`).

Criterion 4 — **MET**: qualification relocation and compaction (`src/mcp/model_facing.py:225`); preservation tests (`tests/mcp/test_model_facing_variants.py:185`, `:299`, `:319`); stepwise measurements (`docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:145`).

Criterion 5 — **BLOCKED**: correctly deferred until after Campaign 2 (`docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:335`); execution gates at `scripts/evaluation/run_prompt_schema_variants.sh:43`. No medium-or-higher harness defect found.

Criterion 6 — **BLOCKED**: recorded verification covers the latest code commit (`docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:343`); review/merge deliberately pending (`:337`). Default-path diff shows no behavioral regression; differential snapshot coverage supports equivalence within its documented limits (`tests/mcp/test_default_path_matches_main.py:223`; README`:69`). Rebuild plan is explicit (README`:284`).

Criterion 7 — **BLOCKED**: designated verifier pending (`docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:339`).

ALL MET EXCEPT VERIFIER AND MERGE