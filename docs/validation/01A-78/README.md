# 01A-78 validation preparation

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
That September 25 iteration checks declared handoff hashes only; artifact hash/dataset linkage was not implemented until the September 29 gate below.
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

## September 29: candidate handoff gate

`src.validation.processed_handoff` now connects the comparator to actual candidate
JSON bytes and the 01A-79 manifest format. It verifies SHA256 and byte count for
**the selected JSON artifact**, hashes all input evidence into its report, and
requires the source manifest bytes to match the independently executed reference.
It does not verify every other file in the release: run 01A-79 manifest verification
against the full release and separate consumer copy as well.

The gate requires a one-to-one explicit pairing of all 26 point references plus
the Virginia bbox reference to record IDs. Missing, duplicate, unknown and
unpaired records fail. It runs the merged record-schema validator and the
reference comparator on each pair, including null/NoData, coordinates, units,
resolution, temporal interpretation, source hashes and area coverage. The
record dataset version must match the handoff and provenance. The handoff's
pipeline commit, dataset version and generation command must match the selected
manifest's declarations. Matching declarations and hashes do not prove execution.

Prepare a **reviewed handoff JSON** with these keys (values here describe the
contract; they are not producer output):

```json
{
  "artifact": "gsa_output_records.json",
  "dataset_version": "COPY_ACTUAL_DATASET_VERSION",
  "pipeline_commit": "COPY_ACTUAL_PRODUCER_COMMIT_AS_IN_MANIFEST",
  "generation_command": "COPY_ACTUAL_REPRODUCIBLE_COMMAND_AND_CONFIGURATION",
  "bindings": [
    {
      "record_id": "COPY_ACTUAL_RECORD_ID",
      "reference": "Richmond, VA",
      "provenance": {
        "dataset_version": "COPY_ACTUAL_DATASET_VERSION",
        "source_archive_sha256": "COPY_ACTUAL_SOURCE_ARCHIVE_SHA256",
        "source_raster_sha256": "COPY_ACTUAL_SOURCE_RASTER_SHA256",
        "source_version": "v2.2.68 (May 2026 release; period ending 2025)",
        "crs": "EPSG:4326"
      }
    }
  ]
}
```

Supply all 27 bindings; the one-entry illustration intentionally cannot pass.
Reference names come from `place` and the area `name` in `reference.json`. Area
provenance additionally needs `bbox` and `selection` exactly as independently
measured. Do not generate provenance by copying the reference and calling it a
producer handoff. Preserve the producer's command/configuration and run logs.
The validator records declarations; it cannot prove that a declared command ran
or that an artifact was scientifically generated from the stated source bytes.

Optional `labels` within a binding can explicitly declare the producer spelling
of `source_product` and/or `variable_name`. The exact declared spelling must be
present in that record; comparison then uses the reference's canonical label.
Mappings must be agreed during review, not guessed from fuzzy labels. No other
fields may be mapped. Numeric/temporal/spatial semantics cannot be waived through
this mechanism. Input records and evidence are never rewritten.

```sh
python -m src.validation.processed_handoff \
  --root /path/to/candidate \
  --manifest /path/to/processed_manifest.json \
  --handoff /path/to/reviewed-handoff.json \
  --reference docs/validation/01A-78/reference.json \
  --source docs/provenance/gsa_manifest.json > /path/to/validation-report.json
```

Exit code 0 means the selected candidate passed this scoped comparison; 1 means
failure with discrepancies in `errors`. The candidate must be a JSON record list
or an object with a `records` list. CSV/Parquet conversion is deliberately not
implicit: ask 77 for the JSON serialization, retain its manifest, then verify
cross-format consistency separately. A release with more than the 27 reference
records needs an explicitly reviewed scope extension; this gate rejects extras.

Synthetic file tests cover complete pairing, removal/duplication, wrong IDs,
corrupted values/coordinates/NoData, schema omissions, version/provenance mismatch,
actual byte tampering, source-manifest drift and explicit producer labels. They
validate the gate, not production 77 output. Final 01A-78 completion still needs
actual candidate outputs, discrepancy resolution and independent teammate review.


## September 29 resumed gate audit

The gate now also rejects a reference file with fewer than 26 points, duplicate
reference names, or a non-bbox area. A regression first demonstrated that deleting
the same point from the reference, candidate and bindings could incorrectly pass
the saved gate. The explicit reference-scope check closes that gap. Reference
bytes are hashed for review; this does not authenticate independently supplied
reference values. Use the committed, independently executed reference evidence.

Live observation on September 29 at approximately 09:32 EDT: YouTrack 01A-77
remains In Progress, with every exit criterion unchecked and no comments;
01A-78 remains In Progress and 01A-79 To Verify. GitHub main is `aea3366`;
PR27 is `6f463ff`, PR33 `6abac44` and PR34 `57b4045`, all still open.
No final candidate manifest was found in the local Capstone search; this is not
a claim about uninspected teammate storage. The actual producer output, commit,
command/configuration/run evidence and matched area remain external dependencies.
The September 29 09:12 status report is still the newest dated status report.
