"""Launch the real server with a child-local broken manifest for fault testing."""

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from src.mcp import gsa_pilot_data  # noqa: E402
from src.mcp.server import server  # noqa: E402

if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="gsa-mcp-fault-") as directory:
        path = Path(directory) / "manifest.json"
        if sys.argv[1] == "malformed":
            path.write_text("{not valid json}")
        elif sys.argv[1] != "missing":
            raise ValueError("Unknown fault scenario")
        gsa_pilot_data._MANIFEST_PATH = path
        server.run(transport="stdio")
