# Token-size experiment: plan and profiling checklist

Approved by John Matthew Kope (verifier) on 17 November 2026, 18:34 UTC, in a comment on pull request #165 (https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/165#issuecomment-6957290001): the thresholds, the offline gate, the stop rule and the names below. Change a number before you start, never after you see results.

## 1. Question

In Campaign 2, 106 of 1,586 single-turn requests (6.7%) were above 8,000 tokens (87 runs, 37 questions, mostly categories F and G, none a first request). Can compacting the tool results bring every assembled prompt under 8,000 tokens without losing meaning and without raising run time, tool calls or total tokens?

## 2. Scope and labels

- Separate automatic experiment on the same 87 complete runs. Nothing from Campaign 1 or Campaign 2 changes.
- Frozen evidence is read-only: `docs/evaluation/01A-171/` and `docs/evaluation/01A-174/`.
- Branch: `01A-token-size-compaction` (branched from current `main` after review). Evidence folder: `docs/evaluation/01A-token-size-experiment/`.
- Any result is reported as "automatic, 87 runs". It does not replace the headline results.

## 3. What changes

The three largest profiled results are the NASA seasonal-cycle tool, GSA annual PV potential tool, and compare-locations tool. The replay also applies value-preserving daily-series compaction to NASA POWER daily results.
Allowed: remove repeated fields, shorten long series where the answer does not need every value.
Must keep: units, dates or periods, missing-data status, provenance, limitation text.

## 4. Measurements (before = stored Campaign 2 values for the same 87 runs)

| Measure | How |
|---|---|
| Assembled prompt tokens per request | Existing token gate, campaign tokenizer, whole prompt before each call |
| Requests per run | Step files |
| Tool calls per run | Step files |
| Run time per run | Time from the step 1 timestamp to the step 10 timestamp in the step file, summed over the 87 runs (24.4 minutes in Campaign 2) |
| Automatic pass or fail | Same grader as Campaign 2 |

## 5. Gates and thresholds (written before the run)

1. **Offline gate.** Replay the 87 complete runs on stored responses. The live run starts only if zero assembled prompts are above 8,000 tokens. If any exists, the live run does not start.
2. **Stop rule.** The target is to pass the offline gate on 18 Nov. If it is not met by end of 21 Nov, stop and document the experiment as incomplete: what was finished and why it stopped.
3. **Live run acceptance (all must hold):**
   - Run time: total of the 87 runs no more than 5% above the Campaign 2 total for the same runs.
   - Tool calls: total no higher than Campaign 2.
   - Tokens: total prompt tokens no higher than Campaign 2, and zero requests above 8,000.
   - Verdicts: every run whose automatic verdict changed is read by a person.
4. If any threshold fails, report the difference as it is. Do not rerun to get a better number.

## 6. Order of work

1. Plan note and branch (this file).
2. Profile the 106 requests.
3. Compact the three profiled tool results and apply the documented daily-series extension.
4. Offline replay of 87 runs, check the gate.
5. Live run on the Aurora VM, only if the gate passed. The runner selects questions, not single repeats, so it runs all three repeats of the 37 questions (111 runs, about 30 minutes; the 87 runs took 24.4 minutes in Campaign 2). The comparison uses the 87 affected runs; the other 24 are a secondary check.
6. Experiment note: denominators, before and after table, changed verdicts, decision.

## 7. Profiling checklist (106 requests)

Inputs: `docs/evaluation/01A-174/evidence/campaign2/*-steps.json` and the matching batch file.

- [ ] Open one step file and write down where the prompt token count and the round number are stored.
- [ ] Select every single-turn request with prompt tokens above 8,000. Expected count: 106 (of 1,586). Stop and re-check the filter if the count differs.
- [ ] Confirm 87 distinct runs, 37 distinct questions, mostly categories F and G, no round 1.
- [ ] For each request record: run id, question id, category, round, prompt tokens, previous tool call name.
- [ ] For each previous tool result, measure the token size of every top-level field with the campaign tokenizer (same tokenizer as the gate).
- [ ] Rank fields by total token share across the 106 requests, per tool.
- [ ] Mark each field: needed, repeated (appears again later in the same result or conversation), or removable.
- [ ] Confirm the three tools (NASA seasonal-cycle, GSA annual PV potential, compare-locations) cover most of the excess tokens.
- [ ] For each field marked needed, note what it carries: units, period, missing-data status, provenance or limitation. Compaction must keep these.
- [ ] Save the script under the experiment folder, run with `python3 -I`, standard library only.
- [ ] Save outputs: `profile_requests.csv` (106 rows), `profile_fields.csv` (field, tool, tokens, share, class), `profile_summary.json`.
- [ ] Write a half-page README: filters used, counts, top fields, what is safe to remove.
- [ ] Hand the field table to Pranavi before she starts compaction.
- [ ] Commit to the experiment branch. Do not touch the frozen folders.

## 8. Done means

- Plan, profile, compaction before and after sizes, replay results, live result or "incomplete" note are all in the experiment folder.
- The frozen evidence folders show no diff.
