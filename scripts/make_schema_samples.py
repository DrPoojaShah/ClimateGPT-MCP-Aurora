"""Write one sample file per serialisation for the generic output schema (01A-76).

Usage:
    python -m scripts.make_schema_samples

Writes docs/schema/samples/. Values are real and come from committed evidence
(sources noted per record), so the samples do not need data/ to exist.
Parquet is written only when pyarrow is installed.
"""

import csv
import json
from pathlib import Path

from src.schema.output_record import FIELDS, SCHEMA_VERSION, validate_record

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "schema" / "samples"
STEM = "output_records"

GSA_VERSION = "gsa-v2.2.68-2026-05-06"
POWER_VERSION = "power-daily-v2.10.0-2026-09-25"
GSA_YEARLY = "World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF"
GSA_MONTHLY = "World_PVOUT_GISdata_LTAm_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF"
GSA_PERIOD = (
    "long-term average; regional window 1994-2025 to 2019-2025; provider release 2026"
)
VIRGINIA_BBOX = "-83.6754,36.5407,-75.2422,39.4660"  # west,south,east,north (01A-65)

METADATA = {
    "schema_version": SCHEMA_VERSION,
    "crs": "EPSG:4326",
    "adr": "docs/adr/0002-generic-output-schema.md",
    "requirements": "docs/requirements/01A-74-consumer-output-requirements.md",
    "datasets": {
        GSA_VERSION: {
            "source": "Global Solar Atlas 2.0 (Solargis for World Bank/ESMAP)",
            "model_version": "v2.2.68",
            "release": "2026-05",
            "source_file_date": "2026-05-06",
            "licence": "CC BY 4.0 with the Global Solar Atlas terms of use",
            "attribution": (
                "Data obtained from the Global Solar Atlas 2.0, a free, web-based "
                "application developed and operated by the company Solargis s.r.o. "
                "on behalf of the World Bank Group, utilizing Solargis data, with "
                "funding provided by the Energy Sector Management Assistance Program "
                "(ESMAP). For additional information: https://globalsolaratlas.info"
            ),
            "definition": (
                "PVOUT: PV power potential of a reference 1 kWp fixed, optimally "
                "tilted crystalline-silicon system (long-term daily average)."
            ),
            "coverage": "60S-60N (65N west of 40E); Iceland absent",
            "manifest": "docs/provenance/gsa_manifest.json",
        },
        POWER_VERSION: {
            "source": "NASA POWER Daily API",
            "api_version": "v2.10.0",
            "community": "RE",
            "licence": "CC BY 4.0",
            "attribution": "Data from the NASA Langley Research Center POWER Project.",
            "definition": (
                "ALLSKY_SFC_SW_DWN: all-sky surface shortwave downward irradiance "
                "(radiation, not PV output)."
            ),
            "fill_value": -999.0,
            "solar_grid": "1 x 1 degree",
        },
    },
}


def _base(**fields):
    record = {name: None for name in FIELDS}
    record.update(schema_version=SCHEMA_VERSION, provisional=False)
    record.update(fields)
    return record


def gsa_point(rid, place, lat, lon, cell, value, layer="PVOUT", month=None):
    """GSA pilot value; evidence data/processed/pilot_pvout_values.csv (01A-64)."""
    monthly = month is not None
    return _base(
        record_id=rid,
        record_kind="point_value",
        source_id="gsa",
        source_version="v2.2.68",
        source_product=GSA_MONTHLY if monthly else GSA_YEARLY,
        dataset_version=GSA_VERSION,
        layer=layer,
        variable_name=f"PV power potential ({place})",
        value=value,
        unit="kWh/kWp/day",
        status="available" if value is not None else "unavailable",
        reason=None if value is not None else "masked_in_bounds",
        geometry_type="point",
        query_lat=lat,
        query_lon=lon,
        cell_lat=cell[0],
        cell_lon=cell[1],
        data_basis="cell_at_point",
        resolution_arcsec=30.0,
        uncertainty_class=None,  # rule not yet implemented (R-S8)
        temporal_interpretation=(
            "monthly_climatology" if monthly else "long_term_climatology"
        ),
        temporal_resolution="monthly" if monthly else "long_term",
        period_description=GSA_PERIOD,
        month=month,
    )


def power_day(day, value):
    """NASA POWER daily ALLSKY_SFC_SW_DWN, Fairfax, retrieved 2026-09-25 (API v2.10.0)."""
    return _base(
        record_id=f"power:ALLSKY_SFC_SW_DWN:fairfax:2024-07-{day:02d}",
        record_kind="point_value",
        source_id="nasa_power",
        source_version="v2.10.0",
        source_product="POWER Daily API; source SYN1DEG; community RE",
        dataset_version=POWER_VERSION,
        retrieved_at="2026-09-25T14:28:32Z",
        layer="ALLSKY_SFC_SW_DWN",
        variable_name="All Sky Surface Shortwave Downward Irradiance (Fairfax, VA)",
        value=value,
        unit="kWh/m2/day",
        source_unit="kW-hr/m^2/day",
        status="available",
        geometry_type="point",
        query_lat=38.8304,
        query_lon=-77.3078,
        data_basis="grid_cell",
        resolution_arcsec=3600.0,
        temporal_interpretation="historical_dated",
        temporal_resolution="daily",
        period_start=f"2024-07-{day:02d}",
        period_end=f"2024-07-{day:02d}",
        time_standard="LST",
    )


def build_records():
    fairfax = gsa_point(
        "gsa:PVOUT:fairfax",
        "Fairfax, VA (GMU)",
        38.8304,
        -77.3078,
        (38.829167, -77.304167),
        4.010,
    )
    fairfax_july = gsa_point(
        "gsa:PVOUT_07:fairfax",
        "Fairfax, VA (GMU)",
        38.8304,
        -77.3078,
        (38.829167, -77.304167),
        4.544,
        layer="PVOUT_07",
        month=7,
    )
    richmond = gsa_point(
        "gsa:PVOUT:richmond",
        "Richmond, VA",
        37.5407,
        -77.436,
        (37.5375, -77.4375),
        4.136,
    )
    # Reykjavik: inside raster bounds but masked in solar layers (01A-68, L1)
    reykjavik = gsa_point(
        "gsa:PVOUT:reykjavik",
        "Reykjavik, Iceland",
        64.1466,
        -21.9426,
        (64.145833, -21.945833),
        None,
    )
    difference = round(fairfax["value"] - richmond["value"], 3)
    comparison = _base(
        record_id="gsa:PVOUT:fairfax-minus-richmond",
        record_kind="comparison",
        source_id="gsa",
        source_version="v2.2.68",
        source_product=GSA_YEARLY,
        dataset_version=GSA_VERSION,
        layer="PVOUT",
        variable_name="PV power potential difference (Fairfax minus Richmond)",
        value=difference,
        unit="kWh/kWp/day",
        status="available",
        geometry_type="point",
        data_basis="derived",
        resolution_arcsec=30.0,
        temporal_interpretation="long_term_climatology",
        temporal_resolution="long_term",
        period_description=GSA_PERIOD,
        statistic="difference",
        aggregation_method=None,  # operation is statistic; operands are A, B
        operands=[fairfax["record_id"], richmond["record_id"]],
        # |difference| / B below the 5 % rule (L5) -> not distinguishable
        within_uncertainty=abs(difference) / richmond["value"] < 0.05,
    )
    # Virginia box statistics, docs/limitations/gsa_pvout_descriptive_stats.csv (01A-65)
    n_expected, n_valid = 355212, 345750
    virginia = _base(
        record_id="gsa:PVOUT:virginia-bbox:mean",
        record_kind="area_statistic",
        source_id="gsa",
        source_version="v2.2.68",
        source_product=GSA_YEARLY,
        dataset_version=GSA_VERSION,
        layer="PVOUT",
        variable_name="PV power potential, mean over Virginia bounding box",
        value=3.928,
        unit="kWh/kWp/day",
        status="available",
        geometry_type="bbox",
        area_name="Virginia bounding box",
        area_bbox=VIRGINIA_BBOX,
        data_basis="area_statistic",
        resolution_arcsec=30.0,
        temporal_interpretation="long_term_climatology",
        temporal_resolution="long_term",
        period_description=GSA_PERIOD,
        statistic="mean",
        aggregation_method="mean of valid cells; NoData excluded",
        weighting="unweighted",
        n_expected=n_expected,
        n_valid=n_valid,
        n_missing=n_expected - n_valid,
        coverage=round(n_valid / n_expected, 6),
        completeness="partial",
    )
    power = [
        power_day(day, value)
        for day, value in enumerate(
            (7.6505, 7.2986, 7.596, 4.9625, 7.2607, 7.0483, 6.6912), start=1
        )
    ]
    # Derived per-place statistic (01A-128): Fairfax all-sky irradiance,
    # 2015-2019 period mean from calendar-day-weighted annual means of monthly
    # means; value from the 01A-127 validation (docs/analysis/evidence).
    period_mean = _base(
        record_id="power:ALLSKY_SFC_SW_DWN:fairfax:2015-2019:mean",
        record_kind="derived_statistic",
        source_id="nasa_power",
        source_version="v2.10.0",
        source_product="POWER Daily API; source SYN1DEG; community RE",
        dataset_version=POWER_VERSION,
        retrieved_at="2026-09-25T14:28:32Z",
        layer="ALLSKY_SFC_SW_DWN",
        variable_name=(
            "All Sky Surface Shortwave Downward Irradiance, "
            "2015-2019 period mean (Fairfax, VA)"
        ),
        value=4.1268,
        unit="kWh/m2/day",
        source_unit="kW-hr/m^2/day",
        status="available",
        geometry_type="point",
        query_lat=38.8304,
        query_lon=-77.3078,
        data_basis="derived",
        resolution_arcsec=3600.0,
        temporal_interpretation="historical_dated",
        temporal_resolution="daily",
        period_start="2015-01-01",
        period_end="2019-12-31",
        period_description="mean of complete calendar years 2015-2019",
        time_standard="LST",
        statistic="mean",
        aggregation_method=(
            "annual mean = calendar-day-weighted mean of the 12 monthly means "
            "of valid daily values; period mean = mean of complete years"
        ),
        weighting="day_weighted_calendar",
        n_expected=5,
        n_valid=5,
        n_missing=0,
        coverage=1.0,
        completeness="complete",
    )
    return [
        fairfax,
        fairfax_july,
        richmond,
        reykjavik,
        comparison,
        virginia,
        *power,
        period_mean,
    ]


def response_examples():
    """MCP-only outcomes; never stored in processed artefacts (ADR-0002)."""
    unsupported = gsa_point(
        "response:gsa:PVOUT:fairfax:last-week",
        "Fairfax, VA (GMU)",
        38.8304,
        -77.3078,
        (38.829167, -77.304167),
        None,
    )
    unsupported.update(
        status="unsupported",
        reason="temporal_not_available",
        temporal_interpretation="historical_dated",
        temporal_resolution="daily",
        period_description="requested: last week; GSA has long-term averages only",
    )
    invalid = gsa_point(
        "response:gsa:PVOUT:lat-100",
        "invalid request",
        100.0,
        -77.3078,
        (None, None),
        None,
    )
    invalid.update(
        status="error", reason="invalid_coordinates", period_description=None
    )
    return [unsupported, invalid]


def _csv_cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return ";".join(value)
    return value


def _geometry(record):
    if record["geometry_type"] == "bbox":
        west, south, east, north = (float(v) for v in record["area_bbox"].split(","))
        ring = [
            [west, south],
            [east, south],
            [east, north],
            [west, north],
            [west, south],
        ]
        return {"type": "Polygon", "coordinates": [ring]}
    if record["query_lat"] is None:
        return None
    return {"type": "Point", "coordinates": [record["query_lon"], record["query_lat"]]}


def write_samples(out=OUT):
    records = build_records()
    examples = response_examples()
    for record in records + examples:
        problems = validate_record(record)
        if problems:
            raise ValueError(f"{record['record_id']}: {problems}")

    out.mkdir(parents=True, exist_ok=True)
    (out / f"{STEM}.metadata.json").write_text(json.dumps(METADATA, indent=2) + "\n")

    # LLM / MCP: records plus response-only outcomes
    payload = {"metadata": METADATA, "records": records, "response_examples": examples}
    (out / f"{STEM}.json").write_text(json.dumps(payload, indent=2) + "\n")

    # Analytics: long table, one column per field; null = empty cell + status column
    with open(out / f"{STEM}.csv", "w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(FIELDS)
        for record in records:
            writer.writerow(_csv_cell(record[name]) for name in FIELDS)

    # Map: GeoJSON (RFC 7946, WGS84); value stays null for unavailable features
    features = [
        {"type": "Feature", "geometry": _geometry(r), "properties": r} for r in records
    ]
    collection = {
        "type": "FeatureCollection",
        "metadata": METADATA,
        "features": features,
    }
    (out / f"{STEM}.geojson").write_text(json.dumps(collection, indent=2) + "\n")

    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError:
        print("pyarrow not installed; Parquet sample not written")
        return
    types = {
        "str": pa.string(),
        "date": pa.string(),
        "datetime": pa.string(),
        "int": pa.int64(),
        "float": pa.float64(),
        "bool": pa.bool_(),
        "list": pa.list_(pa.string()),
    }
    schema = pa.schema(
        [pa.field(n, types[t], nullable=null) for n, (t, null) in FIELDS.items()],
        metadata={"schema_version": SCHEMA_VERSION, "metadata": json.dumps(METADATA)},
    )
    table = pa.Table.from_pylist(records, schema=schema)
    pq.write_table(table, out / f"{STEM}.parquet")


if __name__ == "__main__":
    write_samples()
    print(f"Samples written to {OUT}")
