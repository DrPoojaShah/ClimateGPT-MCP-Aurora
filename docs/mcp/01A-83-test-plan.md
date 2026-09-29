# 01A-83 — Catalogue and real-server response tests

Updated September 29, 2026. In Progress; synthetic catalogue assertions plus
real stdio pilot integration. Final pipeline and supported-operation verification
remain pending.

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

## September 29 — real stdio pilot integration

The new `tests/mcp/test_gsa_server.py` starts `python -m src.mcp.server` using
its own Python interpreter and the official MCP SDK client. Each session has a
20-second outer deadline and a 5-second request deadline. Client context exit
closes and reaps the stdio subprocess; the pre-existing connection suite separately
tests an unresponsive process and cleanup. No network service or API key is needed.

Run with the dedicated locked MCP environment:

```sh
python -m pytest tests/mcp/test_gsa_server.py -q
```

The integration cases cover:

- Both discovered tools and the exact 26-place set (no advertised aggregation or
  comparison support is inferred).
- All 26 annual point values, status/reason, query/cell coordinates, unit,
  resolution and temporal interpretation against
  `docs/validation/01A-78/reference.json`, the independent September 25 raw-raster
  probe. Values tolerate only `1e-6` absolute serialization error, coordinates
  `1e-9`; these are comparison tolerances, not scientific uncertainty estimates.
- Every ADR-0002 field is present, schema-valid, and checked, including nullable
  metadata. The reference's `global_solar_atlas`/`PVOUT_LTAy` names are explicitly
  mapped to ADR-0002's `gsa`/archive filename. Manifest version and product date
  remain pinned pilot expectations. Text and structured payloads must agree.
- Reykjavik remains unavailable/null. Comparator negative controls reject
  substituted zero, changed units/version/resolution/location/temporal metadata,
  and imputed NoData.
- Case-insensitive/trimmed names; invalid names, absent/null/non-string place,
  unknown tool, and unsupported date/daily/month/forecast/coordinate arguments.
  Place-list filters must not be silently ignored either.
- Missing and malformed manifest faults inside a disposable subprocess. The
  fixture redirects only the child's manifest path; committed files are untouched.

The desired error envelope is `isError: true` with matching JSON text and
structured content, `status: error`, `value: null`, and ADR-0002 reasons
`invalid_parameter` for bad requests versus `data_access_failure` for source
failures. Error text must not leak the repository path or a traceback. These are
strict assertions, not xfails or skips: the unchanged PR #34 implementation fails
unsupported-input and error-distinction checks. This suite therefore requires the
coordinated server contract fix in the integration branch.

This is real pilot evidence, not final 01A-77 pipeline validation. Final 01A-78
point and area comparisons, delivered 01A-79 provenance, monthly profiles,
comparison/aggregation tools, open D1/D2 policies and independent teammate
verification remain completion gates for 01A-83. The synthetic catalogue tests
still cover only their documented synthetic scope.

Validation against integration baseline `2869e7f` before the coordinated server
fix: **3 passed, 16 failed in 6.24s**. All 26 point responses/full metadata,
case normalization and corruption controls pass; the 16 failures are strict
unsupported-input/discovery/error-envelope requirements. No cases are skipped or
marked expected-failure. This is failure evidence, not a green integration claim.


## September 29 — corrected integration validation

A83 reviewed the preserved server patch and implemented strict advertised and
runtime input validation with distinct safe errors. The complete local command
`.venv/bin/python -m pytest tests/unit tests/mcp -q -rs` passed **270 tests**;
**3 optional PyArrow tests skipped** (schema roundtrip and two release tests).
Python 3.12.11, official MCP 2.2.0 from the hash lock. These are local results;
A95 owns the independent combined VM/CI run and publication.

The real GSA subprocess suite contains 36 passing cases: all 26 independent
point references, full metadata/text agreement, true NoData, invalid and temporal
requests, scalar place types, missing/malformed/wrong-shaped manifests, and 11
CSV faults. CSV faults are checked through lookup, listing and an unknown-place
lookup to ensure source corruption cannot masquerade as invalid input or NoData.
The full suite also passes timeout/process-reaping tests. A valid lookup after a
rejected request works in the same client session. Direct registered-tool tests
reject scalar argument containers before SDK coercion and preserve valid zero.

The original **3 passed / 16 failed** result above is retained as pre-fix evidence.
Original PR #34 remains unchanged; fixes require the reviewed integration branch.
Source failures use a compact transport-error envelope, not an invented complete
point record. Invalid requests use `invalid_parameter`; readable genuine source
NoData alone returns `unavailable/null/masked_in_bounds`.

Presentation wording: “The actual GSA stdio server now reproduces all 26
independent annual pilot references and preserves NoData. Strict request and
source-failure tests pass locally. Final pipeline release reconciliation,
supported comparison/aggregation, CI evidence and independent team acceptance
remain separate completion gates.”

## September 29 closeout — owner handoff and coordination draft

Live YouTrack/GitHub read September 29, approximately 13:32–14:04 UTC. This is a
local coordination draft for the team, not a sent message or reassignment.
MAT-137 now distinguishes corrections at integration commit
`cd0a39f827a27bb67e089fb7ed39be26ac759542` from unchanged original PR #34
`57b404591e4929aed6341dc7ce204bb82e0640f1`. MAT-140/MAT-143 are In Review.

| Dependency / current owner | Required next handoff | 83 acceptance boundary |
|---|---|---|
| [77](https://daencapstone.myjetbrains.com/youtrack/issue/01A-77), Santhoshini (`sbatchu3`), In Progress | Pipeline commit; regenerate command/config; actual candidate paths and checksums; source archive/raster/manifest identities; dataset version; 26 points and area output | Re-run transport comparisons against the accepted final artifact. The current committed legacy pilot CSV is not final 77 output. |
| [78](https://daencapstone.myjetbrains.com/youtrack/issue/01A-78), Matt (`jkope`), In Progress; A78 owns current validation work | Run independent point and area comparator on 77 candidate, explain discrepancies, retain provenance and verifier evidence | Current 26-point raw-reference agreement is established; final processed-output and area acceptance remain pending. |
| [79](https://daencapstone.myjetbrains.com/youtrack/issue/01A-79), Bhuvan (`bdamarla`), To Verify; A78 owns current review follow-up | Package validated output, accepted dictionary, release inventory/manifest and consumer-copy checksum verification | Do not certify final source/dataset provenance from preparation or packaging commit alone. |
| [81](https://daencapstone.myjetbrains.com/youtrack/issue/01A-81), Pranavi (`ppotnuru`), In Progress | Independently review/reproduce integration correction; agree real comparison/aggregation/monthly signatures and output semantics before expanding tools | Current two tools expose annual point lookup/listing only. Synthetic comparison/aggregation tests do not satisfy the supported-operation criterion. |
| [82](https://daencapstone.myjetbrains.com/youtrack/issue/01A-82), Wafaa (`wabdelma`), Open | Tool description aligned with exact schemas, dictionary, annual climatology and safe error envelope; US3 limitations review | Describe `invalid_parameter` for unsupported extra inputs, `data_access_failure` for broken sources, and unavailable/null only for genuine NoData. Do not advertise unimplemented operations. |
| [94](https://daencapstone.myjetbrains.com/youtrack/issue/01A-94), Matt; A94 | Probe the exact READY correction and record implemented/missing components | Stdio evidence does not establish a persistent endpoint or ClimateGPT integration. |
| [95](https://daencapstone.myjetbrains.com/youtrack/issue/01A-95), Matt; A95 exclusively | Combined VM success/failure evidence, exact SHA and environment, reviewed integration publication | Local passing results remain local until independently reproduced in CI. |

For area work, agree the geographic selection and weighting first. The current
independent reference is an **unweighted Virginia bounding box**, not a state
polygon: mean 3.927481541279844 kWh/kWp/day, 346,101 valid / 355,563 selected,
9,462 missing, count coverage 0.973388682174467. A polygon or weighted result
needs a matching independent reference. D1/D2 decisions and any sufficiency or
uncertainty policy remain team decisions; no arbitrary threshold is introduced.

### Proposed ownership clarification for 93 / 98 / 99 / 82

- [93](https://daencapstone.myjetbrains.com/youtrack/issue/01A-93), Bhuvan, Open,
  and [98](https://daencapstone.myjetbrains.com/youtrack/issue/01A-98), Santhoshini,
  Open, substantially overlap: detecting changed GSA releases, checksums,
  no-change behavior, controlled validation/preprocessing/versioned publication,
  and preserving the last validated release. Proposed split for their approval:
  98 owns retrieval/change detection and the validation/preprocessing trigger;
  93 owns version identity, provenance/retention and downstream publication
  contract. Share one manifest/interface and one end-to-end no-change/failure
  evidence set instead of implementing two update engines. This split is a draft,
  not an agreed reassignment.
- [99](https://daencapstone.myjetbrains.com/youtrack/issue/01A-99), Pooja
  (`pshah33`), In Progress, owns NASA POWER Daily API date-watermark/incremental
  updates, duplicate prevention, retrieval metadata and failed-update rollback.
  Reuse agreed provenance/status conventions, while preserving dated observations
  as distinct from GSA climatology. NASA POWER implementation is not required to
  validate the present annual GSA pilot server.
- 82 documents the exposed tool semantics after agreement with 81 and 79; it
  should not promise 93/98/99 update capabilities or an aggregation tool before
  their implementations and acceptance evidence exist.

01A-83 remains incomplete pending the actual final release, supported real
comparison/aggregation coverage, monthly scope decisions, independent teammate
reproduction and final CI/presentation evidence. No YouTrack criteria were
changed, and no Teams/email message, upload or teammate implementation was made.


## September 29 — reconciliation with merged PR34

PR35 now preserves main's agreed temporal contract from be122f6: valid dated or
non-long-term requests return isError=false, unsupported/temporal_not_available
and null value. Invalid arguments and data-access failures remain isError=true
with their distinct reasons. The real-client tests and architecture probe now
assert this distinction, including text/structured identity, recovery and invalid
temporal argument types. Earlier execution records above retain their original
contract and tested SHAs; they do not describe this later reconciliation.

Local full suite: 340 passed, 12 container-only skips, 7 subtests passed. No final
pipeline, aggregation or task-completion claim is introduced by this merge.
