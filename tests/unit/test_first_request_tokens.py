"""01A-178: what the first-request token report records about its inputs."""

from pathlib import Path

from scripts.evaluation import first_request_tokens as frt


def test_only_server_setting_values_are_reported():
    env = {
        "TEAM_AURORA_TOOL_DESCRIPTIONS": "short-v1",
        "CLIMATEGPT_API_KEY": "secret-value",
    }
    reported = frt.reported_settings(env)
    assert reported == {
        "TEAM_AURORA_TOOL_DESCRIPTIONS": "short-v1",
        "CLIMATEGPT_API_KEY": frt.NOT_RECORDED,
    }
    assert "secret-value" not in str(reported)


def test_checkout_is_reported_by_commit_not_path(tmp_path):
    assert frt.checkout_commit(tmp_path) is None
    commit = frt.checkout_commit(Path(frt.ROOT))
    assert commit is None or len(commit) == 40
