"""Regression checks run outside PR jobs: python -m unittest discover -s tests/ci.

Set CI_TEST_IMAGE to an immutable image ID for the CI container integration checks.
No test posts GitHub statuses or uses a real credential.
"""

import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "ci_status", ROOT / "scripts/ci_status.py"
)
ci = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ci)


class ControllerTests(unittest.TestCase):
    def test_failure_status_contains_case_and_assertion_without_host_access(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            (work / "logs").mkdir()
            controller = ci.Controller(work, "image", "fixture-secret")
            controller.pulls = lambda: iter([{"number": 1, "head": {"sha": "1" * 40}}])
            calls = []
            controller.api = lambda method, path, body: calls.append(body)
            log = "FAILED tests/mcp/test_gsa.py::test_value - AssertionError: assert 4 == 5\n"
            with patch.object(ci, "archive_commit"), patch.object(
                ci, "run_job", return_value=("failure", "checks failed", log)
            ):
                controller.poll()
                controller.poll()
            self.assertEqual(len(calls), 2)  # Completed failures are not rerun.
            self.assertEqual(calls[-1]["state"], "failure")
            self.assertIn("test_value", calls[-1]["description"])
            self.assertIn("assert 4 == 5", calls[-1]["description"])

    def test_failure_summary_redacts_and_bounds_untrusted_output(self):
        log = "\x1b[31mFAILED tests/test_x.py::test_case - fixture-secret " + "x" * 300
        summary = ci.failure_summary(log, "failed", "fixture-secret")
        self.assertIn("test_case", summary)
        self.assertNotIn("fixture-secret", summary)
        self.assertNotIn("\x1b", summary)
        self.assertLessEqual(len(f"[{ci.VERSION}] {summary}"), 140)
        self.assertEqual(ci.failure_summary("", "failed"), "failed")
        self.assertIn(
            "assert 4.01 == -999",
            ci.failure_summary(
                "E       assert 4.01 == -999\nFAILED tests/mcp/test_x.py::test_value - Asser...",
                "failed",
            ),
        )
        self.assertIn(
            "AssertionError: assert 4.01 == -999",
            ci.failure_summary(
                "      | AssertionError: assert 4.01 == -999\n"
                "FAILED tests/mcp/test_x.py::test_value - Asser...",
                "failed",
            ),
        )
        self.assertIn(
            "Dependency setup failed",
            ci.failure_summary(
                "install chatter\nDependency setup failed: missing lock", "error"
            ),
        )

    def test_moved_head_retries_new_head_and_exposes_fetch_reason(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            (work / "logs").mkdir()
            controller = ci.Controller(work, "image", "fixture-secret")
            prs = [{"number": 1, "head": {"sha": "1" * 40}}]
            controller.pulls = lambda: iter(prs)
            calls = []
            controller.status = lambda *args: calls.append(args)
            with patch.object(
                ci,
                "archive_commit",
                side_effect=ci.InfrastructureError(
                    "PR moved during fetch; SHA mismatch; retry next poll"
                ),
            ):
                controller.poll()
            self.assertIn("SHA mismatch", calls[-1][2])
            prs[0]["head"]["sha"] = "2" * 40
            with patch.object(ci, "archive_commit"), patch.object(
                ci, "run_job", return_value=("success", "passed", "passed")
            ):
                controller.poll()
            self.assertEqual(calls[-1], ("2" * 40, "success", "passed"))

    def test_interrupted_status_is_closed_on_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            marker = work / ("inflight-" + "1" * 40 + ".json")
            marker.write_text(json.dumps({"sha": "1" * 40, "pr": 1}))
            controller = ci.Controller(work, "image", "fixture-secret")
            calls = []
            controller.status = lambda *args: calls.append(args)
            controller.recover()
            self.assertEqual(calls[0][1], "error")
            self.assertFalse(marker.exists())

    def test_failed_fetch_and_wrong_sha_never_produce_archive(self):
        with tempfile.TemporaryDirectory() as d:
            repo, archive = Path(d) / "repo", Path(d) / "source.tar"
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            (repo / "requirements.txt").write_text("pytest==9.0.2\n")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo),
                    "-c",
                    "user.name=CI fixture",
                    "-c",
                    "user.email=fixture@example.invalid",
                    "commit",
                    "-qm",
                    "fixture",
                ],
                check=True,
            )
            for ref in ("HEAD", "refs/heads/missing"):
                with self.assertRaises(ci.InfrastructureError):
                    ci.archive_commit(str(repo), ref, "0" * 40, archive)
                self.assertFalse(archive.exists())
            sha = subprocess.check_output(
                ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
            ).strip()
            ci.archive_commit(str(repo), "HEAD", sha, archive)
            with tarfile.open(archive) as t:
                self.assertEqual(
                    t.extractfile("requirements.txt").read(), b"pytest==9.0.2\n"
                )

    def test_expected_login_is_required_and_must_match(self):
        with self.assertRaisesRegex(SystemExit, "CI_EXPECTED_LOGIN is required"):
            ci.require_expected_login("team-ci", None)
        with self.assertRaisesRegex(SystemExit, "CI_EXPECTED_LOGIN is required"):
            ci.require_expected_login("team-ci", "  ")
        with self.assertRaisesRegex(SystemExit, "configured CI account"):
            ci.require_expected_login("someone-else", "team-ci")
        self.assertIsNone(ci.require_expected_login("team-ci", " team-ci\n"))

    def test_subprocess_does_not_inherit_token(self):
        with patch.dict(os.environ, {"GITHUB_TOKEN": "fixture-secret"}):
            code, out = ci.command(
                [sys.executable, "-c", "import os; print(os.getenv('GITHUB_TOKEN'))"]
            )
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "None")

    def test_timeout_and_output_are_bounded(self):
        with self.assertRaisesRegex(ci.InfrastructureError, "timed out"):
            ci.command(
                [sys.executable, "-c", "import time; time.sleep(10)"], timeout=0.1
            )
        with self.assertRaisesRegex(ci.InfrastructureError, "output limit"):
            ci.command([sys.executable, "-c", "print('x'*10000)"], output_limit=100)

    def test_errors_are_reported_retried_and_do_not_block_other_prs(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            (work / "logs").mkdir()
            controller = ci.Controller(work, "sha256:" + "1" * 64, "fixture-secret")
            prs = [{"number": n, "head": {"sha": str(n) * 40}} for n in (1, 2)]
            calls = []
            controller.pulls = lambda: iter(prs)
            controller.status = lambda sha, state, desc: calls.append((sha, state))
            with patch.object(
                ci,
                "archive_commit",
                side_effect=ci.InfrastructureError("fixture-secret"),
            ):
                controller.poll()
                self.assertEqual([s for _, s in calls], ["pending", "error"] * 2)
                state = json.loads((work / "state.json").read_text())
                for row in state.values():
                    row["retry_after"] = 0
                (work / "state.json").write_text(json.dumps(state))
                controller.poll()
                self.assertEqual(len(calls), 8)
            for log in (work / "logs").glob("*.log"):
                self.assertNotIn("fixture-secret", log.read_text())

    def test_report_failure_is_not_cached(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            (work / "logs").mkdir()
            controller = ci.Controller(work, "image", "fixture-secret")
            controller.pulls = lambda: iter([{"number": 1, "head": {"sha": "1" * 40}}])
            controller.status = lambda *args: (_ for _ in ()).throw(OSError("offline"))
            controller.poll()
            self.assertFalse((work / "state.json").exists())


@unittest.skipUnless(
    os.environ.get("CI_TEST_IMAGE"), "CI container image required (set CI_TEST_IMAGE)"
)
class ContainerTests(unittest.TestCase):
    def test_archive_traversal_is_a_setup_error(self):
        archive = self.fixture("def test_fixture():\n    assert True\n")
        with tarfile.open(archive, "a") as t:
            entry = tarfile.TarInfo("../../opt/ci/override")
            entry.size = 4
            t.addfile(entry, io.BytesIO(b"evil"))
        result, _, log = ci.run_job(archive, os.environ["CI_TEST_IMAGE"])
        self.assertEqual(result, "error", log)

    def fixture(self, test, requirements=""):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        archive = Path(folder.name) / "source.tar"
        with tarfile.open(archive, "w") as t:
            for name, text in {
                "src/__init__.py": "",
                "tests/unit/test_fixture.py": test,
                "requirements.txt": requirements,
            }.items():
                payload = text.encode()
                entry = tarfile.TarInfo(name)
                entry.size = len(payload)
                t.addfile(entry, io.BytesIO(payload))
        return archive

    def test_actual_pass_and_fail(self):
        for assertion, expected in (("True", "success"), ("False", "failure")):
            archive = self.fixture(f"def test_fixture():\n    assert {assertion}\n")
            result, _, log = ci.run_job(archive, os.environ["CI_TEST_IMAGE"])
            self.assertEqual(result, expected, log)

    def test_isolation(self):
        source = """import os
from pathlib import Path
import socket


def test_isolation():
    assert os.getuid() == 65532
    assert "GITHUB_TOKEN" not in os.environ
    assert not Path("/var/run/docker.sock").exists()
    home = Path("/home")
    assert not home.exists() or not any(home.iterdir()), "host home exposed"
    assert not Path("/etc/team-aurora-ci/env").exists()
    status = Path("/proc/self/status").read_text()
    assert "NoNewPrivs:\\t1" in status
    assert "CapEff:\\t0000000000000000" in status
    assert set(os.listdir("/sys/class/net")) == {"lo"}
    try:
        Path("/opt/ci/unauthorized").write_text("bad")
    except OSError:
        pass
    else:
        raise AssertionError("root filesystem writable")
    with socket.socket() as sock:
        sock.settimeout(1)
        assert sock.connect_ex(("1.1.1.1", 443)) != 0
"""
        with patch.dict(os.environ, {"GITHUB_TOKEN": "fixture-secret"}):
            result, _, log = ci.run_job(
                self.fixture(source), os.environ["CI_TEST_IMAGE"]
            )
        self.assertEqual(result, "success", log)

    def test_dependency_change_cannot_reuse_previous_job(self):
        archive = self.fixture(
            "def test_fixture():\n    assert True\n",
            "aurora-fixture-missing-package==0.0.0\n",
        )
        result, _, log = ci.run_job(archive, os.environ["CI_TEST_IMAGE"])
        self.assertEqual(result, "error", log)
        self.assertIn("Dependency setup failed", log)

    def test_geospatial_wheels_load_and_read_raster(self):
        source = """import numpy as np
from rasterio.io import MemoryFile
from rasterio.transform import from_origin


def test_raster_roundtrip():
    with MemoryFile() as memory:
        with memory.open(
            driver="GTiff",
            width=1,
            height=1,
            count=1,
            dtype="float32",
            crs="EPSG:4326",
            transform=from_origin(0, 1, 1, 1),
        ) as dataset:
            dataset.write(np.array([[4.0]], dtype="float32"), 1)
            assert dataset.read(1)[0, 0] == 4.0
            assert dataset.crs.to_epsg() == 4326
"""
        result, _, log = ci.run_job(
            self.fixture(source, "rasterio==1.4.3\nnumpy==2.2.6\n"),
            os.environ["CI_TEST_IMAGE"],
        )
        self.assertEqual(result, "success", log)

    def test_web_dependencies_work_offline(self):
        source = """from io import StringIO

from dotenv import dotenv_values
from flask import Flask
from flask_cors import CORS


def test_web_stack():
    app = Flask(__name__)
    CORS(app, origins=["https://example.invalid"])

    @app.get("/health")
    def health():
        return {"status": "ok"}

    response = app.test_client().get(
        "/health", headers={"Origin": "https://example.invalid"}
    )
    assert response.json == {"status": "ok"}
    assert response.headers["Access-Control-Allow-Origin"] == "https://example.invalid"
    assert dotenv_values(stream=StringIO("MODE=fixture"))["MODE"] == "fixture"
"""
        result, _, log = ci.run_job(
            self.fixture(
                source, "requests\nrasterio\nnumpy\nflask\nflask-cors\npython-dotenv\n"
            ),
            os.environ["CI_TEST_IMAGE"],
        )
        self.assertEqual(result, "success", log)

    def test_duckdb_parquet_aggregation_works_offline(self):
        source = """import duckdb


def test_duckdb_roundtrip(tmp_path):
    path = str(tmp_path / "sample.parquet")
    with duckdb.connect() as connection:
        connection.execute(
            "CREATE TABLE sample AS SELECT * FROM "
            "(VALUES (2.0), (4.0), (NULL)) AS t(value)"
        )
        connection.execute("COPY sample TO ? (FORMAT PARQUET)", [path])
        row = connection.execute(
            "SELECT count(*), count(value), avg(value) FROM read_parquet(?)",
            [path],
        ).fetchone()
        assert row == (3, 2, 3.0)
"""
        result, _, log = ci.run_job(
            self.fixture(source, "requests\nrasterio\nnumpy\nduckdb>=1.0\n"),
            os.environ["CI_TEST_IMAGE"],
        )
        self.assertEqual(result, "success", log)

    def mcp_fixture(self, assertion="True", include_lock=True):
        archive = self.fixture("def test_fixture():\n    assert True\n")
        source = """import asyncio
import sys
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters


def test_mcp_connection():
    async def connect():
        params = StdioServerParameters(
            command=sys.executable,
            args=["server.py"],
            cwd=Path.cwd(),
        )
        async with Client(params, read_timeout_seconds=5) as client:
            assert client.server_info.name == "CI reference"
            result = await client.list_tools()
            assert result.tools == []

    asyncio.run(connect())
    assert ASSERTION
""".replace("ASSERTION", assertion)
        files = {
            "tests/mcp/test_connection.py": source,
            "server.py": 'from mcp.server import MCPServer\nMCPServer("CI reference").run(transport="stdio")\n',
        }
        if include_lock:
            files["requirements-mcp.txt"] = (
                ROOT / "scripts/ci/mcp-requirements.txt"
            ).read_text()
        with tarfile.open(archive, "a") as target:
            for name, content in files.items():
                payload = content.encode()
                entry = tarfile.TarInfo(name)
                entry.size = len(payload)
                target.addfile(entry, io.BytesIO(payload))
        return archive

    def test_mcp_subprocess_pass_and_failure_are_checked(self):
        for assertion, expected in (("True", "success"), ("False", "failure")):
            result, _, log = ci.run_job(
                self.mcp_fixture(assertion), os.environ["CI_TEST_IMAGE"]
            )
            self.assertEqual(result, expected, log)
            self.assertIn("/work/mcp-venv/bin/python -m pytest tests/mcp", log)
            self.assertIn("test_mcp_connection", log)

    def test_parquet_serialization_dependency_is_available_offline(self):
        source = """import pyarrow as pa
import pyarrow.parquet as pq


def test_parquet_roundtrip(tmp_path):
    table = pa.table({"value": pa.array([4.0, None], type=pa.float64())})
    path = tmp_path / "records.parquet"
    pq.write_table(table, path)
    restored = pq.read_table(path)
    assert restored.equals(table)
    assert restored.to_pylist() == [{"value": 4.0}, {"value": None}]
"""
        result, _, log = ci.run_job(
            self.fixture(source, "pyarrow==21.0.0\n"), os.environ["CI_TEST_IMAGE"]
        )
        self.assertEqual(result, "success", log)
        self.assertIn("test_parquet_roundtrip", log)
        self.assertNotIn("skipped", log)

    def test_mcp_unit_tools_and_project_dependencies(self):
        for assertion, expected in (("True", "success"), ("False", "failure")):
            source = """import asyncio
import subprocess
import sys

import numpy as np
import pyarrow as pa
from src.mcp.server import server


def test_unit_mcp_tool():
    result = asyncio.run(server.call_tool("sample", {}))
    assert result.is_error is False
    assert result.structured_content == {"value": 4.0}
    assert np.mean([2.0, 6.0]) == 4.0
    child = subprocess.check_output(
        ["python", "-c", "import sys, mcp, numpy, pyarrow; print(sys.executable)"],
        text=True,
    )
    assert child.strip() == sys.executable
    assert pa.table({"value": [4.0, None]}).to_pylist() == [
        {"value": 4.0},
        {"value": None},
    ]
    assert ASSERTION
""".replace("ASSERTION", assertion)
            archive = self.fixture(source, "numpy==2.2.6\npyarrow==21.0.0\n")
            files = {
                "src/mcp/__init__.py": "",
                "src/mcp/server.py": """from mcp.server import MCPServer

server = MCPServer("Unit fixture")


@server.tool()
def sample() -> dict[str, float]:
    return {"value": 4.0}
""",
            }
            with tarfile.open(archive, "a") as target:
                for name, content in files.items():
                    payload = content.encode()
                    entry = tarfile.TarInfo(name)
                    entry.size = len(payload)
                    target.addfile(entry, io.BytesIO(payload))
            result, _, log = ci.run_job(archive, os.environ["CI_TEST_IMAGE"])
            self.assertEqual(result, expected, log)
            self.assertIn("/work/mcp-unit-venv/bin/python -m pytest tests/unit", log)
            self.assertIn("test_unit_mcp_tool", log)

    def test_mcp_tests_without_lock_are_setup_error(self):
        result, _, log = ci.run_job(
            self.mcp_fixture(include_lock=False), os.environ["CI_TEST_IMAGE"]
        )
        self.assertEqual(result, "error", log)
        self.assertIn("MCP tests require requirements-mcp.txt", log)

    def test_mcp_incorrect_hash_is_setup_error(self):
        archive = self.mcp_fixture(include_lock=False)
        lock = "mcp==2.2.0 --hash=sha256:" + "0" * 64 + "\n"
        with tarfile.open(archive, "a") as target:
            payload = lock.encode()
            entry = tarfile.TarInfo("requirements-mcp.txt")
            entry.size = len(payload)
            target.addfile(entry, io.BytesIO(payload))
        result, _, log = ci.run_job(archive, os.environ["CI_TEST_IMAGE"])
        self.assertEqual(result, "error", log)
        self.assertIn("MCP dependency setup failed", log)
        self.assertIn("DO NOT MATCH THE HASHES", log)

    def test_timeout_removes_container_and_next_job_succeeds(self):
        archive = self.fixture(
            "import time\n\n\ndef test_fixture():\n    time.sleep(90)\n"
        )
        with self.assertRaisesRegex(ci.InfrastructureError, "timed out"):
            ci.run_job(archive, os.environ["CI_TEST_IMAGE"], timeout=8)
        ids = ci.checked(
            ["docker", "ps", "-aq", "--filter", "label=org.team-aurora.ci=isolated-v2"]
        )
        self.assertEqual(ids, "")
        result, _, log = ci.run_job(
            self.fixture("def test_fixture():\n    assert True\n"),
            os.environ["CI_TEST_IMAGE"],
        )
        self.assertEqual(result, "success", log)


if __name__ == "__main__":
    unittest.main()
