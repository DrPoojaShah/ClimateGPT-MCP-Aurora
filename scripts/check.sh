#!/usr/bin/env bash
# Run the same checks as .github/workflows/ci.yml, locally.
set -e
cd "$(dirname "$0")/.."
echo "== flake8"; flake8 src tests --count --select=E9,F63,F7,F82 --show-source --statistics
echo "== black";  black --check src tests
echo "== pytest"; pytest tests/unit -v
echo "ALL CHECKS PASSED"
