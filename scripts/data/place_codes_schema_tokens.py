"""Tool-schema size with TEAM_AURORA_PLACE_CODES off and on.

Lists the MCP tools with the setting off and on, converts them to the chat
completions format the runner sends (``climategpt_mcp_nl.openai_tools``) and
counts, for each: characters of the tool JSON, and tokens with the pinned
model tokenizer, per tool and for a whole request rendered through the chat
template (one short user message, so the difference is the schemas alone).

    python scripts/data/place_codes_schema_tokens.py \\
        --tokenizer ~/01A-220-tokenizer/tokenizer.json \\
        --chat-template ~/01A-220-tokenizer/tokenizer_config.json \\
        --out docs/evaluation/archive/place-code-convention/schema-tokens-vm.json

Without the tokenizer files only characters are reported. No model request
is sent; the place lists come from the repository's place files (no NASA
POWER store setting).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.integration import token_budget  # noqa: E402
from scripts.integration.climategpt_mcp_nl import openai_tools  # noqa: E402
from src.mcp.server import PLACE_CODES_ENV, server  # noqa: E402

SETTINGS = ("NASA_POWER_STORE", "NASA_POWER_PLACES", "GSA_PLACES_PATH")


def tools(setting: str | None) -> list[dict]:
    """The tools as sent to the model with the setting at ``setting``."""

    saved = {
        name: os.environ.pop(name)
        for name in (*SETTINGS, PLACE_CODES_ENV)
        if name in os.environ
    }
    try:
        if setting is not None:
            os.environ[PLACE_CODES_ENV] = setting
        listed = [
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.input_schema,
            }
            for tool in asyncio.run(server.list_tools())
        ]
    finally:
        os.environ.pop(PLACE_CODES_ENV, None)
        os.environ.update(saved)
    return openai_tools(listed)


def measure(sent: list[dict], count, render) -> dict:
    texts = {
        tool["function"]["name"]: json.dumps(
            token_budget.without_additional_properties(tool), ensure_ascii=False
        )
        for tool in sent
    }
    report = {
        "characters": sum(len(text) for text in texts.values()),
        "characters_by_tool": {name: len(text) for name, text in texts.items()},
    }
    if count is not None:
        report["tokens_by_tool"] = {name: count(text) for name, text in texts.items()}
        report["tokens_of_tools"] = sum(report["tokens_by_tool"].values())
    if count is not None and render is not None:
        message = [{"role": "user", "content": "Hello"}]
        report["request_tokens_with_tools"] = count(render(message, sent))
        report["request_tokens_without_tools"] = count(render(message, []))
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tokenizer", type=Path)
    parser.add_argument("--chat-template", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    count = token_budget.load_tokenizer(args.tokenizer) if args.tokenizer else None
    render = (
        token_budget.load_chat_template(args.chat_template)
        if args.chat_template
        else None
    )
    off = measure(tools(None), count, render)
    on = measure(tools("on"), count, render)
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT
    ).stdout.strip()
    report = {
        "description": "Tool-schema size with TEAM_AURORA_PLACE_CODES off and on. "
        "Written by scripts/data/place_codes_schema_tokens.py.",
        "commit": commit,
        "tokenizer_sha256": (
            token_budget.sha256_file(args.tokenizer) if args.tokenizer else None
        ),
        "chat_template_sha256": (
            token_budget.sha256_file(args.chat_template) if args.chat_template else None
        ),
        "off": off,
        "on": on,
        "difference_on_minus_off": {
            key: on[key] - off[key]
            for key in off
            if isinstance(off[key], int) and key in on
        },
    }
    text = json.dumps(report, indent=1) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    print(
        json.dumps(
            {
                "off": {k: v for k, v in off.items() if isinstance(v, int)},
                "on": {k: v for k, v in on.items() if isinstance(v, int)},
                "difference_on_minus_off": report["difference_on_minus_off"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
