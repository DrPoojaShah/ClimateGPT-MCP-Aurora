# 01A-83 — Catalogue and response-test preparation

> **Historical contract notice:** This document records the GSA-only contract at the time of its task. Task 01A-116 later replaced the `list_global_solar_atlas_available_pv_power_potential_geographies` tool with `list_available_solar_and_weather_data_sources_and_locations`. See `docs/mcp/01A-116-nasa-power-mcp-tool.md` for the current contract.

Updated September 30, 2026 (status at that date: in progress; the task was later completed and this document is kept as the historical record). Data-backed cases use real 01A-77 records (see the September 30 section); the server-to-pipeline comparison is recorded below.

## Verified inputs

Read the actual [01A-73 workbook](https://gmuedu.sharepoint.com/sites/Fall-2026-DAEN-690-001-GRP-TeamA2/Shared%20Documents/01A-73(usecases).xlsx), 34 questions, on September 25.
SHA256: `ed53601aa161277e401e5fbd581efa4559426db4527b4ad0a018729edb7cb77b`.
The fixture preserves source URL, hash and question text. Schema alignment targets
[PR #26](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/26)
merged baseline at main `2e67d5f`. D1/D2 decisions remain open.

| Case | Catalogue | Scope |
|---|---|---|
| Point | Q01 | Annual PVOUT value, query location and metadata |
| Comparison | Q04 | A-minus-B value, ordered IDs and both operand values |
| Partial aggregation | Q09 | Valid-only mean, counts and cell coverage |
| NoData | Q28 | Reykjavik unavailable/null semantics |
| Unsupported forecast | Q29 | No forecast fabricated from GSA |
| Current output | Q30 | No instantaneous generation claim |
| EV solar component | Q31 | Annual comparison component only; monthly seasonality and overall site feasibility remain untested |
| Insufficient aggregation | Q09 | Explicit insufficient_data/null; no invented threshold |
| Invalid coordinates | Supplemental | Not falsely assigned a catalogue ID |

Q23 now asks for NASA POWER historical-week data. It is not used as a blanket
unsupported question; GSA-only daily/history rejection remains a supplemental
future integration case. Q31's catalogue says partially supported; PR23's fitness
assessment calls the solar component supported. Preserve that scope distinction.

## Contract decisions and limits

Full synthetic records now pass the merged schema validator, including: source_id, source_version,
resolution_arcsec, temporal_interpretation, n_expected/n_valid/n_missing,
coverage, weighting, statistic and ordered comparison operands. The fixtures require every schema field and reject unknown fields, including
numeric substitutes hidden beside unavailable/null values. Comparison operand
values and locations are checked as separate evidence, outside the flat record.
Values 2, 4 and 3 and fixture-v1 are synthetic, not measured GSA values. The
30-arcsecond metadata is a test expectation, not evidence of a real tool call.
Reason strings match the merged vocabulary: forecast_not_available,
variable_not_in_source and below_agreed_threshold. They do not settle D1.

D1 status vocabulary and D2 sufficiency policy need team agreement. Do not
hard-code a coverage cutoff. Do not inherit PR26's universal 5% PVOUT uncertainty
rule: latest 01A-70 labels comparison thresholds unvalidated. Coverage here is
cell-count coverage, not percent of geographic area.

## Run and complete

Run `python -m pytest tests/unit -q`. Negative controls reject wrong metadata,
comparison direction, nonfinite/bool values, imputed NoData, inconsistent counts,
misleading coverage and numeric insufficient-data responses. Updated main brings
the shared Black configuration and VM CI setup into this branch.

Remaining: resolve open schema policies/reasons; replace synthetic expectations with independently
validated 01A-78 values; call Pranavi's actual 01A-81 tool; test full metadata,
monthly profiles and supported operations; record discrepancies and presentation
evidence; independent verification. Preparation does not close real-tool criteria.

## September 26 review corrections and Week 3 summary

The available-partial and insufficient-data Q09 fixtures deliberately share the
same 2/3 inputs. The former follows the merged baseline; the latter is a
hypothetical caller-agreed threshold outcome. It is not a second default policy
and no numerical coverage cutoff is adopted. All-missing (0/3/3) is always
unavailable/null. The count helper handles an empty selection with null coverage;
ADR-0002's area validator currently requires non-null coverage, so empty-area
serialization remains an explicit schema decision, not a claimed valid record.

Comparison order is fixed as fixture:A minus fixture:B. Swapping operands is a
different request and needs a correspondingly swapped independent case. Q31
asserts only which synthetic location has higher annual PVOUT; it cannot support
an EV-site feasibility recommendation.

Week 3 wording: “Seven catalogue questions have synthetic response assertions,
including NoData, unsupported forecast/current output, location, comparison and
aggregation checks. Full-record validation uses the merged schema. Actual GSA
tool calls and comparison with 01A-78 processed-output evidence remain pending.”

Validation on this iteration: 89 passed, 1 skipped (`tests/unit`); the skip is the
optional Parquet roundtrip because pyarrow is absent in this local environment.
This does not demonstrate real-tool behavior or replace the independent verifier.

## After 01A-77 merge (2026-09-30)

The pipeline task 01A-77 is merged (PR #48/#50, producer commit
`36956ff641b09435c66600121035c23eb990924f`). Its actual output was validated
under 01A-78 (PR #43, `docs/validation/01A-78/final-validation-2026-09-30.json`,
26/26 points and the Virginia bounding box matched independent raw reads). The
synthetic expectations in `tests/fixtures/mcp/gsa_response_cases.json` are
replaced by those records.

Fixture provenance: `tests/fixtures/mcp/gsa_pvout_records_snapshot.json` is a
byte copy of the producer's `gsa_pvout_records.json`, SHA256
`6c5c2593fdce552da69cca278063da73bce906f64a093a40ff156a673976f03b`, the same hash
recorded in the producer run manifest (`gsa_pvout_records.run.json`, generated
2026-09-30T18:38:32Z, source archive
`97a206a0ba78ce4d0b08cb640003d0bc5c6066ffc79c63a5dd335bc3ec4852eb`). The
snapshot is committed because `data/processed/` is git-ignored and CI has no raw
raster; it must be replaced whenever the producer or dataset_version changes.

Sprint 2 release scope: annual PVOUT only, 26 pilot points plus one Virginia
bounding-box mean, one NoData point (Reykjavik), no monthly layers, no Parquet,
no comparison records produced by any tool.

| Case | Now backed by | Note |
|---|---|---|
| Point (Q01) | `gsa:PVOUT:fairfax-va-gmu` | value 4.02 kWh/kWp/day, cell centre and full metadata from the record |
| NoData (Q28) | `gsa:PVOUT:reykjavik-iceland` | value null, unavailable, masked_in_bounds |
| Partial aggregation (Q09) | `gsa:PVOUT:virginia-bbox:mean` | 345,750 valid of 355,212 cells, 9,462 missing, coverage 0.9734, partial |
| Comparison (Q04) | Fairfax minus Richmond | difference computed in the fixture from two real records; no tool produces it |
| EV component (Q31) | Phoenix minus Seattle | same; annual component only |
| Unsupported forecast/current, invalid coordinates, insufficient aggregation | real metadata strings only | behavioural: the release cannot produce these outcomes, so no measured value exists |

Criteria now data-backed: values compared with 01A-78 evidence; units,
resolution and temporal metadata asserted; NoData null; aggregation with counts
and coverage. Still behavioural: unsupported temporal, invalid request. The
insufficient-data case remains a hypothetical caller-agreed threshold (D2 open).

Server data-source gap. The merged 01A-81 server (`src/mcp/gsa_pilot_data.py`)
still reads `data/processed/pilot_pvout_values.csv` (01A-64) and builds records
itself; it does not read the 01A-77 release. `tests/unit/test_gsa_server_vs_pipeline.py`
compares every served place with the snapshot: for all 26 places value, status,
reason, unit, source_unit, resolution, temporal fields, source/dataset version,
query and cell coordinates agree exactly (Reykjavik null on both sides). Four
label fields differ and are recorded as strict xfails, not skips: `record_id`
(server suffix `:annual`), `source_product` (server `.zip` filename vs pipeline
stem), `variable_name`, `period_description`. The server has no area-statistic
tool, so the Virginia aggregate cannot be served (strict xfail). Follow-up for
01A-81: read `gsa_pvout_records.json` directly and expose the area record; when
that lands the xfails must be removed, not left to pass silently.

Validation on this iteration: `pytest tests/unit` 183 passed, 5 xfailed
(the four label gaps and the missing area tool); Black clean. No real MCP tool
call is made by these tests; that remains the 01A-83 integration step against
Pranavi's server.

## Server rewired to the processed artifact (2026-09-30)

With Pranavi's agreement the 01A-81 server was changed under this task so the
data-access layer and the MCP tool can be tested against the 01A-77 release
rather than the 01A-64 pilot CSV. What changed (`src/mcp/`):

- `gsa_pilot_data.py` loads an ADR-0002 records JSON and returns records
  unchanged. Resolution order: `GSA_RECORDS_PATH`, `data/processed/gsa_pvout_records.json`,
  the hash-pinned snapshot `tests/fixtures/mcp/gsa_pvout_records_snapshot.json`,
  then the legacy CSV builder as a last resort. Names resolve through the pilot
  roster by coordinates. Malformed or missing sources raise `RecordsSourceError`
  (served as `data_access_failure`).
- `server.py` validates arguments against the advertised schema
  (`additionalProperties: false`) and returns `invalid_parameter` for unknown,
  missing or wrongly typed arguments and unknown tools. New tools
  `get_global_solar_atlas_annual_pv_power_potential_area_mean` and `list_global_solar_atlas_available_pv_power_potential_geographies` with `geography_type="area"` serve the Virginia bounding-box
  mean with its counts and coverage.

Exit-criteria status after this change:

| Criterion | Status | Evidence |
|---|---|---|
| Six or more catalogue questions (point, comparison, aggregation, NoData, limitation) | met | `tests/fixtures/mcp/gsa_response_cases.json` (nine cases) |
| Tests under `tests/unit` passing in CI, or failures recorded with cause | met, no expected failures remain | `tests/unit/test_gsa_pilot_data.py`, `tests/unit/test_gsa_server_vs_pipeline.py` |
| Values compared with 01A-78 evidence | met | snapshot hash `6c5c2593…76f03b` = run manifest artifact hash; every served record identical |
| Units, resolution, temporal metadata asserted | met | unit and transport tests |
| Results summarised for the Week 3 presentation | met | section above |
| NoData returns null, not zero | met | Reykjavik, unit + transport tests |
| Unsupported temporal request tested | met | three temporal variants over stdio |
| Valid location verifies value, unit, source/version, resolution, temporal | met | `test_valid_location_returns_value_and_required_metadata` |
| Comparison or aggregation with counts and coverage | met | `test_area_statistic_reports_counts_and_coverage` (355,212 / 345,750 / 9,462, coverage 0.9734, partial) |
| Invalid or unsupported request returns explicit error | met | nine argument variants, unknown tool, unknown area, over stdio |
| Unexpected behaviour identified with follow-up | met | the label gaps, missing area tool and silent extra argument found on 2026-09-30 are now fixed; no open defect |

Transport tests (`tests/mcp/test_gsa_server.py`, real subprocess, no mocks,
no skips): discovery with closed schemas; all 26 points identical to the
release; Fairfax metadata; Reykjavik NoData; area statistic and area listing;
unknown area; three temporal variants; nine unknown/invalid argument variants;
list-tool filter; three unknown-place variants; unknown tool; six broken-source
faults (missing, malformed, wrong shape, empty, non-object, invalid record)
reported as sanitized `data_access_failure`; valid call after errors in one
session. Probe evidence: `docs/mcp/evidence/gsa-probe-83-2026-09-30.json`.

Comparison records are still computed in the fixture from two real point
records; no tool produces a comparison record, and none is required by the
Sprint 2 criteria.
