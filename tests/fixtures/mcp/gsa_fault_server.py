"""Redirect real source paths inside a disposable child; never edit repo data."""

import csv
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from src.mcp import gsa_pilot_data  # noqa: E402
from src.mcp.server import server  # noqa: E402

if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="gsa-mcp-fault-") as directory:
        fault = sys.argv[1]
        path = Path(directory) / "private-source"
        if fault.startswith("csv-"):
            rows = gsa_pilot_data.load_pilot_rows()
            if fault == "csv-empty":
                path.write_text("")
            elif fault == "csv-header":
                path.write_text("unexpected,columns\n1,2\n")
            elif fault == "csv-truncated":
                path.write_text(
                    "place,status,pvout_annual,unit,query_lat,query_lon,cell_lat,cell_lon\nFairfax\n"
                )
            elif fault == "csv-quoting":
                path.write_text('"unterminated')
            elif fault != "csv-missing":
                if fault == "csv-status":
                    rows[0]["status"] = "data_access_failure"
                elif fault == "csv-nonfinite":
                    rows[0]["pvout_annual"] = "NaN"
                elif fault == "csv-masked-value":
                    rows[0]["status"] = "masked_nodata"
                elif fault == "csv-coordinate":
                    rows[0]["query_lat"] = "nan"
                elif fault == "csv-duplicate":
                    rows.append(rows[0])
                elif fault == "csv-unit":
                    rows[0]["unit"] = "wrong"
                else:
                    raise ValueError("Unknown CSV fault")
                with path.open("w", newline="") as handle:
                    writer = csv.DictWriter(handle, fieldnames=rows[0])
                    writer.writeheader()
                    writer.writerows(rows)
            gsa_pilot_data._DEFAULT_DATA_PATH = path
        else:
            contents = {
                "malformed": "{not valid json}",
                "shape": "[]",
                "metadata": '{"provider": {}, "layers": {}}',
            }
            if fault in contents:
                path.write_text(contents[fault])
            elif fault != "missing":
                raise ValueError("Unknown manifest fault")
            gsa_pilot_data._MANIFEST_PATH = path
        server.run(transport="stdio")
