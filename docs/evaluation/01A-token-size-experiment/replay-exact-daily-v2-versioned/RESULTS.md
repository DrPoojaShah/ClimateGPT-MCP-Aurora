# Primary candidate: versioned compact-v2 replay

## Configuration

Result-only, opt-in `compact-v2`; frozen tool descriptions and schemas. GSA annual point results use format `01A-216-v1.5r1`; NASA POWER daily results use format `01A-216-v1.4r1`. Replay uses saved Campaign 2 messages and schemas, the pinned campaign tokenizer and chat template, and makes no model or MCP calls.

## Replay

- Requests replayed: 243
- Baseline counts matching stored counts: 243
- Baseline: 1,737,379 prompt tokens; 106 above 8,000; maximum 21,877
- Candidate: 1,502,879 prompt tokens; 46 above 8,000; maximum 16,541
- Zero-over-limit gate passed: False
- Model requests sent: 0

## Tool-result tokens

The table covers the four compacted tools. Counts use the pinned campaign tokenizer; the generated all-tool CSV also lists unchanged tools.

| Tool | Recorded result messages | Prompt appearances | Prompt-result tokens before → after |
| --- | ---: | ---: | ---: |
| `get_global_solar_atlas_annual_pv_power_potential_at_location` | 148 | 237 | 113,639 → 89,045 |
| `get_nasa_power_seasonal_cycle_at_location` | 206 | 249 | 386,039 → 239,958 |
| `get_nasa_power_daily_solar_and_weather_at_location` | 30 | 33 | 36,124 → 24,000 |
| `compare_global_solar_atlas_pv_power_potential_between_locations` | 99 | 148 | 125,451 → 73,750 |

The generated all-tool CSV also includes unchanged tools. These counts were refreshed after adding the GSA annual format marker.

## Sample-check notes

The annual GSA compact-v2 representation now includes `format_version` `01A-216-v1.5r1`; unavailable results retain status, reason, null value, and unit. The seasonal result omits `derived_fields`, which also defines coverage, completeness, `n_missing`, and the null-value rule for unavailable results; these quantities remain answerable from the returned counts. The GSA comparison omits `operand_metadata`, and the seasonal result omits `methods.range`.

In the tool-size evidence, a recorded result message is counted once in its stored run context; it is not deduplicated by comparing JSON payload contents. Prompt appearances count each time an earlier result is included again in an assembled request.

## Remaining blockers

The complete list of 46 over-limit requests, with question, repeat, round, candidate token count, and tools, is in `over-limit-requests.csv`. The replay script generates this file and `tool-result-tokens-by-tool-all.csv` alongside `requests.csv` and `summary.json`.

The B082 probe found one parameter series per daily result. Replacing repeated daily dates could save about 4,000 tokens across its 12 results, but that is not enough to bring the largest prompt below 8,000. Reaching zero would require reducing the requested date/location scope or changing how raw observations remain in conversation context. Those changes affect tool-call behavior and are outside this experiment. The zero-over-limit gate is unmet, so the live run remains blocked.

## Evidence files

- `summary.json` — replay totals, pinned hashes, and gate result.
- `requests.csv` — baseline and candidate prompt counts for all requests.
- `over-limit-requests.csv` — the 46 remaining requests and their tools.
- `tool-result-tokens-by-tool-all.csv` — token counts by tool appearance.
