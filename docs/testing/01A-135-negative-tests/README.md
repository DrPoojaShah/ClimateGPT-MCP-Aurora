# 01A-135: Negative and Error-Handling Tests

YouTrack: [01A-135](https://daencapstone.myjetbrains.com/youtrack/issue/01A-135)
Parent story: 01A-130 (testing and evaluation framework)

## Purpose

Exercise failure paths on purpose instead of waiting for them to occur in a
ClimateGPT run. Every case states the input, the expected `status` / `reason`,
and the recovery the caller (ClimateGPT, a test harness or an operator) should
take. Statuses and reasons are the ADR-0002 vocabulary in
`src/schema/output_record.py`.

## Safe simulation approach

No test touches the network, the live ClimateGPT instance, NASA POWER or the
committed data files.

| Surface | How the failure is injected |
|---|---|
| GSA MCP server | Real `python -m src.mcp.server` over stdio, real MCP client. Broken sources use `tests/fixtures/mcp/gsa_fault_server.py`, which points `GSA_RECORDS_PATH` at a disposable temp file. |
| NASA POWER retrieval | `urllib.request.urlopen` is monkeypatched to raise `HTTPError` (429/503/404), `URLError` or `TimeoutError`; `time.sleep` is stubbed. Whole-run failures pass a fake `fetch` (`FakePower` or a raising function) into `run_update` and write to `tmp_path`. |
| NASA local store | A copy in `tmp_path` is corrupted (duplicated row) before the run. |
| ClimateGPT | A scripted `transport` replaces `request_json` in `run_questions`; it replays allowlisted diagnostics (`timeout`, `http_error`, ...) or chosen tool calls. The MCP side stays real. |
| Record schema | Sample records from `scripts/make_schema_samples.build_records()` are copied and mutated in memory. |

`NASA POWER MCP` failure cases (01A-116) are not covered yet. That tool is not
on `main`; once it merges, the same timeout/429/provisional cases must be
repeated at the MCP boundary (see Open items).

## Case catalogue

Tests: **M** = `tests/mcp/test_negative_paths.py` (new),
**U** = `tests/unit/test_negative_error_paths.py` (new),
**S** = `tests/mcp/test_gsa_server.py`, **P** = `tests/unit/test_nasa_power_update.py`,
**C** = `tests/unit/test_climategpt_mcp_nl.py` (existing, reused).

### Places and geographies

| ID | Input | Expected | Recovery | Test |
|---|---|---|---|---|
| N-01 | Canonical name (`Richmond, VA`, `Reykjavik, Iceland`, `Calama, Chile (Atacama)`) | point record returned | none | M `test_n01_*`, S all-26 test |
| N-02 | Shortened (`Richmond`, `Reykjavik`, `Fairfax, VA`) | `error` / `invalid_parameter`, `isError=true` | message lists the canonical values; retry with one of them | M `test_n02_n05_*`, S `test_unknown_place_*` |
| N-03 | Case/whitespace variant (`fairfax, va (gmu)`, `" Fairfax, VA (GMU) "`) | `error` / `invalid_parameter` (the enum is exact; the case-insensitive data-layer match is not reachable through MCP) | retry with the canonical spelling | M |
| N-04 | Misspelled (`Reykjavick, Iceland`, `Richmnd, VA`) | `error` / `invalid_parameter` | same as N-02; no fuzzy matching, by design (01A-147) | M |
| N-05 | Real place outside the artifact (`Tokyo, Japan`, `Paris, France`), unknown (`Atlantis`, empty) | `error` / `invalid_parameter`, never `data_access_failure` | tell the user the place is not in the prepared pilot set | M, S |
| N-08 | Area not advertised (`Virginia`, lower-case area, `Iceland`, number) | `error` / `invalid_parameter` | use `list_..._geographies(area)` | M, S `test_unknown_area_*` |

### Invalid coordinates and parameters

| ID | Input | Expected | Recovery | Test |
|---|---|---|---|---|
| N-06 | Coordinates as `place` (`"38.8304,-77.3078"`), extra `latitude`/`lat`/`lon`, `month`, `forecast`, wrong types, missing `place` | `error` / `invalid_parameter`; unknown arguments are never silently dropped | resolve the coordinates to a canonical place name first | M `test_n06_*`, S `test_unknown_or_invalid_arguments_*` |
| N-07 | `geography_type` not `location`/`area` | `error` / `invalid_parameter` | use one of the two enum values | M, S `test_list_tool_does_not_ignore_filters` |
| N-17 | NASA places file with lat outside ±90, lon outside ±180, `nan`, text or empty | run `failed`, reason names the coordinates, **no request sent** | fix the places file | U `test_n17_*` (needed a fix, see below) |
| N-18 | Duplicate place names in the places file | `UpdateError` | de-duplicate the roster | U |
| — | Unknown tool name | `error` / `invalid_parameter` | re-list tools | S `test_unknown_tool_is_error` |

### Temporal requests and NoData

| ID | Input | Expected | Recovery | Test |
|---|---|---|---|---|
| N-09 | `date` set, or `temporal_resolution` = `daily`/`monthly`/`hourly`/`annual`/`forecast` | `unsupported` / `temporal_not_available`, `value=null`, `isError=false` | answer that GSA is long-term climatology only; dated data needs NASA POWER | M `test_n09_*`, S `test_temporal_*` |
| N-09b | Dated request for a NoData place | still `unsupported`; the temporal check runs before lookup | as N-09 | M |
| N-10 | `Reykjavik, Iceland` (masked cell) | `unavailable` / `masked_in_bounds`, `value=null`, `isError=false`, never 0 | say the source cell is masked, not that the place is absent | M `test_n10_*`, S `test_nodata_*` |

### Insufficient data and coverage

| ID | Input | Expected | Recovery | Test |
|---|---|---|---|---|
| N-11 | `Virginia bounding box` area mean (97.3% of cells valid) | `available` but `completeness=partial`, `coverage<1`, `n_missing>0`, counts consistent | report the coverage alongside the mean | M `test_n11_*`, S area test |
| N-12a | Area record with `n_valid=0` marked available | schema rejects it (R-G4) | emit `insufficient_data` or `unavailable` | schema tests, U |
| N-12b | `insufficient_data` with `too_few_periods` / `below_agreed_threshold` | valid only with `value=null` | — | U `test_n12_every_non_available_*` |

### Malformed, duplicate and update failures

| ID | Input | Expected | Recovery | Test |
|---|---|---|---|---|
| N-12 | Invalid record combinations: non-available with a value, wrong reason for the status, NaN/bool value, `available` with a reason, missing point coordinates, unknown kind/status/source, extra field, inconsistent `n_valid+n_missing`, wrong coverage, missing completeness, comparison with one operand, monthly climatology without month | `validate_record` reports the specific problem | fix the producer; the MCP source loader then refuses the file | U `test_n12_invalid_record_combinations_*` |
| — | Broken GSA records source: missing, invalid JSON, wrong shape, empty, non-object, invalid record | `error` / `data_access_failure`, sanitized message (no path, no traceback); later valid calls still work | operator restores the records file | S `test_broken_records_source_*`, `test_valid_call_after_errors_*` |
| — | Malformed NASA response, non-JSON body, wrong units/dates/geometry | nothing published | rerun later | P `test_invalid_responses_*`, `test_non_json_*` |
| — | Duplicate observations within one batch | `UpdateError` | — | P `test_duplicate_observations_*` |
| N-18b | Stored dataset already contains a duplicate key | run `failed`, pointer unchanged | rebuild the store from the last good version | U `test_n18_update_with_a_corrupt_store_*` |
| — | Write error during publish; partial retrieval | validated dataset untouched, no staging/lock left | rerun | P `test_error_while_writing_*`, `test_incomplete_retrieval_*` |
| — | Second concurrent update | refused (`update.lock`) | wait | P `test_a_running_update_*` |

### NASA POWER API failure, timeout, rate limit, provisional data

| ID | Input | Expected | Recovery | Test |
|---|---|---|---|---|
| N-13 | HTTP 429 twice then 200 | retried, succeeds | none | U `test_n13_*` |
| N-13b | HTTP 429 on every attempt | returns `(429, body)` after bounded attempts; run fails, nothing published | rerun later | U, P `test_http_failure_*` (500) |
| — | 503 on every attempt / 404 | 503 retried 3×; 404 not retried | — | P |
| N-14 | `TimeoutError` on every attempt | `UpdateError("request failed")` after 3 attempts; configured timeout passed each time; back-off 2 s, 4 s | rerun later | U `test_n14_*` |
| N-15 | Timeout during an update run | run `failed`, reason recorded, dataset digest unchanged, lock released | rerun later | U `test_n15_*` |
| N-16 | Response sources include `FLASHFLUX`/`GEOSIT` | rows `provisional=true` | label values as provisional | U `test_n16_*` |
| N-16b | Sources only `MERRA2` | rows `provisional=false` | — | U |
| — | `-999` fill value | `unavailable` / `source_fill_value`, never 0 | — | P `test_fill_values_*` |

### MCP invalid requests

Covered by N-02..N-09 and the unknown-tool case: every invalid request returns
the same envelope `{status: "error", value: null, reason, message}` with
`isError=true`, and the text content equals the structured content.

### ClimateGPT tool selection and endpoint failure

The runner is `scripts/integration/climategpt_mcp_nl.py` (01A-121).

| ID | Input | Expected | Recovery | Test |
|---|---|---|---|---|
| N-19 | Endpoint returns `timeout`, HTTP 429, HTTP 503, `invalid_json`, `connection_error` | question `failure=<outcome>`, verdict `fail`, no tool executed, API key never recorded | rerun serially later (single shared instance) | U `test_n19_*` |
| N-20 | Model selects a non-existent tool (e.g. a NASA tool before 01A-116), non-JSON arguments, non-object arguments, malformed `tool_calls` | `unknown_tool_selected` / `invalid_tool_arguments` / `malformed_tool_calls`; **nothing is sent to MCP** | count as a tool-selection defect | U `test_n20_*`, C `test_parse_calls_*` |
| N-21 | Model sends shortened place `Fairfax` | MCP `invalid_parameter` recorded (`mcp_errors_seen=1`), fails with `expected_tool_never_succeeded` unless the model retries | the model retries with the canonical value; if it does, the question passes | U `test_n21_*` |
| N-22 | Model keeps calling tools | stops at `MAX_ROUNDS` (4), `max_tool_rounds_exceeded` | — | U `test_n22_tool_call_loop_*` |
| N-22b | Out-of-scope question (forecast) where the model calls a GSA tool | `tool_called_for_out_of_scope_question` | — | U, C |

## Defect found and fixed

`read_places` in `src/preprocessing/nasa_power_update.py` accepted any
coordinates, so a latitude of 95 or `nan` would have been sent to NASA POWER
and only rejected by the API (or not at all). It now raises `UpdateError`
before any request for non-numeric, NaN or out-of-range coordinates (N-17).

## Verification

```bash
pip install -r requirements-mcp.txt pytest
python -m pytest -q tests/unit/test_negative_error_paths.py tests/mcp/test_negative_paths.py
# 80 passed
python -m pytest -q tests/unit/test_nasa_power_update.py tests/unit/test_climategpt_mcp_nl.py \
  tests/mcp tests/unit/test_gsa_pilot_data.py
# 180 passed (regression)
```

## Exit criteria

- [x] GSA NoData case included. (N-10)
- [x] Invalid coordinate/parameter case included. (N-06, N-07, N-17)
- [x] Unsupported temporal request included. (N-09)
- [x] Insufficient-data/coverage case included. (N-11, N-12a/b)
- [x] NASA API failure/timeout/rate-limit strategy included where feasible. (N-13..N-15; retrieval pipeline only, see Open items)
- [x] Malformed/duplicate/update-failure cases considered where applicable. (N-12, N-18, existing P tests)
- [x] MCP invalid-request behavior included. (N-02..N-09)
- [x] ClimateGPT incorrect-tool-selection/endpoint-failure behavior included where applicable. (N-19..N-22)
- [x] Safe simulation/mocking/injection approach documented.
- [x] Canonical and shortened place-name requests are tested. (N-01, N-02)
- [x] Misspelled, unknown and unsupported places are tested. (N-04, N-05)
- [x] GSA NoData and unsupported temporal requests are tested. (N-09, N-10)
- [x] Invalid MCP arguments and record-schema combinations are tested. (N-06, N-12)
- [x] NASA API timeout, failure and provisional-data behavior are covered using safe mocks or controlled tests. (N-13..N-16)
- [x] ClimateGPT tool-selection and endpoint failure cases are documented. (N-19..N-22)
- [x] Expected status, reason and recovery behavior are specified. (catalogue above)
- [ ] Independent review completed.

## Open items

- When 01A-116 (NASA POWER MCP) merges, add MCP-boundary cases for NASA
  timeout/429/provisional responses and invalid dates; today those are covered
  in the retrieval pipeline only.
- The case-insensitive match in `get_pilot_pvout_record` cannot be reached via
  MCP because the schema enum is exact (N-03). Behaviour is safe; the team may
  want to document or remove the unreachable normalisation.
