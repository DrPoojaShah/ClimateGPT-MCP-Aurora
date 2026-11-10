# Astra review, round 1

Independent review by ChatGPT Astra (`codex exec -m gpt-6-astra -c model_reasoning_effort=low -s read-only`) of pull request #137 at `44be5ec`, 10 November 2026. Input: the PR title, body and diff. Output is unedited.

Reviewed checkout `44be5ec`; no files edited. Tests were not rerun in this read-only environment. GitHub authentication failed, so current CI/review status could not be independently checked.

1. **MET — SQLite builder.** `src/mcp/nasa_power_sqlite.py:145` builds beside the CSV; lines 217–244 create the composite index and record counts/checksum. `manifest-vm.json` records 1,713,972 rows and both checksums; `verify-vm.json` reports every row identical. Builder tests start at `tests/unit/test_nasa_power_sqlite.py:116`.

2. **MET — Optional read-only reader, fallback, version switching.** `src/mcp/nasa_power_data.py:239` selects SQLite before the existing index; `src/mcp/nasa_power_sqlite.py:320` opens read-only. Tests cover default-off behavior, fallback, read-only access, and version switching at `tests/unit/test_nasa_power_sqlite.py:433`, `:513`, `:556`, and `:601`. See the resource-lifecycle bug below.

3. **MET — Replay equivalence.** Independently checked both `replay-vm.json` and `replay-mac.json`: each contains 170 distinct calls representing 453 stored calls, with matching error flags, structured-content hashes, and text comparisons. Both report zero SQLite fallbacks and zero index builds during the SQLite pass. Production implementation is unchanged since replay commit `fe6fbbe`.

4. **MET — Aurora VM benchmark, including ≥10× places.** `benchmark-vm.json` and `benchmark-vm-x10.json` contain cold start, warm timings, and peak memory for both readers. `scale-x10-vm.json` records 260 places and 17,139,720 rows. The benchmark imports the original five calls and measurement helpers at `scripts/evaluation/nasa_sqlite_benchmark.py:52`. The 10× index stdio timeout is explicitly reported; in-process measurements are complete.

5. **MET — Partner documentation.** `docs/mcp/nasa-power-sqlite-store.md:40`, `:129`, and `:178` cover building, adding a place through a full load, and memory/disk requirements. Docker and operations documentation link to it.

6. **NOT MET — Tests passing in CI; reviewed and merged after Campaign 1.** Tests exist, and local `run-vm.log:8` records 1,273 passing at `fe6fbbe`. However, successful CI evidence for `44be5ec` is missing; the supplied PR body says pending. `README.md:132–137` still contains `TESTS_MAC`, `TESTS_VM`, and `CI_STATUS`. Post-Campaign-1 review and merge remain outstanding.

7. **NOT MET — Verifier @ppotnuru.** No completed verifier sign-off is supplied. Naming the verifier does not establish verification.

**Correctness bugs**

- **P2 — Failed manifest publication leaves a published database.** `src/mcp/nasa_power_sqlite.py:272` replaces the database before writing its manifest at lines 280–285. If manifest writing fails, the command reports failure but leaves the new database with a missing or stale manifest; with `--force`, the previous database has already been replaced. Prepare the manifest before publication and handle publication failures consistently.

- **P2 — Switching to a version without usable SQLite retains the previous connection.** `_current()` returns on missing/unusable files at `src/mcp/nasa_power_sqlite.py:447–473`, before `_close_all()` at line 474. Consequently, fallback can retain an obsolete database indefinitely. On Linux, pruning that version will not reclaim its database disk space until the connection closes. Close obsolete connections on version changes even when the replacement requires fallback.

The separate Astra-agreement gate also remains incomplete: no `astra-review-*.md` exists in the evidence folder (`README.md:317–319`). Correction to my progress update: VM logs exist locally, but are untracked and absent from the supplied diff.

NOT DONE
