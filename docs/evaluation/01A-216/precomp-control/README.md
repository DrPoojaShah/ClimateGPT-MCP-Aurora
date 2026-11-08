# 01A-216 pre-compaction control

Control commit: `802b34e745688f13b4e81da2d4c0f3dce455c95d`

This is the parent of the first compaction commit (`d41fc23`), so it is a
true pre-compaction control.

Run conditions:

- mode: MCP
- repeats: 3
- pause: 2 seconds
- serial, one request at a time
- tracked files clean: true
- endpoint errors: 0

Results:

| Question | Pre-compaction control | Final compact rerun | Interpretation |
|---|---:|---:|---|
| B024 | 3/3 answer, 3/3 tool | 2/3 answer, 3/3 tool | answer regression observed |
| B130 | 0/3 answer, 0/3 tool | 2/3 answer, 2/3 tool | improvement versus pre-compaction |

The control therefore does not support treating both questions as generic
model-loop variability. B024 shows a measurable answer-level regression in
this control comparison. B130 improves relative to the pre-compaction control.
