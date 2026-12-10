# 01A-78 validation preparation

Current status (2026-10-01): the final Task77 pilot validation below was independently reproduced and approved by [Pooja Jitendra Shah on PR #43](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/43#issuecomment-5922619557). See the September 30 delivery section; the preparation sections are historical. EC1–EC8 were verified using her own raw PVOUT archive. Her Python 3.13.9 run reproduced all 27 records; output differences were limited to documented execution metadata.

This branch prepares Matt's validation work against the merged schema baseline (01A-76), while final pipeline (01A-77) and artifact/metadata handoff (01A-79) are pending. It does not close 01A-78.

## What is demonstrated

- Executed `notebooks/03_gsa_quality_validation.ipynb` independently reads annual PVOUT native cells for all 26 pilot points. The existing **01A-64** CSV matches coordinates, unit, annual value and null status at absolute tolerance `1e-9`. There are 25 available values and one masked/null point (Reykjavik).
- The Virginia **bounding box**, `[-83.68, 36.54, -75.24, 39.47]`, has a native-cell mean of **3.927481541279844 kWh/kWp/day**, using 346,101 valid of 355,563 selected cells (9,462 missing; coverage 0.973388682174467). This is a raw reference, not yet a comparison with a processed aggregate or a Virginia state-polygon result.
- Cells are selected by their centres (west/south inclusive, east/north exclusive). The mean is unweighted; masked/nonfinite values are excluded and real zero is included. No team-approved minimum coverage threshold is applied.
- The original archive SHA256 matches `docs/provenance/gsa_manifest.json`; the extracted TIFF hash matches the streamed TIFF member of that archive. Source version/unit/temporal interpretation are attributed to the manifest; spatial resolution and CRS are measured from the TIFF. This establishes raw-input lineage, not final processed-output lineage.
- `reference.json` records all point references, the aggregate, input hashes and execution environment. It is deliberately committed as small validation evidence. The notebook includes real execution outputs; raw rasters and archives stay outside Git.

The reference module is separate from production preprocessing. Field names are informed by the merged baseline in [schema PR #26](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/26); these reference objects are not claimed to conform to the complete schema.

## Reproduce

From the repository root, create a Python 3.12 environment and install `docs/validation/01A-78/requirements.txt`. Use the team's staged annual PVOUT archive named in `docs/provenance/gsa_manifest.json` and its extracted `PVOUT.tif`. Set absolute local paths:

```sh
export GSA_PVOUT_ZIP=/your/local/path/World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip
export GSA_PVOUT_TIF=/your/local/path/PVOUT.tif
python -m pytest tests/unit -q
python - <<'PY'
import sys
from pathlib import Path
import nbformat
from nbclient import NotebookClient
from jupyter_client import KernelManager

path = Path('notebooks/03_gsa_quality_validation.ipynb')
notebook = nbformat.read(path, as_version=4)
manager = KernelManager(kernel_name='python3')
manager.kernel_spec.argv = [sys.executable, '-m', 'ipykernel_launcher', '-f', '{connection_file}']
try:
    NotebookClient(notebook, km=manager, timeout=240,
                   resources={'metadata': {'path': str(Path.cwd())}}).execute()
    nbformat.write(notebook, path)
finally:
    if manager.has_kernel:
        manager.shutdown_kernel(now=True)
PY
```

Execution reads and hashes the archive and raster locally and rewrites the notebook and reference JSON. It requires the original full annual archive and available local disk; it makes no downloads. Timestamps/environment metadata will differ on reruns. Monthly PVOUT and other layers are outside this preparation.

## Handoff needed to complete 01A-78

1. **01A-76:** confirm the approved schema, null/status semantics, coordinate conventions and aggregation validity/coverage rule. Adapt the reference comparison to the approved fields; do not invent a sufficiency threshold.
2. **01A-77:** provide a reproducible pipeline run and its commit/configuration, with at least the 26 points and one matching area aggregate. Compare its output with these raw references, including NoData and partial/all-missing behavior. Do not substitute the legacy pilot CSV for this output.
3. **01A-79:** provide the final artifact, dictionary and source/version/provenance fields. Hash the processed artifact and verify coordinate, unit, resolution, temporal interpretation and provenance on every checked record against the source manifest. The legacy CSV lacks per-record resolution/time/source-version fields.
4. Investigate every difference with its cause and resolution; update the executed notebook and evidence. No numerical/coordinate discrepancies were found in this preliminary annual comparison; missing legacy metadata is a documented limitation.
5. Have an independent teammate reproduce the run and record their environment, result and sign-off. The current execution is the author's run only.

The notebook contains an explicit exit-criteria coverage table. Only notebook preparation and preliminary checks are ready for review.

## Local checks

- 99 unit tests pass, 1 optional Parquet test skips without pyarrow, including 18 reference cases covering point boundaries, invalid coordinates, native-cell selection, zero, masked/nonfinite values, partial/all-missing/empty areas, bounded reads and corrupted legacy comparisons.
- Fatal flake8 checks (`--select=E9,F63,F7,F82`) pass.
- Black passes across src/tests with CI pin 26.1.0. The prior inherited formatting failures were resolved on main.

Source attribution and license are retained in `docs/provenance/gsa_manifest.json`: Global Solar Atlas 2.0, developed by Solargis for the World Bank Group, funded by ESMAP. Refer to that manifest for the provider's license and terms links.

## September 25 iteration: proposed processed-record adapter

`src/validation/processed_contract.py:compare_record` compares one merged-schema
record with an independent reference and a separate provenance handoff.
It returns discrepancies without changing inputs. It checks values/nulls, native
point coordinates, units, source/version, resolution, temporal interpretation,
source hashes, and area boundary/selection/weighting/counts/coverage. It targets
main 2e67d5f (merged PR26); it is not a substitute for
that schema's full validator. Explicit aliases map global_solar_atlas to gsa,
the recorded release string to v2.2.68, and equal axis resolutions to a scalar.
Source-product identifiers currently must match PVOUT_LTAy; agree any alternate
archive-name mapping before changing the adapter.

The submitted-record tests project raw references into synthetic candidate
records and deliberately corrupt them. Passing proves the comparator works;
it does not prove the production pipeline generated correct output. No final
pipeline records have been compared in this iteration; notebook/reference.json
retain their original execution evidence.

Request from 01A-77: pipeline commit, regenerate command/configuration, output
file and SHA256, source manifest/archive/raster hashes, dataset version and
field definitions. Compare at least 26 points and one identically defined area.
The existing reference is a Virginia BBOX, unweighted, native cell centres with
west/south inclusive and east/north exclusive boundaries. For state polygons or
area-weighted means, generate a matching independent reference before comparing.
Cell-count coverage must not be described as area coverage.

The provenance argument supplies source_archive_sha256, source_raster_sha256,
source_version, crs and dataset_version; areas also require bbox and selection.
The record dataset_version must match the declared handoff. Artifact hash and
generation command must still be reconciled with the delivered manifest separately.
This checks declared handoff hashes; artifact hash/dataset linkage is not implemented.
A caller can copy declarations, so passing is not proof of processed-output lineage.
Validate candidate output from 77 before finalizing the 79 artifact/dictionary
handoff; do not create a circular dependency by waiting for final 79 first.

Merged main supplies the shared Black configuration and VM CI. Earlier formatting
failure notes above describe the original preparation run, not this iteration.

## September 26 comparator review corrections

The adapter rejects mislabeled Virginia polygons, wrong data basis and
median/mean disagreement, incorrect month/provisional/period fields, GHI labels
on PVOUT records, and dataset versions differing from the handoff. Variable
labels follow the merged schema sample convention (point place in parentheses;
mean over Virginia bounding box). A different producer label or statistic needs
an explicit mapping, not a silent alias. Area names must match the independent
bbox label or be explicitly null. These annual reference periods have null dates:
do not manufacture 2025 observation dates from a climatology ending in 2025.

NumPy scalar values/counts are normalized with item(); numeric booleans remain
invalid. Value tolerance is 1e-6 kWh/kWp/day (absolute, no relative tolerance),
allowing float32 casts and the observed sub-micro-unit CSV roundoff. This is
serialization tolerance, not a 5% scientific uncertainty rule. Spatial and other
float metadata retain 1e-9 tolerance; count integers are exact. Coarsely rounded
outputs still fail. Raw notebook/legacy checks retain their original 1e-9 policy
and original execution evidence; the notebook was not rerun in this iteration.

## September 30: actual Task77 delivery validation

The preparation-only status above is historical. PR43 now includes current main
through PR50 and a separate `src/validation/pipeline_delivery.py` validator.
It reads raw raster cells independently; it does not call the production
extraction/aggregation functions. The older proposed-record comparator remains
available for its original contract and tests.

Current executed evidence: `final-validation-2026-09-30.json` and
`notebooks/03_gsa_quality_validation.ipynb`. The original notebook was preserved
as `preparation-notebook-2026-09-25.ipynb`; original `reference.json` is historical.
Actual producer output is retained under `delivery-2026-09-30/` for byte-level
comparison with the run manifest. These are reviewed pilot artifacts, not a
claim that Task79 has published a final release.

### Reproduce

Use Python3.12 and install the repository requirements plus `numpy==2.2.6`,
`rasterio==1.4.3`, `nbformat`, `nbclient`, and `ipykernel`. Install the original
PVOUT annual ZIP at `data/raw/gsa/` (never add the large ZIP to git), then:

```sh
python -m src.preprocessing.raster_pipeline
python scripts/validation/run_pipeline_notebook.py
```

Alternatively execute all cells in a Python3 notebook kernel using that same
environment. The notebook starts from the repository root or notebooks directory.
Generation timestamps and the run file's local absolute paths change on another
machine, so its run-file hash will differ. Compare semantic results and independently
verify that run's input, script and artifact hashes; do not require its timestamp
or absolute path to equal this run. The four output artifacts are also bound by
the new run's checksums.

### Results and discrepancies

- All26 actual pilot records matched independent raster reads, including cell
  centres, status/reason, units/resolution and temporal meaning. Reykjavik remains
  unavailable/null; no imputation occurred.
- Exact Task77 Virginia bbox: `[-83.6754,36.5407,-75.2422,39.466]`.
  Mean3.927606536281169,355212cells,345750valid,9462missing,coverage0.9733623864058647.
- Old preparation bbox: `[-83.68,36.54,-75.24,39.47]`; it also used a different
  selection rule. Its355563cells and mean3.927481541279844 are not a failing
  comparison of identical queries. They describe a different selection.
- Rasterio1.4.3 `round_offsets()` uses `floor(offset+0.1)`, and lengths use
  `floor(length+0.5)`. The producer window is `[11559,3064,1012,351]`. Plain-floor
  offsets would shift one column and give345922valid/9290missing and a different
  mean. The new independent affine calculation verifies the actual policy.
  This is a rounded raster window, not a claim that every selected cell centre
  lies inside the requested bbox. Cell-count coverage is not land-area coverage.
- Source product/period/variable labels have explicit Task77 expectations in the
  new validator; no broad aliases or relaxed value tolerance were introduced.
- Source ZIP/embedded TIFF, source manifest, pilot roster, producer script and
  delivered artifacts are hashed. Declared hashes are checked against actual bytes.
  JSON/CSV/metadata/GeoJSON representations are cross-checked.
- Notebook corruption checks reject changed values, NoData-to-zero conversion,
  duplicate records, altered resolution, and stale artifact hashes. Value/NoData/
  duplicate/metadata cases recompute the JSON hash first, proving that a new hash
  alone cannot make incorrect data pass.

### Exit criteria

EC1/2/3/4/6/7/8 have executed evidence in this branch. EC5 remains **pending a
team verifier independently reproducing the validation**. This implementation
run is not an independent signoff. PR43 must remain open until that reproduction,
review of any discrepancy, and fresh CI on the final reviewed head are complete.

Local final checks:175unit tests passed (PyArrow enabled), pinned Black and critical Flake8 passed. Hosted CI must be checked on the published head.

## Redaction (10 December 2026)

For the final submission the source-archive `path` in the run record was changed from an absolute path on the producing machine to the repository path `data/raw/gsa/…zip`. `final-validation-2026-09-30.json` keeps the hash the file had when it was validated (`run_record_sha256`). The values the evidence reports are unchanged. SHA-256 before and after:

| File | Before | After |
|---|---|---|
| `delivery-2026-09-30/gsa_pvout_records.run.json` | `b8c5f2454a2e8aa09c31e76bb6fc6c37538b6d9c5955fce3039385da6b42bf86` | `056cdb897b1cc356f859eced1e9cba9f18f4d70083220f45d2b41e6e80af9c44` |
