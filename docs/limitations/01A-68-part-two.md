# 01A-68 - Consolidate data-quality checks: Part Two

Matthew Kope - Team Aurora | September 23, 2026 EDT

**Result: evidence produced for criteria 6-9; ready for independent review.** This replaces the proposed-work plan with a full audit and implemented missing-data checks. Unknown causes are explicitly counted, as criterion 7 permits. Reviewer acceptance and merge remain pending; no official board checkboxes were changed.

## Dataset identified

**Primary:** Global Solar Atlas 2.0, Solargis for World Bank/ESMAP, model **v2.2.68**, May 2026 release, periods ending 2025. Nine source archives contain 20 rasters. Solar files are dated May 6, 2026; ELE is dated May 5, 2025. Monthly PVOUT values are **climatological averages of daily electricity yield (kWh/kWp/day), not historical monthly observations**.

The audited derivative is `gsa_1km_parquet`: **49 files, 184,523,769 retained cells, 20 layers**. All 49 SHA-256 fingerprints match the September 18 evidence. Counts below describe cells retained by annual PVOUT, not worldwide land/ocean completeness. Native pilot evidence is a separate population: **26 places x 20 layers = 520 samples**. Dataset identity and runtime fingerprints are in [run.json](evidence/part-two/run.json) and [input hashes](evidence/part-two/derived-inputs.csv).

## 6. Quantify missing values and valid zeros - implemented

Each row has the same expected count: **184,523,769**. Non-null nonfinite count is **0 in every layer**. Zeros are a subset of finite values, never counted as missing.

| Layer | Valid count | Missing | Valid zeros | Cell coverage |
|---|---:|---:|---:|---:|
| Annual PVOUT | 184,523,769 | 0 | 0 | 100%* |
| Each PVOUT month, Jan-Dec | 184,523,386 | 383 | 0 | 99.999792% |
| GHI, DIF, GTI (each) | 183,937,020 | 586,749 | 0 | 99.682020% |
| DNI | 183,936,804 | 586,965 | 0 | 99.681903% |
| OPTA | 184,523,769 | 0 | 243,913 | 100% |
| TEMP | 184,523,769 | 0 | 251,888 | 100% |
| ELE | 184,523,769 | 0 | 256,048 | 100% |

**Note:** Annual PVOUT completeness follows from row selection. The **same 383 coordinates are missing in all twelve months**: both the union and intersection contain 383 cells. This is 4,596 missing cell-month entries, not 4,596 different locations. [All 20 layer statistics](evidence/part-two/layer-statistics.csv) include exact counts, coverage, ranges, means and status. Finite does not guarantee domain validity: the original elevation/coastal limitations still apply.

## 7. Classify missing cases - implemented, unknowns retained

**Every missing derived cell's overlapping native source footprint was inspected**, not merely its center or a sample. Categories reconcile to each layer's missing count.

| Layer | Source footprint has no valid data | Other/unknown | Outside source extent |
|---|---:|---:|---:|
| Each PVOUT month | 383 | 0 | 0 |
| GHI, DIF, GTI (each) | 383 | 586,366 | 0 |
| DNI | 448 | 586,517 | 0 |

Source-layer missingness means no finite, unmasked source cell overlaps the output cell. It establishes missing source support, not the physical reason for a mask. Unknown cases have some valid native support but a missing derived value. Source support alone does not establish the correct resampled result. Three traced GHI examples reproduced NoData with the original 300-row average-resampling operation, a bounded read and a one-cell read; this did not establish a correct replacement or confirm a converter defect. They remain unknown, with no guessed cause or automatic repair.

Separately, Reykjavik is **inside** the raster bounds but masked in 18 solar layers; TEMP and ELE are available. All 18 are classified as source-layer missingness in the pilot register. Evidence: [complete classification counts](evidence/part-two/missingness-classification.csv), [traceable footprints](evidence/part-two/source-footprint-examples.csv), [resampling diagnostic](evidence/part-two/resampling-diagnostic.json), [pilot classifications](evidence/part-two/pilot-missingness-classification.csv).

## 8. Preserve NoData without imputation - implemented

The audit reads source data and writes only evidence files. **No GSA dataset values were changed or filled.** Size/mtime guards confirmed no input changes during the run. Tests also verify unchanged fixture SHA-256 hashes, masked zero versus valid zero, null retention through raster sampling and JSON/CSV/Parquet serialization, and retention of unavailable pilot locations. CSV represents null as a blank with an explicit status; JSON and Parquet retain null.

NASA POWER/ERA5 values must remain separate alternatives with source, units, period, method and validation status. They are not written into missing GSA fields. This policy and the read-only run are recorded in [run.json](evidence/part-two/run.json).

## 9. Make statistics accountable - implemented

Every layer's range and cell mean now carries expected/valid/missing/nonfinite counts, coverage and complete/partial/unavailable status. Means exclude missing and nonfinite values. These are **unweighted retained-cell means**, not area-weighted global estimates. Available sums are explicitly partial when inputs are missing; a sum of monthly daily averages is not an annual energy total.

For annual/monthly PVOUT reconciliation, require a valid annual value and all 12 months, with the documented 365.25-day climatological weights. **25/26 places are comparable**, each supported by 12/12 months and 365.25/365.25 day weight. Maximum absolute residual: **0.00049301013 kWh/kWp/day**. Reykjavik has 0/12 valid months, zero weight coverage and unavailable mean/comparison. Overall pilot availability: **502/520 samples (96.538462%)**. [Pilot statistics](evidence/part-two/pilot-monthly-statistics.csv) retain every place and its denominators.

**Validation: 25 tests passed.** Hand-calculated cases cover zero/null/nonfinite separation, partial sums, all-missing inputs, missing months, invalid annual values, full source footprints, and an all-unavailable pilot run. Black formatting and the fatal-error lint pass passed; the informational style pass has one Black slice-spacing E203 warning. Rasterio emitted 26 pending-deprecation warnings. [Validation record](evidence/part-two/validation.json).

## Supplement identified and tested

**NASA POWER daily point data**, community `RE`, parameter **`ALLSKY_SFC_SW_DWN`** (all-sky surface shortwave downward radiation), is the concrete supplementary candidate. A Reykjavik query for January 1-7, 2024 returned **7/7 valid days, 0 fill values**, range **0.0389-0.0662 kWh/m2/day**, mean **0.0550143 kWh/m2/day**. Returned source: `SYN1DEG`; API v2.10.0; local solar time. [Saved API response](evidence/part-two/power-reykjavik-2024-01-01-07.json) and [access check](evidence/part-two/power-access-check.json).

This confirms access at one GSA-missing location, not suitability at every gap or equivalence to GSA climatology. NASA lists POWER under [CC BY 4.0](https://registry.opendata.aws/nasa-power/); the [solar grid is 1 x 1 degree](https://power.larc.nasa.gov/docs/tutorials/service-data-request/api/), much coarser than GSA. It provides historical radiation estimates, not panel electricity output or actual real-time readings. A separate PV model, installation assumptions and aligned time periods are required to estimate kWh/kWp/day. **Keep GSA as the implementation priority; prototype POWER separately.** ERA5 remains a comparison candidate; no ERA5 download or PV-generation model is claimed here.

## Reproduce and review

Install `requirements.txt` plus pytest, black and flake8. From the repository root:

```sh
python -m src.preprocessing.audit_gsa_missingness \
  --raw-dir /path/to/global-solar-atlas/full \
  --parquet-dir /path/to/global-solar-atlas/gsa_1km_parquet \
  --output /tmp/01A-68-part-two-review
python -m pytest tests/unit -q
```

Raw input must contain one extracted copy of each of the 20 TIFFs. Keep the output directory separate from inputs. Exact versions and script/manifest/roster hashes are recorded in the run evidence. This completes the added audit implementation and evidence for [01A-68](https://daencapstone.myjetbrains.com/youtrack/issue/01A-68); independent acceptance occurs through [PR #13](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/13).

Attribution: Global Solar Atlas 2.0, developed and operated by Solargis s.r.o. on behalf of the World Bank Group, utilizing Solargis data, with funding from ESMAP. Full terms and attribution: [source manifest](../provenance/gsa_manifest.md).
