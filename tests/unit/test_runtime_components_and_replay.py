"""Offline tests for the 01A-219 runtime breakdown and NASA POWER call replay."""

import json

from scripts.evaluation.replay_nasa_tool_calls import (
    DEFAULT_EVIDENCE,
    ROOT,
    daily_values,
    stored_calls,
)
from scripts.evaluation.runtime_components import run_components, summarise


def _at(seconds):
    return "2026-11-03T12:00:%06.3f+00:00" % seconds


def test_run_components_splits_model_pause_and_tool_time():
    result = {
        "started_at": _at(0),
        "finished_at": _at(20),
        "requests": [
            {"request_at": _at(2), "response_at": _at(5), "latency_seconds": 3.0},
            {"request_at": _at(13), "response_at": _at(19), "latency_seconds": 6.0},
        ],
        "tool_calls": [
            {
                "name": "get_nasa_power_seasonal_cycle_at_location",
                "called_at": _at(10.5),
            },
            {
                "name": "get_global_solar_atlas_annual_pv_power_potential_at_location",
                "called_at": _at(11),
            },
        ],
    }
    parts = run_components(result)
    assert parts["model"] == 9.0
    assert parts["pause"] == 2 + 2  # before each request
    assert parts["tool_nasa"] == 5.5
    assert parts["tool_other"] == 0.5
    assert round(parts["other"], 6) == 1.0
    assert parts["nasa_calls"] == parts["other_calls"] == 1


def test_summary_of_the_robustness_run_matches_the_card():
    item = summarise(ROOT / "docs/evaluation/01A-180/climategpt-mcp-2026-10-30.json")
    assert item["runs"] == 84 and item["requests"] == 168
    assert round(item["per_run_seconds"]["total"], 1) == 14.7
    assert round(item["share_percent"]["model"]) == 49
    assert round(item["share_percent"]["pause"]) == 27
    assert round(item["share_percent"]["tool_nasa"]) == 23
    assert round(item["nasa_call_seconds"]["median"], 1) == 5.7


def test_replay_reads_every_stored_nasa_call():
    calls = [c for path in DEFAULT_EVIDENCE for c in stored_calls(ROOT / path)]
    distinct = {json.dumps([c["name"], c["arguments"]], sort_keys=True) for c in calls}
    assert len(calls) == 453
    assert len(distinct) == 170
    assert all(c["name"].startswith(("get_nasa_power", "compare_nasa")) for c in calls)


def test_daily_values_read_both_output_layouts():
    compact = {
        "series": {
            "parameter_series": [
                {"layer": "T2M", "values": [["2020-01-15", 23.08, "available"]]}
            ]
        }
    }
    full = {
        "series": {
            "records": [
                {
                    "layer": "T2M",
                    "period_start": "2020-01-15",
                    "value": 23.08,
                    "status": "available",
                }
            ]
        }
    }
    assert (
        daily_values(compact)
        == daily_values(full)
        == [("T2M", "2020-01-15", 23.08, "available")]
    )
    assert daily_values({"records": []}) is None
    assert daily_values(None) is None
