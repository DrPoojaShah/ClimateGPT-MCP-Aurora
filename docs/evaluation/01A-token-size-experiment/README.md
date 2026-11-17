# Token-size experiment: profile of the requests above 8,000 tokens

Plan: `PLAN.md`. Script: `inputs/profile_requests.py` (Python 3; the exact token count needs the `tokenizers` package, see Limits). Source (read only): `docs/evaluation/01A-174/evidence/campaign2/*-steps.json`.

Counting method of the committed files: **tokenizer**. Every tool message and every field value was counted with the campaign tokenizer on the Aurora VM (`tokenizers` 0.23.3). The tokens counted over the tool messages (633,034) equal the recorded tool-result total (633,034), so the count is exact.

## What the profile found

| Item | Value |
|---|---|
| Single-turn requests in Campaign 2 | 1,586 |
| Above 8,000 prompt tokens | 106 (6.7%) |
| Runs / questions | 87 / 37 |
| Categories | F 57, G 31, B 7, D 4, C 4, H 2, E 1 |
| Rounds | round 2: 49, round 3: 34, round 4: 23 (none in round 1) |
| Prompt tokens above the limit | median 9,088, mean 10,341, maximum 21,877 |
| Tokens above the 8,000 limit, summed over the 106 requests | 248,171 |
| Tool-result tokens in the 106 prompts | 633,034 |

A tool result is counted once for each later request above the limit in the same run, because each of those requests sends it again.

Share of the tool-result tokens in the 106 prompts, by tool:

| Tool | Tokens | Share |
|---|---|---|
| get_nasa_power_seasonal_cycle_at_location | 361,317 | 57.1% |
| compare_global_solar_atlas_pv_power_potential_between_locations | 101,340 | 16.0% |
| get_global_solar_atlas_annual_pv_power_potential_at_location | 89,675 | 14.2% |
| compare_nasa_power_periods_at_location | 34,070 | 5.4% |
| get_nasa_power_daily_solar_and_weather_at_location | 33,296 | 5.3% |
| list_available_solar_and_weather_data_sources_and_locations | 13,336 | 2.1% |

Largest fields (share of the tokens of all field values):

| Tool | Field | Tokens | Share | Class |
|---|---|---|---|---|
| `nasa_power_seasonal_cycle` | `rows` | 53,948 | 9.89% | needed |
| `nasa_power_seasonal_cycle` | `explanation` | 45,138 | 8.27% | removable |
| `nasa_power_seasonal_cycle` | `counts` | 27,900 | 5.11% | repeated |
| `nasa_power_daily_solar_and_weather` | `series.parameter_series` | 22,509 | 4.13% | needed |
| `nasa_power_seasonal_cycle` | `limitations` | 21,375 | 3.92% | repeated |
| `nasa_power_seasonal_cycle` | `derived_fields.record_id` | 15,380 | 2.82% | repeated |
| `global_solar_atlas_annual_pv_power_potential` | `limitations` | 15,288 | 2.8% | repeated |
| `nasa_power_seasonal_cycle` | `derived_fields.variable_name` | 14,494 | 2.66% | repeated |
| `list_available_solar_and_weather_data_sources_and_locations` | `sources` | 13,322 | 2.44% | needed |
| `nasa_power_seasonal_cycle` | `methods.range` | 10,575 | 1.94% | repeated |

Pattern: many parallel calls to the same tool return results that repeat the same text (limitations, methods, counts, rounding, shared null fields). In the NASA seasonal-cycle results these fields appear in 223 of 225 results. Candidates for compaction: repeated static text, long explanations, row tables. Units, periods, missing-data status, provenance and limitation meaning must stay.

## Field classes (proposed, from reading the field names and sample results)

Shares are shares of the tokens of the field values. Keys and punctuation are 13.8% of the tool-result tokens and belong to no class.

| Class | Meaning | Share of field-value tokens | Fields |
|---|---|---|---|
| needed | carries a value, unit, period, status or provenance the answer uses | 51.9% | rows, values, series, derived_fields value, month, status, completeness, coverage, n_missing, header source_product, dataset_version, unit, period, sources list |
| repeated | the same static text in every call of one request: keep the meaning once per request or shorten | 29.8% | limitations, methods.*, counts, rounding, shared_null_fields, derived_fields reason, variable_name, record_id, period_description outside the header |
| removable | restates other fields or only helps a program rebuild the result | 18.3% | explanation, reconstruct.*, row_fields, count_fields, source_details, operand_metadata, derived_fields statistic and aggregation_method |

Repeated and removable text together are 48.1% of the field-value tokens, about 41.4% of all tool-result tokens (262,248 of 633,034) once keys and punctuation are counted. That is the part that can be compacted.

Rule for compaction: limitation text is never deleted; send it once per request or in a shorter form with the same meaning. Units, periods, missing-data status and provenance stay in every result. The period stays in every result: in `header.period_description` (and `period_start`, `period_end`) for the NASA POWER tools and the GSA compare tool. The GSA annual PV potential tool returns flat results, with a top-level `period_description` and no header (`period_start` and `period_end` are null in all 453 results); for that tool the field is in the repeated class and compaction keeps it once per request, in full.

## Files

- `profile_requests.csv`: the 106 requests (run, question, category, round, prompt tokens, tool-result tokens, largest tool).
- `profile_tools.csv`: tokens and share of tool-result tokens per tool.
- `profile_fields.csv`: tokens and share per field with the proposed class (needed, repeated, removable) and an automatic repeat flag.
- `profile_summary.json`: the counts above and the counting method.

## Limits

- Exact counts need the `tokenizers` package and the tokenizer file: `python3 -I inputs/profile_requests.py --tokenizer <path>/tokenizer.json`. Without the option the script splits the recorded tool-result tokens by characters, records `"counting_method": "characters"` and writes its four files with the suffix `_estimate`, so the exact files are never overwritten; those numbers are estimates.
- The classes are a proposal made by reading field names and samples. A second member should check them before compaction is judged safe.
- The profile covers the single-turn requests of Campaign 2 only.
