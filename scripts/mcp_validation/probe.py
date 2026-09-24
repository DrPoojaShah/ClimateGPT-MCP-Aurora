"""Run bounded MCP connection checks against a local subprocess."""

import argparse
import asyncio
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import sys

import anyio
from mcp import Client
from mcp.client.stdio import StdioServerParameters

ROOT = Path(__file__).resolve().parents[2]


async def probe(command, *, timeout=15, mode="auto", expect_empty=False):
    """Launch a trusted local command; SDK owns subprocess startup and cleanup."""
    report = {
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "sdk_version": version("mcp"),
        "transport": "stdio",
        "mode": mode,
        "checks": [],
        "status": "failed",
    }
    with anyio.fail_after(timeout):
        params = StdioServerParameters(command=command[0], args=command[1:], cwd=ROOT)
        async with Client(params, mode=mode, read_timeout_seconds=timeout) as client:
            report["protocol_version"] = client.protocol_version
            report["server"] = (
                client.server_info.model_dump(mode="json")
                if client.server_info
                else None
            )
            report["capabilities"] = client.server_capabilities.model_dump(mode="json")
            report["checks"].append("connection_negotiated")
            if mode == "legacy":
                await client.send_ping()
                report["checks"].append("legacy_ping")
            names = []
            cursor = None
            cursors = set()
            for _ in range(100):
                result = await client.list_tools(cursor=cursor, cache_mode="bypass")
                names.extend(tool.name for tool in result.tools)
                cursor = result.next_cursor
                if not cursor:
                    break
                if cursor in cursors:
                    raise ValueError("Server repeated a tool-list pagination cursor")
                cursors.add(cursor)
            else:
                raise ValueError("Tool discovery exceeded 100 pages")
            report["tools"] = names
            report["checks"].append("tools_discovered")
            if expect_empty:
                if names:
                    raise ValueError("Expected reference server to expose no tools")
                report["checks"].append("no_data_tools_exposed")
    report["checks"].append("client_closed")
    report["status"] = "passed"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=15)
    parser.add_argument("--mode", choices=["auto", "legacy"], default="auto")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--expect-empty", action="store_true")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not 0 < args.timeout <= 120:
        parser.error("timeout must be greater than zero and at most 120 seconds")
    command = args.command
    if command[:1] == ["--"]:
        command = command[1:]
    default = not command
    command = command or [
        sys.executable,
        "-m",
        "scripts.mcp_validation.reference_server",
    ]
    try:
        report = asyncio.run(
            probe(
                command,
                timeout=args.timeout,
                mode=args.mode,
                expect_empty=args.expect_empty or default,
            )
        )
    except Exception as exc:
        report = {
            "status": "failed",
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "error_type": type(exc).__name__,
            "error": str(exc),
        }
    payload = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload)
    print(payload, end="")
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
