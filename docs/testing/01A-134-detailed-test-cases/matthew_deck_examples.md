# 01A-134 — Multi-Tool and Multi-Turn Examples for Matthew

Prepared for the Sprint 3 presentation/deck handoff required by 01A-134.

## Multi-tool example 1 — Cross-source solar reasoning

**Test case:** TC-134-069
**Question ID:** N-F01
**Question:** Calama has a very high PV potential. Does NASA POWER also show high solar irradiance there over 2011 to 2020?

**Sources:** GSA + NASA POWER
**Expected tools:** 1, 6
**Ground truth:** Verified
**Execution scope:** Sprint 4 end-to-end

### Why this is useful for the deck

This example shows ClimateGPT using two sources for separate but related
evidence:

- GSA provides long-term PV potential.
- NASA POWER provides historical solar irradiance for 2011-2020.

The answer should compare the evidence without treating PV potential and solar
irradiance as the same physical quantity.

### Presentation point

GSA and NASA POWER can contribute complementary solar evidence while retaining
source and variable meaning.

---

## Multi-tool example 2 — Decision-support reasoning

**Test case:** TC-134-074
**Question ID:** N-G01
**Question:** For a solar-powered cold-storage warehouse, which of Lagos,
Nairobi and Cairo has the strongest solar resource, and which was hottest on
average over 2011 to 2020?

**Sources:** GSA + NASA POWER
**Expected tools:** 5, 6
**Ground truth:** Verified
**Execution scope:** Sprint 4 end-to-end

### Why this is useful for the deck

This example demonstrates a more complex decision-oriented question involving:

- multiple locations;
- GSA solar-resource evidence;
- NASA POWER historical temperature evidence; and
- synthesis of separate metrics into a user-facing comparison.

The system should report the solar and temperature evidence separately rather
than combine unlike measurements into one score unless an explicit decision
rule is provided.

### Presentation point

Multi-tool questions can support decisions by assembling separate evidence
while preserving the meaning and provenance of each source.

---

## Multi-turn example 1 — GSA follow-up comparison

**Test case:** TC-134-048
**Question ID:** N-B06
**Asked after:** Q01
**Follow-up question:** And how does that compare with Richmond?

**Source:** GSA
**Expected tool:** 5
**Expected status:** available
**Execution scope:** Sprint 3 component

### What this tests

The second turn depends on the location and metric established in the preceding
question. The system must preserve conversational context instead of treating
the follow-up as an isolated request.

### Pass condition

The prerequisite and follow-up must both succeed. The follow-up must correctly
resolve the implied comparison with Richmond.

---

## Multi-turn example 2 — NASA POWER parameter follow-up

**Test case:** TC-134-068
**Question ID:** N-E07
**Asked after:** N-E04
**Follow-up question:** And what about the daily minimum temperature?

**Source:** NASA POWER
**Expected tool:** 7
**Expected status:** available
**Execution scope:** Sprint 4 end-to-end

### What this tests

The follow-up changes the requested variable to daily minimum temperature while
retaining the location/time context from the preceding question.

### Pass condition

Both turns must pass, and the second turn must resolve the prior context while
requesting the correct NASA POWER temperature variable.

---

## Deck summary

These examples demonstrate four important evaluation behaviors:

1. source-aware multi-tool reasoning;
2. multi-location decision support;
3. conversational context retention; and
4. follow-up parameter changes without losing prior context.

For cross-source examples, GSA PV potential and NASA POWER solar irradiance must
remain separate quantities. They may provide complementary evidence but must
not be directly blended or treated as interchangeable.

## Handoff status

Prepared for Matthew for the 01A-134 deck-support requirement.

Actual delivery/receipt should be recorded separately before marking the
YouTrack handoff criterion complete.
