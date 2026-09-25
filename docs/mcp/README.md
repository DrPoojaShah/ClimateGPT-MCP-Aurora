# Local MCP foundation — Matt's validation work

This delivers a real local MCP connection and independent test harness for
01A-83/01A-94. It includes a minimal reference server to make validation runnable
before the team server arrives. Pranavi retains ownership of 01A-81's production
server. No GSA or NASA POWER tools are implemented here.

Matt clarified on September 23, 2026: the professor permits running locally first,
then moving to the machine; the partner wants MCP infrastructure now and data
tools next sprint. This record reflects that reported direction, not a formal
change to YouTrack acceptance criteria.

## Run the demonstration

From the repository root, with Python 3.12 installed:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-mcp.txt
.venv/bin/python -m scripts.mcp_validation.probe
.venv/bin/python -m scripts.mcp_validation.probe --mode legacy
.venv/bin/python -m pytest tests/mcp -q
```

On Windows, use `.venv\Scripts\python.exe` instead of `.venv/bin/python`.
The recorded test platform is macOS/Python 3.12; Windows is not yet verified.
The process-liveness assertion in the timeout test targets POSIX systems.

The probe starts the reference server as a separate process, connects over stdio,
negotiates capabilities, discovers its empty tool list, then closes it. It prints
JSON with `status: passed` and exits zero. It does not leave a background server
running. No datasets, API keys, paid services, or LLM are required.

The current protocol mode negotiates `2026-07-28`. Legacy mode negotiates
`2025-11-25` and tests initialization/ping. The SDK emits an expected ping
deprecation warning in legacy mode; modern MCP does not use ping.

Optional machine-readable evidence (also written on failure, exit code 1):

```sh
.venv/bin/python -m scripts.mcp_validation.probe --output logs/mcp-local.json
```

## Validate the team server when ready

Supply its actual executable and argument list after `--`, for example:

```sh
.venv/bin/python -m scripts.mcp_validation.probe --timeout 20 -- /absolute/path/to/python /absolute/path/to/team_server.py
```

Only launch trusted local code. Commands run directly, without a shell; paths
with spaces must be quoted. The child's working directory is this repository.
The SDK passes its minimal default environment, not the whole parent environment.
Future data-path/credential configuration needs an explicit design.

The default reference run asserts that zero tools are exposed. Custom commands
report discovered tool names without invoking them; `--expect-empty` explicitly
requires an empty list. This is connection validation, not data correctness or
approval of arbitrary discovered tools. The probe has a timeout (15 seconds by
default, maximum 120) and bounded pagination. Startup failures, timeouts and
protocol failures return a failing result, never an invented solar value.

## Files and responsibilities

| File | Purpose |
|---|---|
| `scripts/mcp_validation/reference_server.py` | Minimal independent reference fixture using the official SDK |
| `scripts/mcp_validation/probe.py` | Reusable external stdio client and JSON evidence command |
| `tests/mcp/test_connection.py` | Real-process connection, rejection, failure and cleanup tests |
| `requirements-mcp.in` | Direct SDK/test versions |
| `requirements-mcp.txt` | Hash-locked Python 3.12 dependencies |
| `docs/mcp/architecture-validation.md` | What works, what remains, and later machine handoff |

The dedicated requirements keep this validation environment separate from the
existing GSA application environment. The VM runner now installs
`requirements-mcp.txt` with hash verification from its reviewed offline bundle
into a separate MCP virtual environment and runs **all six `tests/mcp` checks**.
It also runs the existing six `tests/unit` checks and includes
`scripts/mcp_validation` in fatal-error lint and Black checks.

The runner update is tracked in [PR #22](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/22).
The exact branch archive passed both suites in the candidate image before
release `20260924T024425Z` was deployed. All 17 runner regression tests passed,
including intentional MCP failure and dependency-hash rejection. See
[evidence/ci-validation.md](evidence/ci-validation.md). GitHub Actions remains
disabled; the active VM status is `team-aurora/local-ci`. This certifies the
reference connection harness, not production GSA tools or partner integration.

## Sources

- [Official Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [SDK server concepts](https://py.sdk.modelcontextprotocol.io/servers/)
- [01A-83](https://daencapstone.myjetbrains.com/youtrack/issue/01A-83)
- [01A-94](https://daencapstone.myjetbrains.com/youtrack/issue/01A-94)

Current handoff and scope supersede the historical next-sprint note: see [September 25 architecture update](architecture-validation.md#september-25-update-and-handoff-to-pranavi) and [VM evidence](../../scripts/ci/VM-EVIDENCE.md).
