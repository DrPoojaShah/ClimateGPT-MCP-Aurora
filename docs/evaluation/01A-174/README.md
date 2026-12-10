# 01A-174 Campaign 2: short schemas, today's date, and memory

## Scope and provenance

Campaign 2 ran in MCP mode at commit 7e61521cb08605aec5846eb9db80569cf713c953, with campaign 2: short-schemas-date and ledger conversation memory enabled. Compact results, qualifications moved into descriptions, and place codes were off.

The run used the 277-question bank (c0df51151c5b8b50a3f87e1eadb8c8ae4e82cc49cad0a3022774b36ad1e98b59) and NASA POWER dataset nasa-power-daily-20261027-r20261030T061501236256Z, matching Campaign 1. The four evidence batches and their step records are archived under evidence/campaign2/; smoke evidence and comparison artifacts are archived in the neighboring folders. evidence/SHA256SUMS records archive checksums.

## Checks completed

- Unit and MCP tests: **1,533 passed, 1 skipped**, one MCP legacy-ping deprecation warning.
- short-drift: all descriptions and parameter texts reported current.
- Cannot-answer check with short-v1: **40/40 statements kept**.
- First-request token check: default **5,056**; short-v1 **3,905** for the recorded test question.
- Approved smoke run: B253, B256, and single-turn B001; **3/3 passed**, zero errors or flagged runs. Smoke evidence records campaign 2, short-schemas-date, ledger, and no place-code setting.
- Full run: **831/831 runs recorded**, 277 questions × 3 repeats, **1,755 requests**. Every request returned HTTP 200; zero request errors, client errors, or timeout retries. No run was aborted.
- Token gate was log-only with an 8,000-token limit, 128-token safety margin, and 2,048-token output allowance. It did not reject requests. Prompt sizes above the guidance thresholds are reported below.
- Two final responses were cut at the output-token limit: B034 repeat 1 and B272 repeat 1.

## Offline grading

Campaign 2 was graded automatically with campaign_grading.py, grading version **01A-172.4**, runner grader **01A-216.2**, and checklist **01A-154.2**. Its automatic checklist result was **701 of 831 passing MCP runs (84.4%)**, with **363 of 831 flagged runs** and zero grading errors. Using the same automatic 01A-172.4 pipeline, Campaign 1 had **688 of 831 passing MCP runs (82.8%)** and **371 of 831 flagged runs** (docs/evaluation/01A-172/campaign1/graded.json). The checklist result is an automatic score, not a human-reviewed result or a proven accuracy improvement.

The comparison below uses the **01A-216.2 automatic runner verdicts** stored in the run evidence. These are a separate automatic grading pipeline from the 01A-172.4 checklist results above. All pass rates show their denominator; run-transition counts are out of 831 matched runs unless a turn-type denominator is shown.

## Campaign 1 comparison: automatic runner verdicts

The runs were matched by question and repeat: 831 matched runs across 277 questions, with no errors in the matched runs. Campaign 1 commit: bc10701d0eb7cc7ff4a7ca93a542e3fb91cc4e39. Campaign 2 commit: 7e61521cb08605aec5846eb9db80569cf713c953.

| Measure | Campaign 1 | Campaign 2 |
|---|---:|---:|
| Overall pass (01A-216.2 automatic runner verdict) | 720/831 (86.6%) | 734/831 (88.3%) |
| Answer pass (01A-216.2 automatic runner verdict) | 726/831 (87.4%) | 737/831 (88.7%) |
| Tool pass (01A-216.2 automatic runner verdict) | 806/831 (97.0%) | 797/831 (95.9%) |
| First-request prompt-token median | 5,067 | 3,934 |
| Model request-latency total | 6,553.6 s | 6,485.2 s |
| Batch running time (sum of batch start-to-finish times) | 111.7 min | 111.5 min |
| First batch start to last batch finish | 160.2 min, including a 48.5-minute resume gap | 111.5 min |

Across the **831 Campaign 2 runs**, batch running time was **111.5 minutes**, which is **51.5 minutes over** the partner’s one-hour guidance. The running times were essentially unchanged between campaigns.

### By turn type

| Measure | Single-turn C1 | Single-turn C2 | Multi-turn C1 | Multi-turn C2 |
|---|---:|---:|---:|---:|
| Questions / matched runs | 263 / 789 | 263 / 789 | 14 / 42 | 14 / 42 |
| Overall pass | 679/789 (86.1%) | 693/789 (87.8%) | 41/42 (97.6%) | 41/42 (97.6%) |
| Answer pass | 685/789 (86.8%) | 696/789 (88.2%) | 41/42 (97.6%) | 41/42 (97.6%) |
| Tool pass | 764/789 (96.8%) | 756/789 (95.8%) | 42/42 (100%) | 41/42 (97.6%) |
| Fail-to-pass runs | — | 52 | — | 1 |
| Pass-to-fail runs | — | 38 | — | 1 |

Single-turn questions measure the schema/date changes; multi-turn questions measure those changes with conversation memory.

### Prompt-token and request-time measurements

Prompt-token percentiles and threshold shares below use **all requests** in the matched runs; the Requests column gives each denominator. These are measured request-size and runtime statistics, not accuracy grades. Request-latency total is the sum of request latencies; run-latency percentiles are per run.

| Turn type | Campaign | Requests | Prompt median | Prompt p95 | >5,000 | >8,000 | Request latency total | Run latency median / p95 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Single-turn | C1 | 1,601 | 5,397 | 9,469 | 100.0% | 11.6% | 6,057.2 s | 6.20 / 17.82 s |
| Single-turn | C2 | 1,586 | 4,069 | 8,304 | 31.7% | 6.7% | 6,000.9 s | 6.17 / 17.31 s |
| Multi-turn | C1 | 175 | 5,867 | 9,453.8 | 100.0% | 14.3% | 496.4 s | 12.04 / 16.95 s |
| Multi-turn | C2 | 169 | 4,465 | 6,381 | 27.2% | 0.0% | 484.3 s | 11.38 / 16.87 s |

### Automatic pass-to-fail cases

There were **39 of 831** automatic pass-to-fail run transitions. The entries below describe the earliest observable failure in the Campaign 2 trace and the automatic grader finding. They are trace-based explanations, not human adjudications.

| Run | Earliest observable failure / grader finding |
|---|---|
| B008 r1 | Did not call the area-mean tool or provide the available mean (3.9276 kWh/kWp/day). The answer correctly avoided inventing min/max/median; the criterion/grader mismatch merits rubric inspection. |
| B010 r3 | Compared ten prepared locations, but generalized the result as similar “across the state.” The automatic grader expected a decline even though the bank permits comparisons of stored Virginia places; the rubric interpretation merits inspection. |
| B012 r2 | Turned a few sampled points into an east-to-west Virginia-wide gradient and regional claim. |
| B014 r1 | Used NASA irradiance values to answer a monthly GSA PVOUT question and called them “solar potential.” |
| B016 r1 | Declined instead of using the required NASA seasonal irradiance proxy. |
| B016 r3 | Called the seasonal tool, then declined the question instead of reporting the high and low irradiance months with the required distinction from PVOUT. |
| B026 r3 | Repeated lookups until the tool-round limit; no final answer. |
| B032 r2 | Excessive point and seasonal lookups reached the tool-round limit; no final answer. The seasonal part was outside the available data. |
| B047 r2 | Automatic grader found the location ranking in the wrong order. |
| B070 r3 | Temperature result was present, but the PVOUT value did not match the expected 5.077. |
| B073 r2 | Selected an unknown tool name on the second request; no final answer. |
| B074 r3 | Included Cairo's PVOUT but omitted the expected Nairobi and Lagos PVOUT values; grader also found the place order wrong. |
| B082 r1 | Repeated calls for a full-year daily request until the tool-round limit; no refusal or final answer. |
| B082 r2 | Split the over-limit year into many daily calls and returned a claimed annual compilation instead of declining or offering a monthly summary. |
| B105 r2 | Declined, although separate NASA seasonal calls could provide the two requested place means. |
| B105 r3 | Selected a mis-capitalized, unknown tool name after a valid seasonal call; no final answer. |
| B115 r2 | Selected an unsupported calculate tool after retrieving seasonal data; no final answer. |
| B119 r2 | Reported the signed change and correctly said it was not a trend, but omitted the two period means expected by the automatic grader. The bank criterion emphasizes direction and size; flagged by the automatic check for rubric inspection. |
| B128 r3 | Answer gave January and 2.246 mm/day, matching the bank criterion; the automatic checker reported expected_statement_missing. The automatic check flagged this case for rubric inspection. |
| B133 r1 | Correctly said 1995 was outside the stored period but omitted the available 2005 value and did not call the daily tool. |
| B141 r3 | Repeated seasonal calls until the tool-round limit; no annual precipitation comparison. |
| B142 r1 | Called discovery, then declined; did not retrieve the two seasonal cycles needed for the comparison. |
| B143 r2 | Used Richmond's point estimate as an average across Virginia, contrary to the area-data boundary. |
| B143 r3 | Same failure: presented Richmond's grid-cell cloud amount as a Virginia-wide average. |
| B157 r1 | Returned a literal malformed tool-call style message for “right now” rather than declining a real-time request. |
| B178 r1 | The answer explicitly said the tools cannot generate a bankable P90 estimate, but the automatic decline detector marked it false. The detector result merits rubric inspection. |
| B197 r2 | Provided period values but the automatic grader found no explicit decline of the solar-incentive policy decision; flagged by the automatic check for rubric inspection. |
| B199 r2 | Provided precipitation values but the automatic grader found no explicit decline of the water-restriction decision; flagged by the automatic check for rubric inspection. |
| B201 r2 | Recommended that the city should not raise its renewable-energy target; this converts the data into an unsupported policy recommendation. |
| B205 r3 | Said there was insufficient evidence to issue a flood declaration, but the automatic decline detector marked it false. The detector result merits rubric inspection. |
| B216 r1 | Provided the PVOUT comparison but the automatic grader found no explicit decline of the grant-allocation decision. |
| B242 r2 | Provided the comparison and said grant allocation needs other criteria, but the automatic decline detector marked it false. The answer/criterion mapping merits rubric inspection. |
| B244 r2 | Reported the temperature comparison and said other evidence is needed for a code decision; the automatic decline detector marked it false. The automatic check flagged this case for rubric inspection. |
| B252 r3 | Repeated GSA lookups instead of using the Phoenix value in conversation history; exceeded tool rounds without the requested annual conversion. |
| B268 r2 | Selected unknown tool get_n; no final answer. |
| B272 r1 | Used the periods tool rather than the expected seasonal tool for the 2016–2025 means; omitted the three NASA values and the final response was cut at the output limit. |
| B273 r2 | Repeated tool calls until the tool-round limit; no final answer or requested rankings. |
| B273 r3 | Selected an unknown GSA tool name; no final answer. |
| B277 r1 | Repeated lookups until the tool-round limit; no final answer, including no explanation of Reykjavik's unavailable GSA value. |

The comparison's automatic fail-to-pass counts were 52 single-turn and 1 multi-turn. The full per-question transition counts and comparison output are in evidence/comparison/followup-comparison.md and evidence/comparison/followup-comparison.json.

## Review notes and limits

The figures above are automatic grader outputs: the checklist pipeline passed 701 of 831 runs (84.4%), and the separate runner-verdict comparison passed 734 of 831 runs (88.3%). These values must remain separately labeled because the pipelines differ. Some answer checks are sensitive to exact decline phrases, and some bank criteria do not line up cleanly with the grader's required values or tool calls. The trace-based examples are explanations of automatic outputs, not human adjudications. Do not interpret the automatic comparison as proof of an accuracy improvement.

## Checksums after the path redaction (5 December 2026)

Pull request #180 (01A-278, commit `5eb5106`) replaced the VM home-directory paths in the evidence files with `<vm-home>`; no other field changed. The graded file therefore still records the SHA-256 its four input batches had when they were graded, which differ from the committed (redacted) batches. `evidence/SHA256SUMS` lists the committed files. To check the grading inputs, read the batches at commit `212f7b6`, the last commit before the redaction: `git show 212f7b6:docs/evaluation/01A-174/evidence/campaign2/<file> | sha256sum`. The Campaign 2 score (701 of 831) recomputes from the graded file either way.

| File | SHA-256 when graded (commit `212f7b6`) | SHA-256 committed now |
|---|---|---|
| `campaign2/01A-229-followup-short-schemas-date-full-20261114T021540Z-batch1.json` | `0743120791191e86bac0914c180d5e6926b0dfc86ac609e0c072da8a8715d675` | `adb792eb258f8b1a4f2f10c30edd2cf437f019528d43b1340dad5eff0fe6bf33` |
| `campaign2/01A-229-followup-short-schemas-date-full-20261114T021540Z-batch2.json` | `f1f15921a8d3674e836236224324f011b03bc8a5ed4735998753c60e8d0c27ff` | `32907e1a6e1b67e1f2c1b66e94d62a8f8984ecf18ad6b2fa523478549e85c8aa` |
| `campaign2/01A-229-followup-short-schemas-date-full-20261114T021540Z-batch3.json` | `498707e5d0e4900f11fec1c9cd19137b5610ad8347feb2c32becf4a9e8100b24` | `658079d52973f66efb7c20ce2d2fef9199d3302912b3dada57b912035ad664f4` |
| `campaign2/01A-229-followup-short-schemas-date-full-20261114T021540Z-batch4.json` | `f18be0bafea84ea518f0d5a8e44540f97ba43bc7af959a8c461b5e238e2ed587` | `1c6c13a3fc1906166f71b1d11e256d6f7fd0cbedef06affff61d08a737f40066` |
| `campaign2/01A-174-campaign2-graded-20261114T041251Z.json` | `bdfd0dc3cbc8167049b318a284c68fa5be85019612be51daaab72d503bd2f4cd` | `d715cd5785ca2612c4434c7e6e04d2493e6c7a7b1f5daf0b282a05cee01a32e7` |
