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

RASTER_VALUES = ROOT / "data/processed/pilot_pvout_values.csv"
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


class Checks:
    """Counts the checks run and keeps the ones that failed."""

    def __init__(self):
        self.run = collections.Counter()
        self.findings = []

    def check(self, ok, label, detail=""):
        self.run[label] += 1
        if not ok:
            self.findings.append(f"{label}: {detail}")


async def call_gsa_tools():
    """Call every GSA tool through the MCP server and return the responses."""
    location_tool = "get_global_solar_atlas_annual_pv_power_potential_at_location"
    area_tool = "get_global_solar_atlas_annual_pv_power_potential_area_mean"
    list_tool = "list_global_solar_atlas_available_pv_power_potential_geographies"
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "src.mcp.server"], cwd=str(ROOT)
    )
    async with Client(params) as client:
        tools = [t.name for t in (await client.list_tools()).tools]
        places = (
            await client.call_tool(
                list_tool,
                {"geography_type": "location"},
            )
        ).structured_content
        areas = (
            await client.call_tool(
                list_tool,
                {"geography_type": "area"},
            )
        ).structured_content
        places = places.get("result", places) if isinstance(places, dict) else places
        areas = areas.get("result", areas) if isinstance(areas, dict) else areas
        points = {}
        for place in places:
            result = await client.call_tool(location_tool, {"place": place})
            points[place] = result.structured_content
        stats = {}
        for area in areas:
            result = await client.call_tool(area_tool, {"area_name": area})
            stats[area] = result.structured_content
        return tools, points, stats


def check_gsa_points(checks, points):
    # reference: values extracted straight from the raw raster (01A-64)
    with open(RASTER_VALUES, newline="", encoding="utf-8") as handle:
        raster = {r["place"]: r for r in csv.DictReader(handle)}
    for place, rec in points.items():
        checks.check(
            validate_record(rec) == [], "gsa point: passes schema validation", place
        )
        checks.check(
            rec["record_kind"] == "point_value"
            and rec["data_basis"] == "cell_at_point",
            "gsa point: data_basis = cell_at_point",
            place,
        )
        checks.check(
            all(rec[f] is None for f in AGG_FIELDS),
            "gsa point: all aggregation fields null",
            place,
        )
        ref = raster[place]
        if rec["status"] == "available":
            same = abs(float(ref["pvout_annual"]) - rec["value"]) < TOLERANCE
            checks.check(
                same,
                "gsa point: value equals raw raster cell",
                f"{place} {rec['value']} vs {ref['pvout_annual']}",
            )
            checks.check(
                abs(float(ref["cell_lat"]) - rec["cell_lat"]) < 1e-9
                and abs(float(ref["cell_lon"]) - rec["cell_lon"]) < 1e-9,
                "gsa point: cell centre equals raster cell",
                place,
            )
        else:
            checks.check(
                rec["value"] is None and rec["reason"],
                "gsa point: unavailable has null value and reason",
                place,
            )


def check_gsa_areas(checks, stats):
    for area, rec in stats.items():
        checks.check(
            validate_record(rec) == [], "gsa area: passes schema validation", area
        )
        checks.check(
            rec["record_kind"] == "area_statistic"
            and rec["data_basis"] == "area_statistic",
            "gsa area: data_basis = area_statistic",
            area,
        )
        checks.check(
            all(rec[f] is not None for f in AGG_FIELDS),
            "gsa area: all aggregation fields populated",
            area,
        )
        checks.check(
            rec["n_valid"] + rec["n_missing"] == rec["n_expected"],
            "gsa area: n_valid + n_missing = n_expected",
            area,
        )
        checks.check(
            abs(rec["n_valid"] / rec["n_expected"] - rec["coverage"]) < 1e-9,
            "gsa area: coverage = n_valid / n_expected",
            area,
        )


def load_nasa_records(store):
    """Stored NASA POWER rows as output records, built by the update workflow."""
    pointer = npu.read_pointer(store)
    if pointer is None:
        raise SystemExit(
            f"No NASA POWER dataset in {store}. Create one first, for example:\n"
            "  python -m src.preprocessing.nasa_power_update "
            f"--store {store} --initial-start 20260901"
        )
    version = pointer["dataset_version"]
    rows = npu.read_rows(Path(store) / "versions" / version / npu.DATA_FILE)
    return version, [npu.to_output_record(r, version) for r in rows]


def check_nasa(checks, nasa):
    bad = [r["record_id"] for r in nasa if validate_record(r)]
    checks.check(not bad, "nasa: every record passes schema validation", str(bad[:3]))
    checks.check(
        all(
            r["record_kind"] == "point_value" and r["data_basis"] == "grid_cell"
            for r in nasa
        ),
        "nasa: data_basis = grid_cell on every record",
    )
    checks.check(
        all(all(r[f] is None for f in AGG_FIELDS) for r in nasa),
        "nasa: all aggregation fields null on every record",
    )
    checks.check(
        all((r["value"] is None) == (r["status"] != "available") for r in nasa),
        "nasa: null value only when not available",
    )


def combinations(records):
    return collections.Counter(
        " | ".join(
            str(r[k])
            for k in ("record_kind", "data_basis", "statistic", "aggregation_method")
        )
        for r in records
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--nasa-store", type=Path, default=npu.DEFAULT_STORE)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    version, nasa = load_nasa_records(args.nasa_store)
    tools, points, stats = asyncio.run(call_gsa_tools())

    checks = Checks()
    check_gsa_points(checks, points)
    check_gsa_areas(checks, stats)
    check_nasa(checks, nasa)

    fairfax = points["Fairfax, VA (GMU)"]
    area = next(iter(stats.values()))
    nasa_example = next(
        r
        for r in nasa
        if "fairfax" in r["record_id"]
        and r["layer"] == "ALLSKY_SFC_SW_DWN"
        and r["status"] == "available"
    )
    available = sum(r["status"] == "available" for r in points.values())
    summary = {
        "task": "01A-111 - verify direct-versus-calculated output metadata",
        "result": "PASS" if not checks.findings else "FAIL",
        "mcp_tools_listed": tools,
        "counts": {
            "gsa_point_responses": len(points),
            "gsa_point_available": available,
            "gsa_point_unavailable": len(points) - available,
            "gsa_area_responses": len(stats),
            "nasa_power_records": len(nasa),
            "nasa_power_available": sum(r["status"] == "available" for r in nasa),
            "nasa_power_dataset_version": version,
        },
        "field_combinations": {
            "gsa_mcp": combinations(list(points.values()) + list(stats.values())),
            "nasa_power": combinations(nasa),
        },
        "checks_run": dict(checks.run),
        "findings": checks.findings,
        "examples": {
            "direct_gsa": {k: fairfax[k] for k in KEEP},
            "calculated_gsa": {k: area[k] for k in KEEP},
            "direct_nasa_power": {k: nasa_example[k] for k in KEEP},
        },
        "full_responses": {
            "direct_gsa": fairfax,
            "calculated_gsa": area,
            "direct_nasa_power": nasa_example,
        },
    }
    args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    shown = ("mcp_tools_listed", "counts", "field_combinations", "checks_run")
    print(json.dumps({k: summary[k] for k in shown + ("findings",)}, indent=2))
    return 1 if checks.findings else 0


if __name__ == "__main__":
    sys.exit(main())
