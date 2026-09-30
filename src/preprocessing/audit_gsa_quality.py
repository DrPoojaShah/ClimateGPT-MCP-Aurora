"""Read-only GSA quality audit; see docs/limitations/01A-68-data-quality.md."""

import argparse
import csv
import hashlib
import json
import platform
import xml.etree.ElementTree as ET
from collections import Counter
from contextlib import ExitStack, closing
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import rasterio

ROOT = Path(__file__).resolve().parents[2]

LAYERS = (
    ["PVOUT"]
    + [f"PVOUT_{m:02d}" for m in range(1, 13)]
    + ["GHI", "DNI", "DIF", "GTI", "OPTA", "TEMP", "ELE"]
)
DAYS = [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
# Two independently rounded 0.001 values can differ by up to 0.001.
# This is our consistency diagnostic, not a provider accuracy guarantee.
ROUNDING_TOLERANCE = 0.00101


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"Cannot write empty CSV without field names: {path}")
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def discover(raw):
    found = {}
    for path in sorted(raw.rglob("*.tif")):
        if path.stem in found:
            raise ValueError(f"Duplicate raster: {path.stem}")
        found[path.stem] = path
    if set(found) != set(LAYERS):
        raise ValueError(f"Raster inventory mismatch: {set(found) ^ set(LAYERS)}")
    return found


def read_csv_rows(path, required):
    """Read a well-shaped UTF-8 table and close it before validation continues."""
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if not required.issubset(fields) or len(fields) != len(set(fields)):
            raise ValueError(f"CSV requires unique columns {sorted(required)}: {path}")
        rows = list(reader)
    for index, row in enumerate(rows, 2):
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Malformed CSV row {index}: {path}")
    return rows


def load_places(path):
    places = read_csv_rows(path, {"place", "query_lat", "query_lon"})
    names = [r["place"] for r in places]
    if not places or any(not name or not name.strip() for name in names):
        raise ValueError("Expected a nonempty roster with nonempty pilot names")
    if len(set(names)) != len(places):
        raise ValueError("Expected unique pilot names")
    for row in places:
        try:
            row["query_lat"] = float(row["query_lat"])
            row["query_lon"] = float(row["query_lon"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid coordinate: {row['place']}") from exc
        if not (-90 <= row["query_lat"] <= 90 and -180 <= row["query_lon"] <= 180):
            raise ValueError(f"Invalid coordinate: {row['place']}")
    return places


def sample(ds, lat, lon):
    """Use the containing cell, with half-open raster bounds, never nearest land."""
    row, col = ds.index(lon, lat)
    result = dict(row=row, col=col, cell_lat=None, cell_lon=None, value=None)
    if not (0 <= row < ds.height and 0 <= col < ds.width):
        return dict(result, status="outside_extent")
    x, y = ds.xy(row, col)
    result.update(cell_lat=y, cell_lon=x)
    cell = ds.read(1, window=((row, row + 1), (col, col + 1)), masked=True)
    if np.ma.getmaskarray(cell)[0, 0]:
        return dict(result, status="masked_nodata")
    value = float(cell[0, 0])
    if not np.isfinite(value):
        return dict(result, status="nonfinite")
    return dict(result, status="value", value=value)


def monthly_check(annual, months):
    if (
        annual is None
        or not np.isfinite(annual)
        or any(x is None or not np.isfinite(x) for x in months)
    ):
        return dict(weighted_daily=None, residual=None, status="not_comparable")
    weighted = float(np.average(months, weights=DAYS))
    residual = annual - weighted
    return dict(
        weighted_daily=weighted,
        residual=residual,
        status="within_rounding" if abs(residual) <= ROUNDING_TOLERANCE else "review",
    )


def xml_fields(path):
    root = ET.parse(path).getroot()
    fields = {}
    for tag in ["abstract", "RecordType", "statement", "edition", "dateStamp"]:
        fields[tag] = [
            " ".join(" ".join(node.itertext()).split())
            for node in root.iter()
            if node.tag.rsplit("}", 1)[-1] == tag
        ]
    return fields


def archive_key(layer):
    if layer == "PVOUT":
        return "PVOUT_LTAy"
    if layer.startswith("PVOUT_"):
        return "PVOUT_LTAm"
    return layer


def column(layer):
    return layer.lower().replace("pvout_", "pvout_m")


def derived_checks(parquet, output, datasets):
    # Optional dependency: only needed for the full derived-table audit.
    try:
        import duckdb
    except ImportError as exc:
        raise ValueError(
            "The derived-table audit needs DuckDB; install project requirements "
            "or omit --parquet-dir for a native-only audit"
        ) from exc

    paths = sorted(parquet.glob("*.parquet"))
    if not paths:
        raise ValueError("No Parquet files found")
    write_csv(
        output / "derived-inputs.csv",
        [dict(file=p.name, bytes=p.stat().st_size, sha256=sha256(p)) for p in paths],
    )
    with closing(duckdb.connect()) as con:
        con.execute("SET threads=4")
        con.execute("SET memory_limit='2GB'")
        con.read_parquet([str(p) for p in paths]).create_view("gsa")
        expressions = ["count(*) AS rows"]
        for layer in LAYERS:
            name = column(layer)
            expressions += [
                f"count({name})",
                f"count(*) filter(where {name} is not null and not isfinite({name}))",
                f"min({name}) filter(where isfinite({name}))",
                f"max({name}) filter(where isfinite({name}))",
                f"count(*) filter(where isfinite({name}) and {name}<0)",
            ]
        values = con.execute("select " + ",".join(expressions) + " from gsa").fetchone()
        if not values[0]:
            raise ValueError("Derived Parquet dataset contains no rows")
        rows = []
        for i, layer in enumerate(LAYERS):
            start, end = 1 + 5 * i, 6 + 5 * i
            count, nonfinite, low, high, negative = values[start:end]
            rows.append(
                dict(
                    layer=layer,
                    population="derived_1km_PVOUT_retained_grid",
                    total_rows=values[0],
                    nonnull=count,
                    nulls=values[0] - count,
                    nonfinite=nonfinite,
                    minimum=low,
                    maximum=high,
                    negative=negative,
                )
            )
        write_csv(output / "derived-ranges.csv", rows)
        extreme = con.execute(
            "select lat,lon,pvout,ele from gsa order by ele,lat,lon limit 10"
        ).fetchall()
        investigated = []
        for lat, lon, pvout, ele in extreme:
            native = sample(datasets["ELE"], lat, lon)
            solar = sample(datasets["PVOUT"], lat, lon)
            investigated.append(
                dict(
                    lat=lat,
                    lon=lon,
                    derived_ele=ele,
                    native_ele=native["value"],
                    native_status=native["status"],
                    derived_pvout=pvout,
                    native_pvout=solar["value"],
                    ele_matches=ele == native["value"],
                )
            )
        write_csv(output / "elevation-investigation.csv", investigated)
    return dict(rows=values[0], parquet_files=len(paths), duckdb=duckdb.__version__)


def verify_archives(args, manifest):
    archives = []
    for key, info in manifest["layers"].items():
        archive = args.raw_dir / info["filename"]
        if args.verify_archives:
            actual = sha256(archive)
            if actual != info["sha256"] or archive.stat().st_size != info["bytes"]:
                raise ValueError(f"Archive integrity mismatch: {key}")
        else:
            actual = None
        archives.append(
            dict(
                layer=key,
                filename=info["filename"],
                expected_sha256=info["sha256"],
                actual_sha256=actual,
                verification="matched" if actual else "not_run",
                provider_file_date=info["provider_file_date"],
                url=info["url"],
            )
        )
        print(f"Archive {key}: {'verified' if actual else 'recorded'}", flush=True)
    write_csv(args.output / "archives.csv", archives)


def run(args):
    paths = discover(args.raw_dir)
    places = load_places(args.places)
    manifest = json.loads(args.manifest.read_text())
    # Validate inputs before creating outputs. Only write beneath --output.
    args.output.mkdir(parents=True, exist_ok=True)
    verify_archives(args, manifest)
    metadata, samples, coverage, consistency, boundaries = [], [], [], [], []
    with ExitStack() as stack:
        datasets = {k: stack.enter_context(rasterio.open(p)) for k, p in paths.items()}
        for layer in LAYERS:
            path, ds = paths[layer], datasets[layer]
            key = archive_key(layer)
            info = manifest["layers"][key]
            xml = path.with_suffix(".tif.xml")
            nodata = ds.nodata
            if nodata is not None and not np.isfinite(nodata):
                nodata = str(nodata)
            metadata.append(
                dict(
                    layer=layer,
                    file=str(path.relative_to(args.raw_dir)),
                    dimensions=[ds.width, ds.height],
                    bands=ds.count,
                    crs=str(ds.crs),
                    bounds=list(ds.bounds),
                    transform=list(ds.transform),
                    resolution=list(ds.res),
                    dtype=ds.dtypes[0],
                    nodata=nodata,
                    band_units=list(ds.units),
                    documented_unit=info["unit"],
                    scales=list(ds.scales),
                    offsets=list(ds.offsets),
                    archive=info["filename"],
                    provider_file_date=info["provider_file_date"],
                    xml_sha256=sha256(xml),
                    xml=xml_fields(xml),
                )
            )
        comparable = [r for r in metadata if r["layer"].startswith("PVOUT")]
        keys = [
            "dimensions",
            "bands",
            "crs",
            "bounds",
            "transform",
            "resolution",
            "dtype",
            "nodata",
            "scales",
            "offsets",
            "documented_unit",
            "provider_file_date",
        ]
        alignment = {
            key: all(r[key] == comparable[0][key] for r in comparable) for key in keys
        }
        for place in places:
            results = {}
            for layer in LAYERS:
                result = sample(datasets[layer], place["query_lat"], place["query_lon"])
                results[layer] = result
                samples.append(
                    dict(
                        place,
                        layer=layer,
                        unit=manifest["layers"][archive_key(layer)]["unit"],
                        **result,
                    )
                )
            missing = [k for k, r in results.items() if r["status"] != "value"]
            coverage.append(
                dict(
                    place,
                    available_layers=len(LAYERS) - len(missing),
                    missing_layers=";".join(missing),
                    result="covered" if not missing else "partial_exception",
                )
            )
            consistency.append(
                dict(
                    place=place["place"],
                    annual_daily=results["PVOUT"]["value"],
                    **monthly_check(
                        results["PVOUT"]["value"],
                        [results[f"PVOUT_{m:02d}"]["value"] for m in range(1, 13)],
                    ),
                )
            )
        # Extra controls are explicitly outside the supplied pilot denominator.
        for name, lat, lon in [
            ("north_outside", 66, 0),
            ("east_edge", 0, 180),
            ("south_edge", -60, 0),
            ("ocean_inside", 0, -30),
        ]:
            boundaries.append(
                dict(
                    control=name,
                    query_lat=lat,
                    query_lon=lon,
                    **sample(datasets["PVOUT"], lat, lon),
                )
            )
        print(f"Sampled all {len(places)} places and boundary controls", flush=True)
        derived = (
            derived_checks(args.parquet_dir, args.output, datasets)
            if args.parquet_dir
            else {"status": "not_run"}
        )
    (args.output / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    for name, records in [
        ("native-pilot-samples.csv", samples),
        ("pilot-coverage.csv", coverage),
        ("annual-monthly-consistency.csv", consistency),
        ("boundary-controls.csv", boundaries),
    ]:
        write_csv(args.output / name, records)
    if args.pilot_extract:
        legacy = read_csv_rows(args.pilot_extract, {"place"})
        actual = [r["place"] for r in legacy]
        expected = {r["place"] for r in places}
        extract_audit = dict(
            sha256=sha256(args.pilot_extract),
            rows=len(legacy),
            missing_places=sorted(expected - set(actual)),
            unexpected_places=sorted(set(actual) - expected),
            duplicate_rows=len(actual) - len(set(actual)),
        )
        (args.output / "legacy-extract-audit.json").write_text(
            json.dumps(extract_audit, indent=2) + "\n"
        )
    else:
        (args.output / "legacy-extract-audit.json").unlink(missing_ok=True)
    if not args.parquet_dir:
        for name in [
            "derived-inputs.csv",
            "derived-ranges.csv",
            "elevation-investigation.csv",
        ]:
            (args.output / name).unlink(missing_ok=True)
    summary = dict(
        observed_at=datetime.now(timezone.utc).isoformat(),
        python=platform.python_version(),
        rasterio=rasterio.__version__,
        gdal=rasterio.__gdal_version__,
        numpy=np.__version__,
        raster_count=len(paths),
        pilot_count=len(places),
        native_samples=len(samples),
        status_counts=dict(Counter(r["status"] for r in samples)),
        annual_monthly_metadata_agreement=alignment,
        annual_monthly_status_counts=dict(Counter(r["status"] for r in consistency)),
        monthly_weights=DAYS,
        rounding_tolerance=ROUNDING_TOLERANCE,
        max_absolute_pilot_residual=max(
            (abs(r["residual"]) for r in consistency if r["residual"] is not None),
            default=None,
        ),
        derived=derived,
        input_manifest_sha256=sha256(args.manifest),
        input_places_sha256=sha256(args.places),
        audit_script_sha256=sha256(Path(__file__)),
        scope="Native pilot cells and metadata; global ranges use the derived PVOUT-retained grid.",
    )
    (args.output / "run.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n"
    )
    print(json.dumps(summary, indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--parquet-dir", type=Path)
    parser.add_argument("--pilot-extract", type=Path)
    parser.add_argument(
        "--places",
        type=Path,
        default=ROOT / "docs/limitations/evidence/pilot-places.csv",
    )
    parser.add_argument(
        "--manifest", type=Path, default=ROOT / "docs/provenance/gsa_manifest.json"
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-archives", action="store_true")
    try:
        run(parser.parse_args(argv))
    except (OSError, ValueError, ET.ParseError, csv.Error) as exc:
        parser.exit(1, f"Audit failed: {exc}\n")


if __name__ == "__main__":
    main()
