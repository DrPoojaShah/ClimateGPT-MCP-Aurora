# Token profile

Method: tokenizer. Requests: 605. Step files: 5. Runs skipped (no recorded context): 0.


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

Requests 488; prompt tokens median 5572, p90 12810, max 43836; over 5,000: 404 (83 %), over 8,000: 89, over 10,000: 71.

| Component | Median tokens | p95 | Share of all prompt tokens |
|---|---|---|---|
| tool schemas | 4792 | 4792 | 67.0 % |
| system prompt | 41 | 41 | 0.6 % |
| earlier turns | 0 | 209 | 0.3 % |
| question | 22 | 45 | 0.3 % |
| tool calls | 32 | 186 | 0.7 % |
| tool results | 48 | 8090 | 25.5 % |
| earlier tool results | 0 | 554 | 2.3 % |
| template and wrappers | 225 | 274 | 3.2 % |

Growth across the requests of a run (median prompt tokens):

* single turn, no tool call: request 1: 5060 (n=20)
* single turn, one tool call: request 1: 5054 (n=140), request 2: 6404 (n=140)
* single turn, two or more tool calls: request 1: 5067 (n=46), request 2: 6712 (n=46), request 3: 10208 (n=22), request 4: 13642 (n=8)
* multi-turn: request 1: 5060 (n=16), request 2: 5678 (n=16), request 3: 6027 (n=16), request 4: 10371 (n=13), request 5: 11018 (n=3), request 6: 11462 (n=2)

Time per request: median 3.1 s, p95 8.3 s. Runs 222: requests per run 2.20, time per run median 6.9 s, tool calls per question 1.52.
Repeated context: of all prompt tokens, 70.8 % is fixed text (tool schemas, system prompt, template and wrappers) sent on every request, 5.3 % is messages of earlier requests resent (question, earlier turns, tool calls and results), and 23.9 % is messages that are new in that request.
Output allowance: max_tokens 2,048 per request, so with a 65,536-token window (input and output together) a prompt may use at most 63,488 tokens. Largest prompt 43,836, headroom 19,652; requests over the prompt limit: 0; within 10 % of it: 0. Completion tokens: median 299, p95 898, max 1848; requests that used the whole allowance: 0.
Reconciliation with the chat template: the whole prompt rendered with the model's template and counted by the tokenizer, minus the server's prompt tokens, over 488 requests: median 0, min 0, max 0; exact in 488, within 1 token in 488.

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
| R11 | 4 | 22073 |
| B259 | 4 | 21469 |
| B105 | 2 | 21246 |
| B257 | 4 | 21219 |
| B077 | 2 | 21036 |
| B129 | 2 | 20670 |
| B115 | 2 | 20489 |
| P-B082 | 4 | 16182 |
| P-B047-B048 | 6 | 14459 |
| P-B082 | 3 | 14410 |
| B262 | 4 | 14108 |
| R11 | 3 | 13992 |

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
| mcp | get_nasa_power_seasonal_cycle_at_location | 72 | 79 | 7793 | 8103 | 8124 |
| mcp | compare_nasa_power_periods_at_location | 19 | 19 | 2779 | 2812 | 2812 |
| mcp | compare_global_solar_atlas_pv_power_potential_between_locations | 36 | 42 | 1564 | 1578 | 1584 |
| mcp | list_available_solar_and_weather_data_sources_and_locations | 31 | 41 | 1452 | 1452 | 1452 |
| mcp | get_nasa_power_daily_solar_and_weather_at_location | 62 | 79 | 650 | 1588 | 1641 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_area_mean | 18 | 20 | 589 | 589 | 589 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_at_location | 98 | 123 | 545 | 557 | 557 |

## Tool results added together per request (tokens)

What one request carries from a tool: the sum of its results in that request (current turn only).

| Mode | Tool | Requests | Median | p95 | Max |
|---|---|---|---|---|---|
| mcp | get_nasa_power_seasonal_cycle_at_location | 60 | 7886 | 16478 | 32193 |
| mcp | compare_nasa_power_periods_at_location | 19 | 2779 | 2812 | 2812 |
| mcp | compare_global_solar_atlas_pv_power_potential_between_locations | 30 | 1572 | 4682 | 4731 |
| mcp | list_available_solar_and_weather_data_sources_and_locations | 41 | 1452 | 1452 | 1452 |
| mcp | get_nasa_power_daily_solar_and_weather_at_location | 56 | 860 | 2556 | 3822 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_area_mean | 20 | 589 | 589 | 589 |
| mcp | get_global_solar_atlas_annual_pv_power_potential_at_location | 60 | 554 | 4321 | 4953 |

## Repeated content

Requests where the same tool result appears twice in one prompt: 12. By design the whole earlier conversation is resent on every request (the model is stateless); see the growth lines and the repeated-context line above.
