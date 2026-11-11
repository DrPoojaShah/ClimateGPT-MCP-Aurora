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
from pathlib import Path

import pytest

from src.mcp import model_facing
from tests.mcp import default_path_snapshot as default_path
from tests.mcp.test_model_facing_variants import nasa_store  # noqa: F401

STORED = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "mcp"
    / "default-path-main-1bc98e7.json"
)
STORED_SHA256 = "db6b11dcd7ab1b10045c5f2c60eed1174e3a3b0c6629e998db142ae9ccd68fd8"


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
    assert "model_facing" not in source
    assert tuple(default_path.VARIANT_ENVIRONMENT) == tuple(model_facing.ENVIRONMENT)


def test_default_tool_list_is_byte_identical_to_main(stored, fresh):
    assert fresh["server"]["tools"] == stored["server"]["tools"]
    assert fresh["server"]["tools_as_sent"] == stored["server"]["tools_as_sent"]


def test_default_results_are_byte_identical_to_main(stored, fresh):
    assert len(stored["server"]["results"]) == len(default_path.CALLS)
    for now, before in zip(fresh["server"]["results"], stored["server"]["results"]):
        # "text" is the exact string the model receives.
        assert now["text"] == before["text"], before["tool"]
        assert now == before, before["tool"]
    assert {r["is_error"] for r in stored["server"]["results"]} == {True, False}


def test_default_system_prompts_and_requests_are_byte_identical_to_main(stored, fresh):
    assert fresh["runner"]["system_prompts"] == stored["runner"]["system_prompts"]
    for mode in ("mcp", "baseline"):
        now, before = fresh["runner"]["runs"][mode], stored["runner"]["runs"][mode]
        assert before["requests"], mode
        # Each request is the serialised payload, key order included.
        assert all(isinstance(p, str) for p in before["requests"])
        assert now["requests"] == before["requests"], mode


def test_default_evidence_has_the_same_keys_and_values_as_main(stored, fresh):
    assert fresh["runner"]["server_env_passthrough_set"] == []
    for mode in ("mcp", "baseline"):
        now, before = fresh["runner"]["runs"][mode], stored["runner"]["runs"][mode]
        assert now["status"] == before["status"] == 0
        assert now["config_keys"] == before["config_keys"], mode
        assert now["evidence"] == before["evidence"], mode


def test_the_whole_default_snapshot_is_byte_identical_to_main(stored, fresh):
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
