# Data dictionary - Global Solar Atlas curated tables

Status: started 21 September 2026 as part of the limitations record task. Field-level definitions for the tiered tables (countries, admin-1, cities, 10 km grid) are added by Task 4.5; the sections below are the parts every field definition must respect.

## Units and meaning (from the provider's XML and FAQ)

- PVOUT: photovoltaic power potential in kWh per kWp per day, the long-term average daily electricity of a reference 1 kWp fixed, optimally tilted crystalline-silicon PV system. Yearly value = daily value x 365.25.
- GHI, DNI, DIF, GTI: irradiation in kWh per m2 per day (global horizontal, direct normal, diffuse horizontal, global on optimally tilted surface).
- OPTA: optimum tilt angle in degrees (native resolution 120 arc-seconds).
- TEMP: annual mean air temperature at 2 m in degrees Celsius, 1994-2025.
- ELE: elevation in metres from SRTM, viewfinderpanoramas and GEBCO_2014; contains bathymetry (negative values over sea).

## Known limitations

The tables inherit the provider's limitations. Before using any value, read `docs/limitations/gsa_pvout_limitations.md`. In short: coverage is 60 S to 60 N (65 N only west of 40 E; Iceland absent); NoData is stored as NULL with a reason from four states (outside_bounds, masked_in_bounds, nonfinite, available), never 0; each value is a long-term average over a regional window (1994-2025 to 2019-2025, provider release 2026), not a time series; expected model uncertainty is about +/-4 % (up to +/-8 % at high latitude, in humid tropics, coasts, high-aerosol and mountain regions); a city value is reported with its data basis (reference point or area mean); and elevation must not be used for terrain screening without a land mask.

Two constraints added with record version 1.3 (see [limitations/gsa_pvout_limitations.md](limitations/gsa_pvout_limitations.md), L4 and L13):

- Temporal. Every value is a long-term climatology. The twelve monthly PVOUT layers describe typical months, not a historical sequence, and carry no year. Dated questions (a named month or year), weekly or daily questions (for example "What was solar resource last week?"), year-to-year change and current conditions cannot be answered from these tables; they require additional dated data that is not integrated. Monthly values are labelled "long-term average for <month>", never "<month> <year>".
- Incomplete data in statistics. Any statistic over several cells (country or admin-1 mean, ranking, percentile, count) is computed over valid cells only, under a documented weighting rule (equal per cell for counts and the 10 km grid; cosine-of-latitude area weight for country and admin-1 means), and is reported with the valid count, the expected count, the missing count by reason and the coverage (valid divided by expected). NoData is never zero and never an imputed mean or median. A group with no valid value returns unavailable (null), never zero. If the evidence cannot support the requested statistic, the result is an explicit insufficient-data outcome with the reason and the coverage. No minimum coverage share has been agreed; it is a decision per use case, to be recorded in an ADR.

Provisional field names for the above (to be confirmed by the schema owner in Task 4.1 before use; not yet implemented): `value`, `outcome` (`ok`, `unavailable`, `insufficient_data`, `not_supported`), `reason`, `weighting`, `expected_count`, `valid_count`, `missing_count`, `coverage_share`, `period`.

Two further constraints (record version 1.5, L1 and L14):

- Missing data is never estimated. A source NoData cell stays unavailable in every table and statistic: never zero, never a mean, median, neighbour or interpolated value. An unavailable value is stored as NULL with a `nodata_reason`, and is therefore always distinguishable from a valid number, including a valid 0 (which OPTA can hold). Provisional response fields: `value` null with `outcome` `unavailable` for missing data; numeric `value` with `outcome` `ok` for a valid value.
- Solar resource is one input. The tables hold solar-resource and immediate physical variables only (PVOUT, GHI, DNI, DIF, GTI, OPTA, TEMP, ELE). Questions about investment, agriculture, electrification or any decision that depends on cost, grid, demand, policy, water, crop or land variables cannot be answered from these tables alone; the response states the solar part and names the missing factors (provisional field `scope`). No ranking or score is built on PVOUT alone.
