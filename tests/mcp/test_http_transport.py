"""HTTP transport of the Team Aurora MCP server (task 01A-214).

Each test starts ``python -m src.mcp.server --transport http`` as a real
subprocess on a free local port and talks to it with the official MCP client,
the same way the stdio tests do. The NASA POWER tools read a small synthetic
store written by the analysis tests' builder, so no network and no VM data are
needed. The same questions are asked over stdio and over HTTP and the results
must be identical.
"""

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from src.mcp.http_transport import (
    DEFAULT_HOST,
    DEFAULT_PATH,
    DEFAULT_PORT,
    HttpSettings,
    http_settings,
    transport_security,
)
from tests.unit.test_nasa_power_analysis import PLACE, build_store

ROOT = Path(__file__).resolve().parents[2]
TOOLS = {
    "compare_global_solar_atlas_pv_power_potential_between_locations",
    "get_global_solar_atlas_annual_pv_power_potential_at_location",
    "get_global_solar_atlas_annual_pv_power_potential_area_mean",
    "list_available_solar_and_weather_data_sources_and_locations",
    "get_nasa_power_daily_solar_and_weather_at_location",
    "get_nasa_power_seasonal_cycle_at_location",
    "compare_nasa_power_periods_at_location",
}
# At least one question per tool, plus one invalid request.
QUESTIONS = [
    (
        "get_global_solar_atlas_annual_pv_power_potential_at_location",
        {"place": "Fairfax, VA (GMU)"},
    ),
    (
        "get_global_solar_atlas_annual_pv_power_potential_area_mean",
        {"area_name": "Virginia bounding box"},
    ),
    (
        "compare_global_solar_atlas_pv_power_potential_between_locations",
        {"places": ["Fairfax, VA (GMU)", "Phoenix, US"]},
    ),
    ("list_available_solar_and_weather_data_sources_and_locations", {}),
    (
        "get_nasa_power_daily_solar_and_weather_at_location",
        {
            "place": PLACE,
            "parameters": ["solar_irradiance_all_sky", "air_temperature_mean"],
            "start_date": "2024-06-01",
            "end_date": "2024-06-07",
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
            "parameter": "air_temperature_mean",
            "period_1_start_year": 2015,
            "period_1_end_year": 2019,
            "period_2_start_year": 2020,
            "period_2_end_year": 2024,
        },
    ),
    (
        "get_global_solar_atlas_annual_pv_power_potential_at_location",
        {"place": "Atlantis"},
    ),
]


# --------------------------------------------------------------------- helpers
def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def get(url, headers=None):
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=5) as response:
        return response.status, json.loads(response.read())


def server_env(store, **extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("MCP_", "NASA_"))}
    env.update(NASA_POWER_STORE=str(store), **extra)
    return env


class HttpServer:
    """``python -m src.mcp.server --transport http`` on a free local port."""

    def __init__(self, env, path=DEFAULT_PATH):
        self.port = free_port()
        self.base = f"http://127.0.0.1:{self.port}"
        self.url = self.base + path
        env = {**env, "MCP_HTTP_PORT": str(self.port), "MCP_HTTP_PATH": path}
        self.process = subprocess.Popen(
            [sys.executable, "-m", "src.mcp.server", "--transport", "http"],
            cwd=ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

    def __enter__(self):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise AssertionError(self.process.stdout.read())
            try:
                status, _ = get(self.base + "/health")
                if status == 200:
                    return self
            except (urllib.error.URLError, ConnectionError, OSError):
                time.sleep(0.2)
        raise AssertionError("HTTP server did not answer /health within 20 s")

    def __exit__(self, *exc):
        self.process.terminate()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()


def exchange(server, questions, mode="auto"):
    """Discovery plus every question, over one client session."""

    async def run():
        async with asyncio.timeout(60):
            async with Client(server, mode=mode, read_timeout_seconds=20) as client:
                tools = (await client.list_tools()).tools
                results = [await client.call_tool(n, a) for n, a in questions]
                return tools, results

    return asyncio.run(run())


def stdio(env):
    return StdioServerParameters(
        command=sys.executable, args=["-m", "src.mcp.server"], cwd=str(ROOT), env=env
    )


def as_data(tools, results):
    schemas = {t.name: (t.description, t.input_schema) for t in tools}
    answers = [
        (r.is_error, r.structured_content, [c.text for c in r.content]) for r in results
    ]
    return schemas, answers


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    return build_store(tmp_path_factory.mktemp("nasa_store"))


# ---------------------------------------------------------------- settings
def test_defaults_are_local_and_need_no_secret():
    settings = http_settings({})
    assert settings == HttpSettings(DEFAULT_HOST, DEFAULT_PORT, DEFAULT_PATH, ())
    assert settings.host == "127.0.0.1"
    assert transport_security(settings) is None


def test_settings_come_from_the_environment():
    settings = http_settings(
        {
            "MCP_HTTP_HOST": "0.0.0.0",
            "MCP_HTTP_PORT": "9001",
            "MCP_HTTP_PATH": "/aurora/mcp/",
            "MCP_HTTP_ALLOWED_HOSTS": "mcp.example.org, mcp.example.org:*",
        }
    )
    assert settings == HttpSettings(
        "0.0.0.0", 9001, "/aurora/mcp", ("mcp.example.org", "mcp.example.org:*")
    )
    security = transport_security(settings)
    assert security.enable_dns_rebinding_protection is True
    assert security.allowed_hosts == ["mcp.example.org", "mcp.example.org:*"]


@pytest.mark.parametrize(
    "environ, message",
    [
        ({"MCP_HTTP_PORT": "eighty"}, "whole number"),
        ({"MCP_HTTP_PORT": "70000"}, "between 1 and 65535"),
        ({"MCP_HTTP_PORT": "0"}, "between 1 and 65535"),
        ({"MCP_HTTP_PATH": "mcp"}, "start with '/'"),
        ({"MCP_HTTP_PATH": "/health"}, "cannot be"),
        ({"MCP_HTTP_PATH": "/"}, "cannot be"),
    ],
)
def test_invalid_settings_are_refused(environ, message):
    with pytest.raises(ValueError, match=message):
        http_settings(environ)


def test_invalid_settings_stop_the_server_before_it_listens(store):
    result = subprocess.run(
        [sys.executable, "-m", "src.mcp.server", "--transport", "http"],
        cwd=ROOT,
        env=server_env(store, MCP_HTTP_PORT="eighty"),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 2
    assert "MCP_HTTP_PORT must be a whole number" in result.stderr


def test_unknown_transport_is_refused(store):
    result = subprocess.run(
        [sys.executable, "-m", "src.mcp.server"],
        cwd=ROOT,
        env=server_env(store, MCP_TRANSPORT="websocket"),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 2
    assert "must be stdio or http" in result.stderr


# ------------------------------------------------------------- HTTP server
def test_health_check_reports_the_endpoint(store):
    with HttpServer(server_env(store)) as server:
        status, body = get(server.base + "/health")
    assert status == 200
    assert body == {
        "status": "ok",
        "server": "Team Aurora Solar and Weather MCP Server",
        "version": body["version"],
        "transport": "streamable-http",
        "mcp_path": "/mcp",
    }


@pytest.mark.parametrize("mode", ["auto", "legacy"])
def test_http_lists_the_seven_tools(store, mode):
    with HttpServer(server_env(store)) as server:
        tools, _ = exchange(server.url, [], mode=mode)
    assert {t.name for t in tools} == TOOLS


def test_http_and_stdio_give_identical_tools_and_results(store):
    env = server_env(store)
    stdio_data = as_data(*exchange(stdio(env), QUESTIONS))
    with HttpServer(env) as server:
        http_data = as_data(*exchange(server.url, QUESTIONS))

    assert set(http_data[0]) == TOOLS
    assert http_data[0] == stdio_data[0]  # descriptions and input schemas
    assert http_data[1] == stdio_data[1]  # every answer, field by field
    # the questions really reached the data: an answer per tool, one error
    errors = [is_error for is_error, _, _ in http_data[1]]
    assert errors == [False] * 7 + [True]
    point, area, compare, sources, daily, seasonal, periods, unknown = [
        payload for _, payload, _ in http_data[1]
    ]
    assert point["status"] == area["status"] == "available"
    # 01A-216 compaction: two operand rows and one comparison, A minus B
    assert compare["status"] == "available" and len(compare["rows"]) == 2
    assert compare["summary"]["places"] == ["Fairfax, VA (GMU)", "Phoenix, US"]
    assert {s["source_id"] for s in sources["sources"]} == {"gsa", "nasa_power"}
    assert daily["series"]["dataset_version"] == "nasa-power-analysis-test"
    assert seasonal["status"] == periods["status"] == "available"
    assert unknown["reason"] == "invalid_parameter"


def test_custom_endpoint_path(store):
    with HttpServer(server_env(store), path="/aurora/mcp") as server:
        tools, _ = exchange(server.url, [])
    assert len(tools) == 7


def test_allowed_hosts_reject_other_host_headers(store):
    env = server_env(store, MCP_HTTP_ALLOWED_HOSTS="mcp.example.org")
    body = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/list",
            "params": {},
        }
    ).encode()
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    with HttpServer(env) as server:
        request = urllib.request.Request(
            server.url, data=body, headers=headers, method="POST"
        )
        with pytest.raises(urllib.error.HTTPError) as rejected:
            urllib.request.urlopen(request, timeout=5)
        allowed = urllib.request.Request(
            server.url,
            data=body,
            headers={**headers, "Host": "mcp.example.org"},
            method="POST",
        )
        try:
            urllib.request.urlopen(allowed, timeout=5)
            status = 200
        except urllib.error.HTTPError as exc:
            status = exc.code
    assert rejected.value.code == 421
    assert status != 421


def test_stdio_is_still_the_default(store):
    """Without --transport or MCP_TRANSPORT the server answers over stdio."""
    tools, results = exchange(stdio(server_env(store)), QUESTIONS[:1])
    assert {t.name for t in tools} == TOOLS
    assert results[0].is_error is False
