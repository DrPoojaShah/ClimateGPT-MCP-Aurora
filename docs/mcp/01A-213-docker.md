# 01A-213 - Docker packaging of the MCP server and the test harness

| | |
|---|---|
| User story | 01A-202 - Finalize and Hand Over the Team Aurora MCP Integration |
| Task | 01A-213 - Package the MCP Servers and Test Harness with Docker |
| Depends on | 01A-214 (HTTP transport) |
| Feeds | 01A-205 (partner deployment guide), 01A-207 (README) |

## 1. What is in the package

| File | Purpose |
|---|---|
| `docker/mcp/Dockerfile` | Two targets: `server` (the MCP server over HTTP) and `harness` (the server plus the evaluation runner and the tests) |
| `docker-compose.mcp.yml` | Starts the server, and runs the harness on request |
| `.dockerignore` | Keeps evidence, notebooks, raw data and secrets out of the image |

There is one MCP server process with seven tools. Both targets use the
hash-locked `requirements-mcp.txt` (Python 3.12), installed with
`pip install --require-hashes`, so the image contains exactly the tested
packages.

## 2. What is in the image, and what is not

**In the image:** the server code, the pilot place roster, and the **GSA records** (the validated, hash-pinned snapshot of the 01A-78 release, `tests/fixtures/mcp/gsa_pvout_records_snapshot.json`, with its manifest). To serve other GSA records, mount a records JSON and set `GSA_RECORDS_PATH`.

**Not in the image:**

- **The NASA POWER store.** It is large and is published separately. Mount it
  read-only (below). It is mounted at the default path on purpose: setting
  `NASA_POWER_STORE` changes how the place list is read.
- **The Climate GPT key.** It is passed when the harness runs and is never
  written into an image or a file in the repository.
- **Evaluation evidence** (`docs/evaluation`, `docs/eda`).

## 3. Run the server

**Prerequisite: Docker access** (your account in the `docker` group, or run every `docker` command below with `sudo`). On the Aurora VM no team account is in the `docker` group, so use `sudo` and pass the variables through it, for example `sudo NASA_POWER_STORE_DIR=... MCP_DATA_GID=1008 docker compose ...`. Giving a team account permanent Docker access is a decision for the VM administrator.

From the repository root, with the store folder of this machine (on the Aurora
VM: `/srv/team-aurora/data/nasa_power_sprint3`):

```bash
export NASA_POWER_STORE_DIR=/srv/team-aurora/data/nasa_power_sprint3
export MCP_DATA_GID=1008      # group id that may read the store (see below)
docker compose -f docker-compose.mcp.yml up -d --build mcp-server
curl http://127.0.0.1:8000/health
```

The MCP endpoint is `http://<host>:8000/mcp`; the health check is `/health`;
there is no authentication at the MCP layer (partner decision, 3 November 2026).
Optional settings (see `docs/mcp/01A-214-http-transport.md`):
`MCP_HTTP_ALLOWED_HOSTS`, `MCP_PUBLISH_PORT` to publish another host port, and
`MCP_PUBLISH_ADDR` (default `127.0.0.1`) to publish on another interface, only
behind the partner's authenticated gateway.

Optional: `NASA_POWER_SQLITE=on` makes every tool read its data (NASA POWER,
Global Solar Atlas, place lists) from the SQLite file built for the current
version, which keeps start-up time and memory flat as places are added. It is off by default. See
`docs/mcp/nasa-power-sqlite-store.md` (build the file, add a place, memory and
disk).

The container runs as a non-root user (uid 10001). It can read the store only
if the store's group is added to it: set `MCP_DATA_GID` to the group id of the
store folder (`stat -c %g <folder>`). On the Aurora VM the store belongs to
group `aurora-data`, gid 1008. The store's own permissions are not changed.

Stop it with `docker compose -f docker-compose.mcp.yml down`. Two people on the same machine can run separate stacks at the same time: use a different project name and host port for each, for example `docker compose -p myname -f docker-compose.mcp.yml up -d` with `MCP_PUBLISH_PORT=8101`.

## 4. Run the harness

```bash
export NASA_POWER_STORE_DIR=/srv/team-aurora/data/nasa_power_sprint3
export MCP_DATA_GID=1008
mkdir -p out && sudo chown 10001 out        # once: the container runs as uid 10001
docker compose -f docker-compose.mcp.yml --profile harness run --rm --entrypoint sh harness \
  -c 'touch /app/out/.write-test && rm /app/out/.write-test' && echo "out is writable"
read -rs CLIMATEGPT_TEAM_A_KEY && export CLIMATEGPT_TEAM_A_KEY   # paste the key; not shown, not in history
docker compose -f docker-compose.mcp.yml --profile harness run --rm harness \
  --mode mcp --only Q01 --out /app/out/smoke.json
```

Results are written to `./out`, which must be writable by uid 10001 before the first run (the
runner writes the result only after the model has answered). The harness starts the server itself over stdio
inside its container, as the evaluation campaigns do. To run the tests in the
harness image:

```bash
docker compose -f docker-compose.mcp.yml --profile harness run --rm \
  --entrypoint python harness -m pytest tests/mcp -q
```

## 5. Smoke test over HTTP

With the NASA store variables set as in section 3, one command starts the server container (if it is not
running), waits until it is healthy, and tests it from the harness container over HTTP:

```bash
docker compose -f docker-compose.mcp.yml --profile harness run --rm --entrypoint python harness \
  -m scripts.mcp_validation.http_smoke --url http://mcp-server:8000/mcp
```

It checks that the seven tools are listed, calls every tool once, starts the same server over stdio inside
the harness container, and compares tool names, schemas and every result between HTTP and stdio. It prints
`PASS` or `FAIL` per check and exits 0 only when everything matches. The sample calls are the first call of
each tool in the before sample (`docs/evaluation/01A-223`).

## 6. Checks

| Check | Expected |
|---|---|
| `docker compose -f docker-compose.mcp.yml --profile harness build` | Both images build (without `--profile harness`, only the server image) |
| `docker compose -f docker-compose.mcp.yml ps` after `up -d` | the `mcp-server` service shows `healthy` |
| `curl http://127.0.0.1:8000/health` | HTTP 200 |
| Smoke test (section 5) | Four `PASS` lines: seven tools listed, all calls succeed, schemas equal, results equal over HTTP and stdio |
| Harness `--help` | Prints the runner options |
| Tests in the harness | Pass |
| `docker history team-aurora-mcp-server` and `grep -r CLIMATEGPT` in the image | No key anywhere |

## 7. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Compose stops with "Set NASA_POWER_STORE_DIR" | Export the variable (section 3) |
| `permission denied ... /var/run/docker.sock` | Your account has no Docker access: run the commands with `sudo` (section 3) |
| `ls: cannot open directory ... Permission denied` inside the container, or the tools answer "store could not be read" | The container user cannot read the store. Set `MCP_DATA_GID` to the group id of the folder (`stat -c %g <folder>`), then `up -d` again. Also check that the folder contains `current.json` |
| `curl` is refused | The container is still starting (wait 20 s), or the host port is in use: set `MCP_PUBLISH_PORT` |
| HTTP 421 from `/mcp` | `MCP_HTTP_ALLOWED_HOSTS` is set and does not contain the Host you used |

## 8. Exit criteria of card 01A-213

| Criterion | Where |
|---|---|
| Server image builds from a clean checkout; starts over HTTP; the seven tools are listed through an HTTP MCP client | `docker/mcp/Dockerfile`; smoke test, check 1 |
| The harness smoke-tests the server container over HTTP | Section 5 |
| Configuration only through environment variables; no keys in images or files | Compose file (the key is passed at run time); section 2 |
| HTTP host, port and path through environment variables; health check | `docs/mcp/01A-214-http-transport.md`; `/health`; image `HEALTHCHECK` |
| The seven tools return the same results over HTTP as over stdio | Smoke test, checks 3 and 4 |
| GSA records and NASA store supplied by a documented volume, version recorded | Section 3. Data versions: see below |
| Unused template services removed | `docker/README.md` |
| A team member other than the author builds and runs both containers from this page | To be done by the verifier |

**Data versions recorded for this package.** GSA: `gsa-v2.2.68-2026-05-06` (source version v2.2.68). NASA POWER store: `nasa-power-daily-20261027-r20261030T061501236256Z` (the `dataset_version` in `current.json` of the mounted store).
