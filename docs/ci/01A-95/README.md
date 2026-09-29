# 01A-95 — MCP CI integration and acceptance

Status: review-ready for the demonstrated pilot CI scope; final task acceptance pending.
Owner: Matt. Started September 26, 2026.
Current criterion-by-criterion record: [September 29 acceptance closeout](acceptance-2026-09-29.md).
[YouTrack task](https://daencapstone.myjetbrains.com/youtrack/issue/01A-95).

## Integration scope

This review branch combines preparation from PR20/21/27/32/33/34 with strict
server request/error handling, real stdio response tests, a bounded real-tool
probe, complete candidate-handoff checks and explicit producer provenance for
release packaging. The six original PRs remain open; main is unchanged.

The reference-MCP runner already reached main through PR28. The current tests
exercise the real pilot CSV from 01A-64 through the actual server; that CSV is
not final77 output. No production ClimateGPT, global lookup, area aggregation,
comparison or persistent remote MCP service is certified. Independent review
and the final pipeline/release handoff remain required.

## Existing execution configuration

The GMU VM uses the trusted root-owned controller and immutable offline image
specified in [CI operations](../../../scripts/ci/README.md). GitHub Actions is
disabled. The scheduled controller posts `team-aurora/local-ci` on exact PR heads.
It verifies the head SHA, exports a source archive and starts a disposable job.
The PR cannot replace the installed job entrypoint or fetch packages from the
network. Tests run as an unprivileged user without host mounts or credentials.

| Suite | Environment / invocation | What it establishes |
|---|---|---|
| Application/unit tests | When `src/mcp` exists: isolated `/work/mcp-unit-venv`, project requirements plus installed reviewed MCP lock; otherwise application venv. `python -m pytest tests/unit -v` | Schema, adapter, response and comparator checks present in the archive |
| MCP tests | Separate venv; `python -m pytest tests/mcp -v` | Actual subprocess protocol tests present in that commit |
| Trusted CI regression | Reviewed main; `python3 -m unittest discover -s tests/ci -v`, with `CI_TEST_IMAGE` | Runner/container success, failure diagnostics, lock handling and isolation |

`tests/mcp` activates the MCP path and requires `requirements-mcp.txt`. That lock
is installed with `--require-hashes` from the reviewed `/opt/mcp-wheels` bundle.
The fixture/harness implementation is in PR #20; response assertions are in #21;
raw-output comparator preparation is in #27. They remain separate open PRs, so
main alone must not be described as containing these suites. Test exact archives
separately until reviewed integration occurs. Do not merge topic branches merely
to obtain a green check.

The installed September 28 runner also creates a separate MCP unit-test venv
when `src/mcp` exists. It installs application requirements offline, then the
trusted `/opt/ci/mcp-requirements.txt` lock and runs `pip check`. Lint still uses
the original QA environment. Integration commit `2869e7f` reconciles reviewed
deployed patch `16d6deb`; the installed `job.py` and MCP lock hashes were checked
against this checkout on September 29. Reconciliation does not require redeployment.

The `tests/mcp` venv is separate from the application and MCP unit-test venvs: adding a package only to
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

The current pilot server uses stdio: the MCP interpreter launches
`-m src.mcp.server` with the checkout as cwd. The integrated bounded probe
uses `--gsa-checks` to discover tools and exercise Fairfax, Reykjavik, unknown
place and unsupported daily/date arguments. Its child inherits the SDK's minimal
environment; arbitrary shell environment is not implicitly passed through.
Agree and implement any required explicit configuration adapter before claiming
real-server compatibility. HTTP would require a separately reviewed client path.

Keep representative fixtures small and offline. Large staged rasters and partner
ClimateGPT are not CI dependencies. Preserve source unit, resolution, temporal
meaning and null/coverage semantics. D1/D2 policy decisions remain unresolved;
CI must not invent a minimum coverage or universal scientific uncertainty cutoff.

## Acceptance matrix

| Board exit criterion | Demonstrated September 29 | Remaining completion boundary |
|---|---|---|
| Server/data-access tests execute in CI | Installed Aurora runner: 266 unit passed / 3 PyArrow skips, 49 MCP passed on exact `9e9c137` | Final77 pipeline/area output integration remains separate |
| No production ClimateGPT required | Actual pilot server and committed offline fixtures pass in network-disabled containers | Partner connectivity is not certified |
| Success produces passing result | Exact source archive returned success; immutable image and counts recorded | Independent teammate acceptance |
| Failure produces visible failing result and diagnostics | Separate false Fairfax expectation returned failure with real value and case diagnostic | No intentionally failing shared PR/status was posted |
| Dependencies/config documented | Actual stdio launch, lock, fixture hashes and isolated environments verified | MAT-130 candidate passes all mandatory serialization tests; production bundle remains unchanged and requires separately authorized rollout |
| Evidence committed and independently reviewed | PR35 includes pass/failure/probe JSON; A94 read-only CI review found no blocking scoped code defects | A94 independent scoped review is recorded; named task acceptance remains. Final pipeline/release validation is a separate future input boundary |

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

Current integration evidence: [September 29 validation](vm-validation-2026-09-29.md).
Infrastructure reconciliation and the separate PyArrow gap:
[September 29 closeout](infrastructure-closeout-2026-09-29.md).
