# 01A-123: Solar-Supported EV Charging Use Case

## 1. Purpose

This document defines the EV-charging decision-support questions and their evidence chain. It separates the contribution of Global Solar Atlas (GSA) from the contribution of NASA POWER and identifies the additional non-climate evidence required for a broader EV-charging-station siting decision.

## 2. Representative Question

> Could solar panels help power an EV-charging station in Fairfax, Virginia? How much solar energy could I expect, and what factors should I consider?

This question is written from the perspective of a potential ClimateGPT user to reflect how someone might naturally interact with the system. Rather than using technical terminology, it presents a practical question about using solar energy to support an EV-charging station.

## 3. Decision Terms

For this use case, better solar conditions refer to a location's potential to support photovoltaic electricity generation based on the available solar resource data.

Two main factors can be considered:

**Annual PVOUT:** A higher long-term average daily PVOUT (kWh/kWp/day) indicates greater modeled electricity-generation potential per unit of installed solar capacity.

**Monthly variation:** Comparing monthly PVOUT values helps identify seasonal differences in solar potential. A location with less variation may offer more consistent solar-generation potential throughout the year, while greater variation may indicate periods when additional grid electricity or battery storage could be needed. This comparison depends on monthly GSA PVOUT data becoming available through a later pipeline run, as described in §4.

## 4. GSA Contribution

GSA provides the primary evidence:

1. **Annual PVOUT** (`kWh/kWp/day`) represents relative long-term photovoltaic power potential at each candidate location and is the main basis for comparing solar conditions for a solar-powered charging station.
2. **Monthly PVOUT climatology** (`PVOUT_01` to `PVOUT_12`) shows typical seasonal variation. The lowest monthly value indicates the weakest typical month the station would need to serve, and the monthly spread (highest minus lowest monthly PVOUT) gives a transparent measure of seasonal consistency.
3. **Supporting layers**, where processed: `GTI` and `OPTA` (irradiation at and value of the optimum tilt angle, relevant to canopy or carport mounting) and `TEMP` (long-term air temperature).
4. GSA source version (`v2.2.68`, dataset `gsa-v2.2.68-2026-05-06`), layer, unit, spatial resolution, temporal interpretation, and availability status must accompany every result.

**Sprint 2 availability limitation:** The Sprint 2 release contains yearly `PVOUT` only; monthly `PVOUT_01` to `PVOUT_12` and supporting `GTI`, `OPTA`, and `TEMP` layers are defined in the data dictionary but are not populated in any records, so they require a later pipeline run. Until then, a seasonal-variation answer must report these GSA values as `unsupported` (reason `temporal_not_available`, as for Q03 in 01A-149), never estimate them.

GSA values are long-term climatological averages (`long_term_climatology` / `monthly_climatology`, where available). They are not observations for particular years or months, must not be described as current conditions or forecasts, and represent modeled potential rather than the output of an actual installation. Locations masked or outside coverage must be reported as `unavailable`, never as zero.

## 5. NASA POWER Contribution

It can add dated historical context for the same candidate locations:

| **Parameter** | **Use in this use case** |
|---|---|
| `ALLSKY_SFC_SW_DWN` | Primary. Dated monthly/annual solar radiation (kWh/m²/day) to check whether each site's solar resource has stayed strong and stable over a documented period. |
| `CLRSKY_SFC_SW_DWN`, `CLOUD_AMT` | Supporting. Explain differences between sites and seasons through cloud loss (clear-sky minus all-sky). |
| `T2M`, `T2M_MAX` | Supporting. Summer heat context, which affects PV output and charging equipment. |
| `T2M_MIN` | Supporting. Cold-month context, which affects EV charging behaviour and winter demand. |
| `PRECTOTCORR` | Supporting. Rainy-season months that coincide with lower solar output. |

NASA POWER does not provide the same physical variable as GSA PVOUT. Although solar irradiance from NASA POWER can be used to estimate photovoltaic electricity generation, this requires additional information about the proposed solar system and appropriate modeling assumptions. Therefore, the two sources may be compared at the pattern level, but their values must not be directly equated, blended, or substituted. Results must state the analysis period and missingness. Recent values are provisional (`recent_provisional`), and `CLOUD_AMT` lags by about three months. NASA POWER provides no information on charging demand, grid access, or cost.

## 6. Additional Data Required

A meaningful EV-charging feasibility assessment would also require:

- Expected number of vehicles and daily charging demand, in kWh/day.
- Proposed PV system capacity, in kWp.
- Available installation area, panel orientation, and site shading.
- Land availability and suitability, including property size, land ownership, terrain, and potential environmental or land-use restrictions.
- PV system losses and equipment specifications.
- Existing infrastructure, including road access, parking availability, electrical distribution capacity, proximity to grid connections, and potential infrastructure upgrades.
- Charging schedules, grid availability, and any battery-storage capacity.
- Installation and electricity costs if economic feasibility is part of the decision.

These inputs are not established by the GSA and NASA POWER resource data alone.

## 7. Analysis Steps

1. Confirm the requested location and determine whether relevant GSA and NASA POWER data are available.
2. Retrieve the long-term GSA PVOUT estimate and its source metadata.
3. Review NASA POWER historical irradiance and weather patterns for the location.
4. If an assumed PV capacity is provided, calculate an illustrative long-term average daily energy potential:

   **Estimated daily PV energy (kWh/day) = GSA PVOUT (kWh/kWp/day) × assumed PV capacity (kWp)**

5. Compare this preliminary estimate with an independently supplied daily EV-charging energy requirement.
6. Explain seasonal variation using available NASA POWER historical context, report monthly GSA PVOUT as `unsupported` (`temporal_not_available`) until the later pipeline run, and identify site-specific limitations and assumptions needed for a more detailed assessment.
7. Report the results with units, source periods, geographic resolution, availability status, and limitations.

## 8. Expected Output / Support Classification

**Classification: Partially supported — additional data and assumptions required.**

The available GSA and NASA POWER datasets can support an initial assessment of solar resource potential and historical weather conditions without requiring EV-charging station data. However, a detailed feasibility assessment would require additional information about expected charging demand, equipment capacity, land suitability, electrical infrastructure, and costs. This information could be provided by the user or obtained from additional data sources. ClimateGPT should therefore present the available solar evidence, explain what can be concluded from it, and identify the additional information needed before determining whether a proposed EV-charging station would be feasible.

## 9. Evidence Used

- `docs/data_dictionary/gsa_pvout_processed.md` — GSA layers, units, resolutions, source and dataset versions, temporal interpretation, and unavailable-status handling.
- `docs/eda/nasa_power/01A-107_bounded_parameter_set.md` — Sprint 3 bounded NASA POWER parameter set, units, publication lag, and provisional/fill-value rules.





