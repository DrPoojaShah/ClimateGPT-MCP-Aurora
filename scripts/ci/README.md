# PC CI operations

## Deployment status — September 18, 2026

The isolated runner is deployed on the project's Windows PC under Ubuntu/WSL and runs independently of the Mac. The Mac LaunchAgent is retired. Twelve controller/container regression tests pass, including an offline Rasterio GeoTIFF roundtrip using the reviewed wheel bundle.

PR #13 exposed a missing native runtime library: Rasterio installed successfully, but pytest collection failed with `ImportError: libexpat.so.1`. The image now installs Debian's `libexpat1`; installing Python wheels alone does not satisfy every native library dependency. The regression fails against the previous image and passes against the corrected image. The controller and job isolation settings are unchanged.

The PC polls open PRs five minutes after each completed run and posts the `team-aurora/local-ci` status. It tests PR head commits before they merge. Committing or merging this source code does not automatically deploy it: updating the installed controller is a separate reviewed deployment using the procedure below. GitHub Actions remains disabled for the organization.

The trusted controller lives in root-owned `/opt/team-aurora-ci`, an atomic symlink to a versioned release. `aurora-ci` has no login shell or sudo. Systemd grants this controller Docker access; that is host-privileged access, so only reviewed controller code may be deployed. PR contents never run in the controller. Containers share the host kernel; this is not a VM boundary.

Every PR gets a fresh bare Git fetch and exact SHA verification, then a source archive without `.git`. Jobs run as UID 65532 in disposable containers, with all capabilities dropped, no privilege escalation, no host mounts/socket/credentials, read-only root, no network, and CPU/memory/process/time/output limits. Requirements are installed only after exporting that PR's commit into its clean job environment. Do not pass secrets into these jobs.

GitHub status context remains `team-aurora/local-ci`. The school credential is explicit and verified as Matt2434; no ambient gh identity is used. Tokens are supplied only to API calls and a Git askpass helper; no credential URL is saved. The service token lives in root-only `/etc/team-aurora-ci/env`. Do not print/source that file in an interactive shell.

## Validation and deployment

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
