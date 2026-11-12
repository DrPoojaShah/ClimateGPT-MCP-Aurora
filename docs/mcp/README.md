# Local MCP foundation — Matt's validation work

This delivers a real local MCP connection and independent test harness for
01A-83/01A-94. It includes a minimal reference server to make validation runnable
before the team server arrives. Pranavi retains ownership of 01A-81's production
server. No GSA or NASA POWER tools are implemented here.

Current Sprint 2 scope includes a real GSA-backed tool (01A-81), response tests
(01A-83) and implementation/architecture validation (01A-94). The September 23
local-first discussion justified starting with a reference harness; it does not
defer those current acceptance criteria to another sprint.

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

## Show the team server answering tool calls

To see the team's own server answer real tool calls, run the demonstration script in the
MCP environment:

```sh
.venv/bin/python -m scripts.mcp_validation.demo
```

It starts the Aurora server (`src/mcp/server.py`) as a separate process, connects over stdio,
lists the tools it offers and calls them with four inputs: a normal place, an area mean, a
place with no data and a place that is not stored. It changes nothing and needs no key,
network access or LLM.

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
SDK subprocess cleanup can add roughly 2–4 seconds after the timeout; the
wall-clock budget must include cleanup. An empty discovery result is not evidence
that the real GSA data-access tool has been implemented.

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
existing GSA application environment. The VM runner installs the hash-locked
`requirements-mcp.txt` from its reviewed offline bundle into a separate MCP venv
and executes `tests/mcp`. Unit tests run in the separate application environment;
`scripts/mcp_validation` joins fatal-error lint and Black checks.

Historical execution evidence must be attributed to its host and exact commit:

| Host / date | Evidence | Scope |
|---|---|---|
| PC, September 23 EDT | Release `20260924T024425Z`; 17 runner regressions; [PC record](evidence/ci-validation.md) | Corrected reference archive: 6 unit + 6 MCP tests |
| GMU VM, September 25 UTC | Release `20260925T170545Z`; 20 runner regressions; [VM record](../../scripts/ci/VM-EVIDENCE.md) | PR20 `6756f19`, successful at 17:13:57Z |

The infrastructure originally proposed in PR22 reached main through merged
[PR28](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/28)
at `527227a`; PR22 is historical/superseded. Neither historical result proves
execution of the latest PR20 head. GitHub Actions remains disabled; check the
current head's `team-aurora/local-ci` status separately. This validates the
reference connection harness, not real GSA tools or ClimateGPT integration.
[01A-95](https://daencapstone.myjetbrains.com/youtrack/issue/01A-95) tracks real
server/tool CI acceptance after the implementation handoff.

## Sources

- [Official Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [SDK server concepts](https://py.sdk.modelcontextprotocol.io/servers/)
- [01A-83](https://daencapstone.myjetbrains.com/youtrack/issue/01A-83)
- [01A-94](https://daencapstone.myjetbrains.com/youtrack/issue/01A-94)

Current handoff and scope supersede the historical next-sprint note: see [September 25 architecture update](architecture-validation.md#september-25-update-and-handoff-to-pranavi) and [VM evidence](../../scripts/ci/VM-EVIDENCE.md).
