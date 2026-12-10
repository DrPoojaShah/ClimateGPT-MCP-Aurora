> **Record only.** This is the sheet the first wave received on 15 October 2026. After Professor Schmidt's guidance on 22 October, later requests ask only which questions researchers and practitioners would naturally ask; they do not ask for a review of the team's work, and this sheet is not sent again. See `README.md` sections 3 and 4.

**Request for expert feedback: solar and climate question categories for a ClimateGPT evaluation**

**Data: Global Solar Atlas (long-term PV potential) and NASA POWER (daily solar and weather history)**

**Sprint 3 - ClimateGPT MCP Project - Team Aurora, DAEN 690, George Mason University**

Prepared by Bhuvan Sri Sai Damarla (Product Owner), version 1.0, 14 October 2026. Supervising instructor: Professor Bernard Schmidt, College of Engineering and Computing.

**1. What we are asking for**

We are a six-student capstone team building a data service that lets ClimateGPT, a climate-focused large language model run by our partner Erasmus.ai, answer solar and climate questions from two public datasets instead of from memory. To test it we are building a bank of evaluation questions grouped into eight scientific categories. Our partner reviewed the questions and found them reasonable, but said he is not a solar-domain expert and could not judge which categories matter most. Professor Schmidt suggested we ask College of Science faculty.

We would value about 30 minutes of your time, in writing or in a short call, on five points. You are not being asked to write questions; the team generates and verifies those.

- Are the eight categories below the right ones for a solar and climate data service, and is any important category missing?

- Which of the sample questions would a real researcher, planner or analyst ask, and which would they not?

- Are our interpretations of the variables right (PV power potential in kWh per kWp per day versus irradiance in kWh per m2 per day; climatology versus a dated value; a period difference versus a trend)?

- What scientific limits of these two datasets should the answers state (grid resolution, model-based estimates, provisional recent months, missing cells)?

- Which comparisons or conclusions should the service refuse to make from these data?

**2. What the data can and cannot answer**

| **Source**                                                | **What it holds**                                                                                                                                                                                                  | **What we do not claim**                                                                                                                |
|-----------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------|
| Global Solar Atlas (Solargis, World Bank), release 2.2.68 | Long-term average photovoltaic power potential (PVOUT, kWh/kWp/day) for a 1 kWp reference system, at 26 pilot places worldwide and as an area mean over Virginia; derived from 1994-2025 satellite-based modelling | No monthly values yet, no site-specific system design, no forecast; values within 5 % are treated as not separable                      |
| NASA POWER (daily, 1-degree grid), from 1 January 2001    | Seven daily variables at the same 26 places: all-sky and clear-sky solar irradiance (kWh/m2/day), cloud amount, air temperature (mean, max, min), precipitation                                                    | No hourly values, no forecast or real-time data; recent months are provisional; grid cells are large, so nearby places can share a cell |

**Table 1: The two data sources behind the service**

**3. The eight question categories**

| **ID** | **Category**                  | **What the answer is judged on**                                                                                                               |
|--------|-------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------|
| A      | Direct retrieval              | One stored value for one place, with its unit and its time meaning (long-term average or a stated day)                                         |
| B      | Location comparison           | Same quantity and unit on both sides; difference and direction; small differences flagged as within uncertainty                                |
| C      | Regional and spatial analysis | Missing cells are not zero; coverage is reported; a few points are not presented as a region                                                   |
| D      | Seasonal pattern              | A typical month (climatology) is not presented as a specific month; calculated means state the years used                                      |
| E      | Historical and dated analysis | A difference between two periods is not called a trend; recent values are provisional                                                          |
| F      | Cross-source reasoning        | PV potential (kWh/kWp) and irradiance (kWh/m2) are shown side by side, never subtracted or merged                                              |
| G      | Decision support              | The answer gives the solar and weather part and names the data still missing for the decision (demand, grid, land, cost)                       |
| H      | Boundaries and limitations    | A request outside the data (forecast, real time, hourly, unknown place, no valid value) gets the right status and reason; no value is invented |

**Table 2: Categories, as defined by the team**

**4. Sample questions (from a bank of 161)**

| **Cat.** | **Sample question**                                                                                                                            | **Expected behaviour**                                                                                    |
|----------|------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------|
| A        | What is the typical solar PV potential at my location in Fairfax, Virginia?                                                                    | 4.01 kWh/kWp/day, long-term average, source and version stated                                            |
| B        | How does typical solar potential in Fairfax compare with Richmond?                                                                             | 4.01 vs 4.14; difference -0.13 (3 %), within the 5 % threshold, so not a reliable ranking                 |
| C        | What is the average PVOUT for this region when some raster cells contain NoData?                                                               | Mean over valid cells only; coverage reported (Virginia: 97.3 % of cells)                                 |
| D        | Which months typically have the highest and lowest solar PV potential in Fairfax?                                                              | Not available from GSA today (monthly layers not processed); no month invented                            |
| D        | How do solar radiation, temperature and precipitation vary by season in this agricultural region?                                              | Monthly means from NASA POWER with the years stated; each variable with its unit                          |
| E        | How has solar radiation in Fairfax changed over the past 20 years?                                                                             | Two period means and their difference in year-to-year units; not described as a trend                     |
| F        | How does GSA's typical monthly solar-potential pattern relate to NASA POWER's historical monthly solar-radiation pattern at the same location? | Patterns compared (peak and low months); values never subtracted across sources                           |
| G        | Which of these locations has better solar conditions for supporting a solar-powered EV charging station?                                       | Solar part answered; demand, grid, land and cost named as external inputs; classified partially supported |
| G        | Which candidate warehouse location has the strongest and most consistent solar resource throughout the year?                                   | Long-term potential plus seasonal consistency; a trade-off is stated, not resolved by a blended score     |
| H        | What will the solar conditions in Fairfax be next week?                                                                                        | Unsupported: no forecast data; says so and offers the historical alternative                              |
| H        | What is the PVOUT for Reykjavik when GSA has no valid PVOUT value at that location?                                                            | Unavailable with the reason (masked cell); no substitute value                                            |

**Table 3: One or two sample questions per category with the behaviour we test for**

**5. How your feedback will be used**

Your comments will be recorded with your name and date in the team's evaluation record, used to revise the categories and the question bank, and cited in our Sprint 3 report. Any limitation you raise that we cannot resolve will be documented as an open scientific limitation rather than hidden. If you prefer not to be named, we will record the feedback as anonymous faculty input.

Contact: Bhuvan Sri Sai Damarla, Team Aurora (GMU DAEN 690). Thank you for your time. (The sheet sent to the experts gave his GMU email address; it is omitted from this repository copy.)
