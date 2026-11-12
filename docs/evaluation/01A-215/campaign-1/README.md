# 01A-225: Token profile of Campaign 1 (optimised version)

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-225 (follow-up to 01A-215)

Status: **complete, 12 November 2026.** Both halves of Campaign 1 are profiled (baseline and MCP), for the full bank and, like for
like with the before sample, for the 102 paired questions. Results are in the four folders below. The step files themselves are
committed with the Campaign 1 evidence (`docs/evaluation/01A-171/`), not here.

## Method

The same script and method as the before sample ([`../README.md`](../README.md)): `scripts/evaluation/token_profile.py`, method
"tokenizer", with the pinned Qwen3.6-35B-A3B files:

| File | SHA-256 |
|---|---|
| `tokenizer.json` | `5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42` |
| `tokenizer_config.json` | `5186f0defcd7f232382c7f0aebcd2252d073bb921ab240e407b7ae8745d2b29b` |

Campaign 1 ran at main commit `bc10701d0eb7cc7ff4a7ca93a542e3fb91cc4e39` with the question bank `c0df5115…8b59` (see
[`../../01A-224/README.md`](../../01A-224/README.md)). The step files were read from `/srv/team-aurora/campaign1/` on the Aurora VM
after `sha256sum -c SHA256SUMS` passed.

Reconciliation: for every request the whole prompt rendered with the model's chat template and counted by the tokenizer equals the
server's prompt tokens (difference 0 in all 876 baseline, 1,776 MCP and, in the paired profiles, 351 and 708 requests).

### Preparing the step files

Two things in the Campaign 1 files need care (both are described in `docs/evaluation/01A-171/README.md`):

* The first MCP file (`RUN-mcp-B001-B069-steps.json`) holds one failed run, B022 repeat 1 (`connection_error`). The resume file has
  the successful run, so the failed record is dropped (21 records remain in the first file).
* The rerun file of B001 to B021 (`-resume2`) labels its two repeats 1 and 2; they are repeats 2 and 3. The repeat number is
  increased by one.

For the like-for-like profiles only the 102 questions of `docs/evaluation/01A-222/sample.csv` are kept, with all three repeats
(baseline 306 runs, MCP 306 runs). Nothing else in the step files is changed:

```bash
python3 - <<'E'
import csv, json, glob, os
ids = {r["bank_id"] for r in csv.DictReader(open("docs/evaluation/01A-222/sample.csv"))}
for f in sorted(glob.glob("/srv/team-aurora/campaign1/RUN-*-steps.json")):
    d = json.load(open(f)); name = os.path.basename(f); recs = d["records"]
    if "resume2" in name:
        for r in recs: r["repeat"] += 1
    if name == "RUN-mcp-B001-B069-steps.json":
        recs = [r for r in recs if r["question_id"] != "B022"]
    d["records"] = [r for r in recs if r["question_id"] in ids]   # full bank: keep all of recs
    json.dump(d, open("paired/" + name, "w"))
E
python3 -m scripts.evaluation.token_profile --steps paired/RUN-mcp-*-steps.json \
    --tokenizer tokenizer.json --chat-template tokenizer_config.json --out mcp-paired-102
```

| Folder | Input | Runs / requests |
|---|---|---|
| [`baseline-full-bank/`](baseline-full-bank/) | 2 baseline step files, all 277 questions | 831 / 876 |
| [`baseline-paired-102/`](baseline-paired-102/) | the same, 102 paired questions | 306 / 351 |
| [`mcp-full-bank/`](mcp-full-bank/) | 6 MCP step files, all 277 questions | 831 / 1,776 |
| [`mcp-paired-102/`](mcp-paired-102/) | the same, 102 paired questions | 306 / 708 |

Each folder has `profile.md` (the summary) and `requests.csv` (one row per model request).

## Before and after, 102 paired questions

Before = the first freeze (`7d2da23`), one repeat of the 102 questions ([`../before-sample/`](../before-sample/)). After = Campaign 1,
three repeats of the same 102 question ids. The question bank changed in four rows between the freezes (B016, B017, B024, B025;
01A-224), so the ids are the same but not every question is byte-identical.

| Measure | Before sample | Campaign 1 | Change |
|---|---:|---:|---:|
| **MCP mode** | | | |
| Runs / model requests | 102 / 237 | 306 / 708 | |
| Prompt tokens, median | 5,678 | 5,609 | −1 % |
| Prompt tokens, p90 | 13,181 | 8,528 | −35 % |
| Prompt tokens, **p95** | 20,743 | **9,586** | **−54 %** |
| Prompt tokens, max | 43,836 | 25,061 | −43 % |
| Requests over 5,000 tokens | 237 (100 %) | 708 (100 %) | none |
| Requests over 8,000 tokens | 53 (22.4 %) | 88 (12.4 %) | −45 % of the share |
| Requests over 10,000 tokens | 41 (17.3 %) | 32 (4.5 %) | −74 % of the share |
| Tool schemas (tokens in every request; share of all prompt tokens) | 4,792 (62.6 %) | 4,792 (75.8 %) | unchanged |
| Tool results per request, median / p95 (share of all prompt tokens) | 455 / 9,740 (28.7 %) | 222 / 4,042 (15.4 %) | p95 −58 % |
| Earlier tool results resent (share of all prompt tokens) | 3.6 % | 2.5 % | |
| Template and wrappers, median | 225 | 225 | none |
| Requests per run | 2.32 | 2.31 | none |
| Time per run, median | 7.9 s | 6.8 s | −14 % |
| **Baseline mode** | | | |
| Prompt tokens, median / p90 / p95 / max | 60 / 142 / 209 / 870 | 60 / 151 / 211 / 638 | |
| Requests per run; time per run, median | 1.15; 7.1 s | 1.15; 7.3 s | none |

The `profile.md` files print the p90 of the prompt tokens; the p95 above is computed from the `requests.csv` of each folder with the same function as the script (`pct`), and the before-sample value 20,743 is the one in `../before-sample/requests.csv`.

Whole bank, MCP (831 runs, 1,776 requests): prompt tokens median 5,599, p90 8,504, p95 9,470, max 25,061; 210 requests over 8,000 (11.8 %) and
75 over 10,000 (4.2 %); tool schemas 76.7 % and tool results 16.3 % of all prompt tokens; 2.14 requests and 1.76 tool calls per
run; time per run median 6.4 s. Completion tokens: median 316, p95 950; 7 requests used the whole 2,048-token output allowance
(26 baseline requests in the paired sample and 66 in the full bank did).

Every MCP request is above the partner's 5,000-token guidance, before and after: the first request alone is about 5,060 tokens
(median 5,062 to 5,077 by type of question), of which the tool schemas are 4,792. No request is near the 65,536-token window.

## Ranked reductions of the before sample, checked against Campaign 1

Each reduction of [`../README.md`](../README.md#ranked-reductions) is checked against the per-result medians of the two
profiles ("Tool results, one result at a time" in each `profile.md`). Savings in tokens are scaled from the before sample's counts.

| Rank | Reduction | Estimate (before sample) | Measured in Campaign 1 |
|---|---|---|---|
| 1 | Compact seasonal-cycle result | 7,962 to about 450 per result; about 372,000 tokens; requests over 10,000 from 41 to 10 | Done. 7,962 to **1,615** per result (−80 %; p95 8,107 to 1,647). About 318,000 tokens saved on the before sample's counts, about 85 % of the estimate: the final format keeps more information than the offline estimate assumed. Requests over 10,000 tokens: 17.3 % to 4.5 %, equal to about 11 of the 41, against the estimate of 10 |
| 2 | Shorten the tool schemas | below 3,000 tokens; about 425,000 tokens; requests over 10,000 to 33 | **Not done.** The schemas are unchanged: 4,792 tokens, the same hash as at the first freeze. This is the largest remaining reduction and a variant of Campaign 2 |
| 3 | Compact compare-periods and compare-places results | 2,784 to about 860 and 1,570 to about 240; about 27,000 and 42,000 tokens | Done, less than estimated. 2,784 to **1,855** (−33 %) and 1,570 to **867** (−45 %): about 13,000 and 22,000 tokens, about half of the estimate |
| 4 | Do not resend earlier tool results in full | up to about 65,000 tokens (about 32,000 overlap with rank 1) | **Not done.** The share of earlier results fell from 3.6 % to 2.5 % only because the results are smaller |
| 5 | Chat template text | about 225 tokens per request, not reducible | Unchanged: 225 tokens |

Other results are close to the before sample (median per result, before to after): daily 638 to 671, sources list 1,195 to 1,242,
GSA area mean 589 to 515, GSA point value 546 to 479. The last two are lower although they were not among the compacted tools;
this was not investigated.

## Requests above 10,000 tokens, and their cause

75 of the 1,776 MCP requests (4.2 %) are above 10,000 tokens (analysis of `mcp-full-bank/requests.csv`):

* All are later rounds of a run: 15 are the second request, 30 the third, 23 the fourth, 5 the fifth and 2 the sixth. 67 belong to
  single questions with two or more tool calls and 8 to multi-turn conversations.
* The cause is accumulation: every tool result is sent again in each following request. In these 75 requests the tool results
  (new and earlier) are a median 56 % of the prompt, on top of the 4,792 tokens of tool schemas.
* The full list is in [`mcp-full-bank/requests-over-10000.csv`](mcp-full-bank/requests-over-10000.csv): one row per request with the
  question, repeat, round, prompt tokens, tool-schema tokens, tool results of this turn, results of earlier turns, their share of the
  prompt and the cause. Cause rule: the second request of a run is large because of **one large tool result** returned in the first
  round; from the third request on, **the results of several rounds have accumulated**; results of earlier turns resent are named
  where they are 1,000 tokens or more.
* The 75 requests belong to 34 questions (number of requests per question): B107 (5), B024 (4), B257 (4), B269 (4), B274 (4), B015 (3), B018 (3), B025 (3), B047 (3), B074 (3), B130 (3), B258 (3), B264 (3), B265 (3), B272 (3), B273 (3), B032 (2), B061 (2), B123 (2), B010 (1), B012 (1), B021 (1), B026 (1), B033 (1), B076 (1), B082 (1), B115 (1), B124 (1), B129 (1), B192 (1), B250 (1), B254 (1), B268 (1), B270 (1).
  B024 is the question that stops without an answer in about 4 of 10 runs (`../../01A-216/b024-10v10/`).
* The largest request is 25,061 tokens: 38,427 below the limit.

## Summary

Compaction removed most of the tail: requests over 10,000 tokens fell by about three quarters, the largest request by 43 % and the
p95 of the tool results by 58 %, and a run is about 14 % faster. The median request did not move (5,678 to 5,609), because it is
dominated by the 4,792-token tool schemas, which are unchanged. The next reduction by size is therefore the schemas (rank 2),
then the remaining large results and resending earlier results (rank 4).
