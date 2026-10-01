"""Start the real GSA server against a deliberately broken records source.

Used by tests/mcp/test_gsa_server.py through the stdio transport. The fault is
injected only by pointing GSA_RECORDS_PATH at a disposable file; the committed
snapshot and data files are never modified.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

FAULTS = {
    "malformed": "{not valid json}",
    "shape": "[]",
    "empty": json.dumps({"metadata": {}, "records": []}),
    "not-object": json.dumps({"metadata": {}, "records": [1]}),
    "invalid-record": json.dumps({"metadata": {}, "records": [{"value": 0}]}),
}

if __name__ == "__main__":
    fault = sys.argv[1]
    with tempfile.TemporaryDirectory(prefix="gsa-mcp-fault-") as directory:
        path = Path(directory) / "private-source.json"
        if fault in FAULTS:
            path.write_text(FAULTS[fault])
        elif fault != "missing":
            raise ValueError(f"Unknown fault: {fault}")
        os.environ["GSA_RECORDS_PATH"] = str(path)
        from src.mcp.server import server  # noqa: E402

        server.run(transport="stdio")
