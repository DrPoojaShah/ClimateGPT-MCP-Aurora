# Limitations, risks and mitigations - Global Solar Atlas PVOUT (yearly long-term average)

Task [01A-70](https://daencapstone.myjetbrains.com/youtrack/issue/01A-70) - Document limitations, risks and mitigations (Scenario 3 of the story "Assess GSA Data Quality, Limitations and Use-Case Fitness"; parent story 01A-67). Record version 1.8, 31 October 2026 (v1.1 incorporated the 01A-68 quality table from PR #13; v1.2 added the task reference and link hygiene; v1.3 (24 September) formatting, test relocation and citation corrections; v1.4 added the temporal distinction in L4, the incomplete-data limitation L13, A17-A18 and the proposed-versus-implemented labelling; v1.5 adds the NoData handling decision and downstream behaviour in L1, the historical trend wording in L4, the multi-factor limitation L14, A19, and the exit-criteria crosswalk in Section 6, per the task description as updated on YouTrack; v1.6 replaces the planning-document citation in L10 with requirement R-S6 of `docs/requirements/01A-74-consumer-output-requirements.md` and removes the unsupported planning-document row from the Section 5 checklist; v1.7 labels cell-count coverage correctly and replaces the unvalidated uncertainty example with a missing-month example during 01A-79 integration; v1.8 adds L15, the NASA POWER publication delays by parameter, from the 01A-180 robustness tests).
Author: Bhuvan Sri Sai Damarla. Verifier: John Matthew Kope (checks that every evidence link below resolves; see Section 5).
Referenced from the data dictionary (`docs/data_dictionary.md`, section "Known limitations").

How to read this record: each limitation states what the evidence shows, what it does to our analysis or to a ClimateGPT answer, and the mitigation or usage constraint the pipeline and the MCP server must apply. Evidence links are to the provider's own pages (read on 17 and 21 September 2026), to files in this repository - above all the 01A-68 consolidated quality table and its evidence files (`docs/limitations/`, PR #13, audit run 2026-09-18 21:19:58 UTC, commit ee15d3c) - or to YouTrack cards. Repository links are relative to the repository root on `main`.

## 1. Limitations register

### L1. NoData inside and outside the coverage window

Evidence: the raster stores NoData as NaN (float32) - inspect output committed with PR #7 under `docs/provenance/`, and YouTrack [01A-55](https://daencapstone.myjetbrains.com/youtrack/issue/01A-55) and [01A-61](https://daencapstone.myjetbrains.com/youtrack/issue/01A-61). Of the 26 pilot places, 25 have all 20 layers; Reykjavik (64.1466 N, 21.9426 W) is inside the raster rectangle but masked in annual PVOUT, all 12 monthly PVOUT rasters, GHI, DNI, DIF, GTI and OPTA, while TEMP (4.31 C) and ELE (16 m) are numeric there - 01A-68 quality table, coverage CSV (520 containing-cell samples plus four boundary and ocean controls). The 01A-68 audit distinguishes four states - out-of-extent, masked in bounds, non-finite, available - and notes that zero is a legitimate value. In the derived 1 km table the annual PVOUT has zero nulls by construction, each monthly PVOUT column has 383 nulls, GHI/DIF/GTI 586,749 each and DNI 586,965 - 01A-68 quality table, derived-ranges.csv. The earlier pilot extract listed 25 rows and silently omitted Reykjavik - `legacy-extract-audit.json` in PR #13. The provider states that data "is not provided in the land areas in gray color" on its coverage map - <https://globalsolaratlas.info/support/data-outputs>.

Impact: a city lookup can legitimately return nothing, either because the point is outside the grid or because the cell inside the grid is NaN. A naive pipeline would write 0, NaN or an empty string into a table, and a naive tool would answer "0 kWh/kWp/day", which is wrong and misleading.

Mitigation / usage constraint: the curated tables store `NULL` with a `nodata_reason` column using the four 01A-68 states (`outside_bounds`, `masked_in_bounds`, `nonfinite`, plus `available`), never 0, and never drop a row for a missing value. The server returns `value: null` with the reason and a plain-language sentence ("The Global Solar Atlas does not provide PV potential for this location"). Contract tests cover Reykjavik (in bounds, NaN) and a point at 70 N (outside bounds). Cleaning rules in Task 4.3. Status: required behaviour, proposed for the named task; not implemented or tested in this branch.

NoData handling decision (exit criterion: source missing values remain unavailable): a source cell that is NoData - out of extent, masked inside the bounds, or non-finite - stays unavailable at every later stage. It is never replaced with zero, with the mean or median of neighbouring cells or of the area, with an interpolated value, or with any other estimate. This applies to the raw layers, to the derived 1 km table, to every curated tier, and to every statistic computed from them (L13). Where a value is unavailable, the fact that it is unavailable is itself the recorded result.

Downstream behaviour (exit criterion: unavailable source data distinguishable from a valid numerical value): the required contract, proposed for Tasks 4.1 and 4.3 and not yet implemented, keeps the two cases apart at every level. In the tables, an unavailable cell is stored as NULL with a `nodata_reason`, and a valid value - including a legitimate 0, which occurs for OPTA and can occur for ELE - is stored as a number with reason `available`; a consumer can therefore never confuse "no data" with "zero". In the response, `value` is null and `outcome` is `unavailable` for missing data, while a valid value has a numeric `value` and `outcome` `ok`; the plain-language sentence says "does not provide" rather than reporting a number. In statistics (L13), unavailable cells are counted in `missing_count` and reduce `coverage_share`; they never enter the calculation. Proposed contract tests: Reykjavik (in bounds, NaN) returns null with `masked_in_bounds`; a point at 70 N returns null with `outside_bounds`; an OPTA cell whose value is 0 returns the number 0 with `available`.

### L2. Geographic coverage stops at 60 S and 60 N (65 N only west of 40 E, i.e. Scandinavia and the Americas; 60 N across Siberia; Iceland absent)

Evidence: "Modeled solar and meteorological data are available for all land areas between 60°N (in Scandinavia and America 65°N) to 60°S" - <https://globalsolaratlas.info/support/data-outputs>. The staged GeoTIFF's bounds (60 S to 65 N) are printed in the inspect output committed with the staging PR (`docs/provenance/`, PR #7); the team's inspection found the valid-data edge at 65 N west of 40 E but 60 N across Siberia, and no data for Iceland - `README_GSA_DATA.md` in the SharePoint extracts folder. The 50 km world sample runs from 56.6 S to 65.0 N with no NaN cells - `GlobalSolarAtlas_PVOUT_samples.csv`, table `world_grid_50km_pvout`.

Impact: Antarctica, the Arctic, all of Iceland, Siberia north of 60 N, Greenland and northern Canada cannot be answered at all; between 60 N and 65 N answers exist only west of 40 E (Scandinavia, and the Americas), so Murmansk (69 N), Tromsø (69.6 N) and Yakutsk (62 N, 129 E) are out of scope while Anchorage (61.2 N) and Helsinki (60.2 N) are in.

Mitigation / usage constraint: the geographic resolver checks latitude before any raster lookup and answers "outside the provider's coverage" for |lat| beyond the bounds; the coverage note is part of `describe_source`; the limitations page of the server documentation lists example cities out of scope. No interpolation or extrapolation beyond the edge.

### L3. Spatial resolution is 30 arc-seconds (about 1 km), and a "city" is not a pixel

Evidence: PVOUT, TEMP and ELE are 30 arcsec (43,200 x 15,000 cells); GHI, DNI, DIF and GTI are 9 arcsec (144,000 x 50,000 cells, about 250 m); OPTA is natively 120 arcsec (10,800 x 3,750 cells), not the 30 arcsec stated in earlier provenance text - 01A-68 quality table, metadata section and discrepancy register; provider table at <https://globalsolaratlas.info/support/data-outputs>. Mixing layers requires resampling; the tiered tables avoid it by sampling each layer at the same query points, and a 1 km output grid does not create 1 km detail where the source is coarser - `README_GSA_PIPELINE.md` in the SharePoint extracts folder. Within the Washington DC 1 km sample, PVOUT ranges 3.81-4.09 kWh/kWp/day; within Virginia at 1 km, 3.32-4.32 - `GlobalSolarAtlas_PVOUT_samples.csv`.

Impact: the value at a city's centroid can differ from the value ten kilometres away by several percent, and at high latitude a 30 arc-second cell is much narrower east-west than north-south. The dataset cannot support rooftop or site-level questions, and two different ways of defining "Nairobi" (centroid pixel, admin polygon mean, 10 km radius) give different numbers.

Mitigation / usage constraint: the schema (Task 4.1) defines exactly one method per tier - centroid pixel for the city tier (GeoNames point), area mean for country and admin-1 tiers, cell value for the 10 km grid - and the method is returned in every response as `data_basis`. Responses state "at the city's reference point" or "average over the area". Site-level questions are refused with a pointer to the provider's web application. Status: required behaviour, proposed for the named task; not implemented or tested in this branch.

### L4. Temporal basis: long-term climatology, not historical observations, weekly data or current conditions

Evidence: annual and monthly PVOUT share daily-total units and a period ending 2025 with region-dependent start years; the monthly layer is a climatology (12 single-band files, not one 12-band TIFF), and day-weighted monthly values agree with the annual value at all 25 comparable pilots within 0.00101 kWh/kWp/day (maximum residual 0.00049) when weighted with 31, 28.25, ... days over 365.25 - 01A-68 quality table, consistency and metadata sections. The long-term averages cover 1994-2025 for most of Europe and Africa, 1999-2025 for most of America, eastern Oceania and Central Asia, 2005-2025 for 60-65 N in Scandinavia, 2007-2025 for East Asia, Australia and western Oceania, 2018-2025 for southern and north-eastern parts of America, 2019-2025 for north-western America - <https://globalsolaratlas.info/support/data-outputs>. World GIS layers were last updated in 2026 (period up to 2025) and before that in 2019 - <https://globalsolaratlas.info/download/world>. The staged archives are dated 6 May 2026 except ELE (5 May 2025; XML timestamp 24 May 2024); TEMP's XML period is 1994-2025; the XML edition field reads "version 1", which is not the package/model identifier v2.2.68 - 01A-68 discrepancy register; `docs/provenance/gsa_pvout_provenance.md`; `world_manifest.json` in the SharePoint raw folder. Source file date, XML timestamp, model release and observation period are four different dates and must be recorded separately.

Impact: ClimateGPT cannot answer "how has solar potential changed", "what was it in 2023" or "what is it this year"; any such answer would be invented. The period behind a value is not stored per pixel, so the server cannot state the exact averaging window for a given city, only the regional class. The Sprint 1 expectation of "current or updated" data (see Section 2, assumption A3) is not met by this dataset.

Four kinds of temporal question reach a solar-resource tool, and the staged layers answer only the first:

| Question type | Example | What the GSA layers contain | Answerable from GSA alone? |
|---|---|---|---|
| Long-term climatology | "What is the typical PV potential in Nairobi?" "Which month is usually best in Cairo?" | Annual PVOUT = multi-year mean of daily totals over the regional window; monthly PVOUT = twelve layers, each the mean of that calendar month across the window | Yes, labelled as a long-term average |
| Historical observation for a dated period | "What was the solar resource in Nairobi in March 2023?" "How did 2024 compare with 2019?" | Nothing. The twelve monthly layers describe typical months, not a historical sequence; no value carries a year | No. Dated observations would need an additional time-series product, which is not staged or integrated |
| Weekly or daily data | "What was solar resource last week?" "Which day this month was the sunniest?" | Nothing. There are no daily or weekly values in any staged layer; the finest temporal unit is the typical month | No. Additional dated daily data would be required; none is integrated |
| Current conditions or forecast | "What is the solar resource right now / today / this week?" | Nothing. The release is static (2026, period to 2025) and is not updated in near time | No. Would need a nowcast or forecast service; out of scope |

GSA alone therefore cannot answer daily, last-week, current-condition or year-to-year-change questions. "What was solar resource last week?" is an unsupported question for this dataset. Any such answer built from these layers would be an invention. Additional dated data would be required, and no such enrichment is integrated in this project; this record does not promise one. Historical trend limitation, in the task's own words: GSA alone cannot determine how solar resource changed from one historical year to another, because no layer holds a value for any individual year; two release versions of the atlas (2019 and 2026) differ by model and by averaging window, not by observed change, and must not be differenced to make a trend.

Mitigation / usage constraint: every response carries `period: "long-term average, regional window 1994-2025 to 2019-2025, provider release 2026"`; monthly values are labelled "long-term monthly climatology"; yearly conversions use 365.25 (the provider catalogue convention; the difference from 365 is 0.068 %). Trend, year-specific and "current" questions return a `not_supported` result with the explanation, tested in the harness (Task 3.3). The data dictionary states the regional windows verbatim. Re-pulls follow the procedure in the provenance record and bump the data version. Question classification (Task 01A-69) is to route dated, weekly, daily, current and forecast questions to a `not_supported` outcome with the reason "dataset is a long-term climatology; no dated observations" and to offer the climatology answer instead ("the long-term average for March in Nairobi is ..."). Wording for monthly values is always "long-term average for <month>", never "<month> <year>". Proposed harness questions (Task 3.3): "What was solar resource last week in Nairobi?", "PV potential in Berlin in 2023?", "Is it sunny in Phoenix today?". Status: required behaviour, proposed; not implemented or tested in this branch.

### L5. Model uncertainty is several percent and larger in specific regions

Evidence: Solargis validation at 228 sites; expected annual uncertainty within ±4 % for GHI in most of Europe and North America below about 50 N, Japan, the Mediterranean, the Arabian Peninsula, Morocco, South Africa, Chile, Brazil and Australia; up to ±8 % for GHI at high latitudes (above about 50 N), in humid tropical climates (equatorial Africa, America and Pacific, Philippines, Indonesia, Malaysia), coastal zones within about 15 km of water, regions with high and changing aerosol loads (northern India, West Africa, the Gulf, parts of China), high mountains with snow and ice, high-reflectance deserts, and regions with few ground stations - <https://globalsolaratlas.info/support/accuracy>. The stated figures are for irradiation (GHI/DNI); PVOUT adds the PV simulation on top, so its uncertainty is not smaller.

Impact: differences of a few percent between two cities, or between a city and a neighbouring cell, are within model uncertainty and must not be presented as real differences. Rankings that separate places by less than the uncertainty are noise.

Mitigation / usage constraint: values are reported to two decimals with an `uncertainty_class` field derived by rule from latitude and provider region classes (`typical` about ±4 %, `elevated` up to ±8 %), and the class text is included in the answer. The provider's uncertainty figures are for irradiation and are regional, so no validated universal threshold exists for PVOUT comparisons; an unvalidated proposal is that comparison and ranking tools flag pairs whose difference lies within the applicable uncertainty class as "not distinguishable at the dataset's accuracy", with the threshold to be agreed per use case and recorded in an ADR before it is implemented. No composite or derived score is built on top of PVOUT.

### L6. PVOUT describes a reference PV system, not any real installation

Evidence: PVOUT is the electricity a PV system with 1 kW peak installed capacity would generate, simulated for generic crystalline-silicon modules on a fixed, optimally tilted surface - <https://globalsolaratlas.info/support/faq> ("Why PVOUT is expressed in kWh/kWp", "What type of modules is used"). Unit kWh/kWp per day for the LTAy_AvgDailyTotals layer; yearly totals = daily totals x 365.25 - same page.

Impact: a user may read the value as a forecast of their own roof or plant; real systems differ by tilt, azimuth, shading, soiling, temperature and technology. The value is also a daily average, which users may confuse with a yearly figure.

Mitigation / usage constraint: the unit and the definition sentence ("PV power potential for a reference 1 kWp fixed, optimally tilted crystalline-silicon system, long-term daily average") accompany every value; the server offers the yearly conversion (x 365.25) explicitly labelled; the term "potential" is always used, never "output" or "generation" of a named system.

### L7. Validation of our own extraction is incomplete

Evidence: 25 of 26 pilot places match the provider's point lookup (Phoenix 5.19, Calama 6.13, Berlin 2.93, Fairfax 4.01 kWh/kWp/day); the one exception is the NoData case in L1 - pilot places CSV in the SharePoint extracts folder (`extracts/`) and YouTrack [01A-55](https://daencapstone.myjetbrains.com/youtrack/issue/01A-55). The tolerance for "matches" has not yet been agreed (Task 2.1) and the tiered tables have not yet been validated at 20 rows per tier (Task 4.4).

Impact: an extraction error (wrong band, off-by-one cell, wrong coordinate order) would propagate to every table and every answer without being noticed.

Mitigation / usage constraint: Task 2.1 fixes a tolerance (proposed: absolute difference at most 0.01 kWh/kWp/day, the provider's display precision) before Task 4.2 starts; Task 4.4 validates 20 rows per tier against the provider; the validation table is committed under `docs/validation/` and the server refuses to load a curated table whose validation file is missing. Status: required behaviour, proposed for the named task; not implemented or tested in this branch.

### L8. Provider dependency: download mechanics, no refresh schedule, terms of use

Evidence: the download URL redirects to a pre-signed Amazon S3 link valid for 15 minutes; HEAD requests return 404; there is no published refresh schedule - `docs/provenance/gsa_pvout_provenance.md`. Terms of use license the data CC BY 4.0 with a binding mediation/arbitration addition, require the attribution sentence, and prohibit robots or automatic devices against the web application - <https://globalsolaratlas.info/support/terms-of-use>.

Impact: a scripted re-pull can silently break if the provider changes the redirect; a future release changes values without notice; missing attribution is a licence breach; polling the site would breach the terms.

Mitigation / usage constraint: the acquisition script follows redirects and never stores the signed link; the manifest records size, SHA-256, retrieval date and provider Last-Modified; re-pulls are manual, infrequent and follow the provenance record's procedure; the attribution sentence is stored in source metadata and returned by `describe_source`; the server never calls the provider at query time.

### L9. Sampling bias in the exploratory samples

Evidence: the sample file holds 481,117 rows of which 347,114 are Virginia at 1 km and 12,096 are the Washington DC area; the world is represented by 75,638 cells at 50 km - `GlobalSolarAtlas_PVOUT_samples.csv` in Teams > A. Team Aurora > Shared > DRAFTS > JOHN MATTHEW KOPE > Back Up Dataset. The team's 1 km world parquet (184.5 million rows, 6 GB, 49 files by 10-degree latitude band) in `Data/global-solar-atlas/gsa_1km_parquet/` is the reference for global statistics, with two qualifications: it contains only the cells retained by the PVOUT selection (ocean and out-of-coverage cells are absent, and some retained cells are bathymetry, L11), and its cells are equal-angle, so any global or regional statistic over it must be area-weighted (cosine of latitude) or state that it is unweighted (see L13).

Impact: pooled statistics over the sample file describe Virginia, not the world; any EDA that averages across tiers is biased.

Mitigation / usage constraint: exploratory statistics (Task 2.2) are reported per tier only; the world 50 km grid is the reference for global distributions; the sample file is never used as a data source for the server.

### L10. City identity and boundaries

Evidence: the city tier is planned to resolve places to GeoNames points (requirement R-S6 in `docs/requirements/01A-74-consumer-output-requirements.md`, which names the GeoNames id as the resolved place identifier and refers to this limitation; GeoNames data at <https://www.geonames.org/export/>); the provider publishes no administrative aggregation of PVOUT, only rasters - <https://globalsolaratlas.info/support/faq>.

Impact: "Nairobi" may resolve to several GeoNames records; the point may sit in a suburb; users who mean the metropolitan area get a single-pixel value.

Mitigation / usage constraint: the resolver keeps GeoNames id, name, country and coordinates in the response; ambiguous names return candidates instead of guessing; the data basis (L3) is stated. A polygon-based city tier is a Sprint 3 decision, not a Sprint 2 promise.

### L11. Elevation layer contains bathymetry: negative ELE values survive the PVOUT selection

Evidence: derived ELE spans -5,059 to 8,424 m with 10,190,974 negative values; the lowest retained cell (about 20.28 S, 157.38 W, open Pacific) has native ELE = -5,059 m and native PVOUT = 4.398, and the ten lowest derived elevations match their source cells exactly; the ELE XML cites GEBCO_2014, a continuous ocean-and-land terrain model - 01A-68 quality table, elevation investigation, and `derived-ranges.csv` in PR #13; GEBCO product description at <https://www.gebco.net/data_and_products/gridded_bathymetry_data/>. The coastal/island mask-mismatch explanation is the auditor's inference, not provider confirmation.

Impact: a PVOUT value can exist where the "land" is sea floor; terrain-based screening (site elevation, slope) would treat ocean cells as land; clamping negatives to zero would destroy valid below-sea-level land.

Mitigation / usage constraint: ELE is never used for terrain screening without an independent land mask; suspect coastal cells are investigated before any terrain-based use; negative ELE is preserved and flagged, not clamped; the city and admin tiers are built from land-based geocodes (GeoNames, admin polygons), which excludes open-ocean cells by construction.

### L12. Metadata gaps: empty band unit tags, edition versus model version, mixed dates

Evidence: band unit tags in the GeoTIFFs are empty, so units come only from the XML and the documented layer mapping; no release-specific hard min/max validity bounds are published, so observed ranges (annual PVOUT 0.725-6.735, monthly 0.007-8.726 kWh/kWp/day; GHI 0.89-7.48, DNI 0.30-10.67, DIF 0.81-2.97, GTI 0.94-8.21 kWh/m2/day; OPTA 0-65 degrees; TEMP -37.6 to 34.8 C) are compared with documented meaning, not provider thresholds; TEMP and ELE declare no NoData value - 01A-68 quality table, ranges and metadata sections (`metadata.json` and `derived-ranges.csv` in PR #13).

Impact: a pipeline that trusts raster tags would emit unit-less values; a validity check that invents thresholds (or reads them off map legends) would reject valid data or pass invalid data; an ELE or TEMP sentinel cannot be detected from the file alone.

Mitigation / usage constraint: units and meanings are fixed in the data dictionary from the XML and returned in every response; validity checks assert only documented properties (non-negative irradiation and PVOUT, OPTA within 0-90, Celsius plausibility) and record observed ranges as evidence, not as bounds; TEMP and ELE nulls are defined by the pipeline (out-of-extent only) and documented.

### L13. Incomplete data in aggregation and statistical requests

Evidence: measured missingness from 01A-68. The audited solar layers have masked cells inside the raster rectangle (L1); this does not establish interior NoData in every auxiliary layer. In the derived 1 km table each monthly PVOUT column has 383 nulls, GHI, DIF and GTI have 586,749 each and DNI 586,965, while annual PVOUT has none by construction because the table was built on the PVOUT mask - 01A-68 quality table, `derived-ranges.csv` (PR #13). Reykjavik is inside the rectangle and masked in 18 solar layers - 01A-68 coverage CSV. Coverage ends at 60 N / 65 N and 60 S (L2), so any area touching the edge (Norway, Finland, Alaska, southern Chile, all of Iceland) contains cells with no value. The four 01A-68 states (out-of-extent, masked in bounds, non-finite, available) are the only recognised reasons for a missing value. The provider publishes no completeness threshold and no guidance on aggregating partial coverage - <https://globalsolaratlas.info/support/data-outputs>, <https://globalsolaratlas.info/support/faq>.

Impact: a request that aggregates cells - a country or admin-1 mean, a "sunniest region" ranking, a percentile, a count of cells above a value - changes meaning when part of the set is missing. A mean based on a partial set describes the covered part, not the requested location or period, and misrepresents it if presented as complete. Treating NoData as 0 pulls the result down; dropping missing cells without saying so reports a partial mean as a whole-area mean; filling with a mean or median manufactures values the provider never published and hides the gap; comparing two areas with different coverage shares compares unlike quantities. For an area that is entirely missing (Iceland, Svalbard, Antarctica) any number is fiction.

Mitigation / usage constraint: required behaviour, proposed; to be implemented by the schema and cleaning tasks (Tasks 4.1 and 4.3) and exercised by Task 4.4 and the harness; not implemented or tested in this branch.

1. Valid-only calculation. Every statistic is computed over cells whose state is `available` only. NoData is preserved as NULL with its reason; it is never zero and never an imputed mean, median, neighbour or interpolated value.
2. Documented weighting rule. Every statistic states its weighting: equal weight per cell for cell counts and the 10 km grid; area weight (cosine of latitude) for country and admin-1 means. The rule is written once in the data dictionary, and an unweighted and an area-weighted mean are never presented as the same quantity.
3. Counts and coverage alongside the statistic. Every aggregate reports the valid count, the total or expected count, the missing count by reason, and the coverage (valid divided by expected), and the answer text repeats the coverage in words ("based on 97 % of the expected cells; 3 % have no data at the northern edge").
4. When no statistic is returned. A group with zero valid values returns unavailable (null) with the dominant reason, never zero and never a fabricated statistic. If the available evidence cannot support the requested statistic - for example a ranking that lacks a validated applicable uncertainty comparison method (L5), a percentile over very few valid cells, or an aggregate whose coverage the requester considers too low for the question - the result is an explicit insufficient-data outcome with the reason and the coverage, instead of a calculated value.
5. No approved minimum coverage exists. The team has not agreed a minimum coverage share below which an aggregate is refused, and this record does not invent one. The coverage figure is reported with every aggregate, and the threshold is a decision to agree for each use case and record in an ADR before it is implemented.
6. No statistic crosses a layer boundary; PVOUT, GHI and TEMP are never combined into one figure (L5).

Illustrative examples (labelled; these are made-up fixtures that show the contract, not measured GSA findings - the measured missingness evidence is the 01A-68 material cited above):

| Example fixture | Rule applied | Result | What must not happen |
|---|---|---|---|
| Unweighted values `[2, 4, missing]` | Valid-only mean over the two available values | mean 3; valid count 2; expected count 3; missing count 1; coverage 2/3 (0.67). This is not a complete-coverage result and must not automatically be treated as sufficient for every question; whether 2/3 is enough depends on the use case | mean 2 (missing counted as 0); mean 3 reported without the counts; the missing value filled with 3 and the coverage reported as 3/3 |
| Values `[missing, missing]` | Zero valid values | no numeric mean; outcome unavailable (null) with the reason; valid count 0; expected count 2; coverage 0 | 0 reported as the mean; a neighbouring group's mean used as a proxy; the group silently dropped from a ranking |
| A twelve-month input with one missing month | Complete annual reconciliation requires all twelve months under documented day weights | outcome insufficient data for the requested complete annual comparison; valid count 11; expected count 12; count coverage 11/12; no complete annual value | Treating the missing month as zero or reporting the partial calculation as a complete annual comparison |

### L14. Multi-factor questions: solar resource is one input, not the answer

Evidence: the nine staged layers describe the solar resource and its immediate physical context only - PVOUT (annual and monthly), GHI, DNI, DIF, GTI, OPTA, TEMP and ELE - `docs/provenance/gsa_manifest.md`; provider layer descriptions at <https://globalsolaratlas.info/support/data-outputs>. The dataset contains no electricity price or tariff, no capital or land cost, no grid connection or transmission information, no demand, no policy or incentive, no soil, water, crop or yield variable, no land-use or protected-area mask, no population or building footprint, and no financial parameter. The provider itself positions the atlas as a first-step screening resource and points users to site-specific assessment for decisions - <https://globalsolaratlas.info/support/faq>.

Impact: users ask decision questions - "Is a solar farm a good investment in Turkana?", "Should this farm switch to solar irrigation?", "Which district should the ministry electrify first?" - in which solar potential is one factor among several (investment, agriculture, electrification). Answering such a question from PVOUT alone presents a partial input as a conclusion; ranking places for investment by PVOUT alone silently assumes that cost, grid access, demand and policy are equal everywhere, which they are not.

Mitigation / usage constraint: required behaviour, proposed for Task 01A-69 (question classification) and the server's response contract; not implemented or tested in this branch. The server answers the solar-resource part of a multi-factor question and says so: the response carries `scope: "solar resource only"` and a plain-language sentence naming the factors the dataset does not contain that the question depends on (for example "cost, grid access, demand, policy and land suitability are not in this dataset"). It does not rank, score or recommend on the basis of PVOUT alone, and it does not combine PVOUT with any variable from outside the staged data (see L5, no composite score). Where the team later adds a source for another factor, the combination is a new, separately documented capability, not an extension of this one.

### L15. NASA POWER: parameters are published with different delays, and cloud amount is about three months behind

Evidence: NASA publishes the seven NASA POWER parameters the server exposes with different delays. Temperature and precipitation arrive within about three days, all-sky irradiance within about five days, clear-sky irradiance with gaps in recent weeks, and cloud amount (`CLOUD_AMT`) about three months late - measured against the live API on 30 September 2026 in `docs/updates/01A-99-nasa-power-data-update-workflow.md` (Section 3), and recorded per parameter in `docs/eda/nasa_power/01A-107_bounded_parameter_set.md` (Section 1). The store keeps the last validated day of each parameter in `current.json` (`latest_validated_date`). In the deployment store version `nasa-power-daily-20261027-r20261030T061501236256Z` (read on 30 October 2026), cloud amount ends on 30 July 2026, all-sky and clear-sky irradiance on 24 October and the temperature and precipitation parameters on 27 October. Direct calls to the daily tool for Fairfax, VA (GMU) on that store, `docs/evaluation/01A-180/cloud-amount-check-2026-10-30.json`: cloud amount for 24-30 July 2026 is available; cloud amount for 1-7 August 2026 returns `unsupported` / `temporal_not_available` with "jointly available only from 2001-01-01 through 2026-07-30"; mean temperature and cloud amount requested together for 15-21 October 2026 return the same status and message, although the temperature values are stored. The daily tool serves a request only up to the earliest last day among the requested parameters (`get_daily_records` in `src/mcp/nasa_power_data.py`).

Impact: for about the last three months no cloud amount is available, so a question about recent cloud cover has no answer, and an explanation of recent high or low irradiance cannot use cloud amount for the same period. A request that combines cloud amount with temperature, precipitation or irradiance for a recent period is refused as a whole, so a user can be told that temperature is "not available" for days where it is stored. Because the delays differ, there is no single "latest date" for the source; quoting one date for all parameters would be wrong for at least one of them. The seasonal-cycle and period-comparison tools use complete calendar years, so they are affected only through the current, incomplete year, which they already exclude (L4).

Mitigation / usage constraint: missing days stay unavailable and are never filled or estimated (L1 decision applies to NASA POWER as well). Every answer about recent days states the last available day of each parameter it uses; the store's `latest_validated_date` is the source for that date. For a recent period, cloud amount is requested separately from the other parameters, so that the parameters that are stored are still answered, and the answer says that cloud amount is not yet published for those days. Proposed change, not implemented: the daily tool returns the parameters that are available and marks the late one as unavailable instead of refusing the whole request. Report Section 6.4 refers to this limitation.

## 2. Sprint 1 assumptions: confirmed, revised or rejected

| # | Sprint 1 assumption | Status | Evidence and note |
|---|---|---|---|
| A1 | Global Solar Atlas is raster data that needs a GIS pipeline at query time, so it fails the MCP-fit gate (2 September evaluation). | Revised | The extract-once design (Sprint 2 plan, Story S4) reads the raster once into tables; the server never opens a raster. The gate concern remains valid for the raw layer and is why the curated tables exist. |
| A2 | The full World GIS set is about 18 GB across 9 layers (teammate memo) versus about 300 MB per layer (2 September finding). | Confirmed, both | The yearly PVOUT zip is 361,720,317 bytes (the provider's page label "344.96 Mb" is in MiB); the nine staged World GeoTIFF zips total 18,273,142,634 bytes (18.27 GB) - `docs/provenance/gsa_manifest.md` and `SHA256SUMS.txt` in the SharePoint raw folder. All nine are staged; Sprint 2 analysis uses PVOUT yearly. |
| A3 | The partner wants the latest or regularly updated data. | Rejected for this dataset | PVOUT is a long-term average released in 2026 (period to 2025) with no annual series (L4). The partner's 15 September requests were city-level, downloadable, gigabyte-scale tables, not currency; written confirmation is pending - Sprint 2 plan, Partner asks. |
| A4 | Coverage is global. | Revised | 60 S to 60 N, 65 N only west of 40 E; 60 N across Siberia; Iceland absent (L2). Reykjavik returns NoData. |
| A5 | Licence is CC BY 4.0. | Confirmed with addition | CC BY 4.0 plus the binding mediation/arbitration clause and a prescribed attribution sentence (L8). |
| A6 | Bulk download terms are restrictive. | Revised | The Terms of Use restrict robots against the web application; downloading the published GIS files from the download page is the provider's intended use. Polling or scraping the app remains out of bounds (L8). |
| A7 | Resolution is about 1 km. | Confirmed | 30 arc-seconds; 43,200 x 15,000 cells (L3). |
| A8 | No API key or registration is needed. | Confirmed | Public download URL with S3 redirect; no key (provenance record). |
| A9 | Values extracted from the raster match the provider's web application. | Confirmed for 25 of 26 pilot places | Tolerance still to be fixed (L7). |
| A10 | The provider refreshes the data on a known cadence. | Revised | No schedule; releases in 2019 and 2026 (L4, L8). Re-pull is manual. |
| A11 | NoData is a sentinel value such as -9999. | Revised | NoData is NaN in a float32 raster (L1). |
| A12 | A city can be represented by one value. | Revised | Only with a declared data basis (L3, L10). |
| A13 | OPTA has the same 30 arc-second resolution as PVOUT (earlier provenance text). | Rejected | Native OPTA is 120 arc-seconds (10,800 x 3,750) - 01A-68 discrepancy register (L3). |
| A14 | The monthly PVOUT archive is one 12-band GeoTIFF. | Rejected | Twelve single-band files with identical geometry - 01A-68 metadata section (L4). |
| A15 | Elevation values are land elevations. | Revised | ELE includes GEBCO bathymetry; negatives down to -5,059 m survive the PVOUT selection (L11). |
| A16 | The pilot extract covers all 26 places. | Revised | The earlier extract held 25 rows and omitted Reykjavik; the 01A-68 register restores it as an explicit exception (L1). |
| A17 | Missing cells can be ignored or filled when computing area statistics. | Rejected | Valid-only calculation under a documented weighting rule, with valid, expected and missing counts and coverage reported; no imputation; unavailable when no valid value; insufficient-data outcome when the evidence cannot support the request (L13). |
| A18 | The monthly layer gives values for actual months. | Rejected | Monthly PVOUT is a typical-month climatology without a year; dated, weekly, daily and current questions need additional data that is not integrated (L4). |
| A19 | A solar-resource value alone can answer investment, agriculture or electrification questions. | Rejected | GSA supplies the solar-resource evidence only; questions that depend on cost, grid, demand, policy, water, crop or land variables need sources outside this dataset, and the server says which factors are missing (L14). |

## 3. Risk view (for the sprint status deck)

| Risk | Likelihood / impact | Owner | Control in this record |
|---|---|---|---|
| Users read PVOUT as a forecast or as current data | High / Medium | Bhuvan | L4, L6 wording rules; harness tests for trend and year questions |
| Ocean cells treated as land in terrain or site screening | Medium / Medium | Wafaa | L11 land-mask constraint |
| NoData or out-of-coverage returned as a number | Medium / High | Santhoshini | L1, L2 null-with-reason contract; contract tests |
| Extraction error propagates unnoticed | Medium / High | Pranavi, Wafaa | L7 tolerance and 20-rows-per-tier validation |
| Over-precise comparisons between cities | High / Low | Santhoshini | L5 uncertainty class; comparison threshold is an unvalidated proposal to be agreed per use case |
| Aggregates over partially covered areas presented as complete | Medium / High | Santhoshini, Wafaa | L13 valid-only rule, counts and coverage with every statistic, unavailable and insufficient-data outcomes |
| Solar potential presented as a decision answer for multi-factor questions | Medium / Medium | Bhuvan, Santhoshini | L14 scope statement and named missing factors; no ranking or scoring on PVOUT alone |
| Provider changes download or values | Low / Medium | Wafaa | L8 manifest and manual re-pull |
| Recent-weeks answers lack cloud amount, or a combined request is refused although other values are stored | High / Low | Santhoshini | L15 per-parameter last day; cloud amount requested separately |
| Partner expects currency the data cannot give | Medium / Medium | Bhuvan, Pooja | A3; raise at the next partner meeting with this record |

## 4. How this record is used

- The data dictionary (`docs/data_dictionary.md`) links to this file from its "Known limitations" section and repeats the unit, definition and period sentences from L4 and L6.
- `describe_source` returns L2 (coverage), L4 (period), L5 (uncertainty), L6 (definition) and the attribution sentence.
- Task 4.3 cleaning rules implement L1; Task 4.1 schema implements L3 and L10; Task 3.3 fitness assessment implements L4; Task 4.4 implements L7.
- The record is revised whenever a task changes a rule; each change bumps the version line at the top.
- L4 (temporal routing) and L13 (incomplete-data statistics) describe required behaviour that is proposed, not implemented: Task 01A-69 (question classification), Task 4.1 (schema), Task 4.3 (cleaning rules) and Task 3.3 (harness) are where it becomes implemented and tested behaviour. The same applies to the schema fields, server responses, load checks and contract tests named in L1, L3, L4 and L7: they are requirements on those tasks, and none is linked to executed evidence in this branch. The only tests on this branch are structure checks on this record (`tests/unit/test_limitations_record.py`), which confirm the record's shape, not its scientific completeness.
- L1 (NoData handling decision and downstream distinguishability) and L14 (multi-factor questions) are required behaviour for Tasks 4.1, 4.3 and 01A-69 and are proposed, not implemented; the proposed contract tests named in L1 are the acceptance tests for those tasks.

## 5. Verifier checklist (exit criterion 5)

The verifier opens every link and path below and ticks it in the YouTrack task.

| Evidence | Type | Resolves? |
|---|---|---|
| <https://globalsolaratlas.info/support/data-outputs> | provider page (coverage, resolution, periods) | [ ] |
| <https://globalsolaratlas.info/support/accuracy> | provider page (uncertainty) | [ ] |
| <https://globalsolaratlas.info/support/faq> | provider page (PVOUT definition, formats) | [ ] |
| <https://globalsolaratlas.info/download/world> | provider page (layers, sizes, update statement) | [ ] |
| <https://globalsolaratlas.info/support/terms-of-use> | provider page (licence, attribution) | [ ] |
| `docs/provenance/gsa_pvout_provenance.md` | repository | [ ] |
| `docs/provenance/gsa_manifest.md` | repository | [ ] |
| inspect output committed with PR #7 under `docs/provenance/` | repository | [ ] |
| SharePoint site Fall-2026-DAEN-690-001-GRP-TeamA2 > Shared Documents > Data > global-solar-atlas > `extracts/` (pilot places CSV, `README_GSA_DATA.md`, `README_GSA_PIPELINE.md`) and `raw/SHA256SUMS.txt` | team storage | [ ] |
| `GlobalSolarAtlas_PVOUT_samples.csv` - Teams > A. Team Aurora > Shared > DRAFTS > JOHN MATTHEW KOPE > Back Up Dataset | team storage | [ ] |
| 01A-68 consolidated quality table and evidence files under `docs/limitations/` (PR #13: quality register, coverage CSV, derived-ranges.csv, metadata.json, legacy-extract-audit.json, audit report) | repository | [ ] |
| <https://daencapstone.myjetbrains.com/youtrack/issue/01A-68> | YouTrack | [ ] |
| <https://daencapstone.myjetbrains.com/youtrack/issue/01A-55> | YouTrack | [ ] |
| <https://daencapstone.myjetbrains.com/youtrack/issue/01A-61> | YouTrack | [ ] |
| `docs/data_dictionary.md` section "Known limitations" links back here | repository | [ ] |

A path or link that cannot be opened is left unticked and reported as inaccessible; it is not marked verified. Repository paths cited from PR #13 are re-checked against `main` after that PR merges.

## 6. Exit-criteria crosswalk (for the verifier)

| Exit criterion (YouTrack 01A-70, as updated) | Where it is met in this record |
|---|---|
| Record covers NoData, resolution, temporal, coverage and quality risks with evidence links | L1 (NoData), L3 (resolution), L4 (temporal), L2 (coverage), L5, L7, L11, L12 (quality); every section has an Evidence paragraph with links or paths |
| Each limitation has an impact statement and a mitigation or usage constraint | Every L-section has Impact and Mitigation / usage constraint paragraphs (checked by `tests/unit/test_limitations_record.py`) |
| Sprint 1 assumptions listed as confirmed, revised or rejected | Section 2, A1-A19 |
| Record committed under docs/limitations/ and referenced by the data dictionary | This file; `docs/data_dictionary.md`, section "Known limitations", with a relative link |
| Verifier confirmed every evidence link resolves | Section 5 checklist; inaccessible paths are left unticked |
| NoData handling decision documented: missing values remain unavailable, not replaced with zero, mean, median or other estimates | L1 "NoData handling decision"; L13 item 1 |
| Downstream behaviour documented so unavailable source data is distinguishable from a valid numerical value | L1 "Downstream behaviour"; L13 items 3-4; data dictionary provisional fields `outcome`, `nodata_reason`, `missing_count`, `coverage_share` |
| Temporal limitations distinguish long-term climatology from historical observations, weekly data and current conditions | L4 table and text, including the historical trend limitation and "What was solar resource last week?" |
| Statistical-risk mitigation documents how incomplete data affects aggregation and when insufficient evidence is reported instead of a value | L13 items 1-6 and the labelled fixtures |

Limitation bullets in the task description map as follows: temporal - L4; historical trend - L4; high-frequency/current - L4; missing data - L1, L13; statistical - L13; multi-factor - L14.
