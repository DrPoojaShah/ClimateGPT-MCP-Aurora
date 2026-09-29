"""Probe contract checks without depending on the adapter's implementation."""

import asyncio
import json
import sys
from types import SimpleNamespace

import pytest

from scripts.mcp_validation import probe as probe_module
from scripts.mcp_validation.probe import _gsa_checks


class Result(SimpleNamespace):
    def model_dump(self, **kwargs):
        return vars(self)


class Client:
    def __init__(self, ignore_temporal=False, wrong_nodata=False, generic_error=False):
        self.ignore_temporal = ignore_temporal
        self.wrong_nodata = wrong_nodata
        self.generic_error = generic_error

    async def call_tool(self, name, arguments):
        unknown = arguments["place"] == "not-a-pilot-location"
        temporal = len(arguments) > 1
        error = unknown or (temporal and not self.ignore_temporal)
        nodata = arguments["place"] == "Reykjavik, Iceland"
        record = {
            "unit": "kWh/kWp/day",
            "resolution_arcsec": 30.0,
            "temporal_interpretation": "long_term_climatology",
            "temporal_resolution": "long_term",
            "period_start": None,
            "period_end": None,
            "source_id": "gsa",
            "layer": "PVOUT",
            "status": "unavailable" if nodata else "available",
            "value": None if nodata else 4.010000228881836,
            "reason": "masked_in_bounds" if nodata else None,
        }
        if nodata and self.wrong_nodata:
            record["value"] = 0
        if error:
            record = (
                None
                if self.generic_error
                else {"status": "error", "reason": "invalid_parameter", "value": None}
            )
        return Result(is_error=error, structured_content=record)


def test_all_calls_and_semantics_are_retained():
    calls, findings = asyncio.run(_gsa_checks(Client()))
    assert len(calls) == 5
    assert findings == []
    assert calls[1]["response"]["structured_content"]["value"] is None


def test_silent_temporal_success_is_a_failure():
    calls, findings = asyncio.run(_gsa_checks(Client(ignore_temporal=True)))
    assert len(calls) == 5
    assert findings == [
        "unsupported_daily: expected is_error=True",
        "unsupported_date: expected is_error=True",
    ]


def test_zero_imputation_is_a_failure():
    _, findings = asyncio.run(_gsa_checks(Client(wrong_nodata=True)))
    assert findings == ["nodata: unexpected value"]


def test_generic_errors_do_not_certify_request_semantics():
    calls, findings = asyncio.run(_gsa_checks(Client(generic_error=True)))
    assert len(calls) == 5
    assert findings == [
        f"{case}: missing invalid_parameter error envelope"
        for case in ("unknown_place", "unsupported_daily", "unsupported_date")
    ]


def test_real_server_probe_retains_semantics_and_closes():
    import sys
    from scripts.mcp_validation.probe import probe

    report = asyncio.run(
        probe([sys.executable, "-m", "src.mcp.server"], gsa_checks=True)
    )
    assert len(report["calls"]) == 5
    assert (
        report["calls"][0]["response"]["structured_content"]["value"]
        == 4.010000228881836
    )
    assert report["calls"][1]["response"]["structured_content"]["value"] is None
    assert report["checks"][-1] == "client_closed"
    assert report["status"] == ("failed" if report["findings"] else "passed")


@pytest.mark.parametrize("status,exit_code", [("failed", 1), ("passed", 0)])
def test_cli_preserves_semantic_report(
    monkeypatch, tmp_path, capsys, status, exit_code
):
    report = {
        "status": status,
        "calls": [{"case": "retained"}],
        "checks": ["client_closed"],
    }

    async def completed_probe(*args, **kwargs):
        return report

    output = tmp_path / "evidence.json"
    monkeypatch.setattr(probe_module, "probe", completed_probe)
    monkeypatch.setattr(sys, "argv", ["probe", "--output", str(output)])
    assert probe_module.main() == exit_code
    assert json.loads(output.read_text()) == report
    assert json.loads(capsys.readouterr().out) == report
