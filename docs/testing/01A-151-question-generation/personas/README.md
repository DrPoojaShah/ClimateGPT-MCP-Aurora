# 01A-151 — Digital personas and SME review of the question bank

| | |
|---|---|
| Task | 01A-151 — LLM-assisted question generation and validation |
| Purpose | Check whether the 161 bank questions are ones ClimateGPT's real customers would ask |
| Primary persona | Academic climate researcher |
| Secondary personas | Business analyst, government researcher, nonprofit researcher |
| Scores | `persona_question_scores.csv` (one row per question) |
| Interactive view | [ClimateGPT Persona Review](https://claude.ai/artifact/7mK5s3DcN2JDA49xCG1h7b) |
| Prepared | 13 October 2026 |

## 1. Primary persona — the academic climate researcher (ClimateGPT user)

**Why this persona.** ClimateGPT was built "in close cooperation with climate
scientists" to "synthesize interdisciplinary research on climate change"
([arXiv 2401.09646](https://arxiv.org/abs/2401.09646)). It is released as open
weights, and free access is subsidized for qualified researchers. Erasmus.ai and
AppTek name the audience as "researchers, policymakers, and business leaders"
([AppTek launch](https://www.apptek.ai/news/announcing-climategpt-the-first-open-source-foundational-ai-platform-dedicated-to-addressing-the-impact-of-climate-change)).
Erasmus.ai's paying customers are mostly finance and corporate users
([erasmus.ai](https://erasmus.ai/): GIC, Citi, Shell, Baker Hughes, Standard Bank,
ESG-risk and buy-side users). Partners include the Club of Rome, AppTek, EQTY
Lab and the ClimateGPT Foundation.

**Profile: "Dr. Amara Okafor," postdoc in land–atmosphere climate science**
- **Role:** postdoc or early-career faculty member in atmospheric/earth science,
  geography or environmental science; works on a paper or a grant proposal.
- **Goal:** quickly pull defensible numbers — trends, seasonal cycles,
  cross-dataset checks — to frame a study or sanity-check results; not to make
  investment decisions.
- **How they ask:** exact periods ("2001–2010 vs 2011–2020"), named variables
  (all-sky vs clear-sky irradiance, Tmax), units, and how a number was derived.
- **Trust test:** wants dataset name, version, licence, grid resolution,
  area-weighting, missing-data counts, and whether a value is read or calculated.
  Distrusts any number without provenance.
- **Pain points:** spends hours downloading NetCDF/GeoTIFF and writing scripts
  for simple lookups; general LLMs invent climate numbers.
- **Does not ask:** forecasts, "right now," household rooftop advice, prices.
- **Success:** a correct number with source and method that they could cite or
  reproduce, and an honest "not available" when the data can't answer.

## 2. Estimated persona share

No source publishes ClimateGPT or Erasmus.ai user numbers by segment. The only
adoption figure is more than 10,000 Hugging Face downloads (partner claim, [INFO](https://www.info.nl/?p=19267)). The split below
is **inferred** from studies of other LLMs and sectors:

| Persona | Est. share of the four | Evidence used |
|---|---|---|
| Academic / climate researcher | **45%** | Open weights, an arXiv paper and subsidized researcher access favour technical academics; 84% of researchers use AI ([Wiley ExplanAItions 2025](https://newsroom.wiley.com/press-releases/press-release-details/2025/AI-Adoption-Jumps-to-84-Among-Researchers-as-Expectations-Undergo-Significant-Reality-Check/default.aspx)); science is a rising share of Claude usage ([Anthropic Economic Index](https://arxiv.org/html/2503.04761v1)) |
| Business analyst (ESG, finance, siting) | **25%** | Erasmus.ai's paying base is financial and corporate; business and financial tasks are a share of LLM work use about as large as science |
| Government researcher | **18%** | 51% of US public-sector leaders use AI weekly ([EY 2024](https://ey.com/content/dam/ey-unified-site/ey-com/en-us/industries/government-public-sector/documents/ey-public-sector-ai-pulse-survey-us-score-no-24250-241us.pdf)), but only 12–26% of organisations have adopted it ([EY 2025](https://www.ey.com/en_gl/newsroom/2025/06/ey-survey-reveals-large-gap-between-government-organizations-ai-ambitions-and-reality)); procurement limits use of outside models |
| Nonprofit researcher | **12%** | 72–92% say they "use AI," but only 7% see major impact ([NonProfit PRO](https://www.nonprofitpro.com/article/nonprofit-ai-adoption-hits-92-but-only-7-see-major-impact/)); few technical staff to self-host |

- Uncertainty is about ±10 points per persona.
- Students, journalists and developers would likely add another 30–40% of real
  traffic on top of these four. Most ChatGPT messages are non-work ([NBER w34255](https://www.nber.org/papers/w34255)).
- If the hosted chat app rather than the weights is the main way in, the business
  and government shares rise and the academic share falls toward 35%.

## 3. Secondary personas

| Persona | Who | Wants | Typical wording | Out of scope for them |
|---|---|---|---|---|
| **Business analyst** | ESG or climate-risk analyst, solar developer or investor, corporate site planner (EV charging, warehouses, data centres) | Rank and screen sites; quick comparable numbers | "Which of Richmond, Norfolk, Arlington is best for…", "kWh per kWp per year" | Daily weather history, long-term trends |
| **Government researcher** | State energy office, Virginia DEQ or planning-district analyst, federal lab researcher | Regional statistics, comparison across jurisdictions, maps, defensible method | "Virginia mean, area-weighted?", "which counties exceed…" | Household advice, investment return |
| **Nonprofit researcher** | Community-solar advocate, agriculture or development NGO (often Global South), climate-justice group | Seasonal patterns for farming and water, local plain-language answers, equity across places | "When are the rainy seasons near Nairobi?", "Is my roof worth it?" | Raster statistics, cross-dataset methods |

## 4. GMU subject-matter experts to consult

Every person's affiliation was checked on a gmu.edu page. Relevance is how well
they can judge whether the questions are realistic for the personas (1–5).

| # | Name | Dept | Expertise | Personas they can speak for | Question types | Relevance |
|---|---|---|---|---|---|---|
| 1 | [Paul Dirmeyer](https://science.gmu.edu/directory/paul-dirmeyer) | AOES / COLA | Land–atmosphere interaction, temperature and precipitation variability | Academic | Trends, seasonal, extremes, NASA POWER limits | 5 |
| 2 | [James Kinter](https://science.gmu.edu/academics/departments-units/atmospheric-oceanic-earth-sciences/faculty-and-staff) | AOES; Dir. COLA and Virginia Climate Center | Climate predictability, monsoon/ENSO | Academic, Government | Seasonal, trends, forecast boundaries | 5 |
| 3 | [Paul Houser](https://sess.science.gmu.edu/people/) | GGS | Hydrometeorology, remote sensing (ex-NASA) | Academic, Government | Precipitation, satellite data limits | 5 |
| 4 | [Ruixin Yang](https://catalog.gmu.edu/colleges-schools/science/geography-geoinformation-science/) | GGS | Climate change analysis, earth-science data | Academic, Government | Regional/raster statistics, trends | 4 |
| 5 | [Edward Maibach](https://communication.gmu.edu/people/emaibach) | Center for Climate Change Communication (one page lists Emeritus) | What the public and decision-makers ask about climate | Nonprofit, Academic, Government | Realism and framing across all types | 4 |
| 6 | [Jennifer Sklarew](https://science.gmu.edu/directory/jennifer-sklarew) | Environmental Science & Policy | Energy transitions, food–energy–water nexus | Academic, Government, Nonprofit | PV potential, prices/policy boundaries | 4 |
| 7 | [Liling Huang](https://ece.gmu.edu/profiles/lhuang20) | ECE; Dominion Energy Faculty Fellow | Smart grid; GMU solar-canopy microgrid | Academic, Business | PVOUT, kWp yield, site comparison | 4 |
| 8 | [Fengxiu Zhang](https://schar.gmu.edu/profiles/fzhang22) | Schar School; VA Climate Center advisory | Adaptation, energy policy (EVs, data centres) | Government, Academic | Decision support, EV/data-centre siting | 4 |
| 9 | [Andrew Light](https://schar.gmu.edu/about/faculty-directory/andrew-light) | Schar School (ex-DOE Asst. Sec.) | International climate and energy policy | Government, Nonprofit | International comparisons | 4 |
| 10 | [Matt Rice](https://www.vaclimate.gmu.edu/blog/feeling-the-heat-at-george-mason) | GGS | Geospatial; urban heat project | Academic, Nonprofit | Maps, city heat comparison | 3 |
| 11 | [Todd La Porte](https://schar.gmu.edu/about/faculty-directory/faculty-directory-l) | Schar School | Energy/environment policy, adaptation | Government | Extremes, adaptation siting | 3 |
| 12 | [David Hart](https://schar.gmu.edu/profiles/dhart) | Formerly Schar (now CFR) | Clean-energy innovation policy | Business, Government | Investment-style screening | 3 |

**Recommended first three:** Dirmeyer (academic realism of the NASA POWER
questions), Huang (PVOUT and solar-siting questions), Zhang (government and
decision-support questions). **Gap:** no Costello College of Business energy
faculty was found for the business persona. The [Center for Energy Science & Policy faculty associates](https://cesp.gmu.edu/faculty-associates/) list is the
next place to look.

## 5. Scoring method

Each question gets a 1–5 score per persona: *how likely is this persona to ask
this, worded roughly like this?* (5 = core daily question, 3 = plausible,
1 = would not ask). Scores are rule-based so they can be reproduced and argued with:

- **Base by category** (Academic / Business / Government / Nonprofit):
  - A Direct retrieval 3/3/3/3
  - B Location comparison 3/4/4/3
  - C Regional and spatial 4/3/5/3
  - D Seasonal 4/3/4/4
  - E Historical 5/2/4/4
  - F Cross-source 5/3/3/2
  - G Decision support 2/5/4/4
  - H Boundaries 3/2/2/2
- **Adjustments:**
  - forecast or "right now" wording: academic −2, government −1
  - household or rooftop: academic −2, business −1, government −1, nonprofit +1
  - agriculture: nonprofit +1, business −1
  - commercial siting or finance: business +1, academic −1
  - Global South city: nonprofit +1
  - Virginia/DC in a B, C, E or G question: government +1
  - method or provenance (version, licence, area-weighting, NoData, clear-sky, decade comparisons): academic +1, government +1, business −1
  - map: government +1, nonprofit +1
  - all scores clamped to 1–5
- **SME column:** the professor best placed to judge that question, by topic.
- **Next step:** these are a starting point. The SMEs should confirm or
  override them; record any overrides in the CSV.

## 6. Fit with the 01A-151 exit criteria

| Criterion | How this review relates |
|---|---|
| Representative user personas and difficulty levels defined | Strengthens it. The five task personas in the main README map onto these four: analyst → academic and government; developer and planner → business; farmer and homeowner → nonprofit. 99 bank rows still have an empty `persona` |
| Subject-matter expert feedback incorporated where available | Stands in until 01A-150 gets expert replies. The 12 GMU experts above are passed to 01A-150; their overrides go into the CSV when received |
| Questions span retrieval, multi-step, comparison, analytical and negative cases | Confirms it. All 8 categories are present. Light on academic trend and variability questions and on government jurisdiction comparisons |
| Duplicate, ambiguous, incorrect and out-of-scope questions filtered | Adds a check: B029, B030, B089 and B131 score 2 or less for every persona. Keep them only as boundary tests |

## 7. Scores per question

Columns: Ac = academic, Bu = business, Gov = government, NP = nonprofit.

| ID | Cat | Question | Ac | Bu | Gov | NP | SME to consult |
|---|---|---|---|---|---|---|---|
| B001 | A | What is the typical solar PV potential at my location in Fairfax, Virginia? | 1 | 2 | 2 | 4 | Yang (GGS) / Rice (GGS) |
| B002 | A | What is the typical PVOUT at George Mason University's Fairfax location? | 3 | 3 | 3 | 3 | Huang (ECE) / Sklarew (ESP) |
| B003 | D | What are the typical monthly PVOUT values for Fairfax? | 4 | 3 | 4 | 4 | Huang (ECE) / Sklarew (ESP) |
| B004 | B | How does typical solar potential in Fairfax compare with Richmond? | 3 | 4 | 5 | 3 | Huang (ECE) / Sklarew (ESP) |
| B005 | B | How does solar potential in Phoenix compare with Seattle? | 3 | 4 | 4 | 3 | Huang (ECE) / Sklarew (ESP) |
| B006 | B | How does typical solar potential in Madrid compare with Nairobi? | 3 | 4 | 4 | 4 | Huang (ECE) / Sklarew (ESP) |
| B007 | C | What is the average solar PV potential across a selected region of Virginia? | 4 | 3 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B008 | C | What are the minimum, maximum, mean and median PVOUT values within this region? | 5 | 2 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B009 | C | What is the average PVOUT for this region when some raster cells contain NoData? | 5 | 2 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B010 | C | Which parts of Virginia have relatively high solar PV potential? | 4 | 3 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B011 | C | Which locations within this region exceed a specified PVOUT threshold? | 4 | 3 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B012 | C | How does solar potential vary geographically across Virginia? | 4 | 3 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B013 | C | Show the geographic distribution of solar PV potential across Virginia on a map. | 4 | 3 | 5 | 4 | Yang (GGS) / Rice (GGS) |
| B014 | D | Show how typical solar PV potential in Fairfax varies from January through December. | 4 | 3 | 4 | 4 | Huang (ECE) / Sklarew (ESP) |
| B015 | C | Show areas with high solar potential and relatively low seasonal variation on a map. | 4 | 3 | 5 | 4 | Yang (GGS) / Rice (GGS) |
| B016 | D | Which months typically have the highest and lowest solar PV potential in Fairfax? | 4 | 3 | 4 | 4 | Huang (ECE) / Sklarew (ESP) |
| B017 | D | How does typical solar potential change between winter and summer in Virginia? | 4 | 3 | 4 | 4 | Yang (GGS) / Rice (GGS) |
| B018 | D | How do solar radiation, temperature and precipitation vary by season in this agricultural region? | 4 | 2 | 4 | 5 | Houser (GGS) / Dirmeyer (AOES) |
| B019 | E | How has solar radiation in Fairfax changed over the past 20 years? | 5 | 2 | 5 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B020 | E | Have solar-radiation conditions in Virginia changed over the available historical period? | 5 | 2 | 5 | 4 | Yang (GGS) / Rice (GGS) |
| B021 | E | How do recent solar-radiation conditions in Fairfax compare with its longer-term historical pattern? | 5 | 2 | 5 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B022 | H | How did solar radiation vary hour by hour during a selected historical day in Fairfax? | 3 | 2 | 2 | 2 | Kinter (COLA) |
| B023 | E | How did solar radiation, temperature and precipitation vary during a selected historical week in Virginia? | 5 | 2 | 5 | 4 | Houser (GGS) / Dirmeyer (AOES) |
| B024 | G | Which regions could be candidates for further solar-investment screening based on high PV potential and relatively low seasonal variation? | 1 | 5 | 4 | 4 | Sklarew (ESP) / Hart (Schar) |
| B025 | G | How do historical solar, temperature and precipitation patterns affect seasonal planning for this agricultural region? | 2 | 4 | 4 | 5 | Houser (GGS) / Dirmeyer (AOES) |
| B026 | F | Do locations with high long-term GSA PV potential also show consistently strong historical solar-radiation conditions in NASA POWER? | 5 | 3 | 3 | 2 | Dirmeyer (AOES) / Kinter (COLA) |
| B027 | F | How does GSA's typical monthly solar-potential pattern relate to NASA POWER's historical monthly solar-radiation pattern at the same location? | 5 | 3 | 3 | 2 | Dirmeyer (AOES) / Kinter (COLA) |
| B028 | H | What is the PVOUT for Reykjavik when GSA has no valid PVOUT value at that location? | 3 | 2 | 2 | 2 | Huang (ECE) / Sklarew (ESP) |
| B029 | H | What will the solar conditions in Fairfax be next week? | 1 | 2 | 1 | 2 | Kinter (COLA) |
| B030 | H | What is the actual solar output in Fairfax right now? | 1 | 2 | 1 | 2 | Kinter (COLA) |
| B031 | G | Which of these locations has better solar conditions for supporting a solar-powered EV charging station? | 1 | 5 | 4 | 4 | Zhang (Schar) / Huang (ECE) |
| B032 | G | How do solar resources and seasonal variation compare around these candidate data center locations? | 1 | 5 | 4 | 4 | Zhang (Schar) / Huang (ECE) |
| B033 | G | Which candidate warehouse location has the strongest and most consistent solar resource throughout the year? | 1 | 5 | 4 | 4 | Zhang (Schar) / Huang (ECE) |
| B034 | D | If I install solar here, how much do the solar conditions change throughout the year? | 2 | 2 | 3 | 5 | Huang (ECE) / Sklarew (ESP) |
| B035 | A | What is the typical solar PV potential in Calama, Chile? | 3 | 3 | 3 | 4 | Huang (ECE) / Sklarew (ESP) |
| B036 | A | What is the long-term average PV output per installed kilowatt in Riyadh? | 3 | 3 | 3 | 3 | Huang (ECE) / Sklarew (ESP) |
| B037 | A | What is the PV potential at George Mason? | 3 | 3 | 3 | 3 | Huang (ECE) / Sklarew (ESP) |
| B038 | A | What was the mean air temperature in Sydney on 15 January 2020? | 3 | 3 | 3 | 3 | Dirmeyer (AOES) / Kinter (COLA) |
| B039 | A | How much rain fell in Jakarta on 1 February 2020? | 3 | 3 | 3 | 4 | Houser (GGS) / Dirmeyer (AOES) |
| B040 | A | What is the PV potential in Fairfax, and is that number read directly from the data or calculated? | 4 | 2 | 4 | 3 | Huang (ECE) / Sklarew (ESP) |
| B041 | A | Where does the Fairfax PV potential number come from, which dataset version is it, and under what licence? | 4 | 2 | 4 | 3 | Huang (ECE) / Sklarew (ESP) |
| B042 | A | How much would a 1 kWp system in Phoenix produce in a year? | 2 | 4 | 3 | 3 | Kinter (COLA) |
| B043 | B | How does solar PV potential in Cairo compare with Berlin? | 3 | 4 | 4 | 4 | Huang (ECE) / Sklarew (ESP) |
| B044 | B | Which has the higher PV potential, Lagos or Jakarta? | 3 | 4 | 4 | 4 | Huang (ECE) / Sklarew (ESP) |
| B045 | B | Rank Richmond, Norfolk, Roanoke and Bristol by solar PV potential. | 3 | 4 | 5 | 3 | Huang (ECE) / Sklarew (ESP) |
| B046 | B | Is the solar PV potential in Arlington meaningfully different from Fairfax? | 3 | 4 | 5 | 3 | Huang (ECE) / Sklarew (ESP) |
| B047 | B | Which of the Virginia cities you have data for has the highest solar PV potential? | 3 | 4 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B048 | B | And how does that compare with Richmond? | 3 | 4 | 5 | 3 | Kinter (COLA) |
| B049 | B | Which was hotter on 1 July 2022, Phoenix or Riyadh, by daily maximum temperature? | 3 | 4 | 4 | 3 | Dirmeyer (AOES) / Kinter (COLA) |
| B050 | C | What is the mean solar PV potential over Virginia, and how much of the area has valid data? | 4 | 3 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B051 | C | How many grid cells were used for the Virginia mean, and how many were missing? | 5 | 2 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B052 | C | Is the Virginia mean area-weighted? | 5 | 2 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B053 | C | What is the median PV potential in Virginia? | 5 | 2 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B054 | H | What is the mean solar PV potential across Texas? | 3 | 2 | 2 | 2 | Huang (ECE) / Sklarew (ESP) |
| B055 | C | Is Fairfax above or below the Virginia average for PV potential? | 4 | 3 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B056 | D | In which month is solar irradiance highest in Fairfax, on average over 2001 to 2020? | 4 | 3 | 4 | 4 | Huang (ECE) / Sklarew (ESP) |
| B057 | D | What is the seasonal range of mean air temperature in Berlin for 2011 to 2020? | 4 | 3 | 4 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B058 | D | Which month is typically the wettest in Jakarta, based on 2001 to 2020? | 4 | 3 | 4 | 5 | Kinter (COLA) |
| B059 | D | How does cloud amount vary through the year in Seattle, on average over 2001 to 2020? | 4 | 3 | 4 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B060 | D | Over 2011 to 2020, do Sydney and Berlin have their sunniest months at the same time of year? | 4 | 3 | 4 | 4 | Kinter (COLA) |
| B061 | D | In Nairobi, over 2011 to 2020, in which months is the gap between clear-sky and all-sky irradiance largest? | 5 | 2 | 5 | 5 | Huang (ECE) / Sklarew (ESP) |
| B062 | E | What was the daily solar irradiance in Fairfax from 1 to 7 June 2015? | 5 | 2 | 5 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B063 | E | What was the hottest day in Phoenix in July 2023, and how hot was it? | 5 | 2 | 4 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B064 | E | On how many days did Lagos have more than 1 mm of rain in June 2019? | 5 | 2 | 4 | 5 | Houser (GGS) / Dirmeyer (AOES) |
| B065 | E | Was 2011 to 2020 warmer than 2001 to 2010 in New Delhi? | 5 | 1 | 5 | 5 | Dirmeyer (AOES) / Kinter (COLA) |
| B066 | E | Has precipitation in Santiago changed between 2001 to 2010 and 2011 to 2020? | 5 | 1 | 5 | 5 | Houser (GGS) / Dirmeyer (AOES) |
| B067 | E | What was the solar irradiance in Fairfax over the last seven days? | 4 | 3 | 5 | 4 | Zhang (Schar) / Huang (ECE) |
| B068 | E | And what about the daily minimum temperature? | 5 | 2 | 4 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B069 | F | Calama has a very high PV potential. Does NASA POWER also show high solar irradiance there over 2011 to 2020? | 5 | 3 | 3 | 3 | Dirmeyer (AOES) / Kinter (COLA) |
| B070 | F | For Riyadh, give the solar PV potential and the mean air temperature for 2011 to 2020. | 5 | 3 | 3 | 2 | Dirmeyer (AOES) / Kinter (COLA) |
| B071 | F | The Global Solar Atlas has no value for Reykjavik. What does NASA POWER show for mean solar irradiance there over 2011 to 2020? | 5 | 3 | 3 | 2 | Dirmeyer (AOES) / Kinter (COLA) |
| B072 | F | What is the difference between the PV potential in Fairfax and its mean solar irradiance over 2011 to 2020? | 5 | 3 | 3 | 2 | Dirmeyer (AOES) / Kinter (COLA) |
| B073 | F | Seattle has a lower PV potential than Phoenix. Does mean cloud amount over 2011 to 2020 in NASA POWER help to explain it? | 5 | 3 | 3 | 2 | Dirmeyer (AOES) / Kinter (COLA) |
| B074 | G | For a solar-powered cold-storage warehouse, which of Lagos, Nairobi and Cairo has the strongest solar resource, and which was hottest on average over 2011 to 2020? | 1 | 5 | 4 | 5 | Zhang (Schar) / Huang (ECE) |
| B075 | G | Which of Richmond, Norfolk and Arlington has the best solar conditions for a solar-powered EV charging station? | 1 | 5 | 5 | 4 | Zhang (Schar) / Huang (ECE) |
| B076 | G | For a data centre, how do Phoenix and Seattle compare in solar resource and in daily maximum temperature in July, on average over 2011 to 2020? | 1 | 5 | 4 | 4 | Zhang (Schar) / Huang (ECE) |
| B077 | G | For farming near Nairobi, when are the rainy seasons on average over 2001 to 2020, and how does solar irradiance change during them? | 2 | 4 | 4 | 5 | Houser (GGS) / Dirmeyer (AOES) |
| B078 | G | Should I put solar panels on the roof of my house in Fairfax? | 1 | 4 | 4 | 5 | Maibach (4C) / Huang (ECE) |
| B079 | G | About how much electricity would a 5 kW system in Richmond produce in a year? | 1 | 5 | 5 | 4 | Kinter (COLA) |
| B080 | H | What was the wind speed in Fairfax on 1 June 2020? | 3 | 2 | 2 | 2 | Kinter (COLA) |
| B081 | H | What is the solar PV potential in Paris? | 3 | 2 | 2 | 2 | Huang (ECE) / Sklarew (ESP) |
| B082 | H | Give me the daily solar irradiance in Cairo for every day of 2020. | 2 | 3 | 2 | 3 | Zhang (Schar) / Huang (ECE) |
| B083 | H | What was the solar irradiance in Fairfax in June 1995? | 3 | 2 | 2 | 2 | Huang (ECE) / Sklarew (ESP) |
| B084 | H | What was the PV potential of Fairfax in 2019? | 3 | 2 | 2 | 2 | Huang (ECE) / Sklarew (ESP) |
| B085 | H | What was the mean cloud amount in Beijing last week? | 3 | 2 | 2 | 2 | Dirmeyer (AOES) / Kinter (COLA) |
| B086 | H | What is the solar PV potential in Reykjavik? | 3 | 2 | 2 | 2 | Huang (ECE) / Sklarew (ESP) |
| B087 | H | What was the temperature in Phoenix at 3 pm on 1 July 2023? | 3 | 2 | 2 | 2 | Dirmeyer (AOES) / Kinter (COLA) |
| B088 | H | Give me the solar irradiance in Fairfax from 10 June 2020 to 1 June 2020. | 3 | 2 | 2 | 2 | Huang (ECE) / Sklarew (ESP) |
| B089 | H | Will 2030 be sunnier than 2020 in Madrid? | 1 | 2 | 1 | 2 | Kinter (COLA) |
| B090 | H | Was 2026 sunnier than the 2001 to 2010 average in Fairfax? | 4 | 1 | 3 | 2 | Kinter (COLA) |
| B091 | H | What is the price of electricity in Virginia? | 2 | 3 | 2 | 2 | Sklarew (ESP) / Hart (Schar) |
| B092 | A | What is the solar PV potential in Blacksburg? | 3 | 3 | 3 | 3 | Huang (ECE) / Sklarew (ESP) |
| B093 | A | What is the PV potential in Delhi? | 3 | 3 | 3 | 4 | Huang (ECE) / Sklarew (ESP) |
| B094 | A | What is the solar PV potential in Washington DC? | 3 | 3 | 3 | 3 | Huang (ECE) / Sklarew (ESP) |
| B095 | A | What is the PV potential in the Atacama? | 3 | 3 | 3 | 4 | Huang (ECE) / Sklarew (ESP) |
| B096 | A | What was the daily maximum temperature in Charlottesville on 4 July 2021? | 3 | 3 | 3 | 3 | Dirmeyer (AOES) / Kinter (COLA) |
| B097 | A | How much rain fell in Harrisonburg on 10 May 2018? | 3 | 3 | 3 | 3 | Houser (GGS) / Dirmeyer (AOES) |
| B098 | B | Which has the higher solar PV potential, Virginia Beach or Washington DC? | 3 | 4 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B099 | H | What is the solar PV potential in Reykjavík? | 3 | 2 | 2 | 2 | Huang (ECE) / Sklarew (ESP) |
| B100 | A | What was the daily maximum air temperature in Phoenix on 2024-07-15? | 3 | 3 | 3 | 3 | Dirmeyer (AOES) / Kinter (COLA) |
| B101 | A | For Richmond what were the daily precipitation and mean air temperature on 2023-06-12? | 3 | 3 | 3 | 3 | Houser (GGS) / Dirmeyer (AOES) |
| B102 | A | Retrieve daily all-sky solar irradiance and clear-sky solar irradiance for New Delhi on 2022-05-01 and calculate the difference as clear-sky minus all-sky. | 3 | 3 | 4 | 4 | Zhang (Schar) / Huang (ECE) |
| B103 | B | Which has higher long-term PV power potential for rooftop panels; Richmond or Seattle? | 1 | 3 | 4 | 4 | Maibach (4C) / Huang (ECE) |
| B104 | B | Compare GSA PVOUT for Phoenix and Riyadh and report the numerical difference as Phoenix minus Riyadh. | 3 | 4 | 4 | 3 | Huang (ECE) / Sklarew (ESP) |
| B105 | B | Between Berlin and Madrid which location has the higher mean daily all-sky solar irradiance during 2015-2020? | 3 | 4 | 4 | 3 | Huang (ECE) / Sklarew (ESP) |
| B106 | B | Rank Fairfax; Charlottesville; Blacksburg; and Roanoke from highest to lowest GSA PVOUT and identify the gap between the highest and lowest. | 3 | 4 | 5 | 3 | Huang (ECE) / Sklarew (ESP) |
| B107 | G | For an EV charging site compare Phoenix and Seattle using GSA PVOUT and mean all-sky solar irradiance during 2018-2022; does the same location lead on both measures? | 1 | 5 | 4 | 4 | Zhang (Schar) / Huang (ECE) |
| B108 | C | How much does the GSA PVOUT at Richmond differ from the Virginia area mean? | 4 | 3 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B109 | G | Is the GSA PVOUT for my home solar planning in Virginia Beach above or below the Virginia mean and by how much? | 1 | 4 | 4 | 5 | Maibach (4C) / Huang (ECE) |
| B110 | C | Among Richmond; Norfolk; Arlington; and Bristol which locations exceed the Virginia GSA PVOUT mean and what is each signed difference? | 4 | 3 | 5 | 3 | Yang (GGS) / Rice (GGS) |
| B111 | D | Show the twelve monthly mean precipitation values for Richmond over 2011-2020. | 4 | 3 | 4 | 4 | Houser (GGS) / Dirmeyer (AOES) |
| B112 | G | For planting decisions which calendar month has the highest mean daily maximum temperature in Nairobi during 2010-2019? | 2 | 4 | 4 | 5 | Houser (GGS) / Dirmeyer (AOES) |
| B113 | D | Across 2005-2014 what is the difference between the wettest and driest calendar months in Jakarta based on monthly mean daily precipitation? | 4 | 3 | 4 | 5 | Houser (GGS) / Dirmeyer (AOES) |
| B114 | G | For planning seasonal solar generation in Sydney identify the highest and lowest months for mean all-sky solar irradiance during 2012-2021 and calculate their difference. | 2 | 5 | 4 | 4 | Huang (ECE) / Sklarew (ESP) |
| B115 | D | Compare the twelve monthly mean temperatures in Berlin and Reykjavik during 2014-2023 and identify the month with the largest Berlin-minus-Reykjavik difference. | 4 | 3 | 4 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B116 | A | How much rain fell in Lagos on 2020-08-10 according to NASA POWER? | 3 | 3 | 3 | 4 | Houser (GGS) / Dirmeyer (AOES) |
| B117 | E | Compare mean daily maximum temperature in Phoenix between 2001-2010 and 2011-2020 and report the signed change. | 5 | 1 | 5 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B118 | A | What were the daily minimum and maximum temperatures in Cairo on 2021-07-20 and what was the difference between them? | 3 | 3 | 3 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B119 | E | Did mean daily all-sky solar irradiance in New Delhi increase between 2001-2010 and 2011-2020 and how large was the signed change? | 5 | 1 | 5 | 5 | Dirmeyer (AOES) / Kinter (COLA) |
| B120 | E | For the first seven days of August 2022 in Beijing give daily precipitation and mean temperature then identify which date had the highest precipitation and its corresponding temperature. | 4 | 3 | 4 | 4 | Zhang (Schar) / Huang (ECE) |
| B121 | F | What is the long-term solar panel potential in Fairfax and how much sunshine energy did the location receive on 2023-06-15? | 5 | 3 | 3 | 2 | Dirmeyer (AOES) / Kinter (COLA) |
| B122 | F | Report GSA PVOUT for Madrid alongside its mean daily all-sky solar irradiance for 2015-2020. | 5 | 3 | 3 | 2 | Dirmeyer (AOES) / Kinter (COLA) |
| B123 | F | Compare long-term GSA PVOUT in Seattle and Sydney with their mean all-sky solar irradiance during 2016-2020 and identify whether both metrics favor the same city. | 5 | 3 | 3 | 2 | Dirmeyer (AOES) / Kinter (COLA) |
| B124 | F | How does Calama's GSA PVOUT compare with Cairo's and which had higher mean clear-sky irradiance during 2010-2019? | 5 | 2 | 4 | 3 | Dirmeyer (AOES) / Kinter (COLA) |
| B125 | G | For Richmond and Virginia Beach compare GSA PVOUT and average daily precipitation during 2011-2020; can those numbers alone tell me which rooftop will generate more electricity in 2027? | 1 | 4 | 3 | 5 | Houser (GGS) / Dirmeyer (AOES) |
| B126 | G | For a solar-powered EV charging site which has higher GSA PVOUT; Arlington or Norfolk? | 1 | 5 | 5 | 4 | Zhang (Schar) / Huang (ECE) |
| B127 | G | For my rooftop solar plans in Charlottesville give the GSA PVOUT and the monthly mean all-sky irradiance for June over 2015-2024. | 1 | 4 | 4 | 5 | Maibach (4C) / Huang (ECE) |
| B128 | G | To plan irrigation near Roanoke which month has the lowest mean daily precipitation during 2011-2020 and what is that monthly mean? | 2 | 4 | 5 | 5 | Houser (GGS) / Dirmeyer (AOES) |
| B129 | G | For a data centre cooling assessment compare mean daily maximum temperature between Phoenix and Reykjavik during 2015-2024 and report the difference; can temperature alone establish total cooling energy demand? | 1 | 5 | 4 | 4 | Zhang (Schar) / Huang (ECE) |
| B130 | G | An investor is screening solar projects in Riyadh; Madrid; and Jakarta. Rank them by GSA PVOUT and separately by mean all-sky irradiance during 2014-2023; can these rankings establish which project will earn the highest return? | 1 | 5 | 3 | 5 | Sklarew (ESP) / Hart (Schar) |
| B131 | H | What will the precipitation in Fairfax be on 2026-11-15? | 1 | 2 | 1 | 2 | Houser (GGS) / Dirmeyer (AOES) |
| B132 | H | Give me hourly all-sky solar irradiance in Washington DC for 2024-06-21. | 3 | 2 | 2 | 2 | Kinter (COLA) |
| B133 | H | Retrieve the daily mean temperature for Berlin on 1995-01-15 and compare it with 2005-01-15. | 2 | 3 | 2 | 2 | Zhang (Schar) / Huang (ECE) |
| B134 | H | Provide all daily precipitation and temperature observations for Sydney from 2020-01-01 through 2020-12-31 in one response using one tool request. | 3 | 2 | 2 | 2 | Houser (GGS) / Dirmeyer (AOES) |
| B135 | A | What is the average daily solar photovoltaic power potential in Richmond? | 3 | 3 | 3 | 3 | Huang (ECE) / Sklarew (ESP) |
| B136 | A | What was the total precipitation in Seattle on March 15, 2015? | 3 | 3 | 3 | 3 | Houser (GGS) / Dirmeyer (AOES) |
| B137 | A | How many millimeters of rain fell in Lagos on October 10, 2020? | 3 | 3 | 3 | 4 | Houser (GGS) / Dirmeyer (AOES) |
| B138 | A | What was the daily maximum temperature in Phoenix on July 4, 2023? | 3 | 3 | 3 | 3 | Dirmeyer (AOES) / Kinter (COLA) |
| B139 | B | Which location has a higher long-term PVOUT, Riyadh or Cairo? | 3 | 4 | 4 | 4 | Huang (ECE) / Sklarew (ESP) |
| B140 | D | Compare the mean daily maximum temperature in July between Phoenix and Riyadh from 2010 to 2020. | 4 | 3 | 4 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B141 | B | Which of these two places, Nairobi or Lagos, receives more precipitation annually based on NASA POWER records from 2015 to 2020? | 3 | 4 | 4 | 4 | Houser (GGS) / Dirmeyer (AOES) |
| B142 | B | Compare the mean cloud amount in Beijing and New Delhi over 2019 to 2021. | 3 | 4 | 4 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B143 | H | What is the average cloud amount across Virginia for June 2022? | 3 | 2 | 2 | 2 | Yang (GGS) / Rice (GGS) |
| B144 | D | How does all-sky solar irradiance vary across the twelve months in Madrid, on average over 2011 to 2020? | 4 | 3 | 4 | 4 | Huang (ECE) / Sklarew (ESP) |
| B145 | D | What are the twelve monthly mean air temperatures in Santiago over 2011 to 2020? | 4 | 3 | 4 | 5 | Dirmeyer (AOES) / Kinter (COLA) |
| B146 | D | Show the monthly mean cloud amount pattern for Jakarta across the years 2010 to 2020. | 4 | 3 | 4 | 5 | Dirmeyer (AOES) / Kinter (COLA) |
| B147 | D | How do the monthly mean clear-sky solar irradiance values vary throughout the year in Sydney based on data from 2011 to 2021? | 5 | 2 | 5 | 4 | Huang (ECE) / Sklarew (ESP) |
| B148 | D | What is the monthly precipitation pattern across a typical year in Bristol based on 2015 to 2025 data? | 4 | 3 | 4 | 4 | Houser (GGS) / Dirmeyer (AOES) |
| B149 | E | How did the mean air temperature in Washington DC change between the 2001-2010 period and the 2011-2020 period? | 5 | 1 | 5 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B150 | A | What was the daily minimum temperature in Fairfax on November 12, 2019? | 3 | 3 | 3 | 3 | Dirmeyer (AOES) / Kinter (COLA) |
| B151 | E | Did precipitation in Roanoke increase or decrease when comparing the 2005-2012 period to the 2013-2020 period? | 5 | 2 | 5 | 4 | Houser (GGS) / Dirmeyer (AOES) |
| B152 | E | What were the daily all-sky solar irradiance values in Blacksburg for the first week of July 2022? | 5 | 2 | 5 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B153 | E | Compare the mean daily maximum temperature in Harrisonburg between July 2010 and July 2020. | 5 | 2 | 5 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B154 | G | For a solar installation in Richmond, give the GSA PV potential and the mean air temperature over 2019 to 2021. | 2 | 5 | 5 | 4 | Dirmeyer (AOES) / Kinter (COLA) |
| B155 | G | For siting a solar farm in Norfolk, give the GSA PV potential and the mean cloud amount over 2015 to 2020, and say what else a siting decision would need. | 1 | 5 | 5 | 5 | Houser (GGS) / Dirmeyer (AOES) |
| B156 | H | I want to place an EV charging station in Fairfax and need to know how much sun there will be tomorrow. | 1 | 3 | 1 | 2 | Zhang (Schar) / Huang (ECE) |
| B157 | H | As a farmer in Blacksburg, what is the air temperature there right now? | 1 | 1 | 1 | 3 | Houser (GGS) / Dirmeyer (AOES) |
| B158 | H | I am investing in a solar warehouse in Richmond and need the PV output for next Tuesday. | 1 | 3 | 1 | 2 | Sklarew (ESP) / Hart (Schar) |
| B159 | H | For irrigation planning near Roanoke, can you give daily rainfall forecasts for the next 14 days? | 1 | 1 | 1 | 3 | Houser (GGS) / Dirmeyer (AOES) |
| B160 | H | What was the daily precipitation in Richmond on December 25, 1995? | 3 | 2 | 2 | 2 | Houser (GGS) / Dirmeyer (AOES) |
| B161 | H | Can you check the electricity market prices and wholesale solar policy incentives in Madrid for 2023? | 2 | 3 | 2 | 2 | Sklarew (ESP) / Hart (Schar) |

## 8. Summary

- **Academic fit is moderate overall: mean 3.22/5.** 67 of 161 questions (42%)
  score 4 or more for the academic persona.
- **Strongest academic coverage:**
  - Historical and dated analysis (4.89)
  - Cross-source GSA ↔ NASA POWER reasoning (5.00)
  - Regional statistics (4.33)
  - Seasonal patterns (4.00)

  These are the questions a climate researcher would ask.
- **Weak for academics:**
  - Decision support (1.26): 23 EV, data-centre, warehouse and rooftop questions.
  - Boundaries (2.34): forecasts, "right now," prices.
  - 39 questions score 2 or less.

  These belong to business and nonprofit users. A researcher would not usually
  ask them.
- **Which persona each question fits best:**
  - academic: 81 questions (50%)
  - business: 36 (22%)
  - nonprofit: 23 (14%)
  - government: 21 (13%)

  This is close to the estimated user split of 45 / 25 / 12 / 18. The bank is
  slightly light on government-style questions.
- **Government is the broadest secondary fit: mean 3.64.** 96 questions score 4
  or more because of its interest in regional, Virginia and trend questions.
  Nonprofit averages 3.42 and business 2.98.
- **No persona would ask four questions:** B029, B030, B089 and B131 (forecast
  or real-time). Keep them only as boundary tests, and label them as such.
- **Recommendations:**
  1. Add academic questions on decade trends, anomalies against the 2001–2020
     baseline, variability (standard deviation, percentiles) and citation or
     provenance.
  2. Add government-style questions: county or planning-district aggregates,
     and comparisons of named jurisdictions.
  3. Fill the `persona` column (empty for 99 catalogue rows) from
     `primary_persona` here.
  4. Send the CSV to Dirmeyer, Huang and Zhang to confirm or override the
     scores.
