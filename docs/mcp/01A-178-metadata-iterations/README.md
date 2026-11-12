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

The final version is recorded here for Campaign 2 (01A-174).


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
