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

### Generated artifacts

A successful regeneration writes the following files under `data/processed/`:

- `gsa_pvout_records.json` — ADR-0002 JSON envelope containing metadata, records, and response examples.
- `gsa_pvout_records.csv` — flat tabular records using ADR-0002 CSV serialization rules.
- `gsa_pvout_records.metadata.json` — dataset-level metadata sidecar required to interpret the CSV.
- `gsa_pvout_records.geojson` — RFC 7946 FeatureCollection for map consumers, using point geometry for pilot locations and bounding-box polygon geometry for area statistics.
- `gsa_pvout_records.run.json` — processing-run provenance containing the verified source checksum, source/version information, pipeline-script checksum, record count, and generated-artifact checksums.

Before processing begins, the regeneration command calculates the SHA-256 of
the installed GSA source archive and compares it with the expected checksum for
the recorded source release. A mismatch stops regeneration rather than
producing outputs from an unverified input.

Source NoData remains unavailable throughout preprocessing and is not
automatically imputed. Area aggregations report valid and missing cell counts,
coverage, resolution, and temporal interpretation.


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

## NASA POWER daily updates (01A-99)

`nasa_power_update.py` keeps the local NASA POWER daily dataset up to date
through the NASA POWER Daily API. It requests only new days, validates every
response, prevents duplicates and publishes a new version only when validation
succeeds; a failed run leaves the last validated dataset untouched.

```bash
python -m src.preprocessing.nasa_power_update --initial-start 20260101  # first run
python -m src.preprocessing.nasa_power_update                           # later runs
```

Workflow, options, evidence and limits:
[`docs/updates/01A-99-nasa-power-data-update-workflow.md`](../../docs/updates/01A-99-nasa-power-data-update-workflow.md).
