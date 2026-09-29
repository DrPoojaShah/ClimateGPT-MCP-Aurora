# GSA Raster-to-Tabular Preprocessing

This package implements the raster-to-tabular preprocessing pipeline for
Team Aurora task 01A-77.

## Source

The pipeline uses the Global Solar Atlas (GSA) PVOUT GeoTIFF:

- Dataset: Global Solar Atlas
- Variable: PVOUT
- Unit: kWh/kWp/day
- Source version: v2.2.68
- Dataset version: gsa-v2.2.68-2026-05-06
- Spatial resolution: 30 arc-seconds
- Temporal interpretation: long-term climatology
- Source archive: `World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip`

The raw provider archive is expected under `data/raw/gsa/`.

## Regenerate outputs

From the repository root with the project virtual environment activated:

```bash
python -m src.preprocessing.raster_pipeline
```

## Tests

Run the self-contained unit suite (also run by isolated CI):

```bash
python -m pytest tests/unit -q
```

The pipeline unit tests generate a tiny temporary GeoTIFF. They exercise actual
raster reads, valid zero, NaN NoData, area counts/coverage, schema metadata and
JSON/CSV generation without downloading the provider archive. These fixtures
are test data, not evidence of final pilot-data acceptance.

The original six provider-data checks remain in a separate integration suite.
Install the original archive at the path above, then run:

```bash
GSA_RUN_REAL_DATA_TESTS=1 python -m pytest tests/integration/test_raster_pipeline_real_data.py -q
```

Without that opt-in the provider checks are skipped. With it enabled, a missing
archive fails explicitly. Keep the real-data run and artifact validation as
required evidence for Task77/78; passing offline unit tests does not replace it.
