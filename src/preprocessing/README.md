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
