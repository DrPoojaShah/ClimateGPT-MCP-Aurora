# 01A-216 CI evidence

## Attempt 1 — local VM

The first local CI-equivalent attempt was run on the Aurora VM using
Python 3.14.4.

It is preserved as:

`final-local-ci-attempt-1-failed.log`

This attempt is not considered a passing CI result.

Observed issues:

- Black reported formatting changes required.
- Unit-test collection could not complete because the existing VM
  environment lacked several project dependencies, including numpy,
  duckdb and requests.
- The local VM does not have Python 3.11, while the active GitHub Actions
  workflow uses Python 3.11.
- The shell command continued after failures and therefore its final exit
  code was not a valid CI-pass indicator.

The formatting issues identified by Black were corrected before the next
validation attempt.

## Authoritative CI

The repository pull-request CI and the recorded local Python 3.11 validation
both provide final CI evidence for 01A-216:

`.github/workflows/ci.yml`

That workflow uses Python 3.11, installs `requirements.txt`, and runs:

- flake8 syntax/undefined-name checks;
- non-blocking flake8 style reporting;
- Black on `src tests`;
- all unit tests with coverage.

## Adapter verification

The permanent 01A-216 adapter tests verify that the Aurora runner sends one
canonical MCP result representation to the model:

- structured content when present;
- MCP text content only as fallback when structured content is absent.

The structured result and text copy are not both appended to the model
conversation.

## Attempt 2 — Python 3.14 dependency installation

A second attempt tried to install the repository requirements into the
existing Python 3.14 VM environment.

This could not reproduce GitHub CI because `requirements.txt` pins
`pyarrow==21.0.0`. No compatible prebuilt wheel was available for this VM's
Python 3.14 environment, so pip attempted a source build and failed because
CMake is not installed.

This is an environment/setup limitation, not a failing 01A-216 test result.

The full CI gate is also reproduced locally under the project Python 3.11 environment
and installs the repository requirements in its supported environment.

Local validation before push therefore consists of:

- Black check;
- required flake8 error check;
- `git diff --check`;
- focused 01A-216/MCP/NASA/GSA tests that are runnable in the existing VM;
- permanent adapter tests proving that only one canonical tool-result
  representation is sent to the model.

## Focused pre-push validation

After correcting formatting and updating the stale pre-v1.3 GSA comparison
test to the retained compact result schema, the following local validation
completed successfully:

- `black --check src tests`
- required flake8 syntax/undefined-name gate
- `git diff --check`
- focused 01A-216/MCP/NASA/GSA test suite

Focused suite result:

`206 passed`

The focused suite included:

- `tests/unit/test_climategpt_mcp_nl.py`
- `tests/unit/test_nasa_power_analysis.py`
- `tests/unit/test_gsa_comparison.py`
- `tests/mcp/test_gsa_server.py`
- `tests/mcp/test_tool_descriptions.py`

The full Python 3.11 unit-test suite is now runnable locally with the
project virtual environment as well as in the pull-request workflow; the VM's
system PATH alone does not expose the project test tools. The project environment uses Python
3.14 and cannot install the pinned PyArrow dependency in that environment.
