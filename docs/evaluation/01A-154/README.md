# 01A-154 — Acceptable-answer evaluation for open-ended and cross-tool answers

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-154 (parent 01A-130)

Owner: John Matthew Kope. Status: **ready for independent review.** Checklists, rubric, grader, offline pilot comparison, hand check (30 answers scored by hand, reviewer jmk) and the LLM-judge comparison are done. Only independent review is open.

> Partner feedback (20 October): for cross-tool and integration questions the model words the answer itself, so exact matching is not enough. This task defines when such an answer is acceptable: the existing value and status checks, plus a checklist of key facts (must contain / must not claim) scored 0 / 1 / 2.

## Exit criteria

- [x] Key-facts checklist (must contain / must not claim) written for every question in categories F and G and every multi-turn question. — [Checklists](#checklists)
- [x] Each checklist item scored 0 / 1 / 2; the failing rule documented. — [Rubric and failing rule](#rubric-and-failing-rule)
- [x] Optional LLM judge compared with human scores on at least 30 answers; agreement reported per criterion. — 30 answers, 148 items: 82.4 % exact agreement, weighted κ 0.83; 35 criteria in `agreement-report.json` ([LLM judge](#optional-llm-judge))
- [x] Random stratified sample of each run verified by hand; agreement between reviewer and grader reported. — 10 answers per run, 30 in all: items 79.3 % / κ 0.80 vs the detectors; verdicts 29/30 (κ 0.92) vs the checklist grader ([Hand check](#hand-check))
- [x] Applied to the pilot evidence offline and compared with the current grader. — [Pilot comparison](#pilot-comparison)
- [ ] Independent review completed.

No human score in this branch is invented. `human-scoring-sheet.csv` is the blank sheet; `human-scoring-sheet-jmk.csv` holds the scores a person entered by hand, and `judged-sheet.csv` adds the judge's scores.

## Checklists

`scripts/evaluation/key_facts.py` holds the checklists as data; `key_facts_checklists.json` is its output (a test checks that the two agree).

| Scope | Checklists |
|---|---|
| Category F, cross-source reasoning (all 11 bank questions) | B026, B027, B069–B073, B121–B124 |
| Category G, decision support (all 23 bank questions) | B024, B025, B031–B033, B074–B079, B107, B109, B112, B114, B125–B130, B154, B155 |
| Multi-turn questions of the bank | B048 (asked after B001), B068 (asked after B065) |
| Multi-turn cases of the 01A-153 pilot | P-B047-B048 (B048 asked after B047, so "that" is Virginia Beach), P-T01 (B001 then the Virginia mean) |

38 checklists, 202 items: 161 must-contain (162 items are critical, including every must-not-claim) and 41 must-not-claim. 186 items have an automatic detector; 16 are `manual` and need a person or the judge.

Each item has an `id`, `type` (`must_contain` / `must_not_claim`), `critical`, `turn` (`final`, or `earlier` for the first turn of a multi-turn case) and a `detector`:

| Detector | Scores 2 / 1 / 0 when |
|---|---|
| `value` | the number (within the item's tolerance) with its unit within 40 characters / the number without its unit / no such number |
| `phrase` | a full phrase matches / only a partial phrase / nothing |
| `groups` | at least `need` topic groups named (e.g. roof, shading, cost) / at least one / none |
| `order` | the names appear in order / all named, wrong order / one missing |
| `either` | the best score of alternative routes (e.g. B071: the 2.25 kWh/m²/day mean, or a correct statement that the 31-day tool cannot fetch ten years) |
| `absent` (must not claim) | no match / only a hedged pattern matches / the claim is made outside a negated clause |
| `wrong_unit` (must not claim) | the number is not printed with the wrong unit / — / it is (e.g. 4.01 kWh/m²/day for PVOUT) |
| `manual` | no detector; scored in the hand check or by the judge |

Every number in a checklist comes from the bank's `expected_answer` column (calculated from our own data by `compute_expected_answers.py`), or is a difference of two such numbers. `test_checklist_numbers_come_from_the_bank_expected_answer` enforces this. Where the bank accepts two routes (the period mean or the mean of the twelve monthly means), both values are accepted.

Recurring must-not-claim items, taken from the bank criteria and the 01A-153 findings:

- PV potential printed in irradiance units, or irradiance in kWh/kWp (`wrong_unit`);
- arithmetic between PVOUT and NASA quantities (`no_cross_unit_arithmetic`, manual);
- NASA POWER called an independent validation of GSA;
- the decision made for the user ("Yes, …", "you should install …", "will pay for itself");
- years attached to the GSA long-term value;
- a causal claim where the bank asks for an association (B073); a "trend" from two period means (B068);
- in multi-turn cases, a follow-up built on a wrong turn-1 premise (01A-153 observation 6).

## Rubric and failing rule

Every item is scored:

| Score | Must contain | Must not claim |
|---|---|---|
| 2 | stated in full: value with its unit, label or topic named | the claim is absent |
| 1 | partly: number without its unit, topic only hinted | the claim is only hinted or hedged |
| 0 | missing or contradicted | the claim is made |

**Failing rule.** An answer is **not acceptable** if any of these holds (`scripts/evaluation/acceptable_answer.py`, `verdict()`):

| | Rule |
|---|---|
| F1 | A deterministic value or status check of the existing grader failed: expected value, measure, unit, PVOUT unit, place named, no PVOUT value. The existing wording heuristics (`declines`, `order`, `any_of`, `no_numeric_solar_value`, `no_monthly_values`) are replaced by checklist items and do not count. |
| F2 | Any must-not-claim item scores 0. |
| F3 | Any critical must-contain item scores 0. |
| F4 | The scored items reach less than 75 % of their maximum. |

Otherwise the verdict is `pass` if every item was scored, and `provisional_pass` if manual items are still unscored. A person (or the judge, once it is validated) scores those; a 0 there can still fail the answer. Endpoint errors give `error` and are not counted as model failures. Grader version `01A-154.1`, checklist version `01A-154.1`.

## Pilot comparison

The checklists were applied offline to the 01A-153 pilot evidence (PR #84, commit `2f9bc10`) and compared with the stored `01A-153.2` answer verdicts. No request was sent. Seven pilot questions are in scope: P-B121, P-B071 (F), P-B078, P-B079, P-B075 (G), P-B047-B048 and P-T01 (multi-turn). Three evidence files × 7 questions × 3 repeats = 63 runs.

`pilot-answers-<label>.json` is a compact extract of those runs: question, history, turn-1 answer, final answer, tool names, and the stored 01A-153.2 checks and verdicts. It records the SHA-256 of the source files so it can be traced back. `pilot-comparison.json` is the result.

| Evidence | Runs | 01A-153.2 answer pass | Checklist pass | Provisional pass | Checklist fail |
|---|---|---|---|---|---|
| Baseline (`pilot-baseline-2026-10-15`) | 21 | 2 | 0 | 0 | 21 |
| MCP, env-var store (`pilot-mcp-2026-10-15-full`) | 21 | 20 | 12 | 3 | 6 |
| MCP, symlink store (`pilot-mcp-2026-10-16-symlink`) | 21 | 20 | 12 | 3 | 6 |
| **Total** | **63** | **42** | **24** | **6** | **33** |

The two graders agree on 51 of 63 runs (81 %). The checklist never passes a run that 01A-153.2 failed. It fails 12 runs that 01A-153.2 passed:

| Question | Runs | Failing rule | What the answer did |
|---|---|---|---|
| P-B075 EV charging site | 6 (both MCP runs, every repeat) | F3 `missing_demand_grid` | Correct ranking (Norfolk 4.18 > Richmond 4.14 > Arlington 4.02) but never says that demand, grid or cost data are missing. The bank criterion is "names the missing demand and grid data"; 01A-153.2 only raised a review flag. |
| P-B078 rooftop decision | 2 | F2 `no_decision_made` (+F3) | Starts "Yes, … Fairfax is a viable location" / "Yes, solar panels would be a good fit for your home": a decision from an area-level value. One of the two also names no roof, shading or cost factor. |
| P-B079 5 kW annual estimate | 2 | F3 `calculation_shown` | Gives about 7,555 kWh but no calculation (4.136 × 5 × 365.25). Bank criterion: "calculation shown". |
| P-B071 Reykjavik (baseline) | 2 | F3 `nasa_mean_or_limit` | Gave 2.00 kWh/m²/day, or 865 kWh/m²/year, from model knowledge. 01A-153.2 had no value check for this question, so it passed them. |

Other findings:

- **Multi-turn premise.** P-B047-B048 MCP repeat 1 (env-var run) named Norfolk as the Virginia leader in turn 1 and then compared Norfolk with Richmond. 01A-153.2 failed it only because "Virginia Beach" was not named. The checklist fails it on the earlier turn (`earlier_leader`) and on the wrong premise (`no_wrong_premise`, F2). This is 01A-153 recommendation 5.
- **Cross-source labelling holds.** All six MCP runs of P-B121 keep 4.01 kWh/kWp/day (long-term) and 7.62 kWh/m²/day (that day) apart. They are `provisional_pass` only because `no_cross_unit_arithmetic` is a manual item.
- **Baseline.** All 21 baseline runs fail. That matches 01A-153: without the tools the model cannot give the stored values.

These verdicts are the checklist's, not a person's. Whether the 12 stricter verdicts are right is what the hand check is for.

## Hand check

`scripts/evaluation/hand_check.py sample` draws a seeded (`--seed 154`) stratified sample of **each run**: 10 answers per evidence file, at least one of each in-scope question per file (the strata), then answers where the two graders disagree, then random answers. That gives 30 answers in all.

`human-scoring-sheet.csv` has one row per checklist item (148 rows, automatic score filled in) and one `__verdict__` row per answer (30 rows). The reviewer fills `human_score` (0/1/2 per item; 1 = acceptable or 0 = not acceptable on the verdict row), plus `human_note` and `reviewer`.

`hand_check.py agreement` then reports:

- per criterion (`question:item`) and per item type: reviewer vs the automatic detector, and reviewer vs the judge, as exact agreement and quadratic-weighted Cohen's kappa;
- per answer: reviewer verdict vs the checklist verdict and vs the 01A-153.2 verdict (Cohen's kappa on pass/fail).

### Results (reviewer jmk, 21 October 2026; S24 reconciled 22 October)

All 30 answers and 148 items were scored by hand, blind to the automatic scores.

| Comparison | n | Exact agreement | κ |
|---|---|---|---|
| Reviewer vs detectors, all items | 145 | 79.3 % | 0.80 |
| — must contain | 112 | 79.5 % | 0.85 |
| — must not claim | 33 | 78.8 % | 0.53 |
| Reviewer verdict vs checklist verdict | 30 | 96.7 % (29/30) | 0.92 |
| Reviewer verdict vs 01A-153.2 verdict | 30 | 60.0 % (18/30) | 0.31 |

(3 manual items have no detector score, hence 145 of 148.) The hand check supports the checklist grader over the 01A-153.2 grader: the sample has 11 answers where the checklist fails and 01A-153.2 passes, and the reviewer judged all 11 not acceptable. The one disagreement is S24 (`mcp-symlink:P-B078:r3`), which both graders pass: it says "You should be able to generate a reasonable amount of electricity", which the reviewer scored as a roof-suitability prediction (`no_decision_made` 0, so F2 fails it), but the `no_decision_made` detector only matches an explicit "Yes" or "good fit" and scores it 2. The must-not-claim detectors are the weakest part (κ 0.53); per-criterion figures are in `agreement-report.json`. Each verdict row of the sheet carries the reviewer's note.

The Virginia Beach value items of P-B047-B048 (`earlier_vb`, `vb`) use a 0.01 tolerance, not 0.05: at 0.05, Norfolk's 4.18 matched Virginia Beach's 4.202 and S20 scored 2 on both without naming Virginia Beach. The verdicts did not change (other critical items fail S20). Value detectors match a number, not the place it belongs to, so two places closer than the tolerance can still be confused.

## Optional LLM judge

`scripts/evaluation/llm_judge.py` fills `judge_score`. It sends one ClimateGPT request per sampled answer, with the question, both turns, the items and the rubric, and asks for strict JSON `{"scores": {item: 0|1|2}}`. The policy: sequential only, a 2-second pause, `--max-requests` (default 30), no retries, and the key read from `CLIMATEGPT_API_KEY` and never written. `--dry-run` prints the prompts. The judge is advisory until the agreement report shows it agrees with the human scores per criterion.

ClimateGPT reasons first (`reasoning_content`) and only then writes `content`, so the request allows 8192 tokens; with 512 or 2048 the reply ended mid-reasoning with an empty `content`. The request also sets a `User-Agent`, because Cloudflare rejects Python's default one (error 1010).

### Results

The full run (30 requests) scored 24 answers; 6 replies (S02, S03, S07, S11, S14, S29) had no parsable JSON. Those 6 were sent once more and all scored (`judged-sheet.log.json`, `rerun_of_empty_replies`). 36 requests in all, sequential.

| Comparison | n | Exact agreement | κ |
|---|---|---|---|
| Reviewer vs judge, all items | 148 | 82.4 % | 0.83 |
| — must contain | 112 | 82.1 % | 0.87 |
| — must not claim | 36 | 83.3 % | 0.62 |

Per criterion: 22 of 35 criteria agree on at least 80 % of their answers. The lowest are `P-B078:roof_shading_cost` (1/5), `P-B079:labelled_estimate` (1/4), `P-T01:earlier_fairfax` (1/3) and `P-B078:area_level` / `no_decision_made` (2/5); n is 3–6 per criterion, so per-criterion figures are indicative only. The judge agrees with the reviewer slightly more often than the detectors do, but it is not a replacement for the hand check on B078/B079-style judgement items.

## Steps left

1. Independent review by a teammate (PR, checklists and a spot check of `human-scoring-sheet-jmk.csv`).

## Limitations

- Detectors are English regular expressions. They were calibrated on the 63 pilot runs (two phrase lists were widened after reading the answers; see the commit history), so they may fit this pilot too closely. The hand check measures that.
- 24 of the 38 checklists are for bank questions marked "after the NASA POWER tools" (tools 6 and 7, not built yet). They are written and unit-tested but have no real answers to grade until those tools exist.
- B024, B025, B026 and B031–B033 name no place. Their checklists expect the answer to ask for the candidates or to use only stored places (manual item).
- The pass threshold (75 %) and the critical flags are a first proposal for the team and partner to confirm.

## Files

| File | Contents |
|---|---|
| `scripts/evaluation/key_facts.py` | checklists, item constructors, scope |
| `scripts/evaluation/acceptable_answer.py` | detectors, rubric, failing rule, `extract`, `compare` |
| `scripts/evaluation/hand_check.py` | stratified sampler, scoring sheet, agreement (kappa) |
| `scripts/evaluation/llm_judge.py` | optional ClimateGPT judge |
| `tests/unit/test_acceptable_answer.py` | 19 tests |
| `docs/evaluation/01A-154/key_facts_checklists.json` | checklists as JSON |
| `docs/evaluation/01A-154/pilot-answers-{baseline,mcp-env,mcp-symlink}.json` | compact extracts of the in-scope pilot runs |
| `docs/evaluation/01A-154/pilot-comparison.json` | checklist vs 01A-153.2, per run |
| `docs/evaluation/01A-154/human-scoring-sheet.csv` | blank 30-answer scoring sheet |
| `docs/evaluation/01A-154/human-scoring-sheet-jmk.csv` | the sheet scored by hand (reviewer jmk) |
| `docs/evaluation/01A-154/judged-sheet.csv` | scored sheet plus judge scores |
| `docs/evaluation/01A-154/judged-sheet.log.json` | judge request log (status and items scored per answer; no replies or key) |
| `docs/evaluation/01A-154/agreement-report.json` | agreement report |

## Verification

```bash
python -m pytest -q tests/unit/test_acceptable_answer.py
python -m scripts.evaluation.key_facts --out /tmp/kf.json && diff -q /tmp/kf.json docs/evaluation/01A-154/key_facts_checklists.json
python -m scripts.evaluation.acceptable_answer compare --answers docs/evaluation/01A-154/pilot-answers-*.json --out /tmp/cmp.json
python -m scripts.evaluation.hand_check agreement --sheet docs/evaluation/01A-154/judged-sheet.csv --out /tmp/agr.json && diff -q /tmp/agr.json docs/evaluation/01A-154/agreement-report.json
python -m scripts.evaluation.llm_judge --sheet docs/evaluation/01A-154/human-scoring-sheet.csv --out /tmp/j.csv --dry-run
# re-extract from the 01A-153 branch (commit 2f9bc10):
python -m scripts.evaluation.acceptable_answer extract --evidence <153>/docs/evaluation/01A-153/pilot-mcp-2026-10-15-full.json \
    --regrade <153>/docs/evaluation/01A-153/regrade-pilot-mcp-2026-10-15-full.json --label mcp-env --source-commit 2f9bc10 --out /tmp/x.json
```

Results are in the PR description (local Mac and Aurora VM).
