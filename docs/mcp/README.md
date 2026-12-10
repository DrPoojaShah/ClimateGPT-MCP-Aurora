# MCP server and validation

The Team Aurora MCP server (`src/mcp/server.py`) gives ClimateGPT seven bounded, read-only tools over validated Global Solar Atlas (GSA) and NASA POWER data. It runs over stdio (default, used in the evaluation campaigns) or Streamable HTTP, and is packaged for Docker. The six data tools build their results from ADR-0002 records (value, units, status, reason, coverage and provenance); the comparison and summary tools return compact forms of them; the discovery tool, `list_available_solar_and_weather_data_sources_and_locations`, returns the sources, places, areas and parameters the others accept.

## Check the delivered server

From the repository root, in the MCP environment (Python 3.12):

```sh
python3.12 -m venv .venv-mcp
.venv-mcp/bin/python -m pip install --require-hashes -r requirements-mcp.txt
.venv-mcp/bin/python -m scripts.mcp_validation.demo
.venv-mcp/bin/python -m scripts.mcp_validation.probe -- .venv-mcp/bin/python -m src.mcp.server
.venv-mcp/bin/python -m pytest tests/mcp -q
```

`demo` starts the server, lists the seven tools and makes four example calls to the two GSA tools (a place, an area mean, a place with no data and a place that is not stored, which is rejected). `probe` checks the protocol handshake against the same server and prints JSON evidence. Neither needs a key, network access or an LLM. NASA POWER tools need a store; see the main README, "Build the NASA POWER store locally".

## Documents in this folder

| Topic | Document |
|---|---|
| Tool set and output | [Bounded tool set (ADR-0003)](../adr/0003-bounded-mcp-tool-set.md), [model-facing tool descriptions (01A-115)](01A-115-model-facing-tool-descriptions.md) |
| GSA tools | [GSA tool description (01A-82)](01A-82-gsa-tool-description.md), [location comparison (01A-146)](01A-146-location-comparison.md), [place-name matching (01A-147)](01A-147-place-name-matching.md) |
| NASA POWER tools | [NASA POWER MCP tool (01A-116)](01A-116-nasa-power-mcp-tool.md), [seasonal cycle and period comparison (01A-128)](01A-128-evidence-aware-analysis.md), [optional SQLite store](nasa-power-sqlite-store.md) |
| Validation | [Source-appropriate access (01A-117)](01A-117-source-access-validation.md), [retrieval-to-decision boundary (01A-129)](01A-129-retrieval-analysis-decision-boundary.md) |
| Deployment | [Docker (01A-213)](01A-213-docker.md), [HTTP transport (01A-214)](01A-214-http-transport.md), [partner deployment guide (01A-205)](../handoff/01A-205-partner-deployment-guide.md) |
| Sprint 2 history | [Initial GSA server (01A-81)](01A-81-initial-gsa-server.md), [tool-name review (01A-113)](01A-113-gsa-tool-name-review.md), [test plan (01A-83)](01A-83-test-plan.md), [architecture validation (01A-94)](architecture-validation.md), and the section below |

## History: Sprint 2 reference harness (01A-83, 01A-94)

In Sprint 2 (September 2026) the team built a local MCP connection and an
independent test harness for 01A-83 and 01A-94, with a minimal reference server
so that validation could run before the data-backed server (01A-81) existed. The
reference server exposes no data tools. The harness is still used: the probe and
`tests/mcp/test_connection.py` check the MCP connection itself.

### Run the demonstration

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

### Show the team server answering tool calls

To see the team's own server answer real tool calls, run the demonstration script in the
MCP environment:

```sh
.venv/bin/python -m scripts.mcp_validation.demo
```

It starts the Aurora server (`src/mcp/server.py`) as a separate process, connects over stdio,
lists the tools it offers and calls them with four inputs: a normal place, an area mean, a
place with no data and a place that is not stored. It changes nothing and needs no key,
network access or LLM.

### Probe the delivered server or another MCP server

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

### Files and responsibilities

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

### Sources

- [Official Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [SDK server concepts](https://py.sdk.modelcontextprotocol.io/servers/)
- [01A-83](https://daencapstone.myjetbrains.com/youtrack/issue/01A-83)
- [01A-94](https://daencapstone.myjetbrains.com/youtrack/issue/01A-94)

Current handoff and scope supersede the historical next-sprint note: see [September 25 architecture update](architecture-validation.md#september-25-update-and-handoff-to-pranavi) and [VM evidence](../../scripts/ci/VM-EVIDENCE.md).
