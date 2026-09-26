# 01A-74 — Generic Consumer and Output Requirements

**Task:** [01A-74](https://daencapstone.myjetbrains.com/youtrack/issue/01A-74) Derive generic consumer and output requirements
**User story:** [01A-72](https://daencapstone.myjetbrains.com/youtrack/issue/01A-72) Develop Test Questions and Consumer-Oriented Data Requirements (Scenarios 3 and 4)
**Author:** Pooja Jitendra Shah · **Date:** 25 September 2026 · **Status:** Draft for team review (v0.2: NASA POWER in scope; referenced by 01A-76)
**Feeds:** [01A-76](https://daencapstone.myjetbrains.com/youtrack/issue/01A-76) generic schema and serialisations (cites this document per the 01A-74 exit criteria); 01A-79 data dictionary; 01A-81/82/83 MCP server, tool description and tests

---

## 1. Purpose and scope

This document translates the test-question catalogue, the EDA and quality findings, and partner feedback into **generic requirements** for three kinds of downstream consumer:

- **LLM consumers:** ClimateGPT or any MCP client.
- **Analytics consumers:** notebooks, Python/R/SQL, BI tools.
- **Map consumers:** GIS and web maps.

It defines what every output must carry:
- spatial context;
- temporal meaning;
- unit;
- provenance;
- availability and status;
- statistical and aggregation context;
- serialisation.

It does **not** implement any consumer application, and it does not fix field names or types; that is the job of the 01A-76 schema ADR.

Requirements are written as data content and behaviour, **not as question–answer pairs** (01A-72, Scenario 3). Keywords follow the usual convention: **MUST** is mandatory; **SHOULD** is expected unless a documented reason exists; **MAY** is optional.

Requirement IDs (e.g. `R-T3`) are stable, so the schema ADR, data dictionary and tests can cite them.

## 2. Evidence used

| Input | Location | What it contributes |
|---|---|---|
| Test-question catalogue Q01–Q30 | 01A-73 (`01A-73.xlsx`, sbatchu3; Done) | Personas, spatial/temporal requirements, expected output types |
| Use-case fitness assessment | 01A-69, branch `01A-69-gsa-use-case-fitness`, [PR #23](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/23) | Supported / Partially Supported / Unsupported per question |
| Data-quality checks, Parts One and Two | 01A-68, branch `01A-68-data-quality`, [PR #13](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/13) | Missing vs valid-zero counts; missingness classes; accountable statistics; null handling per format |
| Limitations record v1.3 and data dictionary stub | 01A-70, branch `01A-70-limitations-record`, [PR #19](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/19) | L1–L12: NoData states, coverage, resolution, temporal basis, uncertainty, reference system, attribution |
| GSA + NASA POWER cross-dataset demo | 01A-71, branch `01A-71-gsa-nasa-power` | Monthly pattern comparison; unit non-equivalence; Reykjavik coverage difference |
| Enrichment evaluation (four professor sources + POWER/ERA5) | 01A-92 (jkope, report 23 Sep 2026) | GSA first; NASA POWER as the first historical pilot; ERA5 as follow-on; PVGIS as a later modelled-PV benchmark. Team decision 25 Sep 2026: NASA POWER is in Sprint 2 scope |
| Response-test preparation | 01A-83, branch `01A-83-response-test-preparation` | Proposed response statuses and test assertions (synthetic) |
| Local MCP validation | 01A-94, branch `01A-94-local-mcp-validation` | stdio MCP client/server harness; data tools deferred |
| GSA provenance and manifest | `docs/provenance/` (main) | Model v2.2.68, release May 2026, period ending 2025, CC BY 4.0 attribution |
| Partner and professor feedback | Sprint 2 partner meeting notes | Long-term averages **and** change over time; do not create data; averages need a stated number of years; combining datasets requires the same measurement basis; show how the MCP is tested without the ClimateGPT front end; handle data updates |

## 3. Consumers

| Consumer | Typical user and access path | What goes wrong without these requirements |
|---|---|---|
| **LLM** | ClimateGPT or a test MCP client calls an MCP tool and turns the result into a natural-language answer | The model reports NoData as "0", presents a climatology as "this year", calls PV potential "your roof's output", or merges two sources into one number |
| **Analytics** | Analyst loads a table into pandas/R/SQL/BI and computes statistics, joins and charts | Silent NaN or blank propagation, wrong units after joins, averages over incomplete areas presented as complete, mixed versions in one table |
| **Map** | GIS or web map renders points, polygons or grid cells with a legend | NoData painted as the lowest colour class, wrong CRS, point values drawn as if they covered an area, legend missing unit or time meaning |

The three consumers share the same underlying records (§4). They differ only in presentation and serialisation (§5, §6).

## 4. Requirements common to all consumers

### 4.1 Value and unit

| ID | Requirement |
|---|---|
| R-U1 | Every numeric value **MUST** carry its unit as text, taken from the data dictionary, not from raster tags (band unit tags are empty; L12). |
| R-U2 | GSA PVOUT **MUST** be labelled `kWh/kWp/day` (long-term average daily total). A yearly figure **MAY** be offered, but **MUST** be labelled as a conversion and state the factor. The data dictionary uses ×365.25 (L4, L6). |
| R-U3 | Irradiation values (GSA GHI/DNI/DIF/GTI, NASA POWER `ALLSKY_SFC_SW_DWN`) **MUST** be labelled `kWh/m²/day` or their native unit. They **MUST NOT** be relabelled or compared as PVOUT (01A-69 §5.9; 01A-71). |
| R-U4 | PVOUT **MUST** be described as the *potential* of a reference 1 kWp fixed, optimally tilted crystalline-silicon system, never as the output or generation of a named installation (L6). |
| R-U5 | Precision **SHOULD** follow the source's meaningful precision (two decimals for PVOUT; L5). Analytics outputs **MAY** keep full float precision, with the display precision documented. |

### 4.2 Spatial context and resolution

| ID | Requirement |
|---|---|
| R-S1 | Every value **MUST** identify the requested location (query latitude/longitude, or area definition) **and** the location the value actually represents (matched cell centre or area). |
| R-S2 | Every value **MUST** state its `data_basis`, i.e. how it was derived: a cell value at a reference point, an area mean, or a grid-cell value (L3, L10). |
| R-S3 | Every value **MUST** state the native spatial resolution of the layer it came from. GSA PVOUT/TEMP/ELE: 30 arc-sec (~1 km). GHI/DNI/DIF/GTI: 9 arc-sec (~250 m). OPTA: 120 arc-sec. NASA POWER solar: 1° × 1° (L3; 01A-92). A resampled output grid **MUST NOT** be described as having finer detail than its source. |
| R-S4 | The coordinate reference system **MUST** be stated (EPSG:4326 for all current sources). |
| R-S5 | Outputs **MUST** respect provider coverage: GSA covers 60°S–60°N (65°N west of 40°E; Iceland absent; L2). Out-of-coverage requests return a status, not a value (§4.5). |
| R-S6 | Place names that resolve to several candidates **MUST** return the candidates rather than a guess; the resolved identifier (e.g. GeoNames id), name, country and coordinates **SHOULD** be returned (L10). |
| R-S7 | Site- or rooftop-level questions **MUST** be declined or qualified: a ~1 km (or 1°) value does not describe an individual roof or plot (L3). |
| R-S8 | Each value **SHOULD** carry an `uncertainty_class` (`typical` ≈ ±4%, `elevated` ≈ up to ±8%) derived from the provider's accuracy regions (L5). |

### 4.3 Temporal meaning

Temporal meaning (the `temporal_interpretation` field in 01A-76 terms) **MUST** be one of the following controlled categories. The categories separate long-term climatology, historical dated records, seasonal/monthly values, higher-frequency data and current conditions (exit criterion 8).

| Category | Meaning | Current source | Status today |
|---|---|---|---|
| `long_term_climatology` | Multi-year modelled average; not any specific year | GSA annual PVOUT and other annual layers | Available |
| `monthly_climatology` | Typical value for a calendar month across many years; **not** a specific historical month | GSA `PVOUT_01…12` | Available |
| `historical_dated` | Value for a specific past day, month or year (satellite/model-based estimate, not a ground measurement) | NASA POWER daily/monthly (from 1984) | In Sprint 2 scope; not yet in the processed pipeline |
| `higher_frequency_dated` | Hourly or sub-daily value for a specific past time | NASA POWER hourly (from 2001) | In Sprint 2 scope; not yet in the processed pipeline |
| `recent_provisional` | Most recent dated values, with a documented lag, which may later be revised | NASA POWER solar (~5–7 days behind) | In Sprint 2 scope; lag **MUST** be stated |
| `current_condition` | Conditions or generation right now | None | **Unsupported** |
| `forecast` | Future conditions | None | **Unsupported** |

| ID | Requirement |
|---|---|
| R-T1 | Every value **MUST** carry exactly one temporal category from the table above. |
| R-T2 | Climatological values **MUST** state their averaging period. GSA's period is region-dependent (from 1994–2025 to 2019–2025), provider release 2026. Where the exact window for a pixel is unknown, the regional window statement **MUST** be given verbatim (L4). |
| R-T3 | Dated values **MUST** carry `period_start`/`period_end` (or a timestamp), the temporal resolution (hourly, daily, monthly), and the time reference (UTC or local solar time; NASA POWER daily is local solar time). |
| R-T4 | A `monthly_climatology` value **MUST NOT** be presented as the value of a specific month in a specific year. A `long_term_climatology` value **MUST NOT** be presented as "this year", "last year" or a trend (L4; 01A-69 §5.2–5.3). |
| R-T5 | Requests for `current_condition` or `forecast`, or for dated values from a climatology-only source, **MUST** return status `unsupported` with a reason (§4.5). They **MUST NOT** fall back to a climatology value. |
| R-T6 | Values for the same source **SHOULD** be comparable only within the same temporal interpretation. Comparing climatology with dated values (e.g. Q21, Q27) **MUST** label each side's temporal interpretation. |
| R-T7 | Recent provisional values **MUST** state that they are provisional and when they were retrieved, because they may later be replaced. |

### 4.4 Provenance and version

| ID | Requirement |
|---|---|
| R-P1 | Every response **MUST** identify the source dataset, provider and product/model version (e.g. Global Solar Atlas 2.0, Solargis, model v2.2.68; NASA POWER, API version, underlying source such as `SYN1DEG`). |
| R-P2 | The four dates **MUST** be kept distinct and never merged into one "date" field (L4): source file date, metadata timestamp, model/release date and observation/averaging period. |
| R-P3 | Every response **MUST** carry the processed `dataset_version` it was served from, so a value can be traced to the source release and manifest (01A-93; 01A-75 Scenario 4). |
| R-P4 | Values retrieved from an API (e.g. NASA POWER) **MUST** record the retrieval date/time and request parameters, or a cache key that resolves to them. |
| R-P5 | The licence and attribution text **MUST** be available with every response, or through a `describe_source` call that the response points to. GSA: CC BY 4.0 plus mandatory attribution sentence. NASA POWER: CC BY 4.0 (L8; 01A-92). |
| R-P6 | Processing lineage (script and commit, or pipeline version) **SHOULD** be recorded for processed artefacts. |

### 4.5 Availability and status

Every response **MUST** carry a `status`. A number is returned **only** when status is `available`. The vocabulary below reconciles the three drafts in use: the 01A-70 `nodata_reason` states, the 01A-83 proposed test statuses, and 01A-68's statistics statuses.

| `status` | `reason` (examples) | `value` | Meaning | Catalogue examples |
|---|---|---|---|---|
| `available` | — | number (may be `0`) | Valid source value or valid statistic | Q01–Q08 |
| `unavailable` | `outside_bounds`, `masked_in_bounds`, `nonfinite`, `source_fill_value`, `no_valid_values` (aggregate with zero valid inputs) | `null` | The source has no valid value there; this is not zero | Q28 (Reykjavik: `masked_in_bounds`) |
| `unsupported` | `temporal_not_available`, `forecast_not_available`, `variable_not_in_source`, `site_level_not_supported` | `null` | The source cannot answer this kind of request | Q29, Q30; "GSA last week" |
| `insufficient_data` | `too_few_periods`, `incomplete_inputs`, `below_agreed_threshold` | `null` (counts still returned) | Data exist, but not enough to compute the requested statistic honestly | A multi-year mean from one year; an annual total from incomplete months |
| `error` | `invalid_coordinates`, `invalid_parameter`, `data_access_failure`, `timeout`, `version_not_found` | `null` | The request was malformed, or the system failed | Lat = 100; missing processed file |

| ID | Requirement |
|---|---|
| R-A1 | `unavailable`, `unsupported`, `insufficient_data` and `error` **MUST** return `value: null`. They **MUST NOT** return 0, NaN, an empty string, a mean, a median, a neighbouring value or a value from another source (L1; 01A-68 criterion 8). |
| R-A2 | A valid zero **MUST** be returned as `status: available, value: 0` and **MUST** be distinguishable from missing data (01A-68: zeros are a subset of finite values). |
| R-A3 | Rows with unavailable values **MUST NOT** be dropped from tables. They stay present with a null value and a status/reason (L1; 01A-68 legacy-extract finding). |
| R-A4 | Every non-available status **MUST** include a machine-readable `reason` and **SHOULD** include a one-sentence plain-language explanation for LLM consumers (e.g. "The Global Solar Atlas does not provide PV potential for this location."). |
| R-A5 | Invalid-input errors (the caller's fault) **MUST** be distinguishable from system/data-access errors (the system's fault), so tests and users know whether to fix the request or report a fault. |
| R-A6 | A supplementary source (e.g. NASA POWER) **MUST NOT** silently fill a missing GSA value. If shown, it is a separate record with its own source, unit, temporal interpretation and status (01A-68 Part Two; 01A-69 §5.6). |

### 4.6 Statistics and aggregation

Applies to any area statistic (Q07–Q12, Q15, Q17, Q24), any multi-period statistic (Q19–Q21), and comparisons (Q04–Q06).

| ID | Requirement |
|---|---|
| R-G1 | Every statistic **MUST** be returned together with: the statistic name; the aggregation method, including weighting; the area/period definition; and the counts `expected`, `valid`, `missing` (and `nonfinite` where applicable). |
| R-G2 | Every statistic **MUST** carry `coverage` (= valid / expected) and a completeness status: `complete`, `partial` or `unavailable` (01A-68 criterion 9). |
| R-G3 | Statistics **MUST** be computed over valid values only. Missing and nonfinite values **MUST NOT** be treated as zero or imputed. |
| R-G4 | Zero valid inputs **MUST** give `status: unavailable` (`no_valid_values`), with the counts. |
| R-G5 | When the evidence is insufficient for the requested result, the response **MUST** be `insufficient_data` with a reason and counts, not a number. Examples: a multi-year mean from a single year; an annual total from fewer than 12 monthly values. Minimum-count or coverage thresholds **MUST** be agreed by the team and recorded in the schema ADR. Until then, **no threshold is assumed**: partial results carry `partial` and their counts, and the consumer is told they are partial (01A-70 review note, 25 Sep). |
| R-G6 | Sums of incomplete inputs **MUST** be labelled partial, never presented as full-period totals. A sum of monthly daily averages is not an annual energy total (01A-68 criterion 9). |
| R-G7 | Monthly-to-annual reconciliation for GSA **MUST** use all 12 months with the documented 365.25-day climatological weights (01A-68). |
| R-G8 | Multi-period statistics (means, trends, anomalies) **MUST** report `n_periods`, `period_start`, `period_end` and the number of incomplete periods excluded. A trend **MUST** state its method. It **MUST** be labelled descriptive unless a significance test is applied. |
| R-G9 | Area statistics **MUST** state whether they are unweighted cell means or area-weighted. 1 km cells shrink east–west with latitude, so unweighted means are not area-weighted estimates (01A-68; L3). |
| R-G10 | Comparisons **MUST** state direction (A − B) and units. Where the difference is below the dataset's uncertainty (GSA: 5% rule, L5), they **MUST** say the values are not distinguishable. Rankings **SHOULD** apply the same rule. |
| R-G11 | Values from different sources, or different temporal interpretations, **MUST NOT** be aggregated together. For example, POWER, ERA5 or different satellite domains **MUST NOT** be spliced into one apparent continuous series (01A-92 §3). |

### 4.7 Cross-source outputs

| ID | Requirement |
|---|---|
| R-X1 | Cross-dataset outputs (Q26, Q27) **MUST** present each source side by side, each with its own unit, resolution, temporal interpretation, provenance and status. |
| R-X2 | Numerical differences or percentage errors between physically different variables (PVOUT vs irradiation) **MUST NOT** be computed. Pattern comparisons (e.g. seasonal shape, rank order) **MAY** be reported with the method stated (01A-71). |
| R-X3 | Agreement between two sources **MUST NOT** be described as independent validation when they share inputs (e.g. PVGIS-ERA5 vs ERA5; 01A-92). |

### 4.8 NASA POWER-specific requirements (Sprint 2 scope)

NASA POWER is the supplementary historical source for Sprint 2 (01A-92; team decision 25 Sep 2026). In addition to §4.1–§4.7:

| ID | Requirement |
|---|---|
| R-W1 | Records **MUST** identify the parameter (initially `ALLSKY_SFC_SW_DWN`, all-sky surface shortwave downward irradiance), community (`RE`), temporal endpoint (hourly, daily or monthly), API version and the underlying source returned (e.g. `SYN1DEG`) (01A-68 Part Two; 01A-71). |
| R-W2 | The unit **MUST** be taken from the API response for the requested endpoint (e.g. `kWh/m²/day` for daily). POWER values **MUST NOT** be converted to or labelled as PV output (R-U3). |
| R-W3 | Spatial resolution **MUST** be stated as the 1° × 1° solar grid, not the finer meteorological grid (01A-92 §2.3). A POWER point value **MUST NOT** be presented as representative of a whole state or region without a documented sampling/aggregation method (01A-69 §5.5). |
| R-W4 | The fill value (−999) **MUST** be decoded to `null` with `status: unavailable, reason: source_fill_value`, and counted as missing in statistics (01A-71). |
| R-W5 | The time reference **MUST** be recorded (the daily endpoint uses local solar time; hourly may be UTC or local solar time depending on the request). |
| R-W6 | Solar history **MUST** respect the parameter's own start: daily/monthly from 1984, hourly from 2001. Earlier meteorological availability is not solar history (01A-92). |
| R-W7 | Recent values **MUST** carry `temporal_interpretation: recent_provisional` with the retrieval date. Data within the provider's revision window **SHOULD** be re-fetched before being cached as final (R-T7). |
| R-W8 | POWER data **MUST** be fetched by a separate ingestion worker into versioned local storage. The MCP tool **MUST NOT** call the POWER API at query time, and **MUST** return the stored `dataset_version` (01A-92 §3; 01A-93 pattern). |
| R-W9 | Long-term POWER means (e.g. 2000–2025 monthly means in 01A-71) **MUST** state the years used and the number of complete years. They **MUST NOT** be labelled with the same temporal interpretation as GSA climatology unless the period and method are stated (R-T2, R-G8). |

## 5. Consumer-specific requirements

### 5.1 LLM consumer (MCP tool results)

| ID | Requirement |
|---|---|
| R-L1 | Tool results **MUST** be structured (not free text) with a `data` part and a `metadata` part. Metadata contains status, reason, unit, temporal interpretation and period, spatial context, provenance and counts. |
| R-L2 | Results **SHOULD** be small: one record, or a short list (e.g. 12 monthly values or a comparison pair). Large areas **SHOULD** return a summary plus counts, not every cell. |
| R-L3 | Results **MUST** include a short `limitations` list relevant to the answer (e.g. "long-term average; not a specific year"; "reference 1 kWp system, not your roof"). |
| R-L4 | Field names and status values **MUST** be stable and self-explanatory, so the model does not need to guess their meaning. |
| R-L5 | A `describe_source` capability **SHOULD** return coverage, period, resolution, uncertainty, definitions, licence and attribution, and the **declined question types**: current, forecast, dated values from GSA, site-level and non-solar variables (L2, L4–L6; 01A-82). |
| R-L6 | Non-available results **MUST** still be valid tool results with status and reason. A protocol-level error is reserved for tool or transport failures (01A-94). |

### 5.2 Analytics consumer

| ID | Requirement |
|---|---|
| R-N1 | Data **MUST** be provided in a tidy long layout: one row per location/area × layer × temporal period × source × dataset version. |
| R-N2 | Columns **MUST** have stable names and explicit types. Nulls **MUST** be typed nulls, never sentinel numbers such as −999, 0 or −9999 (NASA POWER's −999 is decoded to null with reason `source_fill_value`). |
| R-N3 | Every row **MUST** carry, or be joinable to, its unit, status/reason, temporal interpretation and dataset version. A sidecar metadata file **MUST** accompany each artefact. |
| R-N4 | Stable keys (location id, query and cell coordinates, layer, period, source, version) **MUST** allow joins without re-deriving coordinates. |
| R-N5 | Artefacts **MUST** be versioned and checksummed. Mixing versions in one table **MUST** be detectable through the version column (01A-79; 01A-93). |

### 5.3 Map consumer

| ID | Requirement |
|---|---|
| R-M1 | Geometry **MUST** match the data basis: points for reference-point values; the cell polygon or cell-centre plus cell size for grid values; the polygon for area statistics. |
| R-M2 | CRS (EPSG:4326) **MUST** be declared in the file. Raster outputs **MUST** declare their NoData value explicitly. |
| R-M3 | Unavailable cells or features **MUST** be representable separately from low values (null value plus status property), so a renderer can style them as "no data" rather than the lowest class. |
| R-M4 | Each layer **MUST** carry the legend information: variable name, unit, temporal interpretation/period and source attribution. |
| R-M5 | Map-ready outputs **MUST NOT** interpolate or smooth across NoData or beyond coverage. |

## 6. Serialisation requirements by consumer (input to 01A-76)

This section states **what serialisation each consumer needs**. It does not implement the formats. 01A-76 (*Define the generic schema and output serialisations*) makes the formal decision: exact JSON structure, Parquet columns and types, GeoJSON properties, and one committed sample file per format.

| ID | Requirement |
|---|---|
| R-F1 | **LLM/MCP consumers** **MUST** receive a structured, JSON-compatible representation that preserves value, unit, spatial context, temporal interpretation, availability/status, source, version and provenance. |
| R-F2 | **Analytics consumers** **MUST** receive a tabular serialisation suitable for filtering, aggregation and statistical analysis that keeps values together with their metadata. Parquet **SHOULD** be used for larger processed datasets; CSV **MAY** be used where simple inspection or interoperability is needed. |
| R-F3 | **Map consumers** **MUST** receive a geospatial serialisation, such as GeoJSON, that keeps coordinates or geometry together with value, unit, temporal interpretation, availability/status and provenance. Raster extracts **MAY** use GeoTIFF (preferably Cloud-Optimized). |
| R-F4 | Whatever format is chosen, the **meaning MUST survive serialisation**: unit, status/reason, temporal interpretation, spatial context, source/version and completeness counts **MUST NOT** be lost or changed when the same record is written as JSON, Parquet/CSV or GeoJSON. Source formats (e.g. NASA POWER JSON/CSV/NetCDF) do not change this requirement (01A-92 §3). |

Summary of the formats and how each represents missing data:

| Consumer | Required serialisation | Null / NoData representation | Metadata carriage |
|---|---|---|---|
| LLM | **JSON** (MCP tool result content) | JSON `null` + `status` + `reason` | Inline `metadata` object per response |
| Analytics | **Parquet** (primary, typed); **CSV** for small extracts | Parquet null. CSV: empty cell **plus** an explicit `status` column (01A-68 Part Two) | Sidecar JSON (units, dictionary version, provenance, checksums); version column per row |
| Map (vector) | **GeoJSON** (points, cell polygons, area polygons) | Property `value: null` + `status` | Properties per feature + collection-level metadata |
| Map (raster) | **GeoTIFF**, preferably Cloud-Optimized | Declared NoData value in the file (NaN for float32, as in the source) | Tags/sidecar for unit, period, source and version, because band unit tags are empty in the source (L12) |

The same record content (§4) **MUST** be recoverable from each serialisation. A value **MUST NOT** change meaning between formats. 01A-76 chooses the concrete field names and commits one sample file per serialisation.

## 7. Illustrative responses (not an approved schema)

The field names below are **illustrative only**, to show the required content. Values marked "evidence" come from repository files; everything else is an example. The schema ADR (01A-76) fixes the final names.

**Valid point value (Q01/Q02).** Evidence: `data/processed/pilot_pvout_values.csv`, Fairfax 4.010 kWh/kWp/day.

```json
{
  "status": "available",
  "data": {"value": 4.01, "unit": "kWh/kWp/day", "layer": "PVOUT"},
  "metadata": {
    "temporal_interpretation": "long_term_climatology",
    "period": "long-term average; regional window 1994-2025 to 2019-2025; provider release 2026",
    "query": {"lat": 38.8304, "lon": -77.3078},
    "matched_cell": {"lat": 38.8292, "lon": -77.3042},
    "data_basis": "cell value at reference point",
    "resolution": "30 arc-seconds (~1 km)",
    "crs": "EPSG:4326",
    "uncertainty_class": "typical",
    "source": "Global Solar Atlas 2.0 (Solargis), model v2.2.68",
    "dataset_version": "<processed version id>",
    "limitations": ["Long-term average, not a specific year", "Reference 1 kWp system, not a specific installation"]
  }
}
```

**Source NoData (Q28).** Evidence: 01A-68, Reykjavik masked in bounds.

```json
{"status": "unavailable", "reason": "masked_in_bounds", "data": {"value": null, "unit": "kWh/kWp/day", "layer": "PVOUT"},
 "metadata": {"explanation": "The Global Solar Atlas does not provide PV potential for this location.", "source": "Global Solar Atlas 2.0, model v2.2.68"}}
```

**Unsupported temporal request ("What was PVOUT last week?").**

```json
{"status": "unsupported", "reason": "temporal_not_available", "data": {"value": null},
 "metadata": {"explanation": "GSA provides long-term averages only; it has no dated daily or weekly values.", "requested_temporal_interpretation": "historical_dated"}}
```

**Area statistic with incomplete coverage (Q09).** The counts are illustrative; real counts come from the 01A-77/78 pipeline.

```json
{"status": "available", "data": {"statistic": "mean", "value": 3.93, "unit": "kWh/kWp/day"},
 "metadata": {"method": "unweighted mean of valid cells", "area": "<area definition>",
  "counts": {"expected": 355212, "valid": 345750, "missing": 9462}, "coverage": 0.9734,
  "completeness": "partial", "temporal_interpretation": "long_term_climatology"}}
```

**Insufficient data (a multi-year mean requested from a single year).**

```json
{"status": "insufficient_data", "reason": "too_few_periods", "data": {"value": null},
 "metadata": {"n_periods": 1, "explanation": "A multi-year average needs more than one year of data."}}
```

**Invalid request (latitude 100).**

```json
{"status": "error", "reason": "invalid_coordinates", "data": {"value": null},
 "metadata": {"explanation": "Latitude must be between -90 and 90."}}
```

## 8. Traceability to the catalogue

| Catalogue questions (01A-73) | 01A-69 class | Requirements exercised |
|---|---|---|
| Q01–Q03 point and monthly lookups | Supported | R-U1–U4, R-S1–S4, R-T1–T2, R-T4, R-P1–P5, R-L1–L3 |
| Q04–Q06 comparisons | Supported | R-G10, R-S8, R-T6 |
| Q07–Q09 regional statistics, incl. NoData | Supported (Q09 with completeness reported) | R-G1–G5, R-G9, R-A1–A3 |
| Q10–Q13, Q15 spatial and map | Supported | R-S2–S5, R-M1–M5, R-G9 |
| Q14, Q16–Q17 monthly and seasonal | Supported | R-T4, R-G7, R-M4 |
| Q18–Q23 historical, hourly, weekly (NASA POWER) | Supported (by POWER) | R-T1, R-T3, R-T7, R-P4, R-G8, R-G11, R-N2, R-W1–W9 |
| Q24 investment screening | Supported (screening only) | R-L3 (not an investment recommendation), R-G10 |
| Q25 agriculture planning | Partially Supported | R-A4 (states which data are missing), R-X1 |
| Q26–Q27 cross-dataset | Supported | R-X1–X3, R-U3, R-T6, R-W2, R-W9 |
| Q28 Reykjavik NoData | Unsupported | R-A1–A4, R-A6 |
| Q29 next week (forecast) | Unsupported | R-T5, R-A4 |
| Q30 real-time output | Unsupported | R-T5, R-U4 |

## 9. Explicitly out of scope

- The ClimateGPT front end, or any chat or LLM prompt design (no access to the front end; testing uses the team's own MCP client, 01A-94).
- A web map, dashboard, GIS application or chart renderer. Only map-ready and chart-ready data are produced.
- Natural-language parsing, intent detection and geocoding user interfaces.
- Real-time or current conditions, actual PV generation (meter/inverter telemetry) and forecasts.
- PV electricity modelling from radiation (e.g. pvlib on POWER/ERA5). Radiation is not panel output (01A-92 §3).
- Investment returns, agricultural or crop models, and any variable outside the source datasets.
- Blending or gap-filling one source with another.
- Production deployment decisions: remote transport, authentication, hosting (01A-94).

## 10. Open decisions for the team

| # | Decision needed | Why it matters | Proposed owner |
|---|---|---|---|
| D1 | One agreed status/reason vocabulary. This document proposes §4.5, which extends 01A-83's `available/unavailable/unsupported/error` with `insufficient_data` and maps 01A-70's `nodata_reason` values to `reason`. | 01A-70, 01A-83 and 01A-76 currently use different names | 01A-76 (Pooja) with jkope, Bhuvan |
| D2 | Minimum counts/coverage for `insufficient_data` (areas and multi-period statistics) | R-G5 forbids inventing a threshold | Team; recorded in 01A-76 ADR |
| D3 | Day-to-year factor: 365.25 (data dictionary, 01A-68) vs 365 (`validate_pilot_pvout.py`) | Consistent yearly conversions (R-U2) | 01A-77 |
| D4 | ~~Whether NASA POWER records enter the Sprint 2 schema~~ **Decided 25 Sep 2026: NASA POWER is in Sprint 2 scope.** The 01A-76 schema must carry dated records (§4.3, §4.8) alongside GSA climatology. | Affects 01A-76 temporal fields | Decided |
| D5 | Area weighting (unweighted cell mean vs area-weighted) for published area statistics | R-G9 | 01A-77 |
| D6 | The 01A-83 fixture uses `resolution_m: 250` (synthetic). Real GSA PVOUT is 30 arc-sec (~1 km). | Avoid a test asserting the wrong resolution once real data are used | 01A-83 |

## 11. Exit-criteria check

| 01A-74 exit criterion | Where addressed | Status |
|---|---|---|
| Requirements listed for LLM, analytics and map consumers | §3, §5 | Drafted |
| Spatial context, resolution, temporal meaning, unit and provenance requirements stated | §4.1–§4.4, §4.8 | Drafted |
| Serialisation requirement per consumer stated (feeds the section 2 output decision, i.e. the serialisation decision in 01A-76) | §6 (R-F1–F4) | Drafted |
| Out-of-scope consumer implementations named explicitly | §9 | Drafted |
| Document committed via PR and referenced by 01A-76 | — | **Pending** (PR; 01A-76 ADR to cite this document) |
| Requirements distinguish valid values, unavailable source data, unsupported requests and processing/system errors | §4.5 (R-A1–A6) | Drafted |
| Statistical and aggregated results communicate valid count, missingness/coverage, aggregation method, spatial/temporal context | §4.6 (R-G1–G11) | Drafted |
| Requirements distinguish long-term climatology, historical observations, seasonal/monthly, higher-frequency and current conditions | §4.3 (R-T1–T7) | Drafted |

"Drafted" means the content is written. It still needs independent review through the PR.
