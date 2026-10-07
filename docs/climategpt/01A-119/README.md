# 01A-119 — ClimateGPT API and tool-calling validation

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-119

Owner: John Matthew Kope. Independent reviewer: Pranavi Potnuru (October 6 team assignment). Due: October 8, 2026.

## Result and scope

On October 6, 2026, the Team A key authenticated against `https://models.climategpt.app/v1/chat/completions` with model `climategpt4-moe36-int4`. Three sequential requests returned HTTP 200: basic chat, automatic selection of a supplied synthetic function, and a final response after the client supplied its result. See [successful evidence](evidence-2026-10-06-02.json).

The selected function was `get_validation_fixture_value` with `{"fixture":"alpha"}`. The client supplied `{"value":17,"synthetic":true}`, and the final answer contained 17 without another tool call. Only validated function names/arguments and allowlisted diagnostics are persisted. Model reasoning, raw response text, headers, call IDs and credentials are excluded from evidence.

This establishes API function-calling capability with a synthetic fixture. It does not establish ClimateGPT-to-MCP orchestration, GSA/NASA POWER correctness, tool-renaming readiness, or comprehensive end-to-end testing. Task 01A-121 waits on independent verification of this task and 01A-113.

## Exit criteria

- [x] Authenticated request succeeds.
- [x] Credentials outside repo.
- [x] No secret in source/tests/logs/reports/screenshots/slides.
- [x] Tool/function calling verified.
- [x] Concurrency limitation documented.
- [x] Failures/timeouts recorded.
- [x] Issues escalated to Joe/Bernie as needed. No unresolved endpoint issue required escalation in this run; no message was sent. New failures must be recorded and prepared for escalation.
- [ ] Independent verification completed.

Checkboxes describe this deliverable's evidence; the author has not changed the YouTrack card or claimed reviewer approval. The secret criterion covers this branch's artifacts, not an audit of all historical team material.

## Failure and timeout evidence

The first authenticated request returned HTTP 403 using Python's default client header; see [initial failure](evidence-2026-10-06.json). A diagnostic request with explicit `User-Agent: TeamAuroraValidation/1.0` returned HTTP 200, then the complete probe passed with that header. The header change is the observed working configuration; the proxy's underlying rejection reason was not established. No token rotation or alternate team key was used.

No live timeout was observed. Offline regressions simulate timeout, connection failure and HTTP 401, asserting that exception text and server bodies are excluded from diagnostics. Do not label simulated faults as live endpoint behavior. Requests use a 60-second socket timeout (configurable up to 120 seconds); this bounds inactivity per socket operation, not total runtime against a continuously trickling response. Responses over 2 MB are rejected. Failed authentication stops the sequence; failed or malformed function selection stops before result submission. There are no automatic retries.

## Concurrency and secret management

The course provides one shared model instance and instructs the team to send requests one at a time. This probe performs no parallel requests and holds a nonblocking local advisory lock at `~/.cache/team-aurora/climategpt-validation.lock`. The lock only coordinates probe processes using this file on the same host; teammates on other computers and unrelated clients must coordinate manually. Deliberate concurrent-load testing was not performed against the shared service.

Keep the Team A key in a private file **outside the git checkout**, or a local secret manager. Supply `CLIMATEGPT_TEAM_A_KEY` through the process environment; never place its value in command arguments, output, commits, screenshots or reports. Do not enable shell tracing or HTTP debug logging. The CLI refuses an unexpected endpoint/model. The existing local Capstone `.env` is outside this repository and was read privately by the execution helper.

## Reproduce

From the repository root, using Python 3 on macOS/Linux:

```bash
# Provision CLIMATEGPT_TEAM_A_KEY privately in this process environment first.
# Optional: CLIMATEGPT_BASE_URL=https://models.climategpt.app/v1
# Optional: CLIMATEGPT_MODEL=climategpt4-moe36-int4
python3 scripts/climategpt_validation/probe.py --timeout 60 --out /path/outside/repo/new-evidence.json
python3 -m pytest tests/unit/test_climategpt_validation.py -q
python3 -m black --check scripts/climategpt_validation/probe.py tests/unit/test_climategpt_validation.py
python3 -m flake8 scripts/climategpt_validation/probe.py tests/unit/test_climategpt_validation.py --select=E9,F63,F7,F82
git diff --check
```

The CLI uses only Python's standard library. Tests require pytest; formatting/lint tools use the existing developer environment. The output path must not already exist. Live execution is opt-in and is not part of offline CI. Twelve offline regression cases passed; Black, critical Flake8 and whitespace checks passed. Broader application tests were not rerun because application/server behavior is unchanged.

## Independent verification and escalation

Pranavi should reproduce all three steps using the Team A credential provisioned privately, check the selected function/arguments and final round-trip verdict, inspect the error tests and evidence for secret disclosure, and confirm the documented concurrency boundary. Keep the independent-verification box unchecked until that review occurs.

If access, tool selection or round-trip failures recur, retain only timestamp, case, HTTP status or safe failure category, model and timeout; prepare a concise report for Joe/Bernie. Sending that report requires the project messaging authorization. Do not copy a key or raw server body into it.

## References

- [Live ClimateGPT OpenAPI schema](https://models.climategpt.app/openapi.json), inspected October 6: `/v1/chat/completions` and tool-capable chat messages. A schema alone is not evidence that the deployed model handles tools; the executed probe supplies that evidence.
- Team Climate Aurora, October 6, 08:21/08:25 partner feedback and 12:30/12:31 task assignment: test API access, then function calling, then representative integration questions; keep source semantics and support boundaries explicit.
