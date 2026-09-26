# 01A-69 — GSA Fitness for Intended and Non-Obvious Questions

## 1. Purpose and Scope

This assessment evaluates the fitness of the Global Solar Atlas (GSA) and, where explicitly required by the test-question catalogue, supplementary NASA POWER data for the representative questions defined in Task 01A-73.

Each catalogue question is classified as **Supported**, **Partially Supported**, or **Unsupported** based on the actual variables, spatial coverage, temporal meaning, geographic coverage, and known missing-data behavior of the available data.

The assessment distinguishes between:

- questions that GSA can answer directly or through normal processing;
- questions that require historical or higher-temporal-resolution data from NASA POWER;
- broader decision-oriented questions for which solar or climate information is only one part of the required evidence; and
- questions requiring forecast or real-time generation capabilities that are not provided by the current data direction.

A classification of Supported does not mean that no processing is required. Spatial aggregation, comparison, thresholding, seasonal calculations, and visualization are considered normal processing when the underlying required data are available.

## 2. Classification Method

### Supported

The required variables and temporal/spatial information are available from GSA or from the supplementary source explicitly required by the catalogue. Normal calculations, aggregation, filtering, or visualization may still be required.

### Partially Supported

Some required evidence is available, but an important variable, domain dataset, model, geographic capability, or other information needed to answer the full question is missing.

### Unsupported

The required observation, temporal capability, geographic coverage, forecast, or real-time data are not available from the evaluated data.

The classification evaluates the question as written. A system's ability to return an honest "data unavailable" response does not make the requested underlying data supported.

## 3. Evidence Base

This assessment uses the following project evidence:

- Global Solar Atlas v2.2.68, May 2026 release, period ending 2025.
- Annual and monthly PVOUT and the other selected GSA layers processed by Team Aurora.
- GSA provenance and source-inspection artifacts in `docs/provenance/`.
- Processed GSA artifacts and pilot-location validation produced during Sprint 2.
- Task 01A-68 consolidated data-quality evidence.
- Task 01A-73 test-question catalogue.
- Team Aurora's updated user-value/use-case analysis.
- NASA POWER documentation and the team's initial NASA POWER access test for questions explicitly requiring historical or higher-temporal-resolution solar and meteorological data.

GSA monthly PVOUT values are long-term climatological monthly averages. They are not observations for individual historical months or years. Historical, weekly, hourly, current, and future questions must therefore not be inferred from GSA climatology.

NASA POWER provides historical solar-radiation and meteorological time series at multiple temporal levels. NASA POWER radiation values must not be treated as numerically equivalent to GSA PVOUT. PVOUT represents photovoltaic power potential, while POWER solar-radiation parameters describe solar-resource conditions.

## 4. Question-by-Question Fitness Assessment

| ID | Catalogue Question | Classification | Evidence-Based Reason | Additional Data or Capability Required |
|---|---|---|---|---|
| Q01 | What is the typical solar PV potential at my location in Fairfax, Virginia? | Supported | GSA annual PVOUT directly represents long-term-average photovoltaic power potential and supports point/location lookup. | None. |
| Q02 | What is the typical PVOUT at George Mason University's Fairfax location? | Supported | The GMU Fairfax location can be mapped to a GSA grid cell and returned with PVOUT, unit, coordinates, and cell context. | None. |
| Q03 | What are the typical monthly PVOUT values for Fairfax? | Supported | GSA provides 12 monthly PVOUT layers representing typical monthly climatological conditions. | None. The response must identify the values as climatological rather than historical monthly observations. |
| Q04 | How does typical solar potential in Fairfax compare with Richmond? | Supported | Comparable GSA PVOUT values can be retrieved for both locations and their difference calculated. | None. |
| Q05 | How does solar potential in Phoenix compare with Seattle? | Supported | Annual and monthly GSA PVOUT can support consistent comparison of the two locations. | None. |
| Q06 | How does typical solar potential in Madrid compare with Nairobi? | Supported | GSA provides globally comparable long-term PVOUT values at covered locations using the same metric and unit. | None, subject to valid GSA coverage at both requested locations. |
| Q07 | What is the average solar PV potential across a selected region of Virginia? | Supported | GSA contains the PVOUT cells required for regional aggregation. A regional mean can be calculated from valid cells within the selected geographic boundary. | A region boundary is required as an analysis input, but no additional solar dataset is required. |
| Q08 | What are the minimum, maximum, mean and median PVOUT values within this region? | Supported | These statistics can be calculated from valid GSA PVOUT observations within a defined region. | Region boundary and documented aggregation/validity handling are required. |
| Q09 | What is the average PVOUT for this region when some raster cells contain NoData? | Supported | Team quality analysis explicitly distinguishes valid values from NoData. Regional statistics can exclude missing/nonfinite cells while reporting valid, missing, and coverage counts. NoData must never be treated as zero. | None beyond the selected region; completeness should be reported with the statistic. |
| Q10 | Which parts of Virginia have relatively high solar PV potential? | Supported | GSA's spatial PVOUT grid supports comparison and ranking of locations/cells across Virginia. | A documented definition of "relatively high" or ranking/threshold rule is required as an analysis choice. |
| Q11 | Which locations within this region exceed a specified PVOUT threshold? | Supported | GSA PVOUT cells can be filtered against a user-specified threshold within a selected region. | Region boundary and user threshold. |
| Q12 | How does solar potential vary geographically across Virginia? | Supported | GSA provides spatially distributed PVOUT values suitable for evaluating geographic variation across the state. | Virginia boundary/geometry for state-level analysis. |
| Q13 | Show the geographic distribution of solar PV potential across Virginia on a map. | Supported | GSA provides PVOUT values with geographic coordinates that can be converted to map-ready output. | Mapping/serialization capability; no additional solar dataset is required. |
| Q14 | Show how typical solar PV potential in Fairfax varies from January through December. | Supported | The 12 GSA monthly PVOUT climatology layers directly support a January-to-December typical profile. | None. The visualization must identify the values as monthly climatology. |
| Q15 | Show areas with high solar potential and relatively low seasonal variation on a map. | Supported | Annual and monthly GSA PVOUT allow calculation of both long-term solar potential and seasonal variation, followed by spatial screening and mapping. | Explicit definitions for "high" potential and "low" seasonal variation. |
| Q16 | Which months typically have the highest and lowest solar PV potential in Fairfax? | Supported | The 12 monthly GSA PVOUT climatology values can be compared to identify typical maximum and minimum months. | None. |
| Q17 | How does typical solar potential change between winter and summer in Virginia? | Supported | GSA monthly PVOUT climatology supports seasonal aggregation and comparison across Virginia. | Seasonal definitions and regional aggregation method should be documented. |
| Q18 | How do solar radiation, temperature and precipitation vary by season in this agricultural region? | Supported | NASA POWER provides solar-radiation and meteorological parameters, including temperature and precipitation, with historical/monthly temporal capabilities suitable for seasonal analysis. | Exact POWER parameters, region sampling/aggregation method, units, and temporal period must be documented. |
| Q19 | How has solar radiation in Fairfax changed over the past 20 years? | Supported | NASA POWER provides long-term historical solar-radiation time series that can be used to compare conditions across a 20-year period. GSA alone cannot answer this question because its PVOUT is climatological. | NASA POWER historical solar-radiation parameter, selected 20-year period, and a documented trend/comparison method. |
| Q20 | Have solar-radiation conditions in Virginia changed over the available historical period? | Supported | NASA POWER historical solar data can support multi-year change analysis. Regional analysis requires sampling or aggregation across Virginia rather than treating a single point as statewide evidence. | NASA POWER data plus documented regional sampling/aggregation and trend methodology. |
| Q21 | How do recent solar-radiation conditions in Fairfax compare with its longer-term historical pattern? | Supported | NASA POWER provides historical solar-radiation data and more recent observations/estimates that can be compared using a consistent parameter and temporal aggregation. | Define "recent," select a common POWER parameter, and document the comparison baseline and data latency. |
| Q22 | How did solar radiation vary hour by hour during a selected historical day in Fairfax? | Supported | NASA POWER provides historical hourly solar-radiation data suitable for an hour-by-hour profile for a selected historical date. | NASA POWER hourly parameter and requested historical date. |
| Q23 | How did solar radiation, temperature and precipitation vary during a selected historical week in Virginia? | Supported | NASA POWER daily/hourly solar and meteorological parameters can support analysis of a selected historical week. | Define locations or regional sampling because a single POWER point should not be interpreted as all of Virginia. |
| Q24 | Which regions could be candidates for further solar-investment screening based on high PV potential and relatively low seasonal variation? | Supported | GSA annual and monthly PVOUT can screen locations based specifically on high long-term PV potential and relatively low seasonal variation. The result identifies candidates for further screening, not an investment recommendation. | Broader investment decisions require additional grid, land, permitting, cost, finance, demand, and related project data. |
| Q25 | How do historical solar, temperature and precipitation patterns affect seasonal planning for this agricultural region? | Partially Supported | NASA POWER can provide the historical solar, temperature, and precipitation evidence, while GSA can provide long-term solar-potential context. However, determining how those conditions affect actual agricultural planning may depend on crop, soil, water, growing-season, and management information not contained in GSA or POWER alone. | Crop-specific, soil, water/irrigation, growing-season, and/or agricultural-model information as required by the intended planning decision. |
| Q26 | Do locations with high long-term GSA PV potential also show consistently strong historical solar-radiation conditions in NASA POWER? | Supported | GSA can identify locations with high long-term PV potential and NASA POWER can provide historical solar-radiation series for the same locations. The two sources can be compared at the pattern/condition level. | Cross-dataset location alignment, temporal definition, metric definition, and provenance must be documented. |
| Q27 | How does GSA's typical monthly solar-potential pattern relate to NASA POWER's historical monthly solar-radiation pattern at the same location? | Supported | GSA monthly PVOUT climatology and NASA POWER historical monthly solar radiation can be compared for seasonal-pattern relationships at the same location. | The sources, units, temporal meanings, and metrics must remain separate; numerical PVOUT and solar-radiation values must not be treated as equivalent. |
| Q28 | What is the PVOUT for Reykjavik when GSA has no valid PVOUT value at that location? | Unsupported | Team quality evidence shows Reykjavik is within raster bounds but masked for the solar layers. GSA therefore cannot provide a valid PVOUT value. Returning zero or fabricating/substituting a value would be misleading. | Return explicit NoData/unavailable status. A supplementary source may provide related solar information, but it must be identified separately and must not be presented as the missing GSA PVOUT value. |
| Q29 | What will the solar conditions in Fairfax be next week? | Unsupported | GSA provides long-term climatology rather than forecasts. The current NASA POWER direction provides historical and near-real-time solar/meteorological data, not the required future-week forecast capability. | A genuine weather/solar forecast source and corresponding forecast-processing capability. |
| Q30 | What is the actual solar output in Fairfax right now? | Unsupported | GSA does not contain real-time generation. NASA POWER environmental data are not instantaneous observations of electricity generated by a specific PV installation. | Real-time PV plant/inverter/meter telemetry. If output is modeled rather than observed, PV-system specifications and a suitable generation model are also required. |
| Q31 | Which of these locations has better solar conditions for supporting a solar-powered EV charging station? | Supported | GSA annual and monthly solar-potential data can compare candidate locations using long-term solar potential and seasonal variation. This supports the solar-resource comparison asked in the question, but it does not determine overall EV-charging-station feasibility. | None for the solar comparison. A broader siting decision would additionally require charging demand, grid access, land, infrastructure, and cost data. |
| Q32 | How do solar resources and seasonal variation compare around these candidate data center locations? | Supported | GSA annual and monthly solar-potential data can compare solar resources and seasonal variation across the candidate locations. This answers the solar-resource question as written, but it does not determine overall data-center suitability. | None for the solar comparison. A broader data-center decision would additionally require grid reliability, power availability, cooling, connectivity, land, and cost data. |
| Q33 | Which candidate warehouse location has the strongest and most consistent solar resource throughout the year? | Supported | GSA annual PVOUT can represent relative solar-resource strength, while monthly PVOUT climatology can be used to compare seasonal consistency across candidate warehouse locations. The result identifies the strongest and most consistent solar resource, not the best overall warehouse site. | Documented definitions of "strongest" and "most consistent" are required. A broader warehouse-location decision would additionally require business, land, logistics, grid, and cost data. |
| Q34 | If I install solar here, how much do the solar conditions change throughout the year? | Supported | GSA monthly solar-potential climatology supports a month-by-month or seasonal summary of typical variation throughout the year at a valid location. | None. The response must explain that the values represent long-term monthly climatology, not observations or forecasts for a specific future year. |

## 5. Cross-Cutting Findings

### 5.1 Direct GSA Questions

GSA is well suited to point lookups, location comparisons, regional aggregation, threshold filtering, spatial screening, and map-oriented questions based on long-term PVOUT.

The availability of annual and monthly PVOUT allows the same data foundation to support both overall solar-potential questions and typical seasonal-pattern questions.

### 5.2 Seasonal and Monthly Questions

GSA monthly PVOUT supports questions about typical January-to-December patterns, seasonal variation, winter-versus-summer differences, and identification of typical high/low months.

The critical limitation is temporal interpretation. These monthly values are climatological averages rather than observations for specific historical months or years. They must not be used to claim that a particular month in a particular year had the reported PVOUT.

### 5.3 Historical and Change-Over-Time Questions

GSA alone is not fit for historical trend or year-to-year change questions because its temporal representation is long-term climatology.

NASA POWER provides the appropriate direction for historical solar-radiation and meteorological questions such as Q19-Q23. Historical POWER solar radiation is a different metric from GSA PVOUT, so the source and metric must be explicit in downstream responses.

### 5.4 Weekly, Current, and Future Questions

A selected historical week can be analyzed from appropriate historical POWER data.

This does not imply support for a future-week forecast. Historical or near-real-time data are not equivalent to forecast data.

Similarly, neither GSA nor NASA POWER provides the actual instantaneous electricity generation of a particular solar installation. Real-time generation requires operational telemetry or a clearly identified modeled-generation workflow.

### 5.5 Geographic Scale and Aggregation

GSA supports point, multi-point, regional, state-level, and map-oriented solar-resource analysis when valid coverage exists.

Regional results require a clearly defined geographic boundary and aggregation method. Missing cells must be excluded rather than converted to zero, and coverage/completeness should accompany statistics when missingness is present.

NASA POWER regional questions require explicit spatial sampling or aggregation because a single point should not be interpreted as representative of an entire state or region.

### 5.6 Coverage and Missing Data

Coverage must be evaluated using actual data validity rather than raster bounds alone.

Task 01A-68 identified Reykjavik as an important example: the location is within raster bounds but the solar layers are masked there. A correct downstream response should return an explicit unavailable/NoData state rather than zero.

Supplementary data must not silently overwrite missing GSA values. If NASA POWER or another source is used to provide related information at a GSA-missing location, its source, metric, unit, temporal meaning, and method must remain explicit.

### 5.7 Investment and Location Screening

GSA can support solar-resource screening for candidate locations, including combinations such as high long-term PVOUT and relatively low seasonal variation.

The same annual and monthly GSA evidence can compare the solar-resource component of candidate EV-charging-station, data-center, and warehouse locations. For warehouse screening, annual PVOUT can represent relative resource strength and monthly climatology can support a documented seasonal-consistency measure.

These comparisons answer the solar-resource questions in Q24 and Q31-Q33. They are not equivalent to making a complete investment or site-selection decision. Broader decisions may require grid access and reliability, power and charging demand, cooling, connectivity, logistics, land availability and cost, permitting, finance, infrastructure, environmental constraints, and other project-specific evidence.

### 5.8 Agriculture and Seasonality

NASA POWER is a stronger fit than GSA alone for agriculture-oriented seasonal climate questions because it provides historical solar and meteorological parameters.

However, climate evidence is only one component of many agricultural decisions. Crop-specific planning may additionally require crop characteristics, soil, water availability, irrigation, growing-season constraints, and agricultural models.

### 5.9 Cross-Dataset Interpretation

GSA and NASA POWER are complementary rather than interchangeable.

GSA provides high-spatial-resolution long-term solar/PV-potential context. NASA POWER provides historical and higher-temporal-resolution solar-radiation and meteorological evidence.

Cross-dataset questions should preserve:

- source identity;
- variable definition;
- unit;
- spatial resolution;
- temporal meaning and period;
- aggregation or transformation method; and
- missing-data status.

A relationship between GSA PVOUT and POWER solar radiation can be analyzed, but the numerical values must not be treated as the same physical variable.

## 6. Additional Data and Capability Requirements

The assessment identifies five major categories of additional capability.

**Historical and higher-temporal-resolution evidence:** NASA POWER is required for the catalogue questions that ask about historical solar radiation, hourly variation, temperature, or precipitation. GSA climatology cannot supply this evidence.

**Agricultural decision support:** climate evidence from GSA/POWER may need to be combined with crop, soil, water, irrigation, growing-season, or agricultural-model information before making crop-specific planning conclusions.

**Broader site-selection decisions:** Q31-Q33 can be answered as solar-resource comparisons using GSA. Complete EV-charging-station, data-center, or warehouse-location decisions require additional domain-specific infrastructure, demand, land, grid, operational, and cost evidence.

**Future conditions:** Q29 requires a genuine forecast dataset. Neither GSA climatology nor historical/near-real-time POWER data should be represented as a next-week forecast.

**Actual real-time PV generation:** Q30 requires observed operational data from a PV installation, such as inverter or meter telemetry. Environmental observations alone are not actual plant generation.

## 7. Exit-Criteria Verification

| Exit Criterion | Assessment Status | Evidence |
|---|---|---|
| Every catalogue question has Supported, Partially Supported, or Unsupported classification with evidence-based reason. | Satisfied in this assessment | Q01-Q34 are individually classified in Section 4. |
| Fitness assessment includes both direct GSA questions and broader decision-oriented use cases, including at least investment/location-selection and agriculture/seasonality examples. | Satisfied in this assessment | Direct GSA questions Q01-Q17 and Q34; investment/location screening Q24 and Q31-Q33; agriculture/seasonality Q18 and Q25. |
| Seasonal/monthly, historical/change-over-time, weekly/current, geographic-scale, coverage and missing-data cases are evaluated. | Satisfied in this assessment | Seasonal/monthly Q14-Q17 and Q34; historical Q19-Q23; current/future Q29-Q30; regional/spatial Q07-Q15 and Q31-Q33; missing-data Q09 and Q28. |
| Historical, weekly or current-condition questions are not represented as supported unless underlying data actually provides required temporal observations. | Satisfied in this assessment | Historical/hourly questions are assigned to NASA POWER where supported; future forecast and actual current generation are Unsupported. |
| Each partially supported or unsupported case identifies the missing variable, temporal capability, geographic coverage or additional dataset required. | Satisfied in this assessment | Q25 and Q28-Q30 explicitly identify the missing information/capability. |
| Results committed through PR and independently reviewed. | Satisfied | PR #23 was merged into main after all automated checks passed; Wafaa independently reviewed the assessment, including Q31-Q34, and confirmed it through Teams. |

## 8. Review Status

This document is the Task 01A-69 fitness assessment prepared from the current Task 01A-73 catalogue and available Team Aurora data-quality/provenance evidence.

The analysis and repository workflow requirements are complete.

PR #23 was merged into main after all automated checks passed. Wafaa independently reviewed the assessment, including Q31-Q34, and confirmed it through Teams.

If Task 01A-73, Task 01A-68, or the team's supplementary-source decision changes after this merge, the assessment should be reconciled against the newly accepted versions.
