# Worldwide place coverage for ClimateGPT: place codes and scaling

YouTrack 01A-230: Adopt a Standard Place-Code Convention (ISO 3166 and
GeoNames) So Cities and Countries Are Never Mixed Up.
Author: John Matthew Kope, Team Aurora (GMU DAEN 690). Date: 10 November 2026.
Verifier: Bhuvan Damarla (YouTrack `bdamarla`, GitHub `Bdamarla26`);
independent verification not yet done.

Status: the codes for the current 26 places are built, and the tools can
use them behind a setting that is off by default (this pull request).
Everything from "Summary" to "Open questions" is a plan for the ClimateGPT
team and is not built. Its figures were checked against the live sources on
10 and 11 November 2026; "Verification of the figures" lists each one and
what could not be checked.

Decision (also at the top of `place-code-convention.md`): codes are not
needed for the delivered 26 places, which answer correctly with their
labels; they are built here for worldwide use, behind a setting that is off
by default.

## What this pull request does

- Stores standard codes for all 26 prepared places in
  `data/processed/pilot_locations.csv`, and the countries and subdivisions
  they lie in (`data/processed/place_areas.csv`).
- Builds them with one script from downloaded GeoNames files and `pycountry`,
  with a manifest of sources and checksums.
- Copies them into the `places` table of the SQLite store (this pull
  request is stacked on pull request 137; the store builder fills the code
  columns of every store it builds, and no lookup reads them).
- Adds a setting, `TEAM_AURORA_PLACE_CODES=on`, that makes the tools accept
  a place ID, the old label or a common name. It is **off by default**.
- Proves by test that with the setting off the tool list, schemas,
  descriptions and results are byte for byte what `main` gives.

## The setting `TEAM_AURORA_PLACE_CODES`

**Off (the default, and any value other than `on`).** Nothing changes.

- The tools accept only the 26 labels, as before. A code sent as a place
  (`geonames:3117735`, `ESP`) is rejected, as before.
- The server does not load the codes or the resolver module.
- `tests/unit/test_place_codes_switch.py` and
  `tests/unit/test_place_codes_no_effect.py` compare this branch with a file
  written on `main` (`tests/fixtures/mcp/place_codes_outputs_main.json`): the
  full tool list with schemas and descriptions, the NASA POWER place list,
  and the results of 47 calls covering all seven tools and all 26 labels.
  All must be byte-identical, for the setting unset and for `off`, `0`,
  `false`, `no`, `1`, `yes` and an empty value. Turning the setting on and
  off again in one process also leaves the output unchanged.
- `docs/limitations/evidence/pilot-places.csv` (the GSA roster) is untouched.
  Its SHA-256 is recorded in five 01A-78 evidence files, so the codes were
  added only to the other copy of the list.

**On.** A place argument of the five tools that take one may be:

| Form | Example | Result |
|---|---|---|
| Place ID | `geonames:3117735` | Madrid, Spain |
| The label, as before | `Madrid, Spain` | Madrid, Spain |
| The city alone | `Nairobi`, `Reykjavík`, `Seattle` | the one prepared place of that name, when no area and no other town of 1,000+ people has the same name |
| The city with its state, subdivision or country, by name or code | `Fairfax, Virginia`, `Fairfax, US-VA`, `Madrid, ES-MD`, `Richmond VA` | that place, unless that region also holds another town or a subdivision of the name (`Bristol, US`, `Madrid, ESP`) |
| A reviewed alias (`config/place_aliases.csv`) | `Peking`, `GMU`, `Washington D.C.` | Beijing, Fairfax, Washington |

The name is resolved to the label and the tool then runs exactly as it does
for the label, so the result is byte-identical to the label's result.
Anything that does not name exactly one prepared place returns an error with
`reason: invalid_parameter`, no value, and a `place_error` that lists the
matches. Nothing is picked silently:

| Case | Example | `place_error.kind` | What is listed |
|---|---|---|---|
| Several places fit | `Washington` (the city in DC, or the state that holds Seattle) | `ambiguous` | each match with its `place_id`, kind, country and subdivision |
| A country or subdivision | `Spain`, `ESP`, `Virginia`, `US-VA` | `area_not_a_place` | the area and the prepared places inside it |
| Not known | `Atlantis`, `geonames:999`, `Madrid, Germany` | `unknown` | cities of that name, if any; never another place's data |

Rules worth knowing:

- A country or subdivision is never answered with a city inside it. The
  tools return values for points.
- A city and any area of the same name are ambiguous, even when the area
  holds the city: `Madrid` may be the city or the region of Madrid, and
  `Washington` the city in DC or the state. Both are listed and neither is
  chosen. The same holds with only the country: `Madrid, ESP` is the city
  or the region, both in Spain. The label `Madrid, Spain`, `Madrid, ES-MD`
  (the city inside the region) or `geonames:3117735` name the city. The
  prepared cities this affects are Madrid, Lagos, Cairo, Beijing, Jakarta,
  Washington and Berlin. Areas are known by their GeoNames name and by their
  ISO 3166-2 name from the reviewed crosswalk, so `Berlin, DEU` is the city
  or the state of Berlin (GeoNames writes "State of Berlin").
- A city name that another town elsewhere also has is ambiguous on its own.
  Campaign 1 question B190 asked about Bristol, UK; a bare `Bristol` must not
  get the data of Bristol, VA. `data/processed/place_name_clashes.csv` lists
  every town of 1,000 or more people in GeoNames `cities1000` with a prepared
  city's name (116 towns; written by
  `scripts/data/build_place_name_clashes.py`, provenance in
  `docs/provenance/place_name_clashes_manifest.json`). They are listed in the
  error with `kind: not_prepared` and a `geonames_id`, and no data. Bare
  names refused this way: Arlington, Berlin, Blacksburg, Bristol, Cairo,
  Fairfax, Lagos, Madrid, Norfolk, Phoenix, Richmond, Roanoke, Santiago,
  Sydney and Washington. A state or country that holds only our town still
  resolves (`Bristol, VA`, `Sydney, Australia`, `Berlin, Germany`); one that
  holds another town of that name does not (`Bristol, US`, `Richmond, USA`).
  A region the resolver does not know (`Bristol, England`) is `unknown`.
- In `X, Y`, X must lie inside Y. `Madrid, Madrid` is therefore the city:
  the region of Madrid is not inside itself, and no other town called
  Madrid lies in that region.
- Every word counts. Text in brackets must agree with the place: `Madrid
  (ESP)` is still the city or the region, `Fairfax (GMU)` resolves, `Madrid (Germany)` and `Fairfax, VA
  (not GMU)` are refused. `North Madrid`, `Madrid, Spain, Germany` and
  `Madrid 德国` are unknown. A bracket can also choose between matches:
  `Washington (DC)` is the city; `Washington (Germany)` is unknown. A name
  with a symbol that cannot be read (a flag emoji, `≠`) is refused.
- The same rules were tested on an invented list with Paris (France, Texas,
  Tennessee), Springfield, Georgia (the country, the state and a town),
  Singapore, Luxembourg, Mexico and Mexico City
  (`tests/unit/test_place_resolver.py`).
- Of the eleven name forms rejected on 13 and 14 October (01A-152 finding
  8), five resolve: `Fairfax, Virginia`, `George Mason University, Fairfax`,
  `Nairobi`, `Reykjavik`, `Virginia Beach`. `Fairfax`, `Richmond`,
  `Norfolk`, `Arlington`, `Bristol` and `Madrid` return `ambiguous`, with our
  place listed first, so the model can retry with its `place_id`.

What the model sees when on: only the `place` and `places` arguments change.
The list of 26 allowed labels is removed from those five schemas and the
description says what is accepted. Tool descriptions and every other
argument are unchanged, and the discovery tool still lists the labels.

Schema size, counted on the Aurora VM with the pinned model tokenizer
(`scripts/data/place_codes_schema_tokens.py`; full report in
`docs/evaluation/archive/place-code-convention/schema-tokens-vm.json`):

| | Setting off | Setting on | Difference |
|---|---|---|---|
| Tokens of the seven tool schemas | 4,785 | 3,959 | 826 fewer (17 %) |
| Tokens of a whole request with a one-word question | 5,004 | 4,178 | 826 fewer |
| Characters of the tool JSON | 17,980 | 15,334 | 2,646 fewer |

Each of the four one-place tools is about 158 tokens shorter and the
two-place comparison tool 190 shorter; the other two tools are unchanged.

Not measured: whether the model answers better with the setting on. That
needs live model runs, after Campaign 2. With the list of labels gone from
the schemas, the model learns the prepared places from the discovery tool or
from an error, which may cost a call; this is the trade-off to measure.

## Summary

Today the Team Aurora MCP server answers solar and climate questions for 26
prepared places. ClimateGPT's users ask about any place in the world, often
at fine detail: a district, a town, a named site, or a coordinate. This
document describes how to extend the server so that ClimateGPT can resolve
**every country, region and named place in the world** to an exact location
and return data at the **finest resolution each data source provides**,
without growing the prompt and without mixing up places that share a name.

The design has four layers:

1. **A world gazetteer**: every country, subdivision and populated place,
   with standard codes (ISO 3166, GeoNames) and alternate names in many
   languages.
2. **A place-resolution tool**: the model searches for a place and gets back
   a short ranked list with stable IDs, instead of being shown a list of
   places.
3. **Grid-based climate data**: data is stored or fetched per grid cell of
   each source, and any place maps to its cell, so coverage is the whole
   world.
4. **One indexed store per data version**: the SQLite store from pull request
   137 (or PostgreSQL at enterprise scale), opened read-only by every server
   process.

Why codes at all: labels work for 26 places because a person chose each one.
Paris is in France and in Texas. Georgia is a country and a US state. `CA`
is Canada and California. Bristol, VA and Bristol, TN are under 200 metres
apart in GeoNames; the build in this pull request had to tell them apart. A
client's site list will not use our labels, so shared codes are the only
reliable join key.

## 1. What "granular" can and cannot mean

Granularity is limited by the data source, not by the place list. A place
name can be as precise as a street address, but the climate value returned
is the value of the grid cell that contains it.

| Source | Variables | Spatial resolution | Coverage | Time resolution | Access |
|---|---|---|---|---|---|
| NASA POWER, meteorology (MERRA-2) | temperature, wind, humidity, precipitation | 0.5° latitude × 0.625° longitude (about 55 × 70 km at the equator) | global | hourly from 1 January 2001; daily from 1 January 1981; monthly; climatology | free API; no numeric rate limit is published |
| NASA POWER, solar (CERES SYN1deg, GEWEX SRB) | irradiance | 1° × 1° (about 110 km) | global | daily from 1 January 1984; monthly; climatology | same API |
| Global Solar Atlas, PVOUT | PV power potential | 30 arc-seconds (about 1 km) in the downloadable files | land, 60°S to 65°N (60°N across Siberia; Iceland absent) | long-term yearly average; monthly averages | downloaded files only |
| Global Solar Atlas, irradiation | GHI, DNI, DIF, GTI | 9 arc-seconds (about 250 m) | as above | long-term averages | downloaded files only |

Notes on the table:

- NASA POWER asks for one request per grid cell: "If your application
  persists in requesting the same relative location, it will potentially be
  blocked." Too many requests return HTTP 429. One daily point request takes
  at most 20 parameters; an hourly one at most 15.
- NASA POWER's solar record changes source: SRB to the end of 2000, CERES
  from 2001. The provider advises against trend analysis across a source
  change.
- The Global Solar Atlas PVOUT layer the team uses is the 30 arc-second
  file. Only the irradiation layers are 9 arc-seconds. Optimum tilt,
  temperature and elevation are 30 arc-seconds.

Consequences for ClimateGPT:

- **Two towns 20 km apart usually return the same NASA POWER value.** The
  answer must say which grid cell was used and its size, so users are not
  misled about precision.
- **Global Solar Atlas is fine-grained (about 1 km for PVOUT, 250 m for
  irradiation)** and can distinguish neighbourhoods, but only for long-term
  averages, not daily values.
- **Country and region answers are aggregates** (mean, median, range over
  the grid cells inside the boundary), never a single point. The answer must
  say how it was aggregated.
- **Ocean, polar and far-northern places** are covered by NASA POWER but not
  by Global Solar Atlas; the tool must say so rather than return nothing.
  Reykjavik already returns "unavailable" for this reason.

## 2. World gazetteer

All sources below are free. GeoNames is licensed CC BY 4.0 (attribution
required). Sizes and counts are from the GeoNames download page and files on
11 November 2026.

| File | Contents | Size |
|---|---|---|
| GeoNames `countryInfo.txt` | 252 countries and territories: ISO 3166-1 alpha-2, alpha-3, numeric, GeoNames ID, capital, area, population | 31 KB |
| GeoNames `admin1CodesASCII.txt` | 3,865 first-level subdivisions (states, provinces, regions) | 148 KB |
| GeoNames `admin2Codes.txt` | 47,753 second-level subdivisions (counties, districts) | 2.3 MB |
| GeoNames `cities500.zip` | 236,997 populated places with 500 or more people, or seats of administrative divisions | 13 MB zipped, 42 MB unzipped |
| GeoNames `cities1000.zip` | 171,832 populated places with 1,000 or more people | 11 MB zipped, 32 MB unzipped |
| GeoNames `allCountries.zip` | every named feature (towns, villages, mountains, lakes, sites): about 13.5 million | 403 MB zipped, 1.8 GB unzipped |
| GeoNames `alternateNamesV2.zip` | other names and spellings in many languages (München, Munich, Мюнхен) | 196 MB zipped, 787 MB unzipped; filter to needed languages |
| `pycountry` 26.2.16 (Debian iso-codes) | 249 countries and 5,046 ISO 3166-2 subdivision codes. GeoNames first-level codes are not ISO codes | a few MB installed |
| Boundary polygons (for example Natural Earth or geoBoundaries) | country and subdivision shapes, needed for area aggregates | not checked |

**Recommended tiers for ClimateGPT:**

| Tier | Places | Use |
|---|---|---|
| 1 | countries + first level + second level + `cities500` (about 289,000 entries) | default; covers almost every question users ask |
| 2 | add all `allCountries` populated places and named features (millions) | "very granular" deployments: villages, landmarks, sites |
| 3 | add the client's own sites (plants, farms, assets) with client IDs | enterprise customers with their own locations |

Every entry stores:

| Field | Example |
|---|---|
| `place_id` | `geonames:3117735` |
| `name`, `ascii_name`, `alternate_names` | Madrid, Madrid, [Madrid, Madri, Мадрид, …] |
| `kind` | `country`, `admin1`, `admin2`, `city`, `village`, `feature`, `client_site` |
| `country_iso2`, `country_iso3` | `ES`, `ESP` |
| `subdivision_iso` | `ES-MD` |
| `admin1_id`, `admin2_id` | parents in the hierarchy |
| `lat`, `lon` | 40.4165, -3.70256 |
| `population` | for ranking ambiguous matches |
| `power_cell`, `gsa_cell` | grid cell IDs for each data source |
| `source`, `source_version` | GeoNames file name and download date |

Rules that keep city, subdivision and country apart:

1. One column per kind. A country code is never stored where a city is
   expected.
2. The shape tells the kind: three letters is a country, `XX-…` is a
   subdivision, `geonames:<number>` is a place. `kind` says what a place ID
   identifies.
3. One ID per place, however it is named.
4. An ID is never guessed. It comes from a downloaded file or the build
   stops.

Imports are reproducible: a manifest records every source file, its download
date and SHA-256, and the build refuses to run with a changed file unless
the version is bumped. GeoNames republishes its files daily and offers daily
change files, so a refresh once per quarter is enough; IDs do not change
between refreshes, names and coordinates can. ISO 3166-2 codes need one
reviewed crosswalk from GeoNames first-level divisions, built the same way
as the nine pairs in this pull request.

### The 26 places today

The columns stored for each of the 26 places are `place_id`, `geonames_id`,
`feature_kind`, `country_iso2`, `country_iso3`, `subdivision_iso`,
`admin1_geonames`, `gazetteer_lat`, `gazetteer_lon`,
`distance_to_store_point_km` and `match_note`. For Madrid: `geonames:3117735`,
`3117735`, `city`, `ES`, `ESP`, `ES-MD`, `ES.29`, `40.4165`, `-3.70256`,
`0.11`, empty.

How the 26 places were matched (`scripts/data/build_place_codes.py`):

- Exactly one GeoNames populated place must have the label's city name, lie
  in the label's US state or country, and lie within 25 km of our stored
  point. No match or two matches stops the build with the place named.
- The largest distance is 8.0 km (Lagos); 24 of 26 are under 3 km.
- Two labels have a qualifier: `Fairfax, VA (GMU)` and
  `Calama, Chile (Atacama)`. Their stored point is a site in or near the city,
  so the codes are those of the city the label names and `match_note` says so
  (`label_qualifier=GMU;codes=city_named_in_label`). The GMU point is 1.76 km
  from the GeoNames point for the city of Fairfax. The match shows the name,
  the state and the distance; it does not show that the stored point lies
  inside the city boundary, because GeoNames gives a point, not a boundary.
- GeoNames files have no ISO 3166-2 code. For 17 places the code is the one
  first-level `pycountry` subdivision with the same name as the GeoNames
  division. For 9 places the two sources spell the name differently (Cairo
  and Al Qāhirah, for example), so `config/place_codes_admin1_to_iso3166_2.csv`
  names the pair, and the build accepts it only if `pycountry` has that code
  in that country. This file is the one hand-maintained input.

Reproducing the build:

- `docs/provenance/place_codes_manifest.json` records each source file (URL,
  download time, size, SHA-256), the `pycountry` version and the SHA-256 of
  every output.
- The 26 GeoNames city rows, 13 country rows and 17 division rows that were
  used are saved as downloaded in `docs/provenance/place_codes_sources/`, so
  the codes can be checked without the 14 MB download.
- `python scripts/data/build_place_codes.py` rebuilds from the recorded
  files and refuses any other GeoNames file, `pycountry` version or database,
  or crosswalk file (`--accept-iso-inputs` adopts a changed `pycountry` or
  crosswalk on purpose). `--check` writes nothing and reports
  whether the result is the same. `--download` fetches today's files and
  records them; GeoNames republishes daily, so a later download has a
  different checksum and may move a point by a few metres.

### Adding a place

1. Add the row (label, preset, latitude, longitude) to both place files. The
   first four columns of the two files must stay equal.
2. Run `python scripts/data/build_place_codes.py` (needs `pip install
   pycountry` and the source files; use `--download` if they are missing).
3. If the build stops on the ISO 3166-2 code, add the pair to the crosswalk
   file after checking it on the ISO or `pycountry` list.
4. Run `python scripts/data/build_place_name_clashes.py --download` so other
   towns with the new city's name are listed.
5. Rebuild the GSA records and the NASA POWER store as before, update the
   expected place count in the tests, and regenerate the `main` comparison
   file only if `main` itself changed.

## 3. Place resolution for the model

The model can never be shown a list of 289,000 or 13 million places. Instead
it gets one search tool.

`search_places(query, country?, kind?, near?)` returns the top 5 matches.
The layout below is an example; the IDs and populations must come from the
gazetteer, not from this page:

```
place_id            name   kind  country  subdivision  population  lat/lon
geonames:<id>       Paris  city  FRA      FR-IDF       <from file> 48.85, 2.35
geonames:<id>       Paris  city  USA      US-TX        <from file> 33.66, -95.56
geonames:<id>       Paris  city  USA      US-TN        <from file> 36.30, -88.33
```

Rules:

- **An exact `place_id` always wins.** Data tools accept `place_id`, so once
  resolved there is no further guessing.
- **Name plus country or subdivision narrows the result** ("Paris, TX",
  "Paris, US-TX", "Paris, USA").
- **A bare name with several strong matches returns an "ambiguous" result
  with the choices.** The model asks the user, or picks only if the
  conversation already makes it clear. It never silently chooses. This is
  requirement R-S6.
- **City versus country is separated by `kind`** (Georgia the country and
  Georgia, US-GA; Singapore the city and the country; Luxembourg; Mexico and
  Mexico City; Washington state and Washington, DC).
- **An unknown name returns an error** with the closest names, never a
  nearby place's data.
- **Coordinates are accepted directly** (`near=48.85,2.35`), for users who
  give a location instead of a name.
- **Ranking:** exact name match, then population, then distance to any
  location already in the conversation.

Token cost, to be measured after building: the search tool is expected to
add roughly 150 to 300 tokens to the tool schemas once, less the place lists
removed from the existing schemas, and one extra tool call the first time a
place appears in a conversation. The prompt size does not grow with the
number of places.

## 4. Climate data for every place

Today the store holds daily NASA POWER values for 26 places and seven
parameters from 2001: 1,713,972 rows, 282 MB as CSV and 381 MB as SQLite
(pull request 137 measurements), about 222 bytes per row in SQLite. The
storage figures below are estimates scaled from that, not measurements. The
NASA POWER meteorology grid has 361 × 576 = 207,936 cells; about 60,000 of
them are land if land is 29 % of the surface.

| Approach | Coverage | Storage (NASA POWER, seven parameters, estimate) | First-answer speed | Recommended for |
|---|---|---|---|---|
| A. Pre-load the full grid (daily, all years) | world | about 4 billion rows for land cells since 2001 (60,000 × 7 × 9,400 days), near 900 GB; 14 billion rows for every cell | fast | not recommended |
| B. Pre-load monthly values and climatology for every land cell | world | climatology only: about 5 million rows, near 1 GB. Monthly since 2001: about 126 million rows, near 28 GB | fast | country and region aggregates, climatology questions |
| C. Fetch on demand per grid cell and cache | world | grows only with use: about 15 MB per cell with daily values | a few seconds to a minute on first request for a new cell, then fast | daily and recent data for any place |
| D. Pre-load a curated list (client sites, top cities) | chosen places | grows with the list | fast | enterprise customers with known sites |

**Recommendation for ClimateGPT: B + C + D.**

- **B** answers "solar potential of Kenya" or "average July temperature in
  Bavaria" immediately, by aggregating pre-loaded cells inside the boundary.
  Start with climatology (about 1 GB) and add monthly values if the
  questions need them.
- **C** answers "daily irradiance in Nakuru last March" by fetching that one
  cell from NASA POWER, validating it the same way the current pipeline
  does, and caching it in the store. Requests go out once per cell, never
  per place, which is what the provider asks for.
- **D** pre-loads the customer's own sites so their questions never wait on
  a fetch.

Global Solar Atlas is different. Its long-term layers are world rasters that
the pipeline already downloads, so any land coordinate inside the coverage
can be read from the file, and the store only needs the values asked about.
The terms of use recorded by the team license the data CC BY 4.0 with a
required attribution sentence and forbid robots against the web application,
so values must come from the downloaded files, never from the site. Whether
those terms suit a commercial product is an open question below.

## 5. Store and server

- **One store per published data version**, holding the gazetteer, grid
  metadata, pre-loaded values and the on-demand cache, with indexes on
  `place_id`, names, `(cell, parameter, date)` and the hierarchy.
- **SQLite** (pull request 137) works for a single server or a few read-only
  processes. The 26-place store is 381 MB; how far it scales has not been
  measured beyond the ten-times test in that pull request.
- **PostgreSQL with PostGIS** is recommended for enterprise scale: many
  concurrent workers, a writable on-demand cache, boundary aggregates with
  spatial indexes, and client data joins.
- The server opens the store read-only for queries; the cache writer is a
  separate process.
- Every answer records `place_id`, the grid cell, the source, the data
  version and, for aggregates, the method.

## 6. Client data

Enterprise customers join their own data to the store by `place_id`, ISO
country and subdivision codes, or coordinates. Client sites become Tier 3
gazetteer entries with the customer's own ID kept alongside the
GeoNames-style ID. A country or state value comes from an area record keyed
by its ISO code, never from a city inside it.

## 7. Rollout

| Step | Work | Tests | Measure |
|---|---|---|---|
| 1 | Codes for the current 26 places in the store (pull request 139) | every code present and valid; results unchanged | none (no behaviour change) |
| 2 | Import Tier 1 gazetteer | counts per country; ISO codes valid; no duplicate IDs | import time, store size |
| 3 | `search_places` tool and `place_id` in data tools, behind a setting (`place_id`, labels and names for the 26 places are in this pull request, behind `TEAM_AURORA_PLACE_CODES`) | ambiguous names (Paris, Springfield, Georgia, Washington), city against country, coordinates, unknown names | schema tokens, extra calls per question |
| 4 | Climatology and monthly grid for land cells; country and region aggregates | aggregates match a direct calculation for sample boundaries | store size, answer time |
| 5 | On-demand fetch and cache | mocked API in CI; one live check per release; HTTP 429 handling | first-fetch time, cache hit rate |
| 6 | Benchmark on a world question set (places in every continent, ambiguous names, small towns) | answer pass, tool pass, decline correctness | tokens, time, tool calls per question |
| 7 | Tier 2 and Tier 3 as needed | as step 2, per tier | store size, search latency |

Each step is switched on by a setting, measured against the previous step,
and reported with negative results. Steps 3 and 6 change what the model
sees, so they need live model runs, which can only happen after Campaign 2.

## 8. Open questions for the ClimateGPT team

1. Which granularity do users actually need: town level (Tier 1) or every
   named place (Tier 2)?
2. Daily values worldwide, or monthly and climatology worldwide with daily
   values only on request?
3. Is outbound access to the NASA POWER API allowed from the deployment, and
   what request rate is acceptable? NASA POWER publishes no numeric limit.
4. Are the Global Solar Atlas terms compatible with on-demand or bulk use in
   a commercial product?
5. Which languages must place search support?
6. Will customers bring their own sites, and in what format?
7. SQLite (simpler) or PostgreSQL with PostGIS (concurrent, spatial) for the
   production deployment?

## What is not built in this pull request

- With the setting off (the default) no tool accepts an ID or a code.
- No `search_places` tool and no fuzzy matching. With the setting on, names
  are matched exactly after removing case, accents and punctuation; a
  misspelling is unknown.
- Only four reviewed aliases. Other names of a place (for example the
  GeoNames alternate names) are not loaded, because some of them name other
  places.
- No codes in any successful result. Only the error for an ambiguous or
  unknown name carries IDs and codes.
- No gazetteer tables. Only the rows for the 26 places are stored.
- No new data download for NASA POWER or Global Solar Atlas, and no
  fetch-and-cache.
- No client data joins.
- No model run. The token and accuracy figures in sections 3 and 7 are
  estimates to be measured.
- No lookup reads the codes from SQLite. The store carries them in
  `places`; the resolver reads the place list file. A store built before
  this change has no code columns and keeps working; rebuild it to add them.

## Verification of the figures

Checked on 10 and 11 November 2026.

| Claim | Result | Source |
|---|---|---|
| GeoNames licence CC BY 4.0 | Confirmed | <https://download.geonames.org/export/dump/readme.txt> |
| GeoNames file sizes | Confirmed from the download listing; unzipped sizes read from each zip's directory | <https://download.geonames.org/export/dump/> |
| `countryInfo` 252, `admin1CodesASCII` 3,865, `admin2Codes` 47,753, `cities500` 236,997, `cities1000` 171,832 rows | Counted in the downloaded files. The draft said about 250, 4,000, 45,000 and 200,000. The GeoNames readme still says "ca 185.000" for `cities500` | same |
| `allCountries` about 13.5 million features | Corrected from "12 to 13 million": the statistics page totals 13,476,625 features and the about page says "over 13 million unique features" | <https://www.geonames.org/statistics/>, <https://www.geonames.org/about.html> |
| Tier 1 size | Corrected from about 250,000 to about 289,000 (sum of the four counts) | computed |
| `pycountry` has ISO 3166-2 codes; GeoNames codes are not ISO | Confirmed: `pycountry` 26.2.16 has 5,046 subdivisions; the GeoNames readme describes its first-level code as "fipscode (subject to change to iso code)" | <https://pypi.org/project/pycountry/>, GeoNames readme |
| NASA POWER meteorology grid 0.5° × 0.625° | Confirmed: "½° latitude by ⅝° longitude grid from GMAO MERRA-2". The daily API page speaks of a "0.5° x 0.5° global grid" in one warning, which does not match | <https://power.larc.nasa.gov/docs/methodology/data/sources_meteorology/>, <https://power.larc.nasa.gov/docs/services/api/temporal/daily/> |
| NASA POWER solar grid 1° × 1° | Confirmed | <https://power.larc.nasa.gov/docs/methodology/data/sources_fluxes/> |
| Daily meteorology from 1981 | Confirmed: 1 January 1981 | sources_meteorology page, daily API page |
| Daily solar from 1984 | Confirmed: SRB from 1 January 1984 to 31 December 2000, CERES from 1 January 2001 | sources_fluxes page |
| Hourly data | Added: from 1 January 2001 | <https://power.larc.nasa.gov/docs/services/api/temporal/hourly/> |
| NASA POWER rate limit | No number is published. Confirmed: HTTP 429 exists, 20 parameters per daily point request, 15 per hourly request, and the one-request-per-cell warning | <https://power.larc.nasa.gov/docs/services/api/>, daily and hourly API pages |
| NASA POWER licence | **Not verified.** No page read states a licence. The referencing page asks for an acknowledgement sentence and the service version and access date | <https://power.larc.nasa.gov/docs/referencing/> |
| Global Solar Atlas PVOUT resolution | Corrected from "about 250 m (9 arc-seconds)" to 30 arc-seconds (about 1 km) for the downloadable PVOUT file. 9 arc-seconds applies to GHI, DNI, DIF and GTI | team inspection of the provider's files: `docs/provenance/gsa_pvout_provenance.md`, `docs/provenance/gsa_manifest.json` |
| Global Solar Atlas coverage | Corrected from "about 60°N to 55°S" to 60°S to 65°N (60°N across Siberia; Iceland absent), as measured in the downloaded raster | same |
| Global Solar Atlas terms: CC BY 4.0 with an attribution sentence; no robots against the web application | From the team's September 2026 record (`docs/limitations/gsa_pvout_limitations.md`, L8). **Not re-read today:** the site's pages are built by JavaScript and returned no text to a plain fetch on 11 November 2026. Terms for an API or for commercial use are **not verified** | <https://globalsolaratlas.info/support/terms-of-use> |
| Storage for approach B | Corrected from "a few GB": about 1 GB for climatology only and about 28 GB for monthly values since 2001. These are **estimates**, scaled from the 26-place store | `docs/evaluation/archive/sqlite-nasa-index/manifest-vm.json` in pull request 137 |
| Search tool token cost (150 to 300) | **Not verified:** an estimate until the tool exists | none |
| Boundary polygon sizes | **Not verified** | none |
| Example rows for Paris | The draft's IDs and populations were not checked, so the example now shows placeholders | none |

## Sources

- GeoNames data and file descriptions: <https://download.geonames.org/export/dump/> (CC BY 4.0)
- GeoNames statistics: <https://www.geonames.org/statistics/>
- ISO 3166 country and subdivision codes via iso-codes and `pycountry`: <https://pypi.org/project/pycountry/>
- NASA POWER data sources, resolution and API: <https://power.larc.nasa.gov/docs/methodology/>, <https://power.larc.nasa.gov/docs/services/api/>
- Global Solar Atlas: <https://globalsolaratlas.info/support/>
- `docs/design/place-code-convention.md` (how places are handled today, and the failures seen)
- `docs/requirements/01A-74-consumer-output-requirements.md`, R-S6
- `docs/limitations/gsa_pvout_limitations.md`, L8 and L10
- Team Aurora pull requests 137 (SQLite store) and 139 (place codes), and the 10 November 2026 partner meeting notes
