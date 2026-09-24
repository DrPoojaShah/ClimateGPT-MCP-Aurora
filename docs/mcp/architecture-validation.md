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
| Tool discovery | Empty tool list verified | Domain tools intentionally deferred; implement agreed GSA tools next sprint |
| Unknown tool | Real client test returns explicit error | No conclusions about GSA-specific unsupported requests yet |
| Failure handling | Crashed child and nonresponsive child tests; timeout reaps child | Service monitoring/restart policy needed for persistent deployment |
| Evidence reporting | CLI exits nonzero and overwrites stale success on failure | Use unique dated output paths for retained verification history |
| Data pipeline and storage | Not connected | Use validated output from 01A-77/78/79 before enabling GSA data tools |
| Units, spatial/temporal metadata, NoData | Not exercised by empty server | 01A-83 must test real values and metadata against 01A-78 evidence later |
| ClimateGPT integration | Not tested | Partner supplies compatible connection expectations and test environment |
| Remote machine and HTTP access | Not deployed/tested | Validate locally on VM first; decide whether remote HTTP is actually required |
| CI | Offline PC runner executes six unit and six MCP tests; [validation](evidence/ci-validation.md) | Keep the reviewed wheel bundle synchronized with lock changes; production data tools remain untested |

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
5. Next sprint, add real data tools backed by validated artefacts and extend tests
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
