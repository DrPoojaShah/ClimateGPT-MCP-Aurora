# CI operations

Pull-request checks run on the team's GMU school VM (`aurora`), not on GitHub Actions, which the organization disables. The runner polls open pull requests every five minutes, tests each PR head commit in a disposable container and posts the GitHub status `team-aurora/local-ci`. The dated record of how the runner was built and moved to the VM is in [HISTORY.md](HISTORY.md), [VM-MIGRATION.md](VM-MIGRATION.md) and [VM-EVIDENCE.md](VM-EVIDENCE.md).

## What a check runs

`job.py`, inside the job container, for the PR's commit:

| Check | Command |
|---|---|
| Fatal-error lint | `flake8 src tests scripts/mcp_validation --select=E9,F63,F7,F82` |
| Formatting | `black --check src tests scripts/mcp_validation` (Black version from `tools.txt`) |
| Unit tests | `pytest tests/unit`, in an environment with the PR's `requirements.txt` and the hash-locked MCP SDK |
| MCP tests | `pytest tests/mcp`, in a separate environment from `requirements-mcp.txt` (when `tests/mcp` exists) |

`scripts/check.sh` runs the same lint, formatting and unit checks locally.

## Files

| File | Purpose |
|---|---|
| `../ci_status.py` | Controller: polls PRs, fetches and archives the exact head commit, runs the job container, posts the status |
| `job.py` | The checks above, run inside the container |
| `Dockerfile` | Job image with an offline wheel bundle (`tools.txt`, `dependencies.txt`, `mcp-requirements.txt`) |
| `install.sh`, `validate_env.py` | Root installer and credential-file check |
| `team-aurora-ci.service`, `team-aurora-ci.timer` | systemd units (five-minute polling) |
| `askpass.py`, `cleanup.sh`, `retire_legacy.py` | Git credential helper, container cleanup, removal of the earlier runner |

## Security model

The trusted controller lives in root-owned `/opt/team-aurora-ci`, an atomic symlink to a versioned release. The `aurora-ci` service user has no login shell or sudo. systemd grants the controller Docker access, which is host-privileged, so only reviewed controller code may be deployed. PR contents never run in the controller, and containers share the host kernel (this is not a VM boundary).

Every PR gets a fresh bare Git fetch and exact SHA verification, then a source archive without `.git`. Jobs run as UID 65532 in disposable containers with all capabilities dropped, no privilege escalation, no host mounts, socket or credentials, a read-only root, no network, and CPU, memory, process, time and output limits. Requirements are installed only inside that PR's job environment, from the image's reviewed offline wheels. No secrets are passed into jobs.

The controller reads its credentials from the root-only `/etc/team-aurora-ci/env` (mode 0600), never from a user's home or an ambient `gh` login:

| Key | Meaning |
|---|---|
| `GITHUB_TOKEN` | Token used only for the GitHub API calls and a Git askpass helper; never saved in a URL |
| `CI_EXPECTED_LOGIN` | GitHub login the token must belong to (the team's school CI account). The controller stops if it is missing or does not match |

Do not print or `source` this file in an interactive shell.

## Deploy or update the runner

Committing or merging changes under `scripts/ci/`, `scripts/ci_status.py` or `tests/ci/` does not deploy them. Deployment is a separate, reviewed step on the VM:

1. Pause `team-aurora-ci.timer` and let any active `team-aurora-ci.service` finish; do not stop an active controller mid-job (its cleanup uses the same container label as validation jobs).
2. Stage only the reviewed `scripts/ci_status.py`, `scripts/ci/` and `tests/ci/` in a staging folder (for example `/tmp/aurora-ci-validation`). Never copy `.env` or a whole project tree.
3. Build the image and run the regression tests against it. Team accounts on the VM use Docker through `sudo`, so run these as an administrator. The `set -e` and the image check stop the step if the build fails; without an image ID the container tests would only be skipped:

   ```sh
   set -e
   sudo docker build -t team-aurora-ci:isolated-v2 /tmp/aurora-ci-validation/scripts/ci
   image=$(sudo docker image inspect team-aurora-ci:isolated-v2 --format '{{.Id}}')
   case "$image" in sha256:*) ;; *) echo "no image ID; stop" >&2; exit 1 ;; esac
   cd /tmp/aurora-ci-validation
   sudo CI_TEST_IMAGE="$image" python3 -m unittest discover -s tests/ci -v
   ```

   The container test class must run, not show as skipped.

4. Make sure `/etc/team-aurora-ci/env` holds both keys above, then install and run the service once:

   ```sh
   sudo bash scripts/ci/install.sh
   sudo systemctl start team-aurora-ci.service
   systemctl show team-aurora-ci.service -p Result --value    # must print: success
   ```

5. Only when that prints `success`, enable the timer:

   ```sh
   sudo systemctl enable --now team-aurora-ci.timer
   ```

The installer stops the timer, refuses to replace an active controller, keeps the validated token and expected login in the env file, and atomically selects a root-owned release and an immutable local image ID. Never edit the running release or copy files over it.

## Dependencies

`tools.txt` pins the QA tools. The deployed image ID freezes their transitive dependencies and the Python runtime for every job; rebuilding is a deliberate update that needs validation. `dependencies.txt` is the reviewed offline bundle for the project's `requirements.txt`; a PR that adds a package outside it gets a setup error. To add one, review the pinned version, add its wheels to the image, rebuild and validate. Never build a PR-provided Dockerfile or install its requirements on the host. Raw datasets do not belong in PR CI; tests use small fixtures.

## Health, retries, logs and rollback

On the VM:

```sh
systemctl list-timers team-aurora-ci.timer
sudo journalctl -u team-aurora-ci -n 30 --no-pager
sudo cat /var/lib/team-aurora-ci/heartbeat.json
```

Logs and state are private under `/var/lib/team-aurora-ci` (1 MiB per job, 200 files kept). Test output is never posted as a PR comment. API calls time out after 30 seconds, fetches after 120, jobs after 600. Infrastructure errors retry with a 5 to 60 minute backoff; finished pass or fail results are cached by PR, SHA, controller hash and image ID, so an image or controller update rechecks old results. A stopped service cleans only its labelled containers and tries to close pending statuses; an abrupt power loss can leave a pending status until the next successful poll. The heartbeat is a local health record, not an external alert.

Rollback: stop the timer, let the controller finish, and atomically select a previously validated release and its image ID. If no safe earlier release exists, keep CI paused and report the outage.
