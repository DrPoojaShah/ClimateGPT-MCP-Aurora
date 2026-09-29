# Native quality audit reruns — September 29, 2026

These notes accompany optional MAT-49 hardening of the original
`src/preprocessing/audit_gsa_quality.py`. PR13 is merged and YouTrack 01A-68
is Done; the completed EC6–9 implementation and historical measured files are
unchanged. This is not another full derived-grid audit.

## Input layout and invocation

Keep all nine original ZIPs directly under `--raw-dir`, and extracted TIFFs with
their adjacent `<layer>.tif.xml` files beneath that directory. There must be
exactly one raster for each expected layer. `--verify-archives` reads and checks
the ZIPs; a native-only run still reads TIFF/XML pairs but records archive hashes
as not checked. This layout was already documented in the original report.

The default roster and source manifest now resolve from the script's repository,
independently of the shell working directory. Explicit relative paths still
resolve from the shell working directory. From any directory, using a Python
environment with the repository's requirements installed:

```sh
python /path/to/repository/src/preprocessing/audit_gsa_quality.py \
  --raw-dir /path/to/raw --output /path/to/new-review-output
```

Use a fresh output directory outside raw inputs and committed evidence. Add
`--parquet-dir`, `--pilot-extract` and `--verify-archives` for the corresponding
full checks described in the original report. DuckDB is already in project
requirements; only the derived-table audit imports it. No dependency or CI lock
changes are part of this patch. Preserve exact runtime versions for comparisons.

A supplied roster can contain any nonempty set of unique named places with valid
coordinates. Counts follow its actual length and the configured layer inventory.
The approved historical study still has 26 places and 20 layers; a custom roster
is a different scope, not evidence that those original places were validated.
The annual/monthly audit still requires annual PVOUT and all 12 monthly layers.

Empty CSV output requests fail before truncating an existing file. Missing or
malformed roster/legacy tables produce errors; file handles close before further
work. Empty derived tables fail clearly and close the DuckDB connection. Earlier
successful partial output files may remain after a later failure; only a completed
run with its corresponding `run.json` is evidence of success. Do not reuse an old
summary after failure. CSV/JSON Git attributes require LF checkout line endings.

## Current verification versus historical evidence

On main `aea33668e6be9b16b3a30b02d6e06ace3c636c2b`, the empty-maximum default,
DuckDB declaration, named out-of-range coordinate error and ZIP/TIFF/XML layout
instructions were already resolved. EC6–9 were independently reviewed before
merge. Cosmetic `dict()` rewrites are not needed for correctness and are omitted.
The old PR13 body still states its historical 25-test run as current; no closed
PR body was edited during this scoped work.

Tests cover empty output without truncation, malformed/duplicate headers and row
widths, invalid/nonfinite coordinates, Unicode names, a one-place roster,
CWD-independent defaults, missing optional DuckDB, empty real Parquet cleanup,
and real tiny-raster runs with two places and 14 layers. Both valid-zero and
all-missing runs preserve their meaning and finish with correct dynamic counts.
Full local unit suite: 66 passed, 1 optional PyArrow skip, 1197 existing/runtime
deprecation warnings. Python 3.12.11, Rasterio 1.4.3/GDAL 3.9.3, NumPy 2.5.3,
DuckDB 1.4.3. Black 26.1.0 and fatal Flake8 checks pass.

A native-only run against the staged original 20 rasters produced 26 pilots,
520 samples, 502 values and 18 masked cells; 25 annual/monthly comparisons remain
within rounding, one is not comparable. Maximum absolute residual remains
0.0004930101299347456. Coverage, consistency, boundary and metadata files match
committed historical evidence byte-for-byte. The native sample table has four
Berlin radiation-layer cell-index/latitude differences versus that older runtime,
including one changed GTI value. Re-running **unchanged main in the same current
environment produces exactly the same differences**: all six native output
files match the patched run byte-for-byte. No patch-induced scientific result
change was found. The runtime/grid-boundary reproduction discrepancy remains
explicit; its precise dependency cause was not isolated and no evidence was
rewritten to hide it.

Local comparison outputs: `/tmp/a78-audit-main-native-20260929/` and
`/tmp/a78-audit-hardening-native-20260929/`. Archive verification, legacy-extract
comparison and the full derived dataset were omitted in this comparison; it
cannot replace the historical full-run evidence. The new script hash naturally
differs; old `run.json` files continue identifying their original executed script.
