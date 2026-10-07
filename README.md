# Team Aurora — ClimateGPT MCP Data Integration

[Global Solar Atlas data-quality assessment (01A-68)](docs/limitations/01A-68-data-quality.md)
records pilot coverage, range checks, metadata comparisons and reproducible evidence.

## Project Overview

Team Aurora is working with Erasmus.ai on a George Mason University DAEN 690 Capstone project focused on expanding ClimateGPT through Model Context Protocol (MCP) data integrations.

The project will investigate and develop an MCP-based approach for connecting ClimateGPT with selected climate-related data sources. The goal is to support structured and traceable access to climate data while establishing a solution that can be tested, documented, and deployed in a reproducible environment.

---

## Project Information

- **Course:** DAEN 690 — Data Analytics Project
- **University:** George Mason University
- **Team:** Team Aurora
- **Capstone Partner:** Erasmus.ai
- **Project:** Expanding ClimateGPT through Model Context Protocol Data Integrations
- **Semester:** Fall 2026

---

## Project Objectives

The project is intended to:

- Establish and validate project requirements, scope, constraints, and success criteria.
- Investigate candidate climate data sources and assess their integration feasibility.
- Review existing ClimateGPT and MCP-related work relevant to the project.
- Define an appropriate MCP integration architecture and solution direction.
- Develop MCP-based integration for selected climate data sources.
- Support structured data retrieval and appropriate data provenance.
- Develop and execute appropriate automated testing.
- Use containerization to support reproducible development and deployment.
- Maintain technical documentation throughout the project.

The project scope and implementation details will be refined as requirements are validated with Erasmus.ai and technical feasibility is assessed.

---

## Current Project Phase

The project is currently in the initial requirements, research, and solution-direction phase.

Current activities include:

- Reviewing and validating project requirements and scope.
- Identifying requirements gaps and questions for Erasmus.ai.
- Investigating candidate climate data sources.
- Reviewing existing ClimateGPT and MCP work.
- Assessing technical feasibility, constraints, dependencies, and risks.
- Establishing the initial GitHub repository and collaboration workflow.
- Developing the initial solution direction.

Implementation details will be added to this repository as the project progresses.

---

## Proposed Technical Direction

The current project direction is based on the Model Context Protocol (MCP) for connecting climate-related data resources with ClimateGPT.

At a high level, the proposed interaction is:

At a high level, the proposed interaction is:

```text
User
  ↓
ClimateGPT / LLM
  ↓
MCP Client / Agent
  ↓
MCP Server
  ↓
Climate Data Source
  ↓
Structured Data Response
```

---

## Data Sources

| Dataset | Provider | Licence | Use |
|---|---|---|---|
| Global Solar Atlas (GHI, DNI, GTI, PVOUT, OPTA, TEMP, ELE layers) | World Bank / ESMAP, data by Solargis | CC BY 4.0 | Primary |
| Surface PM2.5 (V6.GL.02.04) | Washington University in St. Louis, ACAG | CC BY 4.0 | Backup |

### Global Solar Atlas Documentation

Detailed provenance, governance, licensing, layer definitions, climatological interpretation, storage, integrity verification, and re-pull information is documented in the [Global Solar Atlas Data Provenance and Governance Record](docs/provenance/global_solar_atlas_provenance.md).

Raw downloads are never committed (see `.gitignore` and `CONTRIBUTING.md`). When a file is downloaded for the project, its URL, download date, and SHA-256 checksum are recorded in the project provenance records.
Raw downloads are never committed (see `.gitignore` and `CONTRIBUTING.md`). When a file is downloaded for the project, its URL, download date, and SHA-256 checksum are recorded in this section.


### GSA MCP Tools

The GSA MCP server exposes three descriptive tools for annual long-term photovoltaic power potential (PVOUT): location retrieval, a prepared-area mean, and `list_global_solar_atlas_available_pv_power_potential_geographies` for discovering supported location or area names. Location PVOUT is reported in `kWh/kWp/day` at 30 arc-second source resolution.

The current tools do not provide historical or daily observations, current PV generation, forecasts, arbitrary-coordinate lookup, arbitrary regional aggregation, or multi-record comparison. Source NoData is represented as `unavailable` with a null value, while unsupported temporal requests are explicitly identified as `unsupported`.

For full details on tool parameters, returned fields, units, spatial and temporal meaning, source/version information, coverage limits, availability behavior, and declined question types, see the [GSA MCP Tool Description](docs/mcp/01A-82-gsa-tool-description.md).

---
## Setup

```bash
git clone https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora.git
cd 202670-001-Team-Aurora
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                # fill in any keys you hold
pytest tests/unit
```

Docker: `docker-compose up --build` uses the files in `docker/`.

---

## Contributing

How we branch, commit, open pull requests, and review each other's work is documented in [CONTRIBUTING.md](CONTRIBUTING.md). Read it before your first change. Tasks are tracked in YouTrack (project 01A); GitHub holds the code, documents, and reviews.


## Local MCP connection validation

The [MCP validation guide](docs/mcp/README.md) documents the bounded client, reference server, and real GSA server probe. The architecture record distinguishes verified local/CI behavior from remaining partner integration work.
