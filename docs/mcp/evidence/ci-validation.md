# PC CI validation - September 23, 2026 EDT

- Formatting correction: `a468ed03b230` (PR #20). Both inherited preprocessing files retain identical Python ASTs.
- CI implementation: `3a26206` on `01A-94-enable-mcp-ci`, [PR #22](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/22), stacked on PR #9.
- Deployed release: `20260924T024425Z`.
- Immutable image: `sha256:defd8057f0da8afcc9149c0ae24d87fb1cca7373acf8dc7b0479c41bffc7418f`.
- Reviewed MCP lock SHA-256: `e21978fc1365ab34dc68996438e71bc2e5c28e18e75ecabac9e602db3b551ac6`, identical to this branch's requirements-mcp.txt.
- Runner regression suite: **17 passed**, including actual MCP client/server success, deliberate MCP assertion failure, missing lock and incorrect hash; existing container isolation and timeout tests passed.
- Exact PR #20 code archive in candidate image: fatal-error lint passed; Black passed (20 files); **6 unit tests passed and 6 MCP tests passed**. One expected legacy-ping deprecation warning.
- The six MCP tests cover current and legacy connections, missing tool rejection, crashed server, timeout/child cleanup, and replacement of stale success output after CLI failure.

The scheduled controller's cleanup interrupted the first standalone validation attempt. With its timer paused and no active controller, the same image and archive passed. The timer was restored after atomic deployment. No container isolation settings or controller credential handling were changed.

Live PR status is posted by the controller against each exact head SHA; saved candidate evidence is not a substitute for checking the current head. The reference server remains empty of GSA/NASA tools.
