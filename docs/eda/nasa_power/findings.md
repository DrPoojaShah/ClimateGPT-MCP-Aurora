# NASA POWER: exploration, profiling and statistical assessment for ClimateGPT integration

Task [01A-100](https://daencapstone.myjetbrains.com/youtrack/issue/01A-100). Owner: Bhuvan Sri Sai Damarla. Version 1.0, 01 October 2026. Reviewer: ______ (independent review required by the last exit criterion).

Everything in this document was produced by `notebooks/01A_100_nasa_power_eda.ipynb` in one run (analysis only, no token needed; `notebooks/01A_100_publish.ipynb` executes it inside a clone and commits the results); the tables it cites are in `tables/`, the figures in `figures/`, the retrieved samples in `samples/` and every API call in `request_log.csv`. Re-running the notebook reproduces all of it.

## 1. Sources and purpose

NASA POWER (Prediction Of Worldwide Energy Resources), NASA Langley Research Center: <https://power.larc.nasa.gov/>. API documentation <https://power.larc.nasa.gov/docs/services/api/>, methodology <https://power.larc.nasa.gov/docs/methodology/>. The data are free and open; the required credit is "NASA Langley Research Center (LaRC) POWER Project funded through the NASA Earth Science/Applied Science Program". The question for Team Aurora: which NASA POWER parameters should enter the data pipeline, the generic output schema (ADR 0002) and the MCP server, and how do they relate to the Global Solar Atlas (GSA) data already assessed in tasks 01A-60 to 01A-79.

## 2. Coverage, resolution and capabilities (exit criteria 1-2)

| Aspect | NASA POWER | Checked against the API in this run |
|---|---|---|
| Geographic coverage | Global, land and ocean | Every one of the 26 pilot places returned data, from latitude -33.9 to 64.1 |
| Spatial resolution | Meteorology 0.5 x 0.625 degree (MERRA-2); solar 1 x 1 degree (CERES) | The response geometry gives the grid-cell coordinates the API used for each place (`samples/places.csv` holds the requested points) |
| Temporal levels | Hourly, daily, monthly, 20-year climatology (2001-2020) | All four endpoints answered (table below) |
| Temporal coverage | Hourly from 2001; daily meteorology from 1981; daily solar from 1984; updated to within days of today; recent solar months provisional | Probes below |
| Missing data | Fill value -999 declared in every response header | Header: -999.0; 0 daily fill values in the sample (0.0 %) |
| Request limits | 20 parameters per point request; regional box up to 10 x 10 degrees; hourly fetched one year at a time | Regional probe below |
| Response metadata | Header with title, API version, fill value, sources, time standard; per-parameter units and long names; messages | Recorded in the first response of this run |

Capability probes (`tables/capability_probes.csv`):

| probe | result |
|---|---|
| daily meteorology, first documented day (1981-01-01), T2M | 3 time steps 19810101..19810103; fill values 0; last non-fill step 19810103 |
| daily solar, day before documented start (1983-12-31), ALLSKY_SFC_SW_DWN | request failed (422): {"header": "The POWER Daily API failed to complete your request; please review the errors below and the POWER Docs (http |
| daily solar, documented start (1984-01-01), ALLSKY_SFC_SW_DWN | 3 time steps 19840101..19840103; fill values 0; last non-fill step 19840103 |
| hourly, first documented day (2001-01-01), T2M and ALLSKY_SFC_SW_DWN | 24 time steps 2001010100..2001010123; fill values 0; last non-fill step 2001010123 |
| daily, most recent 30 days (latency check), T2M and ALLSKY_SFC_SW_DWN | 31 time steps 20260901..20261001; fill values 9; last non-fill step 20260928 |
| monthly, 2001-2002, T2M | 26 time steps 200101..200213; fill values 0; last non-fill step 200213 |
| climatology, T2M and ALLSKY_SFC_SW_DWN | 13 time steps ANN..SEP; fill values 0; last non-fill step SEP |
| regional daily, 2 x 2 degree box around the first place, T2M | regional response with 12 grid cells |

Response header of the first point request: `{"api": {"version": "v2.10.0", "name": "POWER Daily API"}, "fill_value": -999.0, "sources": ["MERRA2"], "time_standard": "LST"}`.

## 3. Variable categories and candidate parameters (exit criteria 3-4)

The parameter dictionary retrieved from the API (`tables/nasa_power_parameter_dictionary.csv`) lists 1660 distinct parameters across the RE, AG and SB communities. From those, 21 candidates were chosen for the six use-case families and validated one by one at each temporal level (`tables/candidate_parameter_validation.csv`):

| parameter | category | community | longname | units | units_hourly | available_temporal | use_cases |
|---|---|---|---|---|---|---|---|
| ALLSKY_SFC_SW_DWN | solar | RE | All Sky Surface Shortwave Downward Irradiance | kW-hr/m^2/day | Wh/m^2 | hourly,daily,monthly,climatology | solar/PV; comparable to GSA GHI |
| CLRSKY_SFC_SW_DWN | solar | RE | Clear Sky Surface Shortwave Downward Irradiance | kW-hr/m^2/day | Wh/m^2 | hourly,daily,monthly,climatology | clear-sky reference; cloud impact |
| ALLSKY_SFC_SW_DNI | solar | RE | All Sky Surface Shortwave Downward Direct Normal Irradiance | kW-hr/m^2/day | Wh/m^2 | hourly,daily,monthly,climatology | concentrating and tracking PV; comparable to GSA DNI |
| ALLSKY_SFC_SW_DIFF | solar | RE | All Sky Surface Shortwave Diffuse Irradiance | kW-hr/m^2/day | Wh/m^2 | hourly,daily,monthly,climatology | diffuse fraction; comparable to GSA DIF |
| ALLSKY_KT | solar | RE | All Sky Insolation Clearness Index | dimensionless | dimensionless | hourly,daily,monthly,climatology | clearness index; cloudiness proxy |
| ALLSKY_SFC_LW_DWN | solar | RE | All Sky Surface Longwave Downward Irradiance | kW-hr/m^2/day | Wh/m^2 | hourly,daily,monthly,climatology | longwave; building energy balance |
| ALLSKY_SFC_PAR_TOT | solar | AG | All Sky Surface Total PAR | MJ/m^2/day |  | daily,monthly,climatology | photosynthetically active radiation; agriculture |
| T2M | temperature | RE | Temperature at 2 Meters | C | C | hourly,daily,monthly,climatology | PV efficiency; climate; comparable to GSA TEMP |
| T2M_MAX | temperature | RE | Temperature at 2 Meters Maximum | C |  | daily,monthly,climatology | heat extremes; agriculture |
| T2M_MIN | temperature | RE | Temperature at 2 Meters Minimum | C |  | daily,monthly,climatology | frost risk; agriculture |
| T2MDEW | temperature | RE | Dew/Frost Point at 2 Meters | C | C | hourly,daily,monthly,climatology | humidity; comfort |
| TS | temperature | RE | Earth Skin Temperature | C | C | hourly,daily,monthly,climatology | surface temperature |
| RH2M | meteorology | RE | Relative Humidity at 2 Meters | % | % | hourly,daily,monthly,climatology | humidity; module soiling and comfort |
| PRECTOTCORR | meteorology | RE | Precipitation Corrected | mm/day | mm/hour | hourly,daily,monthly,climatology | precipitation; agriculture; soiling |
| WS10M | meteorology | RE | Wind Speed at 10 Meters | m/s | m/s | hourly,daily,monthly,climatology | wind at 10 m; cooling of modules |
| WS50M | meteorology | RE | Wind Speed at 50 Meters | m/s | m/s | hourly,daily,monthly,climatology | wind at 50 m; wind energy |
| PS | meteorology | RE | Surface Pressure | kPa | kPa | hourly,daily,monthly,climatology | surface pressure |
| CLOUD_AMT | meteorology | RE | Cloud Amount | % |  | daily,monthly,climatology | cloud amount; explains all-sky vs clear-sky |
| GWETTOP | agriculture | AG | Surface Soil Wetness | 1 |  | daily,monthly,climatology | top-soil wetness; agriculture |
| GWETROOT | agriculture | AG | Root Zone Soil Wetness | 1 |  | daily,monthly,climatology | root-zone soil wetness; agriculture |
| SI_EF_TILTED_SURFACE | solar | RE | Solar Irradiance Optimal | kW-hr/m^2/day |  | climatology | returns the tilted-surface set incl. SI_TILTED_AVG_OPTIMAL (comparable to GSA GTI) and SI_TILTED_AVG_OPTIMAL_ANG (comparable to GSA OPTA) |

Units are the daily-level units used throughout the analysis (solar in kW-hr/m2/day); the hourly solar values come in Wh/m^2 and are listed alongside.

## 4. Retrieval (exit criterion 5)

254 requests were made, 1 failed; each is logged with URL, HTTP status, byte count, SHA-256 of the response and time (`request_log.csv`). Samples: daily 2015-2024 for 26 places (94,978 place-days, 20 parameters); monthly 2001-2024 (8,112 place-months including annual rows); the 2001-2020 climatology; hourly 2024 for 3 places (26,352 place-hours). Stored as gzipped CSV under `samples/` (6.3 MB). A request is reproduced by opening its URL from the log; the same URL returns the same bytes unless NASA reprocesses the period.

## 5. Data quality (exit criterion 6)

Daily sample: 1,899,560 values, 0 unavailable (-999, 0.0 %), 0 duplicate records, 0 absent days on the time axis across all places (every requested day was returned), 0 values outside physical bounds. Hourly sample: 12,630 unavailable values (explained in Section 11). Per-parameter counts in `tables/data_quality_daily.csv`:

| parameter | values | valid | unavailable | unavailable_pct | outside_physical_bounds |
|---|---|---|---|---|---|
| ALLSKY_KT | 94978 | 94978 | 0 | 0.0 | 0 |
| ALLSKY_SFC_LW_DWN | 94978 | 94978 | 0 | 0.0 | 0 |
| ALLSKY_SFC_PAR_TOT | 94978 | 94978 | 0 | 0.0 | 0 |
| ALLSKY_SFC_SW_DIFF | 94978 | 94978 | 0 | 0.0 | 0 |
| ALLSKY_SFC_SW_DNI | 94978 | 94978 | 0 | 0.0 | 0 |
| ALLSKY_SFC_SW_DWN | 94978 | 94978 | 0 | 0.0 | 0 |
| CLOUD_AMT | 94978 | 94978 | 0 | 0.0 | 0 |
| CLRSKY_SFC_SW_DWN | 94978 | 94978 | 0 | 0.0 | 0 |
| GWETROOT | 94978 | 94978 | 0 | 0.0 | 0 |
| GWETTOP | 94978 | 94978 | 0 | 0.0 | 0 |
| PRECTOTCORR | 94978 | 94978 | 0 | 0.0 | 0 |
| PS | 94978 | 94978 | 0 | 0.0 | 0 |
| RH2M | 94978 | 94978 | 0 | 0.0 | 0 |
| T2M | 94978 | 94978 | 0 | 0.0 | 0 |
| T2MDEW | 94978 | 94978 | 0 | 0.0 | 0 |
| T2M_MAX | 94978 | 94978 | 0 | 0.0 | 0 |
| T2M_MIN | 94978 | 94978 | 0 | 0.0 | 0 |
| TS | 94978 | 94978 | 0 | 0.0 | 0 |
| WS10M | 94978 | 94978 | 0 | 0.0 | 0 |
| WS50M | 94978 | 94978 | 0 | 0.0 | 0 |

## 6. Descriptive statistics (exit criterion 7)

All places pooled, daily 2015-2024 (`tables/descriptive_stats_daily_all_places.csv`; per place in `..._by_place.csv`):

| parameter | count | mean | median | std | min | q1 | q3 | max | range | iqr |
|---|---|---|---|---|---|---|---|---|---|---|
| ALLSKY_KT | 94978.0 | 0.54 | 0.57 | 0.175 | 0.04 | 0.42 | 0.68 | 0.87 | 0.83 | 0.26 |
| ALLSKY_SFC_LW_DWN | 94978.0 | 8.029 | 8.036 | 1.42 | 3.798 | 6.95 | 9.201 | 11.959 | 8.16 | 2.251 |
| ALLSKY_SFC_PAR_TOT | 94978.0 | 7.398 | 7.51 | 3.477 | 0.03 | 4.66 | 10.128 | 15.44 | 15.41 | 5.468 |
| ALLSKY_SFC_SW_DIFF | 94978.0 | 1.789 | 1.757 | 0.861 | 0.024 | 1.071 | 2.443 | 4.966 | 4.942 | 1.372 |
| ALLSKY_SFC_SW_DNI | 94978.0 | 4.466 | 4.272 | 3.119 | 0.0 | 1.664 | 6.882 | 13.471 | 13.471 | 5.218 |
| ALLSKY_SFC_SW_DWN | 94978.0 | 4.573 | 4.624 | 2.19 | 0.02 | 2.903 | 6.247 | 10.182 | 10.161 | 3.345 |
| CLOUD_AMT | 94978.0 | 54.767 | 57.25 | 31.542 | 0.0 | 26.282 | 84.08 | 100.0 | 100.0 | 57.798 |
| CLRSKY_SFC_SW_DWN | 94978.0 | 5.782 | 6.158 | 2.017 | 0.04 | 4.126 | 7.407 | 10.3 | 10.26 | 3.281 |
| GWETROOT | 94978.0 | 0.58 | 0.58 | 0.173 | 0.22 | 0.45 | 0.69 | 1.0 | 0.78 | 0.24 |
| GWETTOP | 94978.0 | 0.548 | 0.58 | 0.234 | 0.04 | 0.41 | 0.73 | 0.99 | 0.95 | 0.32 |
| PRECTOTCORR | 94978.0 | 2.492 | 0.12 | 6.022 | 0.0 | 0.0 | 2.06 | 166.1 | 166.1 | 2.06 |
| PS | 94978.0 | 96.72 | 99.16 | 6.275 | 73.58 | 94.96 | 100.82 | 104.08 | 30.5 | 5.86 |
| RH2M | 94978.0 | 66.667 | 72.71 | 22.287 | 1.33 | 55.75 | 83.5 | 100.0 | 98.67 | 27.75 |
| T2M | 94978.0 | 16.325 | 17.3 | 9.693 | -17.52 | 9.18 | 24.06 | 41.23 | 58.75 | 14.88 |
| T2MDEW | 94978.0 | 8.223 | 8.42 | 9.923 | -31.56 | 1.192 | 15.66 | 27.46 | 59.02 | 14.468 |
| T2M_MAX | 94978.0 | 21.967 | 23.735 | 10.297 | -14.35 | 14.67 | 29.34 | 48.57 | 62.92 | 14.67 |
| T2M_MIN | 94978.0 | 11.37 | 11.77 | 9.525 | -21.93 | 4.21 | 18.78 | 35.13 | 57.06 | 14.57 |
| TS | 94978.0 | 16.66 | 17.81 | 10.109 | -17.18 | 8.9 | 24.63 | 43.16 | 60.34 | 15.73 |
| WS10M | 94978.0 | 3.365 | 3.09 | 1.585 | 0.35 | 2.22 | 4.16 | 15.89 | 15.54 | 1.94 |
| WS50M | 94978.0 | 4.965 | 4.6 | 2.072 | 0.69 | 3.46 | 6.03 | 20.56 | 19.87 | 2.57 |

## 7. Distributions and outliers (exit criterion 8)

Figure 1 (`figures/fig01_daily_histograms.png`) shows every daily parameter; Figures 2-3 the irradiance and temperature distributions per place. Irradiance is bounded at zero and spread by season; pooled temperature mixes the climates of the places; precipitation is right-skewed with most days near zero (median 0.12 mm/day against a mean of 2.49). Outliers by the 1.5 x IQR rule per place and parameter (`tables/outliers_iqr_by_place_parameter.csv`) are 28,911 of 1,899,560 values (1.52 %); the highest shares are PRECTOTCORR (13.6 %), WS10M (2.8 %), GWETROOT (2.6 %). Statistical outliers in skewed weather variables are real events (storms, heat waves), not errors; 0 values fall outside physical bounds.

## 8. Temporal patterns (exit criterion 9)

Seasonal cycle (Figure 4, `tables/seasonal_cycle_monthly_means_by_place.csv`): the amplitude of the monthly-mean irradiance cycle ranges from 1.01 kWh/m2/day (Jakarta, Indonesia) to 6.84 kWh/m2/day (Santiago, Chile); it grows with latitude, as expected. Year-to-year change 2015-2024 (Figure 5 uses the 2001-2024 monthly endpoint; `tables/annual_slopes_2015_2024_by_place.csv`): 8 of 52 place-parameter slopes for irradiance and temperature have p < 0.05 over ten years; over 2001-2024, 27 of 52 (`tables/annual_slopes_2001_2024_monthly_endpoint.csv`). These slopes describe the sample and support "change over time" questions with dated evidence; they are not climate-trend claims. Diurnal cycle (Figure 6, hourly irradiance in Wh/m^2): the hourly sample covers Fairfax, Nairobi, Sydney, chosen to contrast the northern hemisphere, the equator and the southern hemisphere; it shows the expected bell-shaped irradiance curve in local solar time, higher and longer in June than in December in the north, the reverse in the south, and little seasonal change near the equator. Figures 4-5 use the same idea with six contrasting places (Fairfax, Reykjavik, Phoenix, Nairobi, Sydney, Calama), because the first rows of the pilot list are all Virginia cities with nearly identical curves.

## 9. Geographic comparison (exit criterion 10)

Mean daily irradiance across the pilot places runs from 2.25 (Reykjavik, Iceland) to 7.17 kWh/m2/day (Calama, Chile (Atacama)); Figures 7-8 and `tables/place_means_daily_2015_2024.csv`. The latitude relationship is clear but not monotonic: cloudiness (CLOUD_AMT, ALLSKY_KT) separates places at similar latitude.

## 10. Relationships (exit criterion 11)

Pearson correlations on the pooled daily data (`tables/correlation_pearson_pooled_daily.csv`, Figure 9; Spearman and within-place versions alongside): all-sky against clear-sky irradiance 0.83; all-sky irradiance against clearness index 0.76; against cloud amount -0.58; against temperature 0.59; against relative humidity -0.58; DNI against clearness index 0.91. Temperature at 2 m against surface skin temperature: 0.99 (why TS is excluded as redundant). Pooled correlations mix between-place climate with day-to-day weather; the within-place matrix isolates the latter and is the one to use for "does a cloudy day cut output" questions.

## 11. Missing-data patterns and handling (exit criterion 12)

0 daily values carry the fill value; by parameter and year in `tables/missing_daily_by_parameter_year.csv`, by parameter and place in `..._place.csv`, longest consecutive runs in `tables/missing_daily_longest_runs.csv`. Figure 10 (`figures/fig10_missing_values.png`) shows hourly ALLSKY_KT unavailable share by hour of day (the daily sample has no unavailable values). All 12,630 hourly unavailable values belong to `ALLSKY_KT`; they fall at night (unavailable share 100% between 21 h and 4 h, 0% between 9 h and 15 h): the clearness index is undefined without sunlight, so this is a definitional gap, not missing data, and a consumer treats it as `status = unavailable`, `reason = source_fill_value` with that explanation. Handling, consistent with the limitations record (L1, L13) and ADR 0002: a fill value becomes `status = unavailable`, `reason = source_fill_value`; it is never 0 and never imputed. A statistic over a period uses valid values only and reports `n_expected`, `n_valid`, `n_missing` and `coverage`; if no valid value exists the result is `unavailable`, `no_valid_values`. Provisional recent months (FLASHFlux) are labelled `provisional = true` with `temporal_interpretation = recent_provisional`, and a consumer is told that the value may change when NASA reprocesses it.

## 12. NASA POWER against GSA (exit criteria 13-14)

Comparability by scientific meaning, units, resolution and temporal interpretation is in the notebook's Section 12 table (repeated in `README.md` of this folder). Numerical comparison at the pilot places, NASA POWER climatology (2001-2020 annual mean) against the GSA native pilot samples from the 01A-68 evidence (`docs/limitations/evidence/native-pilot-samples.csv`; results in `tables/gsa_vs_power_climatology_comparison.csv` and `..._by_place.csv`, Figure 11 `figures/fig11_gsa_vs_power.png`):

| gsa_layer | power_parameter | places | mean_gsa | mean_power | mean_bias_power_minus_gsa | relative_bias_pct | mae | pearson_r |
|---|---|---|---|---|---|---|---|---|
| GHI | ALLSKY_SFC_SW_DWN | 25 | 4.647 | 4.647 | -0.0 | -0.0 | 0.118 | 0.986 |
| DNI | ALLSKY_SFC_SW_DNI | 25 | 4.58 | 4.523 | -0.057 | -1.2 | 0.232 | 0.983 |
| DIF | ALLSKY_SFC_SW_DIFF | 25 | 1.841 | 1.805 | -0.037 | -2.0 | 0.088 | 0.967 |
| GTI | SI_TILTED_AVG_OPTIMAL | 25 | 5.224 | 4.933 | -0.291 | -5.6 | 0.308 | 0.989 |
| OPTA | SI_TILTED_AVG_OPTIMAL_ANG | 25 | 28.96 | 25.7 | -3.26 | -11.3 | 3.26 | 0.992 |
| TEMP | T2M | 26 | 16.147 | 15.865 | -0.281 | -1.7 | 0.652 | 0.993 |

Reading the table: mean bias is NASA minus GSA; a negative relative bias on irradiance means the 1 degree CERES cell averages lower than the 250 m to 1 km GSA cell at these mostly urban points; the Pearson r across the 26 places says how well the two providers rank the places, which is what a location-comparison question needs.
PVOUT against the POWER irradiance (`tables/gsa_pvout_vs_power_ghi.csv`, Figure 12): Pearson r 0.89 over 25 places; PVOUT / GHI ratio mean 0.92 (range 0.73 to 1.03). The ratio is the PV system's conversion, which GSA models and POWER does not: the two are complementary, not comparable.

Classification: comparable - GHI/ALLSKY_SFC_SW_DWN, DNI/ALLSKY_SFC_SW_DNI, DIF/ALLSKY_SFC_SW_DIFF, TEMP/T2M, and at climatology level OPTA/SI_TILTED_AVG_OPTIMAL_ANG and GTI/SI_TILTED_AVG_OPTIMAL; complementary - PVOUT with the POWER resource and temperature series, and every dated meteorological parameter; not directly comparable - PVOUT as a value, ELE. Differences between the two providers at the same place come from resolution (a 1 km cell against a 50-110 km cell), period (1994/1999-2025 against 2001-2020) and model (Solargis against CERES/MERRA-2), so a consumer is shown both values with their `data_basis`, `resolution_arcsec` and `period_description`, never a blended number.

## 13. Use cases (exit criterion 15)

| Use case | NASA POWER parameters | Temporal level | Note |
|---|---|---|---|
| Solar / PV resource | ALLSKY_SFC_SW_DWN, ALLSKY_SFC_SW_DNI, ALLSKY_SFC_SW_DIFF, CLRSKY_SFC_SW_DWN, ALLSKY_KT, T2M | hourly to climatology | GSA remains the source for site-scale potential (PVOUT); POWER adds time |
| Climate and weather | T2M, T2M_MAX, T2M_MIN, RH2M, PRECTOTCORR, WS10M, CLOUD_AMT | hourly, daily | dated questions GSA cannot answer (L4) |
| Agriculture | PRECTOTCORR, T2M_MAX, T2M_MIN, GWETTOP, GWETROOT, ALLSKY_SFC_PAR_TOT, RH2M | daily, monthly | soil-moisture and PAR from the AG community |
| Seasonal analysis | any included parameter | monthly, climatology | monthly climatology mirrors GSA PVOUT_01-12 for the resource |
| Historical analysis | any included parameter | daily 1981/1984-present, monthly | year-to-year change with dated evidence; provisional months flagged |
| Location comparison | any included parameter | climatology, monthly | same grid and period for every place; resolution caveat at city scale |

## 14. Final candidate parameters (exit criterion 16)

| parameter | category | community | units | units_hourly | available_temporal | daily_valid_pct | decision | justification |
|---|---|---|---|---|---|---|---|---|
| ALLSKY_SFC_SW_DWN | solar | RE | kW-hr/m^2/day | Wh/m^2 | hourly,daily,monthly,climatology | 100.0 | include | core solar resource; comparable to GSA GHI; hourly to climatology |
| CLRSKY_SFC_SW_DWN | solar | RE | kW-hr/m^2/day | Wh/m^2 | hourly,daily,monthly,climatology | 100.0 | include | clear-sky reference: with all-sky it quantifies cloud losses |
| ALLSKY_SFC_SW_DNI | solar | RE | kW-hr/m^2/day | Wh/m^2 | hourly,daily,monthly,climatology | 100.0 | include | direct component; comparable to GSA DNI |
| ALLSKY_SFC_SW_DIFF | solar | RE | kW-hr/m^2/day | Wh/m^2 | hourly,daily,monthly,climatology | 100.0 | include | diffuse component; comparable to GSA DIF |
| ALLSKY_KT | solar | RE | dimensionless | dimensionless | hourly,daily,monthly,climatology | 100.0 | include | clearness index: a unit-free cloudiness measure for seasonal and location comparison |
| ALLSKY_SFC_LW_DWN | solar | RE | kW-hr/m^2/day | Wh/m^2 | hourly,daily,monthly,climatology | 100.0 | exclude | longwave radiation serves building energy balance; no partner use case in scope |
| ALLSKY_SFC_PAR_TOT | solar | AG | MJ/m^2/day |  | daily,monthly,climatology | 100.0 | include | photosynthetically active radiation; agriculture (AG community) |
| T2M | temperature | RE | C | C | hourly,daily,monthly,climatology | 100.0 | include | temperature for PV efficiency, climate and seasonal questions; comparable to GSA TEMP |
| T2M_MAX | temperature | RE | C |  | daily,monthly,climatology | 100.0 | include | heat extremes; agriculture and comfort |
| T2M_MIN | temperature | RE | C |  | daily,monthly,climatology | 100.0 | include | frost risk; agriculture |
| T2MDEW | temperature | RE | C | C | hourly,daily,monthly,climatology | 100.0 | exclude | dew point; redundant given T2M and RH2M |
| TS | temperature | RE | C | C | hourly,daily,monthly,climatology | 100.0 | exclude | surface skin temperature; redundant with T2M for the use cases (see correlation) |
| RH2M | meteorology | RE | % | % | hourly,daily,monthly,climatology | 100.0 | include | humidity; soiling, comfort, agriculture |
| PRECTOTCORR | meteorology | RE | mm/day | mm/hour | hourly,daily,monthly,climatology | 100.0 | include | precipitation; agriculture, soiling, seasonal questions |
| WS10M | meteorology | RE | m/s | m/s | hourly,daily,monthly,climatology | 100.0 | include | near-surface wind; module cooling, weather questions |
| WS50M | meteorology | RE | m/s | m/s | hourly,daily,monthly,climatology | 100.0 | exclude | hub-height wind serves wind energy, out of scope |
| PS | meteorology | RE | kPa | kPa | hourly,daily,monthly,climatology | 100.0 | exclude | surface pressure; no use case |
| CLOUD_AMT | meteorology | RE | % |  | daily,monthly,climatology | 100.0 | include | cloud amount: explains the gap between all-sky and clear-sky irradiance |
| GWETTOP | agriculture | AG | 1 |  | daily,monthly,climatology | 100.0 | include | top-soil wetness; the one agriculture-specific moisture indicator (AG community) |
| GWETROOT | agriculture | AG | 1 |  | daily,monthly,climatology | 100.0 | include | root-zone wetness; agriculture (AG community) |
| SI_EF_TILTED_SURFACE | solar | RE | kW-hr/m^2/day |  | climatology |  | exclude | climatology only; its SI_TILTED_AVG_OPTIMAL and SI_TILTED_AVG_OPTIMAL_ANG are kept as references for the GSA GTI and OPTA comparison, not as pipeline parameters |

15 parameters proceed to the pipeline, the schema and the server; 6 are excluded or kept only as comparison references. In ADR 0002 terms: `source_id = nasa_power`, `dataset_version = nasa_power-<api version>-<retrieval date>`, `temporal_interpretation` historical_dated for daily and monthly values, higher_frequency_dated for hourly, recent_provisional for the provisional window, long_term_climatology for the 2001-2020 climatology; `resolution_arcsec` 1800 for MERRA-2 parameters (0.5 degree latitude spacing; longitude spacing 2250) and 3600 for CERES solar parameters; `time_standard` LST (the response header reports local solar time for daily and hourly data).

## 15. Exit-criteria crosswalk

| Exit criterion | Where it is met |
|---|---|
| Coverage documented | Section 2, `tables/capability_probes.csv` |
| Daily, hourly, monthly capabilities | Section 2 probes; Section 4 retrieval at all four levels |
| Variable categories explored | Section 3, parameter dictionary |
| Candidate parameters with definitions, units, resolution, use cases | Section 3 table, `tables/candidate_parameters.csv` |
| Reproducible API retrieval | Section 4, `request_log.csv`, `samples/` |
| Data quality | Section 5, `tables/data_quality_daily.csv`, `temporal_gaps_daily.csv` |
| Descriptive statistics | Section 6 |
| Distributions and outliers | Section 7, Figures 1-3 |
| Temporal and seasonal patterns | Section 8, Figures 4-6 |
| Geographic comparison | Section 9, Figures 7-8 |
| Correlation analysis | Section 10, Figure 9 |
| Missing-data handling without imputation | Section 11, Figure 10 |
| GSA comparison by meaning, units, resolution, temporal | Section 12 |
| Comparable / complementary / not comparable | Section 12 |
| Use cases | Section 13 |
| Final candidates with justification | Section 14 |
| Code, tables, figures, findings in the repository | this folder, `notebooks/01A_100_nasa_power_eda.ipynb` (analysis) and `notebooks/01A_100_publish.ipynb` (commit and push) |
| Independent review | reviewer named at the top after the review; review comment on the pull request |
