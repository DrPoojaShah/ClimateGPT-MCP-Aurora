# Team Aurora — ClimateGPT MCP Data Integration

> **Personal copy.** This is a copy of the Team Aurora capstone project, kept for the author's records. The original team repository is [GMU-DAEN-Program/202670-001-Team-Aurora](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora). All work is by the team named under [Contact](#contact) and is shared under the Apache 2.0 licence.

Team Aurora is working with Erasmus.ai on a George Mason University DAEN 690 Capstone project that expands ClimateGPT through Model Context Protocol (MCP) data integrations. ClimateGPT answers solar and weather questions by calling a bounded set of MCP tools that read validated, versioned Global Solar Atlas (GSA) and NASA POWER data. Every tool result carries its source, units, provenance and explicit limits; how often ClimateGPT's answers use them correctly is measured in [Results](#results).

This repository started from the GMU DAEN capstone template. Section [Team Customization](#team-customization) lists where and why it differs from that template.

---

## Project Information

- **Course:** DAEN 690 — Data Analytics Project
- **University:** George Mason University, College of Engineering and Computing
- **Team:** Team Aurora
- **Capstone Partner:** Erasmus.ai
- **Project:** Expanding ClimateGPT through Model Context Protocol Data Integrations
- **Semester:** Fall 2026

---

## Project Objectives

- Establish and validate requirements, scope, constraints and success criteria with Erasmus.ai.
- Assess candidate climate data sources and select those that can be integrated reliably.
- Define the MCP integration architecture and a bounded, documented tool set.
- Build repeatable, validated data acquisition and update workflows.
- Expose the data to ClimateGPT through MCP tools with structured, traceable outputs.
- Test the solution at unit, integration and end-to-end level, and measure answer quality with and without MCP.
- Keep the work reproducible (pinned environments, VM runner, containers) and documented.

---

## Project Status

The project is complete (Fall 2026, Sprint 5): the MCP server, the data workflows, both evaluation campaigns and the partner handoff are delivered to Erasmus.ai.

| Area | Status |
|---|---|
| Data | GSA PVOUT for 26 pilot places and the Virginia area; NASA POWER daily data (7 parameters, 26 places, 2001 to late October 2026) in a versioned store on the team VM. Version `nasa-power-daily-20261027-r20261030T061501236256Z` (published 30 October 2026) was frozen for both evaluation campaigns |
| Data updates | Built and run during the project: a daily NASA POWER update with a weekly refresh of revised values, and a validated GSA release check. The NASA POWER schedule was paused on 30 October 2026 for the evaluation campaigns and not resumed; after handover Erasmus.ai runs the same jobs in its own environment ([01A-206](docs/updates/01A-206-data-jobs-operations.md)) |
| MCP server | Seven tools over stdio or HTTP; Docker packaging (01A-213), HTTP transport (01A-214) and partner deployment guide (01A-205) |
| Evaluation | Campaign 1 (baseline vs MCP, human-reviewed final verdicts) and Campaign 2 (optimised MCP, automatic grading) complete |
| Testing | Testing methodology (01A-133), detailed and negative test cases (01A-134, 01A-135), requirements traceability (01A-132), end-to-end test plan (01A-137) |

Tasks and progress were tracked in YouTrack (project 01A).

### Plan vs delivered

| Original plan | Delivered | Why |
|---|---|---|
| Three candidate sources, including Surface PM2.5 as backup | Global Solar Atlas and NASA POWER only | PM2.5 was not needed once both solar sources were validated |
| MCP server for local use | MCP server over stdio and HTTP, packaged in Docker | The partner asked for a deployable server (authentication stays in a separate layer, agreed 3 November) |
| Course template stack (Flask, PostgreSQL, nginx, Kubernetes) | Removed | ClimateGPT is the user interface; the data are files and SQLite on the team VM (see Team Customization) |
| GitHub Actions CI | Checks run on the school VM | The organization disables Actions and the data live on the VM |
| One evaluation run | Two campaigns of 277 questions × 3 repeats: Campaign 1 with 831 baseline and 831 MCP runs, Campaign 2 with 831 MCP runs | Campaign 2 measured the partner's request-size changes |

---

## Results

All numbers below match the final project report.

| Measure | Baseline (no MCP) | MCP |
|---|---|---|
| Campaign 1 final-verdict pass rate | 137 of 831 (16.5%) | 663 of 831 (79.8%) |
| Campaign 1 MCP answer / tool pass rate | — | 668 of 831 (80.4%) / 806 of 831 (97.0%) |
| Automatic checklist score, Campaign 1 → Campaign 2 | — | 688 of 831 (82.8%) → 701 of 831 (84.4%) |

- **Request size.** Campaign 2 (shorter tool descriptions, today's date in the prompt, conversation memory) cut the median MCP request from 5,599 to 4,269 tokens (about 24%) and the first request of a question from 5,067 to 3,934 tokens.
- **Context limit.** Pilot runs hit three HTTP 400 errors when large NASA POWER results exceeded ClimateGPT's 65,536-token window. After compacting tool results, logging token counts and limiting tool loops, Campaign 1 had no HTTP 400 errors and its largest prompt was 25,061 tokens.
- **Run time.** The smaller Campaign 2 requests did not make answers faster: the median run took 6.5 seconds in Campaign 1 and 6.6 seconds in Campaign 2 ([01A-271](docs/evaluation/01A-271/README.md)). Campaign 2 ran 831 MCP runs (1,755 requests) with no request errors in 111.5 minutes.
- The Campaign 2 score is automatic, not human-reviewed, so it is not a proven accuracy improvement.

Where the numbers come from: [Campaign 1 results analysis](docs/evaluation/01A-182/), [Campaign 2 run evidence](docs/evaluation/01A-174/README.md), [Campaign 1 human-review data](docs/evaluation/01A-258/README.md), [pilot error investigation](docs/evaluation/01A-211/README.md), [Tokens and Optimization case study](docs/evaluation/01A-218/README.md). The [evaluation index](docs/evaluation/README.md) lists every evaluation folder and its status.

## Technical Direction

```text
User
  ↓
ClimateGPT (LLM)
  ↓
MCP client
  ↓
Team Aurora MCP server (src/mcp/server.py)
  ↓
Validated data stores (GSA, NASA POWER)
  ↓
Structured record with value, units, status and provenance (ADR-0002)
```

Design decisions are recorded as Architecture Decision Records in [`docs/adr/`](docs/adr/README.md): local MCP validation (ADR-0001), the generic output schema (ADR-0002) and the bounded MCP tool set (ADR-0003).

---

## Data Sources

| Dataset | Provider | Licence | Use |
|---|---|---|---|
| Global Solar Atlas 2.0 (PVOUT and related layers) | World Bank / ESMAP, data by Solargis | CC BY 4.0 | Long-term annual PV power potential |
| NASA POWER Daily API v2.10 (`RE` community) | NASA Langley Research Center POWER Project | CC BY 4.0 | Daily solar irradiance and weather, 2001 through the latest validated date |

Surface PM2.5 (Washington University in St. Louis) was the Sprint 1 backup source; it is no longer used.

GSA PVOUT (kWh/kWp, PV power potential) and NASA POWER irradiance (kWh/m²/day) have different meanings, units and time bases. They are stored and served separately and never mixed.

### Global Solar Atlas Documentation

Provenance, governance, licensing, layer definitions, climatological interpretation, storage, integrity checks and re-pull steps are in the [Global Solar Atlas Data Provenance and Governance Record](docs/provenance/global_solar_atlas_provenance.md). Data quality is in the [GSA data-quality assessment (01A-68)](docs/limitations/01A-68-data-quality.md).

Raw downloads are never committed (see `.gitignore` and `CONTRIBUTING.md`). When a file is downloaded for the project, its URL, download date and SHA-256 checksum are recorded in the provenance records.

### How the Data Is Updated

| Source | How | Details |
|---|---|---|
| NASA POWER | During the project a scheduled job on the team VM ran Monday to Saturday at 06:15 UTC; on Sunday the same job re-fetched the last 120 days to take NASA's revised values. The schedule was paused on 30 October 2026 so that both campaigns used one frozen version; after handover the partner runs the job itself. Each run writes a new version, validates it and only then switches the current pointer; a failed run leaves the data unchanged. The last five versions are kept. | [01A-99 workflow](docs/updates/01A-99-nasa-power-data-update-workflow.md), [01A-109 configuration](docs/updates/01A-109-nasa-power-sprint3-configuration.md), [01A-110 validation](docs/updates/01A-110-nasa-power-data-validation.md), [01A-206 operations note](docs/updates/01A-206-data-jobs-operations.md) |
| Global Solar Atlas | GSA is a long-term average that changes only with a new release. The update workflow checks the source for a change, validates a candidate and keeps the current validated version until the candidate passes. | `src/preprocessing/gsa_update_workflow.py` (01A-98), `src/preprocessing/gsa_versioning.py` (01A-93) |

### Solar and Weather MCP Tools

The MCP server exposes seven bounded tools. stdio remains the default for evaluation runs. For Docker deployment over HTTP, see the [partner deployment guide](docs/handoff/01A-205-partner-deployment-guide.md) and the [HTTP transport guide](docs/mcp/01A-214-http-transport.md). A one-page summary of what is delivered, how to run it and the known limits is in the [partner handoff notes](docs/handoff/partner-handoff-notes.md).

| Tool | Source | Returns |
|---|---|---|
| `get_global_solar_atlas_annual_pv_power_potential_at_location` | GSA | Annual PVOUT for one prepared place |
| `get_global_solar_atlas_annual_pv_power_potential_area_mean` | GSA | Mean PVOUT for a prepared area |
| `compare_global_solar_atlas_pv_power_potential_between_locations` | GSA | PVOUT of two places and their difference |
| `get_nasa_power_daily_solar_and_weather_at_location` | NASA POWER | Stored daily values for one place, 1 to 3 parameters, up to 31 days |
| `get_nasa_power_seasonal_cycle_at_location` | NASA POWER | Twelve monthly means of one parameter over whole calendar years (at most 30) |
| `compare_nasa_power_periods_at_location` | NASA POWER | Difference between two multi-year periods of one parameter at one place |
| `list_available_solar_and_weather_data_sources_and_locations` | Both | Sources, places, parameters, units, availability, licence and limitations |

Missing values stay `unavailable` with a null value and a reason. Unsupported requests (forecasts, current generation, arbitrary coordinates, live NASA API calls) are returned as `unsupported`, not guessed.

Two data-access options are off by default. `NASA_POWER_SQLITE=on` (also `1`,
`true`, or `yes`) selects the read-only SQLite tables for GSA and NASA POWER
lookups when the published store contains compatible tables; otherwise the
file-backed readers remain in use. `TEAM_AURORA_PLACE_CODES=on` enables lookup
by prepared GeoNames and ISO 3166 place codes; it is off unless set to `on`.
The NASA POWER in-memory index is on by default; `NASA_POWER_INDEX=off` (or
`0`, `false`, or `no`) disables it.

For details see the [GSA tool description](docs/mcp/01A-82-gsa-tool-description.md), the [bounded MCP tool-set decision](docs/adr/0003-bounded-mcp-tool-set.md), the [NASA POWER MCP tool record](docs/mcp/01A-116-nasa-power-mcp-tool.md) and the [location comparison record](docs/mcp/01A-146-location-comparison.md).

---

## Directory Structure

```
.
├── .github/                 # Issue and pull request templates
├── config/                  # Run configurations (NASA POWER Sprint 3 places, parameters and dates)
├── data/                    # Data files, not in git
│   ├── raw/                 # Original downloads
│   ├── interim/             # Partly processed data
│   ├── processed/           # Validated data and small committed reference tables
│   └── external/            # Third-party reference data
├── docker/                  # MCP server container files (docker/mcp)
├── docs/                    # Project documentation (map: docs/README.md)
│   ├── adr/                 # Architecture Decision Records
│   ├── analysis/            # Analytical metrics (01A-127)
│   ├── ci/                  # CI runner records
│   ├── climategpt/          # ClimateGPT endpoint checks
│   ├── data_dictionary/     # Field definitions
│   ├── design/              # Place-code design notes
│   ├── eda/                 # Exploratory data analysis
│   ├── evaluation/          # Baseline vs MCP evaluation results
│   ├── handoff/             # Partner deployment guide and handoff notes
│   ├── integration/         # ClimateGPT + MCP integration records
│   ├── limitations/         # Data quality and limitations
│   ├── mcp/                 # MCP server and tool documentation
│   ├── provenance/          # Data provenance and governance
│   ├── requirements/        # Requirements
│   ├── schema/              # Output schema and samples
│   ├── test_question_catalog/
│   ├── testing/             # Test methodology, test cases, question bank, E2E plan
│   ├── updates/             # Data update workflows and validation runs
│   ├── use_cases/           # Use cases
│   └── validation/          # Data validation records
├── logs/                    # Run logs, not in git
├── notebooks/               # Jupyter notebooks (EDA and quality checks)
├── scripts/                 # Command-line scripts
│   ├── analysis/            # Metric validation
│   ├── ci/                  # VM CI runner
│   ├── climategpt_validation/
│   ├── data/                # Place-code build scripts
│   ├── diagnostics/         # Repository diagnostics
│   ├── evaluation/          # Question filtering, expected answers, test-case generation
│   ├── integration/         # ClimateGPT natural-language runner (MCP and baseline)
│   ├── mcp_validation/      # MCP client probe
│   └── validation/          # Data store and traceability checks
├── src/                     # Source code
│   ├── mcp/                 # MCP server and tool data access
│   ├── preprocessing/       # Acquisition, pipelines and update workflows
│   ├── schema/              # ADR-0002 output record
│   ├── validation/          # Data contract checks
├── tests/
│   ├── unit/                # Unit tests
│   ├── integration/         # Tests on real data
│   ├── mcp/                 # MCP server and negative-path tests
│   ├── ci/                  # CI runner tests
│   └── fixtures/            # Small test data
├── CONTRIBUTING.md
├── LICENSE
├── README.md
├── docker-compose.mcp.yml
├── requirements.txt, requirements-dev.txt, requirements-mcp.in, requirements-mcp.txt, requirements-analysis.txt
└── setup.py
```

---

## Detailed Directory Descriptions

### `.github/`
Issue templates (`ISSUE_TEMPLATE/`) and the pull request template (`PULL_REQUEST_TEMPLATE/`) used for every change. Checks run on the team VM, not GitHub Actions (see [CI operations](scripts/ci/README.md)).

### `config/`
JSON run configurations. `nasa_power_sprint3.json` lists the places, parameters and start date for the NASA POWER store. Keys and passwords are never stored here.

### `data/`
All data files. Excluded from git because of size; the stores are produced by the documented workflows. The shared NASA POWER store lives on the team VM. Only small reference tables (for example `data/processed/pilot_locations.csv`) are committed.

### `docs/`
All project documentation, organised by topic; [`docs/README.md`](docs/README.md) is the map. Most records are named after their YouTrack task (for example `docs/updates/01A-110-nasa-power-data-validation.md`) and keep their evidence in a sibling `*-evidence/` folder. The [Tokens and Optimization case study](docs/evaluation/01A-218/README.md) records the ClimateGPT context-limit problem and how request size was measured and reduced.

### `logs/`
Run logs. Excluded from git; logs used as evidence are copied into the matching `docs/**/evidence/` folder.

### `notebooks/`
Jupyter notebooks for GSA source inspection, EDA and quality checks, NASA POWER EDA and the GSA vs NASA POWER comparison. See [`notebooks/README.md`](notebooks/README.md).

### `scripts/`
Command-line entry points, run from the repository root. Scripts that import other project modules (for example the ClimateGPT runner) must be run as modules, `python -m scripts.<folder>.<name>`; the others can also be run as `python scripts/<folder>/<name>.py`. They validate data stores, check traceability, prepare evaluation questions and expected answers, run ClimateGPT with and without MCP, and operate the VM CI runner.

### `src/`
Importable project code. `src/mcp/server.py` is the MCP server; `src/preprocessing/` holds data acquisition, the raster pipeline and the GSA and NASA POWER update workflows (see [`src/preprocessing/README.md`](src/preprocessing/README.md)); `src/schema/output_record.py` implements the ADR-0002 output record.

### `tests/`
pytest suites: fast unit tests, integration tests on real data, MCP server tests (including negative paths), and CI runner tests.

---

## Root-Level Files

| File | Purpose |
|---|---|
| `.gitignore` | Keeps data, logs, virtual environments and secrets out of git |
| `.gitattributes` | Line-ending and file-type rules |
| `.pre-commit-config.yaml` | Local formatting check (black) run before each commit |
| `.env.example` | Template for local settings; copy to `.env` and never commit `.env` |
| `CONTRIBUTING.md` | How we branch, commit, review and merge |
| `LICENSE` | Apache License 2.0 |
| `README.md` | This file |
| `requirements.txt` | Python packages for the data pipelines |
| `requirements-dev.txt` | Development and QA tools (shared with the CI runner) |
| `requirements-mcp.in`, `requirements-mcp.txt` | MCP environment; the `.txt` file is pinned with hashes |
| `requirements-analysis.txt` | Optional packages for the notebooks and the one-off Sprint 1 scripts |
| `setup.py` | Makes `src/` installable with `pip install -e .` |
| `docker-compose.mcp.yml` | Starts the MCP server in Docker and runs the test harness on request |

---

## Getting Started

### Prerequisites

- Python 3.12, the version the VM CI runner uses (`scripts/ci/Dockerfile`). Pinned packages such as `pyarrow==21.0.0` do not install on Python 3.14, so create environments with `python3.12`, not a generic `python`
- Git
- Node.js, only to open the MCP Inspector
- Access to the team VM and the GMU VPN, only for the team's shared NASA POWER store (you can build your own, see [Build the NASA POWER store locally](#build-the-nasa-power-store-locally))
- A ClimateGPT key, only for the evaluation runs
- Docker and Docker Compose (optional)

### Initial Setup

```bash
git clone https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora.git
cd 202670-001-Team-Aurora
python3.12 -m venv .venv && source .venv/bin/activate   # Windows: use WSL 2 (the runner uses POSIX file locks)
pip install -r requirements.txt -r requirements-dev.txt   # pinned versions, same as the VM CI runner
pip install --require-hashes -r requirements-mcp.txt      # MCP SDK, needed by unit tests that import the server
cp .env.example .env      # settings only: leave the key empty and export it in your shell
python -m pytest tests/unit
```

The main environment targets Python 3.12. The MCP lock file pins pytest 9.1.1, which replaces the 9.0.2 from `requirements-dev.txt` in this environment; the suites pass with either. The Aurora VM has only Python 3.14, where `pyarrow==21.0.0` does not build; the team's VM test environment uses pyarrow 26 instead. The MCP-only environment below also uses Python 3.12, the version its lock file was compiled for.

The notebooks and the one-off Sprint 1 scripts `src/preprocessing/extract_pilot_pvout.py` and `src/preprocessing/validate_pilot_pvout.py` need analysis packages (pandas, GeoPandas, SciPy, matplotlib, Jupyter) that are not in `requirements.txt`: run `pip install -r requirements-analysis.txt`. The GSA notebooks also need the team's GSA data package (see [`notebooks/README.md`](notebooks/README.md)).

MCP environment and server check:

```bash
python3.12 -m venv .venv-mcp
.venv-mcp/bin/python -m pip install --require-hashes -r requirements-mcp.txt
.venv-mcp/bin/python -m scripts.mcp_validation.demo        # starts src/mcp/server.py, lists the 7 tools and makes four example calls
.venv-mcp/bin/python -m scripts.mcp_validation.probe -- .venv-mcp/bin/python -m src.mcp.server   # protocol check against the same server
.venv-mcp/bin/python -m pytest tests/mcp -q
```

The demo needs no key, network or LLM. GSA tools answer from the committed pilot data; NASA POWER tools need a store (see below).

Open the server in the MCP Inspector:

```bash
npx @modelcontextprotocol/inspector .venv-mcp/bin/python -m src.mcp.server
```

Run the server over HTTP instead of stdio. Endpoint: `http://127.0.0.1:8000/mcp`; health check: `/health`. There is no authentication at the MCP layer; authentication is handled in a separate layer, as agreed with the partner on 3 November. See `docs/mcp/01A-214-http-transport.md`.

```bash
.venv-mcp/bin/python -m src.mcp.server --transport http
```

HTTP settings: `MCP_HTTP_HOST` defaults to `127.0.0.1`, `MCP_HTTP_PORT` to `8000`, and `MCP_HTTP_PATH` to `/mcp`. `MCP_HTTP_ALLOWED_HOSTS` is optional. In Docker, set the host to `0.0.0.0`; use `MCP_PUBLISH_PORT` to change the published host port. Compose publishes it on `127.0.0.1` only; `MCP_PUBLISH_ADDR` changes that, for use behind the partner's authenticated gateway. Check server health with `curl http://127.0.0.1:8000/health`.

ClimateGPT runs need `CLIMATEGPT_TEAM_A_KEY` in the environment: read it without echo (`read -rs CLIMATEGPT_TEAM_A_KEY && export CLIMATEGPT_TEAM_A_KEY`) rather than typing it into a command line. `CLIMATEGPT_BASE_URL` and `CLIMATEGPT_MODEL` default to the values in `.env.example`, and the runner refuses any other endpoint or model. The runner never writes the key to its output or logs. (The team's campaign launchers on the project VM loaded it from a root-managed file outside the repository, `/etc/team-aurora/.env`; that file is not part of the handover.)

### Build the NASA POWER store locally

The NASA POWER tools read a versioned store. Without access to the team VM, build your own copy from the public NASA POWER API (standard library only, so the MCP environment is enough; the first full load of 26 places × 7 parameters from 2001 sends one API request per place and year, 676 in all for 2001 to 2026, with a pause between each; a test build on 10 December 2026 took about 20 minutes and used 273 MB):

```bash
export NASA_POWER_STORE_DIR="$PWD/data/processed/nasa_power_sprint3"
.venv-mcp/bin/python -m src.preprocessing.nasa_power_update --config config/nasa_power_sprint3.json --store "$NASA_POWER_STORE_DIR"
.venv-mcp/bin/python scripts/validation/check_nasa_power_store.py --store "$NASA_POWER_STORE_DIR" --config config/nasa_power_sprint3.json --out /tmp/nasa-power-validation.json
```

The server reads `data/processed/nasa_power_sprint3` by default. The update and refresh schedule the team used is in the [partner deployment guide](docs/handoff/01A-205-partner-deployment-guide.md) (section 9).

---

### Docker deployment (Aurora VM)

The [01A-213 Docker how-to](docs/mcp/01A-213-docker.md) covers the server and test harness. The image includes the MCP server and a pinned GSA snapshot; the NASA POWER store stays outside the image and is mounted read-only.

From the repository root on the Aurora VM:

```bash
export NASA_POWER_STORE_DIR=/srv/team-aurora/data/nasa_power_sprint3
export MCP_DATA_GID="$(stat -c %g "$NASA_POWER_STORE_DIR")"
# On the Aurora VM, pass the exported variables through sudo.
sudo env NASA_POWER_STORE_DIR="$NASA_POWER_STORE_DIR" MCP_DATA_GID="$MCP_DATA_GID" docker compose -f docker-compose.mcp.yml up -d --build mcp-server
sleep 15  # the container needs a few seconds before it answers
curl http://127.0.0.1:8000/health
```

The MCP endpoint is `http://127.0.0.1:8000/mcp`. The Docker how-to explains the data-group setting and optional published-port configuration.

## Development Workflow

1. Pick a task in YouTrack and note its ID.
2. Create a branch from the current `main`: `git switch -c 01A-123-short-description`.
3. Make small commits whose subject starts with the task ID: `01A-123: Add ...`.
4. Run the local checks (`pre-commit run --all-files` and `python -m pytest tests/unit`).
5. Push and open a pull request with the template; ask one teammate (the task's verifier) to review.
6. When approved and the `team-aurora/local-ci` check is green, squash and merge, delete the branch and update the YouTrack task.

The full rules are in [CONTRIBUTING.md](CONTRIBUTING.md).

---

## Testing

| Level | How to run |
|---|---|
| Unit tests | `python -m pytest tests/unit` |
| MCP server tests | `.venv-mcp/bin/python -m pytest tests/mcp -q` |
| Integration tests (real data) | `GSA_RUN_REAL_DATA_TESTS=1 python -m pytest tests/integration` (needs the GSA provider ZIP in `data/raw/gsa/`, downloaded with `python -m src.preprocessing.acquire_gsa download --layer PVOUT_LTAy`; without the variable the six tests are skipped) |
| Data store validation | `python scripts/validation/check_nasa_power_store.py --store /srv/team-aurora/data/nasa_power_sprint3 --config config/nasa_power_sprint3.json --out /tmp/nasa-power-validation.json` (shared store on the VM) |
| Requirements traceability | `python scripts/validation/check_traceability_matrix.py docs/testing/01A-132-requirements-traceability/traceability_matrix.csv` |
| Baseline vs MCP evaluation | `.venv-mcp/bin/python -m scripts.integration.climategpt_mcp_nl --mode baseline --set smoke --out /tmp/baseline-smoke.json` (use `--mode mcp` for the MCP run; needs the ClimateGPT variables; see [`docs/evaluation/01A-152/README.md`](docs/evaluation/01A-152/README.md)) |

Every open pull request is checked by the VM CI runner, which posts the `team-aurora/local-ci` status: black formatting, fatal-error flake8 (`--select=E9,F63,F7,F82`) on `src`, `tests` and `scripts/mcp_validation`, the unit tests and the MCP tests. `scripts/check.sh` runs the same checks locally. The test approach is in the [testing methodology (01A-133)](docs/testing/01A-133-testing-methodology) and the [Sprint 4 end-to-end test plan (01A-137)](docs/testing/01A-137-sprint4-e2e-test-plan).

---

## Team Customization

We kept the template layout and changed it where the project needed it.

| Template item | What we did | Why |
|---|---|---|
| `config/development/`, `production/`, `testing/` | Replaced by flat JSON run configurations | One configuration per data run is simpler; there is no separate production deployment |
| `deployment/` (Kubernetes, Terraform) | Not used | The project runs on the team VM and a local MCP server; no cloud deployment is in scope |
| `docker/app`, `docker/nginx`, `docker/database`, `docker-compose.yml` | Removed | The course template stack (Flask, PostgreSQL, Redis, nginx) was not used. The MCP server and test harness have their own images: `docker/mcp/Dockerfile` and `docker-compose.mcp.yml` (see [`docs/mcp/01A-213-docker.md`](docs/mcp/01A-213-docker.md)); the CI runner has its own container (`scripts/ci/Dockerfile`) |
| `src/api/`, `src/gui/`, `src/models/`, `src/database/`, `src/utils/` | Removed | Our interface is the MCP server (`src/mcp/`) and ClimateGPT is the user interface; no ML model or database server |
| `flask`, `flask-cors` in `requirements.txt` | Removed | No project code uses them (the CI runner keeps its own pinned copies in `scripts/ci/dependencies.txt` for its offline-install test) |
| `src/mcp/`, `src/preprocessing/`, `src/schema/`, `src/validation/` | Added | MCP server, data workflows, output schema and data contracts |
| `notebooks/exploratory/`, `notebooks/reports/` | Notebooks kept in one folder | Few notebooks, named by task |
| `scripts/deployment/`, `data_processing/`, `utilities/` | Replaced by folders per purpose | Matches how scripts are used (validation, evaluation, integration, CI) |
| `tests/e2e/` | No separate suite | HTTP end-to-end smoke checks run from scripts/mcp_validation/http_smoke.py; plan: 01A-137 |
| `tests/mcp/`, `tests/ci/`, `tests/fixtures/` | Added | MCP server tests, CI runner tests and small test data |
| `docs/user_guide/`, `technical/`, `api/`, `images/` | Replaced by folders per topic | Documentation follows the YouTrack tasks |
| GitHub Actions CI (`.github/workflows/ci.yml`) | Removed; replaced by the VM runner | Checks run on the school VM where the data lives |

---

## Contributing

How we branch, commit, open pull requests and review each other's work is documented in [CONTRIBUTING.md](CONTRIBUTING.md). Read it before your first change. Tasks are tracked in YouTrack (project 01A); GitHub holds the code, documents and reviews.

---

## Support and Resources

- **GMU DAEN Program:** https://analyticsengineering.gmu.edu/
- **Model Context Protocol:** https://modelcontextprotocol.io/
- **MCP Inspector:** https://github.com/modelcontextprotocol/inspector
- **Global Solar Atlas:** https://globalsolaratlas.info/
- **NASA POWER:** https://power.larc.nasa.gov/
- **Git Documentation:** https://git-scm.com/doc
- **Docker Documentation:** https://docs.docker.com/
- **Python Best Practices:** https://docs.python-guide.org/
- **MCP server and validation guide (this repository):** [docs/mcp/README.md](docs/mcp/README.md)

---

## License

The code in this repository is licensed under the Apache License 2.0. See the [LICENSE](LICENSE) file for the full text.

The data is not covered by this licence:

- Global Solar Atlas 2.0, © The World Bank, source: Global Solar Atlas 2.0, solar resource data: Solargis; CC BY 4.0.
- NASA POWER: these data were obtained from the NASA Langley Research Center (LaRC) POWER Project funded through the NASA Earth Science/Applied Science Program; CC BY 4.0.

---

## Contact

- **Project team:** Team Aurora — Pooja Jitendra Shah, John Matthew Kope, Bhuvan Sri Sai Damarla, Pranavi Potnuru, Santhoshini Batchu, Wafaa Abdelmalak
- **Faculty advisor:** Bernard Schmidt, George Mason University
- **Capstone partner:** Erasmus.ai
- **Questions about the code:** open a GitHub issue or contact the team through the course channel
