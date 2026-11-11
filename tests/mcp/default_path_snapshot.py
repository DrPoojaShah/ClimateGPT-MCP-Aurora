"""Everything a default run sends to the model and writes, as one JSON value.

Used twice: run against a checkout of ``main`` to write the stored snapshot
(``python tests/mcp/default_path_snapshot.py OUT.json`` with PYTHONPATH set to
that checkout), and by tests/mcp/test_default_path_matches_main.py, which
builds the same value from this branch with every variant setting unset and
compares it with the stored one. It uses nothing that this branch added, so
the same file runs unchanged on ``main``.

Captured, with no setting of the opt-in variants in the environment:
  * the real server's tool list (names, descriptions, input schemas), also
    as one serialised string so that the order of the keys is compared;
  * the exact result text of one successful call per tool family and of two
    errors, against the validated GSA snapshot and a temporary NASA POWER
    store built by the unit-test helper;
  * the system prompts, and every request payload of offline runs of the
    runner over a fake transport: MCP and baseline mode, a tool round trip,
    two-turn conversations, an endpoint error that stops the run, and a run
    with the variant settings set to the empty string;
  * the exit status and the evidence of those runs (settings keys in file
    order, every value, the records, the steps evidence, and the evidence
    graded again with --regrade), without the fields that differ on every
    run or machine (times, latencies, the commit, the host, package versions,
    paths). Where those fields are is recorded, so a removed one is noticed.

Not covered: the live endpoint and the stdio transport (no request may be
sent), timeouts and their retry, the token gate, the request and round
limits, and questions from a bank file.
"""

import asyncio
import json
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

VARIANT_ENVIRONMENT = (
    "TEAM_AURORA_TOOL_DESCRIPTIONS",
    "TEAM_AURORA_RESULT_QUALIFICATIONS",
    "TEAM_AURORA_RESULT_FORMAT",
)
PLACE = "Fairfax, VA (GMU)"
AT_LOCATION = "get_global_solar_atlas_annual_pv_power_potential_at_location"
NASA_DAILY = "get_nasa_power_daily_solar_and_weather_at_location"
CALLS = [
    (AT_LOCATION, {"place": PLACE}),
    ("get_global_solar_atlas_annual_pv_power_potential_area_mean", {}),
    ("list_available_solar_and_weather_data_sources_and_locations", {}),
    (
        "compare_global_solar_atlas_pv_power_potential_between_locations",
        {"places": ["Madrid, Spain", "Nairobi, Kenya"]},
    ),
    (
        NASA_DAILY,
        {
            "place": PLACE,
            "parameters": ["solar_irradiance_all_sky", "air_temperature_mean"],
            "start_date": "2024-07-01",
            "end_date": "2024-07-05",
        },
    ),
    (
        "get_nasa_power_seasonal_cycle_at_location",
        {
            "place": PLACE,
            "parameter": "solar_irradiance_all_sky",
            "start_year": 2015,
            "end_year": 2024,
        },
    ),
    (
        "compare_nasa_power_periods_at_location",
        {
            "place": PLACE,
            "parameter": "solar_irradiance_all_sky",
            "period_1_start_year": 2015,
            "period_1_end_year": 2019,
            "period_2_start_year": 2020,
            "period_2_end_year": 2024,
        },
    ),
    # Two errors: an unknown place and an invalid date range.
    (AT_LOCATION, {"place": "Atlantis"}),
    (
        NASA_DAILY,
        {
            "place": PLACE,
            "parameters": ["solar_irradiance_all_sky"],
            "start_date": "2024-07-05",
            "end_date": "2024-07-01",
        },
    ),
]
# Evidence fields that differ on every run or machine, at any depth.
VOLATILE = frozenset(
    {
        "started_at",
        "finished_at",
        "request_at",
        "response_at",
        "latency_seconds",
        "total_latency_seconds",
        "commit",
        "tracked_files_clean",
        "python",
        "platform",
        "packages",
        "mcp_package_version",
        "out",
        "steps_out",
        "elapsed_seconds",
        "duration_seconds",
        "called_at",
        "evidence_file",
        "git_commit",
        "host",
        "timestamp",
        "request_latency_seconds",
        "run_latency_seconds",
    }
)


def _stable(value):
    if isinstance(value, dict):
        return {k: _stable(v) for k, v in value.items() if k not in VOLATILE}
    if isinstance(value, list):
        return [_stable(v) for v in value]
    return value


def server_side(store):
    """Tool list and result texts of the real server, in process."""
    import src.mcp.server as server_module

    os.environ["NASA_POWER_STORE"] = str(store)
    tools = asyncio.run(server_module.server.list_tools())
    listed = [
        {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.input_schema,
        }
        for tool in tools
    ]
    names = {tool["name"] for tool in listed}
    results = []
    for name, arguments in CALLS:
        if name not in names:
            raise SystemExit("no tool %s on this checkout" % name)
        result = asyncio.run(server_module.server.call_tool(name, arguments))
        results.append(
            {
                "tool": name,
                "arguments": arguments,
                "is_error": result.is_error,
                "text": [item.text for item in result.content],
                "structured_content": result.structured_content,
            }
        )
    # "tools_as_sent" keeps the key order, which sorted JSON would lose.
    return {"tools": listed, "tools_as_sent": json.dumps(listed), "results": results}


def _scenarios():
    """Offline runs: name -> (arguments, scripted responses, environment)."""
    from tests.unit.test_climategpt_mcp_nl import completion, message

    def calls(name, arguments):
        return completion(None, message((name, json.dumps(arguments)))["tool_calls"])

    two = ["--only", "Q01", "Q02", "--repeats", "2"]
    empty = {name: "" for name in VARIANT_ENVIRONMENT}
    return {
        "mcp": (["--mode", "mcp"] + two, (), {}),
        "baseline": (["--mode", "baseline"] + two, (), {}),
        # A variant setting that is set but empty is still off.
        "mcp_empty_settings": (["--mode", "mcp"] + two, (), empty),
        # One tool round trip (call, result, answer), with the steps evidence.
        "mcp_tool_round_trip": (
            ["--mode", "mcp", "--only", "Q01", "--steps"],
            (calls(AT_LOCATION, {"place": PLACE}),),
            {},
        ),
        # Two user turns in one conversation, the first with a tool call.
        "mcp_multi_turn": (
            ["--mode", "mcp", "--set", "pilot", "--only", "P-T01", "--steps"],
            (calls(AT_LOCATION, {"place": PLACE}), completion("About 4.01.")),
            {},
        ),
        "baseline_multi_turn": (
            ["--mode", "baseline", "--set", "pilot", "--only", "P-T01"],
            (),
            {},
        ),
        # The endpoint fails on the second request: the run stops.
        "mcp_endpoint_error": (
            ["--mode", "mcp"] + two,
            (
                completion("About 4.01 kWh/kWp/day."),
                {"outcome": "http_error", "http_status": 429},
            ),
            {},
        ),
    }


def _volatile_paths(value, path=""):
    """Where the left-out fields are, so that a missing one is still noticed."""
    found = set()
    if isinstance(value, dict):
        for key, item in value.items():
            here = "%s.%s" % (path, key)
            if key in VOLATILE:
                found.add(here)
            else:
                found |= _volatile_paths(item, here)
    elif isinstance(value, list):
        for item in value:
            found |= _volatile_paths(item, path + "[]")
    return found


def _evidence(path):
    text = path.read_text(encoding="utf-8")
    value = json.loads(text)
    return {
        "config_keys": list(value.get("config", {})),
        "left_out": sorted(_volatile_paths(value)),
        "evidence": _stable(value),
    }


def runner_side(work):
    """Requests, exit status and evidence of offline default runs."""
    import scripts.integration.climategpt_mcp_nl as runner
    from tests.unit.test_climategpt_mcp_nl import (
        FAKE_KEY,
        FakeClient,
        FakeTransport,
    )

    real_campaign = runner.run_campaign
    os.environ["CLIMATEGPT_TEAM_A_KEY"] = FAKE_KEY
    for name in ("CLIMATEGPT_BASE_URL", "CLIMATEGPT_MODEL"):
        os.environ.pop(name, None)
    runner.default_lock_dir = lambda: work / "lock"
    runs = {}
    try:
        for name, (arguments, responses, environment) in _scenarios().items():
            transport = FakeTransport(responses)

            async def offline(key, timeout, cases, transport=transport, **kwargs):
                return await real_campaign(
                    key,
                    timeout,
                    cases,
                    transport=transport,
                    mcp_session=FakeClient,
                    **kwargs,
                )

            runner.run_campaign = offline
            out = work / ("%s.json" % name)
            steps = work / ("%s-steps.json" % name)
            argv = ["--out", str(out), "--pause", "0"]
            for argument in arguments:
                argv += (
                    ["--steps-out", str(steps)] if argument == "--steps" else [argument]
                )
            os.environ.update(environment)
            try:
                # Called exactly as on main: no argument of this branch.
                status = runner.main(argv)
            except SystemExit as stop:
                status = "SystemExit %s" % stop.code
            finally:
                for variable in environment:
                    os.environ.pop(variable, None)
            runs[name] = {
                "status": status,
                # Serialised as the runner does, so the key order is kept.
                "requests": [json.dumps(p) for p in transport.payloads],
            }
            if out.exists():
                runs[name].update(_evidence(out))
            if steps.exists():
                runs[name]["steps"] = _evidence(steps)
            if out.exists() and name in ("mcp", "mcp_tool_round_trip"):
                # Grading again from the stored evidence (--regrade).
                again = work / ("%s-regraded.json" % name)
                status = runner.main(["--regrade", str(out), "--out", str(again)])
                regraded = _evidence(again)
                regraded["evidence"].pop("source", None)
                runs[name]["regraded"] = {"status": status, **regraded}
    finally:
        runner.run_campaign = real_campaign
    return {"system_prompts": dict(runner.SYSTEM_PROMPTS), "runs": runs}


def snapshot(work, store=None):
    """The default path of the checkout on sys.path, as a JSON value."""
    from tests.unit.test_nasa_power_analysis import build_store

    saved = {name: os.environ.get(name) for name in os.environ}
    for name in VARIANT_ENVIRONMENT:
        os.environ.pop(name, None)
    try:
        if store is None:
            store = build_store(work / "nasa_power", provisional_from=date(2024, 7, 4))
        value = {"server": server_side(store), "runner": runner_side(work)}
    finally:
        for name in set(os.environ) - set(saved):
            del os.environ[name]
        os.environ.update(saved)
    # Through JSON, so that the stored and the fresh value have the same types.
    return json.loads(json.dumps(value))


def dumps(value):
    return json.dumps(value, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        Path(sys.argv[1]).write_text(dumps(snapshot(Path(folder))), encoding="utf-8")
