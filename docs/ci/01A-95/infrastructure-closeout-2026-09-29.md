# Infrastructure reconciliation — September 29, 2026

Observed against live GitHub, Linear and YouTrack; no YouTrack changes.
Main is `aea33668e6be9b16b3a30b02d6e06ace3c636c2b`.

| Tracking | Verified delivery | Remaining boundary |
|---|---|---|
| MAT-36 / MAT-128 | [PR28](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/28) merged September 25, commit `527227abd9d84a04934197b6d801ade6e735bfec`; migration evidence records 20 passing regressions and single-runner cutover | Operational migration complete. GitHub has no submitted reviews; do not invent independent sign-off |
| MAT-129 | [PR29](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/29) merged September 25, commit `47bbd0532d98afffffc101ea557983cf88de6f5c`; pinned Black hook and contributor guidance integrated | No submitted GitHub review; unsent Teams setup draft is not a sent message |
| MAT-14 | [PR9](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/9) merged September 19, commit `6b49015f0ef9da121e4004d9966d72ce766565d2`; PR29 supplies remaining pre-commit guidance | Historical PC deployment notes are superseded by Aurora; no submitted GitHub review |
| MAT-135 / MAT-136 | Reviewed patch `16d6deb` deployed September 28; reconciled as `2869e7f` in this integration branch | Source not yet on main; independent review remains |

All three merge commits are ancestors of the integration checkout. YouTrack
01A-22 is Done; 01A-95 is In Progress. These observations do not authorize a
team-board edit. Code cards remain In Review pending independent evidence.

## Current host evidence

At 2026-09-29 13:31:22 UTC, authenticated Aurora inspection found release
`20260928T223757Z`, active timer, idle service, and heartbeat with zero
infrastructure errors. Installed `job.py` SHA256 is
`903c5fdaba995317645a78ea7918f6a74c8db5d7532042527cfe397674ebeea5`;
installed MCP lock SHA256 is
`e21978fc1365ab34dc68996438e71bc2e5c28e18e75ecabac9e602db3b551ac6`.
Both match integration source. Controller SHA256 is
`e6a73ddc179216b055239efe03241373405a1dd9e87dbff8b40f2a240d916386`.
Image: `sha256:c3ce6d610f99a5bd1423903c550e8724c34519572b6fdd3ca637f1aac4cbd947`.
No deployment is needed to reconcile source. PC scheduler remains retired per
cutover evidence; no new PC inspection or PC change is claimed.

## MAT-130: separate Parquet coverage gap

`tests/unit/test_output_record_schema.py` still uses
`pytest.importorskip("pyarrow.parquet")`. The reviewed offline dependency bundle
in `scripts/ci/dependencies.txt` has no PyArrow, and application requirements do
not declare it. Therefore ordinary CI skips PyArrow serialization coverage.
DuckDB Parquet coverage is a different test and cannot substitute for it.
The older inherited Black blocker is resolved by merged PR29.

Concrete follow-up: add a reviewed pinned PyArrow wheel to the offline bundle,
declare the test dependency so the application/MCP unit venv installs it, and
make missing mandatory serialization coverage fail. Build a candidate immutable
image, exercise schema serialization and the full controller/container suite,
then review deployment with the captain. The prior September 25 supplemental
PyArrow 21.0.0 run passed all 24 schema tests, but it is historical evidence and
is not the installed image. This session does not rebuild or deploy an image
for this optional gap. Keep MAT-130 separate from real GSA MCP acceptance.
