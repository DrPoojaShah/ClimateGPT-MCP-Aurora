"""01A-111: verify direct-versus-calculated metadata in real outputs.

Starts the Team Aurora MCP server over stdio, calls every GSA point and area
tool, converts the stored NASA POWER rows to output records, and checks that
data_basis and the aggregation fields say correctly whether a value was read
directly from the source or calculated by Team Aurora.

Usage (from the repository root, MCP environment):
    python scripts/validation/check_direct_vs_calculated.py --out evidence.json
"""

import argparse
import asyncio
import collections
import csv
import json
import sys
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.preprocessing import nasa_power_update as npu  # noqa: E402
from src.schema.output_record import validate_record  # noqa: E402

parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
parser.add_argument("--nasa-store", type=Path, default=npu.DEFAULT_STORE)
parser.add_argument("--out", type=Path, required=True)
ARGS = parser.parse_args()
NASA_STORE, OUT = ARGS.nasa_store, ARGS.out
TOLERANCE = 1e-12  # the 01A-64 CSV stores 16 significant digits
AGG_FIELDS = (
    "statistic",
    "aggregation_method",
    "weighting",
    "n_expected",
    "n_valid",
    "n_missing",
    "coverage",
    "completeness",
)
findings, checks = [], collections.Counter()


def check(ok, label, detail=""):
    checks[label] += 1
    if not ok:
        findings.append(f"{label}: {detail}")


async def gsa():
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "src.mcp.server"], cwd=str(ROOT)
    )
    async with Client(params) as client:
        tools = [t.name for t in (await client.list_tools()).tools]
        places = (
            await client.call_tool("list_gsa_pilot_places", {})
        ).structured_content
        areas = (await client.call_tool("list_gsa_areas", {})).structured_content
        places = places.get("result", places) if isinstance(places, dict) else places
        areas = areas.get("result", areas) if isinstance(areas, dict) else areas
        points = {}
        for place in places:
            r = await client.call_tool("get_gsa_pilot_pvout", {"place": place})
            points[place] = r.structured_content
        stats = {}
        for area in areas:
            r = await client.call_tool("get_gsa_area_statistic", {"area_name": area})
            stats[area] = r.structured_content
        return tools, points, stats


tools, points, stats = asyncio.run(gsa())

# reference: values extracted straight from the raw raster (01A-64) and from the GSA API
raster = {
    r["place"]: r
    for r in csv.DictReader(open(ROOT / "data/processed/pilot_pvout_values.csv"))
}

for place, rec in points.items():
    check(validate_record(rec) == [], "gsa point: passes schema validation", place)
    check(
        rec["record_kind"] == "point_value" and rec["data_basis"] == "cell_at_point",
        "gsa point: data_basis = cell_at_point",
        place,
    )
    check(
        all(rec[f] is None for f in AGG_FIELDS),
        "gsa point: all aggregation fields null",
        place,
    )
    ref = raster[place]
    if rec["status"] == "available":
        same = abs(float(ref["pvout_annual"]) - rec["value"]) < TOLERANCE
        check(
            same,
            "gsa point: value equals raw raster cell",
            f"{place} {rec['value']} vs {ref['pvout_annual']}",
        )
        check(
            abs(float(ref["cell_lat"]) - rec["cell_lat"]) < 1e-9
            and abs(float(ref["cell_lon"]) - rec["cell_lon"]) < 1e-9,
            "gsa point: cell centre equals raster cell",
            place,
        )
    else:
        check(
            rec["value"] is None and rec["reason"],
            "gsa point: unavailable has null value and reason",
            place,
        )

for area, rec in stats.items():
    check(validate_record(rec) == [], "gsa area: passes schema validation", area)
    check(
        rec["record_kind"] == "area_statistic"
        and rec["data_basis"] == "area_statistic",
        "gsa area: data_basis = area_statistic",
        area,
    )
    check(
        all(rec[f] is not None for f in AGG_FIELDS),
        "gsa area: all aggregation fields populated",
        area,
    )
    check(
        rec["n_valid"] + rec["n_missing"] == rec["n_expected"],
        "gsa area: n_valid + n_missing = n_expected",
        area,
    )
    check(
        abs(rec["n_valid"] / rec["n_expected"] - rec["coverage"]) < 1e-9,
        "gsa area: coverage = n_valid / n_expected",
        area,
    )

# NASA POWER: real stored rows converted to output records by the update workflow
pointer = npu.read_pointer(NASA_STORE)
rows = npu.read_rows(
    NASA_STORE / "versions" / pointer["dataset_version"] / npu.DATA_FILE
)
nasa = [npu.to_output_record(r, pointer["dataset_version"]) for r in rows]
bad = [r["record_id"] for r in nasa if validate_record(r)]
check(not bad, "nasa: every record passes schema validation", str(bad[:3]))
check(
    all(
        r["record_kind"] == "point_value" and r["data_basis"] == "grid_cell"
        for r in nasa
    ),
    "nasa: data_basis = grid_cell on every record",
)
check(
    all(all(r[f] is None for f in AGG_FIELDS) for r in nasa),
    "nasa: all aggregation fields null on every record",
)
check(
    all((r["value"] is None) == (r["status"] != "available") for r in nasa),
    "nasa: null value only when not available",
)

fairfax = points["Fairfax, VA (GMU)"]
area = next(iter(stats.values()))
nasa_ex = next(
    r
    for r in nasa
    if "fairfax" in r["record_id"]
    and r["layer"] == "ALLSKY_SFC_SW_DWN"
    and r["status"] == "available"
)
KEEP = (
    "record_id",
    "record_kind",
    "source_id",
    "source_version",
    "dataset_version",
    "layer",
    "value",
    "unit",
    "status",
    "reason",
    "data_basis",
    "query_lat",
    "query_lon",
    "cell_lat",
    "cell_lon",
    "area_name",
    "area_bbox",
    "resolution_arcsec",
    "temporal_interpretation",
    "period_start",
    "period_end",
    "provisional",
) + AGG_FIELDS

summary = {
    "task": "01A-111 - verify direct-versus-calculated output metadata",
    "result": "PASS" if not findings else "FAIL",
    "mcp_tools_listed": tools,
    "counts": {
        "gsa_point_responses": len(points),
        "gsa_point_available": sum(r["status"] == "available" for r in points.values()),
        "gsa_point_unavailable": sum(
            r["status"] != "available" for r in points.values()
        ),
        "gsa_area_responses": len(stats),
        "nasa_power_records": len(nasa),
        "nasa_power_available": sum(r["status"] == "available" for r in nasa),
        "nasa_power_dataset_version": pointer["dataset_version"],
    },
    "field_combinations": {
        "gsa_mcp": collections.Counter(
            f"{r['record_kind']} | {r['data_basis']} | {r['statistic']} | {r['aggregation_method']}"
            for r in list(points.values()) + list(stats.values())
        ),
        "nasa_power": collections.Counter(
            f"{r['record_kind']} | {r['data_basis']} | {r['statistic']} | {r['aggregation_method']}"
            for r in nasa
        ),
    },
    "checks_run": dict(checks),
    "findings": findings,
    "examples": {
        "direct_gsa": {k: fairfax[k] for k in KEEP},
        "calculated_gsa": {k: area[k] for k in KEEP},
        "direct_nasa_power": {k: nasa_ex[k] for k in KEEP},
    },
    "full_responses": {
        "direct_gsa": fairfax,
        "calculated_gsa": area,
        "direct_nasa_power": nasa_ex,
    },
}
OUT.write_text(json.dumps(summary, indent=2) + "\n")
print(
    json.dumps(
        {
            k: summary[k]
            for k in (
                "mcp_tools_listed",
                "counts",
                "field_combinations",
                "checks_run",
                "findings",
            )
        },
        indent=2,
    )
)
sys.exit(1 if findings else 0)
