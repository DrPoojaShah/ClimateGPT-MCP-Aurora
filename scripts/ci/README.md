# CI operations

## MCP unit-test dependencies — September 28, 2026

CI runs on aurora (`jkope@10.192.127.86`). PR #34 imports the MCP SDK
from `tests/unit`, outside the existing `tests/mcp` environment. When `src/mcp`
is present, the runner creates a separate unit-test environment, installs
the PR's regular requirements from the reviewed offline wheels, then installs
the image's hash-locked MCP 2.2.0 bundle and checks dependency consistency.
All `tests/unit` tests run there; Black/Flake8 keep their original QA environment.
The existing `tests/mcp` lock requirement and isolated environment are unchanged.
No host Python packages or PR application files are changed.

The active host is now the school VM **aurora** (September 25, 2026). The PC timer is disabled; its installation is retained for rollback. See [VM migration](VM-MIGRATION.md) and [deployment evidence](VM-EVIDENCE.md). GitHub status context remains `team-aurora/local-ci`. Polling runs independently of the Mac and its VPN connection; VPN/campus access is needed for SSH administration.

New hosts must explicitly provision root-owned mode-0600 `/etc/team-aurora-ci/env` before installation. The installer no longer reads a PC user's home directory.

For the historical PC deployment notes below, substitute the school SSH target `jkope@10.192.127.86` for `pc` when administering the active runner. Use the school's VPN/campus network. Do not re-enable the PC scheduler while the VM runner is active.

## MCP connection checks - September 23, 2026

PR #20 adds `tests/mcp` with a separately hash-locked MCP 2.2.0 environment.
When that directory is present, the trusted job requires `requirements-mcp.txt`,
installs it from `/opt/mcp-wheels` with `--require-hashes`, and runs
`python -m pytest tests/mcp -v` in a separate venv. The regular QA environment
and `tests/unit` run remain unchanged. The optional `scripts/mcp_validation`
harness is included in fatal-error lint and Black checks.

`scripts/ci/mcp-requirements.txt` is the reviewed copy used to build the offline
wheel bundle. A PR cannot fetch dependencies or change the trusted job code.
When its lock changes, review the new lock, update the bundle, and repeat the
container regressions before deployment. Missing locks, unavailable wheels and
incorrect hashes are setup errors; a failing MCP test produces a failed check.

The integration regressions launch a real MCP stdio server and client, prove
that a failing MCP assertion fails the job, and reject missing/bad-hash locks.
Existing dependency, timeout, traversal and isolation tests remain enabled.
All 17 controller/container tests passed before atomic installation of release
`20260924T024425Z`. PR #20 then passed six unit and six MCP tests under the
deployed runner. One expected legacy-ping deprecation warning remains.

The source update carries forward the already-deployed Flask and DuckDB bundle
maintenance from September 21-23. It was prepared in a separate worktree; the
existing CI worktree's uncommitted changes were preserved.

## DuckDB dependency — September 23, 2026

PR #13 added `duckdb>=1.0`. The offline image now bundles DuckDB 1.4.3.
The added regression installs the PR dependency list without network access and
checks a Parquet roundtrip plus count/average behavior with a null value.
The old image reproduces the dependency setup error. Controller and job
isolation code are unchanged. All 14 controller/container regression tests passed
before atomic deployment of release `20260924T013816Z`.

## Dependency maintenance — September 21, 2026

PR #19 added Flask, Flask-CORS and python-dotenv to requirements.txt, which the
offline image could not install. The reviewed bundle now pins Flask 3.1.3,
Flask-CORS 6.0.5 and python-dotenv 1.2.3 alongside the existing geospatial packages.
The new offline regression exercises a Flask endpoint, CORS response headers and
dotenv parsing using the PR's six-package requirements list. It fails at dependency
setup with the old image and passes with the replacement. All 13 controller and
container regression tests pass. Controller code and job isolation are unchanged.

## Previous deployment — September 18, 2026

The isolated runner is deployed on the project's Windows PC under Ubuntu/WSL and runs independently of the Mac. The Mac LaunchAgent is retired. Twelve controller/container regression tests pass, including an offline Rasterio GeoTIFF roundtrip using the reviewed wheel bundle.

PR #13 exposed a missing native runtime library: Rasterio installed successfully, but pytest collection failed with `ImportError: libexpat.so.1`. The image now installs Debian's `libexpat1`; installing Python wheels alone does not satisfy every native library dependency. The regression fails against the previous image and passes against the corrected image. The controller and job isolation settings are unchanged.

The PC polls open PRs five minutes after each completed run and posts the `team-aurora/local-ci` status. It tests PR head commits before they merge. Committing or merging this source code does not automatically deploy it: updating the installed controller is a separate reviewed deployment using the procedure below. GitHub Actions remains disabled for the organization.

The trusted controller lives in root-owned `/opt/team-aurora-ci`, an atomic symlink to a versioned release. `aurora-ci` has no login shell or sudo. Systemd grants this controller Docker access; that is host-privileged access, so only reviewed controller code may be deployed. PR contents never run in the controller. Containers share the host kernel; this is not a VM boundary.

Every PR gets a fresh bare Git fetch and exact SHA verification, then a source archive without `.git`. Jobs run as UID 65532 in disposable containers, with all capabilities dropped, no privilege escalation, no host mounts/socket/credentials, read-only root, no network, and CPU/memory/process/time/output limits. Requirements are installed only after exporting that PR's commit into its clean job environment. Do not pass secrets into these jobs.

GitHub status context remains `team-aurora/local-ci`. The school credential is explicit and verified as Matt2434; no ambient gh identity is used. Tokens are supplied only to API calls and a Git askpass helper; no credential URL is saved. The service token lives in root-only `/etc/team-aurora-ci/env`. Do not print/source that file in an interactive shell.

## Validation and deployment

Pause `team-aurora-ci.timer` and wait for the active service to finish before
container validation. Its scheduled cleanup uses the same container label and
can otherwise remove a validation job. Restore the timer after validation or
deployment, including on failure. Do not stop an active controller mid-job.

From the Mac, stage only the reviewed `scripts/ci_status.py`, `scripts/ci/`, and `tests/ci/` under the corresponding paths in `/tmp/aurora-ci-validation` on the PC. Never copy `.env` or an entire project tree. Build the trusted image:

```sh
docker build -t team-aurora-ci:isolated-v2 /tmp/aurora-ci-validation/scripts/ci
cd /tmp/aurora-ci-validation
CI_TEST_IMAGE=$(docker image inspect team-aurora-ci:isolated-v2 --format '{{.Id}}') python3 -m unittest discover -s tests/ci -v
sudo bash scripts/ci/install.sh
sudo systemctl start team-aurora-ci.service
sudo systemctl enable --now team-aurora-ci.timer
```

Install stops the timer and refuses to replace an active controller. It atomically selects a root-owned release and immutable local image ID. Check service results before enabling scheduling. Do not edit the running release or scp directly over it. Keep the retired Mac runner unloaded.

## Dependencies

`tools.txt` pins direct QA tools. The deployed image ID freezes their transitive dependencies and Python runtime for every job; rebuilding is a deliberate update and requires validation. The offline wheel bundle includes QA tools plus reviewed, pinned requests/rasterio/numpy packages from PR #7 (dependencies.txt); the other observed PRs have empty requirements files. A PR adding packages outside that bundle produces a setup error. Review a pinned dependency list, add those wheels to the image, rebuild and validate it; never build a PR-provided Dockerfile or resolve/install its requirements on the host. Raw geospatial datasets do not belong in PR CI; use small fixtures.

## Health, retries, logs and rollback

```sh
ssh -o ConnectTimeout=6 pc 'systemctl list-timers team-aurora-ci.timer; sudo journalctl -u team-aurora-ci -n 30 --no-pager'
ssh -o ConnectTimeout=6 pc 'sudo cat /var/lib/team-aurora-ci/heartbeat.json'
```

Logs and state are private under `/var/lib/team-aurora-ci`. Logs are capped at 1 MiB per job and 200 retained files. Test output is never automatically posted as a PR comment. API calls time out after 30 seconds; fetches after 120; jobs after 600. Infrastructure errors retry with 5–60 minute backoff; completed pass/fail results are cached by PR, SHA, controller hash and image ID. An image/controller update rechecks old results. Stopped services clean only their labelled containers and attempt to close pending statuses; startup retries recovery if GitHub was unreachable. Abrupt power loss can leave a pending status until the next successful poll.

The heartbeat is a local health record, not an external alert. Monitoring while both Mac and PC are unavailable requires an independent host/service. A Mac LaunchAgent cannot supply that coverage.

Rollback: stop the timer, wait for the controller to finish, and atomically select a previously validated isolated release plus its immutable image ID in the root-only env file. Never roll back to the old host-executed runner with inherited credentials. If no safe previous release exists, keep CI paused and report the outage.

Windows startup is managed separately from this repository. A passwordless startup task and an interactive-login fallback are installed. Validate unattended restart recovery during coordinated maintenance; a running task alone is not proof of successful startup without login. No Windows password or auto-logon configuration belongs in this repository.

## Required Parquet coverage (deployed September 29, 2026)

`requirements.txt` and the reviewed offline `dependencies.txt` pin PyArrow
21.0.0. Parquet is used by the schema samples and the processed-artifact reader;
their serialization tests require the import instead of skipping when the
package is absent. Install application requirements before running unit tests.
The runner installs those requirements once: in the ordinary application venv
for projects without `src/mcp`, or in the isolated MCP unit venv otherwise.
Lint retains its trusted QA venv without a redundant application installation.
Each command prepends its interpreter directory to PATH so Python children use
the same dependency environment. This keeps the bounded 768 MiB workspace from
overflowing when PyArrow is included. The separate stdio MCP lock/environment is
unchanged; PyArrow does not replace its SDK/test dependency pins.

This is the code that is deployed: release `20260929T173302Z` on aurora uses
the immutable image `sha256:d83e80a3820d96f537877d7f4dc902fe2cbcbae8c78bfee32bc3616675f2a092`
(candidate validation in `docs/ci/01A-95/parquet-candidate-2026-09-29.md`;
rollout recorded in docs/ci/01A-95/parquet-candidate-2026-09-29.md). `scripts/ci/job.py` in this repository
matches the deployed candidate `job.py` byte-for-byte (SHA-256
`9ac6d623d020ea3a1980470652e67f42faaeb42ad4e1b1a851754d2fe2b18fa5`). The
ordinary-unit Parquet roundtrip regression and the extended MCP-unit regression
in `tests/ci/test_controller.py` verify offline native loading, null
preservation, and compatibility with NumPy and the SDK. A later change to
`job.py` again requires a reviewed candidate image before deployment.
