"""Real subprocess protocol tests; run with the dedicated MCP requirements."""

import asyncio
import json
import os
import subprocess
import sys
import time

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from scripts.mcp_validation.probe import ROOT, probe

REFERENCE = [sys.executable, "-m", "scripts.mcp_validation.reference_server"]


@pytest.mark.parametrize("mode", ["auto", "legacy"])
def test_reference_connection(mode):
    result = asyncio.run(probe(REFERENCE, mode=mode, expect_empty=True))
    assert result["status"] == "passed"
    assert result["tools"] == []
    assert result["server"]["name"] == "Aurora connection reference"
    assert "client_closed" in result["checks"]
    if mode == "legacy":
        assert "legacy_ping" in result["checks"]


def test_missing_tool_returns_explicit_error():
    async def run():
        params = StdioServerParameters(
            command=REFERENCE[0], args=REFERENCE[1:], cwd=ROOT
        )
        async with Client(params, read_timeout_seconds=5) as client:
            result = await client.call_tool("unimplemented_gsa_lookup", {})
            assert result.is_error

    asyncio.run(run())


def test_crashed_server_fails():
    with pytest.raises(Exception):
        asyncio.run(probe([sys.executable, "-c", "raise SystemExit(7)"], timeout=2))


def test_unresponsive_server_times_out_and_is_reaped(tmp_path):
    pid_file = tmp_path / "child.pid"
    code = (
        "import os, time; from pathlib import Path; "
        f"Path({str(pid_file)!r}).write_text(str(os.getpid())); time.sleep(60)"
    )
    started = time.monotonic()
    with pytest.raises(Exception):
        asyncio.run(probe([sys.executable, "-c", code], timeout=1))
    assert time.monotonic() - started < 10
    pid = int(pid_file.read_text())
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_cli_failure_replaces_stale_success(tmp_path):
    output = tmp_path / "report.json"
    output.write_text('{"status": "passed"}')
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.mcp_validation.probe",
            "--output",
            str(output),
            "--",
            sys.executable,
            "-c",
            "raise SystemExit(7)",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 1
    assert json.loads(output.read_text())["status"] == "failed"
    assert json.loads(result.stdout)["status"] == "failed"
