# 01A-216 — Compact the remaining large tool results

## Purpose

01A-176 compacted the bounded NASA POWER daily result. 01A-216 applies the
same principle to the largest remaining model-facing tool results, one tool at
a time, without removing information required for attribution, limitations or
calculation.

The partner guidance is under about 5,000 tokens per request ideally and about
10,000 at most. These are investigation targets, not agreed acceptance
thresholds.

## Before measurement

The before sample is the frozen 01A-223 MCP run from 3 November 2026:

`docs/evaluation/01A-223/01A-223-mcp-20261103-steps.json`

`before/sample-calls-all.json` preserves every affected tool call from that
sample, including repeated calls with identical arguments.

The call counts reproduce the 01A-215 token-profile sample exactly.

| Tool | Calls | Median bytes | Min bytes | Max bytes | Median tokens | Max tokens |
|---|---:|---:|---:|---:|---:|---:|
| NASA POWER seasonal cycle | 44 | 20,556.5 | 19,757 | 20,895 | 7,962 | 8,124 |
| NASA POWER period comparison | 10 | 6,923 | 6,855 | 6,988 | 2,784 | 2,812 |
| GSA location comparison | 23 | 4,497 | 4,468 | 4,535 | 1,570 | 1,584 |

Byte counts are the UTF-8 size of the exact tool-result text recorded in the
model context.

Token counts are the exact Qwen3.6-35B-A3B tokenizer measurements already
produced by 01A-215 on this same frozen 01A-223 sample. They are reused here as
the before-token baseline rather than estimated from bytes.

Files:

- `before/sample-calls-all.json` — every affected call and its arguments
- `before/result-bytes.csv` — byte size of each recorded model-facing result
- `before/result-bytes-summary.json` — per-tool byte summary

## Order of changes

Changes are made and measured one tool at a time:

1. NASA POWER seasonal cycle
2. NASA POWER period comparison
3. GSA location comparison

Each retained change must preserve the required information and create no new
failures in the affected three-repeat regression run.

## Seasonal-cycle v1.1r1

`get_nasa_power_seasonal_cycle_at_location` is the first 01A-216 tool changed.

Retained format: `01A-216-v1.1r2`.

The analytical function still constructs and validates the complete ADR-0002
records. The MCP boundary sends one compact representation to ClimateGPT.
Repeated metadata is shared once, monthly values and completeness counts use
dense arrays, null-only ADR fields are represented by name, exceptional
per-month status/reason values use an exceptions map, and reconstruction rules
cover all ADR-0002 fields. Full validated records may be written to a local
JSONL audit path with `TEAM_AURORA_FULL_RESULT_AUDIT`; that full copy is not
included in the model-facing payload.

Same frozen sample used for the before measurement:

| Metric | Before | v1.1r1 | Reduction |
|---|---:|---:|---:|
| Calls | 44 | 44 | — |
| Median result bytes | 20,556.5 | 4,581.5 | 77.7% |
| Minimum result bytes | 19,757 | 4,072 | — |
| Maximum result bytes | 20,895 | 4,278 | — |

All 44 frozen calls returned successfully against
`nasa-power-daily-20261027-r20261030T061501236256Z`.
The compact model-facing payload contained neither the full `records` list nor
JSON null values.

Evidence:

- `v1.1r1-seasonal/result-bytes.csv`
- `v1.1r1-seasonal/summary.json`
- `v1.1r1-seasonal/representative-result.json`
- `v1.1r1-seasonal/regression/v1.1r1-seasonal-gate-summary.json`

Regression disposition: retain `01A-216-v1.1r2`. No attributable seasonal
information regression was found. Raw transient failures and confirmation
evidence are preserved rather than being reported as a perfect frozen panel.

Exact after-token measurement was completed with the pinned
Qwen3.6-35B-A3B tokenizer from 01A-220
(SHA256 5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42).
Across the 44 frozen seasonal calls, the exact median fell from 7,962 to
1,608.5 tokens, a 79.8% reduction. This is 1,158.5 tokens above the earlier
~450 projection.


## Period-comparison v1.2

`compare_nasa_power_periods_at_location` is the second 01A-216 tool changed.

Format: `01A-216-v1.2r1`.

The analytical function still constructs and validates the complete two
period-mean ADR-0002 records and the derived comparison record. At the MCP
boundary, repeated provenance and temporal metadata are shared once, the two
period means are represented as compact rows, annual means use dense
`[year, value]` rows, missing years are listed separately, and null-only
semantics are represented by reconstruction rules rather than JSON nulls.

The untouched full result may be written through
`TEAM_AURORA_FULL_RESULT_AUDIT`; only the compact representation is returned
to the model.

Representative same-result example:

| Metric | Full | v1.2 | Reduction |
|---|---:|---:|---:|
| Result bytes | 6,531 | 4,482 | 31.4% |
| Approximate tokens (`chars/4`) | ~1,633 | ~1,120 | 31.4% |

Authoritative frozen same-request measurement:

| Metric | Before | v1.2 | Reduction |
|---|---:|---:|---:|
| Calls | 10 | 10 | — |
| Median result bytes | 6,923 | 5,400 | 22.0% |
| Minimum result bytes | 6,855 | 4,790 | — |
| Maximum result bytes | 6,988 | 4,908 | — |

The 10 exact frozen calls from `before/sample-calls-all.json` were replayed
against the retained v1.2 MCP return path and paired to
`before/result-bytes.csv`. The frozen replay is the authoritative byte
measurement; the Fairfax example remains illustrative only.

The frozen 01A-223 before-token baseline remains the authoritative exact
before measurement: median 2,784 Qwen3.6-35B-A3B tokens across 10 calls.
Exact after-token measurement was completed with the pinned
Qwen3.6-35B-A3B tokenizer. Across the 10 frozen period-comparison calls, the
exact median fell from 2,784 to 1,853.5 tokens, a 33.4% reduction. This is
993.5 tokens above the earlier ~860 projection. The exact tokenizer counts,
not the representative `chars/4` values, are authoritative.

Tests explicitly verify that period means, difference, relative difference,
interannual spread, difference in spread units, annual means, thresholds,
limitations and source-details references are copied from the full result
without recalculation or rounding.

Evidence:

- `v1.2-period-comparison/size-measurement.txt`
- `v1.2-period-comparison/frozen-after-measurement.txt`
- `v1.2-period-comparison/frozen-after-measurement.json`
- `v1.2-period-comparison/regression/v1.2-period-gate-summary.json`

Regression disposition: retain `01A-216-v1.2r1`. No attributable
period-comparison information regression was found. Raw automatic
pass-to-variable results and matched pre-v1.2 controls are retained together.

Isolation note: the v1.2 regression panel was executed at commit `1a98a0b`,
which already contained the later GSA v1.3 work from `acf017c`. Therefore this
panel is not a perfectly isolated one-tool-at-a-time experiment. The retained
evidence should be interpreted together with the final-format rerun rather
than as an isolated causal test of only the period-comparison change.

## GSA location-comparison v1.3

`compare_global_solar_atlas_pv_power_potential_between_locations` is the third
01A-216 tool changed.

Format: `01A-216-v1.3r1`.

`compare_records()` continues to construct and validate both source point
records and the derived A-minus-B comparison record. The MCP boundary now
sends one compact representation instead of the three full ADR records.
Shared source/version/dataset/unit/time metadata is stated once; source values,
coordinates and record-specific fields are carried compactly; null semantics
are represented structurally; unavailable operands retain their reason without
numeric substitution.

The compact result preserves the exact unrounded source values, difference,
relative difference, project 5% comparison threshold, threshold result,
provisional state, provenance and limitations. Display rounding is described
separately and does not alter calculations or JSON values.

Representative same-result example:

| Metric | Full | v1.3 | Reduction |
|---|---:|---:|---:|
| Result bytes | 4,216 | 2,631 | 37.6% |
| Approximate compact tokens (`chars/4`) | — | ~658 | — |

Authoritative frozen same-request measurement:

| Metric | Before | v1.3 | Reduction |
|---|---:|---:|---:|
| Calls | 23 | 23 | — |
| Median result bytes | 4,497 | 2,793 | 37.9% |
| Minimum result bytes | 4,468 | 2,755 | — |
| Maximum result bytes | 4,535 | 2,820 | — |

The 23 exact frozen calls were replayed against the retained v1.3 MCP return
path and paired to the frozen result-byte evidence. The frozen replay is the
authoritative byte measurement; the Fairfax/Richmond example remains
illustrative only.

The frozen 01A-223 before-token baseline remains the authoritative exact
before-token measurement: median 1,570 Qwen3.6-35B-A3B tokens across
23 calls. Exact after-token measurement was completed with the pinned
Qwen3.6-35B-A3B tokenizer: the exact median fell from 1,570 to 866 tokens, a
44.8% reduction. This is 626 tokens above the earlier ~240 projection. The
exact tokenizer count, not the representative `chars/4` estimate, is
authoritative.

Validation at this checkpoint:

- 81 targeted GSA tests passed.
- 118 broader relevant GSA + NASA analysis tests passed.
- `git diff --check` passed.
- Python compilation passed.
- Available and unavailable/NoData cases contain no JSON null values in the
  compact model-facing payload.
- Full ADR-0002 results remain available through the opt-in local audit path.

Evidence:

- `v1.3-gsa-comparison/size-measurement.txt`
- `v1.3-gsa-comparison/frozen-after-measurement.txt`
- `v1.3-gsa-comparison/frozen-after-measurement.json`
- `v1.3-gsa-comparison/regression/v1.3-gsa-gate-summary.json`

Regression disposition: retain `01A-216-v1.3r1`. Confirmation reruns and
matched pre-v1.3 controls found no attributable GSA comparison information
or tool regression.

## Final retained result

All three planned large-result compactions are retained:

| Version | Model-facing result | Frozen calls | Before median bytes | After median bytes | Median reduction | Regression disposition |
|---|---|---:|---:|---:|---:|---|
| v1.1r2 | NASA POWER seasonal cycle | 44 | 20,556.5 | 4,581.5 | 77.7% | retain |
| v1.2r1 | NASA POWER period comparison | 10 | 6,923 | 5,400 | 22.0% | retain |
| v1.3r1 | GSA two-location comparison | 23 | 4,497 | 2,793 | 37.9% | retain |

The byte measurements use the exact frozen 01A-223 calls and measure the
actual model-facing UTF-8 tool-result text. Full ADR-0002 results remain
available only through the opt-in local audit path and are not duplicated in
the model-facing compact payload.

Regression gates preserve the original failing evidence, confirmation reruns
and matched pre-change controls. The retained disposition means no failure
was attributed to information removed by the compact representation; it does
not mean every stochastic evaluation repeat passed.

Final verifier follow-up reran all 45 affected bank questions from
`before/sample-calls-all.json` three times each, one case at a time: 135 runs,
107 answer passes, 131 original tool passes, zero endpoint errors, and 359
model requests. Five tool calls returned `invalid_parameter` responses:
B105 repeat 1 twice, B115 repeat 3 once, and B264 repeat 2 twice. These are
tool-level validation responses, not endpoint/transport failures. B275 passed
3/3 for both answer and tool grading in this full rerun, resolving the earlier
2/3 final-format concern.

The grader was then updated to `01A-216.1` to accept the purpose-built GSA
comparison tool as a valid source of point values for `gsa_minus_area`
questions such as B254.

The frozen 01A-223 MCP before sample and the post-compaction evidence are
compared using the same `01A-216.1` grader. Under that grader the frozen
01A-223 MCP tool-pass total is 100 rather than the historical 97; historical
97-pass figures are retained only as contemporaneous pre-grader-change
evidence.

Five existing evidence sets were regraded offline with no model requests and
with answer verdicts unchanged. Tool passes changed as follows: pre-v1.3
control 4→9, pre-v1.3 confirmation 3→6, v1.3 panel 39→46,
final-format panel 12→15, and frozen 01A-223 MCP 97→100. The committed
artifacts and source mapping are under `regraded-controls/`. Offline regrade of the same frozen 135 runs produced
107 answer passes and 134 tool passes. The remaining graded tool failure is
B130 repeat 2, which reached `max_tool_rounds_exceeded`; B130 repeats 1 and 3
passed.

A true pre-compaction control was run at `802b34e`, the parent of the first
compaction commit `d41fc23`, with a clean tracked worktree, three repeats and
serial one-request-at-a-time execution. B024 passed 3/3 answer and tool in
that control but finished 2/3 answer and 3/3 tool in the final compact rerun,
so B024 is recorded as an observed answer-level regression. B130 was 0/3
answer and tool in the pre-compaction control and 2/3 answer/tool in the final
compact rerun, so B130 improved relative to that control. Evidence is under
`precomp-control/`.

A reviewer-requested five-repeat matched B024 comparison was then run with
clean worktrees and the same serial settings. Pre-compaction B024 passed 5/5
for answer and tool grading at `802b34e`; the compact version at `88d3976`
passed 3/5 for answer and tool grading. This strengthens, rather than removes,
the observed regression. Under the card's literal no-regression rule, B024
requires an explicit team/reviewer disposition or a code change. Evidence is
under `b024-5x-control/`.


Historical v1.2/v1.3 frozen-measurement artifacts retain their original
"tokenizer unavailable / pending" fields as contemporaneous evidence; those
statements are superseded by `exact-frozen-token-measurement.json`.

### Final-rerun integrity notes

`final-format-all-affected/results.json` records commit `f51640d` and
`tracked_files_clean: false`; that run is therefore explicitly documented as
having a dirty tracked worktree. The runner metadata records only the boolean
clean/dirty state and does not preserve the filenames or diff that were dirty
at run start. Consequently this evidence cannot retrospectively identify those
files or honestly confirm that `src/` or the runner were untouched; this
provenance limitation is recorded here rather than inferred.

`full-results.jsonl` is an append-only full-result audit stream, not a
single-run request/tool-call ledger. A follow-up alignment check normalized
the period-comparison argument shape and matched all 252 successful calls to
the three compacted tools in `results.json` exactly and contiguously to audit
lines 47-298. The 307 total rows therefore consist of 46 rows already present
before this run, 252 rows written by this run, and 9 rows appended afterward.
The three rejected tool calls do not write audit rows.

The audit writer opens the file in append mode and each successful compact-tool
handler contains one audit-write call. The 55-row difference is therefore file
reuse across multiple invocations, not a second-write-per-call defect. Run-level
request and tool totals must be taken from `results.json`, not inferred from the
total JSONL line count.

A six-question comparison summary is recorded in
`final-format-all-affected/regression-transitions.csv`.

Exact after-Qwen token counts are now available for all 77 frozen calls
using the pinned Qwen3.6-35B-A3B tokenizer from 01A-220
(SHA256 5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42).
The exact medians are 1,608.5 seasonal tokens, 1,853.5 period-comparison
tokens and 866 GSA-comparison tokens, with zero replay errors.

### Brief target gap

The compaction materially reduces context size, but the brief's approximate
per-result token targets are not reached. Independent recomputation at
`88d3976` measured approximately:

| Result | Brief target | Recomputed compact tokens | Gap |
|---|---:|---:|---:|
| Seasonal | ~450 | 1,612 | +1,162 |
| Period comparison | ~860 | 1,855 | +995 |
| GSA comparison | ~240 | 867 | +627 |

These are approximately 3.6x, 2.2x and 3.6x the respective targets. Across
the frozen 01A-223 before-sample requests, however, compaction reduced
requests above 10,000 tokens from 41 to 5 and reduced p90 from 13,181 to
8,238 tokens. Median request size remains 5,678 tokens because approximately
4,792 tokens are the tool schemas tracked separately under 01A-178.
`chars/4` values remain illustrative only.

## Adapter/client representation verification

The Aurora Campaign runner selects `structured_content` as the canonical MCP
tool payload and serializes that object once into the model-facing
`role: "tool"` message. The MCP text copy is used only as a fallback when
structured content is absent; it is not appended as a second representation.

Regression coverage is in:

- `tests/unit/test_climategpt_mcp_nl.py`
- `client-verification/README.md`

The "Changes after the freeze" table in `docs/evaluation/01A-170/README.md`
records the retained v1.1r2, v1.2r1 and v1.3r1 compactions introduced for
Campaign 2 and planned for Campaign 1 after the 01A-224 re-freeze, plus the
later `01A-216.1` offline grader change.

## Remaining closeout work

1. Capture final CI evidence.
2. Complete pull-request review and merge.
3. Obtain verifier sign-off.
4. If the exact project tokenizer becomes available, add exact after-token
   measurements without changing the already completed byte/regression gates.

## B024 regression disposition

The reviewer-requested matched five-repeat comparison found a lower B024 pass
rate with the compact format:

- pre-compaction commit `802b34e`: answer 5/5, tool 5/5, overall 5/5
- compact commit `88d3976`: answer 3/5, tool 3/5, overall 3/5

Both compact failures ended without a final answer, and two of the five
pre-compaction passes stated that the seasonal data was unavailable. B024 is
assessed under the agreed regression rule below: it is recorded as an open
risk, not an attributable regression, subject to the 10-versus-10 condition.

## Agreed regression rule for criterion 5

Agreed by the verifiers, Pooja Jitendra Shah and John Matthew Kope, in the
Team Aurora Teams chat on 7 November 2026. Pooja added two conditions, both
included here: the 10-versus-10 B024 condition, and B245 reported as within
control noise rather than the same as control.

A question that passed before compaction counts as a regression only when:

1. its compact pass rate is lower than its matched pre-compaction control; and
2. at least one compact failure is attributable to the compact result itself.

An attributable failure means the final answer is wrong or omits a value, unit,
status, limitation, or source that was present in the full result but not
preserved adequately in the compact result.

A failure is not attributable to compaction when the compact tool result
contained the information needed to answer correctly but the model stopped
without a final answer, looped, selected an unknown tool, or exhausted the
tool-call/model-round budget.

If the same failure reason appears at the same or a higher rate in the matched
pre-compaction control, it is treated as model variability rather than a
compaction regression.

A control pass that only states that data is unavailable is recorded as a weak
pass and considered when interpreting the comparison.

### Applied to the affected questions

| Question | Compact | Control | Compact failure pattern | Disposition |
|---|---:|---:|---|---|
| B024 | 2/3; matched 5x = 3/5; 10x = 6/10 | 3/3; matched 5x = 5/5; 10x = 6/10 | Model stops/loops; compact result contained the needed information | Not a regression: 10x loops equal (4 vs 4); compaction part closed; B024 still loops ~4/10 in both versions (carried to 01A-224 and round limits) |
| B130 | 2/3 | 0/3 | No final answer after tool-call budget stop | Improved versus control |
| B010 | 1/3 | 2/3 and 0/3 | Missing decline/unavailable statement | Control fails the same way |
| B195 | 2/3 | 2/3 | Same failure pattern | Matches control |
| B245 | 2/3 | 5/6 | Same failure pattern | Within observed control noise |
| B188 | 2/3 | Frozen run failed | Same failure pattern | Not a previously passing question |

B010, B188, B195 and B245 involve limitation-statement failures of the type
this rule is intended to protect. They are excluded from attributable
regression only because the matched controls fail in the same way.

### B024 10-versus-10 condition

B024 was left as an open risk because compact seasonal responses sometimes end
with the model stopping or looping even though the compact result contains the
needed information.

Before Campaign 1, run B024 10 times at pre-compaction commit `802b34e` and
10 times on the compact head, one request at a time on clean worktrees.

If the compact side shows more model stops or tool loops than the matched
control, treat that as a regression and change the seasonal compact format
before Campaign 1. Otherwise record the difference as model variability under
this rule.

**Result (8 November 2026):** control `802b34e` 6 pass and 4 loops, compact
`049d478` 6 pass and 4 loops, zero endpoint errors on both sides. The compact
side does not show more stops or loops, so this is not a regression. The
compaction part of the risk is closed and the seasonal compact format is kept.
B024 still ends without an answer in about 4 of 10 runs in both versions; that is
carried to the 01A-224 re-freeze and the round limits. Ten runs each cannot rule
out a small difference (95% interval for the difference about -37 to +37 points;
see the detectable-difference section in the evidence README).
Evidence: [`b024-10v10/`](b024-10v10/README.md).
