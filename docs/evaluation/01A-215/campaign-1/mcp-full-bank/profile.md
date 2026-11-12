# Token profile

Method: tokenizer. Requests: 1776. Step files: 6. Runs skipped (no recorded context): 0.


## Mode: mcp

Requests 1776; prompt tokens median 5599, p90 8504, max 25061; over 5,000: 1776 (100 %), over 8,000: 210, over 10,000: 75.

| Component | Median tokens | p95 | Share of all prompt tokens |
|---|---|---|---|
| tool schemas | 4792 | 4792 | 76.7 % |
| system prompt | 41 | 41 | 0.7 % |
| earlier turns | 0 | 0 | 0.2 % |
| question | 23 | 50 | 0.4 % |
| tool calls | 32 | 221 | 1.0 % |
| tool results | 298 | 4112 | 16.3 % |
| earlier tool results | 0 | 0 | 1.0 % |
| template and wrappers | 225 | 286 | 3.7 % |

Growth across the requests of a run (median prompt tokens):

* single turn, no tool call: request 1: 5062 (n=116)
* single turn, one tool call: request 1: 5066 (n=405), request 2: 5991 (n=405)
* single turn, two or more tool calls: request 1: 5077 (n=268), request 2: 7170 (n=268), request 3: 9002 (n=107), request 4: 12194 (n=32)
* multi-turn: request 1: 5060 (n=42), request 2: 5666 (n=42), request 3: 5866 (n=42), request 4: 7534 (n=35), request 5: 10171 (n=9), request 6: 7478 (n=5)

Time per request: median 3.1 s, p95 8.2 s. Runs 831: requests per run 2.14, time per run median 6.4 s, tool calls per question 1.76.
Repeated context: of all prompt tokens, 81.1 % is fixed text (tool schemas, system prompt, template and wrappers) sent on every request, 4.8 % is messages of earlier requests resent (question, earlier turns, tool calls and results), and 14.1 % is messages that are new in that request.
Output allowance: max_tokens 2,048 per request, so with a 65,536-token window (input and output together) a prompt may use at most 63,488 tokens. Largest prompt 25,061, headroom 38,427; requests over the prompt limit: 0; within 10 % of it: 0. Completion tokens: median 316, p95 950, max 2048; requests that used the whole allowance: 7.
Reconciliation with the chat template: the whole prompt rendered with the model's template and counted by the tokenizer, minus the server's prompt tokens, over 1776 requests: median 0, min 0, max 0; exact in 1776, within 1 token in 1776.

Top 20 requests by prompt tokens:

| Question | Request | Prompt tokens |
|---|---|---|
| B024 | 4 | 25061 |
| B082 | 2 | 23154 |
| B018 | 4 | 20283 |
| B274 | 4 | 17932 |
| B032 | 4 | 17600 |
| B274 | 4 | 17167 |
| B107 | 4 | 17132 |
| B015 | 4 | 16666 |
| B026 | 3 | 16349 |
| B264 | 4 | 16223 |
| B024 | 4 | 16058 |
| B265 | 4 | 15652 |
| B018 | 3 | 15209 |
| B024 | 3 | 14734 |
| B124 | 3 | 14626 |
| B107 | 3 | 14206 |
| B269 | 4 | 13957 |
| B107 | 3 | 13794 |
| B274 | 3 | 13653 |
| B269 | 4 | 13651 |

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
| mcp | compare_nasa_power_periods_at_location | 136 | 170 | 1851 | 1902 | 1905 |
| mcp | get_nasa_power_seasonal_cycle_at_location | 402 | 505 | 1608 | 1648 | 1657 |
| mcp | list_available_solar_and_weather_data_sources_and_locations | 57 | 92 | 1242 | 1242 | 1242 |
| mcp | compare_global_solar_atlas_pv_power_potential_between_locations | 217 | 283 | 867 | 876 | 887 |
| mcp | get_nasa_power_daily_solar_and_weather_at_location | 152 | 157 | 565 | 1401 | 2351 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_area_mean | 83 | 91 | 515 | 515 | 515 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_at_location | 377 | 456 | 485 | 488 | 488 |

## Tool results added together per request (tokens)

What one request carries from a tool: the sum of its results in that request (current turn only).

| Mode | Tool | Requests | Median | p95 | Max |
|---|---|---|---|---|---|
| mcp | compare_nasa_power_periods_at_location | 126 | 1871 | 3744 | 7112 |
| mcp | get_nasa_power_seasonal_cycle_at_location | 293 | 1654 | 6250 | 14370 |
| mcp | list_available_solar_and_weather_data_sources_and_locations | 89 | 1242 | 1242 | 2484 |
| mcp | compare_global_solar_atlas_pv_power_potential_between_locations | 205 | 871 | 2599 | 4274 |
| mcp | get_nasa_power_daily_solar_and_weather_at_location | 131 | 565 | 2306 | 16650 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_area_mean | 91 | 515 | 515 | 515 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_at_location | 239 | 487 | 2412 | 7634 |

## Repeated content

Requests where the same tool result appears twice in one prompt: 40. By design the whole earlier conversation is resent on every request (the model is stateless); see the growth lines and the repeated-context line above.
