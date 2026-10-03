"""Local reference fixture. Production GSA tools belong to the team server."""

from mcp.server import MCPServer

server = MCPServer(
    "Aurora connection reference",
    version="0.1.0",
    instructions="Connection validation only. No climate data or data tools available.",
)

if __name__ == "__main__":
    server.run(transport="stdio")
