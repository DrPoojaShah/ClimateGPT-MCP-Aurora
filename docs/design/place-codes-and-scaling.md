# Place codes and scaling to an enterprise deployment

Draft card (not yet on YouTrack): Adopt a Standard Place-Code Convention (ISO
3166 and GeoNames) So Cities and Countries Are Never Mixed Up.
Author: John Matthew Kope. Date: 10 November 2026.
Verifier: Bhuvan Damarla (YouTrack `bdamarla`, GitHub `Bdamarla26`);
independent verification not yet done.

This page replaces the decision in `place-code-convention.md`. That note
found that the delivered 26-place system does not need codes to answer
correctly, and that finding stands. What changed: the codes are now stored
beside each place so the system is ready to grow, and **no tool reads them**.

## What this pull request does

- Stores standard codes for all 26 prepared places in
  `data/processed/pilot_locations.csv`.
- Builds them with one script from downloaded GeoNames files and `pycountry`,
  with a manifest of sources and checksums.
- Copies them into the SQLite `places` table when that store exists (pull
  request 137).
- Proves by test that the tool list, schemas and results are byte for byte
  what `main` gives.

## No effect on results

- No tool, description, schema or result reads the new columns. The tools
  read only the `place` column, by name.
- `docs/limitations/evidence/pilot-places.csv` (the GSA roster) is untouched.
  Its SHA-256 is recorded in five 01A-78 evidence files, so the codes were
  added only to the other copy of the list.
- `tests/unit/test_place_codes_no_effect.py` compares this branch with a file
  written on `main` (`tests/fixtures/mcp/place_codes_outputs_main.json`): the
  full tool list with schemas, the NASA POWER place list, and the results of
  47 calls covering all seven tools and all 26 labels. All must be
  byte-identical. It also checks that a code sent as a place
  (`geonames:3117735`, `ESP`) is still rejected, that no source file other
  than the codes module names a code column, and that starting the server
  does not load the codes module.
- Tokens are unchanged because the tool list is unchanged.

## 1. Why codes

Labels work for 26 places because a person chose each one. They stop working
when the list is large or comes from a client:

- **Same name, different place.** Paris is in France and in Texas. The United
  States has about 30 places called Springfield. Bristol, VA and Bristol, TN
  are under 200 metres apart in GeoNames; the build in this pull request had to tell them apart.
- **City or country.** Georgia is a country and a US state. Singapore and
  Luxembourg are each a city and a country. A two-letter code can be a
  country or a state: `CA` is Canada and California, `IN` is India and
  Indiana.
- **Different names, same place.** Beijing and Peking, New Delhi and Delhi,
  US and United States.
- **Joining data.** A client's site list, sales regions or asset register
  will not use our labels. Shared codes are the only reliable join key.

## 2. The identifier model

| Column | Example (Madrid) | Meaning | Source |
|---|---|---|---|
| `place_id` | `geonames:3117735` | The one stable ID of the place. The prefix names the gazetteer | from `geonames_id` |
| `geonames_id` | `3117735` | GeoNames ID | GeoNames `cities500` |
| `feature_kind` | `city` | What the ID identifies: `city`, `subdivision` or `country` | GeoNames feature class |
| `country_iso2` | `ES` | ISO 3166-1 alpha-2 | GeoNames `countryInfo.txt` |
| `country_iso3` | `ESP` | ISO 3166-1 alpha-3 | GeoNames `countryInfo.txt` |
| `subdivision_iso` | `ES-MD` | ISO 3166-2 state, province or region | `pycountry` |
| `admin1_geonames` | `ES.29` | GeoNames first-level division | GeoNames `cities500` |
| `gazetteer_lat`, `gazetteer_lon` | `40.4165`, `-3.70256` | Where GeoNames puts the place | GeoNames `cities500` |
| `distance_to_store_point_km` | `0.11` | Distance from our stored point to the GeoNames point | computed |
| `match_note` | empty | Flag. Set when the label has a qualifier, see below | computed |

Rules that keep city, subdivision and country apart:

1. One column per kind. A country code is never stored where a city is
   expected.
2. The shape tells the kind: three letters is a country, `XX-…` is a
   subdivision, `geonames:<number>` is a place. `feature_kind` says which
   kind a place ID is.
3. One ID per place, however it is named.
4. An ID is never guessed. It comes from a downloaded file or the build stops.

Why GeoNames and ISO 3166: both are free, global and long-lived. GeoNames is
licensed CC BY 4.0, gives every populated place a permanent integer, and
carries alternate names in many languages. ISO 3166 codes are what client
systems, statistics offices and mapping tools already use.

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
4. Rebuild the GSA records and the NASA POWER store as before, update the
   expected place count in the tests, and regenerate the `main` comparison
   file only if `main` itself changed.

## 3. Gazetteer import

For an enterprise deployment the gazetteer becomes a table of its own in the
store, not columns on 26 rows.

| File | Rows (10 November 2026 download) | Use |
|---|---|---|
| `countryInfo.txt` | 252 | Countries, ISO 3166-1 codes, names |
| `admin1CodesASCII.txt` | 3,865 | First-level divisions |
| `cities500.zip` | 236,997 (42 MB unzipped) | Populated places with 500 people or more |
| `cities1000.zip` | about 150,000 (not downloaded here) | Smaller alternative |
| `alternateNamesV2.zip` | several million names (not downloaded here) | Other names and languages for each place |

- Import with the same pattern as here: download, record URL, time, size and
  SHA-256 in a manifest, load into `gazetteer_places`, `gazetteer_names`,
  `countries` and `subdivisions` tables, and keep the manifest in the store.
- Index `gazetteer_names` on the normalised name (lower case, no accents) and
  on `country_iso2`.
- Add an ISO 3166-2 column for every division from one reviewed crosswalk,
  built the same way as the nine pairs here.
- Refresh once per quarter, or when a client reports a missing place. IDs do
  not change between refreshes; names and coordinates can.
- Show the GeoNames attribution wherever the data is shown.

## 4. Place resolution for the model

A list of 26 labels fits in a tool schema. Thousands of places do not, so the
`enum` is replaced by a search tool.

- **`search_places(query, country?, subdivision?, limit?)`** returns ranked
  matches, each with `place_id`, name, `feature_kind`, country, subdivision,
  coordinates and population.
- The data tools take `place_id`. During the change-over they also take the
  old labels, which map to exactly one ID each.
- **An exact ID always wins.** Nothing is searched when an ID is given.
- **A name plus country or state narrows the search.** `Paris` with `FR`
  gives one city.
- **An ambiguous name returns the choices and no data.** The model asks the
  user or states which one it used. The server never picks silently. This is
  requirement R-S6.
- **An unknown name returns an error** with the closest names, never a
  nearby place's data.
- Every result carries the `place_id` and codes of the place it describes,
  so an answer can be checked.

Expected cost, to be measured before adoption: about 150 to 300 more schema
tokens for the new tool, less the place lists removed from the seven
schemas, and one extra call the first time a conversation names a place.

## 5. Climate data at scale

Today the store holds daily NASA POWER values for 26 places: 1,713,972 rows,
282 MB as CSV and 381 MB as SQLite (pull request 137 measurements). That is
about 66,000 rows and 15 MB per place. The estimates below scale from those
figures and are not measured.

| Option | NASA POWER storage | Speed for the user | Notes |
|---|---|---|---|
| A. Pre-download daily values for every gazetteer city | About 3.5 TB for 237,000 cities at 15 MB each. Less if cities sharing a grid cell share rows: POWER values come on a grid of roughly half a degree, so many cities repeat the same values | Fast | Weeks of polite downloading; most of it never read |
| B. Monthly values worldwide, daily on demand | About 30 times smaller than A for the monthly part: roughly 110 GB | Fast for seasonal and period questions, slower for daily | Covers the two analysis tools; daily tool needs option C |
| C. Fetch on demand and cache | Grows with use. 1,000 places is about 15 GB | First question about a new place waits for the download (seconds to a minute); later ones are fast | Needs a write path, validation at fetch time, and a rule for when the provider is down |
| D. Curated list | As today, per place | Fast | Only listed places can be answered |

- **Global Solar Atlas** is different. The long-term PVOUT layer is one world
  raster that the pipeline already downloads. Any coordinate can be read
  from it, so no per-place download is needed; the store only needs the
  value for each place asked about. The terms of use require the attribution
  sentence and forbid automated requests against the web application, so
  values must come from the downloaded files, never from the site.
- **NASA POWER** data is free to use with acknowledgement. Its service is
  shared, so bulk downloads must be spread out and the provider's current
  request limits followed.

**Recommendation: C plus D.** Preload the client's own list of sites and the
largest cities (option D), and fetch any other place on first use, validate
it with the existing checks, and cache it (option C). Add monthly summaries
for the cached places so the analysis tools stay fast. This keeps storage
proportional to use and never answers with data that was not validated.

## 6. Enterprise data

- **Joins.** Every client table carries `place_id` for sites and cities, and
  `country_iso3` or `subdivision_iso` for areas. The client's own site codes
  are kept in a mapping table to `place_id`, built once and reviewed.
- **Areas are their own kind.** A country or state value comes from an area
  record keyed by its ISO code, never from a city inside it.
- **One store per published version.** SQLite is enough while one job writes
  a version and the server only reads it, which is the design of pull
  request 137. Move to PostgreSQL when several writers, on-demand caching
  from many servers, or data beyond a few hundred gigabytes are needed.
- **The server stays read-only** over a published version. Fetch-and-cache
  writes go through one job that validates and publishes.
- **Each version has a manifest**: sources, checksums, row counts, the
  gazetteer version and the code-crosswalk version.

## 7. Rollout

| Step | What changes | Tests required | Measure |
|---|---|---|---|
| 0. This pull request | Codes stored for 26 places; nothing reads them | Codes valid; results byte-identical to `main` | None: nothing changes |
| 1. Codes in results | Each result carries `place_id` and codes | Result contract; token count per result | Result tokens |
| 2. Gazetteer tables | Import GeoNames tables with a manifest | Row counts, checksums, unique IDs, every division has an ISO code | Build time, store size |
| 3. `search_places` | New tool; old labels still accepted | Exact, narrowed, ambiguous and unknown names; same-name cities; city against country; alternate names | Schema tokens, tool-choice accuracy, calls per question, latency |
| 4. IDs as the argument | Data tools take `place_id`; `enum` removed | Every old label still resolves to the same data; replay of stored calls | Rejected calls, answer accuracy on the question bank |
| 5. Fetch and cache | New places fetched on first use | Validation at fetch; provider down; concurrent requests | First-call latency, cache size |
| 6. Client data | Client tables joined on codes | Join coverage; unmatched sites reported | Share of client sites matched |

Steps 1, 3 and 4 change what the model sees. Each needs a measured
comparison with live model runs, which can only happen after Campaign 1.

## 8. What is not built in this pull request

- No tool accepts an ID or a code. A code sent as a place is rejected, as
  before.
- No `search_places` tool, no aliases, no fuzzy matching.
- No gazetteer tables. Only the rows for the 26 places are stored.
- No codes in any result, description or schema.
- No new data download for NASA POWER or Global Solar Atlas, and no
  fetch-and-cache.
- No client data joins.
- No model run. The token and accuracy figures in sections 4 and 7 are
  estimates to be measured.
- The SQLite `places` table gets the codes only once pull request 137 is in
  the same checkout, with the two-line call saved in
  `docs/evaluation/draft-place-code-convention/sqlite-places-hook.patch`.
  `tests/unit/test_place_codes_sqlite.py` fails until that call is present,
  so neither merge order can leave the table without codes unnoticed.

## Sources

- GeoNames downloads and licence: <https://download.geonames.org/export/dump/>
- ISO 3166: <https://www.iso.org/iso-3166-country-codes.html>
- `pycountry`: <https://pypi.org/project/pycountry/>
- `docs/design/place-code-convention.md` (how places are handled today, and
  the failures seen)
- `docs/requirements/01A-74-consumer-output-requirements.md`, R-S6
- `docs/limitations/gsa_pvout_limitations.md`, L8 and L10
- Store sizes: `docs/evaluation/draft-sqlite-nasa-index/manifest-vm.json` in
  pull request 137
