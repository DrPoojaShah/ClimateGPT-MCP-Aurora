# 01A-172 Campaign 1 — AI graders (AI-graded, extra evidence only)

**Label: AI-graded.** These verdicts are a fallback and extra evidence, approved by Pooja on 12 November 2026. Human verdicts remain the standard. Nothing here is written into `graded.json` or the human reviewer sheets. Pooja decides at the Friday noon checkpoint whether AI-agreed verdicts may fill gaps.

## Frozen before grading

- Prompt and model settings were committed in **`5de0713`** (`prompt.md`, `models.json`, `grade.py`) before any grading run. The input followed in `6b086f7`, then grading started.
- Graders:

| Grader | Model ID | Reasoning effort | Interface |
|---|---|---|---|
| Claude Fable 5.2 (Anthropic) | `claude-fable-5-2` | low | `claude -p --model claude-fable-5-2 --effort low` |
| GPT-6-Astra (OpenAI) | `gpt-6-astra` | low | `codex exec -m gpt-6-astra -c model_reasoning_effort=low -s read-only` |

- Astra was requested as "Astra 6.1". The ChatGPT account offers only `gpt-6-astra`, so that model was used. Temperature cannot be set on either CLI, so both used the default.
- No ClimateGPT-family model was used.

## Input (what the graders saw)

- `input.jsonl`: all 740 flagged runs, with only `run_id`, `question`, `evaluation_criteria`, `expected_answer` and `answer`.
- `run_id` is an opaque id (`R0001`…). Runs were shuffled with seed 172, so the id and the order carry no configuration name (baseline or MCP).
- Graders did not see the automatic verdict, the earlier answer, tools, flags, checklist fields or reviewer notes. Each call ran in an empty temporary folder.
- `input-map.csv` maps `run_id` to `run_key` and the source sheet. It was not sent to the graders.
- Sources: part 2 (Pranavi, 255) and part 3 (Santhoshini, 255) came from the sheets attached to the card. Part 1 (230; it is not attached to the card) was extracted by script from `flagged-review.csv`, which read only the four allowed columns plus `run_key`.
- Batches held 10 runs, with 4 parallel calls per model, and both models ran at the same time. The prompt asks the grader to judge each run on its own.

## Results

| Grader | pass | fail | errors |
|---|---|---|---|
| Claude Fable 5.2 | 284 | 456 | 0 |
| GPT-6-Astra | 231 | 509 | 0 |

- **Fable vs Astra agreement: 683 of 740 (92.3%).** Both pass: 229. Both fail: 454. Fable pass with Astra fail: 55. Fable fail with Astra pass: 2.
- On the first pass, Fable returned no reply for 16 batches (160 runs): the CLI exited with status 1 because a usage limit was reached. Those batches were re-run with the same frozen prompt and settings, and `raw-fable/` shows the final replies.
- **Agreement with humans** was not computed when this page was written; the later results are in [01A-172, "Checks of the AI-agreed verdicts"](../../README.md#checks-of-the-ai-agreed-verdicts). Matt's blind scores (PR #152) are AI-assisted for all 29 rows he scored, every row except S023, which he left blank as his own question (Claude Fable 5.2 graded from the blind sheet, then Matt reviewed and edited). They are kept and labelled, but they are not an independent human check and are not used for it. Human agreement will be measured on:
  - Wafaa's second review (30 runs);
  - the reviewers' 45 random spot-checks (15 agreed runs per part reviewer);
  - the 30 blind answers once they are scored by people, to follow. The human blind scoring is split across several reviewers so that nobody scores a question whose set they own; the row-by-row assignment, and which person scored each row, is recorded in the reviewer table of `docs/evaluation/01A-172/README.md` (PR #151) and in the `reviewer` column of each returned sheet. Only rows scored by a person count for the agreement check; no AI-assisted row is used.
- Below 90%, AI verdicts do not replace human ones.

## Scope of the AI verdict

- The AI verdict replaces only the **answer verdict**. The **tool verdict** stays the automatic one from `graded.json`, and the graders never saw tool calls.

## Files

| File | What |
|---|---|
| `prompt.md`, `models.json`, `grade.py` | Frozen grader prompt, models and runner (`5de0713`) |
| `input.jsonl`, `input-map.csv` | Grader input, and the id map that was not sent |
| `results/fable.jsonl`, `results/fable.csv` | Fable verdicts: run_id, verdict, one-sentence reason (AI-graded) |
| `results/astra.jsonl`, `results/astra.csv` | Astra verdicts (AI-graded) |
| `results/raw-fable/` | Raw Fable batch replies (74 files, final reply per batch) |
| `results/fable.log`, `results/astra.log` | Run logs (progress counters only, 74 lines each) |

- Raw Astra replies were not kept. `grade.py` passed `codex exec -o` a relative path while each call ran in an empty temporary folder, so the replies were written there and not to `results/raw-astra/`. The parser fell back to the CLI's standard output, so the verdicts in `astra.jsonl` are complete (740, 0 errors), but the raw text cannot be recovered. `grade.py` is left as frozen in `5de0713`.
