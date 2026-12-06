# 01A-182: Results of Campaign 1 by configuration, category, difficulty and persona

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-182

Status: **complete except review and merge, 14 November 2026.** The token and run-time results of Campaign 1 and Campaign 2, the accuracy results of
Campaign 1 from the final verdicts of the human review and the two AI graders (`../01A-172/campaign1/graded.json`), and the table of failures by question
(from `../01A-177/` and `../01A-209/`) are in this version. Every accuracy number in the tables file is produced by `analyse_campaign1_182.py` from the final verdict of each run.

## What this folder answers

Campaign 1 ran the full question bank (277 questions) without tools (baseline) and with the seven Aurora MCP tools (MCP), three
repeats each, on the optimised version that was re-frozen on 11 November (`../01A-224/README.md`). The before measurement is the
102-question sample on the first frozen version (`../01A-223/`). The card asks for the accuracy, the size of the requests and the
time of the runs, side by side. After the partner meeting of 3 November the size and the time are results next to accuracy.

| Question | Where | Status |
|---|---|---|
| How many tokens does a request use, before and after? | below, from [`../01A-215/campaign-1/`](../01A-215/campaign-1/README.md) | final |
| What did Campaign 2 (short tool descriptions, today's date, conversation memory) change in tokens and time? | below, from [`../01A-174/`](../01A-174/README.md) | tokens and time are measured; automatic checklist grading was 701/831 runs (84.4%), not a human-reviewed result |
| How long does a run take, and why did the campaigns take longer than the partner expected? | below | final |
| How accurate is each mode, by category, difficulty and persona? | [Accuracy results](#accuracy-results-final-verdicts) and [`campaign1-results-tables.md`](campaign1-results-tables.md) | final (Campaign 1) |
| How much do the three repeats differ? | [Accuracy results](#accuracy-results-final-verdicts) | final |
| Is the difference between baseline and MCP larger than chance? | [Accuracy results](#accuracy-results-final-verdicts) (paired test) | final |
| Which failures come from the context, from the model, or are unclear? | [Failures by question](#failures-by-question) and [`campaign1-failures-by-question.md`](campaign1-failures-by-question.md) | final for the 13 questions that have a diagnosis; 74 are not diagnosed |

## Inputs

* Campaign 1 evidence: [`../01A-171/`](../01A-171/README.md) (commit `bc10701`, question bank `c0df5115…`, 1,662 runs). Two things need
  care when reading it: the failed run B022 repeat 1 is dropped (the resume file has the successful run), and the rerun repeats of
  B001 to B021 are labelled 1 and 2 in `RUN-mcp-B001-B069-resume2*.json` but are repeats 2 and 3.
* Campaign 2 evidence: [`../01A-174/`](../01A-174/README.md) (commit `7e61521`, same question bank and NASA POWER data version as Campaign 1, MCP mode only, 831 runs, 1,755 requests; short tool schemas, today's date and ledger memory on). Its token and time numbers below are computed from the four batch files in `../01A-174/evidence/campaign2/` with the same method as the other columns (sum of request latencies per run). Its grading result is automatic: 701/831 runs passed (84.4%); it is not human-adjudicated and is not part of the Campaign 1 final-verdict tables.
* Token profiles: [`../01A-215/before-sample/`](../01A-215/before-sample/) and [`../01A-215/campaign-1/`](../01A-215/campaign-1/).
* The 102 paired questions: [`../01A-222/sample.csv`](../01A-222/sample.csv). The question bank changed in four rows between the two
  freezes (B016, B017, B024, B025; `../01A-224/README.md`), so the ids are the same but not every question is word for word identical.

## Tokens per request, before and after (MCP mode, same 102 questions)

![Prompt tokens per request before and after](figures/figure3_tokens_per_request_before_after.png)

*Figure 3. Prompt tokens per request in MCP mode: before sample (237 requests), Campaign 1 (708 requests) and Campaign 2 (695 requests) on the same 102 questions. The dashed lines are the partner's guidance, a target of under 5,000 tokens and a maximum of 8,000 per request, not a threshold.*

| Measure | Before sample | Campaign 1 | Change | Campaign 2 | Change from Campaign 1 |
|---|---:|---:|---:|---:|---:|
| Runs / model requests | 102 / 237 | 306 / 708 | | 306 / 695 | |
| Prompt tokens, median | 5,678 | 5,609 | −1 % | 4,374 | −22 % |
| Prompt tokens, p90 | 13,181 | 8,528 | −35 % | 6,518 | −24 % |
| Prompt tokens, p95 | 20,743 | 9,586 | −54 % | 8,176 | −15 % |
| Prompt tokens, max | 43,836 | 25,061 | −43 % | 21,877 | −13 % |
| Requests over 5,000 tokens | 100 % | 100 % | none | 30.5 % | −69.5 points |
| Requests over 8,000 tokens | 22.4 % | 12.4 % | −45 % | 5.5 % | −56 % |
| Requests over 10,000 tokens | 17.3 % | 4.5 % | −74 % | 2.0 % | −56 % |
| Requests per run | 2.32 | 2.31 | none | 2.27 | none |
| Tool calls per question | 1.81 | 1.92 | +6 % | 1.90 | none |

The before sample has one repeat of each question (102 runs) and Campaign 1 and Campaign 2 have three (306 runs each), so the before column is built from fewer runs. Campaign 2 changed three things at once (short tool descriptions and schemas, today's date in the system prompt, and conversation memory, which only matters for the 14 multi-turn questions), so its change cannot be attributed to one of them.

Baseline mode (no tools), same 102 questions, and Campaign 1 and Campaign 2 on the whole bank (Campaign 2 ran in MCP mode only; on the full bank the share of requests over 5,000 tokens is 100 % in Campaign 1 and 31.2 % in Campaign 2, over 8,000 tokens 11.8 % and 6.0 %, over 10,000 tokens 4.2 % and 2.3 %):

| Measure | Baseline, before sample | Baseline, Campaign 1 (paired 102) | Baseline, Campaign 1 (full bank) | MCP, Campaign 1 (full bank) | MCP, Campaign 2 (full bank) |
|---|---:|---:|---:|---:|---:|
| Runs / model requests | 102 / 117 | 306 / 351 | 831 / 876 | 831 / 1,776 | 831 / 1,755 |
| Prompt tokens, median | 60 | 60 | 58 | 5,599 | 4,269 |
| Prompt tokens, p95 | 209 | 211 | 95 | 9,470 | 8,234 |
| Prompt tokens, max | 870 | 638 | 638 | 25,061 | 21,877 |
| Requests per run | 1.15 | 1.15 | 1.05 | 2.14 | 2.11 |
| Tool calls per question | 0 | 0 | 0 | 1.76 | 1.75 |


Where the tokens go, MCP mode, same 102 questions (share of all prompt tokens; from the `profile.md` files in `../01A-215/`):

| Component | Before sample | Campaign 1 | Note |
|---|---:|---:|---|
| Tool descriptions | 62.6 % | 75.8 % | 4,792 tokens in every request, unchanged |
| Tool results in this request | 28.7 % | 15.4 % | 95th percentile per request 9,740 before and 4,042 after |
| Earlier tool results resent | 3.6 % | 2.5 % | |
| System prompt | 0.5 % | 0.6 % | 41 tokens in every request |
| Conversation history (earlier turns) | 0.5 % | 0.6 % | |
| Question and the model's tool calls | 1.0 % | 1.3 % | |
| Chat template and wrappers | 3.0 % | 3.7 % | median 225 tokens per request (95th percentile 276 before, 286 after) |
| Output allowance (not part of the prompt) | 2,048 tokens per request | 2,048 tokens per request | The window is 65,536 tokens, input and output together, so a prompt may use at most 63,488 tokens |

Campaign 2 uses the short tool descriptions: counted offline, the tool schemas are 3,634 tokens against 4,785 (`../archive/system-prompt-date-schema-optimisation/README.md`). The two counts of the default descriptions differ by 7 tokens, one newline per tool, as `../01A-215/README.md` states (the seven schemas add up to 4,785, the template's newlines add 7): 4,792 is the tool-schemas column of the request profile, and 4,785 is the offline count of the schemas as the template writes them. The component split of the Campaign 2 requests itself was not computed.

The baseline is unchanged (median 60 tokens, no request over any limit), so
the differences come from the tool side. The median request did not move because it is dominated by the tool descriptions; in Campaign 1 every MCP
request was above the partner's target of under 5,000 tokens, before and after the compaction; in Campaign 2 about 30 % still are, and 5.5 % are above the maximum of 8,000 (paired questions). The partner's figures (target under 5,000, maximum 8,000 per request; the input prompt of one request) are guidance, not an agreed
threshold. The ranked reductions, each checked against its estimate, and the 75 requests above 10,000 tokens with their cause are in
[`../01A-215/campaign-1/README.md`](../01A-215/campaign-1/README.md). The number of tool calls per question rose slightly (1.81 to
1.92); the cause was not investigated here (looping calls are analysed in [`../01A-217/campaign1-step-analysis.md`](../01A-217/campaign1-step-analysis.md)).

## Time per run, and the difference from the partner's expectation

![Time per run before and after](figures/figure4_time_per_run_before_after.png)

*Figure 4. Time per run in seconds, baseline and MCP mode, before sample, Campaign 1 and Campaign 2 (MCP mode only) on the same 102 questions. Boxes show the 25th to 75th percentile, whiskers the 5th to 95th, the line the median.*

| Time per run, median | Before sample | Campaign 1 (paired 102) | Campaign 1 (full bank) | Campaign 2 (paired 102) | Campaign 2 (full bank) |
|---|---:|---:|---:|---:|---:|
| Baseline | 7.1 s | 7.3 s | 6.5 s | not run | not run |
| MCP | 7.9 s | 6.8 s | 6.4 s | 6.7 s | 6.4 s |

The partner expected about one hour for the whole evaluation (confirmed from the team's notes of the 3 November partner meeting; the earlier "one to two hours" was a figure from our own drafts). Campaign 1 took **4 hours 26 minutes** (20:17 UTC on 11 November to 00:43 UTC
on 12 November). The measured reasons:

| Part | Value |
|---|---|
| Model requests, sent strictly one at a time as the partner required | 2,652 (876 baseline and 1,776 MCP) |
| Model time, baseline / MCP / together | 1.76 h / 1.82 h / **3.58 h** (average 4.9 s per request) |
| Stop after one connection error (B022 repeat 1) until the resume | 48 min |
| Wall time without the stop | about 3 h 38 min |
| Wall time as run | 4 h 26 min (baseline 1 h 46 min, MCP 2 h 40 min including the stop) |

So even without the stop, the model time of one request at a time is more than three times the partner's hour; the earlier estimate of 16 to 17 hours
was for the unoptimised version, and the projection of about 3 hours at the re-freeze was close to the model time measured here.

**Campaign 2 (14 November, MCP mode only).** The 831 runs recorded 1,755 requests, all sent one at a time and all answered. The model's request time was 6,485.2 s (Campaign 1, MCP: 6,553.6 s), and the batches ran for **111.5 minutes** (Campaign 1, MCP: 111.7 minutes; 160.2 minutes from the first batch start to the last finish, including the 48.5-minute stop). That is about 52 minutes more than the partner's hour, for the 831 runs with tools alone and without the baseline. Prompts were about a fifth smaller (median first request 5,067 to 3,934 tokens, `../01A-174/README.md`), but the time did not change: the median run took 6.7 s against 6.8 s on the paired questions. A likely explanation is that the time goes into the model writing its answer and the tool rounds, not into reading the prompt (a median request carries about 5,600 prompt tokens in Campaign 1 and the model writes a median of about 316). This explanation was not tested here.

## Accuracy results (final verdicts)

Source: `../01A-172/campaign1/graded.json` (grading version 01A-172.4), the final verdict of every run, each of the 831 runs per mode counted once.
The final verdict of a flagged run is the verdict of a review sheet where one exists (59 runs scored by a person and 43 drafted by a language
model and checked by the reviewer, `final.source` `human_model_drafted`), the verdict on which both AI graders agree where no sheet holds the
run (638 runs; it replaces only the answer verdict, the tool verdict stays automatic), and otherwise the automatic verdict (922 runs that
were not flagged). The full tables are in [`campaign1-results-tables.md`](campaign1-results-tables.md); the main numbers are:

| | Baseline (no tools) | MCP (seven tools) |
|---|---|---|
| Overall pass | 137 of 831 (16.5 %) | 663 of 831 (79.8 %) |
| Answer pass | 137 of 831 (16.5 %) | 668 of 831 (80.4 %) |
| Tool pass | n/a | 806 of 831 (97.0 %) |
| 95 % interval of the overall pass rate (277 questions resampled) | 12.4 % to 20.8 % | 75.7 % to 83.8 % |
| Overall pass, automatic grading alone (before the AI-agreed and reviewed verdicts) | 187 of 831 (22.5 %) | 688 of 831 (82.8 %) |

The interval resamples the 277 questions with their three repeats together, because the repeats of one question mostly agree; counting the 831
runs as independent would give a narrower interval than the data support.

**By category** (pass rate, baseline then MCP): A direct retrieval 0.0 % and 99.1 %; B location comparison 2.2 % and 97.8 %; C regional and
spatial analysis 7.7 % and 73.1 %; D seasonal pattern 7.3 % and 82.3 %; E historical and dated analysis 2.2 % and 63.3 %; F cross-source
reasoning 1.2 % and 75.3 %; G decision support 0.0 % and 49.2 %; H boundaries and limitations 77.8 % and 93.5 %. The baseline passes almost
nothing that needs a stored value (A to G) and does best on category H, where declining is the right answer. MCP is weakest on decision
support (G) and on historical and dated questions (E). By difficulty, MCP passes 94.6 % of easy, 92.1 % of intermediate and 60.5 % of
challenging runs (baseline 43.7 %, 8.6 % and 5.0 %). By persona the full table is in the tables file; the personas with few questions (P3 to
P5, 27 to 36 runs per mode) are not precise.

![Pass rate by category](figures/figure1_pass_rate_by_category.png)

*Figure 1. Share of runs passed by question category, baseline and MCP, Campaign 1 (831 runs per mode, final verdicts).*

**Spread across the repeats.** The overall pass rate of the three repeats differs by 0.7 points for the baseline (16.2 %, 16.2 %, 17.0 %) and 1.8 points
for MCP (78.7 %, 80.5 %, 80.1 %). Per question, MCP passes all three repeats on 190 of 277 questions, passes some on 58 and none on 29; the
baseline passes all three on 36, some on 20 and none on 221. So the result does not depend on which repeat is looked at, but 58 questions are
unstable with tools.

![Spread across repeats](figures/figure2_spread_across_repeats.png)

*Figure 2. Pass rate of each of the three repeats (left) and the number of questions that pass in all three repeats, in some, or in none (right), baseline and MCP.*

**Paired test.** On the 277 questions (majority of the three repeats), the baseline passes 4 questions that MCP does not, and MCP passes 184 that
the baseline does not (exact McNemar test, p = 2.6e-49). On the 102 paired questions the figures are 0 and 76 (p = 2.7e-23).

**Before and after on the same 102 questions.** The before sample has one repeat (102 runs per mode) and Campaign 1 has three (306 runs per mode). The
comparison that does not mix grading methods uses the automatic verdicts on both sides, because the verdicts of the 82 flagged runs of the before sample are
not applied to its graded file yet: the baseline passes 21 of 102 runs (20.6 %) before and 64 of 306 (20.9 %) in Campaign 1; MCP passes 78 of 102 (76.5 %)
before and 258 of 306 (84.3 %) in Campaign 1, and its tool check passes in 95.1 % and 97.4 %. With the final verdicts of Campaign 1 (human review and AI-agreed
verdicts, which changed 154 answer verdicts, mostly from pass to fail) the same 102 questions pass 48 of 306 (15.7 %) for the baseline and 260 of 306 (85.0 %)
for MCP; that figure is not comparable with the before sample and is given only so that the tables file can be read. The question bank also changed in four rows
(B016, B017, B024, B025). The like-for-like comparison is indicative, not a measure of the optimisation alone.

**Errors, declining and cut answers.** There were no endpoint errors in either mode. Sixty-five baseline runs and five MCP runs were cut at the
2,048-token output limit (63 and 5 with the final answer cut); without the runs whose final answer was cut the pass rate is 17.6 % (135 of 768) for the baseline and 80.3 % (663 of
826) for MCP, so the cut answers do not explain the gap. On the 180 runs (60 questions) that expect a decline, the model declined correctly in 72.8 % of baseline runs (131 of 180) and 86.7 % of MCP runs (156 of 180) (`../01A-172/campaign1/results.md`, "Expected declines passed"); the tables file counts only the 144 runs (48 questions) whose expected status is `unsupported`, where the rates are 80.6 % and 88.9 %, and on the 687 answerable runs the pass rates are 3.1 % and 77.9 %.

**Limits.** The verdicts rest on a mix of sources (people 59 runs, checked model drafts 43, two agreeing AI graders 638, automatic 922), the blind
second review agreed with the AI-agreed verdict on 8 of 12 runs, and the two human scorings of the blind sample agreed on 23 of 30 answers
(`../01A-172/README.md`, "Checks of the AI-agreed verdicts"), so the pass rates are uncertain by a few points beyond the interval above. Campaign 2’s checklist score is automatic: 701/831 runs passed (84.4%), not human-reviewed (`../01A-174/README.md`) and is not part of these tables.

To regenerate the failures table: `python3 failures_by_question_182.py <graded.json> ../01A-177/failure-diagnoses.csv campaign1-failures-by-question.md`. To regenerate the tables: `python3 analyse_campaign1_182.py <graded.json> ../01A-222/sample.csv campaign1-results-tables.md <before-sample graded.json>`, and
`python3 make_figures_182.py REPO_ROOT OUT_DIR` for the four figures (it needs matplotlib, `pip install matplotlib`; it is not in the project requirements files). Figures 1 and 2 read `docs/evaluation/01A-172/campaign1/graded.json`.

## Failures by question

Source: [`campaign1-failures-by-question.md`](campaign1-failures-by-question.md), produced by `failures_by_question_182.py` from the final verdicts and from the two
diagnoses the team has: 01A-177 (before sample, one row per failing run, causes proposed and still to be confirmed by a person) and 01A-209 (cross-model
diagnostic of five cases). A question counts when at least one of its three MCP repeats failed: **87 of 277 questions**. Thirteen have a diagnosis and 74 are
**not diagnosed**, because the full-bank diagnosis (01A-177, part 2) was not done; they are listed in the file by category. Of all 87 failing questions, 32 are in category G and 15 in category E, the largest groups.

| Group | Questions | Which |
|---|---:|---|
| Context problem (system prompt, tool descriptions, tool shape or metadata) | 8 | B024, B026 (tool shape), B027 (tool descriptions), B182, B246 (system prompt) from 01A-209; B073, B124, B269 (`mcp_design`) from 01A-177 |
| ClimateGPT itself | 1 | B077 (01A-177 cause `model`; 3 of 3 repeats fail) |
| Grader or question bank | 4 | B052, B196 (grader); B017, B025 (question bank, corrected before Campaign 1 and still failing in some repeats) |
| Not diagnosed | 74 | listed in the file |

No question is classified as ClimateGPT's own limit by 01A-209: in every case it examined, a second model failed in the same way in at least one repeat. The
classifications are diagnostic evidence about how models differ, not a ranking, and need a person to confirm them.

## Exit criteria of the card

- [x] 1. Results tables by mode, category, difficulty and persona (accuracy results above and `campaign1-results-tables.md`)
- [x] 2. Before and after on the same 102 question ids: accuracy, tokens, time (done; the before-sample accuracy uses automatic verdicts and the caveat is stated)
- [x] 3. Spread across the three repeats (above, figure 2)
- [x] 4. Paired test of baseline against MCP with its p-value (above)
- [x] 5. Token and run-time results by mode: prompt tokens (median, p95), requests per run, time per run, tool calls per question (MCP and baseline, before and Campaign 1, paired and full bank; Campaign 2 added, MCP only; above)
- [x] 6. Token breakdown by component against the partner's guidance (component table above)
- [x] 7. Run time against the partner's expectation of about an hour, explained with measured numbers for Campaign 1 and Campaign 2 (above)
- [x] 8. Failures attributed by question (above and `campaign1-failures-by-question.md`; 13 of 87 failing questions have a diagnosis, 74 are shown as not diagnosed)
- [x] 9. At least four report-ready figures with captions (figures 1 to 4, final)
- [ ] 10. Results README reviewed and merged (this file, in review)
- [ ] 11. Verifier has reviewed the accuracy part
