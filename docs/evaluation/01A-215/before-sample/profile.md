# Token profile

Method: tokenizer. Requests: 354. Step files: 2. Runs skipped (no recorded context): 0.


## Mode: baseline

Requests 117; prompt tokens median 60, p90 142, max 870; over 5,000: 0 (0 %), over 8,000: 0, over 10,000: 0.

| Component | Median tokens | p95 | Share of all prompt tokens |
|---|---|---|---|
| tool schemas | 0 | 0 | 0.0 % |
| system prompt | 20 | 20 | 23.8 % |
| earlier turns | 0 | 157 | 29.2 % |
| question | 20 | 47 | 27.6 % |
| tool calls | 0 | 0 | 0.0 % |
| tool results | 0 | 0 | 0.0 % |
| earlier tool results | 0 | 0 | 0.0 % |
| template and wrappers | 15 | 25 | 19.5 % |

Growth across the requests of a run (median prompt tokens):

* single turn, no tool call: request 1: 58 (n=88)
* multi-turn: request 1: 50 (n=14), request 2: 186 (n=14), request 3: 870 (n=1)

Time per request: median 6.0 s, p95 15.7 s. Runs 102: requests per run 1.15, time per run median 7.1 s, tool calls per question 0.00.
Repeated context: of all prompt tokens, 43.2 % is fixed text (tool schemas, system prompt, template and wrappers) sent on every request, 6.6 % is messages of earlier requests resent (question, earlier turns, tool calls and results), and 50.2 % is messages that are new in that request.
Output allowance: max_tokens 2,048 per request, so with a 65,536-token window (input and output together) a prompt may use at most 63,488 tokens. Largest prompt 870, headroom 62,618; requests over the prompt limit: 0; within 10 % of it: 0. Completion tokens: median 754, p95 2048, max 2048; requests that used the whole allowance: 13.
Reconciliation with the chat template: the whole prompt rendered with the model's template and counted by the tokenizer, minus the server's prompt tokens, over 117 requests: median 0, min 0, max 0; exact in 117, within 1 token in 117.

Top 20 requests by prompt tokens:

| Question | Request | Prompt tokens |
|---|---|---|
| B253 | 3 | 870 |
| B253 | 2 | 442 |
| B254 | 2 | 294 |
| B262 | 2 | 240 |
| B068 | 2 | 231 |
| B048 | 2 | 220 |
| B251 | 2 | 206 |
| B256 | 2 | 186 |
| B258 | 2 | 185 |
| B257 | 2 | 172 |
| B252 | 2 | 160 |
| B255 | 2 | 146 |
| B259 | 2 | 139 |
| B260 | 2 | 118 |
| B261 | 2 | 99 |
| B130 | 1 | 89 |
| B196 | 1 | 87 |
| B275 | 1 | 86 |
| B182 | 1 | 83 |
| B195 | 1 | 83 |

## Mode: mcp

Requests 237; prompt tokens median 5678, p90 13181, max 43836; over 5,000: 237 (100 %), over 8,000: 53, over 10,000: 41.

| Component | Median tokens | p95 | Share of all prompt tokens |
|---|---|---|---|
| tool schemas | 4792 | 4792 | 62.6 % |
| system prompt | 41 | 41 | 0.5 % |
| earlier turns | 0 | 285 | 0.5 % |
| question | 21 | 47 | 0.3 % |
| tool calls | 32 | 194 | 0.7 % |
| tool results | 455 | 9740 | 28.7 % |
| earlier tool results | 0 | 1204 | 3.6 % |
| template and wrappers | 225 | 276 | 3.0 % |

Growth across the requests of a run (median prompt tokens):

* single turn, no tool call: request 1: 5064 (n=9)
* single turn, one tool call: request 1: 5066 (n=49), request 2: 6064 (n=49)
* single turn, two or more tool calls: request 1: 5072 (n=30), request 2: 7429 (n=30), request 3: 10609 (n=11), request 4: 13757 (n=3)
* multi-turn: request 1: 5060 (n=14), request 2: 5745 (n=14), request 3: 5959 (n=14), request 4: 10371 (n=11), request 5: 8922 (n=2), request 6: 8465 (n=1)

Time per request: median 3.2 s, p95 9.7 s. Runs 102: requests per run 2.32, time per run median 7.9 s, tool calls per question 1.81.
Repeated context: of all prompt tokens, 66.2 % is fixed text (tool schemas, system prompt, template and wrappers) sent on every request, 6.5 % is messages of earlier requests resent (question, earlier turns, tool calls and results), and 27.3 % is messages that are new in that request.
Output allowance: max_tokens 2,048 per request, so with a 65,536-token window (input and output together) a prompt may use at most 63,488 tokens. Largest prompt 43,836, headroom 19,652; requests over the prompt limit: 0; within 10 % of it: 0. Completion tokens: median 303, p95 896, max 1848; requests that used the whole allowance: 0.
Reconciliation with the chat template: the whole prompt rendered with the model's template and counted by the tokenizer, minus the server's prompt tokens, over 237 requests: median 0, min 0, max 0; exact in 237, within 1 token in 237.

Top 20 requests by prompt tokens:

| Question | Request | Prompt tokens |
|---|---|---|
| B024 | 4 | 43836 |
| B130 | 2 | 31215 |
| B025 | 2 | 28995 |
| B124 | 2 | 23011 |
| B275 | 2 | 22870 |
| B269 | 2 | 22447 |
| B264 | 3 | 22164 |
| B073 | 3 | 22152 |
| B259 | 4 | 21469 |
| B105 | 2 | 21246 |
| B257 | 4 | 21219 |
| B077 | 2 | 21036 |
| B129 | 2 | 20670 |
| B115 | 2 | 20489 |
| B262 | 4 | 14108 |
| B070 | 4 | 13757 |
| B221 | 4 | 13526 |
| B257 | 3 | 13391 |
| B259 | 3 | 13372 |
| B182 | 2 | 13302 |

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
| mcp | get_nasa_power_seasonal_cycle_at_location | 44 | 46 | 7962 | 8107 | 8124 |
| mcp | compare_nasa_power_periods_at_location | 10 | 10 | 2784 | 2812 | 2812 |
| mcp | compare_global_solar_atlas_pv_power_potential_between_locations | 23 | 28 | 1570 | 1578 | 1584 |
| mcp | list_available_solar_and_weather_data_sources_and_locations | 10 | 14 | 1195 | 1452 | 1452 |
| mcp | get_nasa_power_daily_solar_and_weather_at_location | 19 | 21 | 638 | 1594 | 1639 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_area_mean | 13 | 14 | 589 | 589 | 589 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_at_location | 66 | 90 | 546 | 557 | 557 |

## Tool results added together per request (tokens)

What one request carries from a tool: the sum of its results in that request (current turn only).

| Mode | Tool | Requests | Median | p95 | Max |
|---|---|---|---|---|---|
| mcp | get_nasa_power_seasonal_cycle_at_location | 30 | 8090 | 23842 | 32193 |
| mcp | compare_nasa_power_periods_at_location | 10 | 2784 | 2812 | 2812 |
| mcp | compare_global_solar_atlas_pv_power_potential_between_locations | 19 | 1574 | 4687 | 4731 |
| mcp | list_available_solar_and_weather_data_sources_and_locations | 14 | 1195 | 1452 | 1452 |
| mcp | get_nasa_power_daily_solar_and_weather_at_location | 19 | 638 | 1709 | 2338 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_area_mean | 14 | 589 | 589 | 589 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_at_location | 39 | 555 | 4321 | 4354 |

## Repeated content

Requests where the same tool result appears twice in one prompt: 6. By design the whole earlier conversation is resent on every request (the model is stateless); see the growth lines and the repeated-context line above.
