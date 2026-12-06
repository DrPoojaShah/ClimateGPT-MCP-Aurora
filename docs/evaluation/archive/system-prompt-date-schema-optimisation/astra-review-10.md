1. **Low — `docs/evaluation/archive/system-prompt-date-schema-optimisation/README.md:450`:** Round 5 still says its fixes “have not been reviewed by Astra,” contradicting the later reviews and line 460. Expected: describe that as the status *at round 5*, or state that subsequent rounds reviewed the fixes.

Criterion 1 — **MET**: opt-in prompts and evidence (`scripts/integration/climategpt_mcp_nl.py:159`, `:2133`); tests (`tests/unit/test_system_prompt_date.py:141`, `:262`).

Criterion 2 — **MET**: fixed-clock and request-consistency tests (`tests/unit/test_system_prompt_date.py:141`, `:191`).

Criterion 3 — **MET**: date-dependent resolution (`scripts/evaluation/relative_dates.py:148`); tests (`tests/unit/test_relative_dates.py:95`, `:152`).

Criterion 4 — **MET**: transformations (`src/mcp/model_facing.py:225`); preservation and switch-ON tests (`tests/mcp/test_model_facing_variants.py:185`, `:299`, `:319`, `:440`); stepwise measurements (`docs/evaluation/archive/system-prompt-date-schema-optimisation/README.md:168`).

Criterion 5 — **BLOCKED**: correctly deferred (`docs/evaluation/archive/system-prompt-date-schema-optimisation/README.md:395`); execution gates (`scripts/evaluation/run_prompt_schema_variants.sh:43`). No medium-or-higher harness defect found.

Criterion 6 — **BLOCKED**: verification records cover the latest code/test commit (`docs/evaluation/archive/system-prompt-date-schema-optimisation/README.md:402`); review/merge pending (`:396`). Default-path equivalence is supported within documented limits (`tests/mcp/test_default_path_matches_main.py:223`).

Criterion 7 — **BLOCKED**: designated verifier pending (`docs/evaluation/archive/system-prompt-date-schema-optimisation/README.md:398`).

ALL MET EXCEPT VERIFIER AND MERGE