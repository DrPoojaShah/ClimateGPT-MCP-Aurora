# 01A-94 — Architecture validation

Updated September 29, 2026. Initial real GSA pilot passes the strict local probe after
A83 integration fixes; pre-fix semantic failures are retained below. Fresh Aurora pilot pass/fail/probe evidence is now reviewed below. Final pipeline,
independent teammate acceptance and partner evidence remain separate boundaries. Historical reference-only results follow
the current assessment and must not be read as current implementation gaps.

## Current implemented path

```text
Independent validation client ⇄ MCP stdio ⇄ src.mcp.server
                                               ↓
                                      gsa_pilot_data adapter
                                               ↓
                            committed pilot CSV + provenance manifest
```

The client launches and closes the server subprocess; no persistent HTTP endpoint,
LLM or ClimateGPT host participates. Testing sits outside the production request
path. The committed 01A-64 pilot is real data, but is not final 01A-77 output.

| Component / category | Verified implementation | Remaining gap and next action |
|---|---|---|
| Client/transport — technical | Python 3.12.14 / MCP SDK 2.2.0; protocol 2026-07-28; bounded stdio discovery and five tool calls | A95 executed exact9e9c137 on Aurora, reviewed below; partner transport remains untested |
| Server/tools — technical | PR34 57b4045 exposes list_gsa_pilot_places and get_gsa_pilot_pvout | No global coordinate, comparison or aggregation capability; obtain a supported contract from 81/82 rather than inventing calls |
| Failure behavior — technical | Startup failure, timeout child reaping, legacy reference and stale-evidence replacement regressions | A83 cd0a39f fix passes strict invalid_parameter and data_access_failure tests locally; original PR34 remains unfixed until integration delivery |
| Pilot adapter — data | Fairfax 4.010000228881836; Reykjavik unavailable/null/masked_in_bounds | Final77 candidates and 78 independent comparisons pending; continue raw-reference/handoff work without certifying the pipeline |
| Response — metadata | kWh/kWp/day, 30 arcseconds, long_term_climatology, long_term, null period bounds | This probe checks selected fields; 36 A83 real-client cases also pass locally, including all26 raw-reference points and isolated corrupt/missing-artifact errors; final 77 still absent |
| Release lineage — data | Committed pilot CSV and manifest pinned by hashes below | 79 final release awaits 77/78; do not replace provider product identity with an invented mapping |
| CI/host — integration | Fresh A95 VM execution:266 unit passed/3 PyArrow skips, 49 MCP passed; intentional mismatch fails; strict probe passes | A94 reviewed committed evidence, did not operate VM; final pipeline/peer acceptance remain separate |
| Host/LLM — integration | No host agent/LLM in this tested path | Partner supplies runtime, authentication/transport and test environment; local calls do not certify ClimateGPT |
| Review — acceptance | Reviewable committed records and reproducible commands | Independent review remains required for 94 EC6; neither a green unit suite nor Done elsewhere supplies approval |

## September 29 Aurora evidence and independent CI review

A95 executed the real pilot on Aurora at **14:07:08–14:10:14 UTC** using
source `9e9c1379af33105f3244544616044c9e670b4178`. A94 reviewed the sanitized
artifacts committed in [PR35 at ed51238](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/tree/ed5123867f8f49b8f6df77972c501947e488de12/docs/ci/01A-95).
This is an independent source/evidence review, not a second VM execution or
human teammate signoff. A94's earlier probe authorship is explicit; this is not
represented as non-author approval of A94's own architecture changes.

[Concise reviewed evidence](evidence/gsa-vm-reviewed-20260929.json) pins the
source artifact SHA256 hashes, runtime, command/cwd, results and five response
summaries. The full [VM record](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/blob/ed5123867f8f49b8f6df77972c501947e488de12/docs/ci/01A-95/vm-validation-2026-09-29.md)
retains execution provenance. No raw tracker snapshot or private log is included.

| Operation | Actual result and meaning |
|---|---|
| Installed runner, exact source | Fatal Flake8/Black pass; 266 unit passed,3 optional PyArrow skips; 49 MCP passed. Initial real GSA tests execute offline without ClimateGPT. |
| Isolated intentional-failure archive | Added one Fairfax stdio test expecting -999.0 after asserting tool success;266 unit pass/3 skips, 49 MCP pass/1 fail. Diagnostic contains actual 4.010000228881836. Controller returns failure; orchestration exit0 means the expected failure was verified, not that this archive passed. |
| Separate bounded probe | Python 3.12.14 / SDK 2.2.0, protocol 2026-07-28, cwd /work/src, 30-second deadline; five calls, empty findings, client_closed. Fairfax/NoData unchanged; unknown/daily/date invalid_parameter. |
| Trusted regressions | A95's earlier 13:46:16–13:49:23 run: 21 controller/container/credential tests passed, no skips, 187.158s. Covers credential/network/filesystem isolation,missing/bad-hash locks,failure propagation,timeouts/container cleanup and recovery. |
| Final operations observation | A95's14:11:39 check:timer active/enabled,service inactive,no containers,heartbeat zero infrastructure errors. No deployment or persistent MCP service created. |

Immutable image:
`sha256:c3ce6d610f99a5bd1423903c550e8724c34519572b6fdd3ca637f1aac4cbd947`;
installed release `20260928T223757Z`. The complete 173-file source inventory was
verified by A95 before execution. The pilot/manifest/lock hashes match the local
identities below. Later changes through ed51238 are documentation/evidence only,
verified by git diff; the tests are attributed to 9e9c137, not an untested later SHA.

### CI review scope and verdict

**No blocking code defect found in the reviewed CI delta.** A94 inspected deployed
fix `16d6deb8e89917a196b1aa912a6e38540c2c9a37` (reconciled as 2869e7f),
`eeac46025f3186d4f1ebb4bda83f228c1de20f69`, PR32 `db0566f`, and the combined
source at `14bb21428ad15a857bd993252408613aacb6efc9`; ed51238 adds only evidence/docs.
This verdict excludes any later MAT130 dependency/image changes.

- The host fetch verifies the exact SHA in a fresh bare repository, disables hooks,
  and exports an archive. It invokes the installed controller/job entrypoint, never
  a PR-supplied controller. Child environment excludes the token. The container is
  unprivileged,offline,read-only outside bounded tmpfs,without host mounts or socket.
- `src/mcp` activates a fresh unit venv; project wheels install offline, then the
  installed reviewed MCP hash lock and pip check. Lint stays in the QA environment.
  The separate tests/mcp venv uses the archive's hash lock and reviewed wheel bundle.
  Current project and installed-source locks match. Missing wheels/hash mismatches
  fail setup; no network fallback. Application dependencies are wheel-bundle-pinned,
  not falsely described as a fully hash-locked application environment.
- Nonzero tests propagate failure; setup/runtime timeouts propagate error. Commands
  have 180-second limits, outer job 600 seconds and 1 MiB output bound; controller
  process-group cleanup and container removal bound descendants. Per-command limits
  alone are not process-tree cleanup; the outer container boundary supplies that.
- A94's own local `python3 -m unittest discover -s tests/ci -v` at 14bb214:
  **9 passed, 12 container tests skipped**, 0.331s. No local Docker image was supplied.
  Only A95's committed Aurora record supports the 21/21 container-inclusive result.

Nonblocking documentation follow-up reported to A95: the CI README acceptance
matrix at ed51238 still lists real-tool execution/pass/failure as remaining even
though the linked September29 record demonstrates it. The earlier discovery-only
probe wording was already corrected in ed51238 and is no longer a finding.
No CI source/tests/dependency file was edited by A94.

### Review criteria and remaining acceptance

| Linear scope | Evidence assessment | Disposition |
|---|---|---|
| MAT122 local foundation | Real reference negotiation/discovery/failure/cleanup and architecture record delivered; later real pilot exceeds initial foundation scope | Evidence updated; retain InReview pending independent acceptance of owned deliverables |
| MAT123 connection harness | Current/legacy reference,unknown tool,startup/timeout/reaping and reporting tests executed locally and within VM suite | No missing server blocker for initial pilot; no human signoff invented |
| MAT124 architecture/VM handoff | Initial implementation mapped; runnable real-pilot evidence,failed/incomplete components,technical/data/metadata/integration limits and next actions documented | 94 EC1–5 supported for initial implementation; EC6 independent non-author review of final record remains |
| MAT126 review follow-ups | Formatting/CI execution and historical attribution fixes supported; real GSA CI now evidenced | Existing optional hardening remains distinct; original PR20 still open and final non-author acceptance not fabricated |

The final 77/78/79 pipeline,area semantics and partner runtime are documented gaps,
not prerequisites for honestly evaluating the initial architecture. A94 does not
change the official YouTrack state or certify those missing capabilities. The
intentional test failure above demonstrates CI behavior; the earlier genuine
pre-fix semantic failures remain preserved as separate evidence below.

## September 29 local probe evidence

The opt-in `--gsa-checks` path now invokes the actual `src.mcp.server` subprocess
through the official SDK. Default execution still checks the empty reference;
`--mode legacy` retains its initialization/ping behavior. Discovery alone never
claims data access. All calls share the existing 15-second deadline (configurable
up to 120 seconds) and SDK-managed process cleanup.

[Local PR34 evidence](evidence/gsa-local-pr34-20260929.json) was captured on macOS
against integration base `2869e7f`, containing PR34 `57b4045`, before fixes.
Fairfax returns 4.010000228881836 kWh/kWp/day; Reykjavik returns unavailable/null.
Units, 30-arcsecond resolution and long-term temporal semantics are checked.
Unknown place returns an MCP error; its generic content still does not identify
invalid parameters versus data access. Daily and dated requests incorrectly
return success. Consequently the retained report and CLI exit status are failed,
while retaining all five call arguments/results and successful client closure.
These are committed-pilot expectations, not independent raw-raster/pipeline 78
verification. No missing-manifest fault is injected by this probe; 83 covers
that isolated negative control.

For coordinator execution from a reviewed checkout on Aurora with its dedicated
Python 3.12 environment (replace `.venv/bin/python` with that environment's path):

```sh
.venv/bin/python -m scripts.mcp_validation.probe --timeout 30 --gsa-checks --output docs/mcp/evidence/gsa-vm-YYYYMMDD-HHMMSS.json -- .venv/bin/python -m src.mcp.server
.venv/bin/python -m pytest -q tests/mcp
```

Retain a new dated report after adapter changes; do not overwrite pre-fix evidence.
This executes client and server together on the VM. It does not create a remote
endpoint or establish ClimateGPT compatibility. Final 77/78/79 artefact handoff,
comparison/aggregation tool support, teammate reproduction and partner integration
remain open. The task cannot be marked fully complete based on this pilot.

The host/client/server separation follows the project's designated conceptual
reference, [Venkata, MCP Client Agent: Architecture & Implementation](https://dev.to/nagarakesh4/mcp-client-agent-architecture-implementation-integration-with-llms-57l6).
The implemented path contains an independent validation client, stdio server and
committed artifact reader; it contains no LLM/host agent, and validation is outside
the production request path. Runtime behavior above is verified by code and SDK
calls rather than inferred from that conceptual article.

### Strict pre-fix audit

`evidence/gsa-local-pr34-strict-20260929.json` retains a fresh run at
2026-09-29T13:37:38Z on base ab4778a with the probe changes in this follow-up.
CLI exit 1; all five results retained; client_closed recorded. Findings are the
missing invalid_parameter envelope for unknown place and the two silently
successful temporal requests. The older pre-fix JSON remains unchanged.
Thirteen local MCP tests passed, including legacy negotiation and POSIX timeout
child reaping, generic-error rejection, and CLI preservation of semantic reports.
One expected legacy ping deprecation warning. Probe tests deliberately assert
honest reporting of failing server semantics; they do not assert that PR34 is fixed.

Exact command: `.venv/bin/python -m scripts.mcp_validation.probe --gsa-checks --output docs/mcp/evidence/gsa-local-pr34-strict-20260929.json -- .venv/bin/python -m src.mcp.server`.
The report records command, cwd, Python, platform, SDK and timeout. Secrets are
not included. The deadline covers handshake/discovery/calls; SDK cleanup may add
2–4 seconds. A missing-manifest failure is isolated in A83 response tests, not
injected into the shared pilot files by this probe.

A95 evidence handoff: execute the commands above from the combined reviewed
checkout using the dedicated MCP interpreter. Retain UTC time, exact combined
SHA and producer SHAs, clean/dirty state, interpreter/cwd/argv, image identity,
CSV/manifest/lock SHA256, full sanitized JSON, exit code and relevant tests/log.
A passing strict probe must have no findings and client_closed; preserve a
failing diagnostic run separately. Do not overwrite either historical JSON.

### Successful local integration run

[Fixed local report](evidence/gsa-local-fixed-20260929.json), observed
2026-09-29T14:07:14.824068+00:00, is **passed**, CLI exit0, findings empty and
client_closed recorded. Tested clean source checkout
`e5c8742b3fe2fb43aa57ea711439305dc1ef7d91`: A94 `63c8870` plus A83
`7cedad1` and `cd0a39f827a27bb67e089fb7ed39be26ac759542`, cherry-picked
as `a0b628b` / `e5c8742`. Only the newly generated JSON was untracked.
The pilot CSV/manifest/lock identities below are unchanged.

Fairfax and real Reykjavik NoData retain their prior values/metadata. Unknown
place, daily and date now return is_error=true and the stable invalid_parameter
envelope. The safe text and structured result carry the same error. In the
combined MCP suite, all **49 tests passed**, one expected legacy ping warning,
16.94 seconds: original connection/reaping tests, strict probe regressions and
36 real GSA transport cases. The latter exercise all26 independent raw-reference
points, malformed/missing CSV/manifest, unsupported requests and recovery.
These are newly executed local results, not A83's reported unit-suite count or
VM results. No full unit-suite run is claimed by A94.

Command: `.venv/bin/python -m scripts.mcp_validation.probe --timeout 30 --gsa-checks --output docs/mcp/evidence/gsa-local-fixed-20260929.json -- .venv/bin/python -m src.mcp.server`.
Tests: `.venv/bin/python -m pytest -q tests/mcp`.
The independent source comparison is still against the initial committed pilot;
no final 77 output, area aggregation or partner host was introduced by this fix.

### Pinned input identities (SHA256)

| File | SHA256 |
|---|---|
| `data/processed/pilot_pvout_values.csv` | `c7c34e767b0134f7063fa9616b6e16ae28be20efa33332eb677f9fa85deffc7d` |
| `docs/provenance/gsa_manifest.json` | `78199be91777c8df3902be63252f877a547448b4a799bc77bf86266f18e8a1e6` |
| `requirements-mcp.txt` | `e21978fc1365ab34dc68996438e71bc2e5c28e18e75ecabac9e602db3b551ac6` |

## Historical reference-only assessment (September 26)

The following records earlier evidence and the dependencies as understood then;
the current table supersedes statements that the initial server is unavailable.

### Implemented path

```text
Independent Python client <-- MCP over stdio --> reference server subprocess
                                                tools: []
```

The reference is not ClimateGPT and not the production GSA server. The same probe
can run against the team server's executable once available. The official SDK
handles protocol messages; no custom MCP wire protocol is implemented.

### Evidence and limits

| Component | Evidence/status | Remaining issue and next step |
|---|---|---|
| Local connection and capability negotiation | `evidence/local-auto.json`: passed, protocol 2026-07-28 | Reproduce with another team member and against team server |
| Legacy initialization and ping | `evidence/local-legacy.json`: passed, protocol 2025-11-25 | Confirm partner client's SDK/protocol/transport; retain modern mode by default |
| Tool discovery | Empty tool list verified | Real tool pending from 01A-81; current Sprint 2 card requires one GSA-backed tool |
| Unknown tool | Real client test returns explicit error | No conclusions about GSA-specific unsupported requests yet |
| Failure handling | Crashed child and nonresponsive child tests; timeout reaps child | Service monitoring/restart policy needed for persistent deployment |
| Evidence reporting | CLI exits nonzero and overwrites stale success on failure | Use unique dated output paths for retained verification history |
| Data pipeline and storage | Not connected | Use validated output from 01A-77/78/79 before enabling GSA data tools |
| Units, spatial/temporal metadata, NoData | Not exercised by empty server | 01A-83 must test real values and metadata against 01A-78 evidence within Sprint 2 |
| ClimateGPT integration | Not tested | Partner supplies compatible connection expectations and test environment |
| Remote machine and HTTP access | Reference harness tested by VM CI; remote HTTP not tested | Probe actual team server when delivered |
| CI | VM historical run: six unit and six MCP tests at 6756f19; [VM validation](../../scripts/ci/VM-EVIDENCE.md) | Keep the reviewed wheel bundle synchronized with lock changes; production data tools remain untested |

### Proposed local-first decision

Use Python 3.12, pinned official MCP SDK 2.2.0, and stdio for the first local
validation. This requires no listening network port and lets the client manage
the reference server lifecycle. It does not decide the team's eventual transport,
authentication, hosting, or data schema. Those decisions need team/partner review.

### Later machine handoff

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

### YouTrack scope reconciliation — draft only

Current 01A-81 includes a real GSA-backed tool; 01A-83 includes six catalogue
questions, pipeline comparisons and data semantics; 01A-94 requires implemented
architecture evidence. Local connection evidence satisfies only foundation work.
Do not mark these full cards Done on the strength of this demonstration.

Current scope: retain real GSA access and data-semantic tests in Sprint 2.
Confirm the executable, transport and data contract with Pranavi. The earlier
next-sprint suggestion is superseded by current task criteria. No board edits made.

### September 25 update and handoff to Pranavi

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

### Architecture source and component mapping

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

### Contingency if dependencies slip (01A-94 EC5)

| Gap | Action available in Sprint 2 | What it cannot certify |
|---|---|---|
| 81 server unavailable | Exercise the delivered data-access function directly against 78 evidence, if available; retain synthetic/reference tests separately | MCP tool discovery/calls, real protocol error behavior |
| 77 processed outputs unavailable | Continue independent raw-reference and schema negative controls; record failed/missing handoff explicitly | Pipeline correctness or final artifact lineage |
| Configuration/transport mismatch | Retain bounded startup failure; obtain launch cwd/configuration or add a separately reviewed transport adapter | A successful GSA call or remote/partner compatibility |
| Partner runtime unavailable | Run local/VM client against actual team server once delivered | ClimateGPT integration |

These are evidence-preserving fallbacks, not substitutes for the missing exit
criteria. Record the implemented component, limitation, owner and next check;
keep 94 In Progress until the real implementation and independent review exist.
