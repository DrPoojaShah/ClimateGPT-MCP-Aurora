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

## Stored-response replay

The tool-result size table distinguishes **recorded result messages** from **prompt appearances**. A recorded result message is counted once in its stored run context; it is not deduplicated by comparing JSON payload contents. Prompt appearances count each time that result is included again in an assembled request.

This is a separate automatic experiment. It does not replace or change the Campaign 1 or Campaign 2 headline results. The replay uses 87 selected runs (243 model requests), their saved prompts and tool schemas, and the pinned campaign tokenizer and chat template. It makes no model or MCP calls.

The no-compaction baseline matched all 243 stored prompt counts: 1,737,379 prompt tokens, 106 prompts above 8,000, and a maximum of 21,877.

The primary candidate is result-only, opt-in compact-v2, with frozen tool descriptions and schemas. GSA annual point results use format `01A-216-v1.5r1`; NASA POWER daily results use format `01A-216-v1.4r1`. The refreshed pinned replay matched all 243 stored baseline counts and reduced the total to 1,502,879 tokens, with 46 prompts above 8,000 and a maximum of 16,541. The zero-over-limit gate was not met, so the live run was not started.

The separate qualifications-in-description replay changed five tool descriptions as well as removing result limitations. Its refreshed reproducible run produced 43 prompts above 8,000, a total of 1,514,685 tokens, and a maximum of 15,905. An earlier unrecorded transformation showed 34 prompts over 8,000, but could not be reproduced; it is excluded from this comparison.

See [the primary replay evidence](replay-exact-daily-v2-versioned/RESULTS.md) for per-tool token counts, the 46 remaining requests, and the B082 blocker analysis. The separate qualifications-in-description replay files are in `replay-qualifications-in-description-versioned/`.

The focused test set passed: 89 tests. Black completed. The CI fatal-error flake8 check reported 0 errors; its advisory style report listed 37 findings. The default response path remains unchanged. The experiment remains incomplete under the zero-over-limit gate; the live evaluation and headline results remain unchanged.


Compact-v2 evidence notes: the seasonal result omits `derived_fields`, which also defines coverage, completeness, `n_missing`, and the null-value rule for unavailable results; these quantities remain answerable from the returned counts. The GSA comparison omits `operand_metadata`, and the seasonal result omits `methods.range`.

Reproduce the primary replay with the pinned tokenizer and chat template:

```sh
PYTHONPATH="$PWD" python docs/evaluation/01A-token-size-experiment/inputs/replay_stored_responses.py \
  --run-ids docs/evaluation/01A-token-size-experiment/inputs/selected-87-run-ids.json \
  --tokenizer /path/to/tokenizer.json \
  --chat-template /path/to/tokenizer_config.json \
  --out docs/evaluation/01A-token-size-experiment/replay-exact-daily-v2-versioned
```

This profile covers the selected Campaign 2 single-turn requests only. The experiment remains incomplete under the zero-over-limit gate; the live evaluation and headline results remain unchanged.


## 01A-267 experiment note

This is a separate automatic offline experiment using 87 selected Campaign 2 runs (243 requests). It sent **0 model requests**. The pinned replay matched the stored baseline counts in **243/243** requests. The zero-over-8,000 gate was not met, so the experiment was closed as incomplete under the stop rule; the live run was not started. Campaign 1 and Campaign 2 headline results are unchanged.

### Replay results

| Configuration | Prompt tokens | Requests above 8,000 | Maximum prompt tokens |
|---|---:|---:|---:|
| No-compaction baseline | 1,737,379 | 106/243 | 21,877 |
| compact-v2 (results only; frozen descriptions and schemas) | 1,502,879 | 46/243 | 16,541 |
| compact-v2 + qualifications in descriptions (separate variant) | 1,514,685 | 43/243 | 15,905 |

The qualifications-in-description result is reported separately because it changes five tool descriptions. An earlier unrecorded transformation showed 34 prompts over 8,000 but could not be reproduced, so it is excluded.

### Tool-result tokens by tool

Counts below are for each recorded result every time it appears in a prompt (prompt appearances), using the campaign tokenizer.

| Tool | Before | compact-v2 |
|---|---:|---:|
| GSA annual PVOUT | 113,639 | 89,045 |
| NASA POWER seasonal cycle | 386,039 | 239,958 |
| NASA POWER daily | 36,124 | 24,000 |
| GSA comparison | 125,451 | 73,750 |

### Requests still above 8,000

| Configuration | Remaining requests | Evidence |
|---|---:|---|
| compact-v2 | 46 | [Full request list](replay-exact-daily-v2-versioned/over-limit-requests.csv) |
| Qualifications in descriptions | 43 | [Full request list](replay-qualifications-in-description-versioned/over-limit-requests.csv) |

### Sample-check notes

| Result | Information omitted by compaction | Review note |
|---|---|---|
| NASA POWER seasonal cycle | `derived_fields` definitions, including coverage, completeness, `n_missing`, and the null-when-unavailable rule; `methods.range` | Counts still support the values, but the definitions are no longer stated in the result. |
| GSA comparison | `operand_metadata` | Coordinates and `data_basis` are omitted; values, units, period, status, source, and limitations remain. |
| GSA annual PVOUT | `schema_version` and `source_unit` in compact output | `format_version` `01A-216-v1.5r1` distinguishes the compact format; unavailable results retain status, reason, null value, and unit. |

The primary [replay results](replay-exact-daily-v2-versioned/RESULTS.md) include the per-tool evidence and blocker analysis; the linked CSVs list every request still above the threshold.
