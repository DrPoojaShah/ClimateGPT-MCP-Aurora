Draft card (not yet on YouTrack): Optimise the System Prompt and Tool Schemas, and Give the Model Today's Date. Do not merge until Campaign 1 (01A-171) is complete.

## Summary
Preparation for dated prompts and isolated schema/result variants. No model requests authorized. Extends the 01A-178 measured loop.

## Files
Implementation and offline evidence will be added on this draft branch.

## Exit criteria

- [ ] System prompt includes the run date (UTC, ISO format) and names both tool families; the date and prompt hash are recorded in each run's evidence settings
- [ ] Unit tests check that the date is present, comes from the run clock (testable with a fixed clock) and is the same for every request in a run
- [ ] Relative-date questions ("last month", "this year", "the past 30 days") added or tagged in the benchmark, with expected answers that depend on the run date
- [ ] Invariant qualifications moved from result text into the tool descriptions; empty fields and repeated provenance or limitation text removed; prompt tokens per request measured before and after each step
- [ ] Each variant (date, prompt wording, schema shortening, result compaction) compared one at a time on the expanded benchmark: tokens, answer pass, tool pass and runtime, with negative results reported; entries added to the 01A-178 change log
- [ ] Unit tests passing in CI; pull request reviewed and merged after Campaign 1
- [ ] Verifier: (to be assigned)

## Verification
Open PR overlap checked before implementation: #113 modifies the same runner; #136 modifies benchmark/grading; #134 supplies failure diagnosis; #105 tracks Campaign 1. No open 01A-178 PR. Live comparison blocked until Campaign 1 completes and Matt approves. No verifier assigned.
