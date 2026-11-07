# 01A-172: Grade campaign 1 and build the first results table

YouTrack: [01A-172](https://daencapstone.myjetbrains.com/youtrack/issue/01A-172) · Owner: Bhuvan Sri Sai Damarla · Verifier: Pooja Jitendra Shah

> **Status: before sample graded automatically (5 November 2026); human review
> in progress. Campaign 1 not graded yet.** Grading runs in two passes
> on the frozen version (01A-170, commit `7d2da23`): first the 102-question
> before sample (01A-223, see [Before sample](#before-sample-01a-223)), then
> the full-bank Campaign 1 (01A-171: 277 questions × 2 modes × 3 repeats =
> 1,662 runs in six batch files). The results of each pass go in a separate
> pull request. This folder holds the grading pipeline, its tests and a dry run
> on evidence that already exists. The dry-run numbers below are **not**
> campaign results. No human verdict has been entered yet. The automatic
> grading of the before sample is in [`before-sample/`](before-sample/).

## What this task does

Campaign 1 produces one evidence file per mode and batch (`--out` of the
runner, see the 01A-171 README). This task grades every run offline, with no
request sent to ClimateGPT, and is the first of the two human reviews in the
test plan (01A-137 sections 8.1 and 8.4; the second is 01A-173).

`scripts/evaluation/campaign_grading.py` does it in five steps:

| Step | Command | Output |
|---|---|---|
| 1. Grade every run | `grade` | `campaign1-graded.json` |
| 2. Sheet of every flagged run | `review-sheet`, then `apply-review` | `campaign1-flagged-review.csv` |
| 3. Blind random sample | `sample`, then `agreement` | `campaign1-blind-sample.csv`, `…-key.json`, `campaign1-agreement.json` |
| 4. Results table | `table` | `campaign1-results.md`, `campaign1-results.csv` |
| 5. Exit-criteria check | `check` | printed |

### How a run is graded

| Verdict | Rule |
|---|---|
| Answer | The key-facts checklist (01A-154.1, each item 0/1/2, pass ratio 0.75, failing rules F1–F4) for every question that has one: 82 of the 277 frozen questions (all of categories F and G, and every 01A-168 and multi-turn question; 84 checklists in 01A-154.1). Every other question: the runner grader 01A-153.2 (reference values with tolerance, expected status and decline). A `provisional_pass` (manual items not yet scored) counts as a pass and is flagged. |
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

Separately from the flags, a run is marked `output_limit_reached` when any
model response in it stopped at the output-token limit (`finish_reason`
`length` in the evidence; the endpoint allows 2,048 tokens). Such an answer may
be cut short. The mark does not change any verdict and does not flag the run
by itself; it is shown in the review sheet, listed in the graded file under
`output_limit`, and counted in the results table, so the review and the
failure diagnosis can see it.

### Human review of flagged runs

The sheet shows `output_limit_reached` (`yes` when the answer was cut at the
output-token limit). The reviewer fills four columns of
`campaign1-flagged-review.csv`:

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
| `graded.json` | Every run with its three automatic verdicts, flags and `output_limit_reached` | Automatic grading done |
| `flagged-review.csv` | The 82 flagged runs for the human review | Waiting for the reviewers |
| `blind-sample.csv` | The 30 blind answers, no mode, tools or verdicts | Waiting for the first reviewer's scores |
| `blind-sample-key.json` | Which run each blind answer is, with its automatic verdict | For `agreement` and the 01A-173 second review only |

Automatic grading, before any human verdict:

| Mode | Runs | Pass (answer and tool) | Errors | Flagged | Cut at the output limit |
|---|---|---|---|---|---|
| Baseline | 102 | 21 | 0 | 42 | 13 |
| MCP | 102 | 78 | 0 | 40 | 0 |

The 13 baseline answers cut at the 2,048-token limit are B028, B041, B045,
B068, B070, B078, B105, B130, B187, B195, B230, B236 and B245. The blind sample
has 30 answers covering 19 of the 20 category-difficulty pairs (B/challenging
is not reachable). These numbers are unweighted and change once the human
verdicts are applied; they are not the before-sample result.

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

Run from the repository root after the 01A-171 evidence is on `main`. List
every evidence file, including resumed `--only` batches. Two runs with the same
question and repeat in one file are refused; runs of the same question from
different batches are numbered as separate trials, so a resumed batch is never
merged silently.

```bash
D=docs/evaluation/01A-172
E=docs/evaluation/01A-171     # folder and file names as listed in the 01A-171 run log
python -m scripts.evaluation.campaign_grading grade \
    --evidence $E/RUN-baseline-B001-B139.json $E/RUN-baseline-B140-B277.json \
               $E/RUN-mcp-B001-B069.json $E/RUN-mcp-B070-B139.json \
               $E/RUN-mcp-B140-B208.json $E/RUN-mcp-B209-B277.json \
               <any resumed --only batch files> \
    --out $D/campaign1-graded.json
python -m scripts.evaluation.campaign_grading review-sheet \
    --graded $D/campaign1-graded.json --out $D/campaign1-flagged-review.csv
python -m scripts.evaluation.campaign_grading sample --graded $D/campaign1-graded.json \
    --seed 172 --out $D/campaign1-blind-sample.csv --key $D/campaign1-blind-sample-key.json

# reviewers fill both sheets, then:
python -m scripts.evaluation.campaign_grading apply-review \
    --graded $D/campaign1-graded.json --sheet $D/campaign1-flagged-review.csv
python -m scripts.evaluation.campaign_grading agreement --graded $D/campaign1-graded.json \
    --sheet $D/campaign1-blind-sample.csv --key $D/campaign1-blind-sample-key.json \
    --out $D/campaign1-agreement.json
python -m scripts.evaluation.campaign_grading table --graded $D/campaign1-graded.json \
    --agreement $D/campaign1-agreement.json --title "Campaign 1 results" \
    --out $D/campaign1-results
python -m scripts.evaluation.campaign_grading check \
    --graded $D/campaign1-graded.json --agreement $D/campaign1-agreement.json
```

`check` exits with 0 only when every exit criterion that can be read from the
files is met.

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

* [ ] Every campaign 1 run has an answer, a tool and an overall verdict. *The pipeline does this for every run (dry run: 16 of 16). Waiting for the 01A-171 evidence.*
* [ ] Every flagged run has a human verdict and a note. *The sheet and the validation are ready. Waiting for the evidence.*
* [ ] At least 30 randomly sampled answers, stratified by category and difficulty, are scored blind. *The sampler and the agreement report are ready. Waiting for the evidence.*
* [ ] The first results table by mode, category, difficulty and persona is committed under `docs/evaluation/`. *The table is generated (dry-run version in `dry-run/results.md`). The campaign version follows the run.*
* [ ] The 102-question before sample is graded first, then the full-bank Campaign 1. *Before sample graded automatically on 5 November (files in `before-sample/`). Still open: human verdicts on the 82 flagged runs, the first blind scores, and the before-sample table. Campaign 1 follows the 01A-171 evidence.*
* [ ] Pull request reviewed and merged. Verifier: Pooja Jitendra Shah. *This PR holds the pipeline; the graded results come in a separate PR.*

## Tests

`tests/unit/test_campaign_grading.py` (16 tests, no network) checks:

* three verdicts per run;
* errors kept and excluded from the rates;
* the majority change from baseline to MCP;
* refusal of duplicate runs, and trial numbers across resumed batches;
* that the regrade matches the runner on the 27 October dry run;
* that disagreement and pending flags are raised;
* that review-sheet validation works;
* the sample's size, seeding, strata and blindness, also at campaign scale
  (1,662 synthetic runs: 30 answers, every category-difficulty pair covered);
* that a pair missing from the evidence is reported as not reachable;
* that the repeat statistics show n/a when there is one run per question;
* the review sheet keeps the repeats of a question together;
* that answers cut at the output-token limit are marked in the graded file,
  the review sheet and the table, without changing a verdict;
* the agreement figures and the exit-criteria check.

```bash
python -m pytest tests/unit/test_campaign_grading.py -q
```

## Limits

* The 01A-137 metrics that need a person or a step trace are left to 01A-173
  and the failure diagnosis. These are the wrong-answer and over-decline rates,
  failures by cause, and tool-selection accuracy per step.
* Group rates rest on few questions per group and are indicative only.
