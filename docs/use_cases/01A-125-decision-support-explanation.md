# 01A-125: Multi-Source Decision-Support Explanation

Prepared for the next Erasmus.ai partner presentation. It shows, for one
EV-charging and one warehouse question, which parts of an answer come from the
climate data, which are calculated, which are interpretation, and which need
data that no climate source provides.

Use cases: [01A-123 EV charging](01A-123-ev-charging-use-case.md),
[01A-124 warehouse](01A-124-warehouse-use-case.md). Component-level
tool evidence for the same places: 01A-129 (`docs/mcp/01A-129-retrieval-analysis-decision-boundary.md`, pending merge).

## The four stages

| Stage | What it is | Rule |
|---|---|---|
| **Retrieval** | A value read from Global Solar Atlas (GSA) or NASA POWER by an MCP tool | Returned unchanged, with unit, period and source |
| **Calculation** | Arithmetic by Team Aurora with a stated formula | Only on values from **one** source; GSA PVOUT and NASA irradiance are never combined |
| **Interpretation** | What the evidence means and does not mean, in words | Adds no new numbers |
| **External data requirement** | An input that no climate source provides | Must come from the user, the site owner or another dataset |

```mermaid
flowchart LR
    Q["Decision question"] --> R1["RETRIEVAL<br/>GSA PV power potential<br/>(kWh/kWp/day, long-term)"]
    Q --> R2["RETRIEVAL<br/>NASA POWER monthly sunlight<br/>(kWh/m²/day, 2015–2024)"]
    R1 --> C1["CALCULATION<br/>GSA only: capacity × PVOUT,<br/>place A minus place B"]
    R2 --> C2["CALCULATION<br/>NASA only: seasonal range,<br/>winter vs annual"]
    C1 --> I["INTERPRETATION<br/>Solar-resource screening"]
    C2 --> I
    X["EXTERNAL DATA<br/>demand · grid · land · cost<br/>roof · permits · logistics"] --> D
    I --> D{"Site decision"}
    D -.- N["Not made from climate data alone"]
```

Values below come from the GSA records served by the MCP server (dataset
`gsa-v2.2.68-2026-05-06`) and from NASA POWER monthly values for 2015–2024
retained in `docs/analysis/evidence/01A-127_inputs/`. The NASA monthly summary
tool (ADR-0003 tool 6) is being added in 01A-128; until it is merged, the NASA
monthly figures here come from that retained evidence, not from an MCP call.

## Example 1: EV charging (Fairfax, VA)

> *"Could a 100 kWp solar canopy at GMU Fairfax cover the daily charging of our
> 10 campus EVs, which use about 30 kWh each per day? Would it still work in
> winter?"*

This needs more than one information step: a solar value, a calculation with
the user's numbers, a seasonal check from a second source, and inputs that no
climate source has.

| # | Stage | Step | Result |
|---|---|---|---|
| 1 | Retrieval | GSA PV power potential at `Fairfax, VA (GMU)` (tool 1) | **4.01 kWh/kWp/day**, long-term average for a reference 1 kWp fixed, optimally tilted system |
| 2 | External data requirement | Canopy size and charging demand | Given by the user: 100 kWp; 10 EVs × 30 kWh = **300 kWh/day**. Not climate data and not checked |
| 3 | Calculation | 100 kWp × 4.01 kWh/kWp/day | **≈ 401 kWh/day** long-term average (≈ 146,000 kWh/year as a conversion) |
| 4 | Interpretation | Compare step 3 with step 2 | On a long-term **average** day the canopy's potential exceeds the stated demand. It is a reference-system potential, not the output of this canopy |
| 5 | Retrieval | NASA POWER monthly all-sky sunlight, Fairfax grid cell, 2015–2024 | June **6.27**, December **1.89**, annual mean **4.14 kWh/m²/day** |
| 6 | Calculation | NASA only: December ÷ annual mean | December sunlight is **≈ 46 %** of the annual average at that grid cell |
| 7 | Interpretation | What step 6 means for step 3 | Winter output will be well below the 401 kWh/day average and could fall below the 300 kWh/day demand; this evidence cannot say by how much. NASA irradiance is a different quantity from GSA PVOUT, so 401 × 46 % is **not** a valid estimate |
| 8 | Retrieval | GSA monthly PV power potential | **Unsupported** (`temporal_not_available`): not processed yet. This is the evidence that would size the winter shortfall in kWh |
| 9 | External data requirement | Inputs a feasibility decision needs | Shading and orientation of the canopy, system losses, charging schedule, battery storage, grid connection and capacity, land and permits, costs (see table below) |

**Conclusion the evidence supports:** the Fairfax solar resource is enough to
make a 100 kWp canopy worth studying for this demand on average, with a
likely winter gap. **It does not support:** "build it", the size of the winter
gap, or whether the grid can cover it.

## Example 2: Warehouse (Fairfax vs Richmond, VA)

> *"We are choosing between Fairfax and Richmond for a new warehouse with
> rooftop solar. Which site should we pick?"*

| # | Stage | Step | Result |
|---|---|---|---|
| 1 | Retrieval | GSA PV power potential at both places (tool 5 returns both records) | Richmond **4.136**, Fairfax **4.010 kWh/kWp/day** |
| 2 | Calculation | Richmond minus Fairfax (tool 5) | **+0.126 kWh/kWp/day**, 3.14 % of Fairfax: **within** the project's 5 % "about the same" threshold |
| 3 | Retrieval | NASA POWER monthly all-sky sunlight, 2015–2024 | Richmond 2.05–6.40, Fairfax 1.89–6.27 kWh/m²/day; both lowest in December and highest in June |
| 4 | Calculation | NASA only: seasonal range (highest minus lowest month) | Richmond **4.35**, Fairfax **4.38 kWh/m²/day**: almost the same seasonal pattern |
| 5 | Retrieval | GSA monthly PV power potential (for the monthly spread in 01A-124) | **Unsupported**: not processed yet |
| 6 | Interpretation | Steps 1–4 together | Richmond is marginally sunnier, but the difference is inside the project threshold and the seasonal patterns match. **The climate evidence does not separate the two sites** |
| 7 | External data requirement | What would separate them | Roof area and structure, warehouse load profile, grid capacity and interconnection, land or lease cost, transport access, zoning and permits, construction and operating costs |

**Conclusion the evidence supports:** both sites have a similar, moderate
solar resource for rooftop PV. **It does not support:** choosing either site;
that decision depends almost entirely on the inputs in step 7.

## Missing inputs for a final decision

| Input | EV charging | Warehouse | Why climate data cannot supply it |
|---|---|---|---|
| Energy demand | Vehicles, kWh per vehicle, charging times | Load profile, peak demand | Depends on the operation, not the weather |
| Grid | Connection point, capacity, upgrade cost | Interconnection limits, reliability | Utility data |
| Land / roof | Canopy area, parking layout, ownership | Roof area, slope, structural capacity, shading | Site survey |
| System design | kWp, tilt, losses, storage | kWp, tilt, losses, storage | Engineering choice; GSA assumes a reference system |
| Cost | Equipment, installation, electricity tariff | Construction, PV, operation, land or lease | Market and contract data |
| Rules | Permits, land use | Zoning, permits, environmental limits | Local authority |
| Operations | Charging schedule | Logistics and transport access | Business requirement |
| Seasonal PV output | GSA monthly PVOUT (not processed yet) | GSA monthly PVOUT (not processed yet) | Available from GSA, not yet in the pipeline |

## Why the climate evidence does not justify a final site recommendation

1. **It describes the resource, not the project.** GSA PVOUT is the potential
   of a reference 1 kWp system; NASA POWER is sunlight and weather averaged
   over a grid cell tens of kilometres to about 100 km wide. Neither describes a specific roof, canopy or load.
2. **It covers one of many decision factors.** Demand, grid, land, cost and
   rules usually decide a site. None of them is in the climate data.
3. **Differences can be smaller than the evidence can resolve.** Fairfax and
   Richmond differ by 3 %, inside the 5 % threshold. In NASA POWER, Fairfax and
   Arlington fall in the same solar grid cell and get identical values.
4. **Long-term averages hide the hard months.** The EV example meets demand on
   an average day but may not on a December day, and the GSA monthly values that
   would size the gap are not processed yet.
5. **The two sources cannot be blended.** PV potential (kWh/kWp/day) and
   sunlight (kWh/m²/day) are different quantities; a combined score would have
   no defined meaning.

ClimateGPT's correct role is therefore **solar-resource screening**: give the
values with units and periods, show the calculation, say what the evidence
cannot decide, and list the inputs still needed.

## For the partner presentation

**Slide: "What the climate data can and cannot decide"**

| | Retrieval | Calculation | Interpretation | Still needed |
|---|---|---|---|---|
| **EV canopy, Fairfax** | GSA 4.01 kWh/kWp/day; NASA Dec 1.89 vs mean 4.14 kWh/m²/day | 100 kWp × 4.01 ≈ 401 kWh/day vs 300 kWh/day demand | Covers demand on an average day; may not in winter | Shading, storage, grid, cost, permits; GSA monthly |
| **Warehouse, Fairfax vs Richmond** | GSA 4.010 vs 4.136 kWh/kWp/day; NASA seasonal ranges 4.38 vs 4.35 | Difference 0.126 (3.1 %), within 5 % | Climate data does not separate the sites | Roof, load, grid, land, logistics, cost |


## Sources

| Value | Where it comes from |
|---|---|
| GSA PVOUT Fairfax 4.010, Richmond 4.136 kWh/kWp/day | MCP tools 1 and 5; `tests/fixtures/mcp/gsa_pvout_records_snapshot.json` |
| Richmond minus Fairfax 0.126, 3.14 %, within threshold | MCP tool 5 (`compare_records`), also in 01A-129 evidence |
| NASA POWER monthly all-sky irradiance 2015–2024 | `docs/analysis/evidence/01A-127_inputs/repo_seasonal_cycle_reference_8_places.csv` |
| Fairfax and Arlington share a NASA solar grid cell | `docs/eda/nasa_power/tables/place_means_daily_2015_2024.csv` (identical ALLSKY values) |
| 5 % comparison threshold | `src/mcp/gsa_comparison.py`; ADR-0003 tool 5 |
| PVOUT definition | `docs/limitations/gsa_pvout_limitations.md` |
| Demand 300 kWh/day, canopy 100 kWp | Example user inputs, not data |
