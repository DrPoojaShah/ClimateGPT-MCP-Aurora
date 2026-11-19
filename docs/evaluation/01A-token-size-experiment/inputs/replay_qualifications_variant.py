#!/usr/bin/env python3
"""Replay compact-v2 with qualifications moved into tool descriptions."""

from __future__ import annotations

import argparse
import copy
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
from src.mcp import model_facing  # noqa: E402
from replay_stored_responses import transform_tool_message  # noqa: E402


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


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

    original_tools = steps["run"].get("tools_sent")
    if not isinstance(original_tools, list) or not original_tools:
        raise SystemExit("Campaign 2 saved tool schemas are required.")

    chosen = model_facing.Settings(
        qualifications=model_facing.IN_DESCRIPTION,
        result_format=model_facing.COMPACT_V2,
    )
    candidate_tools = copy.deepcopy(original_tools)
    changed_descriptions = []
    for tool in candidate_tools:
        function = tool.get("function", {})
        name = function.get("name")
        old = function.get("description", "")
        new = model_facing.tool_description(name, chosen, current=old)
        function["description"] = new
        if new != old:
            changed_descriptions.append(name)

    rows = []
    result_tokens = defaultdict(lambda: {"before": 0, "after": 0, "appearances": 0})
    mismatches = []

    for request in stored_requests(steps):
        call_names = {call_id: name for call_id, (name, _) in request["calls"].items()}
        original_messages = request["messages"]
        candidate_messages = []

        for message in original_messages:
            candidate_message, tool_name = transform_tool_message(message, call_names)
            if message.get("role") == "tool":
                before = message.get("content") or ""
                after = candidate_message.get("content") or ""
                try:
                    payload = json.loads(after)
                except json.JSONDecodeError:
                    payload = None
                if isinstance(payload, dict) and payload.get("status") != "error":
                    payload.pop("limitations", None)
                    after = json.dumps(
                        payload, ensure_ascii=False, separators=(",", ":")
                    )
                    candidate_message["content"] = after
                result_tokens[tool_name]["before"] += count_tokens(before)
                result_tokens[tool_name]["after"] += count_tokens(after)
                result_tokens[tool_name]["appearances"] += 1
            candidate_messages.append(candidate_message)

        baseline = count_request(
            {"messages": original_messages, "tools": original_tools},
            count_tokens,
            render_chat,
        )["prompt_tokens_local"]
        candidate = count_request(
            {"messages": candidate_messages, "tools": candidate_tools},
            count_tokens,
            render_chat,
        )["prompt_tokens_local"]

        stored = request["stored_prompt_tokens"]
        if stored is not None and baseline != stored:
            mismatches.append(
                {
                    "question": request["question"],
                    "repeat": request["repeat"],
                    "round": request["round"],
                    "stored": stored,
                    "replayed": baseline,
                }
            )

        names = sorted({name for name, _ in request["calls"].values()})
        rows.append(
            {
                "question": request["question"],
                "repeat": request["repeat"],
                "round": request["round"],
                "tools": "; ".join(names),
                "stored_prompt_tokens": stored,
                "baseline_prompt_tokens": baseline,
                "qualifications_in_description_prompt_tokens": candidate,
                "baseline_over_8000": baseline > 8000,
                "candidate_over_8000": candidate > 8000,
            }
        )

    args.out.mkdir(parents=True, exist_ok=True)
    write_csv(args.out / "requests.csv", rows)
    write_csv(
        args.out / "tool-result-tokens-by-tool.csv",
        [{"tool": name, **values} for name, values in sorted(result_tokens.items())],
    )
    over = [
        row for row in rows if row["qualifications_in_description_prompt_tokens"] > 8000
    ]
    write_csv(args.out / "over-limit-requests.csv", over)

    summary = {
        "variant": "compact-v2+qualifications-in-description",
        "source_steps": "docs/evaluation/01A-174/evidence/campaign2",
        "source_run_commit": steps["run"].get("git_commit"),
        "tokenizer_sha256": PINNED_TOKENIZER_SHA256,
        "chat_template_sha256": PINNED_CHAT_TEMPLATE_SHA256,
        "model_requests_sent": 0,
        "requests_replayed": len(rows),
        "baseline_count_matches_stored": len(rows) - len(mismatches),
        "stored_count_mismatches": mismatches,
        "baseline_prompt_tokens_total": sum(
            row["baseline_prompt_tokens"] for row in rows
        ),
        "baseline_over_8000": sum(row["baseline_over_8000"] for row in rows),
        "baseline_max_prompt_tokens": max(
            row["baseline_prompt_tokens"] for row in rows
        ),
        "candidate_prompt_tokens_total": sum(
            row["qualifications_in_description_prompt_tokens"] for row in rows
        ),
        "candidate_over_8000": len(over),
        "candidate_max_prompt_tokens": max(
            row["qualifications_in_description_prompt_tokens"] for row in rows
        ),
        "candidate_gate_passed": not over,
        "tool_descriptions_changed": sorted(changed_descriptions),
        "tool_result_tokens_by_tool": dict(result_tokens),
    }
    (args.out / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    return 2 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(main())
