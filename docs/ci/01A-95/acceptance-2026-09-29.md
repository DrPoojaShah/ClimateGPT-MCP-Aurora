# 01A-95 acceptance evidence — September 29, 2026

Scope: the six criteria read directly from live01A-95 on September29 at approximately14:46UTC, plus existing MAT133/MAT142. Prepared for To Verify; named teammate acceptance remains pending. Completed integration is the baseline. This record does not resume standalone PR34 assessment or change any producer code.

## Criterion mapping

| Live task criterion | Evidence and disposition |
|---|---|
| MCP server and data-access tests execute through CI | Demonstrated: installed Aurora controller executes actual stdio GSA server against committed pilotCSV. Exact9e9c137:266unit passed/3PyArrow skips +49MCP passed. Scheduled PR35 exact135fa1b also SUCCESS. This is real pilot execution, not only reference fixtures. |
| No production ClimateGPT required | Demonstrated: disposable network-disabled unprivileged containers, offline reviewed dependencies, no production ClimateGPT credentials or endpoint. |
| Successful tests produce passing CI result | Demonstrated: exact archive returns success through installed run_job; current-head GitHub team-aurora/local-ci status also SUCCESS. |
| Failures produce visible failing result and diagnostics | Demonstrated in isolated mutation archive: real Fairfax expectation deliberately changed to-999;1failed/49passed, real4.010000228881836 diagnostic and failing runner result. Shared branch/status was not intentionally broken. Trusted controller regression suite verifies failure reporting and cleanup. |
| Dependencies/configuration documented | Demonstrated: stdio command/cwd/interpreter, SDK2.2.0 hash lock, offline bundle, environment separation, image/source hashes and runbooks committed. Production PyArrow gap and tested candidate are explicitly separate below. |
| Evidence committed through PR and independently reviewed | Committed in PR35 and candidate evidence in PR39. A94 MAT146 reviewed original CI/evidence with no blocking scoped defect; MAT147 reviewed exactc4bf497 resource fix and independently ran345local tests with no skips. This is non-author technical review, not a submitted GitHub approval or named course/team acceptance. Remains review-ready, not declared Done. |

## Exact evidence ledger

| Evidence | Exact source/runtime | Result |
|---|---|---|
| Trusted production-image regression | Installed imagec3ce6d61;21-test reviewed controller regression |21passed/0skips,187.158s; completed13:49:23UTC; independent reconnect14:02:08 timeractive/enabled,serviceidle,containersnone,heartbeat0errors |
| Real pilot pass/failure/probe |9e9c1379af33105f3244544616044c9e670b4178; installed imagec3ce6d61 |266unit/3skips +49MCP pass; separate intentional1fail/49pass;5-call probe findings[]/client_closed. Completed14:10:14; independent14:11:39 restoration confirmed |
| Parquet candidate regression/full archive |c4bf497e70ecf604be9ee9361235207dc2268410; isolated imaged83e80a3 |22regressions/0skips,180.883s;296unit+49MCP/0skips; full job14:30:51–14:32:14UTC. Independent14:32:38 timeractive/enabled,serviceidle,containersnone; later heartbeat0errors |
| Probe follow-up |PR38 de04a8aabff36f7defe8bed0d1ffad7732f7bf81 |A95 local52MCPpassed; scheduled statusSUCCESS. This follow-up is not included in c4bf497’s49-test VM claim |

Original evidence: [VM validation](vm-validation-2026-09-29.md), [result](gsa-vm-result-2026-09-29.json), [probe](gsa-vm-probe-2026-09-29.json). Candidate details and archive/wheel hashes: [candidate validation](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/blob/beed17f400315471d652752e34216d07d7d628a6/docs/ci/01A-95/parquet-candidate-2026-09-29.md), [candidate result](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/blob/beed17f400315471d652752e34216d07d7d628a6/docs/ci/01A-95/parquet-candidate-result-2026-09-29.json). Earlier September25/26 reference-only runs remain historical; they are not the actual-server proof above. PR35 code tested at9e9c137; later135fa1b includes documentation changes. PR39 headbeed17f adds evidence after testedc4bf497.

Production image is `sha256:c3ce6d610f99a5bd1423903c550e8724c34519572b6fdd3ca637f1aac4cbd947`, release `/opt/team-aurora-ci-releases/20260928T223757Z`. Candidate is `sha256:d83e80a3820d96f537877d7f4dc902fe2cbcbae8c78bfee32bc3616675f2a092`. Candidate22/345 passing tests do not mean it is installed. The earlier candidateafe67776 full-source job failed Errno28; this remains recorded and was resolved only in the replacement candidate. No production image switch, deployment or merge occurred.

## Current published heads and checks

Read-only GitHub observation approximately14:45UTC using school accountMatt2434. All listed PRs are draft and reviewDecision is empty. Dates are September29UTC. These statuses apply to these heads, not this later documentation commit.

| PR | Head | Base | team-aurora/local-ci |
|---|---|---|---|
|35|135fa1b185dac2ddf580de675cfc48fcebd843ca|main|SUCCESS14:26:23 |
|36|73aafc737805d715d9d2887042c21ad1488ffc82|main|SUCCESS14:24:56; separate audit producer scope |
|37|cb81df4ced88a41b77049f9d3f88d9b20566c309|PR35branch|SUCCESS14:24:39 |
|38|de04a8aabff36f7defe8bed0d1ffad7732f7bf81|PR35branch|SUCCESS14:39:38 |
|39|beed17f400315471d652752e34216d07d7d628a6|PR37branch|ERROR14:38:09 |

PR39 retained production log `/var/lib/team-aurora-ci/logs/pr39-beed17f40031-1790692689.log` reports no matching offline distribution forpyarrow==21.0.0. The existing production image lacks that mandatory wheel. No status override or weakened test hides this gap. PR39 is reviewable with exact isolated candidate evidence; operational rollout and a resulting scheduled green status remain separate, unapproved work.

## Remaining boundaries

- Obtain named task/team acceptance of the committed CI evidence; no official task completion or GitHub approval is invented. MAT142 and MAT130 stay In Review; MAT133 should be In Review for completed initial pilot integration, not Done.
- If the Parquet follow-up is selected for production, obtain explicit rollout authorization for the concrete reviewed candidate; production remains unchanged meanwhile.
- Final77 output, independent78 matched point/area validation,79 release/consumer verification and future83 capabilities remain producer acceptance inputs. Current95 evidence neither certifies them nor makes their absence a reason to repeat completed pilot runs.
- No genuine unmet94/83 criterion requiring another VM run was supplied in this closeout. No new run or optional work queue is opened. When actual new test/code/artifact input arrives, identify its exactSHA and unmet criterion before bounded CI execution.

This documentation-only closeout is published through PR #35. Candidate evidence remains separately pinned to PR #39; no candidate code or production deployment is included in this closeout.
