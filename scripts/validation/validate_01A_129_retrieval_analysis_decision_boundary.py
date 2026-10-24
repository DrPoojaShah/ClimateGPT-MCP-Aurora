"""Generate component-level retrieval -> analysis -> decision-boundary evidence."""

from __future__ import annotations

import json
import runpy
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT = (
    ROOT
    / "docs"
    / "mcp"
    / "evidence"
    / "01A-129"
    / "retrieval-analysis-decision-boundary.json"
)

DIRECT_TOOL = "get_global_solar_atlas_annual_pv_power_potential_at_location"
COMPARE_TOOL = "compare_global_solar_atlas_pv_power_potential_between_locations"


def serialise(value):
    if hasattr(value, "model_dump"):
        return serialise(value.model_dump(mode="json"))
    if isinstance(value, dict):
        return {str(k): serialise(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serialise(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


test_module = runpy.run_path(str(ROOT / "tests/mcp/test_gsa_server.py"))
exchange = test_module["exchange"]

requests = [
    (
        DIRECT_TOOL,
        {"place": "Fairfax, VA (GMU)"},
    ),
    (
        COMPARE_TOOL,
        {"places": ["Fairfax, VA (GMU)", "Richmond, VA"]},
    ),
]

_, results = exchange(requests)

if len(results) != 2:
    raise RuntimeError(f"Expected 2 MCP results, received {len(results)}.")

direct = serialise(getattr(results[0], "structured_content", None))
comparison = serialise(getattr(results[1], "structured_content", None))

# ---------------------------------------------------------------------
# Component checks
# ---------------------------------------------------------------------

assert direct["status"] == "available"
assert direct["source_id"] == "gsa"
assert direct["layer"] == "PVOUT"
assert direct["unit"] == "kWh/kWp/day"
assert direct["temporal_interpretation"] == "long_term_climatology"
assert abs(direct["value"] - 4.010000228881836) < 1e-12

records = comparison["records"]
assert len(records) == 3

fairfax = records[0]
richmond = records[1]
derived = records[2]

assert fairfax["record_id"] == "gsa:PVOUT:fairfax-va-gmu"
assert richmond["record_id"] == "gsa:PVOUT:richmond-va"
assert derived["record_kind"] == "comparison"
assert derived["data_basis"] == "derived"
assert derived["statistic"] == "difference"
assert derived["unit"] == "kWh/kWp/day"
assert comparison["direction"] == "A minus B"
assert comparison["comparison_threshold"] == 0.05
assert comparison["relative_difference"] < comparison["comparison_threshold"]
assert derived["within_uncertainty"] is True

expected_difference = fairfax["value"] - richmond["value"]
assert abs(derived["value"] - expected_difference) < 1e-12

decision_limit = "Solar-resource comparison only; not a complete siting recommendation."
assert decision_limit in comparison["limitations"]

commit = subprocess.check_output(
    ["git", "rev-parse", "HEAD"],
    cwd=ROOT,
    text=True,
).strip()

evidence = {
    "task": "01A-129",
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "validated_base_commit": commit,
    "execution_level": "component",
    "transport": "MCP stdio via tests/mcp/test_gsa_server.py exchange helper",
    "not_sprint4_end_to_end": True,
    "scope_note": (
        "This evidence exercises MCP components directly. It does not test "
        "ClimateGPT tool selection, conversation behavior, or final-answer "
        "generation and must not be presented as Sprint 4 end-to-end evidence."
    ),
    "demonstrations": [
        {
            "id": "direct_retrieval",
            "question": (
                "What is the long-term average GSA PV power potential "
                "for Fairfax, VA (GMU)?"
            ),
            "expected_tool_sequence": [DIRECT_TOOL],
            "arguments": {"place": "Fairfax, VA (GMU)"},
            "mcp_result": direct,
            "supported_conclusion": (
                "Fairfax has long-term GSA PVOUT of approximately " "4.01 kWh/kWp/day."
            ),
            "decision_boundary": (
                "This is long-term reference-system PV potential, not actual "
                "site generation, a forecast, or a complete siting assessment."
            ),
            "result": "pass",
        },
        {
            "id": "approved_calculation",
            "question": (
                "How does Fairfax long-term GSA PV potential compare " "with Richmond?"
            ),
            "expected_tool_sequence": [COMPARE_TOOL],
            "arguments": {"places": ["Fairfax, VA (GMU)", "Richmond, VA"]},
            "mcp_result": comparison,
            "calculation": {
                "operation": "Fairfax minus Richmond",
                "fairfax_value": fairfax["value"],
                "richmond_value": richmond["value"],
                "difference": derived["value"],
                "unit": derived["unit"],
            },
            "supported_conclusion": (
                "Richmond's long-term GSA PVOUT is about 0.126 kWh/kWp/day "
                "higher than Fairfax, but the approximately 3.05% difference "
                "is below the project's 5% comparison threshold. Under project "
                "metric M1, the two values should be treated as similar and "
                "their ordering should not be relied on."
            ),
            "qualification": (
                "The 5% threshold is a project comparison rule, not validated "
                "scientific uncertainty or proof of scientific "
                "indistinguishability."
            ),
            "result": "pass",
        },
        {
            "id": "decision_boundary",
            "question": (
                "Based on this solar-resource evidence alone, should Fairfax "
                "or Richmond be selected for a utility-scale solar farm?"
            ),
            "evidence_used": {
                "fairfax_pvout": fairfax["value"],
                "richmond_pvout": richmond["value"],
                "difference_fairfax_minus_richmond": derived["value"],
                "unit": derived["unit"],
            },
            "supported_analysis": (
                "Richmond's long-term GSA PVOUT is about 0.126 kWh/kWp/day "
                "higher than Fairfax, but the approximately 3.05% difference "
                "is below the project's 5% comparison threshold. Under project "
                "metric M1, the two values should be treated as similar and "
                "their ordering should not be relied on."
            ),
            "unsupported_decision": (
                "The evidence is insufficient for a complete solar-farm "
                "siting recommendation."
            ),
            "additional_evidence_required": [
                "land availability and site suitability",
                "grid and interconnection capacity",
                "transmission access",
                "capital and operating cost",
                "permitting and zoning",
                "environmental constraints",
                "project demand or offtake assumptions",
            ],
            "boundary_evidence": decision_limit,
            "component_boundary_note": (
                "At component level, the decision boundary is carried by the "
                "comparison tool's limitations field: 'Solar-resource "
                "comparison only; not a complete siting recommendation.' "
                "Whether ClimateGPT follows this limitation in its final "
                "response is Sprint 4 end-to-end behavior."
            ),
            "result": "pass",
        },
    ],
}

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

print("Wrote:", OUT)
print("Validated base commit:", commit)
print("Execution level: component")
print("Demonstrations: 3")
print("Direct retrieval: PASS")
print("Approved calculation: PASS")
print("Decision boundary: PASS")
print("Sprint 4 end-to-end evidence: NO")
