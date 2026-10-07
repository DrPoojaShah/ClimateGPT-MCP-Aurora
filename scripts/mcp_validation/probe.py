"""Run bounded MCP connection checks against a local subprocess."""

import argparse
import asyncio
from datetime import datetime, timezone
from importlib.metadata import version
import json
import platform
from pathlib import Path
import sys

import anyio
from mcp import Client
from mcp.client.stdio import StdioServerParameters

ROOT = Path(__file__).resolve().parents[2]


def _git_head():
    """Best-effort commit of the checkout whose server code is being probed."""
    import subprocess

    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            cwd=ROOT,
            check=True,
            timeout=5,
        ).stdout.strip()
    except Exception:  # noqa: BLE001 - not a git checkout
        return None


async def _gsa_checks(client):
    """Exercise the committed pilot contract, retaining responses even on failure."""
    cases = [
        ("fairfax", {"place": "Fairfax, VA (GMU)"}, False),
        ("nodata", {"place": "Reykjavik, Iceland"}, False),
        ("unknown_place", {"place": "not-a-pilot-location"}, True),
        (
            "unsupported_daily",
            {"place": "Fairfax, VA (GMU)", "temporal_resolution": "daily"},
            False,
        ),
        (
            "unsupported_date",
            {"place": "Fairfax, VA (GMU)", "date": "2026-09-29"},
            False,
        ),
        ("extra_parameter", {"place": "Fairfax, VA (GMU)", "month": 7}, True),
    ]
    calls, findings = [], []
    for label, arguments, expected_error in cases:
        result = await client.call_tool(
            "get_global_solar_atlas_annual_pv_power_potential_at_location", arguments
        )
        calls.append(
            {
                "case": label,
                "tool": "get_global_solar_atlas_annual_pv_power_potential_at_location",
                "arguments": arguments,
                "response": result.model_dump(mode="json"),
            }
        )
        # Pilot acceptance requires one JSON text copy, including error envelopes.
        # This is deliberately stricter than MCP's general output-content rules.
        content = calls[-1]["response"].get("content", [])
        try:
            identical = (
                len(content) == 1
                and content[0].get("type") == "text"
                and json.loads(content[0]["text"]) == result.structured_content
            )
        except (KeyError, TypeError, ValueError, AttributeError):
            identical = False
        calls[-1]["text_matches_structured"] = identical
        if not identical:
            findings.append(f"{label}: text/structured output mismatch")
        if bool(result.is_error) != expected_error:
            findings.append(f"{label}: expected is_error={expected_error}")
        # The project server validates unknown arguments and returns the same
        # invalid_parameter envelope as other invalid requests.
        if label.startswith("unsupported_"):
            record = result.structured_content
            if not isinstance(record, dict) or any(
                record.get(k) != v
                for k, v in {
                    "status": "unsupported",
                    "reason": "temporal_not_available",
                    "value": None,
                }.items()
            ):
                findings.append(
                    f"{label}: missing temporal_not_available unsupported envelope"
                )
            continue
        if expected_error and result.is_error:
            error = result.structured_content
            if not isinstance(error, dict) or any(
                key not in error or error[key] != value
                for key, value in {
                    "status": "error",
                    "reason": "invalid_parameter",
                    "value": None,
                }.items()
            ):
                findings.append(f"{label}: missing invalid_parameter error envelope")
            continue
        if expected_error or result.is_error:
            continue
        record = result.structured_content
        if not isinstance(record, dict):
            findings.append(f"{label}: missing structured record")
            continue
        expected = {
            "unit": "kWh/kWp/day",
            "resolution_arcsec": 30.0,
            "temporal_interpretation": "long_term_climatology",
            "temporal_resolution": "long_term",
            "period_start": None,
            "period_end": None,
            "source_id": "gsa",
            "layer": "PVOUT",
        }
        expected.update(
            {"status": "available", "value": 4.010000228881836, "reason": None}
            if label == "fairfax"
            else {"status": "unavailable", "value": None, "reason": "masked_in_bounds"}
        )
        for key, value in expected.items():
            if key not in record or record[key] != value:
                findings.append(f"{label}: unexpected {key}")
    return calls, findings


async def probe(
    command, *, timeout=15, mode="auto", expect_empty=False, gsa_checks=False
):
    """Launch a trusted local command; SDK owns subprocess startup and cleanup."""
    if expect_empty and gsa_checks:
        raise ValueError("GSA checks cannot expect an empty reference server")
    report = {
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "sdk_version": version("mcp"),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "command": list(command),
        "server_commit": _git_head(),
        "cwd": str(ROOT),
        "timeout_seconds": timeout,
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
            if gsa_checks:
                report["calls"], report["findings"] = await _gsa_checks(client)
                report["checks"].append("gsa_calls_completed")
    report["checks"].append("client_closed")
    report["status"] = "failed" if report.get("findings") else "passed"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=15)
    parser.add_argument("--mode", choices=["auto", "legacy"], default="auto")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--expect-empty", action="store_true")
    parser.add_argument(
        "--gsa-checks",
        action="store_true",
        help="Call real pilot tools and check data/error semantics",
    )
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not 0 < args.timeout <= 120:
        parser.error("timeout must be greater than zero and at most 120 seconds")
    command = args.command
    if command[:1] == ["--"]:
        command = command[1:]
    default = not command
    if args.gsa_checks and (default or args.expect_empty):
        parser.error(
            "--gsa-checks requires an explicit server command and no --expect-empty"
        )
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
                gsa_checks=args.gsa_checks,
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
