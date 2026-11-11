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
  * the system prompts, and every request payload of an offline run of the
    runner (MCP and baseline mode) over a fake transport;
  * the evidence of those runs: every settings key and value, and the
    records, without the fields that differ on every run (times, the commit,
    package versions, paths).
"""

import asyncio
import inspect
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


def runner_side(work):
    """Requests and evidence of an offline default run in each mode."""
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
        for mode in ("mcp", "baseline"):
            transport = FakeTransport(())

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
            out = work / ("%s.json" % mode)
            argv = ["--mode", mode, "--out", str(out), "--pause", "0"]
            argv += ["--only", "Q01", "Q02", "--repeats", "2"]
            # main() on this branch takes the run clock; on main it does not.
            if "clock" in inspect.signature(runner.main).parameters:
                status = runner.main(argv, clock=runner.run_clock)
            else:
                status = runner.main(argv)
            evidence = json.loads(out.read_text(encoding="utf-8"))
            runs[mode] = {
                "status": status,
                # Serialised as the runner does, so the key order is kept.
                "requests": [json.dumps(p) for p in transport.payloads],
                "config_keys": list(evidence["config"]),
                "evidence": _stable(evidence),
            }
    finally:
        runner.run_campaign = real_campaign
    return {
        "system_prompts": dict(runner.SYSTEM_PROMPTS),
        "server_env_passthrough_set": sorted(
            name for name in runner.server_env() if name in VARIANT_ENVIRONMENT
        ),
        "runs": runs,
    }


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
