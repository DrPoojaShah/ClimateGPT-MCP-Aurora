# 01A-95 — MCP CI integration and acceptance

Status: In Progress. Owner: Matt. Started September 26, 2026.
[YouTrack task](https://daencapstone.myjetbrains.com/youtrack/issue/01A-95).

## Work in progress

- Configure real MCP tests to run in the isolated VM CI environment.
- Prepare the server dependency and configuration handoff.
- Map the exit criteria to existing evidence and the remaining pass/fail tests.

The reference-MCP CI implementation already reached main through PR #28; PR #22
is superseded. This task extends its acceptance to Pranavi's actual GSA server and
data-access tests. The reference server has no GSA tools. Passing its suite is
foundation evidence, not completion of this task.

## Existing execution configuration

The GMU VM uses the trusted root-owned controller and immutable offline image
specified in [CI operations](../../../scripts/ci/README.md). GitHub Actions is
disabled. The scheduled controller posts `team-aurora/local-ci` on exact PR heads.
It verifies the head SHA, exports a source archive and starts a disposable job.
The PR cannot replace the installed job entrypoint or fetch packages from the
network. Tests run as an unprivileged user without host mounts or credentials.

| Suite | Environment / invocation | What it establishes |
|---|---|---|
| Application/unit tests | QA venv; `python -m pytest tests/unit -v` | Schema and response/comparator checks once their PRs are included |
| MCP tests | Separate venv; `python -m pytest tests/mcp -v` | Actual subprocess protocol tests present in that commit |
| Trusted CI regression | Reviewed main; `python3 -m unittest discover -s tests/ci -v`, with `CI_TEST_IMAGE` | Runner/container success, failure diagnostics, lock handling and isolation |

`tests/mcp` activates the MCP path and requires `requirements-mcp.txt`. That lock
is installed with `--require-hashes` from the reviewed `/opt/mcp-wheels` bundle.
The fixture/harness implementation is in PR #20; response assertions are in #21;
raw-output comparator preparation is in #27. They remain separate open PRs, so
main alone must not be described as containing these suites. Test exact archives
separately until reviewed integration occurs. Do not merge topic branches merely
to obtain a green check.

The MCP venv is separate from the application venv: adding a package only to
`requirements.txt` does not make it available to the server launched by the MCP
Python interpreter. Review the actual server imports, extend the MCP lock and
trusted offline bundle as needed, then rebuild/test through the CI runbook.
Do not copy a PR-supplied controller or Dockerfile over the running release.

## Handoff required from 01A-81 / 77 / 79

Record these concrete fields before enabling the actual data-access acceptance:

| Input | Required evidence |
|---|---|
| Server implementation | Reviewed commit, module/entrypoint, Python version, transport |
| Launch | Argument vector (no shell), cwd relative to checkout, interpreter from MCP venv |
| Configuration | Explicit non-secret test env names and small fixture paths; no production credentials |
| Dependencies | Hash-locked SDK/server/test packages and matching reviewed offline wheel bundle |
| Tool contract | Exact tool name, input schema, output schema/version and error semantics |
| Dataset | Small offline fixture, source/version/license, checksum and generation method |
| Expected results | Independent 01A-78 evidence; do not generate expectations with the function under test |
| Cases | Supported point/comparison/area operations actually implemented, NoData and invalid/unsupported requests |

Use stdio only if the delivered server supports it. The PR20 probe discovers tools
without calling them. Its child inherits the SDK's minimal environment and uses
the checkout as cwd; arbitrary shell environment is not implicitly passed through.
Agree and implement any required explicit configuration adapter before claiming
real-server compatibility. HTTP would require a separately reviewed client path.

Keep representative fixtures small and offline. Large staged rasters and partner
ClimateGPT are not CI dependencies. Preserve source unit, resolution, temporal
meaning and null/coverage semantics. D1/D2 policy decisions remain unresolved;
CI must not invent a minimum coverage or universal scientific uncertainty cutoff.

## Acceptance matrix

| Board exit criterion | Foundation available | Remaining completion evidence |
|---|---|---|
| Server/data-access tests execute in CI | Runner executes `tests/mcp` when present; PR20 tests reference protocol | Actual 81 server/tool plus data-backed cases executed on an exact PR SHA |
| No production ClimateGPT required | Offline isolated reference suite | Same proof for real GSA tests and local fixtures |
| Success produces passing result | Existing runner pass regression; exact PR20 status | Real-tool successful run with suite count and immutable image ID |
| Failure produces visible failing result and diagnostics | Intentional MCP assertion-failure regression | Controlled mutation of a real-tool expectation; nonzero result and useful case diagnostic |
| Dependencies/config documented | This handoff and CI runbook | Actual launch/config/lock/fixture details validated after delivery |
| Evidence committed and independently reviewed | This PR and linked historical VM evidence | Independent teammate reproduction/sign-off |

Do not turn missing implementation into a skipped “passing” acceptance test.
Keep missing inputs explicit in the matrix. An intentional failure belongs in a
controlled regression archive, not a broken test committed to the shared branch.

## VM validation procedure

1. Read timer/service state and deployed release/image metadata. Do not read or
   print the credential file. Reuse the installed immutable image; no deployment
   is needed merely to rerun tests.
2. Stop the CI timer, let an active service finish, and arrange restoration on
   success/failure. The scheduled cleanup otherwise removes identically labelled
   validation containers. Never stop the active service mid-job.
3. Stage reviewed CI regression source from main separately from PR archives.
   Run all trusted regression tests with the immutable image ID. These tests use
   fixture credentials, do not post GitHub statuses and include intentional failure.
4. Run exact source archives for PR20/21/27 through the trusted `run_job`, keeping
   each result and log separate. Record SHA, host, UTC time, image, count/skips and
   outcome. This covers their actual content, not an unbuilt merged combination.
5. Restore the timer and confirm it is active. Commit concise sanitized evidence;
   retain raw logs locally. Repeat real-tool acceptance when the handoff arrives.

Historical source: [September 25 VM validation](../../../scripts/ci/VM-EVIDENCE.md).
New execution evidence: [September 26 authenticated VM validation](vm-validation-2026-09-26.md).
All 20 CI regressions and exact archives for PR20/21/27/32 passed; see the record
for inherited Parquet skips and remaining real-tool acceptance.

## After the 01A-77 merge (2026-09-30)

The pipeline task 01A-77 is merged (producer commit `36956ff`, PR #48/#50). It
writes `data/processed/gsa_pvout_records.{json,csv,metadata.json,geojson,run.json}`
from the 360 MB raw PVOUT ZIP. This changes what the MCP data-access acceptance
must target and how CI can obtain it.

- **Target.** MCP data-access tests must read the 01A-77 pipeline records, not
  the 01A-64 pilot CSV (`data/processed/pilot_pvout_values.csv`) that the merged
  01A-81 server still loads. Until 01A-81 rewires its loader, the real-tool
  acceptance row in the matrix above stays open.
- **Offline constraint.** The CI container has no network and no host mounts, so
  the raw ZIP cannot be downloaded and the records cannot be regenerated inside
  a job. Regeneration (`python -m src.preprocessing.raster_pipeline`) is a local
  or VM step; the procedure and the validated hashes are documented in
  `docs/validation/01A-78/README.md` (PR #43).
- **Chosen approach.** Commit a small record snapshot as a test fixture:
  `tests/fixtures/mcp/gsa_pvout_records_snapshot.json` (added by the 01A-83
  update). Its SHA-256 must equal the `gsa_pvout_records.json` artifact hash in
  the 01A-78 validated `gsa_pvout_records.run.json`
  (`docs/validation/01A-78/delivery-2026-09-30/`). A test asserts that pin, so a
  regenerated or hand-edited fixture fails visibly instead of silently drifting
  from the validated 27 records (26 pilot points plus the Virginia bbox).
- **Dependencies.** (1) 01A-81: loader reads the pipeline records and accepts a
  fixture path or env name; (2) 01A-83: hash-pinned fixture and expectations
  derived from `docs/validation/01A-78/final-validation-2026-09-30.json`, not
  from the function under test.
- **Failure signal.** A drifted fixture, a loader still on the pilot CSV, or a
  value/NoData mismatch produces a nonzero `tests/mcp` or `tests/unit` exit with
  the failing case name in the job log; the controller posts a failing
  `team-aurora/local-ci` status on the exact head. No skipped "pass" is allowed.
- **Runner impact.** The fixture is JSON, so this path needs no new package.
  Separately, this PR brings the repository `scripts/ci/job.py`,
  `scripts/ci/dependencies.txt` and `requirements.txt` in line with the runner
  that has been deployed on aurora since 2026-09-29 (release `20260929T173302Z`):
  the isolated MCP unit-test environment, the PyArrow 21.0.0 pin and the
  single-install/PATH resource fix. See the CI runbook
  (`scripts/ci/README.md`) and `parquet-candidate-2026-09-29.md`.

## Exit-criteria evidence (as of 2026-09-30)

| # | YouTrack exit criterion | Status | Evidence |
|---|---|---|---|
| 1 | MCP server and data-access tests are executed through the CI workflow | Met | `tests/unit/test_gsa_pilot_data.py` (real 01A-81 server, imports the MCP SDK) runs in the isolated MCP unit venv on every PR; `tests/mcp` reference-protocol suite runs when present. Runner logic: `scripts/ci/job.py`; regression: `tests/ci/test_controller.py::test_mcp_unit_dependencies`. Real-record contract tests arrive with PR #42 (`tests/unit/test_gsa_response_contract.py`, `test_gsa_server_vs_pipeline.py`). |
| 2 | CI can run the MCP tests without the production ClimateGPT environment | Met | Jobs run in an offline container (`--network=none`, no host mounts) with hash-locked wheels; no ClimateGPT endpoint or credential is configured. [VM validation 2026-09-26](vm-validation-2026-09-26.md), [candidate 2026-09-29](parquet-candidate-2026-09-29.md). |
| 3 | Successful MCP tests produce a passing CI result | Met | Hosted `team-aurora/local-ci` SUCCESS on exact heads on 2026-09-30: PR #41 `c2e4c93`, PR #42 `13e48f6`, PR #43 `09515ef`, PR #44 `0b31782`; candidate full job 296 unit + 49 MCP passed, [result JSON](parquet-candidate-result-2026-09-29.json). |
| 4 | Test failures produce a visible failing CI result with diagnostic information | Fix awaiting review and deployment | Trusted regression suite includes an intentional MCP assertion failure and missing/invalid dependency-lock cases that return nonzero and log the failing case ([2026-09-26 record](vm-validation-2026-09-26.md), 20 passed / 0 skipped); the missing-PyArrow control fails all three Parquet tests instead of skipping ([candidate record](parquet-candidate-2026-09-29.md)). The controller posts a failing status on the exact head. |
| 5 | Required CI dependencies and configuration are documented | Met | `scripts/ci/README.md` (MCP unit-test dependencies; required Parquet coverage), `scripts/ci/dependencies.txt`, `requirements.txt`, `scripts/ci/mcp-requirements.txt` lock; this README (execution configuration, VM procedure, post-01A-77 fixture approach). |
| 6 | CI validation evidence is committed through a PR and independently reviewed | Pending review | Evidence committed on this PR (#44). Independent teammate review/approval of the PR has not been recorded yet. |

Open item outside these criteria: the real-tool acceptance row in the matrix
above (server reading the 01A-77 pipeline records) depends on 01A-81 and 01A-83.

## October 1 verifier follow-up

The `13e48f6` success above includes PR #42's real GSA stdio suite and dependency lock. PR #42 is now merged, with Pranavi's independent approval; its loader serves Task77 processed records unchanged. Earlier handoff/pending statements above describe historical stages.

### Failure visibility and deployment boundary

The proposed controller change extracts the failing pytest case and short assertion/error excerpt into the `team-aurora/local-ci` status description itself (140 characters including the runner prefix). Setup and infrastructure failures expose their specific error instead of only referring to private host logs. ANSI escapes and the controller credential are removed, output is bounded, and no logs or secrets are mounted into jobs. A long case name may exhaust the status limit; full sanitized controlled-run evidence is committed with this PR.

Regression tests cover failure reporting through the status API, redaction/length bounds, retrying the newer head after a fetch race, and existing pass/fail/isolation behavior. This change is staged separately for VM validation, **not installed as the production controller before review**. EC4 deployment acceptance and EC6 independent approval remain open. After review, use the atomic release procedure, retain the current release for rollback, and verify a controlled failing run with the installed controller.

The currently installed `job.py` is the September 29 release `20260929T173302Z`; this PR already carries those runner/image changes. Main will match that source only after the PR merges. The new controller diagnostics are an additional change, so neither source parity nor deployment of diagnostics is claimed prematurely.

### Why 28a7fa0 did not retry

The retained Aurora state and log were inspected on October 1. PR #41 head `28a7fa0d6180076d0fc34470f50bd8f40f2a3408` has one attempt; its log says `PR moved during fetch; SHA mismatch; retry next poll`. The controller schedules retries only for the **current** head of each open PR. The old SHA was superseded before its retry, so it was correctly not tested again. Later PR #41 heads passed. The former generic `infrastructure error; will retry` description omitted this distinction. The regression `test_moved_head_retries_new_head_and_exposes_fetch_reason` now demonstrates and checks the intended behavior.

### VM and log access when Matt is unavailable

Aurora has individual team accounts `wabdelma`, `sbatchu3`, `bdamarla`, `ppotnuru`, and `pshah33`, plus instructor `bschmid5` and Matt `jkope`. Account existence was verified; this does not establish that every account currently authenticates or has administrative log access. GMU VPN/campus connectivity and each person's own SSH credentials are required. CI logs live in `/var/lib/team-aurora-ci/logs`, under the service's private permissions; the `jkope` session has working administrative access. No alternate log-access operator has been verified. The team should name a backup administrator and have GMU grant the minimum required read access; meanwhile, status diagnostics and committed sanitized evidence are readable from GitHub without VM access. No account privileges were changed.

When merging this PR, supply an explicit squash title/body describing the final CI change. Exclude the inherited `Co-Authored-By: Claude` trailers from `0b31782` and `0a5a930`.

Controlled-run evidence: [October 1 diagnostic validation](diagnostic-validation-2026-10-01.md), with a real GSA wrong-value failure, its readable traceback and the proposed GitHub status payload.
