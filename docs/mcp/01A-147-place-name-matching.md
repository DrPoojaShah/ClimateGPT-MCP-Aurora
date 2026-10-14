# 01A-147: Place-Name and Canonical Geography Matching

## Purpose

This task addresses the place-name failure observed during the first
ClimateGPT integration run. ClimateGPT called the Global Solar Atlas location
tool with `Reykjavik`, while the prepared artifact uses the canonical name
`Reykjavik, Iceland`.

The failure came from strict MCP argument matching, not from an incorrect or
missing location in the dataset.

## Observed Failure

Before this change:

- the artifact contained `Reykjavik, Iceland`;
- the canonical call returned the real NoData record;
- ClimateGPT called the tool with shortened `Reykjavik`;
- the call returned `invalid_parameter`;
- ClimateGPT incorrectly described Reykjavik as absent from the artifact.

Evidence is recorded in
`docs/mcp/01A-147-evidence/before-place-matching.txt` and the 01A-121
ClimateGPT integration evidence.

## Design Decision

The location and area retrieval tools now advertise supported canonical
geographies through JSON Schema `enum` values.

The location enum is generated from `list_pilot_places()`, and the area enum
is generated from `list_area_names()`. This follows ADR-0003 and gives
ClimateGPT the exact valid values during tool selection.

Broad fuzzy matching and undocumented aliases were not added because they
could map ambiguous input to the wrong geography. ClimateGPT interprets
natural language, while MCP validates authoritative canonical names.

## Data-Update and Failure Behavior

Enums are generated during tool discovery, so valid prepared-location updates
appear without maintaining a second hard-coded list.

If the prepared records are missing or malformed, enum generation is skipped
for that discovery request. The retrieval tool can then return the existing
sanitized `data_access_failure` response instead of crashing discovery.

## Resulting Contract

- `Reykjavik, Iceland` is an advertised canonical value.
- `Reykjavik`, `Reykjavick`, and unknown names return `invalid_parameter`.
- The canonical Reykjavik request reaches the real prepared record.
- Reykjavik remains `status: unavailable`, `value: null`, and
  `reason: masked_in_bounds`.
- Missing PVOUT is not replaced with zero, another location, an average, or
  NASA POWER data.

## Verification

The affected unit and real-stdio integration suites passed: 66 tests in
29.77 seconds.

Permanent tests verify the 26-location enum, canonical Reykjavik, shortened
and misspelled names, unknown names, preserved NoData, dynamic location
updates, and broken-source error handling.

After-change evidence is stored at
`docs/mcp/01A-147-evidence/after-place-matching.txt`.

## ClimateGPT Rerun

Matthew independently reran Q28 three times on the Team Aurora VM and three
times on macOS against commit `610d6f0`. All six runs passed. ClimateGPT
selected the canonical `Reykjavik, Iceland` value, received the real
unavailable/null record, and explained that PVOUT is unavailable because the
source cell is masked rather than because Reykjavik is absent.

The retained traces are:

- `docs/mcp/01A-147-evidence/q28-vm-run1.json`
- `docs/mcp/01A-147-evidence/q28-vm-run2.json`
- `docs/mcp/01A-147-evidence/q28-vm-run3.json`
- `docs/mcp/01A-147-evidence/q28-mac-run1.json`
- `docs/mcp/01A-147-evidence/q28-mac-run2.json`
- `docs/mcp/01A-147-evidence/q28-mac-run3.json`

## Exit-Criteria Status

| Exit criterion | Status |
|---|---|
| Reproduce shortened-name failure | Satisfied |
| Identify failure source | Satisfied |
| Advertise canonical names | Satisfied |
| Test canonical Reykjavik | Satisfied |
| Test shortened, misspelled and unknown names | Satisfied |
| Preserve source NoData | Satisfied |
| Validate behavior after data updates | Satisfied |
| Preserve broken-source handling | Satisfied |
| Live ClimateGPT after-change rerun | Satisfied: six of six retained runs passed |
| Independent verification | Pending |
