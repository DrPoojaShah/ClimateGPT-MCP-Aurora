"""The default path is the same as on ``main`` (Matt, 10 November 2026: this
branch may be merged after Campaign 1 but must not change any result).

tests/fixtures/mcp/default-path-main-1bc98e7.json was written by running
tests/mcp/default_path_snapshot.py against a checkout of ``main`` at 1bc98e7,
the commit this branch starts from (the command is in the evidence README).
Here the same snapshot is built from this branch with every variant setting
unset, and must be equal to it: the tool list, the result text of every
sample call, the system prompts, every request an offline run sends, and the
evidence settings and records of that run.
"""

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

from scripts.integration import climategpt_mcp_nl as runner
from src.mcp import model_facing
from tests.mcp import default_path_snapshot as default_path
from tests.mcp.test_model_facing_variants import nasa_store  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
# The commit of main this branch starts from, and the snapshot written from it.
MAIN_COMMIT = "1bc98e78e9f154d3a4584f9370aca8ff5dc89897"
VARIANT_SETTINGS = tuple(model_facing.ENVIRONMENT)
# What a run of main needs: the code, the tests' helpers and the GSA snapshot.
MAIN_FOLDERS = [
    "src",
    "scripts",
    "tests",
    "data",
    "config",
    "docs/provenance",
    "docs/limitations/evidence",
]
STORED = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "mcp"
    / "default-path-main-1bc98e7.json"
)
STORED_SHA256 = "2a25eee0d6f1ea51fd0d8f0cc0142d02a69438060b8fae5911bc81d654425897"


def portable(value):
    """The value with every number of a tool result at 14 significant digits.

    The means of the temporary NASA POWER store differ in the last digit
    between processors (4.162732240437157 on arm64, ...158 on x86-64), on main
    as on this branch. The stored snapshot was written on arm64; everything
    that is not such a number is compared exactly, in the same order.
    """
    if isinstance(value, float):
        return float("%.14g" % value)
    if isinstance(value, dict):
        return {key: portable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [portable(item) for item in value]
    return value


def portable_results(results):
    return [
        {
            **portable(result),
            # The exact string sent to the model, parsed to round its numbers
            # and serialised again in the same key order.
            "text": [
                json.dumps(portable(json.loads(text)), separators=(",", ":"))
                for text in result["text"]
            ],
        }
        for result in results
    ]


def portable_snapshot(value):
    return {
        **value,
        "server": {
            **value["server"],
            "results": portable_results(value["server"]["results"]),
        },
    }


@pytest.fixture(scope="module")
def stored():
    return json.loads(STORED.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def fresh(nasa_store, tmp_path_factory):  # noqa: F811
    return default_path.snapshot(tmp_path_factory.mktemp("default_path"), nasa_store)


def test_the_stored_snapshot_of_main_is_the_reviewed_file():
    digest = hashlib.sha256(STORED.read_bytes()).hexdigest()
    assert digest == STORED_SHA256


def test_the_snapshot_code_uses_nothing_this_branch_added():
    """So that the same file runs on main and compares like with like."""
    source = Path(default_path.__file__).read_text(encoding="utf-8")
    for added in ("model_facing", "clock", "record_variant", "system_prompt_"):
        assert added not in source, added
    assert tuple(default_path.VARIANT_ENVIRONMENT) == tuple(model_facing.ENVIRONMENT)


def test_default_tool_list_is_byte_identical_to_main(stored, fresh):
    assert fresh["server"]["tools"] == stored["server"]["tools"]
    assert fresh["server"]["tools_as_sent"] == stored["server"]["tools_as_sent"]


def test_default_results_are_identical_to_main(stored, fresh):
    assert len(stored["server"]["results"]) == len(default_path.CALLS)
    now = portable_results(fresh["server"]["results"])
    before = portable_results(stored["server"]["results"])
    for new, old in zip(now, before):
        # "text" is the string the model receives.
        assert new["text"] == old["text"], old["tool"]
        assert new == old, old["tool"]
    assert {r["is_error"] for r in stored["server"]["results"]} == {True, False}


RUNS = (
    "mcp",
    "baseline",
    "mcp_empty_settings",
    "mcp_tool_round_trip",
    "mcp_multi_turn",
    "baseline_multi_turn",
    "mcp_endpoint_error",
)


def test_default_system_prompts_and_requests_are_byte_identical_to_main(stored, fresh):
    assert fresh["runner"]["system_prompts"] == stored["runner"]["system_prompts"]
    assert tuple(stored["runner"]["runs"]) == tuple(sorted(RUNS))
    for name in RUNS:
        now, before = fresh["runner"]["runs"][name], stored["runner"]["runs"][name]
        # Each request is the serialised payload, key order included.
        assert before["requests"], name
        assert all(isinstance(p, str) for p in before["requests"])
        assert now["requests"] == before["requests"], name
    runs = stored["runner"]["runs"]
    # The scenarios are what they claim to be.
    assert any('"role": "tool"' in p for p in runs["mcp_tool_round_trip"]["requests"])
    assert runs["mcp_multi_turn"]["requests"][-1].count('"role": "user"') == 2
    assert runs["mcp_endpoint_error"]["status"] == 1
    assert runs["mcp_empty_settings"]["requests"] == runs["mcp"]["requests"]


def test_default_evidence_has_the_same_keys_and_values_as_main(stored, fresh):
    for name in RUNS:
        now, before = fresh["runner"]["runs"][name], stored["runner"]["runs"][name]
        assert now["status"] == before["status"], name
        assert now["config_keys"] == before["config_keys"], name
        assert now["left_out"] == before["left_out"], name
        assert now["evidence"] == before["evidence"], name
        assert now.get("steps") == before.get("steps"), name
        assert now.get("regraded") == before.get("regraded"), name
    runs = stored["runner"]["runs"]
    assert runs["mcp_tool_round_trip"]["steps"]["evidence"]
    assert runs["mcp"]["regraded"]["status"] == 0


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


def test_main_run_here_gives_the_same_bytes_as_this_branch(tmp_path, stored, fresh):
    """Run the snapshot code on the files of main itself, here, and compare
    it with this branch and with the stored snapshot.

    Skipped where the commit is not in the local repository (a shallow copy).
    """
    git = shutil.which("git")
    known = git and subprocess.run(
        [git, "-C", str(ROOT), "cat-file", "-e", MAIN_COMMIT + "^{commit}"],
        capture_output=True,
    )
    if not known or known.returncode != 0:
        pytest.skip("commit %s of main is not available here" % MAIN_COMMIT[:7])
    archive = tmp_path / "main.tar"
    subprocess.run(
        [git, "-C", str(ROOT), "archive", "-o", str(archive), MAIN_COMMIT]
        + MAIN_FOLDERS,
        check=True,
    )
    checkout = tmp_path / "main"
    with tarfile.open(archive) as tar:
        tar.extractall(checkout)
    assert not (checkout / "src" / "mcp" / "model_facing.py").exists()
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
    main_now = out.read_text(encoding="utf-8")
    # Same machine, same interpreter: main and this branch, byte for byte.
    assert default_path.dumps(fresh) == main_now
    # And the stored file is main's output (numbers as in portable()).
    assert portable_snapshot(json.loads(main_now)) == portable_snapshot(stored)


def test_the_whole_default_snapshot_is_identical_to_main(stored, fresh):
    assert default_path.dumps(portable_snapshot(fresh)) == default_path.dumps(
        portable_snapshot(stored)
    )
    if platform.machine() == "arm64":
        # Where the stored file was written, not even the last digit differs.
        assert default_path.dumps(fresh) == STORED.read_text(encoding="utf-8")


def test_the_snapshot_would_notice_a_variant(
    nasa_store, tmp_path, monkeypatch
):  # noqa: F811
    """A setting that is on changes the snapshot, so the check has teeth."""
    monkeypatch.setenv(model_facing.RESULT_FORMAT_ENV, model_facing.COMPACT_V1)
    # snapshot() clears the variant settings itself; build the server part
    # directly with one of them on.
    changed = json.loads(json.dumps(default_path.server_side(nasa_store)))
    before = json.loads(STORED.read_text(encoding="utf-8"))["server"]
    assert changed["tools"] != before["tools"]
    assert changed["results"] != before["results"]
