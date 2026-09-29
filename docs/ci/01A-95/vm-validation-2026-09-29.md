# Aurora integration validation — September 29, 2026

## Trusted controller regression

The installed image was reused without rebuilding or deploying:
`sha256:c3ce6d610f99a5bd1423903c550e8724c34519572b6fdd3ca637f1aac4cbd947`.
Release: `/opt/team-aurora-ci-releases/20260928T223757Z`.

All **21 controller/container/credential tests passed, zero skips**, in
187.158 seconds, September 29 13:46:16–13:49:23 UTC. Exit status 0.
This includes isolated actual pass/fail, dependency changes, MCP unit tool calls,
MCP protocol regressions, timeout/cleanup, credential isolation and interrupted
status recovery. These fixture tests do not post GitHub statuses.

Command (from reviewed `/home/jkope/aurora-ci-mcp-unit-20260928` staging):

```sh
sudo -n env CI_TEST_IMAGE=sha256:c3ce6d610f99a5bd1423903c550e8724c34519572b6fdd3ca637f1aac4cbd947 \
  timeout 900 python3 -m unittest discover -s tests/ci -v
```

The staged controller/tests were hash-checked against integration `2869e7f`
(the reconciled reviewed `16d6deb` patch):

| File | SHA256 |
|---|---|
| scripts/ci_status.py | e6a73ddc179216b055239efe03241373405a1dd9e87dbff8b40f2a240d916386 |
| tests/ci/test_controller.py | 101003919d7bf0ce2f392324e4eaa6a35f1409c8764b7f2db1f104395a373fe8 |
| tests/ci/test_install_env.py | e560449c11134d4422103be60ca52d05f2e11c70fb23594a8613ca89773a8b6b |
| scripts/ci/validate_env.py | ae64eea631c13f6ff0618471d433ff21795d1b69b0f7c7dcc8c7dcac34a3acaa |

Raw log retained on Aurora: `/home/jkope/a95-regression-20260929.log`.

## Scheduler restoration after interrupted SSH

The wrapper stopped only the CI timer, waited for an idle service, and installed
an EXIT/HUP/INT/TERM restoration trap. It ran under `nohup` with a bounded test
timeout. VPN suspend/disconnect interrupted the interactive SSH session; this
was not treated as proof that the host or test had failed.

A fresh authenticated shell check at **14:02:08 UTC** independently verified:

- timer active and enabled;
- CI service inactive;
- no Docker containers running;
- heartbeat `infrastructure_errors: 0`, last completed poll
  `1790690400.9322546` (14:00:00 UTC).

Thus restoration was observed after reconnection, not inferred solely from the
trap. No credentials, controller files, image, PC services or persistent MCP
service were changed.

## Acceptance boundary

These are trusted runner regressions. Combined real-GSA pass/fail and bounded
probe evidence will be recorded separately against the assembled producer SHA;
this result alone does not certify real-tool semantics or final77 outputs.
