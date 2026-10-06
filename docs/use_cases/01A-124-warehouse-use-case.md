# 01A-124: Solar-Supported Warehouse Use Case

## 1. Purpose

This document defines one representative warehouse decision-support question
and its evidence chain. It separates the contribution of Global Solar Atlas
(GSA) from the contribution of NASA POWER and identifies the additional
non-climate evidence required for a broader warehouse-location decision.

This is a use-case definition. It does not claim that the complete workflow is
already implemented as an MCP tool.

## 2. Representative Question

> Which candidate warehouse location has the strongest and most consistent
> solar resource throughout the year?

This question is catalogue question Q33. It compares the solar-resource
component of candidate warehouse locations. It does not, by itself, determine
the best overall warehouse site.

## 3. Decision Terms

For this use case:

- **Strongest solar resource** means the highest GSA long-term annual PV power
  potential (PVOUT), reported in `kWh/kWp/day`.
- **Typical seasonal consistency** means the lowest monthly PVOUT spread.
- **Monthly spread** is calculated as the highest monthly PVOUT minus the
  lowest monthly PVOUT for the same candidate location, in `kWh/kWp/day`.
- **Historical solar-radiation consistency** is evaluated separately using
  dated NASA POWER solar-radiation values over a documented analysis period.
  The analysis should report the period, missingness, annual or monthly
  summaries, and a documented variability measure.

The monthly-spread definition follows the existing GSA exploratory analysis in
`notebooks/02_gsa_eda.ipynb`.

## 4. GSA Contribution

GSA provides the primary long-term solar/PV-potential evidence for the
warehouse comparison:

1. Annual PVOUT represents relative long-term photovoltaic power potential at
   each candidate location.
2. Monthly PVOUT climatology supports comparison of typical seasonal
   variation.
3. Monthly spread provides a transparent measure of typical seasonal
   consistency.
4. GSA source version, product, unit, spatial resolution, temporal
   interpretation, and availability status must accompany the result.

GSA monthly values are long-term climatological averages. They are not
observations for particular historical months or years and must not be
described as current conditions or forecasts.

The current initial GSA MCP implementation may not yet expose every monthly
operation required by this use case. This document defines the evidence and
analysis required without claiming that the full workflow is already
implemented.

## 5. NASA POWER Contribution

NASA POWER can provide complementary historical solar-resource evidence for
the same candidate locations.

The principal parameter for this use case is
`ALLSKY_SFC_SW_DWN`, All Sky Surface Shortwave Downward Irradiance. It is
available at hourly, daily, monthly, and climatological temporal levels. For
this use case, dated monthly or annual summaries can be used to examine whether
solar-radiation conditions have remained comparatively strong and stable over
a documented historical period.

NASA POWER does not provide the same physical variable as GSA PVOUT:

- GSA PVOUT represents modeled photovoltaic power potential.
- NASA POWER `ALLSKY_SFC_SW_DWN` represents incoming solar radiation.
- Their values, units, spatial resolutions, temporal meanings, source models,
  and coverage periods differ.

The sources may be compared at the pattern or condition level, but their
numeric values must not be equated, blended, substituted, or combined into a
single measurement.

NASA POWER contributes historical context; it does not replace a missing GSA
PVOUT value.

## 6. Additional Data Required

A complete warehouse-location decision requires information that is not
provided by GSA or NASA POWER, including:

- warehouse electricity demand and load profile;
- available roof or land area;
- roof orientation, slope, shading, and structural capacity;
- grid access, capacity, reliability, and interconnection constraints;
- land or property availability and cost;
- transportation and logistics access;
- construction, solar-system, operating, and maintenance costs;
- zoning, permitting, environmental, and regulatory constraints; and
- business and operational requirements.

Therefore, climate and solar data can support warehouse screening but cannot
independently determine the best overall warehouse site.

## 7. Analysis Steps

1. Receive a defined list of candidate warehouse locations and validate their
   coordinates.
2. Retrieve GSA annual PVOUT for each candidate.
3. Preserve unavailable GSA values as explicit `null` or unavailable results;
   do not replace them with zero, a mean, a median, or another source.
4. Retrieve the 12 GSA monthly PVOUT climatology values for each valid
   candidate.
5. Calculate monthly spread as maximum monthly PVOUT minus minimum monthly
   PVOUT.
6. Compare annual PVOUT values to identify relative long-term solar-resource
   strength.
7. Compare monthly spreads to identify relative typical seasonal consistency.
8. Retrieve NASA POWER `ALLSKY_SFC_SW_DWN` for the same coordinates and a
   clearly documented historical period.
9. Summarize NASA POWER historical conditions separately, including temporal
   period, units, missingness, provisional status when applicable, and a
   documented variability summary.
10. Present GSA PVOUT and NASA POWER irradiance in separate fields with their
    own provenance, units, spatial resolution, temporal interpretation, and
    methodology.
11. If one candidate has both the highest annual GSA PVOUT and the lowest
    monthly spread, identify it as dominant for the defined GSA
    solar-resource criteria.
12. If candidates trade off strength and consistency, report the trade-off
    instead of declaring a single winner without documented weighting.
13. Qualify the conclusion as solar-resource screening and identify the
    additional warehouse evidence required for a complete site decision.

## 8. Expected Output

The expected result is a comparison table and short explanation containing:

- candidate name and coordinates;
- GSA annual PVOUT and unit;
- highest and lowest monthly GSA PVOUT;
- GSA monthly spread;
- GSA availability status and provenance;
- NASA POWER parameter and historical analysis period;
- separate NASA POWER historical radiation summaries;
- missingness and provisional-status information;
- source-specific units, spatial resolution, and temporal interpretation;
- any strength-versus-consistency trade-off; and
- a clear statement that the result is not a complete warehouse-site
  recommendation.

No single blended GSA/NASA POWER score should be produced unless a future,
independently reviewed methodology explicitly defines and justifies such a
score.

## 9. Support Classification

### Solar-resource question as written

**Supported.**

GSA annual and monthly PVOUT provide the evidence needed to compare long-term
solar-resource strength and typical seasonal consistency. NASA POWER can add
separate historical solar-radiation context.

### Broader warehouse-location decision

**Partially Supported.**

GSA and NASA POWER address only the solar and climate components. A complete
warehouse recommendation requires the additional business, infrastructure,
site, grid, logistics, and cost evidence identified in Section 6.

## 10. Boundaries and Safeguards

- GSA climatology must not be presented as historical observations, current
  conditions, or forecasts.
- NASA POWER radiation must not be labeled as GSA PVOUT.
- Missing GSA or NASA POWER values must remain explicitly unavailable.
- Provisional NASA POWER values must be identified as provisional.
- A single point must not be represented as an entire region without a
  documented spatial method.
- Candidate rankings must disclose the definitions and calculations used.
- A solar-resource comparison must not be presented as a complete warehouse
  investment or siting recommendation.

## 11. Evidence Used

- `docs/use_cases/gsa_use_case_fitness_assessment.md`
- `docs/limitations/evidence/Usecases_updated.csv`
- `notebooks/02_gsa_eda.ipynb`
- `docs/eda/nasa_power/findings.md`
- `docs/eda/nasa_power/tables/final_candidate_parameters.csv`

## 12. Exit-Criteria Status

| Exit criterion | Status | Evidence |
|---|---|---|
| Question defined | Satisfied in this document | Section 2 |
| GSA contribution documented | Satisfied in this document | Sections 3 and 4 |
| NASA contribution documented | Satisfied in this document | Section 5 |
| Additional data identified | Satisfied in this document | Section 6 |
| Analysis steps outlined | Satisfied in this document | Section 7 |
| Expected output and support classification documented | Satisfied in this document | Sections 8 and 9 |
| Independent verification completed | Pending | To be completed through teammate review of the committed document |
