# Token profile

Method: tokenizer. Requests: 708. Step files: 6. Runs skipped (no recorded context): 0.


## Mode: mcp

Requests 708; prompt tokens median 5609, p90 8528, max 25061; over 5,000: 708 (100 %), over 8,000: 88, over 10,000: 32.

| Component | Median tokens | p95 | Share of all prompt tokens |
|---|---|---|---|
| tool schemas | 4792 | 4792 | 75.8 % |
| system prompt | 41 | 41 | 0.6 % |
| earlier turns | 0 | 306 | 0.6 % |
| question | 22 | 47 | 0.4 % |
| tool calls | 32 | 209 | 0.9 % |
| tool results | 222 | 4042 | 15.4 % |
| earlier tool results | 0 | 1349 | 2.5 % |
| template and wrappers | 225 | 286 | 3.7 % |

Growth across the requests of a run (median prompt tokens):

* single turn, no tool call: request 1: 5063 (n=39)
* single turn, one tool call: request 1: 5067 (n=135), request 2: 5971 (n=135)
* single turn, two or more tool calls: request 1: 5072 (n=90), request 2: 7182 (n=90), request 3: 9114 (n=34), request 4: 12534 (n=10)
* multi-turn: request 1: 5060 (n=42), request 2: 5666 (n=42), request 3: 5866 (n=42), request 4: 7534 (n=35), request 5: 10171 (n=9), request 6: 7478 (n=5)

Time per request: median 2.9 s, p95 7.5 s. Runs 306: requests per run 2.31, time per run median 6.8 s, tool calls per question 1.92.
Repeated context: of all prompt tokens, 80.2 % is fixed text (tool schemas, system prompt, template and wrappers) sent on every request, 5.9 % is messages of earlier requests resent (question, earlier turns, tool calls and results), and 13.9 % is messages that are new in that request.
Output allowance: max_tokens 2,048 per request, so with a 65,536-token window (input and output together) a prompt may use at most 63,488 tokens. Largest prompt 25,061, headroom 38,427; requests over the prompt limit: 0; within 10 % of it: 0. Completion tokens: median 302, p95 852, max 2048; requests that used the whole allowance: 3.
Reconciliation with the chat template: the whole prompt rendered with the model's template and counted by the tokenizer, minus the server's prompt tokens, over 708 requests: median 0, min 0, max 0; exact in 708, within 1 token in 708.

Top 20 requests by prompt tokens:

| Question | Request | Prompt tokens |
|---|---|---|
| B024 | 4 | 25061 |
| B082 | 2 | 23154 |
| B026 | 3 | 16349 |
| B264 | 4 | 16223 |
| B024 | 4 | 16058 |
| B024 | 3 | 14734 |
| B124 | 3 | 14626 |
| B269 | 4 | 13957 |
| B269 | 4 | 13651 |
| B258 | 6 | 13386 |
| B024 | 3 | 13032 |
| B130 | 3 | 13008 |
| B130 | 2 | 12996 |
| B269 | 3 | 12883 |
| B264 | 3 | 12801 |
| B264 | 3 | 12801 |
| B257 | 6 | 12126 |
| B129 | 3 | 11865 |
| B130 | 2 | 11820 |
| B010 | 3 | 11617 |

## Tool schemas (tokens per request, sent every time)

Counted as the chat template writes them: default JSON separators, without `additionalProperties`. The component table adds one newline per tool to this sum.

| Mode | Tool | Tokens |
|---|---|---|
| mcp | get_nasa_power_daily_solar_and_weather_at_location | 1056 |
| mcp | compare_nasa_power_periods_at_location | 959 |
| mcp | get_nasa_power_seasonal_cycle_at_location | 802 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_at_location | 784 |
| mcp | compare_global_solar_atlas_pv_power_potential_between_locations | 610 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_area_mean | 304 |
| mcp | list_available_solar_and_weather_data_sources_and_locations | 270 |

## Tool results, one result at a time (tokens)

Every distinct tool call once, however many requests carry its result ("In requests" counts each result once per request that carries it in the current turn).

| Mode | Tool | Calls | In requests | Median | p95 | Max |
|---|---|---|---|---|---|---|
| mcp | compare_nasa_power_periods_at_location | 48 | 57 | 1855 | 1870 | 1871 |
| mcp | get_nasa_power_seasonal_cycle_at_location | 153 | 185 | 1615 | 1647 | 1656 |
| mcp | list_available_solar_and_weather_data_sources_and_locations | 24 | 33 | 1242 | 1242 | 1242 |
| mcp | compare_global_solar_atlas_pv_power_potential_between_locations | 78 | 107 | 867 | 873 | 876 |
| mcp | get_nasa_power_daily_solar_and_weather_at_location | 59 | 61 | 671 | 1404 | 2351 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_area_mean | 34 | 39 | 515 | 515 | 515 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_at_location | 175 | 201 | 479 | 488 | 488 |

## Tool results added together per request (tokens)

What one request carries from a tool: the sum of its results in that request (current turn only).

| Mode | Tool | Requests | Median | p95 | Max |
|---|---|---|---|---|---|
| mcp | compare_nasa_power_periods_at_location | 43 | 1863 | 3724 | 7112 |
| mcp | get_nasa_power_seasonal_cycle_at_location | 108 | 1656 | 5695 | 9769 |
| mcp | list_available_solar_and_weather_data_sources_and_locations | 33 | 1242 | 1242 | 1242 |
| mcp | compare_global_solar_atlas_pv_power_potential_between_locations | 69 | 871 | 2610 | 4274 |
| mcp | get_nasa_power_daily_solar_and_weather_at_location | 49 | 568 | 2351 | 16650 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_area_mean | 39 | 515 | 515 | 515 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_at_location | 99 | 485 | 2410 | 7634 |

## Repeated content

Requests where the same tool result appears twice in one prompt: 15. By design the whole earlier conversation is resent on every request (the model is stateless); see the growth lines and the repeated-context line above.
