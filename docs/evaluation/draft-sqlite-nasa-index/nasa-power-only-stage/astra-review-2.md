# Astra review, round 2

Independent review by ChatGPT Astra (`codex exec -m gpt-6-astra -c model_reasoning_effort=low -s read-only`) of pull request #137 at `03da21f`, 10 November 2026. Input: the PR title, body and diff. Output is unedited.

Reviewed checkout `03da21f`; no files edited. Tests were not rerun in this read-only environment. GitHub authentication failed, so CI status is supported by the supplied record, not independently verified live.

1. **MET — SQLite builder.** `src/mcp/nasa_power_sqlite.py:145` builds beside the CSV, creates the composite index, and records counts/checksums. `tests/unit/test_nasa_power_sqlite.py:116` checks these properties. `manifest-vm.json` and `verify-vm.json` record 1,713,972 rows with successful verification.

2. **MET — Optional read-only reader, fallback, version switching.** `src/mcp/nasa_power_data.py:239` selects SQLite before the existing index. Tests at `tests/unit/test_nasa_power_sqlite.py:466`, `:546`, `:589`, `:634`, and `:658` cover default-off behavior, fallback, read-only access, and switching versions, including closing the previous connection.

3. **MET — Replay equivalence.** Checked every comparison in `replay-vm-6005664.json` and `replay-mac.json`: both report 170/170 distinct calls representing 453 stored calls, matching error flags, structured-content hashes, and text. Both SQLite passes have zero fallbacks and zero index builds.

4. **MET — Aurora VM benchmark, including ≥10× places.** `benchmark-vm-6005664.json` and `benchmark-vm-x10.json` contain cold-start, warm-call, and peak-memory measurements for both readers. `scale-x10-vm.json` records 260 places and 17,139,720 rows. The 10× index stdio timeout is explicitly reported; in-process measurements are complete.

5. **MET — Partner documentation.** `docs/mcp/nasa-power-sqlite-store.md:40`, `:129`, and `:178` cover building, adding a place through a full load, and memory/disk requirements. Docker and operations guides link to it.

6. **NOT MET — Tests passing in CI; reviewed and merged after Campaign 1.** Tests exist; `run-vm-6005664.txt:8` records 1,274 passing, and `README.md:141` records CI success on `6005664`. Post-Campaign-1 review and merge remain outstanding, explicitly documented at `README.md:345`.

7. **NOT MET — Verifier @ppotnuru.** Completed verifier sign-off is missing; `README.md:346` only records a reviewer request.

**Correctness bugs**

- **P2 — Scaling can overwrite an existing store’s publication pointer.** `scripts/evaluation/scale_nasa_store.py:54` checks only whether the new version directory exists, despite requiring the output store not to exist. Consequently, `--out` can equal `--store`, or identify another existing store; line 86 then overwrites its `current.json` with synthetic benchmark data. Reject an existing output root before creating anything, including paths resolving to the source.

- **P2 — Failed forced rebuild deletes the previously working SQLite store.** `src/mcp/nasa_power_sqlite.py:280` replaces the existing database before publishing the manifest. If manifest renaming fails, lines 285–286 delete both files, losing the previous usable pair and forcing subsequent calls onto the expensive fallback. Preserve and restore the previous pair on publication failure. The test at `tests/unit/test_nasa_power_sqlite.py:196` currently accepts this destructive outcome.

NOT DONE
