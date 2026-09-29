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

## Combined real GSA execution

Exact tested commit: `9e9c1379af33105f3244544616044c9e670b4178`, clean before
export. This includes all primary A78/A83/A94 deltas and A78 release provenance
follow-up. Later commits add documentation/evidence only.

The retained PR34 tar was checked against local `git archive 57b4045`:
SHA256 `97b8d302f4fdbc595eca2399584dd7eafe0de561ac802032b38b5d94bc4eb7c5`.
Committed deltas were transferred through the authenticated SSH terminal and
hash-checked. The reconstructed snapshot's complete 173-file SHA256 inventory
matched the exact committed archive before execution. PR source was only
executed inside disposable offline containers; the host imported the installed
`/opt/team-aurora-ci/ci_status.py` and used its `run_job(archive, image)`.
No PR-supplied controller or job entrypoint was installed.

Runs: **14:07:08–14:10:14 UTC**, orchestration exit 0.
[Machine-readable results](gsa-vm-result-2026-09-29.json).

| Archive / operation | Outcome |
|---|---|
| Exact committed source, installed runner | Success: fatal Flake8 and Black pass; 266 unit passed / 3 optional PyArrow skips; 49 MCP passed |
| Same archive plus one isolated false real-tool expectation | Failure as intended: 266 unit passed / 3 skips; 49 MCP passed / 1 failed; diagnostic includes `A95 intentional mismatch` and real value `4.010000228881836` |
| Exact source, bounded real server probe | Passed, five calls, findings empty, client_closed |

The false test launches the real stdio server, calls `get_gsa_pilot_pvout` for
Fairfax, asserts a successful tool result, then deliberately asserts its value
is `-999.0`. The resulting assertion fails. It exists only in the temporary
mutation archive; no broken expectation is committed and no intentional failure
status is posted to a shared PR.

The probe used the same immutable image and container restrictions as `run_job`
(offline, unprivileged, read-only root, bounded tmpfs/resources, no host mounts or
credentials), with a separate explicit entrypoint for hash-locked MCP setup and
the probe command. It was not a modification of the installed runner:

```sh
/work/mcp-venv/bin/python -m scripts.mcp_validation.probe --timeout 30 --gsa-checks -- \
  /work/mcp-venv/bin/python -m src.mcp.server
```

Cwd `/work/src`; Python 3.12.14, SDK 2.2.0, negotiated protocol 2026-07-28.
[Full sanitized probe](gsa-vm-probe-2026-09-29.json) records command, platform,
metadata and five responses: Fairfax available, Reykjavik unavailable/null,
unknown place and unsupported daily/date requests as invalid_parameter errors.
The broader 36 real-server cases additionally cover all26 pilot points and
missing/corrupt source data, safe data_access_failure, types and recovery.

| Input | SHA256 |
|---|---|
| data/processed/pilot_pvout_values.csv | c7c34e767b0134f7063fa9616b6e16ae28be20efa33332eb677f9fa85deffc7d |
| docs/provenance/gsa_manifest.json | 78199be91777c8df3902be63252f877a547448b4a799bc77bf86266f18e8a1e6 |
| requirements-mcp.txt | e21978fc1365ab34dc68996438e71bc2e5c28e18e75ecabac9e602db3b551ac6 |

Raw logs, exact manifest, temporary orchestration and mutation fixture remain
under `/home/jkope/a95-validation-20260929/`. Log names are the full tested SHA
followed by `-pass.log`, `-intentional-failure.log`, and `-probe.log`.

Independent final scheduler check at **14:11:39 UTC**: timer active/enabled,
service inactive, no Docker containers; heartbeat zero infrastructure errors,
last completed poll `1790691068.0243714`. The timer was restored after the
bounded orchestration; no deployment occurred.

Local matching code validation: **315 passed, 3 optional PyArrow skips**, 16.43s;
Black47 files, fatal Flake8, release shell syntax and diff checks passed.
The three skips are schema and processed-manifest PyArrow serialization tests;
they do not certify Parquet support and remain MAT-130.

## Acceptance boundary

Real pilot CI pass/fail/probe acceptance is demonstrated. This is the legacy
01A-64 CSV, not final77 output. Final pipeline/area validation, final79 release
verification, supported comparison/aggregation/monthly contract, D1/D2 policy
agreement and independent teammate acceptance remain external. No production
ClimateGPT or persistent remote MCP endpoint is claimed. Original PRs and main
remain unchanged until separate review/merge decisions.
