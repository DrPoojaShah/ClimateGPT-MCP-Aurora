# Token profile

Method: tokenizer. Requests: 351. Step files: 2. Runs skipped (no recorded context): 0.


## Mode: baseline

Requests 351; prompt tokens median 60, p90 151, max 638; over 5,000: 0 (0 %), over 8,000: 0, over 10,000: 0.

| Component | Median tokens | p95 | Share of all prompt tokens |
|---|---|---|---|
| tool schemas | 0 | 0 | 0.0 % |
| system prompt | 20 | 20 | 24.9 % |
| earlier turns | 0 | 154 | 25.8 % |
| question | 20 | 47 | 28.9 % |
| tool calls | 0 | 0 | 0.0 % |
| tool results | 0 | 0 | 0.0 % |
| earlier tool results | 0 | 0 | 0.0 % |
| template and wrappers | 15 | 25 | 20.4 % |

Growth across the requests of a run (median prompt tokens):

* single turn, no tool call: request 1: 58 (n=264)
* multi-turn: request 1: 50 (n=42), request 2: 186 (n=42), request 3: 480 (n=3)

Time per request: median 6.6 s, p95 16.0 s. Runs 306: requests per run 1.15, time per run median 7.3 s, tool calls per question 0.00.
Repeated context: of all prompt tokens, 45.3 % is fixed text (tool schemas, system prompt, template and wrappers) sent on every request, 4.9 % is messages of earlier requests resent (question, earlier turns, tool calls and results), and 49.8 % is messages that are new in that request.
Output allowance: max_tokens 2,048 per request, so with a 65,536-token window (input and output together) a prompt may use at most 63,488 tokens. Largest prompt 638, headroom 62,850; requests over the prompt limit: 0; within 10 % of it: 0. Completion tokens: median 811, p95 2048, max 2048; requests that used the whole allowance: 26.
Reconciliation with the chat template: the whole prompt rendered with the model's template and counted by the tokenizer, minus the server's prompt tokens, over 351 requests: median 0, min 0, max 0; exact in 351, within 1 token in 351.

Top 20 requests by prompt tokens:

| Question | Request | Prompt tokens |
|---|---|---|
| B253 | 3 | 638 |
| B253 | 3 | 480 |
| B262 | 2 | 363 |
| B260 | 2 | 357 |
| B253 | 2 | 340 |
| B254 | 2 | 329 |
| B254 | 2 | 283 |
| B253 | 3 | 274 |
| B254 | 2 | 272 |
| B260 | 2 | 271 |
| B251 | 2 | 266 |
| B048 | 2 | 256 |
| B253 | 2 | 256 |
| B251 | 2 | 256 |
| B048 | 2 | 242 |
| B068 | 2 | 233 |
| B259 | 2 | 223 |
| B068 | 2 | 212 |
| B262 | 2 | 210 |
| B252 | 2 | 204 |

## Tool schemas (tokens per request, sent every time)

Counted as the chat template writes them: default JSON separators, without `additionalProperties`. The component table adds one newline per tool to this sum.

| Mode | Tool | Tokens |
|---|---|---|

## Tool results, one result at a time (tokens)

Every distinct tool call once, however many requests carry its result ("In requests" counts each result once per request that carries it in the current turn).

| Mode | Tool | Calls | In requests | Median | p95 | Max |
|---|---|---|---|---|---|---|

## Tool results added together per request (tokens)

What one request carries from a tool: the sum of its results in that request (current turn only).

| Mode | Tool | Requests | Median | p95 | Max |
|---|---|---|---|---|---|

## Repeated content

Requests where the same tool result appears twice in one prompt: 0. By design the whole earlier conversation is resent on every request (the model is stateless); see the growth lines and the repeated-context line above.
