# Astra review, round 7 (PR #138 at ace3530)

Reviewer: ChatGPT Astra (`gpt-6-astra`, low effort, read-only), 11 November 2026. Unedited output.

1. **Medium — `scripts/evaluation/prompt_schema_variants.py:738`:** The data-source invariant checks only `mcp_data_source`, which contains a GSA path, not NASA POWER dataset identity (`src/mcp/gsa_pilot_data.py:68`). Different NASA stores can therefore produce an apparently comparable quality improvement. Expected: record and compare NASA dataset identity, including the resolved bank’s source version; reject mismatches. README:267 overstates this protection.

2. **Medium — `scripts/evaluation/prompt_schema_variants.py:599`:** Missing `prompt_tokens` values are silently discarded. Partial usage reporting can lower the median and produce a token-saving recommendation at line 838 without comparable measurements. Expected: require complete token accounting before making a token-based recommendation; otherwise report tokens as unavailable.

Criterion 1 — **MET**: opt-in prompts and evidence implemented (`scripts/integration/climategpt_mcp_nl.py:159`, `:2133`); tested (`tests/unit/test_system_prompt_date.py:261`).
Criterion 2 — **MET**: fixed-clock and cross-request date tests (`tests/unit/test_system_prompt_date.py:141`, `:191`).
Criterion 3 — **MET**: date-dependent bank generation (`scripts/evaluation/relative_dates.py:148`); tested (`tests/unit/test_relative_dates.py:95`, `:152`).
Criterion 4 — **MET**: qualification relocation and compaction (`src/mcp/model_facing.py:225`); coverage/value tests (`tests/mcp/test_model_facing_variants.py:185`, `:299`); stepwise measurements (`docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:149`).
Criterion 5 — **BLOCKED**: correctly deferred until after Campaign 2 (`docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:329`); harness defects above remain.
Criterion 6 — **NOT MET**: local/VM results recorded, CI completion and review/merge remain unconfirmed (`docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:330`, `:369`).
Criterion 7 — **BLOCKED**: designated verification pending (`docs/evaluation/draft-system-prompt-date-schema-optimisation/README.md:332`).

NOT DONE