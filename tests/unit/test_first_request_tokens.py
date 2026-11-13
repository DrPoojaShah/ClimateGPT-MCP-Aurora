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


def test_other_team_aurora_names_are_not_reported():
    reported = frt.reported_settings({"TEAM_AURORA_API_KEY": "secret-value"})
    assert reported == {"TEAM_AURORA_API_KEY": frt.NOT_RECORDED}
    assert "secret-value" not in str(reported)


def test_checkout_is_reported_by_commit_not_path(tmp_path):
    assert frt.checkout_commit(tmp_path) is None
    commit = frt.checkout_commit(Path(frt.ROOT))
    assert commit is None or len(commit) == 40


SECRET = "sk-test-0123456789abcdef"


def _offline(monkeypatch):
    """Run main() without a tokenizer file, a server or a model."""
    tool = {
        "name": "get_example",
        "description": "Example tool.",
        "input_schema": {"type": "object", "properties": {}},
    }
    monkeypatch.setattr(frt, "verify_sha256", lambda path, digest: None)
    monkeypatch.setattr(frt, "load_tokenizer", lambda path: lambda text: len(text))
    monkeypatch.setattr(
        frt, "load_chat_template", lambda path: lambda m, f: repr((m, f))
    )
    monkeypatch.setattr(frt, "list_tools", lambda checkout, env: [tool])


def test_secret_in_env_reaches_neither_stdout_nor_report(monkeypatch, tmp_path, capsys):
    _offline(monkeypatch)
    out = tmp_path / "report.json"
    code = frt.main(
        [
            "--tokenizer",
            str(tmp_path / "tokenizer.json"),
            "--chat-template",
            str(tmp_path / "tokenizer_config.json"),
            "--env",
            f"CLIMATEGPT_API_KEY={SECRET}",
            "--env",
            "TEAM_AURORA_TOOL_DESCRIPTIONS=short-v1",
            "--out",
            str(out),
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    report = out.read_text(encoding="utf-8")
    assert SECRET not in captured.out + captured.err
    assert SECRET not in report
    assert '"CLIMATEGPT_API_KEY": "(value not recorded)"' in report
    assert '"TEAM_AURORA_TOOL_DESCRIPTIONS": "short-v1"' in report


def test_secret_in_malformed_env_is_not_echoed(monkeypatch, tmp_path, capsys):
    _offline(monkeypatch)
    try:
        frt.main(
            [
                "--tokenizer",
                str(tmp_path / "t.json"),
                "--chat-template",
                str(tmp_path / "c.json"),
                "--env",
                f"climategpt_api_key={SECRET}",
            ]
        )
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("a malformed --env name must be rejected")
    captured = capsys.readouterr()
    assert SECRET not in captured.out + captured.err


def test_team_aurora_secret_reaches_neither_stdout_nor_report(
    monkeypatch, tmp_path, capsys
):
    _offline(monkeypatch)
    out = tmp_path / "report.json"
    code = frt.main(
        [
            "--tokenizer",
            str(tmp_path / "tokenizer.json"),
            "--chat-template",
            str(tmp_path / "tokenizer_config.json"),
            "--env",
            f"TEAM_AURORA_API_KEY={SECRET}",
            "--out",
            str(out),
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert SECRET not in captured.out + captured.err
    assert SECRET not in out.read_text(encoding="utf-8")


def test_env_entry_without_equals_is_not_echoed(monkeypatch, tmp_path, capsys):
    _offline(monkeypatch)
    try:
        frt.main(
            [
                "--tokenizer",
                str(tmp_path / "t.json"),
                "--chat-template",
                str(tmp_path / "c.json"),
                "--env",
                SECRET,
            ]
        )
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("an --env entry without = must be rejected")
    captured = capsys.readouterr()
    assert SECRET not in captured.out + captured.err


def test_allowlisted_setting_with_unknown_value_is_not_reported():
    reported = frt.reported_settings(
        {
            "TEAM_AURORA_TOOL_DESCRIPTIONS": "sk-review-test-secret",
            "TEAM_AURORA_RESULT_FORMAT": "compact-v1",
        }
    )
    assert reported == {
        "TEAM_AURORA_TOOL_DESCRIPTIONS": frt.NOT_AN_OPTION,
        "TEAM_AURORA_RESULT_FORMAT": "compact-v1",
    }


def test_secret_value_of_allowlisted_setting_reaches_neither_stdout_nor_report(
    monkeypatch, tmp_path, capsys
):
    _offline(monkeypatch)
    out = tmp_path / "report.json"
    code = frt.main(
        [
            "--tokenizer",
            str(tmp_path / "tokenizer.json"),
            "--chat-template",
            str(tmp_path / "tokenizer_config.json"),
            "--env",
            f"TEAM_AURORA_TOOL_DESCRIPTIONS={SECRET}",
            "--out",
            str(out),
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert SECRET not in captured.out + captured.err
    assert SECRET not in out.read_text(encoding="utf-8")
