# 01A-214 - HTTP transport for the MCP server

| | |
|---|---|
| User story | 01A-202 - Finalize and Hand Over the Team Aurora MCP Integration |
| Task | 01A-214 - Add an HTTP Transport to the MCP Server (No Authentication at the MCP Layer) |
| Owner | Bhuvan Sri Sai Damarla |
| Verifier | Pranavi Potnuru |
| Decision | Erasmus.ai partner meeting, 3 November 2026: HTTP for deployment; no authentication at the MCP layer, because authentication is handled in a separate layer |
| Feeds | 01A-213 (Docker packaging), 01A-205 (partner deployment guide), 01A-207 (README) |

## 1. What changed

The Team Aurora MCP server (`src/mcp/server.py`) can now also run over the MCP
Streamable HTTP transport. stdio stays the default and is unchanged: the
evaluation runner, the probes, the tests and the MCP Inspector command in the
README start the server exactly as before.

| | stdio (default) | HTTP |
|---|---|---|
| Start | `python -m src.mcp.server` | `python -m src.mcp.server --transport http`, or `MCP_TRANSPORT=http python -m src.mcp.server` |
| Used by | Evaluation runner (Campaigns 1 and 2), probes, tests, MCP Inspector over stdio | The partner's host; the Docker image of 01A-213 |
| Tools | 7 | The same 7, with the same names, descriptions, input schemas and results |
| Code | unchanged | `src/mcp/http_transport.py`, and `main()` at the end of `src/mcp/server.py` |

`--transport` wins over `MCP_TRANSPORT`. Any other value of either stops the
server with an error and exit code 2.

## 2. Start it

From the repository root, in the MCP environment (`requirements-mcp.txt`
already includes the HTTP server packages, `uvicorn` and `starlette`):

```bash
.venv-mcp/bin/python -m src.mcp.server --transport http
```

It prints the endpoint and keeps running until stopped (Ctrl+C):

```text
Team Aurora MCP server: http://127.0.0.1:8000/mcp (health: /health; no authentication at the MCP layer)
```

The NASA POWER tools read the store named by `NASA_POWER_STORE`, as over
stdio. On the Aurora VM:

```bash
NASA_POWER_STORE=/srv/team-aurora/data/nasa_power_sprint3 \
  .venv-mcp/bin/python -m src.mcp.server --transport http
```

In a container, listen on all interfaces and publish the port:

```bash
MCP_TRANSPORT=http MCP_HTTP_HOST=0.0.0.0 MCP_HTTP_PORT=8000 python -m src.mcp.server
```

## 3. Endpoint and environment variables

| Variable | Default | Meaning |
|---|---|---|
| `MCP_TRANSPORT` | `stdio` | `stdio` or `http` (the `--transport` option wins) |
| `MCP_HTTP_HOST` | `127.0.0.1` | Interface to listen on. Use `0.0.0.0` inside a container |
| `MCP_HTTP_PORT` | `8000` | TCP port, 1 to 65535 |
| `MCP_HTTP_PATH` | `/mcp` | Path of the MCP endpoint. Must start with `/`; cannot be `/` or `/health` |
| `MCP_HTTP_ALLOWED_HOSTS` | not set | Optional comma-separated `Host` header values the endpoint accepts, for example `mcp.example.org,mcp.example.org:*`. When set, any other `Host` gets HTTP 421 (DNS rebinding protection) |
| `NASA_POWER_STORE` | repository default | NASA POWER store, as over stdio |

The settings are checked before the server listens. A wrong value stops it
with exit code 2 and a message such as
`error: MCP_HTTP_PORT must be a whole number, got 'eighty'`.

| URL | Method | What it is |
|---|---|---|
| `http://<host>:<port>/mcp` | POST | MCP endpoint (Streamable HTTP). Each request is answered as JSON and stands alone: the server keeps no session state, so it can run behind a load balancer and be restarted at any time |
| `http://<host>:<port>/health` | GET | Health check. Returns `200` and `{"status": "ok", "server": "Team Aurora Solar and Weather MCP Server", "version": "0.4.0", "transport": "streamable-http", "mcp_path": "/mcp"}`. It reads no data and calls no tool |

Health check from a shell:

```bash
curl -s http://127.0.0.1:8000/health
```

## 4. Authentication and secrets

There is no authentication at the MCP layer, as agreed with Erasmus.ai on
3 November 2026. The partner's gateway in front of the server authenticates
callers and decides who may reach it. Consequences:

- The server needs no key, token, password or other secret, and reads none.
  No file in this change contains one.
- The server listens on `127.0.0.1` unless told otherwise, so a test run on a
  laptop or the VM is not reachable from other machines. On loopback the MCP
  SDK also rejects requests whose `Host` or `Origin` is not local.
- With `MCP_HTTP_HOST=0.0.0.0` anyone who can reach the port can call the tools.
  Expose it only behind the partner's authenticated gateway. Compose publishes
  the container port on `127.0.0.1` by default (`MCP_PUBLISH_ADDR`).
  `MCP_HTTP_ALLOWED_HOSTS` is an extra `Host`-header check, not authentication.
- The tools are read-only: they return stored records and change nothing.

## 5. Check it with the MCP Inspector

Start the server (section 2), then in a second terminal:

```bash
npx @modelcontextprotocol/inspector
```

In the Inspector, choose the transport **Streamable HTTP**, enter the URL
`http://127.0.0.1:8000/mcp`, click **Connect**, then **List Tools**. The seven
tools appear:

- `get_global_solar_atlas_annual_pv_power_potential_at_location`
- `get_global_solar_atlas_annual_pv_power_potential_area_mean`
- `compare_global_solar_atlas_pv_power_potential_between_locations`
- `list_available_solar_and_weather_data_sources_and_locations`
- `get_nasa_power_daily_solar_and_weather_at_location`
- `get_nasa_power_seasonal_cycle_at_location`
- `compare_nasa_power_periods_at_location`

The same check from the command line:

```bash
npx @modelcontextprotocol/inspector --cli http://127.0.0.1:8000/mcp \
  --transport http --method tools/list
```

## 6. Tests

`tests/mcp/test_http_transport.py` (17 tests, no network beyond the local
loopback, run by CI with the other `tests/mcp` tests):

```bash
.venv-mcp/bin/python -m pytest tests/mcp/test_http_transport.py -q
```

| Test | What it shows |
|---|---|
| Settings (10 tests) | Defaults are local and need no secret; host, port, path and allowed hosts come from the environment; a bad port or path is refused, and the server stops before it listens; an unknown transport is refused |
| Health check | `GET /health` returns 200 and the endpoint |
| Seven tools (2 tests) | The HTTP server lists the seven tools, with the current protocol and with the legacy `2025-11-25` protocol that older clients use |
| Same as stdio | The same eight questions (one per tool, plus an unknown place) asked over stdio and over HTTP return identical tool descriptions, input schemas and results, field by field. The NASA POWER tools read a small synthetic store, so the test needs no VM data |
| Custom path | The endpoint works at `MCP_HTTP_PATH=/aurora/mcp` |
| Allowed hosts | With `MCP_HTTP_ALLOWED_HOSTS` set, another `Host` gets 421 and the allowed one is served |
| stdio default | Without `--transport` or `MCP_TRANSPORT` the server still answers over stdio |

Each test starts the server as a real subprocess on a free local port and talks
to it with the official MCP client. The existing stdio tests are unchanged and
still pass.

## 7. Evaluation campaigns

Campaigns 1 and 2 use the frozen stdio set-up and are not affected: the runner
starts `python -m src.mcp.server` over stdio and passes it only its own list of
environment variables, so `MCP_TRANSPORT` never reaches it. The change is
listed in "Changes after the freeze" in
[`docs/evaluation/01A-170/README.md`](../evaluation/01A-170/README.md). At
the team's request it merges on 10 November 2026, so the 01A-213 Docker
image, the deployment guide (01A-205) and the README (01A-207) can build on it;
because the runner never selects HTTP, merging it does not change the
campaign set-up.

## 8. Exit criteria

| Exit criterion | Evidence |
|---|---|
| Starts over HTTP with a documented command, and over stdio exactly as before | Section 2; stdio code path and its tests unchanged; `test_stdio_is_still_the_default` |
| Host, port and path from environment variables; no secret required | Section 3; settings tests |
| MCP Inspector connects to the HTTP endpoint and lists the seven tools | Section 5 (verifier runs it); `test_http_lists_the_seven_tools` |
| Same results over HTTP as over stdio, at least one question per tool | `test_http_and_stdio_give_identical_tools_and_results` |
| Health check shows the server is up | `GET /health`; `test_health_check_reports_the_endpoint` |
| Automated tests added and passing in CI; existing tests still pass | Section 6; `team-aurora/local-ci` on the pull request |
| Documented in `docs/mcp/` | This file |
| Listed in "Changes after the freeze"; not used by the campaign runs | Section 7 |
| No key, token or secret in any file | Section 4 |
| Pull request reviewed and merged | Pull request |
