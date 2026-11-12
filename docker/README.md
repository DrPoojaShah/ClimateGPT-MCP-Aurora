# docker/

| Folder | Status |
|---|---|
| `mcp/` | **Used.** The Dockerfile for the Team Aurora MCP server and the test harness (01A-213). Compose file: `docker-compose.mcp.yml` in the repository root. |
| `app/`, `database/`, `nginx/` | **Not used.** Kept from the course template (Flask app, PostgreSQL, Redis, nginx), together with `docker-compose.yml`. The project has no Flask application, database or reverse proxy. |

See [`docs/mcp/01A-213-docker.md`](../docs/mcp/01A-213-docker.md).
