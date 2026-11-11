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
import math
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
STORED_SHA256 = "4d5f7b271c25d2499d46e2723bf333e981cb0c1aa6d5ec7a8b9db3a1f09b0ec1"


def differences(now, before, path="", tolerant=False):
    """Where two JSON values differ: same keys in the same order, same types,
    same values.

    With `tolerant`, two floats are equal when they agree to nine significant
    digits. That is used only for the numbers of tool results compared with
    the stored snapshot, which was written on arm64: the means of the
    temporary NASA POWER store differ after the 12th digit on x86-64
    (0.04925877685455582 and 0.04925877685455493), on main as on this branch.
    """
    if isinstance(before, dict) and isinstance(now, dict):
        if list(now) != list(before):
            return ["%s: keys %s, not %s" % (path, list(now), list(before))]
        return [
            found
            for key in before
            for found in differences(now[key], before[key], path + "." + key, tolerant)
        ]
    if isinstance(before, list) and isinstance(now, list):
        if len(now) != len(before):
            return ["%s: %d items, not %d" % (path, len(now), len(before))]
        return [
            found
            for index, (new, old) in enumerate(zip(now, before))
            for found in differences(new, old, "%s[%d]" % (path, index), tolerant)
        ]
    if type(now) is not type(before):
        return ["%s: %r, not %r" % (path, now, before)]
    if tolerant and isinstance(before, float):
        same = math.isclose(now, before, rel_tol=1e-9, abs_tol=0.0)
    else:
        same = now == before
    return [] if same else ["%s: %r, not %r" % (path, now, before)]


def result_differences(now, before):
    """Tool results against the stored ones; "text" is parsed, so that the
    string the model receives is compared key by key, in order."""
    found = []
    if len(now) != len(before):
        return ["%d results, not %d" % (len(now), len(before))]
    for new, old in zip(now, before):
        where = old["tool"]
        parsed_new = {**new, "text": [json.loads(text) for text in new["text"]]}
        parsed_old = {**old, "text": [json.loads(text) for text in old["text"]]}
        found += differences(parsed_new, parsed_old, where, tolerant=True)
    return found


def snapshot_differences(now, before):
    """A whole snapshot against the stored one: exact, except the result numbers."""
    rest_now = {**now, "server": {**now["server"], "results": None}}
    rest_before = {**before, "server": {**before["server"], "results": None}}
    return differences(rest_now, rest_before) + result_differences(
        now["server"]["results"], before["server"]["results"]
    )


@pytest.fixture(scope="module")
def stored():
    return json.loads(STORED.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def fresh(nasa_store, tmp_path_factory):  # noqa: F811
    value = default_path.snapshot(tmp_path_factory.mktemp("default_path"), nasa_store)
    # As the stored file is read: keys sorted. The order of the keys that the
    # model sees is kept inside the serialised strings (results, requests,
    # the tool list), which are compared as they are or parsed in order.
    return json.loads(default_path.dumps(value))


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
    assert not result_differences(
        fresh["server"]["results"], stored["server"]["results"]
    )
    assert {r["is_error"] for r in stored["server"]["results"]} == {True, False}


def test_the_comparison_notices_a_changed_value_key_or_order():
    old = [{"tool": "t", "text": ['{"a":1.5,"b":[1,null]}'], "is_error": False}]

    def changed(text):
        return result_differences([{**old[0], "text": [text]}], old)

    assert not changed('{"a":1.5000000000001,"b":[1,null]}')
    assert changed('{"a":1.5001,"b":[1,null]}')
    assert changed('{"b":[1,null],"a":1.5}')
    assert changed('{"a":1.5,"b":[1]}')
    assert changed('{"a":1.5,"b":[1.0,null]}')
    assert changed('{"a":1.5,"b":[1,null],"c":2}')
    assert differences({"a": 1.5000000000001}, {"a": 1.5})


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
    # And the stored file is main's output.
    assert not snapshot_differences(json.loads(main_now), stored)


def test_the_whole_default_snapshot_is_identical_to_main(stored, fresh):
    assert not snapshot_differences(fresh, stored)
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
