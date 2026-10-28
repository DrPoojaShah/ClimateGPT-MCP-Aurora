# 01A-176 — Compact NASA POWER tool results

## Purpose

The NASA POWER daily MCP tool previously repeated the complete ADR-0002
metadata for every daily value. A 31-day, one-parameter result was about
36 KB in the pilot and contributed to large ClimateGPT contexts. This change
keeps the same information in a compact series representation.

## Implementation

The daily tool now returns:

- shared ADR-0002 metadata once per result;
- parameter-specific metadata once per parameter;
- compact value rows described by `value_fields`;
- one `derived_fields` mapping that reconstructs `record_id`,
  `period_start`, and `period_end` from the layer, place and date.

Every full source record is validated against ADR-0002 before compaction.
A regression test verifies that all 43 ADR-0002 fields remain represented.
The duplicate top-level parameter list was removed because each
`parameter_series` entry already identifies its requested parameter.

The model-facing tool description now directs whole-year seasonal questions
to `get_nasa_power_seasonal_cycle_at_location` and two-period questions to
`compare_nasa_power_periods_at_location`, rather than encouraging repeated
daily calls.

## Size validation

The published VM store was tested with one parameter and 31 inclusive daily
values.

| Check | Result |
|---|---:|
| Longest stored place slug | Calama, Chile (Atacama) |
| Longest-slug validation response | 4,064 bytes |
| Required maximum | Less than 4,096 bytes |
| Margin | 32 bytes |
| Values returned | 31 |
| Missing ADR-0002 fields | 0 |
| JSON round trip | Passed |

For comparison, the earlier pilot recorded 31-day NASA POWER tool results of
approximately 35,959 bytes. The compact result is about 88.7% smaller.

## Three-question dry run

The final controlled run used one repeat each of P-B016, P-B056 and
P-B082. It sent five sequential ClimateGPT requests, received five HTTP 200
responses, recorded no client errors and was not aborted.

| Question | Final-run behavior | Tool check | Answer check | Total tokens |
|---|---|---:|---:|---:|
| P-B016 | NASA POWER seasonal cycle | Pass | Fail | 18,782 |
| P-B056 | NASA POWER seasonal cycle | Pass | Fail | 18,730 |
| P-B082 | Declined without a tool call | Pass | Pass | 5,276 |

P-B082 requested every day of 2020. In the final run, ClimateGPT correctly
declined the oversized request without calling a tool. In the initial dry
run, it called the bounded daily tool, which returned a 124-byte controlled
`invalid_parameter` result stating that at most 31 inclusive daily values
may be requested. Neither run returned or repeated a year of daily records.

P-B016 and P-B056 correctly used the seasonal summary tool. Their answer
failures were caused by the older answer checks expecting a decline or
unavailable statement even though the newer seasonal tool supplied the
requested evidence. The tool checks passed, so these are recorded as grader
expectation mismatches rather than MCP execution failures.

## Token comparison

The final three-question run used 42,788 total tokens, or 14,262.7 per
run. This is reported alongside the two full-pilot means of 8,309.2 and
8,927.7 tokens per run, but it is not an equivalent aggregate comparison:
two of the three targeted questions intentionally exercised the existing
seasonal summary tool, whose result was about 19.5 KB.

The targeted cases nevertheless show the intended behavioral improvements:

- P-B056 previously reached 109,033 tokens in one run and encountered an
  HTTP 400 in another; the final run used one summary call and had no HTTP
  error.
- P-B016 previously reached 51,490 tokens in one replication; the final run
  used one summary call and had no HTTP error.
- Successful earlier P-B082 runs used about 20.3–20.8k tokens with roughly
  36 KB daily results. The final run used 5,276 tokens and correctly declined
  without a tool call; the initial dry run used 10,588 tokens and exercised
  the controlled 124-byte tool limit.

No claim is made that the three-case mean is below the full-pilot mean.

## Verification

- Focused compact-result and tool-description tests: 38 passed.
- Broader NASA POWER, analysis, MCP-description and GSA-server tests:
  115 passed.
- Full local suite: 962 passed and 21 skipped. One unrelated test could not
  run because the VM Python 3.14 environment does not contain `pyarrow`;
  the supported Python 3.12 CI environment performs that Parquet check.
- `git diff --check`: passed.

## Exit-criteria status

| Criterion | Status |
|---|---|
| 31-day, one-parameter result under 4 KB | Met — longest-slug case measured at 4,064 bytes |
| ADR-0002 fields preserved and validated | Met — 43/43 represented; full records validated before compaction |
| P-B016, P-B056 and P-B082 use summaries, compact format or controlled bound | Met |
| Mean tokens reported against pilot | Met, with the non-equivalent sample clearly qualified |
| Unit tests and CI | Local tests passed except the documented Python 3.14 `pyarrow` environment gap; CI pending |
| Independent review and merge before freeze | Pending |

## Evidence

- `three-question-dry-run-final-2026-10-27.json` — final controlled run
  against the completed implementation.
- `three-question-dry-run-initial-2026-10-27.json` — initial run that
  exercised the daily tool's controlled request-size boundary.
- Neither evidence file contains the Team A key or a raw secret.
- `tests/unit/test_nasa_power_mcp_data.py` — compact response, ADR coverage
  and under-4-KB regression tests.
- `tests/mcp/test_tool_descriptions.py` — model-facing description checks.
