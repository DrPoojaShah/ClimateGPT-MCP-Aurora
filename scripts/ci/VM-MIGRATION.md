# PC to school VM cutover

Status on September 25, 2026: **cutover complete; aurora is the active CI host**. GMU VPN and individual SSH login restored access. Host: Ubuntu 26.04.1 LTS, x86_64, 8 CPUs, 31 GiB RAM and 989 GiB free disk. Existing Docker and passwordless administrative access were verified; no application containers were running before migration.

All **20 controller/container/credential regression tests passed** on aurora in 198.546 seconds. The VM image was rebuilt from reviewed inputs because VPN routing prevented transfer of the PC image. New immutable image:

```
sha256:7b457667088b0ec4f47955c7409cc3e2693a7187677a1a5c293b2044c0401a40
```

Installed root-owned release: `/opt/team-aurora-ci-releases/20260925T170545Z`. School credential identity was verified as the team's school CI account and provisioned root-only (0600). PC scheduler retirement was confirmed before starting the VM controller: timer disabled/inactive, controller inactive, no CI containers or inflight records. The prior PC release remains available for rollback.

First VM poll: 17:11:49–17:14:28 UTC. All nine then-open PR head commits received `team-aurora/local-ci` results, with zero infrastructure errors. PRs #13, #19, #20, #21 and #22 passed; #23, #25, #26 and #27 failed checks. GitHub API responses confirmed exact-head results after cutover. PR #27's 24 unit tests passed; inherited formatting failures remain. CI migration does not resolve unrelated PR failures.

VM timer enabled at 17:14:53 UTC; its automatic poll completed at 17:14:54 with zero infrastructure errors and the expected cached results. Next poll scheduled for 17:19:54 UTC, then five minutes after each completion. Controller exited cleanly, no orphan CI containers/inflight records. The suite covers interrupted-status recovery; the shared VM was not rebooted. See [deployment evidence](VM-EVIDENCE.md).

## Prepared source

Runtime and image-build inputs were checked against the PC release manifest at `/opt/team-aurora-ci-releases/20260924T024425Z/manifest.json`. The source includes PR #22's MCP CI support, DuckDB and Flask dependencies. The image is Linux amd64, 210,929,534 bytes:

```
sha256:defd8057f0da8afcc9149c0ae24d87fb1cca7373acf8dc7b0479c41bffc7418f
```

The portable installer requires a root-owned regular private `/etc/team-aurora-ci/env` before any service changes. It no longer searches `<vm-home>`. Missing timers on a fresh host are handled. Credential validation errors do not display file contents. This installer completed successfully on the school VM; scheduling is enabled after verified PC retirement.

## Preflight on aurora

1. Connect over the school network/VPN with Matt's individual account; complete any first-login password change interactively. Do not put passwords in commands or Git.
2. Inspect hostname/OS/architecture, `id`, `sudo -n -l`, available disk/RAM/CPU, running services/containers, existing CI installations and listeners. Read any host project instructions. Confirm the VM can reach GitHub and the container registry. Do not restart shared services or change teammates' working copies.
3. Confirm administrative access for the dedicated `aurora-ci` account, system service, and Docker. Existing jobs run with resource limits; verify capacity before running containers alongside team workloads. If Docker is absent, resolve the host's supported installation and ownership before proceeding.
4. Use an isolated staging directory owned by Matt. Stage only reviewed controller, CI support files and regression tests. Never stage the project `.env`, arbitrary PR code as controller, or school datasets.

## Image and tests — no GitHub posting

For an amd64 Linux VM, transfer the exact validated image using `docker save`/`docker load` over authenticated SSH, verify its immutable ID, and tag it `team-aurora-ci:isolated-v2`. This avoids silently updating dependencies during a rebuild. If architecture differs, build from the reviewed Dockerfile and record the new image ID; rerun every container regression.

From the isolated staging root on the VM:

```sh
CI_TEST_IMAGE=$(docker image inspect team-aurora-ci:isolated-v2 --format '{{.Id}}') python3 -m unittest discover -s tests/ci -v
```

Tests must exercise container isolation, actual pass/fail, offline geospatial/DuckDB/Flask dependencies, MCP tests, timeouts and credential rejection. A run with skipped container tests is not deployment acceptance. These tests use fixtures and do not post GitHub statuses.

## Provision and install

Create root-only `/etc/team-aurora-ci` and securely provision `/etc/team-aurora-ci/env` (regular file, root-owned, mode 0600) with the existing approved school `GITHUB_TOKEN`. Transfer only the required credential over authenticated encrypted channels without terminal output, shell history or logs. Do not copy a personal account credential or the whole application environment. Add `CI_EXPECTED_LOGIN=<the team's school CI account>` to the same file; the controller checks that the API identity matches it.

Run `sudo bash scripts/ci/install.sh` from reviewed staging. It selects a root-owned versioned release and immutable image ID; the VM timer must remain stopped until cutover. Verify installed manifest, unit configuration and credential permissions without printing the env file.

## Single-runner cutover

1. On PC, disable/stop **only** `team-aurora-ci.timer`, then let any active `team-aurora-ci.service` finish. Verify service inactive, no pending owned jobs and no orphan inflight statuses. Record old release/image/state for rollback. Do not stop the browser appliance, WSL, or unrelated services.
2. Only after the PC is idle, manually start the VM service. Inspect private logs and heartbeat. Confirm GitHub `team-aurora/local-ci` statuses refer to current PR head SHAs; distinguish ordinary test failures from infrastructure errors.
3. If the VM poll succeeds, enable its timer. Observe a scheduled subsequent poll, validate interruption recovery with controlled fixtures, and confirm only the VM scheduler remains enabled. Do not reboot the shared VM for this test.
4. Update the runbook and migration evidence with actual VM resources, release/image, test counts, exact-head statuses, timestamps and timer results. Leave the original GitHub Actions workflow unchanged.

## Rollback

Disable the VM timer first and allow/stop only its CI service with its cleanup/recovery hooks. Verify it can no longer post or launch jobs before enabling the PC timer. Retain the PC release and credential until VM acceptance; never allow both hosts to poll concurrently. If VM status is unknown, establish that its CI service has stopped before restoring the PC scheduler.

## Operational limits

No shared-VM reboot was performed. Recovery behavior is covered by regression fixtures, and clean service reactivation was observed through the timer. External outage alerts remain unconfigured. Jobs retain their existing 1.5 CPU / 1536 MiB resource limits; teammates’ working copies and services were not modified.
