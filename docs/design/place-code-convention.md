# Place-code convention: design note and decision

YouTrack 01A-230: Adopt a Standard Place-Code Convention (ISO 3166 and
GeoNames) So Cities and Countries Are Never Mixed Up.
Author: John Matthew Kope. Date: 10 November 2026. Related: 01A-147, 01A-115,
01A-178, partner meeting of 10 November 2026 (item 5).
Verifier: Bhuvan Damarla (YouTrack `bdamarla`, GitHub `Bdamarla26`);
independent verification not yet done.

## Decision

**Not needed for the delivered 26 places; built for worldwide use behind a
setting that is off by default.**

- The delivered system answers correctly with the 26 labels: no wrong place
  name since the `enum` and the description rule (see "Failures seen").
  With `TEAM_AURORA_PLACE_CODES` unset or not `on`, the tools accept only the
  labels, and the tool list and results are byte-identical to `main`.
- For use beyond 26 places, the codes are stored for every place (GeoNames
  ID, ISO 3166-1 alpha-2 and alpha-3, ISO 3166-2), and with the setting `on`
  the place tools accept the place ID, the label, names with a state or
  country, and reviewed aliases. A name that does not mean exactly one
  prepared place returns a structured error listing the matches. The setting,
  the rules and the scaling plan are in `place-codes-and-scaling.md`.

Sections below written before 10 November describe the system with the
setting off. Points they make against aliases and against removing the
`enum` are superseded where marked.

**Convention adopted for the stored codes:** GeoNames ID as the place
identity, with ISO 3166-1 country and ISO 3166-2 subdivision beside it in
separate, typed columns.

## How places are handled today

- **One roster, two copies.** `docs/limitations/evidence/pilot-places.csv`
  (read by the GSA tools, `src/mcp/gsa_pilot_data.py`) and
  `data/processed/pilot_locations.csv` (read by the NASA POWER tools,
  `src/mcp/nasa_power_data.py`). Both have 26 rows with the same
  `place, preset, query_lat, query_lon`; since 10 November 2026 the second
  also carries the code columns.
- **The label is the identifier.** Examples: `Madrid, Spain`,
  `Fairfax, VA (GMU)`, `Phoenix, US`. GSA looks the label up in the roster and
  then finds the record by its coordinates. NASA POWER matches the label
  against the `place` column of its store.
- **The model is shown the full list** (setting off; with
  `TEAM_AURORA_PLACE_CODES=on` the `enum` is removed, see the Decision).
  `src/mcp/server.py` puts the 26 labels
  in the `enum` of every place argument (01A-147) and checks each call against
  that schema before the tool runs. The argument description says to use the
  exact label and to call the discovery tool when a place is ambiguous or not
  listed (01A-115).
- **Nothing is guessed.** *(Setting off. With the setting on, a reviewed
  alias list is used and an ambiguous name is refused with its matches.)*
  There are no aliases and no fuzzy matching. A name
  that is not an exact label returns `status: error`,
  `reason: invalid_parameter`, with the allowed labels in the message. This
  was tested for the ambiguous name `Arlington` in 01A-117.
- **Areas are a different argument.** The only area, `Virginia bounding box`,
  is passed as `area_name` to the area tool. Countries and states are not
  queryable at all, so a city can never be answered with a country value.

## Failures seen

Counts below were taken from the committed run files: `tool_calls` whose
place argument was rejected. They are split into wrong names (a short or
reworded form of a place) and an area passed where a place is expected.

| Run | Server state | Runs | Wrong place name | Area passed as a place |
|---|---|---|---|---|
| 13 October, `docs/evaluation/01A-152/mcp-2026-10-13.json` | before the `enum` | 33 | **18**, in 13 runs | 0 |
| 14 October, `docs/evaluation/01A-152/multi-tool-mcp-2026-10-14.json` | before the `enum` | 15 | **11**, in 5 runs | 0 |
| 29 October, `docs/evaluation/01A-211/pilot-mcp-2026-10-29-vm-c317a30.json` | `enum` and new descriptions | 90 | **0** | 0 |
| 3 November, `docs/evaluation/01A-219/pilot-rerun-2-frozen-reference/pilot-rerun-2-frozen-2026-11-03-vm.json` | frozen Campaign 1 configuration | 30 | **0** | **4**, in 1 run |

- The 18 calls of 01A-152 finding 8 were short or reworded labels: `Fairfax`,
  `Fairfax, Virginia`, `George Mason University, Fairfax`, `Richmond`,
  `Madrid`, `Nairobi`, `Reykjavik`. The model retried with the exact label in
  12 of 13 runs; Q06 repeat 1 did not and failed.
- After the `enum` (01A-147) and the description rule (01A-115) the model sent
  no wrong place name in the 120 later runs above.
- **What is still rejected:** the four calls in the last column. In the 3
  November run the model passed
  `Virginia bounding box` as a place to the two-place comparison tool four
  times (P-B110 repeat 1). The server rejected all four, and nothing was
  resolved silently. This is an area used as a place, not a naming problem. A
  place code would not prevent it; the argument type already does.
- **Ambiguous Fairfax** (finding 7) happens in the user's question, mostly in
  baseline mode: Fairfax city, Fairfax County, or Fairfax in another state.
  The roster has one Fairfax, labelled `Fairfax, VA (GMU)`, and its point is
  the GMU campus. A code cannot tell which Fairfax a user means. The model has
  to ask, or state which one it used (01A-153 clarification questions).
- **Different names for the same place** (Peking for Beijing, Delhi for New
  Delhi, America for the United States) cannot give a wrong answer today:
  each place has one accepted label, and any other name is rejected with the
  list of allowed labels. The model is expected to pick the right label from
  the list. No committed run asked about a place by a different name, so this
  is untested with the model; a test needs live ClimateGPT runs after
  Campaign 1. Under the recommended convention every name of a city maps to
  one GeoNames ID (GeoNames keeps the alternate names of each place) and
  every name of a country maps to one ISO code.

## Options

| Option | What it identifies | For | Against |
|---|---|---|---|
| ISO 3166-1 alpha-2 (`ES`) | Country | Short, widely known | Countries only. Two letters collide with US state codes (`CA` Canada or California, `IN` India or Indiana, `DE` Germany or Delaware) |
| ISO 3166-1 alpha-3 (`ESP`) | Country | Cannot be confused with a two-letter state code; the partner's suggestion | Countries only. Our tools have no country-level data |
| ISO 3166-2 (`US-VA`, `ES-MD`) | State or province | Standard; the prefix shows the country | No cities. Codes change when countries reorganise |
| GeoNames ID (integer) | One specific place of any kind, with a feature class (city, county, country) | The only option that identifies a city. Free, stable, and it separates Fairfax city from Fairfax County | Opaque number: a model cannot write it from memory and a person cannot read it. Still needs a name search in front of it |
| Free text | Whatever the user types | Natural | Ambiguous. It caused the 18 rejected calls |
| Current: fixed labels in an `enum` | One of the 26 prepared places | Readable; the model copies it; 0 wrong labels since late October | Does not scale past a short list. Label style is uneven (`VA`, `Spain`, `US`) |

## How to never mix up city, subdivision and country

These rules hold whichever codes are used:

1. **One field per kind.** Never one string that may hold a city, a state or a
   country. Store `country` (ISO 3166-1 alpha-3), `subdivision` (ISO 3166-2)
   and `geonames_id` in separate columns.
2. **Self-describing code shapes.** Three letters is always a country.
   Two letters, a hyphen, then one to three letters or digits (`US-VA`,
   `ES-MD`) is always a subdivision. An integer is always a GeoNames place.
   No bare two-letter codes anywhere, because those are the ones that
   collide.
3. **One argument per kind in the tools.** `place` takes points and
   `area_name` takes areas, as today. A value of the wrong kind is rejected.
4. **Codes describe; they are not typed by the model.** The model chooses from
   readable labels. The server maps the label to the codes and returns them in
   the record, so the answer can say exactly which place was used.
5. **Never guess.** A name that is not an exact match is rejected, never
   mapped to the nearest place.

Rules 3 and 5 are already in place: a value that is not an exact label is
rejected with the full list of allowed labels. The server does not yet pick
out the matching candidates for an ambiguous name, which requirement R-S6
asks for. That needs the place-search tool described below and belongs with
the convention. Rules 1, 2 and 4 only matter once codes are stored.

## Why it is not needed now

- **The failure is fixed.** Wrong place names fell from 18 in 33 runs to 0 in
  120 runs with the `enum` and the description rule. The four remaining
  rejections are an area passed as a place, which a place code does not
  address.
- **No mix-up is possible in the delivered data.** All 26 places are points.
  No tool takes a country or a state, and every label is unique.
- **It would work against the other partner request.** *(Superseded, 14
  November 2026: with the setting on, the `enum` is removed and schemas are
  826 tokens shorter; with it off, nothing changes.)* The partner asked for
  shorter tool schemas. Accepting IDs and aliases means either listing them in
  the schema (more tokens on every request) or removing the `enum` that fixed
  the problem.
- **Aliases add the risk we avoided.** Mapping `Arlington` or `Fairfax` to one
  place is the silent resolution that 01A-147 and 01A-117 rejected on purpose.
  *(Superseded, 14 November 2026: with the setting on, aliases are a reviewed
  list, and a bare `Arlington` or `Fairfax` is refused as `ambiguous` because
  other towns have that name; nothing is resolved silently.)*
- **Campaign 1 is frozen.** Any change to place arguments changes what the
  model sees, so it could not be merged or measured before Campaign 1
  (01A-171) ends, and measuring it afterwards needs a new campaign.

## When this decision should be revisited

Adopt the recommended convention when any one of these becomes true:

- the place list is too long to show in a tool schema (roughly more than 100
  places), or users may name any city;
- country or state values are added, so one name can mean a city or an area;
- two prepared places would share a name.

At that point: add `geonames_id`, `country` and `subdivision` columns to the
roster, add a place-search tool that returns candidates, return the codes in
every record, and keep every existing label working.

## Adding a place today

1. Add one row to `docs/limitations/evidence/pilot-places.csv` and the same
   row to `data/processed/pilot_locations.csv`: label, preset, latitude,
   longitude. These four columns must stay equal in the two files.
2. Write the label as `City, ST` for a US state, or `City, Country` otherwise.
   Check that no existing label has the same city name.
3. Rebuild the GSA records and the NASA POWER store so both contain the new
   point (`docs/updates/`).
4. Run `pytest tests/unit tests/mcp`. The tests check the place count and the
   advertised `enum`, so the expected count has to be updated in the same
   change.

After step 1, run `python scripts/data/build_place_codes.py` to fill the
codes of the new row; see "Adding a place" in `place-codes-and-scaling.md`.

## Sources

- `docs/evaluation/01A-152/README.md`, findings 7 and 8
- `docs/mcp/01A-147-place-name-matching.md`
- `docs/mcp/01A-115-model-facing-tool-descriptions.md`
- `docs/mcp/01A-117-source-access-validation.md`
- `docs/requirements/01A-74-consumer-output-requirements.md`, R-S6
- `docs/limitations/gsa_pvout_limitations.md`, L10
- ISO 3166: <https://www.iso.org/iso-3166-country-codes.html>
- GeoNames: <https://www.geonames.org/export/>
