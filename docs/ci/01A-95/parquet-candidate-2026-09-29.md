# Offline Parquet candidate — September 29, 2026

Reviewable candidate only; production deployment is not authorized or performed.

## Exact source and runtime

Tested combined source `c4bf497e70ecf604be9ee9361235207dc2268410` includes release fixes from PR37 and preserves all three mandatory PyArrow imports. PR39 stacks on PR37; its diff contains only the Parquet dependency and CI resource fix plus this evidence. Later evidence commits do not change tested code.

Candidate image `sha256:d83e80a3820d96f537877d7f4dc902fe2cbcbae8c78bfee32bc3616675f2a092` uses the immutable installed parent `sha256:c3ce6d610f99a5bd1423903c550e8724c34519572b6fdd3ca637f1aac4cbd947`, adds the official PyArrow21.0.0 wheel and dependency list, then replaces only candidate `/opt/ci/job.py` with SHA256 `9ac6d623d020ea3a1980470652e67f42faaeb42ad4e1b1a851754d2fe2b18fa5`. Both builds used `--network=none --pull=false`; production tag and release were untouched.

Wheel: `pyarrow-21.0.0-cp312-cp312-manylinux_2_28_x86_64.whl`, 42,829,529 bytes, SHA256 `b7ae0bbdc8c6674259b25bef5d2a1d6af5d39d7200c819cf99e07f7dfef1c51e`, verified against official PyPI metadata. This pin is not a claim of whole-application hash locking.

## Results

- Local combined unit/MCP:345 passed,0 skipped,45 warnings,19.11s; Black, fatal Flake8 and diff checks passed.
- Missing-PyArrow control: all three schema/manifest tests fail,0 skips. Installed production image also fails the new offline dependency control clearly because its wheel bundle lacks PyArrow.
- Candidate container regressions:22 passed,0 skips,180.883s, including ordinary Parquet roundtrip, MCP/NumPy/PyArrow imports and child-interpreter identity, intentional failures, timeouts and cleanup.
- Full installed-controller candidate job:296 unit passed/0 skips plus49 MCP passed/0 skips, lint and Black passed. Exact178-file source inventory verified. Ran14:30:51–14:32:14UTC, exit0, under existing768MiB tmpfs/sandbox limits.
- Archive SHA256:`fbdea9551462e6dff2107a531cafe7bef96671fc5ec6f4f34f0b7087cd6fd185`. Machine-readable result: [parquet-candidate-result-2026-09-29.json](parquet-candidate-result-2026-09-29.json).

The first candidate `afe67776...` passed22 minimal regressions but its full `b5cf3b12...` job failed with Errno28 from installing the application twice. That failure remains valid. Fix64d413a installs the app once in the selected unit environment, retains trusted QA tools, and routes child Python through that environment. The replacement full job above verifies the actual composition fits; fixture-only success was insufficient.

## Scheduler and production preservation

The detached bounded orchestration installed an exit restoration trap before pausing only the timer; it waited for any existing service to finish. Independent shell observation14:32:38UTC confirmed timer active/enabled, service inactive, and no containers. Later heartbeat showed zero infrastructure errors and original production imagec3ce6d61. Installed release remained `/opt/team-aurora-ci-releases/20260928T223757Z`; production tag `team-aurora-ci:isolated-v2` still resolved toc3ce6d61. No persistent candidate service or status posting was used.

Private raw evidence remains on Aurora under `/home/jkope/a95-parquet-candidate-20260929/v2/`: `regression.log`, `result.json`, `orchestration.log`, `manifest.json`, `integration.tar`, and `c4bf497e70ecf604be9ee9361235207dc2268410-pass.log`. Earlier failed candidate logs remain in the parent directory. Sanitized results are committed in [the result JSON](parquet-candidate-result-2026-09-29.json).

Production CI will not gain this dependency or resource fix until a separately reviewed deployment. Final77/79 artifacts and team acceptance remain external; this candidate does not certify them.
