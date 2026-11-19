"""With every switch of this card off, nothing the model sees changes.

Matt, 12 November 2026: this branch is merged before the Campaign 2 freeze
with everything off, and must never interfere with 01A-178, which owns the
default tool descriptions. So nothing here holds a copy of that wording.

Two kinds of test:

* Against ``main`` as it is when the test runs. The files of the base commit
  (the merge base with ``origin/main``, or the commit named in
  ``DEFAULT_PATH_BASE``) are unpacked, tests/mcp/default_path_snapshot.py is
  run on them and on this checkout, on the same machine, and the two outputs
  must be the same bytes: the tool list as sent, the result text of every
  sample call, the system prompts, every request of the offline runs, and
  their evidence. A later edit of the default wording on ``main`` moves both
  sides together. Skipped where there is no base to compare with (no git, no
  ``origin/main``, or this checkout is already ``main``).
* Without git, everywhere: with the settings unset the server advertises
  exactly the descriptions the tools are registered with, calls none of this
  card's functions that change text, and returns each result object as it
  is; the runner passes no variant setting on.
"""

import asyncio
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest
from mcp.server import MCPServer

import src.mcp.server as server_module
from scripts.integration import climategpt_mcp_nl as runner
from src.mcp import model_facing
from tests.mcp import default_path_snapshot as default_path
from tests.mcp.test_model_facing_variants import nasa_store  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
BASE_ENV = "DEFAULT_PATH_BASE"
VARIANT_SETTINGS = tuple(model_facing.ENVIRONMENT)
# What a run of the base needs: the code, the tests' helpers, the prepared
# data and the question banks.
BASE_FOLDERS = [
    "src",
    "scripts",
    "tests",
    "data",
    "config",
    "docs/provenance",
    "docs/limitations/evidence",
    "docs/testing",
]


def _git(*arguments):
    git = shutil.which("git")
    if not git:
        return None
    done = subprocess.run(
        [git, "-C", str(ROOT)] + list(arguments), capture_output=True, text=True
    )
    return done.stdout.strip() if done.returncode == 0 else None


def base_commit():
    """The commit of main to compare with, or None when there is none."""
    named = os.environ.get(BASE_ENV, "").strip()
    if named:
        commit = _git("rev-parse", "--verify", named + "^{commit}")
        if not commit:
            raise ValueError("%s=%s is not a commit here" % (BASE_ENV, named))
        return commit
    head = _git("rev-parse", "HEAD")
    base = head and _git("merge-base", "HEAD", "origin/main")
    return base if base and base != head else None


@pytest.fixture(scope="module")
def fresh(nasa_store, tmp_path_factory):  # noqa: F811
    value = default_path.snapshot(tmp_path_factory.mktemp("default_path"), nasa_store)
    return default_path.dumps(value)


@pytest.fixture
def unset(monkeypatch, nasa_store):  # noqa: F811
    monkeypatch.setenv("NASA_POWER_STORE", str(nasa_store))
    for name in model_facing.ENVIRONMENT:
        monkeypatch.delenv(name, raising=False)


def test_the_snapshot_code_uses_nothing_this_branch_added():
    """So that the same file runs on main and compares like with like."""
    source = Path(default_path.__file__).read_text(encoding="utf-8")
    for added in ("model_facing", "clock", "record_variant", "system_prompt_"):
        assert added not in source, added
    for added in ("prompt_schema", "tool_descriptions", "describe."):
        assert added not in source, added
    assert tuple(default_path.VARIANT_ENVIRONMENT) == tuple(model_facing.ENVIRONMENT)


def test_default_path_is_the_same_bytes_as_main_at_test_time(tmp_path, fresh):
    """Main's own files, run here, give what this checkout gives."""
    base = base_commit()
    if base is None:
        pytest.skip("no commit of main to compare with here")
    present = [
        f
        for f in BASE_FOLDERS
        if _git("cat-file", "-e", "%s:%s" % (base, f)) is not None
    ]
    archive = tmp_path / "base.tar"
    subprocess.run(
        ["git", "-C", str(ROOT), "archive", "-o", str(archive), base] + present,
        check=True,
    )
    checkout = tmp_path / "base"
    with tarfile.open(archive) as tar:
        tar.extractall(checkout)
    script = tmp_path / "snapshot.py"
    shutil.copy(default_path.__file__, script)
    out = tmp_path / "out.json"
    environment = {k: v for k, v in os.environ.items() if k not in VARIANT_SETTINGS}
    environment["PYTHONPATH"] = str(checkout)
    done = subprocess.run(
        [sys.executable, str(script), str(out)],
        cwd=checkout,
        env=environment,
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr[-2000:]
    before = out.read_text(encoding="utf-8")
    assert before == fresh, "the default path differs from %s" % base[:7]
    # The snapshot is not empty: tools, results of both kinds, requests.
    value = default_path.json.loads(before)
    assert len(value["server"]["tools"]) >= 7
    assert {r["is_error"] for r in value["server"]["results"]} == {True, False}
    runs = value["runner"]["runs"]
    assert set(runs) == set(RUNS) and all(runs[name]["requests"] for name in RUNS)
    assert any('"role": "tool"' in p for p in runs["mcp_tool_round_trip"]["requests"])
    assert runs["mcp_empty_settings"]["requests"] == runs["mcp"]["requests"]


RUNS = (
    "mcp",
    "baseline",
    "mcp_empty_settings",
    "mcp_tool_round_trip",
    "mcp_multi_turn",
    "baseline_multi_turn",
    "mcp_endpoint_error",
)


def test_off_the_server_advertises_the_registered_descriptions(unset, monkeypatch):
    """Whatever wording the tools are registered with (01A-178) is sent as it
    is, and none of this card's text functions is called."""

    def must_not_run(*args, **kwargs):
        raise AssertionError("a variant function ran with every setting off")

    for name in ("tool_description", "tool_schema", "compact_result"):
        monkeypatch.setattr(model_facing, name, must_not_run)
    registered = asyncio.run(MCPServer.list_tools(server_module.server))
    wording = {tool.name: tool.description for tool in registered}
    sent = asyncio.run(server_module.server.list_tools())
    assert {tool.name: tool.description for tool in sent} == wording
    assert len(wording) >= 7 and all(wording.values())
    for name, arguments in default_path.CALLS:
        result = asyncio.run(server_module.server.call_tool(name, arguments))
        assert result.content[0].text


def test_off_a_result_is_returned_as_the_same_object():
    payload = {"status": "available", "limitations": ["x"], "value": None, "a": {}}
    assert model_facing.present_result(payload, model_facing.Settings()) is payload
    assert model_facing.settings({}).frozen


def test_a_default_description_edit_is_followed_not_overridden(unset, monkeypatch):
    """01A-178 may edit a default description at any time: off, the server
    sends the new text; on, a variant that keeps the default text starts
    from the new text."""
    tool = asyncio.run(MCPServer.list_tools(server_module.server))[0]
    edited = tool.description + " EDITED-BY-01A-178."

    async def registered(self):
        tools = await real(self)
        for item in tools:
            if item.name == tool.name:
                item.description = edited
        return tools

    real = MCPServer.list_tools
    monkeypatch.setattr(MCPServer, "list_tools", registered)

    def sent():
        listed = asyncio.run(server_module.server.list_tools())
        return {item.name: item.description for item in listed}[tool.name]

    assert sent() == edited
    monkeypatch.setenv(model_facing.RESULT_FORMAT_ENV, model_facing.COMPACT_V1)
    assert sent().startswith(edited)


def test_unset_or_empty_settings_are_off_and_reach_no_server(monkeypatch):
    for name in model_facing.ENVIRONMENT:
        monkeypatch.delenv(name, raising=False)
    assert not set(model_facing.ENVIRONMENT) & set(runner.server_env())
    _, args = runner.parse_args(["--out", "x.json"])
    assert not runner.variant_settings_recorded(args)
    empty = {name: "  " for name in model_facing.ENVIRONMENT}
    assert model_facing.settings(empty).frozen
    for name in model_facing.ENVIRONMENT:
        monkeypatch.setenv(name, "")
    assert not runner.variant_settings_recorded(args)


def test_the_snapshot_would_notice_a_variant(
    nasa_store, tmp_path, monkeypatch, fresh
):  # noqa: F811
    """A setting that is on changes the snapshot, so the check has teeth."""
    monkeypatch.setenv(model_facing.RESULT_FORMAT_ENV, model_facing.COMPACT_V1)
    monkeypatch.setenv("NASA_POWER_STORE", str(nasa_store))
    # snapshot() clears the variant settings itself; build the server part
    # directly with one of them on.
    changed = default_path.json.loads(
        default_path.json.dumps(default_path.server_side(nasa_store))
    )
    before = default_path.json.loads(fresh)["server"]
    assert changed["tools"] != before["tools"]
    assert changed["results"] != before["results"]
