# Clean-main Docker validation

Tested a fresh clone of `main` at commit `e89710b3b5175d403ed556e2575086bb3068f006`.
Environment: Aurora VM, Docker 29.1.3, Docker Compose 2.40.3.

The image built successfully. The server health endpoint returned status `ok`.
The HTTP smoke check passed: seven tools listed, seven sample calls succeeded,
and tool names, descriptions, schemas, and results matched stdio.

An existing Team Aurora container occupied host port 8000. It was stopped for
the clean-clone check and restarted after the temporary Compose project was removed.


## Evidence provenance

The Docker logs (environment.log, compose-build.log, compose-up-success.log, health-check.log, http-smoke.log, and compose-ps.log) document the clean clone of main at e89710b3b5175d403ed556e2575086bb3068f006. The environment log shows the task branch because that branch was created from this commit before the log was captured; the source code under test was still the clean-main commit. The later mcp-probe.log records task-branch commit b1975a5b236a6db1ed98028b297338e8d9081116, which added evidence files only. The other test and validation logs were captured from the task branch; no application code changed from the clean-main commit in those evidence-only commits.

The README's docker compose up -d --build mcp-server command combines image build and service startup. This validation ran docker compose build followed by docker compose up -d --force-recreate mcp-server; it builds the same image from the same Dockerfile and then recreates the service from that image, so it verifies the same build-and-start behavior.

The saved pre-commit.log was run with Python 3.14.4, because Python 3.12 was not installed on the Aurora VM. It is evidence of a passing pre-commit run, but it does not satisfy the requested Python 3.12 environment check.

Setup and commands used:

```sh
export NASA_POWER_STORE_DIR=/srv/team-aurora/data/nasa_power_sprint3
export MCP_DATA_GID="$(stat -c %g "$NASA_POWER_STORE_DIR")"

sudo env NASA_POWER_STORE_DIR="$NASA_POWER_STORE_DIR" MCP_DATA_GID="$MCP_DATA_GID" \
  docker compose -f docker-compose.mcp.yml build

sudo env NASA_POWER_STORE_DIR="$NASA_POWER_STORE_DIR" MCP_DATA_GID="$MCP_DATA_GID" \
  docker compose -f docker-compose.mcp.yml up -d --force-recreate mcp-server

curl -fsS http://127.0.0.1:8000/health

sudo env NASA_POWER_STORE_DIR="$NASA_POWER_STORE_DIR" MCP_DATA_GID="$MCP_DATA_GID" \
  docker compose --profile harness -f docker-compose.mcp.yml run --rm --no-deps \
  --entrypoint python harness \
  -m scripts.mcp_validation.http_smoke --url http://mcp-server:8000/mcp

sudo env NASA_POWER_STORE_DIR="$NASA_POWER_STORE_DIR" MCP_DATA_GID="$MCP_DATA_GID" \
  docker compose --profile harness -f docker-compose.mcp.yml ps -a

sudo env NASA_POWER_STORE_DIR="$NASA_POWER_STORE_DIR" MCP_DATA_GID="$MCP_DATA_GID" \
  docker compose -f docker-compose.mcp.yml down --timeout 10

Baseline smoke: not run because `CLIMATEGPT_TEAM_A_KEY` was unavailable; no model request was sent.
