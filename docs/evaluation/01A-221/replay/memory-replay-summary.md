# 01A-221 conversation memory: replay on stored multi-turn runs

A replay, not a live result: the stored conversations are rebuilt offline and the request view of each stored request is counted. No request was sent and no tool was called.

Counting method for the view: the model's chat template and tokenizer (the pinned 01A-220 files). Memory version 01A-221.1; dialogue window 1 completed turn(s); at most 40 facts.

## Prompt tokens before and after

| Stored run | Requests | Before: max | After: max | Before: median | After: median |
|---|---|---|---|---|---|
| `01A-169/dry-run-mcp-2026-10-27-steps.json`, all requests | 59 | 21,361 | 18,997 | 5,559 | 5,315 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json`, follow-up turns only | 29 | 21,361 | 13,476 | 7,917 | 5,537 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json`, first request of a follow-up turn | 15 | 19,087 | 5,565 | 5,648 | 5,056 |
| `01A-216/final-format-all-affected/steps.json`, all requests | 118 | 11,308 | 9,087 | 6,702 | 5,610 |
| `01A-216/final-format-all-affected/steps.json`, follow-up turns only | 61 | 11,308 | 9,078 | 7,178 | 5,947 |
| `01A-216/final-format-all-affected/steps.json`, first request of a follow-up turn | 30 | 9,316 | 5,889 | 6,781 | 5,531 |
| `01A-223/01A-223-mcp-20261103-steps.json`, all requests | 56 | 21,469 | 13,761 | 5,926 | 5,665 |
| `01A-223/01A-223-mcp-20261103-steps.json`, follow-up turns only | 27 | 21,469 | 13,761 | 7,611 | 5,664 |
| `01A-223/01A-223-mcp-20261103-steps.json`, first request of a follow-up turn | 15 | 13,391 | 5,777 | 5,980 | 5,456 |

The first turn of a conversation is not changed by the memory (there is nothing to remember yet), so its requests cost the same before and after. The memory acts on the follow-up turns.

What the largest request after the change is made of (01A-169/dry-run-mcp-2026-10-27-steps.json, B256, request 2, 18,997 tokens): tool schemas 4,530, tool results of the current turn 14,067, fact ledger 0. The memory does not shorten the tool schemas or the current turn's tool results.

Size of the fact ledger in the follow-up turns: median 187 tokens, largest 521.

Check of the counting: the request as sent, rendered and counted locally, minus the server's prompt tokens, over 233 requests: min 0, max 0, exact in 233.

## Per conversation (largest request)

| Stored run | Question | User turns | Requests | Before: max | After: max | After: max in follow-up turns | Tool results not resent (last request) |
|---|---|---|---|---|---|---|---|
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B048 | 2 | 4 | 7,074 | 6,669 | 6,669 | 1 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B068 | 2 | 4 | 10,894 | 8,296 | 8,296 | 1 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B251 | 2 | 4 | 7,042 | 6,641 | 6,641 | 1 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B252 | 2 | 3 | 5,402 | 5,314 | 5,002 | 1 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B253 | 3 | 6 | 7,681 | 6,724 | 6,724 | 2 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B254 | 2 | 5 | 11,966 | 11,146 | 6,128 | 6 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B255 | 2 | 4 | 6,410 | 5,769 | 5,769 | 1 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B256 | 2 | 6 | 21,361 | 18,997 | 7,447 | 1 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B257 | 2 | 4 | 20,939 | 13,134 | 13,134 | 1 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B258 | 2 | 4 | 10,834 | 8,200 | 8,200 | 1 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B259 | 2 | 4 | 21,184 | 13,476 | 13,476 | 1 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B260 | 2 | 3 | 5,412 | 5,315 | 5,011 | 1 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B261 | 2 | 4 | 5,541 | 5,450 | 5,056 | 2 |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B262 | 2 | 4 | 13,618 | 13,214 | 13,214 | 1 |
| `01A-223/01A-223-mcp-20261103-steps.json` | B048 | 2 | 4 | 7,611 | 7,116 | 7,116 | 1 |
| `01A-223/01A-223-mcp-20261103-steps.json` | B068 | 2 | 4 | 11,096 | 8,498 | 8,498 | 1 |
| `01A-223/01A-223-mcp-20261103-steps.json` | B251 | 2 | 4 | 7,529 | 7,038 | 7,038 | 1 |
| `01A-223/01A-223-mcp-20261103-steps.json` | B252 | 2 | 3 | 5,811 | 5,666 | 5,321 | 1 |
| `01A-223/01A-223-mcp-20261103-steps.json` | B253 | 3 | 6 | 8,465 | 7,157 | 7,157 | 2 |
| `01A-223/01A-223-mcp-20261103-steps.json` | B254 | 2 | 5 | 11,018 | 10,074 | 6,424 | 5 |
| `01A-223/01A-223-mcp-20261103-steps.json` | B255 | 2 | 4 | 6,640 | 6,013 | 6,013 | 1 |
| `01A-223/01A-223-mcp-20261103-steps.json` | B256 | 2 | 4 | 7,614 | 6,768 | 6,201 | 1 |
| `01A-223/01A-223-mcp-20261103-steps.json` | B257 | 2 | 4 | 21,219 | 13,414 | 13,414 | 1 |
| `01A-223/01A-223-mcp-20261103-steps.json` | B258 | 2 | 4 | 11,189 | 8,555 | 8,555 | 1 |
| `01A-223/01A-223-mcp-20261103-steps.json` | B259 | 2 | 4 | 21,469 | 13,761 | 13,761 | 1 |
| `01A-223/01A-223-mcp-20261103-steps.json` | B260 | 2 | 3 | 5,818 | 5,667 | 5,327 | 1 |
| `01A-223/01A-223-mcp-20261103-steps.json` | B261 | 2 | 3 | 5,914 | 5,670 | 5,421 | 1 |
| `01A-223/01A-223-mcp-20261103-steps.json` | B262 | 2 | 4 | 14,108 | 13,614 | 13,614 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B048 | 2 | 4 | 6,777 | 6,351 | 6,351 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B068 | 2 | 4 | 9,287 | 7,652 | 7,652 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B251 | 2 | 5 | 6,873 | 6,376 | 6,376 | 2 |
| `01A-216/final-format-all-affected/steps.json` | B253 | 3 | 6 | 7,475 | 6,347 | 6,347 | 2 |
| `01A-216/final-format-all-affected/steps.json` | B254 | 2 | 4 | 8,606 | 7,787 | 6,406 | 3 |
| `01A-216/final-format-all-affected/steps.json` | B257 | 2 | 4 | 8,586 | 7,264 | 7,264 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B258 | 2 | 4 | 9,358 | 7,716 | 7,716 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B259 | 2 | 4 | 8,634 | 7,336 | 7,336 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B262 | 2 | 4 | 7,597 | 7,172 | 7,172 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B048 | 2 | 4 | 6,726 | 6,300 | 6,300 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B068 | 2 | 4 | 9,330 | 7,695 | 7,695 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B251 | 2 | 4 | 6,842 | 6,420 | 6,420 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B253 | 3 | 6 | 7,528 | 6,402 | 6,402 | 2 |
| `01A-216/final-format-all-affected/steps.json` | B254 | 2 | 4 | 8,662 | 7,787 | 6,462 | 3 |
| `01A-216/final-format-all-affected/steps.json` | B257 | 2 | 4 | 8,596 | 7,274 | 7,274 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B258 | 2 | 5 | 11,191 | 9,087 | 7,549 | 2 |
| `01A-216/final-format-all-affected/steps.json` | B259 | 2 | 4 | 8,645 | 7,347 | 7,347 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B262 | 2 | 4 | 7,661 | 7,236 | 7,236 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B048 | 2 | 4 | 6,723 | 6,297 | 6,297 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B068 | 2 | 4 | 9,231 | 7,596 | 7,596 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B251 | 2 | 4 | 6,682 | 6,260 | 6,260 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B253 | 3 | 6 | 7,592 | 6,434 | 6,434 | 2 |
| `01A-216/final-format-all-affected/steps.json` | B254 | 2 | 4 | 7,751 | 6,888 | 6,353 | 2 |
| `01A-216/final-format-all-affected/steps.json` | B257 | 2 | 4 | 8,578 | 7,256 | 7,256 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B258 | 2 | 5 | 11,308 | 9,087 | 7,666 | 2 |
| `01A-216/final-format-all-affected/steps.json` | B259 | 2 | 5 | 10,376 | 9,078 | 9,078 | 1 |
| `01A-216/final-format-all-affected/steps.json` | B262 | 2 | 4 | 7,587 | 7,162 | 7,162 | 1 |

## Checks on every stored request

* Requests replayed: 233, in 55 stored runs.
* Requests whose view resends an earlier turn's tool result, or leaves a tool-call ID without its result or its call: 0.

## Facts needed by the follow-up question

What each follow-up needs was written by hand from the wording of the conversation (`FOLLOW_UP_NEEDS` in `scripts/evaluation/memory_replay.py`), not from the expected answers. A need is met when one ledger fact with a value matches it.

| Stored run | Question | Facts in the ledger | Needs met | Missing |
|---|---|---|---|---|
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B048 | 1 | 1 of 1 |  |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B068 | 3 | 2 of 2 |  |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B251 | 1 | 1 of 1 |  |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B252 | 1 | 1 of 1 |  |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B253 | 2 | 2 of 2 |  |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B254 | 6 | 3 of 3 |  |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B255 | 1 | 1 of 1 |  |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B256 | 2 | 1 of 1 |  |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B257 | 1 | 1 of 1 |  |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B258 | 3 | 2 of 2 |  |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B259 | 1 | 1 of 1 |  |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B260 | 1 | 1 of 1 |  |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B261 | 2 | 1 of 1 |  |
| `01A-169/dry-run-mcp-2026-10-27-steps.json` | B262 | 1 | 1 of 1 |  |
| `01A-223/01A-223-mcp-20261103-steps.json` | B048 | 1 | 1 of 1 |  |
| `01A-223/01A-223-mcp-20261103-steps.json` | B068 | 3 | 2 of 2 |  |
| `01A-223/01A-223-mcp-20261103-steps.json` | B251 | 1 | 1 of 1 |  |
| `01A-223/01A-223-mcp-20261103-steps.json` | B252 | 1 | 1 of 1 |  |
| `01A-223/01A-223-mcp-20261103-steps.json` | B253 | 2 | 2 of 2 |  |
| `01A-223/01A-223-mcp-20261103-steps.json` | B254 | 5 | 3 of 3 |  |
| `01A-223/01A-223-mcp-20261103-steps.json` | B255 | 1 | 1 of 1 |  |
| `01A-223/01A-223-mcp-20261103-steps.json` | B256 | 2 | 1 of 1 |  |
| `01A-223/01A-223-mcp-20261103-steps.json` | B257 | 1 | 1 of 1 |  |
| `01A-223/01A-223-mcp-20261103-steps.json` | B258 | 3 | 2 of 2 |  |
| `01A-223/01A-223-mcp-20261103-steps.json` | B259 | 1 | 1 of 1 |  |
| `01A-223/01A-223-mcp-20261103-steps.json` | B260 | 1 | 1 of 1 |  |
| `01A-223/01A-223-mcp-20261103-steps.json` | B261 | 1 | 1 of 1 |  |
| `01A-223/01A-223-mcp-20261103-steps.json` | B262 | 1 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B048 | 1 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B068 | 3 | 2 of 2 |  |
| `01A-216/final-format-all-affected/steps.json` | B251 | 2 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B253 | 2 | 2 of 2 |  |
| `01A-216/final-format-all-affected/steps.json` | B254 | 6 | 3 of 3 |  |
| `01A-216/final-format-all-affected/steps.json` | B257 | 1 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B258 | 3 | 2 of 2 |  |
| `01A-216/final-format-all-affected/steps.json` | B259 | 1 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B262 | 1 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B048 | 1 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B068 | 3 | 2 of 2 |  |
| `01A-216/final-format-all-affected/steps.json` | B251 | 1 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B253 | 2 | 2 of 2 |  |
| `01A-216/final-format-all-affected/steps.json` | B254 | 6 | 3 of 3 |  |
| `01A-216/final-format-all-affected/steps.json` | B257 | 1 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B258 | 3 | 2 of 2 |  |
| `01A-216/final-format-all-affected/steps.json` | B259 | 1 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B262 | 1 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B048 | 1 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B068 | 3 | 2 of 2 |  |
| `01A-216/final-format-all-affected/steps.json` | B251 | 1 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B253 | 2 | 2 of 2 |  |
| `01A-216/final-format-all-affected/steps.json` | B254 | 5 | 3 of 3 |  |
| `01A-216/final-format-all-affected/steps.json` | B257 | 1 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B258 | 3 | 2 of 2 |  |
| `01A-216/final-format-all-affected/steps.json` | B259 | 1 | 1 of 1 |  |
| `01A-216/final-format-all-affected/steps.json` | B262 | 1 | 1 of 1 |  |

## The ledgers of B253 and B256

`01A-169/dry-run-mcp-2026-10-27-steps.json`, B253, as sent in the last turn:

```text
Conversation memory, kept by the client. The lines below are the facts established in earlier turns of this conversation. They come only from tool results and from the user's own words. Earlier tool results are not sent again. If you need a value that is not listed here, call a tool again. Do not guess a value.
- [turn 1, user] "What is the typical solar PV potential in Madrid?"
- [turn 1, call_1] Madrid, Spain; PVOUT; long-term average; value: 4.5320000648498535 kWh/kWp/day; status available
- [turn 2, call_2] Berlin, Germany; PVOUT; long-term average; value: 2.931999921798706 kWh/kWp/day; status available
```

`01A-169/dry-run-mcp-2026-10-27-steps.json`, B256, as sent in the last turn:

```text
Conversation memory, kept by the client. The lines below are the facts established in earlier turns of this conversation. They come only from tool results and from the user's own words. Earlier tool results are not sent again. If you need a value that is not listed here, call a tool again. Do not guess a value.
- [turn 1, call_1] Phoenix, US; T2M_MAX; 2023-07-26; highest daily value in 2023-07-01 to 2023-07-31: 47.49 degC; status available; series of 31 daily values, 31 with a value; only the highest and the lowest are kept, call the tool again for any other day
- [turn 1, call_1] Phoenix, US; T2M_MAX; 2023-07-31; lowest daily value in 2023-07-01 to 2023-07-31: 40.51 degC; status available; series of 31 daily values, 31 with a value; only the highest and the lowest are kept, call the tool again for any other day
```

`01A-223/01A-223-mcp-20261103-steps.json`, B253, as sent in the last turn:

```text
Conversation memory, kept by the client. The lines below are the facts established in earlier turns of this conversation. They come only from tool results and from the user's own words. Earlier tool results are not sent again. If you need a value that is not listed here, call a tool again. Do not guess a value.
- [turn 1, user] "What is the typical solar PV potential in Madrid?"
- [turn 1, call_1] Madrid, Spain; PVOUT; long-term average; value: 4.5320000648498535 kWh/kWp/day; status available
- [turn 2, call_2] Berlin, Germany; PVOUT; long-term average; value: 2.931999921798706 kWh/kWp/day; status available
```

`01A-223/01A-223-mcp-20261103-steps.json`, B256, as sent in the last turn:

```text
Conversation memory, kept by the client. The lines below are the facts established in earlier turns of this conversation. They come only from tool results and from the user's own words. Earlier tool results are not sent again. If you need a value that is not listed here, call a tool again. Do not guess a value.
- [turn 1, call_1] Phoenix, US; air_temperature_daily_maximum (T2M_MAX); 2023-07-26; highest daily value in 2023-07-01 to 2023-07-31: 47.49 degC; status available; series of 31 daily values, 31 with a value; only the highest and the lowest are kept, call the tool again for any other day
- [turn 1, call_1] Phoenix, US; air_temperature_daily_maximum (T2M_MAX); 2023-07-31; lowest daily value in 2023-07-01 to 2023-07-31: 40.51 degC; status available; series of 31 daily values, 31 with a value; only the highest and the lowest are kept, call the tool again for any other day
```

`01A-216/final-format-all-affected/steps.json`, B253, as sent in the last turn:

```text
Conversation memory, kept by the client. The lines below are the facts established in earlier turns of this conversation. They come only from tool results and from the user's own words. Earlier tool results are not sent again. If you need a value that is not listed here, call a tool again. Do not guess a value.
- [turn 1, user] "What is the typical solar PV potential in Madrid?"
- [turn 1, call_1] Madrid, Spain; PVOUT; long-term average; value: 4.5320000648498535 kWh/kWp/day; status available
- [turn 2, call_2] Berlin, Germany; PVOUT; long-term average; value: 2.931999921798706 kWh/kWp/day; status available
```
