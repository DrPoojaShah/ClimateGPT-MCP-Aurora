"""HTTP transport for the Team Aurora MCP server (task 01A-214).

The server speaks MCP over stdio by default (the evaluation runner and the MCP
Inspector use it). This module adds the Streamable HTTP transport chosen by
Erasmus.ai for deployment: one MCP endpoint (``/mcp`` by default) and a health
check at ``/health``.

Settings come only from environment variables, so a container can set them
without a configuration file:

    MCP_HTTP_HOST           interface to listen on (default 127.0.0.1;
                            use 0.0.0.0 inside a container)
    MCP_HTTP_PORT           TCP port (default 8000)
    MCP_HTTP_PATH           MCP endpoint path (default /mcp)
    MCP_HTTP_ALLOWED_HOSTS  optional comma-separated Host header values the
                            server accepts (DNS rebinding protection), for
                            example "mcp.example.org,mcp.example.org:*"

The server needs no key, token or secret. Authentication is not done at the
MCP layer: the partner's gateway in front of the server handles it. The tools,
their schemas and their results are the same as over stdio.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse

HOST_ENV = "MCP_HTTP_HOST"
PORT_ENV = "MCP_HTTP_PORT"
PATH_ENV = "MCP_HTTP_PATH"
ALLOWED_HOSTS_ENV = "MCP_HTTP_ALLOWED_HOSTS"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
DEFAULT_PATH = "/mcp"
HEALTH_PATH = "/health"


@dataclass(frozen=True)
class HttpSettings:
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    path: str = DEFAULT_PATH
    allowed_hosts: tuple[str, ...] = ()


def http_settings(environ: Mapping[str, str] | None = None) -> HttpSettings:
    """Read and check the HTTP settings; raise ValueError with a clear message."""
    environ = os.environ if environ is None else environ

    host = environ.get(HOST_ENV, "").strip() or DEFAULT_HOST

    raw_port = environ.get(PORT_ENV, "").strip() or str(DEFAULT_PORT)
    try:
        port = int(raw_port)
    except ValueError:
        raise ValueError(f"{PORT_ENV} must be a whole number, got {raw_port!r}")
    if not 1 <= port <= 65535:
        raise ValueError(f"{PORT_ENV} must be between 1 and 65535, got {port}")

    path = environ.get(PATH_ENV, "").strip() or DEFAULT_PATH
    if not path.startswith("/") or any(c.isspace() for c in path):
        raise ValueError(f"{PATH_ENV} must start with '/' and contain no spaces")
    path = path.rstrip("/") or "/"
    if path in ("/", HEALTH_PATH):
        raise ValueError(f"{PATH_ENV} cannot be '/' or {HEALTH_PATH!r}")

    allowed = tuple(
        h.strip() for h in environ.get(ALLOWED_HOSTS_ENV, "").split(",") if h.strip()
    )
    return HttpSettings(host=host, port=port, path=path, allowed_hosts=allowed)


def transport_security(settings: HttpSettings) -> TransportSecuritySettings | None:
    """Host checking for the MCP endpoint.

    With MCP_HTTP_ALLOWED_HOSTS set, only those Host values are accepted. On a
    loopback address without it, the SDK's own localhost protection applies
    (None). Otherwise no Host check is made: the gateway in front decides.
    """
    if not settings.allowed_hosts:
        return None
    origins = [
        f"{scheme}://{h}"
        for h in settings.allowed_hosts
        for scheme in ("http", "https")
    ]
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=list(settings.allowed_hosts),
        allowed_origins=origins,
    )


def add_health_route(server, settings: HttpSettings) -> None:
    """Register GET /health: a plain status answer, no tool call and no data read."""

    async def health(request: Request) -> JSONResponse:
        return JSONResponse(
            {
                "status": "ok",
                "server": server.name,
                "version": server.version,
                "transport": "streamable-http",
                "mcp_path": settings.path,
            }
        )

    # _custom_starlette_routes is internal to the MCP SDK. It is safe while
    # mcp==2.2.0 is pinned in requirements-mcp.txt; recheck it on an upgrade.
    if not any(
        getattr(r, "path", None) == HEALTH_PATH for r in server._custom_starlette_routes
    ):
        server.custom_route(HEALTH_PATH, methods=["GET"], include_in_schema=False)(
            health
        )


def build_app(server, settings: HttpSettings):
    """The Starlette application served over HTTP."""
    add_health_route(server, settings)
    return server.streamable_http_app(
        streamable_http_path=settings.path,
        json_response=True,
        stateless_http=True,
        transport_security=transport_security(settings),
        host=settings.host,
    )


def run_http(server, settings: HttpSettings) -> None:
    """Serve the MCP endpoint and /health until the process is stopped."""
    import uvicorn

    app = build_app(server, settings)
    print(
        f"Team Aurora MCP server: http://{settings.host}:{settings.port}{settings.path}"
        f" (health: {HEALTH_PATH}; no authentication at the MCP layer)",
        flush=True,
    )
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="info")
