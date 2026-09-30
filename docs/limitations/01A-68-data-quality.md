# 01A-68: Consolidated Global Solar Atlas quality checks

Author: Matthew Kope | Evidence collected: September 18, 2026 | Status: ready for independent review

**Result:** the 26-place pilot is accounted for: 25 places have values in all
20 inspected rasters; Reykjavik is an explicit solar-coverage exception.
Annual and monthly PVOUT metadata agree, and the 25 comparable pilot values
reconcile within storage-rounding precision. The source package is usable for
climatological solar comparisons with the limitations below. This is not a claim
that every numeric auxiliary value is valid terrestrial data.

Task: [01A-68](https://daencapstone.myjetbrains.com/youtrack/issue/01A-68), under
[01A-67](https://daencapstone.myjetbrains.com/youtrack/issue/01A-67).

**September 23 addendum:** [Part Two](01A-68-part-two.md) implements and supplies fresh evidence for the four added missing-data criteria (6-9), including valid-zero counts, exhaustive source-footprint classification, NoData preservation and statistical denominators. The September 18 evidence below is retained as the original audit.

## Exit-criterion evidence

| Official criterion | Evidence for review |
|---|---|
| Quality table with check, result and evidence for all six dimensions | The consolidated table below |
| All 26 pilot places covered or exceptions listed | [26-place coverage register](evidence/pilot-coverage.csv), including Reykjavik |
| Value ranges compared with GSA documentation and discrepancies noted | Range comparison and discrepancy register below; [all 20 range rows](evidence/derived-ranges.csv) |
| Metadata consistency across annual and monthly layers confirmed | Metadata comparison below; [per-file metadata and XML descriptions](evidence/metadata.json); [agreement results](evidence/run.json) |
| Table committed under `docs/limitations/` via PR | This document and its evidence are the task-branch PR deliverable; peer approval and merge remain separate |

## Scope and evidence population

The inventory follows the nine archives in the existing
[source manifest](../provenance/gsa_manifest.md): annual PVOUT, twelve monthly
PVOUT rasters, GHI, DNI, DIF, GTI, OPTA, TEMP and ELE. It covers the full available
package, including auxiliary layers, without deciding which layers a future MCP
tool must expose. The [pilot roster](evidence/pilot-places.csv) preserves the
existing 16 use-case plus 10 Virginia presets used for Sprint 2; this audit does
not assert a new partner ratification.

Two populations must be kept separate:

- **Native evidence:** metadata for all 20 rasters; 520 containing-cell samples
  at the 26 query points; four additional PVOUT boundary/ocean controls.
- **Derived evidence:** a fresh scan of 49 Parquet files containing 184,523,769
  rows retained by the annual PVOUT mask. Irradiance was averaged from its native
  grid onto this 1 km grid. These ranges and null counts are not whole-native-
  raster extrema or ocean coverage percentages.

The audit verifies all nine archive hashes against the existing manifest and
records hashes for the 49 derived inputs, source XML and pilot roster. Archive
integrity is confirmed; this run does not byte-compare every extracted TIFF with
its ZIP member. It does not depend on an unmerged EDA notebook executing.

## Consolidated quality table

| Dimension | Check | Result and interpretation | Evidence |
|---|---|---|---|
| Completeness | Exact raster inventory, archive integrity, expected pilot count, derived null/nonfinite counts | 20/20 rasters, 9/9 archive hashes matched, 26/26 pilot places recorded. Derived annual PVOUT has zero nulls by construction. Each monthly PVOUT column has 383 nulls; GHI/DIF/GTI each 586,749; DNI 586,965. No non-null nonfinite values in any derived layer. | [Archives](evidence/archives.csv), [coverage](evidence/pilot-coverage.csv), [ranges/counts](evidence/derived-ranges.csv) |
| Coverage | Containing-cell sampling with separate out-of-extent and masked-in-bounds outcomes | 25 places have all 20 layers. Reykjavik is in bounds but masked for 18 solar layers; TEMP/ELE remain numeric. All 26 are retained in the register. Northern/eastern/southern boundary controls are outside; an Atlantic control is masked inside. | [520 samples](evidence/native-pilot-samples.csv), [coverage](evidence/pilot-coverage.csv), [controls](evidence/boundary-controls.csv) |
| Validity | Global derived ranges and negative/nonfinite counts compared with provider meanings; native recheck of extreme elevations | PVOUT and irradiation have no negative values; OPTA spans 0-65 degrees. TEMP negatives are compatible with Celsius. ELE spans -5059 to 8424 m, with 10,190,974 negative values. Ten lowest derived elevations exactly match native ELE, but must not be treated as valid onshore terrain merely because PVOUT is present. | [Ranges](evidence/derived-ranges.csv), [native elevation checks](evidence/elevation-investigation.csv), [source meanings](evidence/metadata.json) |
| Consistency | Annual/monthly metadata agreement; day-weighted monthly PVOUT compared with annual PVOUT at each pilot | All 13 PVOUT rasters agree on geometry/CRS/dtype/NoData/scale/unit/file date. All 25 comparable pilots fall within a 0.00101 kWh/kWp/day rounding diagnostic; maximum absolute residual 0.00049301013. Reykjavik is not comparable, not a zero. | [Metadata](evidence/metadata.json), [25 comparisons plus exception](evidence/annual-monthly-consistency.csv), [run summary](evidence/run.json) |
| Units/coordinates | Source XML meanings, native spacing, query versus cell-center coordinates, scale/offset and boundary behavior | EPSG:4326 throughout; query coordinates are supplied as longitude/latitude to raster indexing. Native spacing differs: irradiance 9 arcsec, PVOUT/TEMP/ELE 30 arcsec, OPTA 120 arcsec. PVOUT is kWh/kWp/day; irradiation kWh/m2/day. Band unit tags are empty, so XML and the documented layer mapping are required. | [Metadata](evidence/metadata.json), [samples with units and indices](evidence/native-pilot-samples.csv), [provider catalogue](https://datacatalog.worldbank.org/search/dataset/0038641/world-photovoltaic-power-potential-pvout-gis-data-global-solar-atlas) |
| Metadata | Annual versus monthly meaning and per-layer source dates, periods and provenance | Annual/monthly PVOUT share daily-total units and the period ending 2025, with region-dependent start years. Their temporal aggregation differs intentionally. TEMP's XML period is 1994-2025. ELE has a different source file date (2025-05-05); other archives are dated 2026-05-06. XML edition `version 1` is not the package/model identifier v2.2.68. | [XML fields and dates](evidence/metadata.json), [archive dates/source URLs](evidence/archives.csv), [existing provenance](../provenance/gsa_manifest.md) |

## Coverage and consistency details

The coverage CSV contains one row per pilot and lists every missing layer.
Reykjavik is at 64.1466 N, 21.9426 W, inside the raster rectangle. It is masked in
annual PVOUT, all 12 monthly PVOUT rasters, GHI, DNI, DIF, GTI and OPTA. TEMP is
4.3125 degrees C and ELE is 16 m there. Neither auxiliary value supplies solar
coverage. Claims that Reykjavik is north of 65 N are incorrect.

The previous pilot extract has 25 unique rows and omits Reykjavik; its exact
hash and the missing-name comparison are in
[legacy-extract-audit.json](evidence/legacy-extract-audit.json). The committed
quality register corrects the reporting omission. It does not silently alter
the upstream extract or complete another member's 01A-64 task.

The sampler uses the containing raster cell, not the nearest surviving land
cell. Out-of-extent, masked, nonfinite and available are distinct states; zero is
a legitimate numeric value. Extra controls are not counted among the 26 pilots.

For monthly consistency, use weights
`31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31`, divided by 365.25. Compare
this weighted daily climatology with the annual daily value. The diagnostic
tolerance 0.00101 allows two quantities rounded to 0.001 plus floating-point
slack; it is a team check, not a provider accuracy guarantee. An unweighted
monthly average is not the same statistic. This comparison covers pilot
locations, not every global cell.

## Range comparison with provider documentation

The downloaded XML describes the units and physical quantities, but the inspected
XML abstracts/quantity definitions and World Bank catalogue do not specify
release-specific hard numerical min/max validity bounds. Accordingly, the table
compares observed ranges with documented meaning and identifies discrepancies;
it does not invent provider thresholds or use map colour legends as bounds.
All values below are fresh **derived-grid** extrema, rounded for display. Exact
floating-point values and counts for each of the twelve months are in
[derived-ranges.csv](evidence/derived-ranges.csv).

| Layer | Observed min to max | Documentation comparison and disposition |
|---|---|---|
| Annual PVOUT | 0.725 to 6.735 kWh/kWp/day | Matches the XML's annual average of daily specific-yield totals; nonnegative. These are daily averages, not annual energy totals. |
| Monthly PVOUT | 0.007 to 8.726 kWh/kWp/day across the 12 monthly columns | Matches the XML's monthly average of daily totals; nonnegative. A high individual month may exceed the maximum annual average. This is a climatology, not a time series. |
| GHI | 0.89225 to 7.48394 kWh/m2/day | Global horizontal irradiation, nonnegative. Derived averages do not establish native 9-arcsec extrema. |
| DNI | 0.30150 to 10.67050 kWh/m2/day | Direct-normal irradiation, nonnegative. It is measured on a different reference plane from GHI; DNI greater than GHI is not by itself an error. |
| DIF | 0.80931 to 2.97431 kWh/m2/day | Diffuse-horizontal irradiation, nonnegative. Same derived-grid caveat. |
| GTI | 0.93644 to 8.21062 kWh/m2/day | Irradiation at optimum tilt, nonnegative. It need not be bounded by horizontal GHI. |
| OPTA | 0 to 65 degrees | Compatible with an inclination angle; values lie within the team's physical 0-90 degree sanity range. This is not a published GSA min/max guarantee. |
| TEMP | -37.5625 to 34.75 degrees C | XML describes annual mean air temperature for 1994-2025; negatives are valid Celsius values, not automatically missing data. |
| ELE | -5059 to 8424 m | XML describes elevation and cites SRTM, viewfinderpanoramas and GEBCO_2014. Deep negatives require a land/coast interpretation constraint; see investigation below. |

Provider references: the per-file XML descriptions in
[metadata.json](evidence/metadata.json), and the
[World Bank GSA catalogue](https://datacatalog.worldbank.org/search/dataset/0038641/world-photovoltaic-power-potential-pvout-gis-data-global-solar-atlas)
(read September 18; catalogue metadata last updated January 24, 2023). The
downloaded release XML takes precedence over older general catalogue metadata.

### Elevation investigation and usage constraint

The lowest retained cell is approximately 20.279167 S, 157.379166 W:
derived ELE = native ELE = -5059 m; derived PVOUT = native PVOUT = 4.398.
All ten lowest derived ELE values match their source cells exactly. This rules
out conversion introducing those ten extreme values; it does not certify their
meaning for land applications.

The ELE XML explicitly cites GEBCO_2014 among its inputs. GEBCO describes that
product as a continuous ocean-and-land terrain model with negative bathymetric
depths ([GEBCO/BODC documentation](https://www.bodc.ac.uk/data/documents/nodb/301801/)).
Combined with the oceanic coordinates and different PVOUT/ELE masks, this is
consistent with a coastal/island mask mismatch and bathymetry surviving the
PVOUT selection. That causal interpretation is an inference, not provider
confirmation for these exact cells. Do not clamp every negative elevation to
zero: valid land can also lie below sea level. Before terrain/site screening,
require an appropriate independent land mask and investigate suspect coastal
cells. The audit leaves source values unchanged and records this limitation.

## Annual/monthly metadata matrix

All rasters have one band, EPSG:4326, bounds [-180, -60, 180, 65], scale 1 and
offset 0. The 13 PVOUT rasters also have identical affine transforms. Their
different annual/monthly descriptions are expected. The monthly archive holds
12 single-band files; existing manifest text describing "12 bands" must not be
read as one multiband TIFF.

| Layer group | Dimensions (width x height) | Native spacing | dtype / declared NoData | Temporal meaning |
|---|---|---|---|---|
| Annual PVOUT | 43200 x 15000 | 30 arcsec | float32 / NaN | Annual average of daily totals; regional start years through 2025 |
| PVOUT Jan-Dec | 43200 x 15000 each | 30 arcsec | float32 / NaN | Monthly averages of daily totals; same regional period description |
| GHI/DNI/DIF/GTI | 144000 x 50000 | 9 arcsec | float32 / NaN | Annual averages of daily totals; regional start years through 2025 |
| OPTA | 10800 x 3750 | 120 arcsec | float32 / NaN | Optimum inclination, not a time series |
| TEMP | 43200 x 15000 | 30 arcsec | float32 / none | Annual mean, 1994-2025 |
| ELE | 43200 x 15000 | 30 arcsec | int16 / none | Static terrain/elevation product |

### Discrepancy register and handoff

| Finding | Evidence | Disposition / downstream constraint |
|---|---|---|
| Pilot extract says 26 but contains 25 | [Legacy extract audit](evidence/legacy-extract-audit.json) | This PR supplies the complete 26-row register. Extraction work should retain exceptions rather than dropping them. |
| Existing OPTA provenance says 30 arcsec | Native TIFF is 120 arcsec; provider catalogue agrees | Use 120 arcsec as native resolution. A 1 km output grid does not create 1 km source detail. Record correction for provenance/pipeline owners; this PR does not rewrite their artifacts. |
| Common `layer_date=2026-05-06` obscures ELE's date | ELE archive dated 2025-05-05; XML timestamp 2024-05-24 | Preserve source file date, XML metadata timestamp, model release and observation period separately. Do not call all of them "dataset date." |
| Package annualization uses 365 | Provider catalogue uses 365.25; the pilot weighted comparison supports that convention | Use/document 365.25 for climatological comparisons here. Difference from 365 is 0.06845% relative to 365.25, not a new data-quality anomaly. |
| Earlier prose uses a shared irradiance null count | Recomputed DNI 586,965 versus 586,749 for GHI/DIF/GTI | Retain layer-specific counts. Each monthly PVOUT count is independently confirmed as 383. |
| Whole-grid completeness confused with retained-row completeness | Annual raster has 648,000,000 cells; derived table retains 184,523,769 | Zero annual nulls in the derived table is a selection property, not global land/ocean completeness. This run does not re-count every native raster mask. |
| Extreme negative ELE survives PVOUT selection | Ten source-cell matches | Document auxiliary-mask mismatch; apply a land/coast validation before terrain-based uses. |

These are documented limitations and handoffs, not unexplained blank checks.
01A-69/70 own broader question fitness and mitigation decisions; 01A-78 owns
validation of the eventual pipeline outputs; 01A-64's provider API comparison
is separate and is not claimed complete by this PR.

## Reproduce and independently review

For rerun behavior and the September 29 optional hardening verification, see
[the audit reproduction notes](01A-68-audit-reproduction.md). The measured
evidence and historical run counts below are retained unchanged.

Raw data location: **Team site > Files > Data > global-solar-atlas > raw**.
Derived input: the sibling **gsa_1km_parquet** folder; legacy pilot CSV: sibling
**extracts/gsa_pilot_places_all_layers.csv**. Copy the nine original ZIPs into a
local raw directory and extract them beneath that directory, preserving their
TIFF/XML pairs. Exactly one copy of each expected raster must be present. Do
not point at a directory containing duplicate extractions.

From the repository root, install project requirements and the audit's optional
DuckDB dependency. The full recorded run used DuckDB 1.5.5; other exact runtime
versions are in [run.json](evidence/run.json). With a virtual environment active:

```sh
python -m pip install -r requirements.txt
python -m pip install duckdb==1.5.5
python -m src.preprocessing.audit_gsa_quality \
  --raw-dir /path/to/global-solar-atlas/raw \
  --parquet-dir /path/to/global-solar-atlas/gsa_1km_parquet \
  --pilot-extract /path/to/global-solar-atlas/extracts/gsa_pilot_places_all_layers.csv \
  --verify-archives \
  --output /tmp/01A-68-review
```

The command reads inputs and writes only its output directory. Never use the raw
data directory as the output directory. A fast native-only run can omit
`--parquet-dir`, `--pilot-extract` and `--verify-archives`; it is not a replacement
for the full evidence run. Only small audit outputs are committed, not rasters,
archives or the Parquet dataset.

Review the run counts (20 rasters, 26 places, 520 samples, 502 values, 18 masked),
all annual/monthly metadata agreement flags, the 25 within-rounding comparisons
and one exception, archive matches, input hashes and range counts. Fresh
timestamps and environment versions can differ; investigate input-hash changes
before comparing results. CSV floating-point residuals may vary slightly by
library version; compare them with the stated tolerance. The exact source data
and correct layer identification matter more than matching a timestamp.

Offline regression checks cover containing-cell selection, zero values,
in-bounds NoData, half-open boundaries, nonfinite cells without a NoData flag,
weighted climatology, duplicate/missing rasters and invalid pilot lists:

```sh
python -m pytest tests/unit/test_gsa_quality.py
```

Independent reviewer approval has not been obtained by the author. The task is
ready for review with documented exceptions, not marked Done. No YouTrack card
or Teams message was changed as part of this work.

Attribution: Data obtained from the Global Solar Atlas 2.0, developed and operated
by Solargis s.r.o. on behalf of the World Bank Group, utilizing Solargis data,
with funding provided by ESMAP. See the [source manifest](../provenance/gsa_manifest.md)
for the full attribution and licence terms.
