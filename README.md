# Team Aurora — ClimateGPT MCP Data Integration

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
