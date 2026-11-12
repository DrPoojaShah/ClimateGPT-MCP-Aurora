"""The run date and wording of the system prompt (draft card, 10 November 2026).

Offline: a fake transport and a fake MCP client; no request is sent.
"""

import datetime
import hashlib
import json
import os

import pytest

from scripts.integration import climategpt_mcp_nl as runner
from scripts.integration.climategpt_mcp_nl import (
    AT_LOCATION,
    BASELINE_SYSTEM_PROMPT,
    MODE_BASELINE,
    MODE_MCP,
    SYSTEM_PROMPT,
)
from tests.unit.test_climategpt_mcp_nl import (
    FAKE_KEY,
    FakeClient,
    FakeTransport,
    completion,
    message,
)

UTC = datetime.timezone.utc
# The Campaign 1 prompts. A change here is a change to the frozen version.
FROZEN_SHA256 = {
    MODE_MCP: "9dfafc38daa3a9365daf550d9763fa079d7cbcd9cf9f44f6a3a6593c40948081",
    MODE_BASELINE: "4ac5b3ada2fbc274c3ae09e8cf9ce318d0d0239d538f4e8feca70b43db68d67e",
}
REAL_CAMPAIGN = runner.run_campaign


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class TickingClock:
    """A clock that moves 13 hours on every reading (it crosses midnight)."""

    def __init__(self, start):
        self.now = start
        self.readings = 0

    def __call__(self):
        self.readings += 1
        moment = self.now
        self.now += datetime.timedelta(hours=13)
        return moment


def run_main(monkeypatch, tmp_path, argv, clock, responses=()):
    """main() with the real campaign loop over a fake transport and client."""
    monkeypatch.setattr(runner, "default_lock_dir", lambda: tmp_path / "lock")
    monkeypatch.setenv("CLIMATEGPT_TEAM_A_KEY", FAKE_KEY)
    for name in ("CLIMATEGPT_BASE_URL", "CLIMATEGPT_MODEL"):
        monkeypatch.delenv(name, raising=False)
    transport = FakeTransport(responses)

    async def offline(key, timeout, cases, **kwargs):
        return await REAL_CAMPAIGN(
            key,
            timeout,
            cases,
            transport=transport,
            mcp_session=FakeClient,
            **kwargs,
        )

    monkeypatch.setattr(runner, "run_campaign", offline)
    out = tmp_path / "run.json"
    status = runner.main(["--out", str(out), "--pause", "0"] + argv, clock=clock)
    return status, transport.payloads, json.loads(out.read_text())


def system_messages(payloads):
    for payload in payloads:
        roles = [m["role"] for m in payload["messages"]]
        assert roles.count("system") == 1 and roles[0] == "system"
    return [payload["messages"][0]["content"] for payload in payloads]


# --------------------------------------------------------------------------- #
# The prompt text
# --------------------------------------------------------------------------- #


def test_default_prompts_are_the_frozen_campaign_1_prompts():
    assert runner.system_prompts() == runner.SYSTEM_PROMPTS
    assert runner.SYSTEM_PROMPTS == {
        MODE_MCP: SYSTEM_PROMPT,
        MODE_BASELINE: BASELINE_SYSTEM_PROMPT,
    }
    assert sha256(SYSTEM_PROMPT) == FROZEN_SHA256[MODE_MCP]
    assert sha256(BASELINE_SYSTEM_PROMPT) == FROZEN_SHA256[MODE_BASELINE]
    _, args = runner.parse_args(["--out", "x.json"])
    assert args.system_prompt_version == "frozen"
    assert args.system_prompt_date == "off"


def test_dated_prompt_has_the_iso_date_in_both_modes():
    prompts = runner.system_prompts(run_date="2026-11-10")
    for mode, frozen in runner.SYSTEM_PROMPTS.items():
        assert prompts[mode] == frozen + " Today's date is 2026-11-10 (UTC)."
    with pytest.raises(ValueError):
        runner.system_prompts(run_date="10 November 2026")


def test_the_date_is_the_utc_date_of_the_clock_reading():
    eastern = datetime.timezone(datetime.timedelta(hours=-5))
    late_evening = datetime.datetime(2026, 11, 10, 23, 30, tzinfo=eastern)
    assert runner.utc_date(late_evening) == "2026-11-11"
    assert runner.utc_date(datetime.datetime(2026, 11, 10, 0, 0, tzinfo=UTC)) == (
        "2026-11-10"
    )
    with pytest.raises(ValueError):
        runner.utc_date(datetime.datetime(2026, 11, 10, 12, 0))
    assert runner.run_clock().tzinfo is not None


def test_both_families_wording_names_both_sources_and_keeps_the_rules():
    frozen = runner.system_prompts()
    prompts = runner.system_prompts("v2-both-families")
    assert "NASA POWER" not in frozen[MODE_MCP]
    for words in ("Global Solar Atlas", "NASA POWER", "units", "do not invent"):
        assert words in prompts[MODE_MCP], words
    # The baseline has no tool sentence, so its wording stays the same.
    assert prompts[MODE_BASELINE] == BASELINE_SYSTEM_PROMPT
    dated = runner.system_prompts("v2-both-families", "2026-11-10")
    assert dated[MODE_MCP].endswith("Today's date is 2026-11-10 (UTC).")


# --------------------------------------------------------------------------- #
# A whole run
# --------------------------------------------------------------------------- #


def test_date_comes_from_the_run_clock_and_is_the_same_in_every_request(
    monkeypatch, tmp_path
):
    clock = TickingClock(datetime.datetime(2026, 11, 10, 22, 0, tzinfo=UTC))
    tool_call = completion(tool_calls=message((AT_LOCATION, "{}"))["tool_calls"])
    status, payloads, evidence = run_main(
        monkeypatch,
        tmp_path,
        ["--only", "Q01", "Q02", "--repeats", "2", "--system-prompt-date", "run"],
        clock,
        responses=[tool_call],
    )
    assert status == 0
    # Two questions, twice, and one of the runs needed a second request.
    assert len(payloads) == 5
    sent = system_messages(payloads)
    assert set(sent) == {SYSTEM_PROMPT + " Today's date is 2026-11-10 (UTC)."}
    # One reading for the whole run: a later reading would say 11 November.
    assert clock.readings == 1
    assert clock() > datetime.datetime(2026, 11, 11, tzinfo=UTC)

    config = evidence["config"]
    assert config["run_date_utc"] == "2026-11-10"
    assert config["run_date_in_system_prompt"] == "2026-11-10"
    assert config["system_prompt_date"] == "run"
    assert config["system_prompt"] == sent[0]
    assert config["system_prompt_sha256"] == sha256(sent[0])
    assert config["started_at"] == "2026-11-10T22:00:00+00:00"
    assert config["system_prompt_sha256_by_mode"][MODE_BASELINE] == sha256(
        BASELINE_SYSTEM_PROMPT + " Today's date is 2026-11-10 (UTC)."
    )


def test_a_different_clock_gives_a_different_date_and_hash(monkeypatch, tmp_path):
    argv = ["--only", "Q01", "--mode", "baseline", "--system-prompt-date", "run"]
    seen = {}
    for day in (10, 11):
        folder = tmp_path / str(day)
        folder.mkdir()
        _, payloads, evidence = run_main(
            monkeypatch,
            folder,
            argv,
            lambda day=day: datetime.datetime(2026, 11, day, 9, 0, tzinfo=UTC),
        )
        assert "Today's date is 2026-11-%d (UTC)." % day in system_messages(payloads)[0]
        seen[day] = evidence["config"]["system_prompt_sha256"]
    assert seen[10] != seen[11]


def test_a_multi_turn_run_keeps_one_dated_system_message(monkeypatch, tmp_path):
    bank = tmp_path / "bank.csv"
    source = runner.ROOT / "docs/testing/01A-151-question-generation/question_bank.csv"
    multi = [q for q in runner.load_bank(source) if q.get("history")][:1]
    assert multi, "the bank has multi-turn conversations (01A-169)"
    clock = TickingClock(datetime.datetime(2026, 12, 31, 23, 59, tzinfo=UTC))
    bank.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    _, payloads, _ = run_main(
        monkeypatch,
        tmp_path,
        ["--bank", str(bank), "--only", multi[0]["id"], "--system-prompt-date", "run"],
        clock,
    )
    assert len(payloads) == len(multi[0]["history"]) + 1
    assert set(system_messages(payloads)) == {
        SYSTEM_PROMPT + " Today's date is 2026-12-31 (UTC)."
    }


VARIANT_EVIDENCE_KEYS = {
    "system_prompt_version",
    "system_prompt_date",
    "run_date_utc",
    "run_date_in_system_prompt",
    "tools_sent_sha256",
    "nasa_power_dataset_version",
}


def test_default_run_sends_the_frozen_prompt_and_adds_nothing_to_the_evidence(
    monkeypatch, tmp_path
):
    for name in runner.VARIANT_SERVER_DEFAULTS:
        monkeypatch.delenv(name, raising=False)
    clock = TickingClock(datetime.datetime(2026, 11, 10, 22, 0, tzinfo=UTC))
    _, payloads, evidence = run_main(monkeypatch, tmp_path, ["--only", "Q01"], clock)
    assert system_messages(payloads) == [SYSTEM_PROMPT]
    config = evidence["config"]
    assert config["system_prompt"] == SYSTEM_PROMPT
    assert config["system_prompt_sha256"] == FROZEN_SHA256[MODE_MCP]
    # No key of the opt-in variants: the settings are those of main.
    assert not VARIANT_EVIDENCE_KEYS & set(config)
    assert not set(runner.VARIANT_SERVER_DEFAULTS) & set(config["mcp_server_settings"])


def test_the_frozen_control_can_record_its_settings_without_changing_a_request(
    monkeypatch, tmp_path
):
    for name in runner.VARIANT_SERVER_DEFAULTS:
        monkeypatch.delenv(name, raising=False)
    start = datetime.datetime(2026, 11, 10, 22, 0, tzinfo=UTC)
    _, plain, _ = run_main(
        monkeypatch, tmp_path, ["--only", "Q01"], TickingClock(start)
    )
    other = tmp_path / "recorded"
    other.mkdir()
    _, payloads, evidence = run_main(
        monkeypatch,
        other,
        ["--only", "Q01", "--record-variant-settings"],
        TickingClock(start),
    )
    assert payloads == plain
    config = evidence["config"]
    assert VARIANT_EVIDENCE_KEYS <= set(config)
    assert config["system_prompt_version"] == "frozen"
    assert config["system_prompt_date"] == "off"
    assert config["run_date_utc"] == "2026-11-10"
    assert config["run_date_in_system_prompt"] is None


def test_wording_version_is_sent_and_recorded(monkeypatch, tmp_path):
    clock = TickingClock(datetime.datetime(2026, 11, 10, 22, 0, tzinfo=UTC))
    _, payloads, evidence = run_main(
        monkeypatch,
        tmp_path,
        ["--only", "Q01", "--system-prompt-version", "v2-both-families"],
        clock,
    )
    assert system_messages(payloads) == [runner.BOTH_FAMILIES_SYSTEM_PROMPT]
    config = evidence["config"]
    assert config["system_prompt_version"] == "v2-both-families"
    assert config["system_prompt_sha256"] == sha256(runner.BOTH_FAMILIES_SYSTEM_PROMPT)


# --------------------------------------------------------------------------- #
# Model-facing server settings in the evidence
# --------------------------------------------------------------------------- #

VARIANT_SETTINGS = {
    "TEAM_AURORA_TOOL_DESCRIPTIONS": "short-v1",
    "TEAM_AURORA_RESULT_QUALIFICATIONS": "in-description",
    "TEAM_AURORA_RESULT_FORMAT": "compact-v1",
}


def test_variant_settings_reach_the_server_and_the_evidence(monkeypatch, tmp_path):
    for name in VARIANT_SETTINGS:
        monkeypatch.delenv(name, raising=False)
    assert not set(VARIANT_SETTINGS) & set(runner.server_env())
    clock = TickingClock(datetime.datetime(2026, 11, 10, 22, 0, tzinfo=UTC))
    _, _, default = run_main(
        monkeypatch, tmp_path, ["--only", "Q01", "--record-variant-settings"], clock
    )
    recorded = default["config"]["mcp_server_settings"]
    assert recorded["TEAM_AURORA_TOOL_DESCRIPTIONS"] == "frozen (default)"
    assert recorded["TEAM_AURORA_RESULT_QUALIFICATIONS"] == "in-result (default)"
    assert recorded["TEAM_AURORA_RESULT_FORMAT"] == "frozen (default)"
    assert len(default["config"]["tools_sent_sha256"]) == 64

    for name, value in VARIANT_SETTINGS.items():
        monkeypatch.setenv(name, value)
    assert {k: runner.server_env()[k] for k in VARIANT_SETTINGS} == VARIANT_SETTINGS
    folder = tmp_path / "variant"
    folder.mkdir()
    _, _, variant = run_main(monkeypatch, folder, ["--only", "Q01"], clock)
    recorded = variant["config"]["mcp_server_settings"]
    assert {k: recorded[k] for k in VARIANT_SETTINGS} == VARIANT_SETTINGS


def test_a_run_on_another_date_than_expected_stops_before_any_request(
    monkeypatch, tmp_path, capsys
):
    """A bank resolved for one date is not run on another (midnight passed)."""
    clock = TickingClock(datetime.datetime(2026, 11, 11, 0, 0, 5, tzinfo=UTC))
    argv = ["--only", "Q01", "--system-prompt-date", "run", "--expect-run-date"]
    monkeypatch.setattr(runner, "default_lock_dir", lambda: tmp_path / "lock")
    monkeypatch.setenv("CLIMATEGPT_TEAM_A_KEY", FAKE_KEY)

    async def must_not_run(*args, **kwargs):
        raise AssertionError("a request would have been sent")

    monkeypatch.setattr(runner, "run_campaign", must_not_run)
    out = tmp_path / "refused.json"
    with pytest.raises(SystemExit) as refused:
        runner.main(["--out", str(out)] + argv + ["2026-11-10"], clock=clock)
    assert refused.value.code == 2 and not out.exists()
    assert "not the expected 2026-11-10; no request was sent" in capsys.readouterr().err

    monkeypatch.setattr(runner, "run_campaign", REAL_CAMPAIGN)
    clock = TickingClock(datetime.datetime(2026, 11, 11, 0, 0, 5, tzinfo=UTC))
    status, payloads, evidence = run_main(
        monkeypatch, tmp_path, argv + ["2026-11-11"], clock
    )
    assert status == 0 and len(payloads) == 1
    assert evidence["config"]["run_date_utc"] == "2026-11-11"


# --------------------------------------------------------------------------- #
# --prompt-schema-variant: the one switch for the follow-up run
# --------------------------------------------------------------------------- #


def test_the_one_switch_turns_every_change_on_and_is_recorded(monkeypatch, tmp_path):
    for name in VARIANT_SETTINGS:
        monkeypatch.delenv(name, raising=False)
    clock = TickingClock(datetime.datetime(2026, 11, 20, 9, 0, tzinfo=UTC))
    status, payloads, evidence = run_main(
        monkeypatch,
        tmp_path,
        ["--only", "Q01", "--prompt-schema-variant", "all-five"],
        clock,
    )
    assert status == 0
    prompt = system_messages(payloads)[0]
    assert (
        prompt
        == runner.BOTH_FAMILIES_SYSTEM_PROMPT + " Today's date is 2026-11-20 (UTC)."
    )
    config = evidence["config"]
    assert config["prompt_schema_variant"] == "all-five"
    assert config["system_prompt_version"] == "v2-both-families"
    assert config["system_prompt_date"] == "run"
    assert config["run_date_in_system_prompt"] == "2026-11-20"
    assert config["system_prompt"] == prompt
    recorded = config["mcp_server_settings"]
    assert {k: recorded[k] for k in VARIANT_SETTINGS} == VARIANT_SETTINGS
    # The switch is the "all" variant of the comparison, and nothing is left
    # in the environment after the run.
    assert runner.PROMPT_SCHEMA_VARIANTS["all-five"]["server"] == VARIANT_SETTINGS
    assert not [name for name in VARIANT_SETTINGS if name in os.environ]
    # The settings are what the server started by a run would be given.
    args = runner.parse_args(["--out", "x", "--prompt-schema-variant", "all-five"])[1]
    environ = {}
    assert runner.apply_prompt_schema_variant(args, environ) is None
    assert {
        k: runner.server_env(environ)[k] for k in VARIANT_SETTINGS
    } == VARIANT_SETTINGS


def test_the_one_switch_is_off_by_default_and_adds_nothing(monkeypatch, tmp_path):
    for name in VARIANT_SETTINGS:
        monkeypatch.delenv(name, raising=False)
    clock = TickingClock(datetime.datetime(2026, 11, 20, 9, 0, tzinfo=UTC))
    _, payloads, evidence = run_main(monkeypatch, tmp_path, ["--only", "Q01"], clock)
    assert system_messages(payloads) == [runner.SYSTEM_PROMPTS[MODE_MCP]]
    assert "prompt_schema_variant" not in evidence["config"]
    assert not [name for name in VARIANT_SETTINGS if name in os.environ]


def test_the_one_switch_refuses_a_conflicting_single_setting(
    monkeypatch, tmp_path, capsys
):
    monkeypatch.setenv("TEAM_AURORA_RESULT_FORMAT", "frozen")
    monkeypatch.setenv("CLIMATEGPT_TEAM_A_KEY", FAKE_KEY)
    monkeypatch.setattr(runner, "default_lock_dir", lambda: tmp_path / "lock")

    async def must_not_run(*args, **kwargs):
        raise AssertionError("a request would have been sent")

    monkeypatch.setattr(runner, "run_campaign", must_not_run)
    out = tmp_path / "refused.json"
    with pytest.raises(SystemExit) as refused:
        runner.main(["--out", str(out), "--prompt-schema-variant", "all-five"])
    assert refused.value.code == 2 and not out.exists()
    assert "TEAM_AURORA_RESULT_FORMAT to compact-v1, but it is frozen" in (
        capsys.readouterr().err
    )


def test_the_planned_follow_up_switch_is_short_schemas_and_the_date(
    monkeypatch, tmp_path
):
    for name in VARIANT_SETTINGS:
        monkeypatch.delenv(name, raising=False)
    clock = TickingClock(datetime.datetime(2026, 11, 20, 9, 0, tzinfo=UTC))
    argv = ["--only", "Q01", "--prompt-schema-variant", "short-schemas-date"]
    status, payloads, evidence = run_main(monkeypatch, tmp_path, argv, clock)
    assert status == 0
    prompt = system_messages(payloads)[0]
    assert (
        prompt == runner.SYSTEM_PROMPTS[MODE_MCP] + " Today's date is 2026-11-20 (UTC)."
    )
    config = evidence["config"]
    assert config["prompt_schema_variant"] == "short-schemas-date"
    assert config["system_prompt_version"] == "frozen"
    recorded = config["mcp_server_settings"]
    assert recorded["TEAM_AURORA_TOOL_DESCRIPTIONS"] == "short-v1"
    assert recorded["TEAM_AURORA_RESULT_QUALIFICATIONS"] == "in-result (default)"
    assert recorded["TEAM_AURORA_RESULT_FORMAT"] == "frozen (default)"
    assert not [name for name in VARIANT_SETTINGS if name in os.environ]
