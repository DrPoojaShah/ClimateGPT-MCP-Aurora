# 01A-205 - Partner deployment guide: Team Aurora MCP server and test harness

> **Status: draft for review (14 November 2026).** Sections 1-13 and 15 are
> complete for review. Sections 12 and 14 will be aligned with the final
> report after submission. The clean set-up check was done from this page
> alone by a team member other than the author (section 16).

| | |
|---|---|
| User story | 01A-202 - Finalize and Hand Over the Team Aurora MCP Integration |
| Task | 01A-205 - Write the Partner Deployment Guide for the Docker-Packaged MCP Servers and Test Harness |
| Verifier | Pooja Jitendra Shah |
| Builds on | 01A-213 (Docker packaging), 01A-214 (HTTP transport), 01A-206 (data jobs), 01A-211 and 01A-220 (request logging and token gate), 01A-171 (Campaign 1 token profile) |
| Waits on | Report Section 6.4 for section 14 |

## 1. What you get

Erasmus.ai hosts the system itself (partner decision, 28 October 2026). The
deliverable is this GitHub repository: the MCP server and the test harness
packaged with Docker, and this guide to build, configure and run them. The MCP
server is the priority.

| Part | What it is | Image |
|---|---|---|
| MCP server | One process with seven read-only tools over Global Solar Atlas (GSA) and NASA POWER data, served over MCP Streamable HTTP | `team-aurora-mcp-server` |
| Test harness | The evaluation runner that sends questions to ClimateGPT with the tools, plus the automated tests | `team-aurora-mcp-harness` |
| Data jobs | The NASA POWER update job and the GSA update check (section 9) | Run from a repository checkout |

How the parts connect:

```text
MCP host (for example ClimateGPT with an MCP client)
   |  HTTP POST /mcp
   v
Partner gateway  -- authenticates callers (outside the MCP layer)
   |
   v
MCP server container (port 8000)
   |-- GSA records: packaged in the image
   '-- NASA POWER store: folder on the host, mounted read-only
```

## 2. Requirements and set-up

- Linux host with Docker Engine and the Compose v2 plugin
  (`docker compose version` works). The images are built from
  `python:3.12-slim`.
- An account that can run Docker: a member of the `docker` group, or every
  `docker` command run with `sudo`. With `sudo`, pass the variables through it
  on **every** Compose command, including `ps`, `logs` and `down`, because
  `sudo` does not keep your shell's variables, and Compose stops with
  "Set NASA_POWER_STORE_DIR" without them. For example:
  `sudo NASA_POWER_STORE_DIR="$NASA_POWER_STORE_DIR" MCP_DATA_GID="$MCP_DATA_GID" docker compose -f docker-compose.mcp.yml ps`.
- A checkout of this repository. The repository is private, so the account
  needs read access on GitHub: clone over SSH with a key added to that
  account, or over HTTPS with a personal access token as the password.

  ```bash
  git clone git@github.com:GMU-DAEN-Program/202670-001-Team-Aurora.git
  # or: git clone https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora.git
  cd 202670-001-Team-Aurora
  ```

- The NASA POWER store folder (section 5).
- For the test harness only: a ClimateGPT API key, typed in the shell at run
  time.
- Disk: the NASA POWER store is about 270 MB per version, and the update job
  keeps the last five versions, so allow at least 1.5 GB for the store, plus
  space for the two images.

All commands below run from the repository root.

## 3. Build the images

Compose needs the store folder set before any command, including `build`
(section 5.2 explains where the store comes from):

```bash
export NASA_POWER_STORE_DIR=/path/to/nasa_power_sprint3
export MCP_DATA_GID=$(stat -c %g "$NASA_POWER_STORE_DIR")
docker compose -f docker-compose.mcp.yml --profile harness build
```

With `--profile harness` this builds both images from `docker/mcp/Dockerfile`; without it, only the server image (about 50 seconds for
the server image on the Aurora VM). The warning "Docker Compose is configured
to build using Bake, but buildx isn't installed" is harmless and can be
ignored: the build still completes. To build only the server
without Compose:

```bash
docker build -f docker/mcp/Dockerfile --target server  -t team-aurora-mcp-server .
docker build -f docker/mcp/Dockerfile --target harness -t team-aurora-mcp-harness .
```

What the build does:

- Installs the hash-locked packages of `requirements-mcp.txt` with
  `pip install --require-hashes`, so the image holds exactly the versions the
  team tested.
- Copies the server code, the place list and the GSA records into the image.
  The NASA POWER store and any key are **not** copied (`.dockerignore` also
  keeps evidence, notebooks, raw data and secrets out).
- Runs the server as a non-root user (uid 10001), and adds a health check that
  calls `/health` every 30 seconds.

## 4. Configuration

Everything is set through environment variables. **Keys are supplied at run
time only: no key is in an image, a Compose file or this guide.** The server
itself needs no key.

### 4.1 MCP server

| Variable | Default | Meaning |
|---|---|---|
| `MCP_TRANSPORT` | `http` in the image (`stdio` outside it) | `http` or `stdio` |
| `MCP_HTTP_HOST` | `0.0.0.0` in the image (`127.0.0.1` outside it) | Interface to listen on |
| `MCP_HTTP_PORT` | `8000` | Port inside the container (1-65535) |
| `MCP_HTTP_PATH` | `/mcp` | Path of the MCP endpoint; must start with `/`, cannot be `/` or `/health` |
| `MCP_HTTP_ALLOWED_HOSTS` | not set | Comma-separated `Host` header values the endpoint accepts, for example `mcp.example.org,mcp.example.org:*`. Any other `Host` gets HTTP 421 |
| `NASA_POWER_SQLITE` | off | `on`: every tool reads the SQLite file built for the current store version (`docs/mcp/nasa-power-sqlite-store.md`) |
| `GSA_RECORDS_PATH` | packaged records | Path of another GSA records JSON, mounted into the container |

A wrong value stops the server before it listens, with exit code 2 and a
message that names the variable, for example
`error: MCP_HTTP_PORT must be a whole number, got 'eighty'`.

### 4.2 Compose (host side)

| Variable | Default | Meaning |
|---|---|---|
| `NASA_POWER_STORE_DIR` | required | Folder of the NASA POWER store on the host |
| `MCP_DATA_GID` | `10001` | Group id that may read that folder (`stat -c %g <folder>`) |
| `MCP_PUBLISH_PORT` | `8000` | Host port the server is published on |
| `MCP_PUBLISH_ADDR` | `127.0.0.1` | Host interface the port is published on. Change it (for example to `0.0.0.0` or an internal address) only when the authenticated gateway reaches the server from another host |

### 4.3 Test harness

| Variable | Default | Meaning |
|---|---|---|
| `CLIMATEGPT_TEAM_A_KEY` | none | ClimateGPT API key. Compose passes it from your shell; it is never written to a file |
| `CLIMATEGPT_BASE_URL` | `https://models.climategpt.app/v1` | ClimateGPT endpoint |
| `CLIMATEGPT_MODEL` | `climategpt4-moe36-int4` | Model |
| `OPENROUTER_API_KEY` | none | Only for `--compare` runs against the comparison models |

The runner accepts only the endpoint and model above and stops with
"Only the authorized ClimateGPT endpoint is permitted" or "Unexpected model"
otherwise (`scripts/integration/climategpt_mcp_nl.py`). Running the harness
against another ClimateGPT deployment therefore needs a code change; this is an
open point (section 15).

## 5. Supply the data

### 5.1 GSA records

The image contains the validated, hash-pinned GSA records of release
`gsa-v2.2.68-2026-05-06` (`tests/fixtures/mcp/gsa_pvout_records_snapshot.json`,
with `docs/provenance/gsa_manifest.json`). Nothing else is needed. To serve
other records, mount a records JSON into the container and set
`GSA_RECORDS_PATH` to its path inside the container.

### 5.2 NASA POWER store

The store is not in the image. It is a folder with `current.json` (which names
the current version and its checksum) and `versions/<version>/`. Get one in
either of two ways:

1. **Copy the team's final archive.** At the end of the project the team
   archives the last validated version and the Campaign 1 version
   (`nasa-power-daily-20261027-r20261030T061501236256Z`, as recorded in
   `docs/evaluation/01A-171/RUN-LOG.md`; the Campaign 2 evidence of
   14 November in `docs/evaluation/01A-174/evidence/campaign2/` uses the same
   version), with `SHA256SUMS`, to
   the team's SharePoint Data folder (`Data > nasa-power > final`;
   `docs/updates/01A-206-data-jobs-operations.md` section 5.3). Unpack it and
   check the checksums with `sha256sum -c SHA256SUMS`.
2. **Build your own** with the NASA POWER update job (section 9.1). The first
   run into an empty folder needs `--initial-start YYYYMMDD`.

Then point Compose at the folder and give the container read access:

```bash
export NASA_POWER_STORE_DIR=/path/to/nasa_power_sprint3
export MCP_DATA_GID=$(stat -c %g "$NASA_POWER_STORE_DIR")
```

The folder is mounted read-only at `/app/data/processed/nasa_power_sprint3`,
the server's default path. Its own permissions are not changed. Record the
`dataset_version` in `current.json` with any results you report.

## 6. Run the MCP server over HTTP

```bash
docker compose -f docker-compose.mcp.yml up -d mcp-server
docker compose -f docker-compose.mcp.yml ps         # mcp-server: healthy
curl -s http://127.0.0.1:8000/health
```

`/health` returns HTTP 200 and
`{"status": "ok", "server": "Team Aurora Solar and Weather MCP Server", "version": "0.4.0", "transport": "streamable-http", "mcp_path": "/mcp"}`.
It reads no data and calls no tool.

| URL | Method | What it is |
|---|---|---|
| `http://<host>:<port>/mcp` | POST | MCP endpoint (Streamable HTTP). Every request is answered as JSON and stands alone: the server keeps no session state, so it can sit behind a load balancer and be restarted at any time |
| `http://<host>:<port>/health` | GET | Health check |

**Authentication.** There is no authentication at the MCP layer (partner
decision, 3 November 2026). Authentication is handled by a separate layer in
front of the server. Inside the container the server listens on `0.0.0.0`, and
anyone who can reach the published port can call the tools. Compose therefore
publishes the port on `127.0.0.1` only (`MCP_PUBLISH_ADDR`); expose it more
widely only so that the authenticated gateway can reach it, never directly to
users. `MCP_HTTP_ALLOWED_HOSTS` is an extra check on the `Host` header, not
authentication. The tools are read-only: they return stored records and change
nothing.

Stop the server with `docker compose -f docker-compose.mcp.yml down`. To run a
second stack on the same machine, give it its own project name and port:
`MCP_PUBLISH_PORT=8101 docker compose -p second -f docker-compose.mcp.yml up -d mcp-server`.

## 7. Connect an MCP host

Any MCP host that supports the Streamable HTTP transport connects to
`http://<host>:<port>/mcp`. Three ways to check the connection:

**MCP Inspector** (needs Node.js 22):

```bash
npx @modelcontextprotocol/inspector
```

Choose the transport **Streamable HTTP**, enter `http://127.0.0.1:8000/mcp`,
press **Connect**, then **List Tools**: the seven tools of section 8 appear.

**Smoke test from the harness container** (no key needed):

```bash
docker compose -f docker-compose.mcp.yml --profile harness run --rm \
  --entrypoint python harness \
  -m scripts.mcp_validation.http_smoke --url http://mcp-server:8000/mcp
```

It lists the tools, calls every tool once, starts the same server over stdio
inside the harness container and compares names, schemas and results. It
prints four `PASS` lines and exits 0 only when everything matches.

**Sample call** (in the Inspector, or any MCP host). Call
`get_nasa_power_daily_solar_and_weather_at_location` with:

```json
{"place": "Harrisonburg, VA", "parameters": ["precipitation"],
 "start_date": "2018-05-10", "end_date": "2018-05-10"}
```

Expected: one record with status `available`, value `2.91`, unit `mm/day`.
This is question B097 of the question bank
(`docs/testing/01A-151-question-generation/question_bank.csv`), "How much rain
fell in Harrisonburg on 10 May 2018?", and the same question asked through the
test harness (section 10) should give 2.91 mm.

**The evaluation runner** does not use the HTTP endpoint: it starts its own
server over stdio inside the harness container (section 10).

## 8. The seven tools and their limits

Rules for all tools:

- They answer only for the prepared places: 26 places for NASA POWER
  (10 Virginia cities and 16 use-case cities,
  `docs/updates/01A-109-nasa-power-sprint3-configuration.md` section 3), and
  the prepared places and areas for GSA. The list tool returns them.
- They read stored data only: no live NASA API calls, no forecasts, no
  current generation, no arbitrary coordinates.
- A value that is missing stays `unavailable` with a null value and a reason;
  a request outside the scope is `unsupported`. Neither is guessed.
- Every record carries its source, `dataset_version` and data basis, so an
  answer can be traced to a release.

| Tool | Source | Returns and limits |
|---|---|---|
| `list_available_solar_and_weather_data_sources_and_locations` | Both | Sources, places, parameters, units, availability, licence and limitations |
| `get_global_solar_atlas_annual_pv_power_potential_at_location` | GSA | Annual PV power potential (PVOUT, kWh/kWp/day) at one prepared place; a long-term average, not one year |
| `get_global_solar_atlas_annual_pv_power_potential_area_mean` | GSA | Mean PVOUT over a prepared area, with its coverage (cells without data are not counted as zero) |
| `compare_global_solar_atlas_pv_power_potential_between_locations` | GSA | PVOUT at two prepared places and their difference |
| `get_nasa_power_daily_solar_and_weather_at_location` | NASA POWER | Stored daily values at one place: 1 to 3 parameters, at most 31 days; hourly and monthly requests are `unsupported` |
| `get_nasa_power_seasonal_cycle_at_location` | NASA POWER | Twelve monthly means of one parameter over whole calendar years (at most 30), with the highest and lowest month. Each month needs at least three valid years and the window at least 80 % valid days, otherwise `insufficient_data` |
| `compare_nasa_power_periods_at_location` | NASA POWER | Period 2 minus period 1 for one parameter: whole, non-overlapping calendar years, at least three complete years each. Gives the year-to-year spread; a percentage change only for non-negative parameters (never temperature). A difference of means, not a trend or significance test |

NASA POWER parameters (the bounded set of 01A-107): all-sky and clear-sky
surface shortwave irradiance (`ALLSKY_SFC_SW_DWN`, `CLRSKY_SFC_SW_DWN`), mean,
maximum and minimum air temperature at 2 m (`T2M`, `T2M_MAX`, `T2M_MIN`),
corrected precipitation (`PRECTOTCORR`) and cloud amount (`CLOUD_AMT`). The
tool descriptions the model sees are in `src/mcp/tool_descriptions.py`.

## 9. Data update jobs

Full operating instructions: `docs/updates/01A-206-data-jobs-operations.md`.
After the project the team stops its jobs on the GMU VM, and the partner runs
its own copy (01A-206 section 5.1).

### 9.1 NASA POWER update job

Fetches new and revised daily values for the 26 places and 7 parameters
(`config/nasa_power_sprint3.json`), validates them, writes a new version and
only then switches `current.json`. A failed run leaves the current data
unchanged. The last five versions are kept.

```bash
# normal update (the team ran it Monday to Saturday at 06:15 UTC)
python -m src.preprocessing.nasa_power_update \
  --config config/nasa_power_sprint3.json --store "$NASA_POWER_STORE_DIR"
# revision refresh (the team ran it on Sunday at 06:15 UTC)
python -m src.preprocessing.nasa_power_update \
  --config config/nasa_power_sprint3.json --store "$NASA_POWER_STORE_DIR" \
  --refresh-days 120
# validate the current version (22 checks)
python scripts/validation/check_nasa_power_store.py \
  --store "$NASA_POWER_STORE_DIR" --config config/nasa_power_sprint3.json \
  --out nasa-power-validation.json
```

Run these from a checkout with the MCP environment
(Python 3.12: `python3.12 -m venv .venv-mcp && .venv-mcp/bin/python -m pip install --require-hashes -r requirements-mcp.txt`,
the same hash-locked versions as the Docker image; run the commands with `.venv-mcp/bin/python`).
The update prints `run <id>: published` or `run <id>: no_update` and exits 0;
any other outcome prints the reason and exits 1, so a scheduler's log catches
it. For a first run into an empty folder add `--initial-start YYYYMMDD`. To
roll back, point `current.json` at an earlier version (01A-206 section 2.7).
Known issue: the Sunday refresh is expected to fail on one Lagos value
(01A-206 section 2.6).

### 9.2 GSA update check

GSA is a long-term average that changes only with a new provider release. The
check compares the provider's file list with `docs/provenance/gsa_manifest.json`
and, by default, only detects. Run it about every 15 days:

```bash
export GSA_RAW_DIR=/path/to/global-solar-atlas/raw
python -m src.preprocessing.gsa_versioning check --json-out gsa-check.json
#   exit 0 = no change, 2 = change detected, 1 = error
python -m src.preprocessing.gsa_update_workflow --apply   # only after a change
```

`--apply` downloads the changed files as candidates and promotes them only if
every validation check passes. Then publish and record the new release
(01A-206 section 3.2, step 4).

## 10. Build and run the test harness

The harness image holds the server, the evaluation runner
(`scripts/integration/climategpt_mcp_nl.py`) and the tests. The runner starts
its own MCP server over stdio inside the container, as in the team's
evaluation campaigns.

```bash
mkdir -p out && sudo chown 10001 out    # once: the container runs as uid 10001
docker compose -f docker-compose.mcp.yml --profile harness run --rm --entrypoint sh harness \
  -c 'touch /app/out/.write-test && rm /app/out/.write-test' && echo "out is writable"
read -rs CLIMATEGPT_TEAM_A_KEY && export CLIMATEGPT_TEAM_A_KEY   # paste the key; not shown, not in history
docker compose -f docker-compose.mcp.yml --profile harness run --rm harness \
  --mode mcp --bank docs/testing/01A-151-question-generation/question_bank.csv \
  --only B097 --out /app/out/sample.json --steps-out /app/out/sample-steps.json
```

Results are written to `./out` on the host. Prepare that folder and check it
("out is writable") before the first run, as above: the runner checks the output file before it calls
ClimateGPT but writes it only after the answer comes back, so an unwritable
folder would spend a request and lose its result. The runner refuses an output
file that already exists. Its one-run-at-a-time lock lives in the named volume
`harness-lock`, so a second `compose run` of the same Compose project on this
machine is refused while the first is running. For `--compare` runs, export
`OPENROUTER_API_KEY` in the shell as well; Compose passes it through. To run the tests:

```bash
docker compose -f docker-compose.mcp.yml --profile harness run --rm \
  --entrypoint python harness -m pytest tests/mcp -q
```

**Rules for the ClimateGPT endpoint.**

- **One request at a time.** The runner waits for each response before it
  sends the next request, and a lock refuses a second run on the same machine
  (in Docker: in the same Compose project, through the `harness-lock` volume).
  The lock does not reach other machines, so agree one person and time window
  per endpoint.
- **65,536-token context limit.** Input and output together must fit in
  65,536 tokens. Each request allows up to 2,048 output tokens (`max_tokens`),
  so the prompt must stay under 63,488 (section 11).

Main runner options (`--help` lists all):

| Option | What it does |
|---|---|
| `--out PATH` | Results file (required) |
| `--mode mcp` / `--mode baseline` | With the tools (default) or without them |
| `--bank CSV` | Run the questions of a question-bank CSV |
| `--only ID ...` | Run only these question IDs |
| `--repeats N` | Ask each question N times |
| `--steps-out PATH` | Also write the per-step record (tool choice, arguments, the model's stated reasoning) |
| `--max-requests N` | Stop cleanly before sending more than N model requests |
| `--no-pause` | No wait between model requests (they stay one at a time) |
| `--continue-on-client-error` | Record an HTTP 400/413 for that question and go on |
| `--token-gate-mode enforce` | Refuse a request over the token budget before sending it (with `--tokenizer` and `--chat-template`, 01A-220) |
| `--compare MODEL` | Send the same requests to a comparison model (`qwen3.6-35b-a3b` or `deepseek-v4.1-flash`, needs `OPENROUTER_API_KEY`), capped at ClimateGPT's context |

## 11. Token budget

**The limit.** ClimateGPT has a 65,536-token context for input and output
together.

**Why requests grow.** The model is stateless: on every request the client
resends the system prompt, the whole conversation so far, the descriptions of
all seven tools and every tool result. A request therefore grows with each
turn and each tool result, even when the new question is short.

**Where the tokens go.** Measured with the pinned Qwen3.6-35B-A3B tokenizer
and chat template on the Campaign 1 version
(`docs/evaluation/01A-215/campaign-1/mcp-full-bank/profile.md`, 1,776 MCP
requests):

| Part of the prompt | Median tokens per request | Share of all prompt tokens |
|---|---|---|
| Tool schemas (7 tools, sent every time) | 4,792 | 76.7 % |
| Tool results | 298 (p95 4,112) | 16.3 % |
| Chat template and wrappers | 225 | 3.7 % |
| System prompt | 41 | 0.7 % |
| Question | 23 | 0.4 % |
| Tool calls, earlier turns, earlier tool results | 0 to 32 | 2.2 % |

The tool schemas alone are 4,785 tokens as the template writes them, plus one
newline per tool (4,792); the largest are the daily NASA POWER tool (1,056),
the period comparison (959) and the seasonal cycle (802)
(`docs/evaluation/01A-215/README.md`). So the first request of a question is
already about 5,060 tokens at the median before any tool result; counted
offline for one fixed question, it is 5,056, of which 4,785 are tool schemas
(`docs/evaluation/archive/system-prompt-date-schema-optimisation/README.md`).

Tool results are what makes a request grow. In Campaign 1 the seasonal-cycle
results in one request had a median of 1,654 tokens (p95 6,250, max 14,370;
same profile). In the 3 November before sample, on the frozen version before
the result changes, the same median was 8,090
(`docs/evaluation/01A-215/before-sample/profile.md`).

**Measured in Campaign 1** (1,776 MCP requests;
`docs/evaluation/01A-171/token-time-summary.md` and the profile above):

| | Median | p95 | Max | Over 5,000 | Over 8,000 | Over 65,536 |
|---|---|---|---|---|---|---|
| Prompt tokens per MCP request | 5,599 | 9,470 | 25,061 | 1,776 (100 %) | 210 (11.8 %) | 0 |

**Seeing tokens per request.** The results file of every run records each
model request under `results[].requests[]`: its size in bytes, the number of
messages and the token `usage` returned by the endpoint (01A-211). Example,
the first request of one Campaign 1 question
(`docs/evaluation/01A-171/RUN-mcp-B070-B139.json`):

```json
{
  "request_at": "2026-11-11T23:19:53.462453+00:00",
  "latency_seconds": 2.896,
  "request_bytes": 18663,
  "messages": 2,
  "http_status": 200,
  "finish_reason": "tool_calls",
  "usage": {"prompt_tokens": 5071, "completion_tokens": 319, "total_tokens": 5390}
}
```

To list them for a run:

```bash
python -c "import json,sys; d=json.load(open(sys.argv[1]))
for r in d['results']:
    for q in r['requests']:
        print(r['id'], q.get('usage', {}).get('prompt_tokens'), q.get('request_bytes'))" out/sample.json
```

**Partner guidance.** At the 3 November meeting the partner gave a target of
under 5,000 tokens per request, a maximum of 8,000, and an evaluation of about
an hour. On 10 November the partner explained that the 5,000 is the input
prompt of one request (tool schemas, instructions, question and tool results;
not the output allowance) and called it a guide, not a limit: go below it
where possible, and report where answer quality starts to fall. The 8,000 and
the hour are likewise the partner's guidance, not agreed thresholds.

**Keeping requests smaller.**

- **Token gate** (01A-220): before each request is sent, the runner renders it
  as the model will see it and counts the tokens, to the token as the server
  counts. `--token-gate-mode log-only` (the default) records the count;
  `--token-gate-mode enforce` refuses a request over `--token-limit`
  (default 8,000, with the 2,048-token answer allowance and a 128-token safety
  margin). It needs the pinned tokenizer and chat template (`--tokenizer`,
  `--chat-template`).
- **Shorter tool descriptions** (Campaign 2, 14 November 2026):
  `--prompt-schema-variant short-schemas-date` starts the server with the
  short tool descriptions and adds today's date to the system prompt. The
  first request of a question fell from a median of 5,067 to 3,934 tokens, and
  for single-turn questions the share of requests over 5,000 fell from 100 %
  to 31.7 % and over 8,000 from 11.6 % to 6.7 %; the automatic pass rate did
  not fall (734 of 831 runs, against 720 of 831; automatic runner verdicts, not human-reviewed). The run did not get faster (`docs/evaluation/01A-174/README.md`).
  The server's default is still the full descriptions.

## 12. Working with ClimateGPT: lessons learned

For future teams. Based on the draft of the report's section "Tokens and
Optimisation" (14 November 2026) and its evidence.

### 12.1 What happened: three HTTP 400 errors

| Date (2026) | What happened |
|---|---|
| 15 and 16 October | Three pilot requests fail with HTTP 400; the team's client hides the error text |
| 27 October | The three requests are replayed one at a time; the error body is captured for the first time: context window exceeded |
| 28 October | The partner confirms by email that the window is 65,536 tokens, input and output together |
| 28 and 29 October | Daily NASA POWER results are made compact (about 89 % smaller); the pilot rerun on two machines shows no HTTP 400 or 413 |
| 29 October | Findings sent to the partner; which log the partner checked is still not confirmed |
| 11 and 12 November | Campaign 1 (1,662 runs): no HTTP 400; the largest request is 25,061 tokens |

Evidence: `docs/evaluation/01A-211/README.md`.

The cause was one kind of tool result: a daily NASA POWER result for one
month and one parameter was about 38 KB, about 14,700 tokens. In all three
runs the model asked for 4 to 12 of them in one round, and the next request
carried all of them back; four such results already fill the window. The
server refuses a too-long prompt before it writes anything, which is probably
why the partner's logs showed no failure (the team's explanation, not
confirmed by the partner). The refusals came back in 1.1 to 1.8 seconds, while
normal requests of similar size took 7 to 19 seconds.

### 12.2 Lessons

1. **Count tokens from the first day, and keep the counter in the runner.**
   65,536 tokens, input and output together; with a 2,048-token answer
   allowance a prompt may use 63,488. A limit that is never measured is found
   by a failure. The token gate (section 11) gives the count before sending.
2. **Tool descriptions count on every request.** The seven tool schemas are
   4,792 tokens in every request, whatever the question: 75.8 % of all prompt
   tokens in Campaign 1 on the same 102 questions as the before sample
   (`docs/evaluation/01A-215/campaign-1/README.md`).
3. **Keep tool results to the values.** Results are resent in every later
   request of a run, so a few large results are what reach the limit. A single
   lookup returns a record of 44 fields; about a quarter of its characters are
   empty fields and about a quarter a limitations text repeated in every
   result. Put text that is the same for every call (limitations, definitions)
   in the tool description, written once. Compacting the seasonal-cycle result
   cut it from a median of 7,962 to 1,615 tokens (`docs/evaluation/01A-215/before-sample/profile.md`,
   `docs/evaluation/01A-215/campaign-1/mcp-paired-102/profile.md`).
4. **Use the benchmark to cut tokens safely.** Check every smaller result or
   description against the evaluation questions that use it, so a cut does not
   give worse answers. Two configurations that look similar can give very
   different benchmark results.
5. **Measure time as well as tokens.** In Campaign 2, shorter tool
   descriptions cut the first request by about a fifth but did not make the
   runs faster (first request 5,067 to 3,934 tokens; 111.5 against 111.7
   minutes of batches; section 11). The time goes mostly into the model
   writing its answer and the tool rounds, not reading the prompt (not
   tested). Do not promise a speed-up from fewer tokens alone. Campaign 2 was
   graded with automatic verdicts only, so no human review.
6. **Save the full error text.** Keep the response body of every failed
   request. The runner does this since 01A-211; before that, the HTTP 400s
   could only be explained by replaying them.
7. **Replay a failing request.** `scripts/diagnostics/replay_http_400.py`
   rebuilds the last request of a stored run from its evidence file, sends it
   once and records the status, size, token usage and full response body;
   `--keep N` sends only the first N tool results, which finds the size at
   which the error starts.
8. **Do not hide client errors, and do not retry them.** Record a 400 or 413
   as a failure of that question (`--continue-on-client-error`), never as an
   empty or default answer. The runner never retries them, because the same
   request would fail again; only a timed-out request is sent once more, after
   a 120-second pause.
9. **Index data that is read on every request.** The NASA POWER store is one
   CSV of about 1.7 million rows. Reading it on every tool call took about
   5.7 seconds per call; the server now builds an in-memory index once per
   process (about 5.5 seconds, memory about 81 to 131 MiB) and a warm call
   takes 0.02 to 0.1 seconds, with identical answers on 170 replayed calls.
   The index rebuilds itself when the data version or file changes.
10. **Report what did not work.** The partner asked for negative results too,
    because its first step will be to reuse the evaluations.

From the partner meetings:

- **Do not blame the model first.** A wrong answer can start in the
  instructions, the tool metadata, the tool response or other context. Find
  the first incorrect step, change one thing at a time and rerun the same case
  (28 October 2026).
- **Confirm where an error came from before naming a component.** The
  partner's logs showed no failure for the three HTTP 400s; only the error
  body captured by replaying them showed the cause (section 12.1). On
  3 November the partner said no further log check is needed.

## 13. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Compose stops with "Set NASA_POWER_STORE_DIR" | Export the variable (section 5.2). With `sudo`, pass it (and `MCP_DATA_GID`) on every Compose command, including `ps`, `logs` and `down` (section 2) |
| Build prints "Docker Compose is configured to build using Bake, but buildx isn't installed" | Harmless; the build still completes |
| `git clone` asks for a login | The repository is private: use SSH with a key on an account that has access, or a personal access token (section 2) |
| `permission denied ... /var/run/docker.sock` | The account has no Docker access: use `sudo` or the `docker` group (section 2) |
| Tools answer that the store could not be read, or `ls` in the container says `Permission denied` | Set `MCP_DATA_GID` to the store folder's group id, then `up -d` again; check that the folder contains `current.json` |
| `curl` to `/health` is refused | The container is still starting (wait 20 s), or the host port is in use: set `MCP_PUBLISH_PORT` |
| `mcp-server` is not `healthy` | `docker compose -f docker-compose.mcp.yml logs mcp-server` |
| HTTP 421 from `/mcp` | `MCP_HTTP_ALLOWED_HOSTS` is set and does not include the `Host` used |
| Server exits with code 2 at start | A wrong `MCP_*` value; the message names it (section 4.1) |
| Harness: "CLIMATEGPT_TEAM_A_KEY is required; no secret was read" | Export the key in the same shell |
| Harness: "Only the authorized ClimateGPT endpoint is permitted" or "Unexpected model" | `CLIMATEGPT_BASE_URL` or `CLIMATEGPT_MODEL` is set to another value (section 4.3) |
| Harness: "Output file already exists" | Choose a new `--out` path |
| Harness: HTTP 400 from ClimateGPT | Most likely the request is over the 65,536-token context: such a refusal comes back fast (1 to 2 s) and is not retried. Look at `usage.prompt_tokens` of the previous requests and the kept response body (sections 11-12) |

## 14. Known limitations

To be made consistent with report Section 6.4. Known now:

- Answers only for the prepared places and the seven NASA POWER parameters.
- GSA values are long-term averages, not values for one year.
- NASA POWER values are stored grid-cell estimates, updated by the update job,
  not live and not site measurements; recent days may be provisional.
- No forecasts and no current generation.
- No authentication at the MCP layer; it relies on the separate layer in front.
- Every MCP request in Campaign 1 is above the partner's target of 5,000
  tokens, and 11.8 % are above the maximum of 8,000 (section 11).
- The test harness accepts only the team's ClimateGPT endpoint and model.

## 15. Partner decisions and open points

| Date | Decision |
|---|---|
| 28 October 2026 | Erasmus.ai hosts the system itself |
| 28 October 2026 | Final deliverable: this repository with the Docker-packaged MCP servers and test harness, plus a deployment guide |
| 28 October 2026 | Failures are not assumed to be the model's alone: the cause may be in the instructions, tool metadata, tool response or other context sent to ClimateGPT. Each failure is diagnosed by its first incorrect step, one change at a time, rerunning the same case |
| 28 October 2026 | Selected failures are also tested with a different non-frontier model, as a diagnostic comparison, not a model ranking |
| 28 October 2026 | Failures and negative cases are evaluation evidence; a correct refusal of an unsupported request counts as a pass |
| 28 October 2026 | The evaluation record keeps the question, available tools, tool selection and parameters, ClimateGPT's recorded selection explanation, the MCP response, the final response and step-level review results |
| 3 November 2026 | Deployment over HTTP, with no authentication at the MCP layer; authentication is handled separately |
| 3 November 2026 | Comparison models Qwen3.6-35B-A3B and DeepSeek V4.1 Flash are acceptable (`qwen3.6-35b-a3b`, `deepseek-v4.1-flash` in the runner). The team compares model behaviour and differences; it does not rank the models |
| 3 November 2026 | Request size: target under 5,000 tokens per request, maximum 8,000, and an evaluation of about an hour; the partner's guidance, not agreed thresholds |
| 3 November 2026 | HTTP 400 errors: no further log check needed; the team documents the context-window cause its replay confirmed (server-side log not seen) |
| 3 November 2026 | Campaign 1 stays one request at a time |
| 3 November 2026 | Stop a conversation after about five user turns, as a limit on conversation length (`docs/evaluation/01A-217/README.md`) |
| 10 November 2026 | The 5,000 is the input prompt of one request (tool schemas, instructions, question and tool results); a guide, not a limit: go below it where possible and report where answer quality starts to fall |
| 10 November 2026 | Push the tool results down further and find how far they can go before answers get worse; put today's date in the system prompt, shorten the tool schemas, compare prompt and schema variants (card 01A-229) |
| 10 November 2026 | The date of the second campaign is the team's to set; report negative results too, because the partner's first step will be to reuse the evaluations |

Sources: the team's follow-up emails to Erasmus.ai after the meetings of
28 October and 3 November 2026; for 10 November, the report's section "Tokens
and Optimisation" (draft of 14 November 2026) and
`docs/evaluation/archive/system-prompt-date-schema-optimisation/README.md`. The
request-size figures are from the team's record of the 3 November meeting, as
restated in Matthew's note of 13 November 2026; the 3 November follow-up
email's "around 10,000" was a figure from the team's own drafts. The
self-hosting and deliverable decisions of
28 October are recorded in the description of card 01A-205 and in
`docs/updates/01A-206-data-jobs-operations.md` section 5.1; they are not in the
28 October follow-up email.

Open points. Questions 1-3 were asked of the partner on 3 November.

1. **Answered (10 November).** Does the token guidance apply to the full
   context sent to the model, and does it include the output allowance
   (`max_tokens`, 2,048)? It applies to the input prompt of one request (tool
   schemas, instructions, question and tool results), not the output
   allowance, and it is a guide, not a limit.
2. **Answered.** The partner suggested stopping a question that makes
   repeated tool calls without progress after about five turns: five model
   requests per question, or five user turns in a conversation? Five **user
   turns**, as a limit on conversation length (3 November 2026 meeting,
   recorded in `docs/evaluation/01A-217/README.md`). The runner can apply it
   with `--max-user-turns 5`; Campaign 2 did not (its evidence records
   `--campaign 2` with no user-turn limit,
   `docs/evaluation/01A-174/evidence/campaign2/`). Every run keeps the cap of
   four model requests per user turn (`MAX_ROUNDS = 4` in
   `scripts/integration/climategpt_mcp_nl.py`).
3. **Still open, no longer needed.** May Campaign 2 send a small number of
   requests in parallel? No partner answer is recorded. Campaign 2 ran one
   request at a time (`"concurrency": "serial; one request at a time; local
   advisory lock"` in the Campaign 2 evidence,
   `docs/evaluation/01A-174/evidence/campaign2/`), so the guide keeps the
   one-request-at-a-time rule of section 10.
4. The harness accepts only the team's ClimateGPT endpoint and model; how the
   partner runs it against its own deployment.
5. The partner's NASA POWER store: copy the team's final archive, or build its
   own with the update job (section 5.2).

## 16. Exit criteria of card 01A-205

| Criterion | Where | Status |
|---|---|---|
| Guide committed under `docs/` and linked from the README | This file; README, "Solar and Weather MCP Tools" | Done |
| MCP server section: build, configure, supply data, run over HTTP (no authentication at the MCP layer), connect a host, seven tools and limits | Sections 3-8 | Done, for review |
| Test harness section: build, configure, run; one request at a time; 65,536-token limit | Section 10 | Done, for review |
| Token budget section | Section 11 | Done, for review |
| Lessons learned for future teams | Section 12 | Done, based on the report's draft "Tokens and Optimisation" section; to be aligned with the final report after submission |
| No keys or secrets in the guide | Whole file | Done |
| Another team member builds and runs the server over HTTP from the guide alone on a clean set-up: starts, lists seven tools, answers a sample question | Sections 3, 6, 7 (sample call) | Met: Pooja Shah on the Aurora VM (Docker 29.1.3, Compose 2.40.3), fresh clone at `c522eac`, real NASA POWER store: server healthy, `/health` as written, smoke test four `PASS`, sample call 2.91 mm/day. MCP Inspector not tested |
| Partner decisions of 28 October and 3 November recorded, open points listed | Section 15 | Done; questions 1 and 2 answered, question 3 still open but no longer needed |
| Known limitations consistent with report Section 6.4 | Section 14 | Waits on the report text; to be aligned after submission |
| Pull request reviewed and merged | Pull request | Open |
