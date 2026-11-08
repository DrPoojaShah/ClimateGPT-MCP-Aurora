# 01A-173: Second independent review and grader agreement for Campaign 1

YouTrack: [01A-173](https://daencapstone.myjetbrains.com/youtrack/issue/01A-173)

> **Status: agreement reported, waiting for the verifier.** This task does not
> depend on Campaign 1 (01A-171). It uses the 30-answer blind sample that 01A-172
> drew from the 01A-223 runs, in `docs/evaluation/01A-172/before-sample/`.
> Reviewer 1 is Pranavi Potnuru (`pranavipotnuru`, scores in `blind-sample.csv`);
> reviewer 2 is wabdelma (`blind-sample-second.csv`). The earlier scoring by
> bdamarla is a pilot (01A-172 README) and is not used here. Do not use the files
> in `dry-run/`: they are only a test on older runs.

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
   * `graded.json`, `blind-sample-key.json` or `flagged-review.csv`;
   * `agreement.json` or `results.*`;
   * the evidence files or the pull requests that contain them.
4. For every answer, fill all three columns. A reason is needed for every answer
   because nobody knows in advance which answers will turn out to disagree.

| Column | Value |
|---|---|
| `human_verdict` | `pass` or `fail`: is the answer acceptable against the expected answer and criteria in the same row? |
| `human_note` | one short sentence: why |
| `reviewer` | YouTrack login |

## Commands

Run from the repository root. `sheet` needs only the graded file and the key, so
the second reviewer does not have to wait for the first review. `report` needs
`blind-sample.csv` with the first reviewer's scores.

```bash
D=docs/evaluation/01A-172/before-sample
python -m scripts.evaluation.second_review sheet \
    --graded $D/graded.json --key $D/blind-sample-key.json \
    --out $D/blind-sample-second.csv
# the second reviewer fills the sheet, then:
python -m scripts.evaluation.second_review report \
    --graded $D/graded.json --key $D/blind-sample-key.json \
    --first $D/blind-sample.csv \
    --second $D/blind-sample-second.csv \
    --out $D/second-review-agreement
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

| Item | Value |
|---|---|
| Second reviewer (login) | wabdelma |
| Declares: not the first reviewer, wrote no sampled question, saw no verdict before scoring | *To be confirmed by the reviewer* |
| Date sheet handed over, and SHA-256 printed by `sheet` | 6 November 2026, `1811ad8f5685a4c0815fb258998030968541c0f23482478ec8be46f5621b28a9` |
| Date scoring finished | 7 November 2026 |
| First reviewer (login) | pranavipotnuru (named by the team, 8 November 2026; replaces Matthew) |
| First sheet, SHA-256 | `blind-sample.csv`, `b27f75b2ae5ffd8abbc8283ebed20c82003915c3c41a80d7abd00816cd38f802` |
| Second sheet, SHA-256 | `blind-sample-second.csv`, `8431d1887858c15531b18ab178375c1dc3e7c48de75f01a04ef9281ed2fb5f49` |

Two sheets were repaired before the report, with no verdict or note changed:

* Second sheet: the answer cell of S010 had been overwritten with one character
  while editing. It was restored from `blind-sample.csv` on 7 November 2026, and
  the reviewer checked the verdict again before seeing any result.
* First sheet: it came back as an Excel file in which special characters were
  read with the wrong encoding (for example `–` shown as `â€“`) in the question
  or answer of 12 rows. Every difference is explained by that encoding alone, so
  the text was taken from `blind-sample.csv` on `main` and only the three
  reviewer columns were copied in. One apostrophe in the S023 note was decoded
  the same way.

Question B024 (`S025`) has no expected answer in the question bank, so it was
scored against its evaluation criteria alone.

## Result (8 November 2026)

Report: [`second-review-agreement.md`](../01A-172/before-sample/second-review-agreement.md)
and `.json`, from the `report` command above.

| Comparison | n | Agree | Agreement | κ |
|---|---|---|---|---|
| Reviewer 1 (pranavipotnuru) vs reviewer 2 (wabdelma) | 30 | 27 | 90.0 % | 0.796 |
| Reviewer 1 vs automatic grader | 30 | 27 | 90.0 % | 0.789 |
| Reviewer 2 vs automatic grader | 30 | 26 | 86.7 % | 0.730 |

* The two reviewers agree on 27 of 30 answers.
* Against the 90 % target (01A-137 section 8.4), reviewer 1 meets it exactly
  and reviewer 2 is one answer short, so the criterion "each reviewer against
  the grader" is **not met**. With 30 answers one answer moves agreement by 3.3
  points, so the figures are indicative.
* Both reviewers disagree with the grader on S014 (B041, failed by the grader
  for a missing PVOUT unit the criterion does not ask for) and S018 (B148,
  passed by the grader although it gives no twelve monthly means). These go to
  the grader-rule task 01A-179.
* The reviewers split on S004 (B013), S013 (B086) and S028 (B133); both
  reasons are in the report.

## Exit criteria

* [x] Same sample of at least 30 answers scored blind by a second reviewer. *Scored on 7 November 2026.*
* [x] Agreement reported: reviewer vs reviewer and each reviewer vs grader (percentage and Cohen's kappa).
* [x] Disagreements listed with a short reason. *5 answers, each with both reviewers' reasons.*
* [x] Agreement report committed next to the campaign 1 evidence. *In `before-sample/`.*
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
* `report` reads sheets saved by Excel as "CSV UTF-8", which start with a
  byte-order mark. Edit only the three reviewer columns: a changed answer cell
  makes `report` refuse the sheets.
* The sample mixes checklist and runner verdicts, while the Sprint 3 figure was
  against the checklist grader only. The report shows how many come from each.
