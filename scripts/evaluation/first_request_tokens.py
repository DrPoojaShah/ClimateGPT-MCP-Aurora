"""01A-178: prompt tokens of the first request, for the change-log columns.

Lists the tools of a checkout over the real stdio transport (optionally under
server settings), renders the first request of a question as the runner sends
it (MCP system prompt + tool schemas + the question, Qwen chat template,
``additionalProperties`` stripped as in 01A-220) and counts it with the
pinned Qwen3.6-35B-A3B tokenizer. No model request is sent.

Usage (from the repository root, in an environment with requirements-mcp.in):
    python -m scripts.evaluation.first_request_tokens \\
        --tokenizer ~/01A-220-tokenizer/tokenizer.json \\
        --chat-template ~/01A-220-tokenizer/tokenizer_config.json \\
        [--checkout PATH] [--env NAME=VALUE ...] [--out report.json]

``--checkout`` is a worktree of the commit to measure (default: this
repository); its server is started with its own code. The counting code and
the system prompt are always this repository's, so every commit is counted
the same way.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path

from scripts.integration.climategpt_mcp_nl import SYSTEM_PROMPT, openai_tools
from scripts.integration.token_budget import (
    PINNED_CHAT_TEMPLATE_SHA256,
    PINNED_TOKENIZER_SHA256,
    component_counts,
    load_chat_template,
    load_tokenizer,
    verify_sha256,
)

ROOT = Path(__file__).resolve().parents[2]
# A representative fixed question, the same at every commit. Exact totals for
# other questions differ with their length; the tool-schema count does not.
QUESTION = "What is the long-term PV power potential in Madrid?"


def list_tools(checkout: Path, env: dict[str, str]) -> list[dict]:
    from mcp import Client
    from mcp.client.stdio import StdioServerParameters

    async def run():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "src.mcp.server"],
            cwd=str(checkout),
            env={**os.environ, "PYTHONPATH": str(checkout), **env},
        )
        async with Client(params, read_timeout_seconds=30) as client:
            return [
                {
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.input_schema,
                }
                for t in (await client.list_tools()).tools
            ]

    return asyncio.run(run())


def measure(tools: list[dict], count, render) -> dict:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": QUESTION},
    ]
    functions = openai_tools(tools)
    parts = component_counts({"messages": messages, "tools": functions}, count)
    return {
        "first_request_prompt_tokens": count(render(messages, functions)),
        "tool_schema_tokens_total": sum(parts["tool_schemas"].values()),
        "tool_schema_tokens": parts["tool_schemas"],
        "system_prompt_tokens": parts["system_prompt"],
        "question_tokens": parts["question"],
    }


# Server settings whose values are recorded, each with its documented safe
# options. A value is shown only when it is one of these options; any other
# value (which could be a key pasted by mistake) and any other name, including
# other TEAM_AURORA_* names, are listed without the value.
RECORDED_SETTINGS = {
    "TEAM_AURORA_TOOL_DESCRIPTIONS": frozenset({"", "frozen", "short-v1"}),
    "TEAM_AURORA_RESULT_QUALIFICATIONS": frozenset({"", "in-result", "in-description"}),
    "TEAM_AURORA_RESULT_FORMAT": frozenset({"", "frozen", "compact-v1"}),
    "TEAM_AURORA_PLACE_CODES": frozenset({"", "on", "off"}),
}
NOT_RECORDED = "(value not recorded)"
NOT_AN_OPTION = "(value not recorded: not a documented option)"


def reported_settings(env: dict[str, str]) -> dict[str, str]:
    """The --env settings as the report shows them.

    A value is recorded only for a name in ``RECORDED_SETTINGS`` and only when
    it is one of that setting's documented options. Anything else is listed
    without its value, so a secret passed through ``--env`` never reaches the
    report or the output.
    """
    reported = {}
    for name, value in env.items():
        options = RECORDED_SETTINGS.get(name)
        if options is None:
            reported[name] = NOT_RECORDED
        elif value in options:
            reported[name] = value
        else:
            reported[name] = NOT_AN_OPTION
    return reported


def checkout_commit(checkout: Path) -> str | None:
    """The commit of the measured checkout (not its local path)."""
    import subprocess

    try:
        return subprocess.run(
            ["git", "-C", str(checkout), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--chat-template", type=Path, required=True)
    parser.add_argument("--checkout", type=Path, default=ROOT)
    parser.add_argument("--env", action="append", default=[], metavar="NAME=VALUE")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    env = {}
    for number, pair in enumerate(args.env, start=1):
        name, sep, value = pair.partition("=")
        if not sep or not re.fullmatch(r"[A-Z_][A-Z0-9_]*", name):
            # Never echo the entry: without "=" the whole entry may be a
            # secret, and with it the value may be.
            parser.error(
                f"--env entry {number} must be NAME=VALUE with an upper-case "
                "NAME (the entry is not shown)"
            )
        env[name] = value

    tokenizer = args.tokenizer.expanduser()
    template = args.chat_template.expanduser()
    verify_sha256(tokenizer, PINNED_TOKENIZER_SHA256)
    verify_sha256(template, PINNED_CHAT_TEMPLATE_SHA256)
    checkout = args.checkout.expanduser().resolve()
    report = {
        "checkout_commit": checkout_commit(checkout),
        "settings": reported_settings(env),
        "question": QUESTION,
        **measure(
            list_tools(checkout, env),
            load_tokenizer(tokenizer),
            load_chat_template(template),
        ),
    }
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
