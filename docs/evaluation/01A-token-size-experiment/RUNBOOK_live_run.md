# Live run: 87 affected runs (only after the offline gate passes)

Run only if the offline replay of the 87 runs shows zero assembled prompts above 8,000 tokens (PLAN.md section 5). Otherwise do not run; record the experiment as incomplete.

## Before the run (Aurora VM)
- The key is read by the runner from `/etc/team-aurora/.env` on the VM. Do not print, copy or paste it anywhere.
- Use a clean worktree of the commit that holds the compacted tools (branch `01A-token-size-compaction`). Record its commit hash.
- The pinned tokenizer files must be in the tokenizer folder, as in `scripts/evaluation/run_campaign_2.sh` (it checks their checksums).
- Use the same settings as Campaign 2: `--campaign 2`, `--mode mcp`, `--max-user-turns 5`, token gate `log-only`, no routine pause (`--no-pause`, the Campaign 2 pause was 0), one request at a time.
- Questions: the 37 question IDs in `profile_requests.csv` (column `question_id`, unique values). The runner selects questions, not repeats, so use `--repeats 3`: 111 runs, about 30 minutes. The comparison keeps the 87 affected runs.
- Write the output into a new folder under `docs/evaluation/01A-token-size-experiment/evidence/` (do not touch `01A-171` or `01A-174`).

## After the run
1. `python3 -I docs/evaluation/01A-token-size-experiment/inputs/compare_live_run.py <new>-steps.json`
2. Grade the new run with the same grader as Campaign 2 (`scripts/evaluation/campaign_grading.py grade --evidence <new batch file> --out <graded.json>`), then list every run whose automatic verdict differs from Campaign 2 for the same question and repeat. A person reads each one.
3. Save the outputs in the experiment folder and report the checks as they are, including a failed one.

## Frozen before values for the 87 runs (Campaign 2, per-run elapsed time)
Requests 243, tool calls 515, prompt tokens 1,737,379, time 24.4 minutes, 106 requests above 8,000.
