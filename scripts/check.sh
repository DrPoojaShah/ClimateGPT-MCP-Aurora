#!/usr/bin/env bash
# Run the lint, formatting and unit-test checks locally (the VM CI runner runs the same checks on pull requests).
set -e
cd "$(dirname "$0")/.."
echo "== flake8"; flake8 src tests --count --select=E9,F63,F7,F82 --show-source --statistics
echo "== black";  black --check src tests
echo "== pytest"; pytest tests/unit -v
echo "ALL CHECKS PASSED"
