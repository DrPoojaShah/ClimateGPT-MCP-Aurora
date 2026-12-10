#!/usr/bin/env bash
# Run the lint, formatting, unit and MCP test checks locally (the VM CI runner runs the same checks on pull requests).
set -e
cd "$(dirname "$0")/.."
# Same paths and selection as the VM CI runner (scripts/ci/job.py).
echo "== flake8"; flake8 src tests scripts/mcp_validation --count --select=E9,F63,F7,F82 --show-source --statistics
echo "== black";  black --check src tests scripts/mcp_validation
echo "== pytest (unit)"; pytest tests/unit -v
# CI runs the MCP suite in the MCP-only environment (requirements-mcp.txt).
mcp_python=${MCP_PYTHON:-.venv-mcp/bin/python}
if [ ! -x "$mcp_python" ]; then
    echo "MCP environment not found at $mcp_python: create .venv-mcp as in the README, or set MCP_PYTHON." >&2
    exit 1
fi
echo "== pytest (mcp)"; "$mcp_python" -m pytest tests/mcp -q
echo "ALL CHECKS PASSED"
