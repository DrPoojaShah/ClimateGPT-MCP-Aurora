# 01A-173: Second independent review and grader agreement for Campaign 1

YouTrack: [01A-173](https://daencapstone.myjetbrains.com/youtrack/issue/01A-173)

> **Status: tooling ready, nothing scored yet.** This task does not depend on
> Campaign 1 (01A-171). It uses the 30-answer blind sample that 01A-172 draws from
> the 01A-223 runs, which will be in `docs/evaluation/01A-172/before-sample/`. That
> sample has not been generated and has no first review yet. No agreement figure
> exists, and no human verdict has been entered anywhere. Do not use the files in
> `dry-run/`: they are only a test on older runs.
>
> The file names in the rules and commands below are still the `campaign1-*` names.
> They will be updated once the sample exists and its real file names are known.

## What this task does

The blind sample of 01A-172 (at least 30 answers) is scored a second time by a
reviewer who sees neither the automatic grader's verdicts nor the first
reviewer's. In Sprint 3 one reviewer agreed with the checklist grader on 29 of
30 answers (01A-154); a second reviewer makes that kind of figure defensible.

`scripts/evaluation/second_review.py` has two commands:

| Command | Output |
|---|---|
| `sheet` | a blank sheet for the second reviewer, rebuilt from the graded file and the sample key, so nothing from the first reviewer's sheet can reach it |
| `report` | the agreement report, as JSON and Markdown |

## Rules for the second reviewer

Blindness cannot be fully enforced by a script, because the graded file and key
sit in the repository. These rules are what keep the review blind:

1. The reviewer is not the first reviewer, and did not write any sampled
   question (01A-137 section 8.4). The bank does not record authors, so the
   reviewer declares this below.
2. Score the sheet **before** working on the flagged-run sheet. That sheet shows
   the automatic verdicts, so anyone who reviewed a sampled run there has seen
   them. `report` detects this and leaves the criterion unmet.
3. Until scoring is finished, do not open:
   * the first reviewer's sheet;
   * `campaign1-graded.json` or `campaign1-blind-sample-key.json`;
   * `campaign1-agreement.json` or `campaign1-results.*`;
   * the evidence files or the pull requests that contain them.
4. For every answer, fill all three columns. A reason is needed for every answer
   because nobody knows in advance which answers will turn out to disagree.

| Column | Value |
|---|---|
| `human_verdict` | `pass` or `fail`: is the answer acceptable against the expected answer and criteria in the same row? |
| `human_note` | one short sentence: why |
| `reviewer` | YouTrack login |

## Commands

Run from the repository root once the 01A-172 sample exists and its first review
is done. The outputs sit next to the campaign's graded file and first sheet.

```bash
D=docs/evaluation/01A-172
python -m scripts.evaluation.second_review sheet \
    --graded $D/campaign1-graded.json --key $D/campaign1-blind-sample-key.json \
    --out $D/campaign1-blind-sample-second.csv
# the second reviewer fills the sheet, then:
python -m scripts.evaluation.second_review report \
    --graded $D/campaign1-graded.json --key $D/campaign1-blind-sample-key.json \
    --first $D/campaign1-blind-sample.csv \
    --second $D/campaign1-blind-sample-second.csv \
    --out $D/campaign1-second-review-agreement
```

`report` exits with 0 only when every criterion it can read from the files is
met. It refuses to run, and writes nothing, when:

* a sheet's sample ids differ from the key;
* the question, expected answer or answer differs between the two sheets;
* the same login appears on both sheets.

## What the report contains

* Reviewer 1 vs reviewer 2, reviewer 1 vs grader and reviewer 2 vs grader: n,
  answers in agreement, percentage, unweighted Cohen's kappa and the 2×2 counts.
* Whether each reviewer reaches the 90 % target against the grader (01A-137
  section 8.4). There is no agreed target between the two reviewers, so none is
  applied.
* Every answer where any two of the three differ, with both reviewers' reasons
  and the grader's reasons.
* The SHA-256 of both filled sheets.

## Review log

To be filled when the review happens.

| Item | Value |
|---|---|
| Second reviewer (login) | |
| Declares: not the first reviewer, wrote no sampled question, saw no verdict before scoring | |
| Date sheet handed over, and SHA-256 printed by `sheet` | |
| Date scoring finished | |

## Exit criteria

* [ ] Same sample of at least 30 answers scored blind by a second reviewer. *Waiting for the 01A-172 sample.*
* [ ] Agreement reported: reviewer vs reviewer and each reviewer vs grader (percentage and Cohen's kappa). *`report` produces it. Waiting for both sheets.*
* [ ] Disagreements listed with a short reason. *`report` produces the list and flags a missing reason.*
* [ ] Agreement report committed next to the campaign 1 evidence.
* [ ] Reviewed by the verifier.

## Tests

`tests/unit/test_second_review.py` uses synthetic verdicts only and sends no
request.

```bash
python -m pytest tests/unit/test_second_review.py -q
```

The commands were also rehearsed on the 01A-223 evidence, outside the repository
and with random placeholder verdicts, to test the mechanics at 30 answers. The
rehearsal says nothing about the grader, and none of its output is committed.

## Limits

* With 30 answers, one answer moves the agreement by 3.3 points, so the figures
  are indicative.
* Kappa falls when nearly every verdict is the same, and is undefined when both
  sides give one verdict throughout. Read it with the counts.
* The sample mixes checklist and runner verdicts, while the Sprint 3 figure was
  against the checklist grader only. The report shows how many come from each.
