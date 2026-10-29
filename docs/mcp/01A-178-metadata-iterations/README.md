# 01A-178: Iterate tool metadata and instructions to reduce model failures

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-178

Owner: Wafaa Abdelmalak. Verifier: _to be named_.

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
| P-B079 "5 kW system in Richmond per year?" (2 runs) | `final_answer`: no calculation shown | Description and limitation: yearly output = value x N x 365 kWh, show the calculation |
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

## Iteration loop (after Campaign 1)

Starts when Campaign 1 (01A-171) and its failure diagnosis (01A-177) are done.

1. Group the diagnosed failures by pattern.
2. Make one change, labelled v1.1, v1.2, ...
3. Rerun the regression set: every failed question plus the core 30, three
   repeats, with step recording (`--steps-out`, 01A-210).
4. Keep the change only if fail-to-pass > 0 and pass-to-fail = 0; otherwise
   revert.
5. Add a row to [`CHANGELOG.csv`](CHANGELOG.csv).

The final version is recorded here for Campaign 2 (01A-174).

## Open points

- Freeze date for 01A-170: v1 must merge before it.
- P-B016 and P-B056 in the core 30 still expect a decline from before the
  seasonal-cycle tool existed (01A-211); their expectations need updating
  before the regression run, or they will show as false fails.

## Exit criteria

- [ ] Metadata v1 (tool descriptions and limitation fields) merged before the version freeze (01A-170)
- [ ] Change log committed: version, what changed, failure pattern targeted, fail→pass, pass→fail, keep or revert — *v1 row added; counts after the regression run*
- [ ] Each change made one at a time and tested on the regression set (failed questions + core 30, 3 repeats)
- [ ] No previously passing question fails with the final version
- [ ] Final metadata version recorded for Campaign 2 (01A-174)
- [ ] Unit tests pass in CI; pull requests reviewed and merged
