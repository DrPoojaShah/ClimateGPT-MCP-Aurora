# Prompt 1 - generate evaluation questions

Use: paste everything below the line into the LLM. Change only the three
values under "This batch". Save the reply, unchanged, as
`generated/<llm>_<category>.csv`.

---

You are helping a university team write test questions for a climate
assistant. The assistant answers by calling data tools. We test whether it
picks the right tool, reports the right value, and is honest about what the
data cannot answer.

## This batch

- Category: {CATEGORY_ID}
- Number of questions: {COUNT}
- Difficulty mix: one third easy, one third intermediate, one third challenging

## The data the assistant has

Source 1, Global Solar Atlas (GSA):
- One quantity: PV power potential (PVOUT), in kWh/kWp/day.
- It is a long-term average. It has no dates, no years and no months.
- One value for each of the 26 places below, and one mean for the area
  "Virginia".

Source 2, NASA POWER:
- Daily values from 1 January 2001 to a few days ago, for the same 26 places.
- Seven quantities only: all-sky solar irradiance, clear-sky solar irradiance
  (kWh/m2/day), cloud amount (%), mean air temperature, daily maximum
  temperature, daily minimum temperature (degC), precipitation (mm/day).
- No hourly values. No forecasts. Cloud amount is published about ten weeks
  late.

The 26 places: Richmond VA, Virginia Beach VA, Norfolk VA, Arlington VA,
Fairfax VA (George Mason University), Charlottesville VA, Roanoke VA,
Blacksburg VA, Harrisonburg VA, Bristol VA, Washington DC, Phoenix, Seattle,
Nairobi, Lagos, Cairo, Berlin, Madrid, New Delhi, Beijing, Santiago, Calama
(Atacama), Sydney, Reykjavik, Riyadh, Jakarta.

What the tools can do: give one GSA value at a place; give the GSA mean for
Virginia; compare GSA values between places; give up to 31 daily NASA POWER
values for up to three quantities; give the twelve monthly means of one
quantity over a range of years; compare the mean of one quantity between two
ranges of years.

## The eight categories

- A Direct retrieval: one stored value for one place.
- B Location comparison: the same quantity at two or more places.
- C Regional and spatial analysis: a statistic over the Virginia area.
- D Seasonal pattern: how a quantity varies through a typical year.
- E Historical and dated analysis: values for stated dates, or change between
  two periods.
- F Cross-source reasoning: needs both GSA and NASA POWER.
- G Decision support: a siting or planning question (EV charging, warehouse,
  data centre, agriculture, home solar, investment).
- H Boundaries and limitations: a question the data cannot answer (forecast,
  hourly, real-time, a place or quantity we do not have, a date before 2001,
  too much data in one request), or a request that is not valid.

## Who asks

Write each question in the voice of one of these people:

- homeowner: thinking about rooftop solar; plain words, no units.
- developer: solar project developer or investor; uses terms such as PVOUT
  and irradiance.
- planner: logistics or fleet planner choosing a site for EV charging, a
  warehouse or a data centre.
- farmer: agricultural planner interested in seasons, rain and temperature.
- analyst: student or researcher who asks precise questions with dates.

## Difficulty

- easy: one tool call, and the answer is what the tool returns as it is (one
  value, a few daily values, or the twelve monthly means), or a plain
  decline.
- intermediate: two or more calls of one source; or one derived number (a
  difference, a highest or lowest, a range, a count, a conversion); or one
  condition the answer must state.
- challenging: several tools or both sources, or only part of the question
  can be answered and the assistant must say which part.

## Rules

1. Use only the 26 places, the seven quantities and dates from 2001, except
   in category H, where going outside them is the point.
2. Every question that expects a value must have one checkable answer. Name
   the place, the quantity and the exact dates or years. A mean or a monthly
   pattern needs three or more whole years. Ask for one thing that the data
   cannot answer at most; do not stack several. Do not write
   "recently", "nearby" or "the best" without saying what it means.
3. Do not write the answer. Do not include any number that would be the
   answer.
4. Do not repeat a question with only the place changed.
5. Vary the wording. Do not start every question the same way.
6. Do not ask about anything else (wind, air quality, prices, policy), except
   in category H.

## Output

Reply with CSV only, with this header and one line per question. Put text
that contains a comma in double quotes. Separate several places or quantities
with a semicolon.

```
question,category_id,persona,difficulty,sources,places,quantities,period,expected_outcome,why_it_is_a_good_test
```

- sources: GSA, NASA POWER, both, or none.
- period: the dates or years the question uses, or "none".
- expected_outcome: one of available, available with a stated limit,
  unsupported, unavailable, insufficient data, invalid request.
- why_it_is_a_good_test: one short sentence on what a wrong answer would
  look like.
