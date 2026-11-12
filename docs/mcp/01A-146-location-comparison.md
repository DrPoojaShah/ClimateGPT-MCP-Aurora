# 01A-146: Evidence-aware GSA location comparison

## Scope

Compare annual long-term GSA PVOUT between exactly two distinct prepared
pilot locations, supporting Q04–Q06. Multi-location ranking is deferred.

Tool: `compare_global_solar_atlas_pv_power_potential_between_locations`

Example arguments:
{"places": ["Fairfax, VA (GMU)", "Richmond, VA"]}

The schema rejects unknown names, additional arguments, duplicate places
and lists containing anything other than two locations.

## Response

`compare_records()` constructs the unchanged source records A and B followed by
one comparison record, and all three must pass `validate_record`.

From 01A-216 v1.3r1, those full ADR records remain the calculation and audit
source of truth but are not repeated directly in the model-facing payload.
The MCP boundary sends one compact representation with shared provenance and
temporal metadata stated once, compact operand rows, exact unrounded source
values, and a compact comparison object.

The comparison semantics are unchanged: `record_kind=comparison`,
`data_basis=derived`, `statistic=difference`, `aggregation_method=null`,
ordered operand IDs, and value `A.value - B.value` in `kWh/kWp/day`.
The compact summary states direction `A minus B`.

Null-only ADR fields are represented structurally instead of serialized as
JSON null values. Unavailable operands omit the numeric value and preserve the
original reason in the exception map. The untouched full result may be written
to the opt-in local audit path configured by
`TEAM_AURORA_FULL_RESULT_AUDIT`.

Operands must be compatible GSA PVOUT point records with matching release,
units, data basis, resolution and temporal metadata.
NASA POWER records and area statistics are rejected.

## Threshold and limitations

For non-zero B:
relative_difference = abs(A.value - B.value) / B.value
within_uncertainty = relative_difference < 0.05

The 5% threshold is a project comparison rule, not validated dataset
uncertainty or proof of scientific indistinguishability.
Exactly 5% returns false. For B=0, the difference remains available,
but relative_difference and within_uncertainty are null.
Because B is the denominator, the relative percentage and comparison flag are
order-dependent; swapping A and B can change the result near the 5% threshold.

PVOUT describes reference PV system potential, not actual installation
output or NASA POWER irradiance. These are long-term climatological values,
not historical observations or forecasts. The comparison alone does not
establish a complete siting recommendation.

## Unavailable data and errors

If either operand is unavailable, the comparison returns unavailable,
a null value and null within_uncertainty. It preserves the reason from
the first unavailable operand in A–B order. Both original records retain
their individual reasons. Missing values are never replaced by zero.

Missing or malformed source data return error / data_access_failure,
without exposing file paths or tracebacks.
Invalid arguments return error / invalid_parameter.

The compact response preserves the limitations, comparison explanation and
the documentation reference `docs/mcp/01A-82-gsa-tool-description.md`.
The explanation remains model-facing because it carries the reason when a
relative difference or threshold result is unavailable, including the
zero-denominator case.

## Real MCP evidence

Evidence: docs/mcp/evidence/01A-146/fairfax-richmond.json

- Fairfax: 4.010000228881836 kWh/kWp/day
- Richmond: 4.136000156402588 kWh/kWp/day
- A minus B: -0.12599992752075195 kWh/kWp/day
- Absolute difference relative to Richmond: approximately 3.05%
- Below the project 5% comparison threshold: true

The evidence was captured through the real MCP stdio transport.
It records both the rebased base commit and the exact implementation
commit used to generate the response.

## Validation

Affected comparison, GSA pilot and MCP server suites: 115 tests passed (27 + 36 + 52).

Coverage includes Q04–Q06, reversed operands, unavailable values,
incompatible records, threshold boundaries, a zero denominator,
invalid arguments, discovery and six source-failure cases.

Independent verification is pending pull-request review.
