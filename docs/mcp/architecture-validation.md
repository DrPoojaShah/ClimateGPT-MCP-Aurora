# 01A-94 — Local architecture validation

Updated October 1, 2026. The current probe runs against the merged GSA server and passes all six cases. Independent review of this revised architecture record remains pending. Dated sections below preserve earlier findings and are superseded where noted here.

## Implemented path and current evidence

Runtime: independent Python client ⇄ MCP over stdio ⇄ Pranavi's GSA server ⇄ unchanged processed GSA records. Offline preparation: raw GSA → Task77 pipeline → Task78 validation → processed JSON or its pinned test snapshot. The reference server is a separate connection fixture, not the production data tool.

| Component | Evidence/status | Remaining issue and next step |
|---|---|---|
| Connection, negotiation and discovery | Working: `evidence/gsa-probe-2026-10-01.json`, `tests/mcp/test_connection.py`; real server advertises four tools | Partner must confirm its client/protocol/transport |
| Valid, NoData, unknown place, unsupported temporal and unknown-argument cases | Working: six retained calls in the October 1 probe; strict `test_real_server_probe_retains_semantics_and_closes` | No known failure in these cases; extend scope with future supported data/tools |
| Text/structured identity | All six responses contain one JSON text block equal to structured content; synthetic mismatch controls reject missing/invalid/different text | This is a project acceptance rule, not a general MCP requirement |
| Pipeline → data-access lineage | PR #42 loader serves Task77 JSON records unchanged; merged Task78 evidence pins the fixture; `test_gsa_server_vs_pipeline.py` and real stdio tests verify this | CI uses the small offline snapshot; source regeneration requires the raw archive outside CI |
| Area counts and coverage | PR #42 real stdio area tests check the Virginia bbox record, counts and coverage | Probe's six point/error cases do not themselves test the area tool |
| Failure handling and cleanup | Crash, timeout, missing tool and child cleanup tests; explicit invalid_parameter and data_access_failure cases | Persistent service supervision remains future work owned by server/deployment maintainers |
| CI | Actual server tests pass on PR #42 `13e48f6` and reconciled head `f29a6ef`; VM runs offline containers | 01A-95 tracks teammate-visible failure diagnostics and reviewed runner alignment |
| ClimateGPT / remote HTTP | Untested | Partner and server owner must agree access, transport, authentication and integration test environment; retain local stdio as fallback |

## October 1 closeout of the September 30 findings

[PR #42](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/42) is merged. Pranavi Potnuru owns the server implementation and [approved commit 13e48f6](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/42#pullrequestreview-5373731296) after independent unit and real stdio verification. Her approval is also retained in the PR Reviews tab. The branch was reconciled with main's UTF-8 catalogue, then Aurora CI passed `f29a6ef` before merge. No server implementation changes were added by this architecture PR.

The earlier [01A-83 probe](evidence/gsa-probe-83-2026-09-30.json) recorded the rewired server. The fresh [October 1 probe](evidence/gsa-probe-2026-10-01.json) runs against merged main `544af1261eafc5ba6065aeb05c33ad75386f012b` plus this revised validation harness. It retains every request/response and checks text/structured identity, invalid-argument envelopes, metadata, NoData and cleanup. The real-server regression now requires `status=passed` and zero findings; it no longer tolerates the old unknown-argument defect.

This branch preserves PR #42's `gsa_fault_server.py` byte-for-byte from main. It adds no competing fault fixture. The private review note was removed; project rules and independently reproducible evidence are recorded here instead.

Limitations remain separate: **technical**—stdio, not persistent remote service; **data**—annual PVOUT, 26 pilot points and one bbox only; **metadata**—producer labels remain the source of truth and dictionary alignment belongs to 01A-79; **integration**—raw regeneration and partner ClimateGPT compatibility are outside offline CI. Owners and fallback steps are recorded in the table above.

## Proposed local-first decision

Use Python 3.12, pinned official MCP SDK 2.2.0, and stdio for the first local
validation. This requires no listening network port and lets the client manage
the reference server lifecycle. It does not decide the team's eventual transport,
authentication, hosting, or data schema. Those decisions need team/partner review.

## Later machine handoff

1. Copy/check out the reviewed branch on the team VM and create a fresh Python
   3.12 virtual environment using the hash-locked requirements.
2. Run the same probe and tests on that machine; retain new dated evidence.
3. Run the probe against Pranavi's real server; this is the handoff acceptance
   test, not just another run against the reference fixture.
4. If the partner client runs on a different machine, agree on Streamable HTTP,
   network reachability, authentication/TLS and service supervision before
   exposing a persistent endpoint. Stdio itself is a local process connection.
5. Complete the current Sprint 2 real-tool requirements with validated artefacts and extend tests
   to numerical accuracy, metadata, NoData, unsupported requests and coverage.

No VM capacity, remote connectivity, production uptime or partner compatibility
is asserted by the local tests. NASA POWER would require a separately scoped
source adapter and dated-data contract; it is not needed to establish MCP.

## YouTrack scope reconciliation — draft only

Current 01A-81 includes a real GSA-backed tool; 01A-83 includes six catalogue
questions, pipeline comparisons and data semantics; 01A-94 requires implemented
architecture evidence. Local connection evidence satisfies only foundation work.
Do not mark these full cards Done on the strength of this demonstration.

Current scope: retain real GSA access and data-semantic tests in Sprint 2.
Confirm the executable, transport and data contract with Pranavi. The earlier
next-sprint suggestion is superseded by current task criteria. No board edits made.

## September 25 update and handoff to Pranavi

The earlier local-first/next-sprint wording records the September 23 discussion;
it does not override current 01A-81/83/94 exit criteria. Initial real GSA access
is required for their completion. No production server is implemented by this PR.

[VM CI evidence](../../scripts/ci/VM-EVIDENCE.md) records actual Linux execution
of this branch at 6756f19, successful at 17:13:57 UTC September 25, plus the
20-test runner regression. PR28 is now merged. The reference harness works in
that isolated VM CI environment; this does not establish a persistent server,
remote HTTP, production data access, or ClimateGPT compatibility. No new live SSH
test is claimed by this documentation update.

Ownership: Matt maintains scripts/mcp_validation and tests/mcp; Pranavi maintains
src/mcp and the production tool. Provide the server commit, dependency installation
instructions, absolute launch command, working directory, required configuration,
processed dataset/version/checksum, tool name and argument/output contract.
Run the existing probe with `--output logs/team-server-<date>.json -- <command>`.
Use a fresh evidence path for every attempt. Custom-command discovery does not
call a tool and must not be reported as successful data access.

The probe uses stdio, launches a subprocess and passes the SDK's minimal default
environment. Relative data paths resolve from this checkout. If the production
server requires credentials or custom environment variables, agree an explicit
configuration mechanism first; do not assume the parent shell environment passes
through. If the server chooses HTTP, add a separate client path and tests before
claiming compatibility. Do not expose a network service as part of this handoff.

Integration gaps and next steps:
- Technical: actual team executable and transport pending; run bounded connection
  probe first and retain startup/discovery failures if it cannot connect.
- Data: 77 output and 78 independent comparisons pending; use reference fixtures
  only for harness tests, never as production evidence.
- Metadata: 76 baseline merged in main 2e67d5f, 79 pending; pin it and record unresolved
  status, coverage and uncertainty rules rather than inventing agreement.
- Integration: real tool invocation/83 and partner client pending; follow
  connection validation with exact tool calls and semantic comparisons.

Foundation evidence is reviewable now. The full architecture task remains In
Progress until the actual implementation has been evaluated and independently
reviewed; failed/incomplete components remain explicit findings.

## Architecture source and component mapping

This is a validation view of the proposed path in [01A-81 (server/tool)](https://daencapstone.myjetbrains.com/youtrack/issue/01A-81),
[01A-83 (response validation)](https://daencapstone.myjetbrains.com/youtrack/issue/01A-83)
and [01A-94 (architecture validation)](https://daencapstone.myjetbrains.com/youtrack/issue/01A-94),
read September 26. The local-first reference decision is recorded in
[ADR 0001](../adr/0001-local-mcp-validation.md); it is not a claim that the
team/partner approved this as the final deployed architecture. The generic
record contract is [ADR 0002](../adr/0002-generic-output-schema.md).

Offline path: versioned raw GSA → 77 preprocessing → validated processed artefacts
(78 checks against raw; 79 dictionary/lineage). Runtime path: client ⇄ MCP server
(81) ⇄ processed data. Validation clients (83/94) call the server from the side;
95 runs these checks in CI. The reference fixture currently implements only the
client/stdio/server boundary with an empty tool list. ClimateGPT remains an
external, untested consumer. Testing is not a production request intermediary.

## Contingency if dependencies slip (01A-94 EC5)

| Gap | Action available in Sprint 2 | What it cannot certify |
|---|---|---|
| 81 server unavailable | Exercise the delivered data-access function directly against 78 evidence, if available; retain synthetic/reference tests separately | MCP tool discovery/calls, real protocol error behavior |
| 77 processed outputs unavailable | Continue independent raw-reference and schema negative controls; record failed/missing handoff explicitly | Pipeline correctness or final artifact lineage |
| Configuration/transport mismatch | Retain bounded startup failure; obtain launch cwd/configuration or add a separately reviewed transport adapter | A successful GSA call or remote/partner compatibility |
| Partner runtime unavailable | Run local/VM client against actual team server once delivered | ClimateGPT integration |

These are evidence-preserving fallbacks, not substitutes for the missing exit
criteria. Record the implemented component, limitation, owner and next check;
keep 94 In Progress until the real implementation and independent review exist.
(Historical note: both later existed; 01A-94 was completed and the delivered server is described in [README.md](README.md).)

## Reassessment after the 01A-77 merge (2026-09-30)

The pipeline task 01A-77 is merged (PR #48/#50, producer commit `36956ff`), and
01A-78 has independently validated its output (PR #43,
`docs/validation/01A-78/final-validation-2026-09-30.json`). The "Data pipeline
and storage" row above is therefore out of date, and the data-access component
needs a corrected status.

### Data-access component: real status

| Component | Actual status (main, September 30) | Finding |
|---|---|---|
| Processed artefacts | `src/preprocessing/raster_pipeline.py` writes `data/processed/gsa_pvout_records.{json,csv,metadata.json,geojson,run.json}`: 27 ADR 0002 records (26 annual PVOUT point values including the Reykjavik NoData case, plus one Virginia bounding-box mean with `n_expected` 355212, `n_valid` 345750, `n_missing` 9462). No Parquet, no monthly layers. | Available and validated (01A-78). |
| Data-access tool (01A-81, PR #34) | `src/mcp/gsa_pilot_data.py` reads `data/processed/pilot_pvout_values.csv`, the 01A-64 pilot extract, and constructs ADR 0002 records itself from that CSV plus `docs/provenance/gsa_manifest.json`. It does not read the 01A-77 records. | **Implemented against the pilot CSV, not the pipeline output.** The "prepared GSA dataset" path from pipeline record to tool response is untested end to end. |
| Runtime path (81 ⇄ processed data) | Server responses are built from a different artefact than the one 78 validated, so 83's comparison with 78 evidence currently compares two independent transformations of the raw raster rather than the pipeline's records. | Incomplete. Listed as an integration gap, not a failure: values agree because both derive from the same raw cells, but the lineage the architecture claims is not the lineage that runs. |

### Fallback and next step

1. Rewire `src/mcp/gsa_pilot_data.py` to load `gsa_pvout_records.json` and pass
   each record through unchanged (schema validation only, no reconstruction).
   The point tool then serves the validated records; the area record enables the
   supported aggregation case in 01A-83 with its counts and coverage.
2. Until the loader is rewired, commit a hash-pinned snapshot of the five 01A-77
   files as the offline fixture (as 01A-78 did under `docs/validation/01A-78/`),
   and pin the snapshot to the `run.json` artefact checksums so CI and tests can
   detect a stale copy. This is a fixture for tests, not a release.
3. Keep the pilot CSV path only as a documented legacy mode, or remove it once the
   rewired loader passes 01A-83's tests.

### Limitations, separated

- Technical: the loader is the only missing piece; no Parquet reader is needed
  because the release has no Parquet file. The JSON envelope is small and reads
  in one call.
- Data: annual PVOUT only; 26 pilot points plus one bounding box; one NoData case
  (Reykjavik, `masked_in_bounds`); no monthly, GHI, TEMP or ELE records. Contract
  tests that cite those layers are future work, not Sprint 2 evidence.
- Metadata: the producer's `period_description`, `source_product` and
  `record_id` strings differ from the examples in the 01A-79 dictionary (see the
  PR #40 review); tool descriptions should quote the producer strings.
- Integration: CI has no raw GSA ZIP, so it cannot regenerate the records; it
  needs the committed snapshot. Sprint 3 work: rewired loader, snapshot fixture,
  83 tests against 78 evidence, Parquet if the team still wants it, ClimateGPT
  client compatibility.

No board edits, merges or server code changes are made by this section.

### GSA probe against the merged server (2026-09-30)

`python -m scripts.mcp_validation.probe --timeout 30 --gsa-checks --output
docs/mcp/evidence/gsa-probe-2026-09-30.json -- python -m src.mcp.server` was run
on main `b08ab7d` (server code from PR #34, unchanged) with SDK 2.2.0 and
Python 3.12. Six calls were retained in full:

| Case | Arguments | Result |
|---|---|---|
| fairfax | `place=Fairfax, VA (GMU)` | available, 4.010000228881836 kWh/kWp/day, metadata as expected |
| nodata | `place=Reykjavik, Iceland` | unavailable, `masked_in_bounds`, value null |
| unknown_place | `place=not-a-pilot-location` | `isError`, `invalid_parameter` envelope |
| unsupported_daily | `temporal_resolution=daily` | unsupported, `temporal_not_available` |
| unsupported_date | `date=2026-09-29` | unsupported, `temporal_not_available` |
| extra_parameter | `month=7` | **defect**: accepted silently, annual value returned |

Every call returned exactly one JSON text block identical to its structured
content. The `extra_parameter` finding is the only failure and is a server
behaviour, not a probe one: an unknown argument should produce an explicit
`invalid_parameter` error rather than a plausible annual number. It is
characterised in `tests/mcp/test_probe_gsa.py` so the suite stays green until the
01A-81 owner fixes it, the October 1 update replaces that tolerance with strict assertions. The
data-source gap above (pilot CSV rather than pipeline records) is unchanged by
this run. No server code was modified.
