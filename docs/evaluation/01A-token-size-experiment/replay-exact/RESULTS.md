> **Superseded evidence.** This earlier replay predates the versioned daily-result format and the final compact-v2 replay. Its 46-over and 45-over figures are historical checkpoints, not the primary result. See [`../replay-exact-daily-v2-versioned/RESULTS.md`](../replay-exact-daily-v2-versioned/RESULTS.md) for the current replay evidence.

# Stored-response replay results (automatic, 87 runs)

No model or MCP request was sent. The replay used all 243 request messages from the 87 selected Campaign 2 runs, their saved system prompt and exact `run.tools_sent` schemas, and the pinned Qwen tokenizer/chat template. The baseline matched all 243 stored prompt-token counts exactly. It reproduced 106/243 prompts above 8,000 and 1,737,379 total prompt tokens (maximum 21,877), matching the profile.

## Per-tool result sizes

The first pair counts each stored tool result once. “Prompt appearances” counts how often earlier results were resent in later requests. Counts are tokenizer tokens.

| Tool | Results | Before | After | Saved | Reduction | Prompt appearances before → after |
|---|---:|---:|---:|---:|---:|---:|
| `GSA annual pv power potential` | 148 | 70,853 | 52,990 | 17,863 | 25.2% | 113,639 → 85,016 (237 sends) |
| `NASA seasonal cycle` | 206 | 323,057 | 200,382 | 122,675 | 38.0% | 386,039 → 239,958 (249 sends) |
| `compare global solar atlas pv power potential` | 99 | 84,626 | 49,652 | 34,974 | 41.3% | 125,451 → 73,750 (148 sends) |

## Replay gates

| Variant | Prompts > 8,000 | Maximum | Total prompt tokens | Result |
|---|---:|---:|---:|---|
| Campaign 2 baseline | 106 / 243 | 21,877 | 1,737,379 | Exact match, 243/243 stored counts |
| `compact-v2` target tools | 46 / 243 | 21,877 | 1,510,974 | Gate failed |
| Aggressive offline-only scope extension | 45 / 243 | 16,123 | 1,489,046 | Gate failed; diagnostic only |

Target-tool compaction reduced prompt tokens by 226,405 (13.0%) but left 46 over-limit requests. A wider offline-only diagnostic applies the existing value-preserving compactor to other successful results, including daily-series results; it left 45 over-limit prompts. Neither passes the zero-over-8,000 gate, so do not start the live run.

Failure details: `gate-failures-compact-v2.csv` and `gate-failures-aggressive-offline.csv`. Tokenizer/template hashes and run-level totals are in `summary.json`; individual requests are in `requests.csv`; per-tool sizes are in `tool-sizes.csv`. Automatic experiment only; it does not replace Campaign 1 or Campaign 2 headline results.
