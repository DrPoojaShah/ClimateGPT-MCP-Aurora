"""--campaign 2 (01A-229, Matt, 13 November 2026): one runner flag for the
Campaign 2 settings. No request is sent by these tests."""

import pytest

from scripts.integration import climategpt_mcp_nl as runner
from scripts.integration import conversation_memory as cm


def parsed(tmp_path, *extra):
    _, args = runner.parse_args(["--out", str(tmp_path / "e.json"), *extra])
    return args


def test_campaign_2_turns_on_exactly_the_short_schemas_date_and_the_memory(tmp_path):
    args = parsed(tmp_path, "--campaign", "2")
    environ = {}
    assert runner.apply_campaign(args, environ) is None
    assert args.prompt_schema_variant == "short-schemas-date"
    assert args.conversation_memory == cm.MODE_LEDGER
    assert args.memory_dialogue_turns == cm.DEFAULT_DIALOGUE_TURNS
    assert args.memory_max_facts == cm.DEFAULT_MAX_FACTS
    assert environ == {}  # the variant, applied next, sets the server settings
    assert runner.apply_prompt_schema_variant(args, environ) is None
    assert environ == {"TEAM_AURORA_TOOL_DESCRIPTIONS": "short-v1"}
    assert args.system_prompt_date == runner.PROMPT_DATE_RUN
    assert args.system_prompt_version == runner.PROMPT_VERSION_FROZEN
    # Nothing else of the card is on: qualifications and compact results off.
    assert "TEAM_AURORA_RESULT_FORMAT" not in environ
    assert "TEAM_AURORA_RESULT_QUALIFICATIONS" not in environ
    assert runner.memory_from_args(args) == cm.MemoryConfig(
        dialogue_turns=cm.DEFAULT_DIALOGUE_TURNS, max_facts=cm.DEFAULT_MAX_FACTS
    )


def test_campaign_2_is_recorded_with_each_resolved_setting(tmp_path):
    args = parsed(tmp_path, "--campaign", "2")
    runner.apply_campaign(args, {})
    runner.apply_prompt_schema_variant(args, {})
    args.run_date_utc = "2026-11-13"
    config = runner.build_config("mcp", args, "s", "f")
    assert config["campaign"] == 2
    assert config["campaign_settings"]["settings"] == {
        "prompt_schema_variant": "short-schemas-date",
        "conversation_memory": "ledger",
        "memory_dialogue_turns": cm.DEFAULT_DIALOGUE_TURNS,
        "memory_max_facts": cm.DEFAULT_MAX_FACTS,
    }
    assert config["campaign_settings"]["refused_server_settings"] == [
        "TEAM_AURORA_PLACE_CODES"
    ]
    assert config["prompt_schema_variant"] == "short-schemas-date"
    assert config["system_prompt_date"] == runner.PROMPT_DATE_RUN
    assert config["conversation_memory_01A_221"]["mode"] == "ledger"


def test_without_the_flag_nothing_changes_and_nothing_is_recorded(tmp_path):
    args = parsed(tmp_path)
    assert args.campaign is None
    before = vars(args).copy()
    environ = {"TEAM_AURORA_PLACE_CODES": "on"}  # not this flag's business
    assert runner.apply_campaign(args, environ) is None
    assert vars(args) == before and environ == {"TEAM_AURORA_PLACE_CODES": "on"}
    config = runner.build_config("mcp", args, "s", "f")
    assert "campaign" not in config and "campaign_settings" not in config


@pytest.mark.parametrize("value", ["on", "off", ""])
def test_campaign_2_refuses_place_codes_set_to_anything(tmp_path, value):
    args = parsed(tmp_path, "--campaign", "2")
    problem = runner.apply_campaign(args, {"TEAM_AURORA_PLACE_CODES": value})
    assert "TEAM_AURORA_PLACE_CODES" in problem
    assert args.prompt_schema_variant == runner.PROMPT_SCHEMA_VARIANT_OFF


@pytest.mark.parametrize(
    "extra, named",
    [
        (["--prompt-schema-variant", "all-five"], "--prompt-schema-variant"),
        (["--memory-max-facts", "10"], "--memory-max-facts"),
        (["--memory-dialogue-turns", "3"], "--memory-dialogue-turns"),
        (["--mode", "baseline"], "MCP mode only"),
    ],
)
def test_campaign_2_refuses_a_conflicting_explicit_setting(tmp_path, extra, named):
    args = parsed(tmp_path, "--campaign", "2", *extra)
    problem = runner.apply_campaign(args, {})
    assert problem and named in problem


def test_campaign_2_accepts_its_own_values_given_explicitly(tmp_path):
    args = parsed(
        tmp_path,
        "--campaign",
        "2",
        "--prompt-schema-variant",
        "short-schemas-date",
        "--conversation-memory",
        "ledger",
    )
    assert runner.apply_campaign(args, {}) is None


def test_the_cli_stops_before_any_request_on_a_refusal(tmp_path, monkeypatch):
    for target in runner.TARGETS.values():
        monkeypatch.setenv(target["key_env"], "not-a-real-key")
    monkeypatch.setenv("TEAM_AURORA_PLACE_CODES", "on")

    def no_request(*_a, **_k):
        raise AssertionError("a request was attempted")

    monkeypatch.setattr(runner, "request_json", no_request)
    with pytest.raises(SystemExit) as stopped:
        runner.main(["--out", str(tmp_path / "e.json"), "--campaign", "2"])
    assert stopped.value.code == 2
    assert not (tmp_path / "e.json").exists()


def test_campaign_2_only_number_accepted(tmp_path):
    with pytest.raises(SystemExit):
        parsed(tmp_path, "--campaign", "3")
    assert sorted(runner.CAMPAIGN_PRESETS) == [2]
