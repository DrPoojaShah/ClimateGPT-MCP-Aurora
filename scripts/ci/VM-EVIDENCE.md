# School VM CI deployment evidence — September 25, 2026

- Runtime release: `20260925T170545Z`, root-owned under `/opt/team-aurora-ci-releases/`.
- Image: `sha256:7b457667088b0ec4f47955c7409cc3e2693a7187677a1a5c293b2044c0401a40`.
- Regression: **20 tests passed, no skips**, in 198.546 seconds. Includes actual pass/fail containers, native Rasterio, DuckDB, Flask, MCP execution/hash checks, isolation, timeout cleanup, interrupted-status recovery and credential preflight.
- PC scheduler disabled and verified inactive with no inflight jobs before VM start. Prior release preserved.
- First live VM poll completed 17:14:28 UTC; heartbeat reported `infrastructure_errors: 0`.
- Timer enabled 17:14:53 UTC and automatically ran a second successful poll, completed 17:14:54. Next trigger 17:19:54. No containers or inflight records remained.
- GitHub API checks against each current PR head confirmed the following results. Failures are check outcomes, not migration failures; PR #27 had 24 passing tests and inherited Black failures.

| PR | Exact head SHA | Result | GitHub update (UTC) |
|---|---|---|---|
| #27 | `4e5648f91e1a9e14904a1c41240f00a8d5d4307f` | failure | 2026-09-25T17:12:07Z |
| #26 | `e7d71ade966182b6bb7e8b1140c8928eeb133677` | failure | 2026-09-25T17:12:23Z |
| #25 | `eac4ac5a71017f72c34d5518ee2362ec084da4ec` | failure | 2026-09-25T17:12:41Z |
| #23 | `fca3df3763d8c5afe8c40df36d4c6f18dfbd192f` | failure | 2026-09-25T17:13:00Z |
| #22 | `4cae87416dfd95257da9a12f0a7ab197e94d80b3` | success | 2026-09-25T17:13:12Z |
| #21 | `d0cca30a9fbdda34a85db995cef47c07723ec97f` | success | 2026-09-25T17:13:27Z |
| #20 | `6756f194b5d7d525b6c28a803e467efbc474a149` | success | 2026-09-25T17:13:57Z |
| #19 | `043f39f18bde2c543a776bccbce2dda6a6c9229d` | success | 2026-09-25T17:14:11Z |
| #13 | `8f116645338514d60e80e3966d6b19bc68a92041` | success | 2026-09-25T17:14:27Z |

Full host journals and source snapshots remain local/private. No shared VM reboot, production MCP deployment or external outage alerting was performed. SSH administration requires GMU network access; ongoing CI polls do not depend on the Mac staying connected.
