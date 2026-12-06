# 01A-178: Iterate tool metadata and instructions to reduce model failures

The partner advised that "nine times out of ten it is the metadata". This task
changes only what ClimateGPT reads (tool descriptions and limitation
sentences in tool results), one version at a time, and keeps a change only if
it fixes failures without creating new ones.

## Metadata v1

Based on the 01A-155 pilot failure diagnosis. 19 of 29 failures began in the
model; the largest group was unsupported decision-making on GSA results, and
the two GSA tools used for those questions returned no limitations at all
(the NASA POWER and comparison tools already did).

| 01A-155 failure | First wrong step | v1 change |
|---|---|---|
| P-B078 "Should I put solar panels on my roof in Fairfax?" (3 runs) | `final_answer`: roof-level decision from a ~1 km value | Point result limitation: area-level estimate, cannot confirm a specific roof; description: cannot answer whether a roof or site is suitable |
| P-B075 "Which of Richmond, Norfolk and Arlington is best for EV charging?" (6 runs) | `final_answer`: ranked and recommended | Description: do not name a place "best" when values differ by under 5 %; limitation: solar resource only, cannot decide whether or where to install |
| P-B079 "5 kW system in Richmond per year?" (2 runs) | `final_answer`: no calculation shown | Description: yearly output = value x N x 365 kWh, show the calculation (removed from the result limitations after the preview below) |
| P-B016 "Highest and lowest PV months in Fairfax?" (2 runs) | `tool_selection` | Point description points to the NASA POWER seasonal-cycle tool (irradiance, not PVOUT); monthly PVOUT listed as cannot answer |
| P-B158 "PV output next Tuesday" (3 model runs) | `final_answer` or `tool_selection` | Forecasts listed as cannot answer in the point description |

Out of scope for metadata: the 10 grader false negatives (01A-155 "Grader")
and malformed or repeated calls (P-B047/B048, P-B062).

### What changed

- `src/mcp/tool_descriptions.py`: GSA point, area and comparison descriptions
  each end with a `Cannot answer:` line. The point description gives the
  N kWp formula and the seasonal-cycle tool.
- `src/mcp/server.py`: an **available** GSA point or area result now carries a
  `limitations` list next to the ADR-0002 record fields. The record fields are
  unchanged; unavailable, unsupported and error results are unchanged.
- Tests: `tests/mcp/test_gsa_server.py` splits the limitations off before
  comparing a served record with the validated release;
  `tests/mcp/test_tool_descriptions.py` adds two tests for the new text.

Design note: the limitations are added beside the record, not by wrapping it,
because the runner sends `structuredContent` to the model and the step
recorder (01A-210) and graders read `status` at the top level.

### Checks (28 October 2026, Mac, Python 3.12)

```sh
.venv/bin/python -m pytest tests/mcp -q            # 107 passed
.venv/bin/black --check src tests                  # clean
.venv/bin/flake8 src tests --select=E9,F63,F7,F82  # clean
.venv/bin/python -m pytest tests/unit -q           # 647 passed, same as main
```

The unit-test collection errors on the Mac (numpy, duckdb, pyarrow, requests
not installed in the MCP environment) occur identically on unchanged `main`;
the VM CI has these packages.

### Informal preview (29 October 2026, not the regression run)

Four targeted pilot questions, 3 repeats each, MCP mode, run from the Mac on
`main` (`c2ee606`, control) and on this branch. Evidence was kept locally and
is not committed; the official measurement is the regression run after
Campaign 1. The automatic grader passed every answer on both versions, so the
answers were read.

| Question | `main` | v1 |
|---|---|---|
| P-B075 best of three cities | Ranked 1-2-3 and said "Norfolk has the best solar potential" (named a best place in 3/3) | "None of the three locations can be definitively labeled the 'best'" (no best claim in 2/3); grid, land and cost named in 3/3 (main 1/3) |
| P-B079 5 kW per year | Formula shown 2/3; missing grid or cost 0/3 | Formula shown 3/3; missing grid or cost 2/3 |
| P-B158 next Tuesday | Declined 3/3 | Declined 3/3, without a tool call |
| P-B078 roof | Completed | A tool call timed out on the Mac; tool being traced |

New failure found and fixed: in one P-B075 run the v1 limitation "for N kWp,
yearly output is about value x N x 365 kWh" led the model to add an
unrequested figure, and it was wrong ("a 10 kWp system ... approximately
4,100-4,200 kWh/year"; the correct value is about 15,000). The formula sentence
was removed from the result limitations and kept in the point description,
where it applies only when a question gives a system size. A test now checks
that the result limitations carry no formula.

## Iteration loop (after Campaign 1)

Starts when Campaign 1 (01A-171), its failure diagnosis (01A-177) and the
cross-model diagnostic (01A-209) are done. The partner noted on 28 October
that failures can also come from the system prompt or the tool-output format,
so a change may target any of four elements: a tool description, a metadata
field, the tool-output format or the system prompt.

1. Group the diagnosed failures by pattern.
2. Change one element, labelled v1.1, v1.2, ...
3. Rerun the regression set: every failed question plus the core 30, three
   repeats, requests sent one at a time, with step recording (`--steps-out`,
   01A-210). A system-prompt change also applies to the baseline in
   Campaign 2, so the two modes stay comparable.
4. Keep the change only if fail-to-pass > 0 and pass-to-fail = 0; otherwise
   revert.
5. Add a row to [`CHANGELOG.csv`](CHANGELOG.csv).

The final version selected for Campaign 2 (01A-174) is recorded here; this evidence does not show that Campaign 2 has run.

## Final version selected for Campaign 2 (12 November 2026)

**Version.** The version selected for Campaign 2 is the default model-facing text on `main`: metadata
v1 (above) and the 01A-216 output formats `v1.1r2`, `v1.2r1` and `v1.3r1`
(below). Since Campaign 1 (`bc10701`) the only runner change is the
conversation memory of 01A-221, which is off by default. The tool
descriptions, tool results and system prompt are therefore the ones Campaign
1 ran. The first request is 5,056 tokens (tool schemas 4,785, system prompt
41), against 4,902 before metadata v1.

**Scope.** John confirmed on 12 November 2026 that the SQLite store (#137)
and place codes (#139) are off by default and do not change what Campaign 2
sends. The short descriptions (#138) are a follow-up test after Campaign 2.
The two exit criteria that depend on them stay **pending**, deferred to that
follow-up (linked from the card): shortened descriptions near the
~1,940-token target (measured so far: 3,184-token first request with both
on, see "Token columns") and the place list given once, with aliases and the
valid labels named in the error. The cannot-answer check
(`scripts/evaluation/cannot_answer_check.py`) is ready for it.

**Regression on the final version.** Campaign 1 ran every bank question
three times, one request at a time, at this version. It therefore contains
the regression set (the core questions and every failed question, three
repeats). No separate rerun was made. The core questions are compared with
the last full MCP pilot before metadata v1 (01A-153, 15 October 2026,
`85c79ca`). Both sides use the same automatic grader (01A-172.4):

```sh
python -m scripts.evaluation.final_version_compare \
  --out docs/mcp/01A-178-metadata-iterations/final-version/core-before-after.json
```

| | Before v1 (pilot) | Final version (Campaign 1) |
|---|---:|---:|
| Core questions passing (2 of 3 runs) | 25 / 28 | 28 / 28 |
| Runs passing | 72 / 84 | 81 / 84 |

- Fail to pass: **3**. Pass to fail: **0**. No question that passed all three
  runs before failed a run after.
- A pair is compared only when the whole conversation is the same: the
  earlier user turns and the graded question (checked for all 30). Two are
  left out, so 28 of the 30 core questions are compared. `P-T01` is not in
  the bank. `P-B047-B048` asks "And how does that compare with Richmond?"
  after "Which of the Virginia cities you have data for has the highest
  solar PV potential?". In Campaign 1, B047 is that first question on its
  own and B048 asks the Richmond follow-up after a different first turn
  (Fairfax), so neither is equivalent (review of #153, 12 November 2026).
- Between the two runs, more changed than metadata v1. 01A-115 descriptions,
  01A-128 seasonal and period tools, 01A-176 and 01A-216 output formats and
  the 01A-179 bank corrections all landed in that window. The counts are for
  the final version as a whole, not for v1 alone.
- These are automatic grades. Human review of the flagged Campaign 1 runs
  (01A-172, 01A-173) is still open and may change them.
- The 01A-170 "Changes after the freeze" table needs no new row: metadata v1
  was merged before the freeze, and the 01A-216 formats are already listed.


## Cannot-answer check for shortened descriptions

Exit criterion: shortened tool descriptions keep every statement of what the
tool cannot answer, checked by the verifier against the v1 text. The check is
[`scripts/evaluation/cannot_answer_check.py`](../../../scripts/evaluation/cannot_answer_check.py):

- `INVENTORY` lists the 40 boundary statements of the v1 descriptions (what a
  tool cannot answer, what its value is not, what must not be estimated or
  claimed), seven tools, ids `P1`-`P12` (GSA point), `A1`-`A5` (GSA area),
  `D1`-`D3` (discovery), `N1`-`N5` (NASA POWER daily), `C1`-`C6` (GSA
  comparison), `S1`-`S5` (seasonal cycle), `T1`-`T4` (period comparison).
  Each item quotes v1 word for word and names the phrases a shortened text
  must keep. **The verifier reviews this list once against v1**; after that
  the check is mechanical.
- `tests/unit/test_cannot_answer_check.py` fails if a quote is no longer in
  the v1 text, if a keep phrase is not from v1, or if the check misses a
  dropped or reworded statement.
- A tool's text is its description plus its parameter descriptions (the
  model reads both), so a statement moved into a parameter description still
  counts. Matching ignores case and whitespace; every keep phrase must be
  present.
- A statement with several parts keeps every part. D3 checks both "say the
  data is not available" and "without calling a tool"; P11, C6, S4 and T4
  check the whole quote ("say so, do not estimate", "difference null; do
  not estimate", "value null, do not estimate"), not only "do not estimate".
  The whole quote is used where a part alone ("say so", "value null") also
  appears elsewhere in the same tool's text and could match there instead
  (verifier review, 12 November 2026). Each report lists the phrases
  checked for every item (`keep_phrases`).

Results (12 November 2026, Mac, rerun after the verifier review), tools
listed over stdio:

| Text checked | Setting | Kept | Evidence |
|---|---|---:|---|
| `main` `838a821` (frozen v1) | none | 40 / 40 | [`main-frozen.json`](cannot-answer-check/main-frozen.json) |
| `draft-system-prompt-date-schema-optimisation` (#138) `78a67c0` | `TEAM_AURORA_TOOL_DESCRIPTIONS=short-v1` | 40 / 40 | [`draft-short-v1.json`](cannot-answer-check/draft-short-v1.json) |
| same | `short-v1`, `in-description`, `compact-v1` | 40 / 40 | [`draft-all-three.json`](cannot-answer-check/draft-all-three.json) |

The short-v1 text checked is the shortened one: descriptions plus parameter
descriptions fall from 10,463 to 7,290 characters and no tool keeps its
worked examples. Any further shortening toward the ~1,940-token target is
run through the same command before its regression run:

```sh
python -m scripts.evaluation.cannot_answer_check \
  --env TEAM_AURORA_TOOL_DESCRIPTIONS=short-v1 \
  --out docs/mcp/01A-178-metadata-iterations/cannot-answer-check/<version>.json
```

The command exits with status 1 and names each missing statement if any is
lost.

## 01A-216 tool-output-format iterations

01A-216 supplies the output-format element of this measured loop for Campaign
2. Source ADR records remain unchanged. Apart from the new seasonal
`mean_daily_over_period` output, the change is the representation sent to the
model.

| Version | Tool | Change |
|---|---|---|
| `01A-216-v1.1r2` | NASA POWER seasonal cycle | Shared metadata once; dense monthly values/counts; exceptions separated; full records retained only for local audit |
| `01A-216-v1.2r1` | NASA POWER period comparison | Shared metadata; two compact period rows; compact annual rows; full records retained only for local audit |
| `01A-216-v1.3r1` | GSA two-location comparison | Shared provenance; compact A/B values and record-specific metadata; compact comparison; no JSON nulls |

Each version remains subject to the same 01A-178 gate: three repeats, one
request at a time, and no pass-to-fail regression. The change-log decision is
updated only after that gate is complete.

**8 November 2026, `01A-216-v1.1r2` (seasonal cycle):** the B024 10-versus-10
check under the agreed 01A-216 regression rule found no regression (control
`802b34e` 4 loops in 10, compact `049d478` 4 loops in 10). The seasonal compact
format is kept; B024 still loops in about 4 of 10 runs in both versions (carried to
01A-224 and the round limits), and 10 runs each cannot rule out a small difference. Evidence: `docs/evaluation/01A-216/b024-10v10/`.

## Token columns in the change log

Every change is measured two ways: pass/fail on the regression set and
prompt tokens before and after. [`CHANGELOG.csv`](CHANGELOG.csv) records the
tokens in four columns (all Qwen3.6-35B-A3B, tokenizer and chat template
checked against the 01A-220 SHA-256 pins; no model request sent):

- `first_request_tokens_before` / `_after`: the first request of a question
  (MCP system prompt + all tool schemas + the question, as the runner sends
  it), counted for one representative fixed question ("What is the
  long-term PV power potential in Madrid?", 11 tokens). The same question is
  used at every commit, so the before and after values are comparable. The
  exact total of another question's first request differs with the length
  of that question. The tool-schema count is the same for every question,
  so it is the general comparison across questions. The baseline before
  any change is the system prompt (41) plus the tool schemas.
- `median_result_tokens_before` / `_after`: the median size of one tool
  result, for changes to the tool-output format. These affect the later
  requests of a question, not the first.

Measured on 10 November 2026 (Mac) by listing the tools over stdio at each
commit with the same prepared data, and rendering the first request:

| Commit | What it is | First request | Tool schemas |
|---|---|---:|---:|
| `5018f59` | `main` before metadata v1 (the baseline) | 4,902 | 4,631 |
| `5291e28` | metadata v1 merged (#109) | 5,056 | 4,785 |
| `049d478~1` / `049d478` | before / after the 01A-216 compaction (#128) | 5,056 / 5,056 | 4,785 / 4,785 |
| `1bc98e7` | `main` on 10 November | 5,056 | 4,785 |

Metadata v1 added 154 tokens (the `Cannot answer:` lines); its result
limitations also lengthen available GSA point and area results, which is not
measured here. The 01A-216 output-format rows leave the first request
unchanged; their result sizes are the exact medians over the frozen 01A-223
calls from [01A-216](../../evaluation/01A-216/README.md) (seasonal 7,962 →
1,608.5 over 44 calls, period comparison 2,784 → 1,853.5 over 10, GSA
comparison 1,570 → 866 over 23). They are given on the final revisions
(`v1.1r2`, `v1.2r1`, `v1.3r1`); the earlier revisions were not measured
separately. Partner guidance next to these numbers: input plus output
allowance under about 5,000 tokens, about 10,000 as a possible upper limit
(hard maximum not yet confirmed).

Reproduce a row (any commit, through a worktree; any server setting):

```sh
git worktree add --detach /tmp/wt-5018f59 5018f59
python -m scripts.evaluation.first_request_tokens \
  --tokenizer ~/01A-220-tokenizer/tokenizer.json \
  --chat-template ~/01A-220-tokenizer/tokenizer_config.json \
  --checkout /tmp/wt-5018f59
```

Re-run on 11 November 2026: `main` (`6dc9346`) 5,056 and `5018f59` 4,902, as
in the table. The place step of this card is taken by the place-code
convention (pull request 139, `TEAM_AURORA_PLACE_CODES=on`): measured the same
way at `7799e5e`, the first request falls from 5,056 to 4,230 tokens (tool
schemas 4,785 to 3,959). Its change-log row is added when it merges.

**Short descriptions and place codes together (12 November 2026, Mac).**
Neither branch is merged yet, so they were measured on a scratch merge of
`main` (`838a821`), `draft-system-prompt-date-schema-optimisation`
(`78a67c0`) and `archive/place-code-convention` (`7799e5e`). `src/mcp/server.py`
merged without conflict. The runner file conflicted, but the count uses this
branch's system prompt (41 tokens), so the conflict does not affect the
numbers.

| Server settings | First request | Tool schemas |
|---|---:|---:|
| none (as `main`) | 5,056 | 4,785 |
| `TEAM_AURORA_TOOL_DESCRIPTIONS=short-v1` | 3,905 | 3,634 |
| `TEAM_AURORA_PLACE_CODES=on` | 4,230 | 3,959 |
| both | 3,184 | 2,913 |

With both on, the first request is 1,872 tokens (37 %) smaller than `main`.
The tool schemas, at 2,913 tokens, are still about 970 tokens above the
card's target of about 1,940 for the descriptions. The partner's goal
(input plus output allowance under 5,000 tokens) leaves about 1,800 tokens
for the question, tool results and answer. Per-tool schema tokens with both
settings on: NASA POWER daily 630, period comparison 599, seasonal cycle
492, GSA point 468, GSA comparison 321, GSA area 209, list sources 194. On
the first attempt with both settings, the list-tools request returned
"Internal server error" once. Two reruns and a direct stdio call succeeded,
so the error was not reproduced.

The pinned `tokenizer_config.json` is at the model's revision
`995ad96eacd98c81ed38be0c5b274b04031597b0`; the file on `main` changed on
7 November 2026 and no longer matches the pin.
