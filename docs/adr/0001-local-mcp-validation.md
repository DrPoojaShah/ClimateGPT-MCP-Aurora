# ADR 0001 — Local MCP reference validation

Status: Proposed for team review; implemented in Matt's local validation harness.
Date: 2026-09-23

## Context

The September 23 discussion permitted local-first reference execution before
transfer to the team machine. Current Sprint 2 tasks still require a real GSA
tool and semantic validation; this reference milestone does not defer them. Matt owns connection-test/architecture
validation work; Pranavi owns the team server. Existing YouTrack criteria include
real data behavior and remain unchanged.

## Decision

Use a separate Python 3.12 environment, hash-locked official MCP SDK 2.2.0, and a
stdio subprocess reference server for independent protocol validation. Test both
current negotiation and legacy initialization. Accept another server command so
the harness can validate the team's implementation without rewriting the client.
Keep the reference tool list empty and do not require datasets for this stage.

## Consequences

Local connection evidence is reproducible without network service deployment or
LLM credentials. This is not approval of the production architecture. Remote
transport/authentication, partner compatibility, machine deployment, CI adoption,
and data-semantic tests require subsequent integration and verification. See
[the validation record](../mcp/architecture-validation.md).
