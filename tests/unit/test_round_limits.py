"""01A-217: opt-in per-case limits in the runner. Offline; no network, no MCP."""

import json

import pytest

from scripts.integration import climategpt_mcp_nl as runner
from scripts.integration.climategpt_mcp_nl import (
    AREA_MEAN,
    AT_LOCATION,
    MAX_ROUNDS,
    MODE_BASELINE,
    Limits,
    build_config,
    parse_args,
)
from tests.unit.test_climategpt_mcp_nl import (
    CASES,
    FakeClient,
    FakeTransport,
    completion,
    message,
    run,
)

FAIRFAX = json.dumps({"place": "Fairfax, VA (GMU)"})
MULTI_TURN = runner.ALL_CASES["P-T01"]  # two user turns


def tool_response(*calls):
    return completion(tool_calls=message(*calls)["tool_calls"])


def mcp(cases, responses, **kwargs):
    client = FakeClient()
    transport = FakeTransport(responses)
    outcome = run(cases, transport=transport, mcp_session=lambda: client, **kwargs)
    return outcome, client, transport


def tool_messages(transport_or_record):
    return [
        json.loads(m["content"])
        for m in transport_or_record["messages"]
        if m["role"] == "tool"
    ]


# --------------------------------------------------------------------------- #
# Defaults: Campaign 1 behaviour is unchanged
# --------------------------------------------------------------------------- #


def test_defaults_are_off_and_keep_the_frozen_per_turn_cap():
    assert MAX_ROUNDS == 4
    assert not Limits().active
    _, args = parse_args(["--out", "x.json"])
    assert not runner.limits_from_args(args).active
    config = build_config("mcp", args, "s", "f")
    assert "limits_01A_217" not in config
    assert config["max_model_requests_per_question"] == 4


def test_default_run_has_no_new_fields_and_same_max_rounds_failure():
    loop = [tool_response((AT_LOCATION, FAIRFAX))] * MAX_ROUNDS
    outcome, client, _ = mcp([CASES["Q01"]], loop)
    (rec,) = outcome["records"]
    assert rec["failure"] == "max_tool_rounds_exceeded"
    assert len(client.calls) == MAX_ROUNDS
    for field in ("stop_reason", "limit_reached", "skipped_tool_calls"):
        assert field not in rec
    for field in ("model_requests", "network_retries", "stopped_by_limit"):
        assert field not in outcome


def test_limits_reject_bad_values():
    with pytest.raises(ValueError):
        Limits(max_user_turns=0)
    with pytest.raises(ValueError):
        Limits(max_model_requests=True)
    with pytest.raises(TypeError):
        Limits(max_rounds=3)


@pytest.mark.parametrize(
    "flag",
    [
        "--max-user-turns",
        "--max-model-requests-per-case",
        "--max-tool-calls-per-response",
        "--max-duplicate-calls",
        "--max-network-retries",
    ],
)
def test_cli_rejects_non_positive_limits(flag):
    with pytest.raises(SystemExit):
        parse_args(["--out", "x.json", flag, "0"])


def test_cli_limits_reach_config():
    _, args = parse_args(
        [
            "--out",
            "x.json",
            "--max-user-turns",
            "5",
            "--max-tool-calls-per-response",
            "4",
        ]
    )
    config = build_config("mcp", args, "s", "f")
    assert config["limits_01A_217"] == {
        "max_user_turns": 5,
        "max_model_requests": None,
        "max_tool_calls_per_response": 4,
        "max_duplicate_calls": None,
        "max_network_retries": None,
    }


# --------------------------------------------------------------------------- #
# Stop reasons
# --------------------------------------------------------------------------- #


def test_max_user_turns_stops_before_the_extra_turn():
    responses = [completion("Fairfax is 4.01 kWh/kWp/day.")]
    outcome, _, transport = mcp(
        [MULTI_TURN], responses, limits=Limits(max_user_turns=1)
    )
    (rec,) = outcome["records"]
    assert len(transport.payloads) == 1
    assert rec["stop_reason"] == "max_turns"
    assert rec["failure"] == "limit_reached:max_turns"
    assert rec["final_response"] is None
    assert rec["verdict"] == "fail"
    assert rec["limit_reached"]["limit"] == "max_user_turns"
    assert outcome["stopped_by_limit"] == [
        {"question": "P-T01", "repeat": 1, "stop_reason": "max_turns"}
    ]
    assert outcome["aborted"] is None


def test_max_user_turns_at_or_above_case_length_changes_nothing():
    responses = [completion("Fairfax is 4.01."), completion("Virginia is 3.93.")]
    outcome, _, _ = mcp([MULTI_TURN], responses, limits=Limits(max_user_turns=5))
    (rec,) = outcome["records"]
    assert "stop_reason" not in rec
    assert rec["final_response"] == "Virginia is 3.93."


def test_model_request_cap_across_turns_gives_pending_calls_a_budget_response():
    responses = [
        tool_response((AT_LOCATION, FAIRFAX)),
        completion("Fairfax is 4.01 kWh/kWp/day."),
        tool_response((AREA_MEAN, json.dumps({"area_name": "Virginia"}))),
    ]
    outcome, client, transport = mcp(
        [MULTI_TURN],
        responses,
        limits=Limits(max_model_requests=3),
        record_reasoning=True,
    )
    (rec,) = outcome["records"]
    assert len(transport.payloads) == 3
    assert [n for n, _ in client.calls] == [AT_LOCATION]  # pending call not run
    assert rec["stop_reason"] == "budget"
    assert rec["limit_reached"]["limit"] == "max_model_requests"
    assert rec["skipped_tool_calls"][0]["name"] == AREA_MEAN
    budget = tool_messages(rec)[-1]["error"]
    assert budget["type"] == "evaluation_budget_reached"
    assert budget["stop_reason"] == "budget"
    # All steps are kept.
    assert len(rec["requests"]) == 3
    assert rec["earlier_turns"][0]["final_response"].startswith("Fairfax")


def test_max_tool_calls_per_response_runs_the_first_n_only():
    five = [(AT_LOCATION, json.dumps({"place": "P%d" % i})) for i in range(5)]
    outcome, client, _ = mcp(
        [CASES["Q01"]],
        [tool_response(*five)],
        limits=Limits(max_tool_calls_per_response=4),
        record_reasoning=True,
    )
    (rec,) = outcome["records"]
    assert len(client.calls) == 4
    assert len(rec["tool_calls"]) == 4
    assert [c["arguments"]["place"] for c in rec["skipped_tool_calls"]] == ["P4"]
    assert rec["stop_reason"] == "budget"
    assert rec["limit_reached"]["limit"] == "max_tool_calls_per_response"
    # Every tool_call_id in the assistant message has a tool reply.
    tool_ids = [m["tool_call_id"] for m in rec["messages"] if m["role"] == "tool"]
    assert len(tool_ids) == 5
    assert outcome["requests_sent"] == 1


def test_duplicate_loop_stops_the_repeated_identical_call():
    same = tool_response((AT_LOCATION, FAIRFAX))
    outcome, client, _ = mcp(
        [CASES["Q01"]], [same, same, same], limits=Limits(max_duplicate_calls=2)
    )
    (rec,) = outcome["records"]
    assert len(client.calls) == 2
    assert rec["stop_reason"] == "duplicate_loop"
    assert rec["failure"] == "limit_reached:duplicate_loop"
    assert rec["tool"]["verdict"] == "fail"
    assert outcome["requests_sent"] == 3


def test_different_arguments_are_not_a_duplicate():
    a = tool_response((AT_LOCATION, FAIRFAX))
    b = tool_response((AT_LOCATION, json.dumps({"place": "Berlin"})))
    outcome, client, _ = mcp(
        [CASES["Q01"]], [a, b, completion("ok")], limits=Limits(max_duplicate_calls=1)
    )
    (rec,) = outcome["records"]
    assert "stop_reason" not in rec
    assert len(client.calls) == 2


def test_per_turn_cap_reports_budget_when_limits_are_on():
    loop = [tool_response((AT_LOCATION, json.dumps({"place": i}))) for i in range(4)]
    outcome, _, _ = mcp([CASES["Q01"]], loop, limits=Limits(max_user_turns=5))
    (rec,) = outcome["records"]
    assert rec["failure"] == "max_tool_rounds_exceeded"
    assert rec["stop_reason"] == "budget"


def test_timeout_is_labelled_and_the_retry_policy_is_unchanged():
    timeout = {"outcome": "timeout"}
    outcome, _, transport = mcp(
        [CASES["Q01"]],
        [timeout, timeout],
        limits=Limits(max_user_turns=5),
        retry_cooldown=0,
    )
    (rec,) = outcome["records"]
    assert len(transport.payloads) == 2  # one retry, as before
    assert rec["stop_reason"] == "timeout"
    assert rec["verdict"] == "error"
    assert outcome["network_retries"] == 1
    assert outcome["model_requests"] == 1
    assert outcome["aborted"]["reason"] == "timeout"


def test_network_retries_are_counted_apart_with_their_own_ceiling():
    timeout = {"outcome": "timeout"}
    outcome, _, transport = mcp(
        [CASES["Q01"], CASES["Q02"]],
        [timeout, completion("4.01"), timeout],
        limits=Limits(max_network_retries=1),
        retry_cooldown=0,
    )
    # Q01: timeout + retry (success). Q02: timeout, ceiling reached, no retry.
    assert len(transport.payloads) == 3
    assert outcome["network_retries"] == 1
    assert outcome["model_requests"] == 2
    assert outcome["aborted"]["reason"] == "timeout"


def test_baseline_respects_turn_and_request_limits():
    transport = FakeTransport([completion("4.01")])
    outcome = run(
        [MULTI_TURN],
        mode=MODE_BASELINE,
        transport=transport,
        limits=Limits(max_model_requests=1),
    )
    (rec,) = outcome["records"]
    assert len(transport.payloads) == 1
    assert rec["stop_reason"] == "budget"
    assert rec["final_response"] is None
    assert rec["verdict"] == "fail"


def test_build_evidence_records_limit_counts():
    _, args = parse_args(["--out", "x.json", "--only", "Q01"])
    outcome = {
        "records": [],
        "requests_sent": 3,
        "request_errors": 0,
        "aborted": None,
        "model_requests": 2,
        "network_retries": 1,
        "stopped_by_limit": [],
    }
    evidence = runner.build_evidence("mcp", args, outcome, "s", "f")
    assert evidence["execution"]["model_requests"] == 2
    assert evidence["execution"]["network_retries"] == 1


# --------------------------------------------------------------------------- #
# Offline analysis (scripts/evaluation/round_limit_analysis.py)
# --------------------------------------------------------------------------- #


def test_analysis_counts_requests_turns_and_repeats(tmp_path):
    from scripts.evaluation import round_limit_analysis as ra

    call = {"name": AT_LOCATION, "arguments": {"place": "X"}, "request_index": 0}
    evidence = {
        "config": {"mode": "mcp"},
        "results": [
            {
                "id": "A",
                "repeat": 1,
                "history": ["q1", "q2"],
                "requests": [{}] * 6,
                "tool_calls": [call, call, call],
            },
            {
                "id": "B",
                "repeat": 1,
                "requests": [{}, {"timeout_retry": {}}],
                "tool_calls": [
                    {"name": AT_LOCATION, "arguments": {"p": i}, "request_index": 0}
                    for i in range(5)
                ],
            },
        ],
    }
    path = tmp_path / "e.json"
    path.write_text(json.dumps(evidence))
    s = ra.analyse(path)
    assert s["runs_over_3_requests"] == 1
    assert s["questions_over_5_requests"] == ["A"]
    assert s["runs_over_8_requests"] == 0
    assert s["runs_over_5_user_turns"] == 0
    assert s["network_retries"] == 1
    stops = {p["question"]: p["would_stop"] for p in s["would_stop"]}
    assert "duplicate_call>2" in stops["A"]
    assert "global_requests>5 (rejected option)" in stops["A"]
    assert stops["B"] == ["tool_calls_per_response>4"]
    assert "| `" in ra.to_markdown([s])


def test_stored_evidence_confirms_b253_and_b256_use_six_requests():
    from scripts.evaluation import round_limit_analysis as ra

    path = "docs/evaluation/01A-169/dry-run-mcp-2026-10-27-evidence.json"
    s = ra.analyse(runner.ROOT / path)
    assert s["questions_over_5_requests"] == ["B253", "B256"]
    assert s["multi_turn_runs"] == 14
    assert s["runs_over_5_user_turns"] == 0


# --------------------------------------------------------------------------- #
# Campaign 2 run command applies the agreed turn limit
# --------------------------------------------------------------------------- #


def test_campaign_2_command_applies_five_user_turns_and_keeps_per_turn_cap():
    import shlex
    import subprocess

    script = runner.ROOT / "scripts/evaluation/run_campaign_2.sh"
    printed = subprocess.run(
        ["bash", str(script), "--print-args"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    assert printed == ["--max-user-turns", "5"]
    text = script.read_text()
    assert '"${CAMPAIGN2_LIMIT_ARGS[@]}"' in text
    assert "--max-model-requests-per-case" not in text
    _, args = parse_args(["--out", "x.json"] + printed)
    limits = runner.limits_from_args(args)
    assert limits.max_user_turns == 5
    assert limits.max_model_requests is None
    assert MAX_ROUNDS == 4
    assert shlex.split("--max-user-turns 5") == printed


def test_campaign_2_command_refuses_to_run_before_the_re_freeze():
    import subprocess

    script = runner.ROOT / "scripts/evaluation/run_campaign_2.sh"
    result = subprocess.run(["bash", str(script)], capture_output=True, text=True)
    assert result.returncode == 2
    assert "01A-224" in result.stderr


def test_campaign_2_command_refuses_to_run_without_batch_ids(tmp_path):
    import subprocess

    script = runner.ROOT / "scripts/evaluation/run_campaign_2.sh"
    text = script.read_text()
    assert 'FROZEN_COMMIT=""' in text and 'MAX_REQUESTS=""' in text
    filled = text.replace('FROZEN_COMMIT=""', 'FROZEN_COMMIT="abc123"').replace(
        'MAX_REQUESTS=""', 'MAX_REQUESTS="100"'
    )
    copy = tmp_path / "run_campaign_2.sh"
    copy.write_text(filled)
    result = subprocess.run(
        ["bash", str(copy)],
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path)},
    )
    assert result.returncode == 2
    assert "ONLY not set" in result.stderr
    # Checked before anything that could send a request.
    assert text.index("ONLY not set") < text.index("source /etc/team-aurora/.env")
