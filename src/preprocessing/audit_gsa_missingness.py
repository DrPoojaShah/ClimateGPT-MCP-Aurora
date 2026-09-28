"""EC6-9 evidence: read-only counts, source-footprint classification and statistics."""

import argparse
import json
import platform
from collections import Counter
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import rasterio
from rasterio.windows import Window

from src.preprocessing.audit_gsa_quality import (
    DAYS,
    LAYERS,
    column,
    discover,
    load_places,
    sample,
    sha256,
    write_csv,
)


def finite_summary(values):
    """Zero is valid; missing and nonfinite are excluded with explicit denominators."""
    missing = sum(v is None for v in values)
    accepted = [float(v) for v in values if v is not None and np.isfinite(v)]
    n = len(accepted)
    return dict(
        expected_count=len(values),
        valid_count=n,
        missing_count=missing,
        nonfinite_count=len(values) - missing - n,
        coverage_fraction=n / len(values) if values else None,
        zero_count=sum(v == 0 for v in accepted),
        mean=sum(accepted) / n if n else None,
        available_sum=sum(accepted) if n else None,
        status=(
            "complete" if n and n == len(values) else "partial" if n else "unavailable"
        ),
    )


def monthly_statistics(annual, months):
    if len(months) != 12:
        raise ValueError("Expected 12 monthly climatological values")
    out = finite_summary(months)
    valid = [v is not None and np.isfinite(v) for v in months]
    out["valid_day_weight"] = sum(d for d, ok in zip(DAYS, valid) if ok)
    out["expected_day_weight"] = sum(DAYS)
    out["weight_coverage_fraction"] = out["valid_day_weight"] / sum(DAYS)
    out["annual_valid_count"] = int(annual is not None and np.isfinite(annual))
    complete = all(valid) and out["annual_valid_count"] == 1
    weighted = float(np.average(months, weights=DAYS)) if complete else None
    out.update(
        weighted_daily=weighted,
        residual=annual - weighted if complete else None,
        comparison_status="comparable" if complete else "not_comparable",
    )
    return out


def footprint_classifications(base, source, lats, lons):
    """Inspect every overlapping source cell, grouped by 256x256 destination tiles.

    A finite source cell establishes support, not that the converter should have
    emitted a value: those cases remain unknown pending resampling investigation.
    """
    if base.crs != source.crs or base.transform.b or base.transform.d:
        raise ValueError("Classification requires aligned north-up coordinate systems")
    if source.transform.b or source.transform.d:
        raise ValueError("Rotated source grids are unsupported")
    rr, cc = rasterio.transform.rowcol(base.transform, lons, lats)
    rr, cc = np.asarray(rr), np.asarray(cc)
    if np.any((rr < 0) | (rr >= base.height) | (cc < 0) | (cc >= base.width)):
        raise ValueError("Derived coordinates outside reference grid")
    # Map exact cell boundaries, not rounded stored coordinates, to source pixels.
    left = base.transform.c + cc * base.transform.a
    right = left + base.transform.a
    top = base.transform.f + rr * base.transform.e
    bottom = top + base.transform.e
    x0 = np.floor((left - source.transform.c) / source.transform.a + 1e-7).astype(int)
    x1 = np.ceil((right - source.transform.c) / source.transform.a - 1e-7).astype(int)
    y0 = np.floor((top - source.transform.f) / source.transform.e + 1e-7).astype(int)
    y1 = np.ceil((bottom - source.transform.f) / source.transform.e - 1e-7).astype(int)
    counts = np.zeros(len(rr), dtype=np.int64)
    inside = (x0 >= 0) & (y0 >= 0) & (x1 <= source.width) & (y1 <= source.height)
    outside = (x1 <= 0) | (y1 <= 0) | (x0 >= source.width) | (y0 >= source.height)
    keys = (rr // 256) * ((base.width + 255) // 256) + cc // 256
    order = np.argsort(keys, kind="stable")
    splits = np.flatnonzero(np.diff(keys[order])) + 1
    for group in np.split(order, splits):
        idx = group[inside[group]]
        if not len(idx):
            continue
        a, b = int(x0[idx].min()), int(y0[idx].min())
        z, w = int(x1[idx].max()), int(y1[idx].max())
        data = source.read(1, window=Window(a, b, z - a, w - b), masked=True)
        valid = (~np.ma.getmaskarray(data)) & np.isfinite(data.data)
        integral = np.pad(valid.astype(np.int64).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        counts[idx] = (
            integral[y1[idx] - b, x1[idx] - a]
            - integral[y0[idx] - b, x1[idx] - a]
            - integral[y1[idx] - b, x0[idx] - a]
            + integral[y0[idx] - b, x0[idx] - a]
        )
    for i in range(len(rr)):
        if outside[i]:
            category, reason = "coverage_related", "source_extent_excludes_cell"
        elif not inside[i]:
            category, reason = "other_unknown", "partially_outside_source_extent"
        elif counts[i] == 0:
            category, reason = (
                "source_layer_missingness",
                "no_finite_unmasked_source_support",
            )
        else:
            category, reason = (
                "other_unknown",
                "finite_source_support_resampling_cause_unresolved",
            )
        yield dict(
            category=category,
            reason=reason,
            source_valid_cells=int(counts[i]),
            base_row=int(rr[i]),
            base_col=int(cc[i]),
            source_row_start=int(y0[i]),
            source_row_stop=int(y1[i]),
            source_col_start=int(x0[i]),
            source_col_stop=int(x1[i]),
        )


def audit(raw, parquet, output, places_path, manifest_path):
    paths = discover(raw)
    files = sorted(parquet.glob("*.parquet"))
    if not files:
        raise ValueError("No Parquet inputs")
    output.mkdir(parents=True, exist_ok=True)
    for name in [
        "pilot-missingness-classification.csv",
        "missingness-classification.csv",
        "source-footprint-examples.csv",
    ]:
        (output / name).unlink(missing_ok=True)
    start = datetime.now(timezone.utc).isoformat()
    executed_script_hash = sha256(Path(__file__))
    # Stat guards detect unexpected concurrent writes. SHA-256 identifies inputs.
    inputs = list(paths.values()) + files
    before = {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in inputs}
    fingerprints = [
        dict(file=p.name, bytes=p.stat().st_size, sha256=sha256(p)) for p in files
    ]
    write_csv(output / "derived-inputs.csv", fingerprints)
    con = duckdb.connect()
    con.execute("SET threads=4")
    con.execute("SET memory_limit='2GB'")
    con.read_parquet([str(p) for p in files]).create_view("gsa")
    expressions = ["count(*)"]
    for layer in LAYERS:
        col = column(layer)
        expressions += [
            f"count(*) filter(where {col} is null)",
            f"count(*) filter(where {col} is not null and not isfinite({col}))",
            f"count(*) filter(where isfinite({col}))",
            f"count(*) filter(where isfinite({col}) and {col}=0)",
            f"min({col}) filter(where isfinite({col}))",
            f"max({col}) filter(where isfinite({col}))",
            f"avg({col}) filter(where isfinite({col}))",
        ]
    v = con.execute("select " + ",".join(expressions) + " from gsa").fetchone()
    rows, classifications, examples = [], [], []
    with ExitStack() as stack:
        sources = {k: stack.enter_context(rasterio.open(p)) for k, p in paths.items()}
        base = sources["PVOUT"]
        for i, layer in enumerate(LAYERS):
            null, nonfinite, valid, zero, low, high, mean = v[1 + 7 * i : 8 + 7 * i]
            assert v[0] == null + nonfinite + valid
            rows.append(
                dict(
                    layer=layer,
                    population="derived_PVOUT_retained_grid",
                    expected_count=v[0],
                    valid_count=valid,
                    null_count=null,
                    nonfinite_count=nonfinite,
                    valid_zero_count=zero,
                    missing_pct=100 * null / v[0] if v[0] else None,
                    coverage_fraction=valid / v[0] if v[0] else None,
                    minimum=low,
                    maximum=high,
                    cell_mean=mean,
                    statistic_weighting="unweighted_retained_cells_not_area_mean",
                    statistic_status=(
                        "complete"
                        if valid == v[0] and valid
                        else "partial" if valid else "unavailable"
                    ),
                )
            )
            col = column(layer)
            coords = con.execute(
                f"select lat,lon from gsa where {col} is null "
                f"or not isfinite({col}) order by lat,lon"
            ).fetchnumpy()
            tally = Counter()
            for lat, lon, result in zip(
                coords["lat"],
                coords["lon"],
                footprint_classifications(
                    base, sources[layer], coords["lat"], coords["lon"]
                ),
            ):
                key = (result["category"], result["reason"])
                tally[key] += 1
                if tally[key] <= 3:
                    examples.append(
                        dict(
                            layer=layer,
                            latitude=float(lat),
                            longitude=float(lon),
                            **result,
                        )
                    )
            assert sum(tally.values()) == null + nonfinite
            for (category, reason), count in sorted(tally.items()):
                classifications.append(
                    dict(
                        layer=layer,
                        population="derived_PVOUT_retained_grid",
                        category=category,
                        reason=reason,
                        count=count,
                        missing_total=null + nonfinite,
                        inspected_count=null + nonfinite,
                        evidence="all_missing_source_footprints_inspected",
                    )
                )
            print(
                f"{layer}: null={null}, zero={zero}, classes={dict(tally)}", flush=True
            )
        monthly = [column(x) for x in LAYERS if x.startswith("PVOUT_")]
        conditions = [f"({c} is null or not isfinite({c}))" for c in monthly]
        any_missing = " OR ".join(conditions)
        all_missing = " AND ".join(conditions)
        overlap = con.execute(
            f"select count(*) filter(where {any_missing}), "
            f"count(*) filter(where {all_missing}) from gsa"
        ).fetchone()
        pilot_samples, pilot_stats, pilot_classes = [], [], []
        for place in load_places(places_path):
            results = {}
            for layer in LAYERS:
                result = sample(sources[layer], place["query_lat"], place["query_lon"])
                results[layer] = result["value"]
                pilot_samples.append(dict(place, layer=layer, **result))
                if result["status"] != "value":
                    cat = {
                        "outside_extent": "coverage_related",
                        "masked_nodata": "source_layer_missingness",
                        "nonfinite": "other_unknown",
                    }[result["status"]]
                    pilot_classes.append(
                        dict(
                            place=place["place"],
                            layer=layer,
                            category=cat,
                            reason=result["status"],
                            count=1,
                            note="Mask observed; physical cause not inferred",
                        )
                    )
            pilot_stats.append(
                dict(
                    place=place["place"],
                    **monthly_statistics(
                        results["PVOUT"],
                        [results[f"PVOUT_{m:02d}"] for m in range(1, 13)],
                    ),
                )
            )
        write_csv(output / "native-pilot-samples.csv", pilot_samples)
        write_csv(output / "pilot-monthly-statistics.csv", pilot_stats)
        if pilot_classes:
            write_csv(output / "pilot-missingness-classification.csv", pilot_classes)
    write_csv(output / "layer-statistics.csv", rows)
    if classifications:
        write_csv(output / "missingness-classification.csv", classifications)
    if examples:
        write_csv(output / "source-footprint-examples.csv", examples)
    after = {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in inputs}
    if before != after:
        raise RuntimeError("Inputs changed during read-only audit")
    manifest = json.loads(manifest_path.read_text())
    residuals = [abs(r["residual"]) for r in pilot_stats if r["residual"] is not None]
    summary = dict(
        started_at=start,
        completed_at=datetime.now(timezone.utc).isoformat(),
        provider=manifest["provider"],
        expected_count=v[0],
        parquet_files=len(files),
        layers=len(LAYERS),
        source_files_unchanged_by_size_mtime=before == after,
        classification_method="every_missing_derived_cell_overlapping_native_footprint",
        classification_scope="source_support_test_not_exact_resampling_reconstruction",
        missing_month_union=overlap[0],
        missing_all_12_months=overlap[1],
        pilot_count=len(pilot_stats),
        pilot_sample_count=len(pilot_samples),
        pilot_available_count=sum(r["status"] == "value" for r in pilot_samples),
        comparable_pilot_count=len(residuals),
        max_absolute_pilot_residual=max(residuals, default=None),
        manifest_sha256=sha256(manifest_path),
        places_sha256=sha256(places_path),
        script_sha256=executed_script_hash,
        python=platform.python_version(),
        duckdb=duckdb.__version__,
        rasterio=rasterio.__version__,
        numpy=np.__version__,
        dataset_values_written=False,
        automatic_imputation=False,
        no_data_policy="GSA nulls preserved; alternatives never substituted",
    )
    (output / "run.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n"
    )
    con.close()


def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--parquet-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--places",
        type=Path,
        default=root / "docs/limitations/evidence/pilot-places.csv",
    )
    parser.add_argument(
        "--manifest", type=Path, default=root / "docs/provenance/gsa_manifest.json"
    )
    args = parser.parse_args()
    audit(args.raw_dir, args.parquet_dir, args.output, args.places, args.manifest)


if __name__ == "__main__":
    main()
