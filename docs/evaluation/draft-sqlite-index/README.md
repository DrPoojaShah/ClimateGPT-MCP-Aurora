Draft card (not yet on YouTrack): Move the NASA POWER Store Index to SQLite So the MCP Server Scales. Do not merge until Campaign 1 (01A-171) is complete.

## Summary
Implement an opt-in SQLite store with exact in-memory index parity. No model requests.

## Files
Implementation, tests, and evidence will be tracked on this branch.

## Exit criteria
- [ ] SQLite store builder added: one `.sqlite` file per published store version, with an index on (place, parameter, date), built from the existing CSV, with row counts and a checksum recorded
- [ ] NASA POWER tools read from SQLite (read-only) behind a setting, with the current in-memory index kept as a fallback; a new store version is picked up without a restart
- [ ] Replay shows identical results: every stored NASA POWER call (01A-219 replay set) returns the same `isError` and structured content from SQLite as from the current index
- [ ] Benchmark on the Aurora VM, same method as 01A-219 §5: cold start, warm call time, peak memory, and the same three numbers on a store scaled to at least 10× the places, reported against the in-memory index
- [ ] Partner documentation updated: how to build the SQLite file, how to add a place, and the memory and disk needed
- [ ] Unit tests added and passing in CI; pull request reviewed and merged after Campaign 1
- [ ] Verifier: @ppotnuru

## Verification
Pending implementation and executed local/VM checks.
