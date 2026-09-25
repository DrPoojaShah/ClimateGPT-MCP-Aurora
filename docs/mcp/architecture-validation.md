# 01A-94 — Local architecture validation

Observed September 23, 2026 EDT. Status: local reference implementation validated;
independent teammate reproduction and actual team-server validation pending.

## Implemented path

```text
Independent Python client <-- MCP over stdio --> reference server subprocess
                                                tools: []
```

The reference is not ClimateGPT and not the production GSA server. The same probe
can run against the team server's executable once available. The official SDK
handles protocol messages; no custom MCP wire protocol is implemented.

## Evidence and limits

| Component | Evidence/status | Remaining issue and next step |
|---|---|---|
| Local connection and capability negotiation | `evidence/local-auto.json`: passed, protocol 2026-07-28 | Reproduce with another team member and against team server |
| Legacy initialization and ping | `evidence/local-legacy.json`: passed, protocol 2025-11-25 | Confirm partner client's SDK/protocol/transport; retain modern mode by default |
| Tool discovery | Empty tool list verified | Real tool pending from 01A-81; current Sprint 2 card requires one GSA-backed tool |
| Unknown tool | Real client test returns explicit error | No conclusions about GSA-specific unsupported requests yet |
| Failure handling | Crashed child and nonresponsive child tests; timeout reaps child | Service monitoring/restart policy needed for persistent deployment |
| Evidence reporting | CLI exits nonzero and overwrites stale success on failure | Use unique dated output paths for retained verification history |
| Data pipeline and storage | Not connected | Use validated output from 01A-77/78/79 before enabling GSA data tools |
| Units, spatial/temporal metadata, NoData | Not exercised by empty server | 01A-83 must test real values and metadata against 01A-78 evidence later |
| ClimateGPT integration | Not tested | Partner supplies compatible connection expectations and test environment |
| Remote machine and HTTP access | Reference harness tested by VM CI; remote HTTP not tested | Probe actual team server when delivered |
| CI | Offline runner executes six unit and six MCP tests; [validation](evidence/ci-validation.md) | Keep the reviewed wheel bundle synchronized with lock changes; production data tools remain untested |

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

Proposed team clarification: identify the server-foundation milestone for the
current sprint, retain data tools and data-semantic tests for next sprint, and
confirm the runtime/transport expected on the machine. No board edits made.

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
- Metadata: 76 remains proposed, 79 pending; pin the draft and record unresolved
  status, coverage and uncertainty rules rather than inventing agreement.
- Integration: real tool invocation/83 and partner client pending; follow
  connection validation with exact tool calls and semantic comparisons.

Foundation evidence is reviewable now. The full architecture task remains In
Progress until the actual implementation has been evaluated and independently
reviewed; failed/incomplete components remain explicit findings.
