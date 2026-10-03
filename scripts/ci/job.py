"""Trusted entrypoint installed in the image, never loaded from a PR."""

import os
from pathlib import Path
import subprocess
import sys
import tarfile


def run(args, timeout=180):
    print("RUN:", " ".join(args), flush=True)
    try:
        env = {**os.environ, "PATH": f"{Path(args[0]).parent}:{os.environ['PATH']}"}
        return subprocess.run(
            args, timeout=timeout, cwd="/work/src", env=env
        ).returncode
    except subprocess.TimeoutExpired:
        print("command timed out", flush=True)
        return 124


def main():
    source = Path("/work/src")
    source.mkdir()
    with tarfile.open(fileobj=sys.stdin.buffer, mode="r|*") as archive:
        archive.extractall(source, filter="data")
    os.chdir(source)
    if subprocess.run(
        [sys.executable, "-I", "-m", "venv", "--system-site-packages", "/work/venv"]
    ).returncode:
        return 2
    py = "/work/venv/bin/python"
    env = {
        "HOME": "/work",
        "PATH": "/work/venv/bin:/usr/local/bin:/usr/bin:/bin",
        "LANG": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PIP_CONFIG_FILE": "/dev/null",
        "PIP_NO_INDEX": "1",
        "PIP_DISABLE_PIP_VERSION_CHECK": "1",
    }
    os.environ.clear()
    os.environ.update(env)
    mcp_unit_tests = (source / "src/mcp").is_dir()
    # Lint needs only trusted QA tools. Installing the application twice wastes
    # the bounded tmpfs when a separate MCP unit environment will run the tests.
    if not mcp_unit_tests and (source / "requirements.txt").exists():
        code = run(
            [
                py,
                "-I",
                "-m",
                "pip",
                "install",
                "--no-index",
                "--no-cache-dir",
                "--only-binary=:all:",
                "--find-links=/opt/wheels",
                "--constraint=/opt/ci/tools.txt",
                "-r",
                "requirements.txt",
            ]
        )
        if code:
            print(
                "Dependency setup failed; update the reviewed offline wheel bundle.",
                flush=True,
            )
            return 2
    # MCP has its own hash-locked SDK/test dependencies. Do not replace the
    # trusted QA tools or share their system-site-packages environment.
    mcp_tests = (source / "tests/mcp").is_dir()
    mcp_py = "/work/mcp-venv/bin/python"
    if mcp_tests:
        if not (source / "requirements-mcp.txt").is_file():
            print("MCP tests require requirements-mcp.txt", flush=True)
            return 2
        if subprocess.run(
            [sys.executable, "-I", "-m", "venv", "/work/mcp-venv"]
        ).returncode:
            return 2
        code = run(
            [
                mcp_py,
                "-I",
                "-m",
                "pip",
                "install",
                "--no-index",
                "--no-cache-dir",
                "--only-binary=:all:",
                "--require-hashes",
                "--find-links=/opt/mcp-wheels",
                "-r",
                "requirements-mcp.txt",
            ]
        )
        if code:
            print(
                "MCP dependency setup failed; update the reviewed offline lock.",
                flush=True,
            )
            return 2
    # Real server tests may live in tests/unit, independently of tests/mcp.
    # Keep the approved SDK/test lock isolated from the trusted lint tools.
    unit_py = py
    if mcp_unit_tests:
        unit_py = "/work/mcp-unit-venv/bin/python"
        if subprocess.run(
            [sys.executable, "-I", "-m", "venv", "/work/mcp-unit-venv"]
        ).returncode:
            return 2
        install = [
            unit_py,
            "-I",
            "-m",
            "pip",
            "install",
            "--no-index",
            "--no-cache-dir",
            "--only-binary=:all:",
        ]
        if (source / "requirements.txt").exists() and run(
            install + ["--find-links=/opt/wheels", "-r", "requirements.txt"]
        ):
            print("MCP unit dependency setup failed", flush=True)
            return 2
        if run(
            install
            + [
                "--require-hashes",
                "--find-links=/opt/mcp-wheels",
                "-r",
                "/opt/ci/mcp-requirements.txt",
            ]
        ) or run([unit_py, "-I", "-m", "pip", "check"]):
            print("MCP unit dependency setup failed", flush=True)
            return 2
    lint_paths = ["src", "tests"]
    if (source / "scripts/mcp_validation").is_dir():
        lint_paths.append("scripts/mcp_validation")
    checks = [
        [
            py,
            "-I",
            "-m",
            "flake8",
            *lint_paths,
            "--count",
            "--select=E9,F63,F7,F82",
            "--show-source",
            "--statistics",
        ],
        [py, "-I", "-m", "black", "--check", *lint_paths],
        [unit_py, "-m", "pytest", "tests/unit", "-v"],
    ]
    if mcp_tests:
        checks.append([mcp_py, "-m", "pytest", "tests/mcp", "-v"])
    codes = [run(args) for args in checks]
    return 2 if 124 in codes else int(any(codes))


if __name__ == "__main__":
    try:
        result = main()
    except Exception as exc:
        print("Job setup error:", exc, flush=True)
        result = 2
    raise SystemExit(result)
