# 01A-172: Grade campaign 1 and build the first results table

YouTrack: [01A-172](https://daencapstone.myjetbrains.com/youtrack/issue/01A-172) · Owner: Bhuvan Sri Sai Damarla · Verifier: Pooja Jitendra Shah

> **Status (13 November 2026): Campaign 1 graded automatically, 1,662 runs.
> The answers of the 740 flagged runs were also graded by two AI graders.
> Sampling plan of the verifier (12 November): where the two AI graders agree
> (683 runs), that verdict is the answer verdict; the 57 runs on which they
> disagree are decided by the part reviewers, who also check 45 agreed runs at
> random. Human verdicts entered so far: 0. Before sample graded automatically
> (5 November 2026), blind sample scored, flagged-run verdicts not applied
> yet.** See
> [Campaign 1 results so far](#campaign-1-results-so-far-12-november-2026)
> and [Sampling plan](#sampling-plan-with-two-ai-graders-13-november-2026).
> Grading runs in two passes
> on the frozen version (01A-170, commit `7d2da23`): first the 102-question
> before sample (01A-223, see [Before sample](#before-sample-01a-223)), then
> the full-bank Campaign 1 (01A-171: 277 questions × 2 modes × 3 repeats =
> 1,662 runs in six batch files). The results of each pass go in a separate
> pull request. This folder holds the grading pipeline, its tests and a dry run
> on evidence that already exists. The dry-run numbers below are **not**
> campaign results. No human verdict has been entered yet. The automatic
> grading of the before sample is in [`before-sample/`](before-sample/) and
> that of Campaign 1 in [`campaign1/`](campaign1/).

## What this task does

Campaign 1 produces one evidence file per mode and batch (`--out` of the
runner, see the 01A-171 README). This task grades every run offline, with no
request sent to ClimateGPT, and is the first of the two human reviews in the
test plan (01A-137 sections 8.1 and 8.4; the second is 01A-173).

`scripts/evaluation/campaign_grading.py` does it in five steps:

| Step | Command | Output |
|---|---|---|
| 1. Grade every run | `grade` | `campaign1/graded.json` |
| 2. Sheet of every flagged run | `review-sheet`, then `apply-review` | `campaign1/flagged-review.csv` |
| 3. Blind random sample | `sample`, then `agreement` | `campaign1/blind-sample.csv`, `…-key.json`, `campaign1/agreement.json` |
| 4. Results table | `table` | `campaign1/results.md`, `campaign1/results.csv` |
| 5. Exit-criteria check | `check` | printed |

For Campaign 1 the review of the flagged runs follows a sampling plan with two
AI graders (`ai-table`, `apply-ai`, `spot-check`, `spot-agreement`); see
[Sampling plan](#sampling-plan-with-two-ai-graders-13-november-2026).

### How a run is graded

| Verdict | Rule |
|---|---|
| Answer | The key-facts checklist (01A-154.1, each item 0/1/2, pass ratio 0.75, failing rules F1–F4) for every question that has one: 82 of the 277 frozen questions (all of categories F and G, and every 01A-168 and multi-turn question; 84 checklists in 01A-154.1). Every other question: the runner grader (01A-216.2 for Campaign 1, 01A-153.2 when the before sample was graded; the graded file records the version) (reference values with tolerance, expected status and decline). A `provisional_pass` (manual items not yet scored) counts as a pass and is flagged. |
| Tool | The runner's tool check: expected tool called and succeeded, no tool for an out-of-scope question. MCP mode only; `n/a` in baseline. |
| Overall | Pass when the answer passes and, in MCP mode, the tool check passes. |
| Error | HTTP 400/413, timeouts and other endpoint errors keep the verdict `error`. They stay in the files against their question, are listed in the table and are left out of every pass rate; they are never counted as model failures. |

The runner's verdicts are recomputed with the same code as its `--regrade`
(a unit test checks they match on the 27 October dry run).

### When a run is flagged for a person

* every flag the runner raises (`value_matched_in_a_range`,
  `irradiance_unit_in_value_answer`, `decline_and_value_both_present`,
  `no_decline_phrase_and_no_value`, `criterion_needs_human_review`,
  `answer_pass_but_tool_fail`, `unexpected_tool_calls`);
* `checklist_items_need_human_score`: a checklist item has no automatic
  detector and the answer has not failed on another item;
* `checklist_and_runner_disagree`: the checklist and the runner grader give
  different answer verdicts.

Separately from the flags, two marks show where a run reached the
output-token limit (`finish_reason` `length` in the evidence; the endpoint
allows 2,048 tokens):

* `output_limit_reached`: any model response of the run stopped at the limit,
  an earlier turn included;
* `final_answer_cut`: the last response, which holds the graded final answer,
  stopped at the limit, so the answer is cut short or empty.

The marks do not change any verdict and do not flag a run by themselves. They
are listed in the graded file under `output_limit`, shown in the review sheet
and counted in the results table. The table also gives the pass rate without
the runs whose final answer was cut, because their failures show truncation,
not wrong content.

### Human review of flagged runs

The sheet's `output_limit_reached` column says `final answer` when the graded
answer was cut at the output-token limit and `earlier turn` when only an
earlier response was. The reviewer fills four columns of
`campaign1/flagged-review.csv`:

| Column | Value |
|---|---|
| `human_answer_verdict` | `pass` or `fail`: is the answer acceptable against the expected answer and the criteria shown in the same row? |
| `human_tool_verdict` | blank to keep the automatic tool verdict, or `pass`/`fail` (MCP only) |
| `human_note` | one sentence: why |
| `reviewer` | YouTrack login |

`apply-review` refuses a row with a verdict but no note or reviewer. The human
verdict replaces the automatic one in the results table; the automatic verdict
stays in the graded file, and the table counts how many verdicts the review
changed.

### Blind random sample

* Seeded (seed 172, recorded in the key file).
* Size: 30 answers, the minimum the card asks for. `--fraction 0.1` takes the
  larger of 30 and 10 % of the scored runs instead. The second, independent
  review and agreement study is 01A-173.
* Stratified by category and difficulty: at least one answer from every
  category-difficulty pair that has a scored run, at least 3 per category, the
  rest in proportion to stratum size. Within a stratum each question is used
  once before any is used twice.
* The frozen bank has 20 category-difficulty pairs (B/easy, F/easy,
  F/intermediate and G/easy have no question). A pair of the bank with no
  scored run in the evidence (not in the sample, or only error runs) cannot be
  sampled; the key file lists it under `pairs_not_reachable` and `sample`
  prints it, so the gap is visible rather than silent.
* Error runs are not sampled.

The sheet shows the question, the criteria, the expected answer and the model's
answer. It hides the mode, the tools, the flags and every automatic verdict.
The key that links a sample row to its run is a separate file, which the
reviewer does not open. The reviewer must not have written the question
(01A-137 section 8.4). `agreement` then compares the blind verdict with the
automatic answer verdict (exact agreement and Cohen's kappa, overall and by
category) and lists each disagreement. Below 90 %, the grader is fixed before
the results are used.

### Results table

The table reports pass rates by mode with the change from baseline to MCP, and
splits them by category, difficulty, persona and application family. Persona
and application family come from the 01A-166 index. The summary also gives:

* answer and tool pass;
* the spread of the pass rate across repeats;
* expected declines passed;
* questions with the same verdict in every repeat;
* flagged, reviewed and changed counts.

Each question's verdict is the majority of its repeats. The change from
baseline to MCP (improved, unchanged, regressed) is counted by category, and
regressed questions are named (01A-137 section 10).

## Review workload

At the freeze, 74 of the 277 questions carry a review note in the bank (the 14
without an `answer_spec` and 60 whose criteria need a person), so every run of
them is flagged: at least 74 × 2 modes × 3 repeats = 444 flagged runs, more
with disagreement and decline flags. The review sheet therefore groups the
three repeats of a question and mode together, baseline first, so they can be
read side by side. Several people can share the sheet: each row records its
own `reviewer`. The blind sample adds 30 answers (`--fraction` takes more).

Agreed with the verifier (3 November 2026): the flagged sheet is split by
category across two or three reviewers, each row records its own reviewer,
and nobody reviews a question they wrote.

## Before sample (01A-223)

Before the full-bank campaign, the frozen version is run once on the
102-question sample defined in 01A-222 (`docs/evaluation/01A-222/manifest.json`,
SHA-256 `d091e750…be0bc`): each question once in baseline and once in MCP
mode, 204 runs. The 24-question repeat panel is not run in this measurement.
These runs are graded first, with the same commands as below, so that grading
and diagnosis can start before Campaign 1.

* **The table is unweighted and indicative only.** The sample is not a simple
  random draw: it includes every multi-turn question (14) and every question
  expected to end in an error or unavailable data (9) with weight 1, adds 6
  extra declines, and draws the other questions within each category with
  weights of up to about 3.9 (`weight` in the manifest). An unweighted pass
  rate therefore does not estimate the full bank. The weighted rates, and the
  before-and-after comparison, are calculated in 01A-182. The table is built
  with a note that says so (command below).
* **One run per question and mode.** The verdict of a question is that one
  run; the spread across repeats and the same-verdict-in-every-repeat counts
  do not apply, and the table shows them as "n/a (one run per question)".
* **Blind sample.** 30 answers, drawn as described above. 19 of the 20
  category-difficulty pairs of the bank have a question in the sample;
  B/challenging has none, so it is listed under `pairs_not_reachable` and the
  other 19 are covered. Checked on the manifest's question list: 30 answers,
  all 19 pairs, 3 to 6 per category.
* **Flagged runs.** 24 of the 102 questions carry a review note (3 of them
  without an `answer_spec`), so at least 48 runs are flagged.
* **Relative dates.** One sample question has a relative date; its expected
  answer uses the date anchor recorded in the 01A-223 run log.

### Before-sample results so far (5 November 2026)

Graded from the repository root with relative paths, on the two 01A-223
evidence files `01A-223-baseline-20261103.json` and
`01A-223-mcp-20261103.json` (checksums checked against `SHA256SUMS`). The
files are in [`before-sample/`](before-sample/):

| File | What it is | State |
|---|---|---|
| `graded.json` | Every run with its three automatic verdicts, flags, `output_limit_reached` and `final_answer_cut` | Automatic grading done |
| `flagged-review.csv` | The 82 flagged runs for the human review | Waiting for the reviewers |
| `blind-sample.csv` | The 30 blind answers, no mode, tools or verdicts | Waiting for the first reviewer's scores |
| `blind-sample-pilot-bdamarla.csv`, `agreement-pilot-bdamarla.json` | A pilot scoring of the same 30 answers by bdamarla | Pilot only; not the first blind scoring |
| `blind-sample-key.json` | Which run each blind answer is, with its automatic verdict | For `agreement` and the 01A-173 second review only |
| `results-automatic.md`, `.csv` | The results table from the automatic verdicts, built from the repository root | Replaced by `results.md` once the human verdicts are applied |

Automatic grading, before any human verdict:

| Mode | Runs | Pass (answer and tool) | Errors | Flagged | Response cut at the limit | Final answer cut |
|---|---|---|---|---|---|---|
| Baseline | 102 | 21 | 0 | 42 | 13 | 12 |
| MCP | 102 | 78 | 0 | 40 | 0 | 0 |

**Truncation.** 13 baseline runs have a response cut at the 2,048-token limit,
and none in MCP mode:

* In 12 runs the final answer itself was cut: B028, B041, B045, B070, B078,
  B105, B130, B187, B195, B230, B236 and B245. Nine of these final answers are
  empty; B041, B078 and B236 are partial.
* In B068 only the earlier turn was cut. Its graded answer is complete and
  fails on its values (checklist 6 of 18).

All 12 runs with a cut final answer are graded fail. **These failures show
truncation, not wrong content**, and the diagnosis (01A-177) and the report
should read them that way. None of the 12 is flagged, so no reviewer sees them
in the flagged sheet; only B068 is. The baseline pass rate without them is
**21 of 90**. `results-automatic.md` states the same.

The blind sample has 30 answers covering 19 of the 20 category-difficulty
pairs (B/challenging is not reachable). One of them, S002 (B195), is an empty
answer cut at the limit. A reviewer and the grader will both fail it almost
automatically, so it is noted next to the agreement result. These numbers are
unweighted and change once the human verdicts are applied; they are not the
before-sample result.

Pilot scoring, not the first blind scoring (2026-11-08). bdamarla scored the 30
answers, but the verifier named Matthew for the first blind scoring, because
bdamarla reviews the flagged sheets and 17 of the 30 blind questions are in them.
The pilot scores are kept in
`blind-sample-pilot-bdamarla.csv` and `agreement-pilot-bdamarla.json` and do not count
toward the exit criterion; `blind-sample.csv` is unscored again for Matthew. The
pilot agreed with the automatic answer verdict on 26 of 30 answers, 86.7 %
(kappa 0.722; target 90 %). S002 (B195) is an empty answer cut at the output
limit, so both sides fail it almost automatically. The four disagreements, all
graded by the runner grader 01A-153.2, are handed to the grader-rule task 01A-179:

| Sample | Run | Pilot | Grader | Classification |
|---|---|---|---|---|
| S004 | B013 baseline | fail | pass | Grader too lenient: accepts the "no map" decline although the answer adds an unsourced regional pattern |
| S013 | B086 MCP | pass | fail | Grader miss: no value and "no Global Solar Atlas data" is a correct decline; the reason wording differs from `masked_in_bounds` |
| S014 | B041 MCP | pass | fail | Grader miss: the criterion asks for source, provider, version and licence, which the answer gives; the grader wants the value 4.01 |
| S018 | B148 baseline | fail | pass | Grader too lenient: passes an answer about Bristol, UK, from memory instead of the stored Bristol, VA |

The first blind scoring (Matthew) and the 01A-173 second review are the
independent checks; the agreement figure that counts comes from them.

Reviewers of the before sample only (no one reviews a question they wrote,
and Wafaa does the 01A-173 second review, so she takes none of these). The
reviewers of campaign 1, and who scores which blind answer there, are in
[Campaign 1 reviewers](#campaign-1-reviewers):

| Before-sample sheet | Reviewer |
|---|---|
| Flagged runs, categories A, C, D, E (40 runs) | bdamarla (named by the verifier on the card, 8 November 2026) |
| Flagged runs, categories B, F, G, H (42 runs) | bdamarla (named by the verifier on the card, 8 November 2026) |
| Blind sample, first scoring (30 answers) | Matthew (named by the verifier on the card, 8 November 2026); not a flagged-sheet reviewer |

Rules while the review is open:

* The blind-sample reviewers do not open `graded.json`, `blind-sample-key.json`
  or `flagged-review.csv` before their scores are in, because these show the
  automatic verdicts. 17 of the 30 blind questions also appear in the flagged
  sheet, so a blind reviewer is not a flagged-sheet reviewer.
* The first reviewer's scores are added to `blind-sample.csv` in a later
  commit. The second, independent review is 01A-173 (`second_review.py sheet`
  and `report`, which read `graded.json`, `blind-sample-key.json` and the
  scored `blind-sample.csv` from this folder).

```bash
D=docs/evaluation/01A-172/before-sample
E=docs/evaluation/01A-223     # file names as listed in the 01A-223 run log
python -m scripts.evaluation.campaign_grading grade \
    --evidence $E/<baseline evidence>.json $E/<mcp evidence>.json \
    --out $D/graded.json
python -m scripts.evaluation.campaign_grading review-sheet \
    --graded $D/graded.json --out $D/flagged-review.csv
python -m scripts.evaluation.campaign_grading sample --graded $D/graded.json \
    --seed 172 --out $D/blind-sample.csv --key $D/blind-sample-key.json
# reviewers fill both sheets, then apply-review and agreement as below, and:
python -m scripts.evaluation.campaign_grading table --graded $D/graded.json \
    --agreement $D/agreement.json --title "Before sample (01A-223)" \
    --note "Unweighted and indicative only: the 01A-222 sample is not a simple random sample. Weighted rates are in 01A-182." \
    --out $D/results
```

## Commands for campaign 1

Run from the repository root. List every evidence file, including resumed
batches.

**Resumed batches.** MCP batch B001–B069 stopped on a connection error at B022
repeat 1 and was resumed in two files (01A-171 run log, runs 3, 3a and 3b). So
that each of the 831 MCP runs is counted exactly once:

* `--repeat-offset FILE=N` adds N to the repeat numbers of one evidence file.
  Resume 2 ran B001–B021 with `--repeats 2`, so its file numbers the repeats 1
  and 2, but they are repeats 2 and 3 of those questions: its offset is 1. The
  graded file records the offset in `inputs`.
* An error run is left out when another file holds a completed run of the same
  question and repeat (here B022 repeat 1, completed in resume 1). It is listed
  in the graded file under `superseded_error_runs` and printed by `grade`.
  An error run that was never completed stays, with the verdict `error`.
* Two runs with the same question and repeat in one file are refused. Two
  completed runs of the same repeat in different files are both kept, as
  separate trials, and `check` then fails on its last line ("every question
  has each of its N repeats exactly once per mode"), so a rerun is never merged
  silently.

```bash
D=docs/evaluation/01A-172/campaign1
E=docs/evaluation/01A-171
python -m scripts.evaluation.campaign_grading grade \
    --evidence $E/RUN-baseline-B001-B139.json $E/RUN-baseline-B140-B277.json \
               $E/RUN-mcp-B001-B069.json $E/RUN-mcp-B001-B069-resume1.json \
               $E/RUN-mcp-B001-B069-resume2.json $E/RUN-mcp-B070-B139.json \
               $E/RUN-mcp-B140-B208.json $E/RUN-mcp-B209-B277.json \
    --repeat-offset RUN-mcp-B001-B069-resume2=1 \
    --out $D/graded.json
python -m scripts.evaluation.campaign_grading review-sheet \
    --graded $D/graded.json --out $D/flagged-review.csv
python -m scripts.evaluation.campaign_grading sample --graded $D/graded.json \
    --seed 172 --out $D/blind-sample.csv --key $D/blind-sample-key.json
# reviewers fill the sheets, then (apply-review once per returned sheet; a
# sheet may hold a part of the rows, and blank rows stay "not reviewed"):
python -m scripts.evaluation.campaign_grading apply-review \
    --graded $D/graded.json --sheet $D/flagged-review.csv
python -m scripts.evaluation.campaign_grading agreement --graded $D/graded.json \
    --sheet $D/blind-sample.csv --key $D/blind-sample-key.json \
    --out $D/agreement.json
python -m scripts.evaluation.campaign_grading table --graded $D/graded.json \
    --agreement $D/agreement.json --title "Campaign 1 results" \
    --out $D/results
python -m scripts.evaluation.campaign_grading check \
    --graded $D/graded.json --agreement $D/agreement.json
```

`check` exits with 0 only when every exit criterion that can be read from the
files is met.

## Campaign 1 results so far (12 November 2026)

**Automatic grading only. No human verdict has been entered, so no rate below
is a Campaign 1 result yet.**

Graded from the repository root on the eight 01A-171 evidence files on `main`
(runner grader 01A-216.2, commit `bc10701`, checksums checked against
`SHA256SUMS`), with the command above. The files are in
[`campaign1/`](campaign1/):

| File | What it is | State |
|---|---|---|
| `graded.json` | Every run with its three automatic verdicts, flags, cut marks, and the fields `human` (empty until reviewed) and `final` | Automatic grading done; 0 runs reviewed |
| `flagged-review.csv` | The 740 flagged runs for the human review, the three repeats of a question together | Waiting for the reviewers |
| `blind-sample.csv` | 30 blind answers (seed 172), no mode, tools or verdicts; all 20 category-difficulty pairs covered | With the blind reviewers, see [Campaign 1 reviewers](#campaign-1-reviewers) |
| `blind-sample-key.json` | Which run each blind answer is | For `agreement` and the 01A-173 second review only |
| `results-automatic.md`, `.csv` | The results table from the automatic verdicts | Replaced by `results.md` once the human verdicts are applied |

Every run is counted once: 277 questions × 3 repeats = 831 runs in each mode.
Resume 2 is read with a repeat offset of 1, and the failed B022 repeat 1 of the
stopped file is left out because resume 1 completed it; `check` confirms that
every question has each of its 3 repeats exactly once per mode.

| Mode | Runs | Answer pass | Tool pass | Pass (answer and tool) | Errors | Flagged runs (questions) | Response cut at the limit | Final answer cut |
|---|---|---|---|---|---|---|---|---|
| Baseline | 831 | 187 | n/a | 187 | 0 | 369 (157) | 65 | 63 |
| MCP | 831 | 694 | 806 | 688 | 0 | 371 (138) | 5 | 5 |

These counts differ from the automatic grade in the 01A-171 README (baseline
215 pass and 363 flagged, MCP 720 pass and 306 flagged). That grade is the
runner grader alone. Here the 82 questions with a key-facts checklist are
graded by the checklist, which is stricter, and a run is also flagged when
checklist items wait for a person or when the checklist and the runner
disagree.

Flagged runs by category (the review workload):

| Mode | A | B | C | D | E | F | G | H | All |
|---|---|---|---|---|---|---|---|---|---|
| Baseline | 22 | 35 | 17 | 84 | 66 | 38 | 81 | 26 | 369 |
| MCP | 1 | 4 | 10 | 92 | 72 | 71 | 99 | 22 | 371 |
| Both | 23 | 39 | 27 | 176 | 138 | 109 | 180 | 48 | 740 |

Of the flagged runs, 333 pass and 407 fail automatically, so the review can
move the rates in both directions.

**Truncation.** 70 runs have a response cut at the 2,048-token limit (65
baseline, 5 MCP). In 68 of them the final answer itself was cut (63 baseline,
5 MCP); in the other 2 (baseline B068 and B257) only an earlier turn was cut
and the graded final answer is complete. A failure with a cut final answer
shows truncation, not wrong content. Only 13 of the 68 are
flagged, so the reviewers do not see the others in the flagged sheet.
`results-automatic.md` lists the questions and gives the pass rate without
these runs.

### Sampling plan with two AI graders (13 November 2026)

Decided by the verifier on 12 November 2026, because 740 flagged runs could
not all be reviewed by people before the report.

**Method.** Two AI graders from two providers graded the answer of each of the
740 flagged runs (`campaign1/ai-graders/`, with the frozen prompt, the model
names and the raw results). They saw only the question, the evaluation
criteria, the expected answer and the answer, under an opaque run id: no mode,
no tool calls, no automatic verdict. The final answer verdict of a flagged run
is then:

1. the **human verdict**, where a person reviewed the run;
2. otherwise the **AI-agreed verdict**, where both AI graders give the same
   verdict (683 of the 740 runs);
3. a run on which the AI graders disagree (57 runs: 53 MCP, 4 baseline) has no
   final answer verdict until its part reviewer decides it.

The AI verdict replaces **only the answer verdict**. The tool verdict stays the
automatic one, and a run passes when its answer passes and, in MCP mode, its
tool check passes. Runs that were not flagged keep their automatic verdicts.
The graded file records for every run where its final verdict comes from
(`final.source`: `human`, `ai_agreed` or `automatic`), so the table and the
report can say how many verdicts are human and how many are AI-agreed.

**Check of the AI-agreed verdicts.** People remain the standard:

* each part reviewer scores 15 runs drawn at random from the agreed runs of
  the part (45 in total), on a sheet with the columns of the normal review
  sheet and no AI verdict, so the check is blind to the AI graders;
* the blind sample of 30 answers is scored by a person, and a second reviewer
  scores it again (01A-173);
* if the human verdicts agree with the AI-agreed verdicts in less than 90 % of
  these runs, AI-agreed verdicts do not replace human review.

Two AI graders agreeing does not make a verdict right: both can share a
misreading. The spot-check measures how often that happens; it does not
remove it.

| File | What it is |
|---|---|
| `campaign1/ai-graders/ai-verdicts.csv` | One row per flagged run: `run_key` and the verdict of each AI grader (joined from the id map and the two result files by `ai-table`) |
| `campaign1/review-parts.csv` | The part and reviewer of each of the 740 flagged runs |
| `campaign1/ai-graders/spot-check-list.csv` | The 45 spot-check runs: run key, part, mode, the AI-agreed verdict and the seed |

AI graders against each other: 683 of 740 runs agree (92.3 %; 229 both pass,
454 both fail), 57 disagree. Disagreements by part: 28, 23 and 6.

**Spot-check draw.** Seed 172. In each part 15 runs are drawn from the agreed
runs without replacement, spread over mode and agreed verdict: every
combination that has runs gets at least one, the rest in proportion to its
size. A part holds no question of its reviewer's own sets, so no drawn run has
to be replaced.

| Part | Agreed runs | Baseline fail | Baseline pass | MCP fail | MCP pass | Drawn |
|---|---|---|---|---|---|---|
| 1 | 264 | 7 | 1 | 3 | 4 | 15 |
| 2 | 232 | 6 | 1 | 4 | 4 | 15 |
| 3 | 187 | 6 | 1 | 2 | 6 | 15 |

Each reviewer gets one sheet with the disagreements and the spot-check runs of
the part together, in question order and without a mark of which is which: 43,
38 and 21 runs. A run that a reviewer scored on the first sheet keeps that
verdict.

```bash
D=docs/evaluation/01A-172/campaign1
python -m scripts.evaluation.campaign_grading ai-table \
    --map $D/ai-graders/input-map.csv \
    --results fable=$D/ai-graders/results/fable.csv \
              astra=$D/ai-graders/results/astra.csv \
    --out $D/ai-graders/ai-verdicts.csv
# on a working copy of the graded file until the review is merged:
python -m scripts.evaluation.campaign_grading apply-ai \
    --graded graded-with-ai.json --verdicts $D/ai-graders/ai-verdicts.csv
python -m scripts.evaluation.campaign_grading spot-check \
    --graded graded-with-ai.json --parts $D/review-parts.csv \
    --seed 172 --per-part 15 --out $D/ai-graders/spot-check-list.csv
# after the reviewers return their sheets (apply-review once per sheet):
python -m scripts.evaluation.campaign_grading spot-agreement \
    --graded graded-with-ai.json --list $D/ai-graders/spot-check-list.csv \
    --out $D/ai-graders/spot-check-agreement.json
python -m scripts.evaluation.campaign_grading check --graded graded-with-ai.json \
    --agreement $D/agreement.json \
    --spot-agreement $D/ai-graders/spot-check-agreement.json
```

`ai-table` needs the id map and the result files of the AI graders, which are
in the pull request of the AI grading. `apply-ai` refuses the whole table if
one row is wrong (unknown run, run not flagged, a value that is not pass or
fail), and can be run again. The committed `graded.json` does not hold AI
verdicts yet: they are merged into it together with the human verdicts when
the review is complete.

### Campaign 1 reviewers

Named by the verifier on 12 November 2026.

| Sheet | Flagged runs in the part | Second sheet (disagreements + spot-checks) | Reviewer |
|---|---|---|---|
| Part 1: categories A and B, and the questions B001–B034, B162–B250 and B263–B277 of categories D, E and F | 292 | 28 + 15 | bdamarla |
| Part 2: categories C, G and H | 255 | 23 + 15 | pranavipotnuru |
| Part 3: categories D, E and F without the questions B001–B034, B162–B250 and B263–B277 | 193 | 6 + 15 | santhu1001 |

The blind sample of 30 answers, split by authorship (verifier, 13 November;
she then gave the six answers of the third row to santhu1001):

| Blind answers | Number | Scored by | State on 14 November |
|---|---|---|---|
| S001, S002, S005, S012, S013, S014, S015, S018, S019, S021, S022, S023, S024, S027, S028 | 15 | DrPoojaShah | Returned, 15 of 15 scored |
| S003, S007, S008, S009, S011, S016, S025, S029, S030 | 9 | pranavipotnuru | Returned, 9 of 9 scored |
| S004, S006, S010, S017, S020, S026 | 6 | santhu1001 | Returned, 6 of 6 scored |
| All 30, second independent review (01A-173) | 30 | wabdelma | Returned, 30 of 30 scored |

The first blind scoring of the 30 answers by Matt2434 was AI-assisted. It is
kept, labelled as it is, and is not one of the rows above.

* **Nobody reviews a question they wrote.** The bank does not record authors,
  so the check uses the `origin` column and the owner of the task that added
  each set:

  | Questions | `origin` | Task that added the set | Owner |
  |---|---|---|---|
  | B001–B034 | `catalogue` | 01A-73 | santhu1001 |
  | B035–B161 | `claude`, `chatgpt`, `gemini` | 01A-151 | DrPoojaShah |
  | B162–B250 | `01A-166` | 01A-166 | santhu1001 |
  | B251–B262 | `01A-169` | 01A-169 | Matt2434 |
  | B263–B277 | `01A-168` | 01A-168 | santhu1001 |

  For the sets of 01A-151 the questions were written by LLMs; the task owner
  reviewed and reworded them and wrote their evaluation criteria.
* **Flagged sheets: no reviewer has a question of a set of their own task.**
  The runs of categories D, E and F that belong to the three sets of the
  reviewer of part 3 are in part 1. Parts 1 and 2 are reviewed by people who
  own no set.
* **Correction (13 November).** The first sheets, sent on 12 November, left the
  catalogue set in part 3: 62 runs of 11 questions (B003, B016, B017, B018,
  B019, B020, B021, B023, B026, B027 and B034). Verdicts entered on those rows
  of the first part 3 sheet are not used. The second sheets follow the table
  above.
* **Blind sample.** The first blind scoring (Matt2434) was AI-assisted, so it
  does not count as the human blind check; it is kept, labelled as it is. The
  human blind review is split by authorship (verifier, 13 November). The
  verifier wrote the criteria of the 15 sampled questions of the 01A-151 sets
  (S003, S004, S006, S007, S008, S009, S010, S011, S016, S017, S020, S025,
  S026, S029 and S030), so she scores the other 15 (S001, S002, S005, S012,
  S013, S014, S015, S018, S019, S021, S022, S023, S024, S027 and S028), and
  the 15 of the 01A-151 sets are scored by people who wrote none of them.
  Each reviewer scores a sheet with only their rows, answers only.
* **Why the 15 of the 01A-151 sets have two scorers.** Five of them are the
  same runs as in the first part 2 sheet, which shows the automatic verdict
  (S004, S010, S017, S020 and S026), and S006 is the same question there. The
  reviewer of part 2 (pranavipotnuru) therefore scores the other nine, and the
  verifier gave these six to santhu1001, whose part 3 sheets hold none of
  them.
* 20 of the 30 blind questions are also in a flagged sheet. No blind answer is
  scored by a person whose own flagged sheets, first or second, hold its
  question: the verifier and the second reviewer review no flagged run, none
  of the nine questions of pranavipotnuru is in a part 2 sheet, and none of
  the six of santhu1001 is in a part 3 sheet. Nobody opens `graded.json`,
  `blind-sample-key.json`, the AI graders' results or the results tables
  before their scores are in.
* Each row of a returned sheet records its own reviewer. `apply-review` is run
  once per returned sheet; a part-finished sheet can be merged, and blank rows
  stay "not reviewed".

## Dry run on existing evidence (29 October 2026)

To test the pipeline end to end before the campaign, it was run on the two
bank-format evidence files already on `main`. Both are MCP mode with one
repeat:

* the 01A-210 live check (B001, B003);
* the 01A-169 multi-turn dry run (B048, B068, B251–B262).

The outputs are in [`dry-run/`](dry-run/):

* [graded runs](dry-run/graded.json)
* [flagged-run sheet](dry-run/flagged-review.csv)
* [blind sample](dry-run/blind-sample.csv) and its [key](dry-run/blind-sample-key.json)
* [table](dry-run/results.md) and [CSV](dry-run/results.csv)

| Result | Value |
|---|---|
| Runs graded | 16 (16 with all three verdicts) |
| Answer verdict from the checklist / from the runner | 14 / 2 |
| Overall pass (automatic) | 14 of 16 |
| Flagged for a person | 8 |
| Blind sample | 16 (all 16 scored runs; fewer than 30 exist) |

The two runs that fail are both cases where the checklist is stricter than
the runner grader. Both are flagged `checklist_and_runner_disagree`, which is
what the review step is for:

* **B251.** The answer gives Norfolk 4.18 and Bristol 4.03 kWh/kWp/day and says the
  difference is "in favor of Norfolk", but the `norfolk_higher` item scored 0.
  This looks like a detector that misses that wording. It is handed to the
  grader-rules task (01A-179) and not changed here.
* **B262.** The answer gives both values in their own units with no subtraction,
  but it never names the Global Solar Atlas or NASA POWER, so the critical
  `sources_side_by_side` item scored 0. Whether that is a fail is a judgement
  for the reviewer.

Two more runs (B260, B261) pass provisionally: their "no invented value"
items need a person. These cases show why every flagged run gets a human
verdict before a rate is reported.

## Exit criteria

* [x] Every campaign 1 run has an answer, a tool and an overall verdict. *1,662 of 1,662 runs (12 November, `campaign1/graded.json`), each counted once.*
* [ ] Every flagged run has a final answer verdict that is human or AI-agreed: a human verdict with a note, or the verdict on which both AI graders agree; every run on which the AI graders disagree has a human verdict; and the reviewers' spot-check of 45 agreed runs agrees with the AI-agreed verdict in at least 90 % (sampling plan of 12 November; the AI verdict replaces only the answer verdict, the tool verdict stays automatic). *Campaign 1: 683 of 740 AI-agreed, 57 wait for a person, 0 human verdicts and 0 of 45 spot-checks so far. Before sample (all flagged runs reviewed by a person): the 82 verdicts are not applied yet.*
* [ ] At least 30 randomly sampled answers, stratified by category and difficulty, are scored blind. *Before sample: 30 of 30 scored (01A-227). Campaign 1: 30 of the 30 answers are scored by a person on 14 November (15 by DrPoojaShah, 9 by pranavipotnuru, 6 by santhu1001), and the second review of all 30 is returned; the scored sheets are committed with the results.*
* [ ] The first results table by mode, category, difficulty and persona is committed under `docs/evaluation/`. *Automatic tables only so far (`before-sample/results-automatic.md`, `campaign1/results-automatic.md`). The tables with the human verdicts follow the review.*
* [ ] The 102-question before sample is graded first, then the full-bank Campaign 1. *Both graded automatically (5 and 12 November). Still open in both: the human verdicts on the flagged runs and the final table.*
* [ ] Pull request reviewed and merged. Verifier: Pooja Jitendra Shah. *This PR holds the pipeline; the graded results come in a separate PR.*

## Tests

`tests/unit/test_campaign_grading.py` (24 tests, no network) checks:

* three verdicts per run;
* errors kept and excluded from the rates;
* the majority change from baseline to MCP;
* refusal of duplicate runs, and trial numbers across resumed batches;
* a batch resumed with fewer repeats is renumbered by its repeat offset, an
  error run completed in another file is left out and listed, an error run
  never completed stays, and `check` fails when a repeat is missing or
  counted twice;
* that the regrade matches the runner on the 27 October dry run;
* that disagreement and pending flags are raised;
* that review-sheet validation works;
* the sample's size, seeding, strata and blindness, also at campaign scale
  (1,662 synthetic runs: 30 answers, every category-difficulty pair covered);
* that a pair missing from the evidence is reported as not reachable;
* that the repeat statistics show n/a when there is one run per question;
* the review sheet keeps the repeats of a question together;
* that runs with a response cut at the output-token limit are marked, that a
  cut final answer is told apart from a cut earlier turn, and that the table
  gives the pass rate without the cut final answers, without changing a
  verdict;
* the agreement figures and the exit-criteria check;
* the sampling plan: the AI graders' result files are joined on the opaque run
  id; an AI-agreed verdict replaces only the answer verdict and never a human
  one; a wrong verdict table is refused as a whole; the spot-check draw is
  seeded and covers every mode and verdict; and the spot-check agreement and
  the exit criteria follow the reviewers' verdicts.

```bash
python -m pytest tests/unit/test_campaign_grading.py -q
```

## Limits

* The 01A-137 metrics that need a person or a step trace are left to 01A-173
  and the failure diagnosis. These are the wrong-answer and over-decline rates,
  failures by cause, and tool-selection accuracy per step.
* Group rates rest on few questions per group and are indicative only.
