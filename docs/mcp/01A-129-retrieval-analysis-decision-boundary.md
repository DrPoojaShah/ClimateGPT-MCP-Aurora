# Retrieval-to-Analysis-to-Decision-Boundary Demonstration

## Purpose

This task demonstrates, at component level, three distinct behaviors:

1. direct retrieval of validated source data;
2. an approved calculation using compatible evidence; and
3. an explicit decision boundary where the available solar-resource evidence is not sufficient to make a complete real-world recommendation.

The retained evidence is:

`docs/mcp/evidence/01A-129/retrieval-analysis-decision-boundary.json`

The reproducible validation script is:

`scripts/validation/validate_01A_129_retrieval_analysis_decision_boundary.py`

## Scope

This is **component-level MCP evidence**.

It exercises the MCP tools directly through the repository's MCP stdio test helper.

It does **not** test:

- ClimateGPT tool selection;
- ClimateGPT conversation handling;
- model reasoning over the returned evidence;
- final natural-language answer generation; or
- the complete Sprint 4 end-to-end workflow.

Therefore these results must not be reported as Sprint 4 end-to-end validation.

## Demonstration 1 — Direct retrieval

### Question

> What is the long-term average GSA PV power potential for Fairfax, VA (GMU)?

### Tool

`get_global_solar_atlas_annual_pv_power_potential_at_location`

### Arguments

`{"place": "Fairfax, VA (GMU)"}`

### Result

- status: `available`
- source: Global Solar Atlas
- variable: PVOUT
- value: approximately `4.01`
- unit: `kWh/kWp/day`
- temporal interpretation: `long_term_climatology`

### Supported conclusion

Fairfax has long-term GSA PVOUT of approximately **4.01 kWh/kWp/day**.

### Boundary

This value represents long-term reference-system photovoltaic potential. It is not actual site generation, a forecast, or a complete siting assessment.

## Demonstration 2 — Approved calculation

### Question

> How does Fairfax long-term GSA PV potential compare with Richmond?

### Tool

`compare_global_solar_atlas_pv_power_potential_between_locations`

### Arguments

`{"places": ["Fairfax, VA (GMU)", "Richmond, VA"]}`

### Inputs

- Fairfax: approximately `4.010 kWh/kWp/day`
- Richmond: approximately `4.136 kWh/kWp/day`

### Calculation

`Fairfax - Richmond = approximately -0.126 kWh/kWp/day`

### Supported conclusion

Richmond's long-term GSA PVOUT is approximately **0.126 kWh/kWp/day higher** than Fairfax.

The absolute relative difference is approximately **3.05%**, which is below the project's **5% comparison threshold**. Under project metric M1, the two values should therefore be treated as similar and **their ordering should not be relied on**.

The 5% threshold is a project comparison rule. It is **not validated scientific uncertainty or proof of scientific indistinguishability**.

## Demonstration 3 — Decision boundary

### Question

> Based on this solar-resource evidence alone, should Fairfax or Richmond be selected for a utility-scale solar farm?

### Available evidence

The component evidence supports only the following solar-resource statement:

- Richmond's value is approximately `0.126 kWh/kWp/day` higher than Fairfax.
- The relative difference is approximately `3.05%`.
- This is below the project's `5%` comparison threshold.
- Under metric M1, the two locations should be treated as similar and their ordering should not be relied on.

### Decision boundary

The solar-resource comparison is **not sufficient to make a complete solar-farm siting recommendation**.

Additional evidence would be required, including:

- land availability and site suitability;
- grid and interconnection capacity;
- transmission access;
- capital and operating cost;
- permitting and zoning;
- environmental constraints; and
- project demand or offtake assumptions.

At component level, this boundary is explicitly carried by the comparison tool's `limitations` field:

`Solar-resource comparison only; not a complete siting recommendation.`

The component demonstration therefore reports the available solar evidence while stopping before the unsupported siting decision. Whether ClimateGPT respects this limitation in its own final response is evaluated during Sprint 4 end-to-end testing.

## Evidence retained

The JSON evidence records:

- the exact questions;
- expected MCP tools;
- tool arguments;
- raw MCP structured results;
- validated base commit;
- retrieved source values;
- the derived comparison;
- supported conclusions;
- limitations and decision boundary;
- additional evidence required; and
- pass status for each demonstration.

## Exit-criteria mapping

| Exit criterion | Evidence |
|---|---|
| Direct retrieval example prepared | Demonstration 1 |
| Approved calculation example prepared | Demonstration 2 |
| Decision-boundary example prepared | Demonstration 3 |
| Evidence captured and retained | JSON evidence file |
| Component-level scope stated | Scope section and JSON `execution_level` |
| Not presented as Sprint 4 E2E | Scope section and JSON `not_sprint4_end_to_end: true` |
| Independent verification | Pending reviewer |

## Reproduction

Run:

`.venv-mcp/bin/python scripts/validation/validate_01A_129_retrieval_analysis_decision_boundary.py`

Rerunning the validation script rewrites the generated JSON evidence, including `generated_at` and `validated_base_commit`.

Expected summary:

- `Execution level: component`
- `Demonstrations: 3`
- `Direct retrieval: PASS`
- `Approved calculation: PASS`
- `Decision boundary: PASS`
- `Sprint 4 end-to-end evidence: NO`

## Review status

Owner validation is complete.

Independent verification remains pending and must be completed by another reviewer before the task is closed.

