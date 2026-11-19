#!/usr/bin/env python3
"""Replay stored Campaign 2 messages without calling the model or MCP tools.

The run's saved system prompt and tool schemas are retained. Only the selected
tool-result JSON is compacted. This avoids rebuilding results from a newer data
store and makes the baseline directly comparable with stored request counts.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from replay_campaign2_source import load_selected_steps  # noqa: E402

from scripts.evaluation.prompt_schema_variants import stored_requests  # noqa: E402
from scripts.integration.token_budget import (  # noqa: E402
    PINNED_CHAT_TEMPLATE_SHA256,
    PINNED_TOKENIZER_SHA256,
    count_request,
    load_chat_template,
    load_tokenizer,
    sha256_file,
)
from src.mcp.model_facing import (  # noqa: E402
    compact_daily_result_v2,
    compact_gsa_annual_result_v2,
    compact_result,
)

LIMIT = 8000
SEASONAL = "get_nasa_power_seasonal_cycle_at_location"
ANNUAL = "get_global_solar_atlas_annual_pv_power_potential_at_location"
COMPARE = "compare_global_solar_atlas_pv_power_potential_between_locations"
DAILY = "get_nasa_power_daily_solar_and_weather_at_location"
VALIDATED_TARGETS = {SEASONAL, ANNUAL, COMPARE}


def _shorten_seasonal(payload: dict) -> dict:
    """Compact the stored compact-v1 seasonal result, retaining its answers."""
    result = dict(payload)
    result["format_version"] = "01A-216-v1.1r3"
    years = result.get("summary", {}).get("years", [])
    period = f"{years[0]}-{years[1]}" if len(years) == 2 else "the stated years"
    provisional = bool(result.get("header", {}).get("provisional"))
    status = result.get("status")
    if status == "available":
        explanation = (
            f"Monthly means describe the typical annual cycle over {period}; "
            "they are not observations of any single year."
        )
        if result.get("summary", {}).get("ratio_min_over_max") is None:
            explanation += (
                " No ratio is reported for a temperature, whose zero is arbitrary."
            )
    elif result.get("reason") == "too_few_periods":
        months = result.get("failing_months") or []
        threshold = result.get("thresholds", {}).get("min_years_per_month")
        month_names = ", ".join(months)
        verb = "has" if len(months) == 1 else "have"
        explanation = (
            f"Seasonal cycle for {period} cannot be reported: {month_names} "
            f"{verb} fewer than {threshold} valid years. Counts are returned; "
            "no value is estimated."
        )
    else:
        summary = result.get("summary", {})
        expected, valid = summary.get("n_expected"), summary.get("n_valid")
        coverage = valid / expected if expected else 0
        threshold = result.get("thresholds", {}).get("min_coverage")
        explanation = (
            f"Seasonal cycle for {period} cannot be reported: only {valid} of "
            f"{expected} days are available (coverage {coverage:.3f}, below "
            f"{threshold}). No value is estimated."
        )
    if provisional:
        explanation += (
            " Some input days are provisional and may be revised by the provider."
        )
    result["explanation"] = explanation
    result["limitations"] = [
        "Mean annual cycle over the stated years, not a single-year observation; "
        "NASA POWER 1-degree estimates, not site measurements; missing days are "
        "excluded, never replaced by zero; irradiance is not GSA PVOUT."
    ]
    result.get("methods", {}).pop("range", None)
    for key in (
        "shared_null_fields",
        "derived_fields",
        "rounding",
        "source_details_tool",
    ):
        result.pop(key, None)
    return result


def _shorten_annual(payload: dict) -> dict:
    """Prune the three repeated annual-record fields under the opt-in variant."""
    result = dict(payload)
    if result.get("status") == "available":
        result["limitations"] = [
            "Area-level PVOUT estimate for the ~1 km grid cell near the place; it "
            "cannot confirm whether a specific roof or site is suitable "
            "(orientation, shading, structure).",
            "Solar resource only; excludes land, grid connection, demand, cost, "
            "incentives and permits; it cannot decide whether or where to install.",
            "Long-term average, not a specific year or day, and not a forecast.",
        ]
    return compact_gsa_annual_result_v2(result)


def _shorten_compare(payload: dict) -> dict:
    result = dict(payload)
    result["format_version"] = "01A-216-v1.3r2"
    for key in (
        "operand_metadata",
        "reconstruct",
        "shared_null_fields",
        "rounding",
        "source_details",
    ):
        result.pop(key, None)
    return result


def validate_target_compaction(before: dict, after: dict, tool_name: str) -> None:
    """Fail the replay if a target transformation loses an answer-bearing field."""
    if tool_name == SEASONAL:
        for key in ("status", "rows", "counts", "failing_months", "thresholds"):
            if after.get(key) != before.get(key):
                raise ValueError(f"Seasonal compaction changed {key}")
        for key in ("place", "parameter", "years", "seasonal_range"):
            if after.get("summary", {}).get(key) != before.get("summary", {}).get(key):
                raise ValueError(f"Seasonal compaction changed summary.{key}")
        for key in ("unit", "dataset_version", "source_version", "source_product"):
            if after.get("header", {}).get(key) != before.get("header", {}).get(key):
                raise ValueError(f"Seasonal compaction changed header.{key}")
        limitation = " ".join(after.get("limitations", []))
        for phrase in (
            "not a single-year",
            "not site measurements",
            "excluded",
            "not GSA PVOUT",
        ):
            if phrase.lower() not in limitation.lower():
                raise ValueError(f"Seasonal limitation lost meaning: {phrase}")
        if before.get("header", {}).get("provisional") and (
            "provisional" not in after.get("explanation", "").lower()
        ):
            raise ValueError("Seasonal compaction dropped provisional-data notice")
    elif tool_name == ANNUAL:
        for key in (
            "status",
            "value",
            "unit",
            "period_description",
            "source_version",
            "dataset_version",
            "source_product",
        ):
            if after.get(key) != before.get(key):
                raise ValueError(f"Annual compaction changed {key}")
        if (
            before.get("status") == "available"
            and len(after.get("limitations", [])) != 3
        ):
            raise ValueError("Annual compaction did not preserve all three limitations")
    elif tool_name == COMPARE:
        for key in (
            "status",
            "summary",
            "values",
            "comparison",
            "comparison_threshold",
        ):
            if after.get(key) != before.get(key):
                raise ValueError(f"GSA comparison compaction changed {key}")
        for key in (
            "unit",
            "dataset_version",
            "source_version",
            "source_product",
            "period_description",
        ):
            if after.get("header", {}).get(key) != before.get("header", {}).get(key):
                raise ValueError(f"GSA comparison compaction changed header.{key}")
        if after.get("limitations") != before.get("limitations"):
            raise ValueError("GSA comparison compaction changed limitations")


def transform_tool_message(
    message: dict, call_names: dict[str, str], *, aggressive: bool = False
) -> tuple[dict, str | None]:
    """Return a compact message copy and the associated tool name."""
    transformed = dict(message)
    if message.get("role") != "tool":
        return transformed, None
    tool_name = call_names.get(message.get("tool_call_id"))
    payload = json.loads(message["content"])
    if tool_name == SEASONAL:
        payload = _shorten_seasonal(payload)
    elif tool_name == ANNUAL:
        payload = _shorten_annual(payload)
    elif tool_name == COMPARE:
        payload = _shorten_compare(payload)
    elif (
        tool_name == DAILY
        and isinstance(payload, dict)
        and isinstance(payload.get("series"), dict)
    ):
        payload = compact_daily_result_v2(payload)
    elif aggressive and isinstance(payload, dict) and payload.get("status") != "error":
        # Offline-only scope extension: apply the existing value-preserving
        # daily-series encoding to successful non-target MCP results.
        payload = compact_result(payload)
    else:
        return transformed, tool_name
    if tool_name in VALIDATED_TARGETS:
        validate_target_compaction(json.loads(message["content"]), payload, tool_name)
    transformed["content"] = json.dumps(
        payload, ensure_ascii=False, separators=(",", ":")
    )
    return transformed, tool_name


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run-ids",
        type=Path,
        default=ROOT
        / "docs/evaluation/01A-token-size-experiment/inputs/selected-87-run-ids.json",
    )
    parser.add_argument(
        "--evidence-dir",
        type=Path,
        default=ROOT / "docs/evaluation/01A-174/evidence/campaign2",
    )
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--chat-template", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    for path, expected in (
        (args.tokenizer, PINNED_TOKENIZER_SHA256),
        (args.chat_template, PINNED_CHAT_TEMPLATE_SHA256),
    ):
        actual = sha256_file(path)
        if actual != expected:
            raise SystemExit(f"{path} SHA-256 {actual}; expected {expected}")

    steps = load_selected_steps(args.run_ids, args.evidence_dir)
    count_tokens = load_tokenizer(args.tokenizer)
    render_chat = load_chat_template(args.chat_template)
    tools = steps["run"].get("tools_sent")
    if not isinstance(tools, list) or not tools:
        raise SystemExit(
            "Campaign 2 saved tool schemas are required for a valid replay"
        )

    rows = []
    size_tokens = defaultdict(lambda: {"before": 0, "after": 0, "appearances": 0})
    recorded_sizes = defaultdict(
        lambda: {"before": 0, "after": 0, "result_messages": 0}
    )
    total_stored_mismatches = []
    # Per-result sizes count each stored MCP response once. The request-level
    # totals below separately count every re-send in later prompts.
    for record in steps["records"]:
        messages = record["context"]["messages"]
        call_names = {}
        for message in messages:
            for call in message.get("tool_calls") or []:
                call_names[call["id"]] = call["function"]["name"]
        for message in messages:
            if message.get("role") != "tool":
                continue
            tool_name = call_names.get(message.get("tool_call_id"))
            if tool_name is None:
                continue
            compact_message, _ = transform_tool_message(message, call_names)
            entry = recorded_sizes[tool_name]
            entry["before"] += count_tokens(message.get("content") or "")
            entry["after"] += count_tokens(compact_message.get("content") or "")
            entry["result_messages"] += 1

    for request in stored_requests(steps):
        call_names = {call_id: name for call_id, (name, _) in request["calls"].items()}
        original_messages = request["messages"]
        compact_messages = []
        aggressive_messages = []
        for message in original_messages:
            compact_message, tool_name = transform_tool_message(message, call_names)
            compact_messages.append(compact_message)
            aggressive_message, _ = transform_tool_message(
                message, call_names, aggressive=True
            )
            aggressive_messages.append(aggressive_message)
            if tool_name is not None and message.get("role") == "tool":
                entry = size_tokens[tool_name]
                entry["before"] += count_tokens(message.get("content") or "")
                entry["after"] += count_tokens(compact_message.get("content") or "")
                entry["appearances"] += 1
        original = count_request(
            {"messages": original_messages, "tools": tools}, count_tokens, render_chat
        )["prompt_tokens_local"]
        compact = count_request(
            {"messages": compact_messages, "tools": tools}, count_tokens, render_chat
        )["prompt_tokens_local"]
        aggressive = count_request(
            {"messages": aggressive_messages, "tools": tools}, count_tokens, render_chat
        )["prompt_tokens_local"]
        stored = request["stored_prompt_tokens"]
        if stored is not None and original != stored:
            total_stored_mismatches.append(
                {
                    "question": request["question"],
                    "repeat": request["repeat"],
                    "round": request["round"],
                    "stored": stored,
                    "replayed": original,
                }
            )
        rows.append(
            {
                "question": request["question"],
                "repeat": request["repeat"],
                "round": request["round"],
                "tools": "; ".join(
                    sorted({name for name, _ in request["calls"].values()})
                ),
                "stored_prompt_tokens": stored,
                "baseline_prompt_tokens": original,
                "compact_v2_prompt_tokens": compact,
                "aggressive_offline_prompt_tokens": aggressive,
                "baseline_over_8000": original > LIMIT,
                "compact_v2_over_8000": compact > LIMIT,
                "aggressive_offline_over_8000": aggressive > LIMIT,
            }
        )

    args.out.mkdir(parents=True, exist_ok=True)
    csv_path = args.out / "requests.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    baseline_over = [row for row in rows if row["baseline_over_8000"]]
    compact_over = [row for row in rows if row["compact_v2_over_8000"]]
    all_tool_rows = [
        {
            "tool": name,
            "recorded_result_messages": recorded_sizes[name]["result_messages"],
            **values,
        }
        for name, values in sorted(size_tokens.items())
    ]
    over_limit_rows = [
        {
            "question": row["question"],
            "repeat": row["repeat"],
            "round": row["round"],
            "compact_v2_prompt_tokens": row["compact_v2_prompt_tokens"],
            "tools": row["tools"],
        }
        for row in compact_over
    ]
    for filename, output_rows in (
        ("tool-result-tokens-by-tool-all.csv", all_tool_rows),
        ("over-limit-requests.csv", over_limit_rows),
    ):
        with (args.out / filename).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(output_rows[0]))
            writer.writeheader()
            writer.writerows(output_rows)
    summary = {
        "source_steps": "docs/evaluation/01A-174/evidence/campaign2",
        "source_run_commit": steps["run"].get("git_commit"),
        "tokenizer_sha256": PINNED_TOKENIZER_SHA256,
        "chat_template_sha256": PINNED_CHAT_TEMPLATE_SHA256,
        "model_requests_sent": 0,
        "requests_replayed": len(rows),
        "baseline_count_matches_stored": len(rows) - len(total_stored_mismatches),
        "stored_count_mismatches": total_stored_mismatches,
        "baseline_prompt_tokens_total": sum(
            row["baseline_prompt_tokens"] for row in rows
        ),
        "baseline_over_8000": len(baseline_over),
        "baseline_max_prompt_tokens": max(
            row["baseline_prompt_tokens"] for row in rows
        ),
        "compact_v2_prompt_tokens_total": sum(
            row["compact_v2_prompt_tokens"] for row in rows
        ),
        "compact_v2_over_8000": len(compact_over),
        "compact_v2_max_prompt_tokens": max(
            row["compact_v2_prompt_tokens"] for row in rows
        ),
        "gate_passed": len(compact_over) == 0,
        "aggressive_offline_prompt_tokens_total": sum(
            row["aggressive_offline_prompt_tokens"] for row in rows
        ),
        "aggressive_offline_over_8000": sum(
            row["aggressive_offline_over_8000"] for row in rows
        ),
        "aggressive_offline_max_prompt_tokens": max(
            row["aggressive_offline_prompt_tokens"] for row in rows
        ),
        "recorded_tool_result_tokens_by_tool": dict(recorded_sizes),
        "tool_result_tokens_by_tool": dict(size_tokens),
    }
    (args.out / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    if total_stored_mismatches:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
