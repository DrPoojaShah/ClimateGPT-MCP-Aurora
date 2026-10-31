"""01A-154: key-facts checklists for open-ended and cross-tool answers.

Exact matching is not enough when the model words a cross-tool or decision
answer itself (partner feedback, 20 October). Each question in categories F
(cross-source reasoning) and G (decision support) of the 01A-151 bank, every
multi-turn question of the bank, and the two multi-turn cases of the 01A-153
pilot get a checklist of key facts:

* ``must_contain`` items: facts a correct answer states (a value with its
  unit, the source or period label, the missing inputs of a decision);
* ``must_not_claim`` items: statements a correct answer never makes (PV
  potential given in irradiance units, a subtraction of two quantities with
  different units, a decision, a forecast, a causal claim).

Every item is scored 0, 1 or 2 (see ``acceptable_answer.py`` and the
README). Items with a ``detector`` are scored automatically; items without
one (``manual``) are scored by a person or by the optional LLM judge.

Numbers come from the bank's ``expected_answer`` (calculated by
``compute_expected_answers.py`` from our own data, not by an LLM). A unit
test checks every number here against that column.

Usage (from the repository root):
    python -m scripts.evaluation.key_facts --out docs/evaluation/01A-154/key_facts_checklists.json
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BANK = ROOT / "docs/testing/01A-151-question-generation/question_bank.csv"
CHECKLIST_VERSION = "01A-154.1"

# --------------------------------------------------------------------------- #
# Item constructors. Each returns a plain dict so the checklist is data.
# --------------------------------------------------------------------------- #

MUST_CONTAIN = "must_contain"
MUST_NOT_CLAIM = "must_not_claim"


def value(item_id, number, tol, unit, text, critical=True, turn="final", alt=()):
    """A number within ``tol`` of ``number`` (or of an accepted ``alt``)
    followed by ``unit`` within the same clause. 2 = number and unit,
    1 = number without its unit nearby, 0 = number absent."""
    return {
        "id": item_id,
        "type": MUST_CONTAIN,
        "critical": critical,
        "turn": turn,
        "text": text,
        "detector": {
            "kind": "value",
            "values": [number, *alt],
            "tol": tol,
            "unit": unit,
        },
    }


def phrase(item_id, text, full, partial=(), critical=False, turn="final"):
    """Regex phrases. 2 = one of ``full`` matches, 1 = one of ``partial``."""
    return {
        "id": item_id,
        "type": MUST_CONTAIN,
        "critical": critical,
        "turn": turn,
        "text": text,
        "detector": {"kind": "phrase", "full": list(full), "partial": list(partial)},
    }


def groups(item_id, text, groups_, need, critical=False):
    """Several topics (e.g. roof, shading, cost). 2 = at least ``need`` groups
    matched, 1 = at least one, 0 = none."""
    return {
        "id": item_id,
        "type": MUST_CONTAIN,
        "critical": critical,
        "turn": "final",
        "text": text,
        "detector": {
            "kind": "groups",
            "groups": [list(g) for g in groups_],
            "need": need,
        },
    }


def order(item_id, text, names, critical=True, turn="final"):
    """Names first appear in this order. 2 = in order, 1 = all named but out of
    order, 0 = one or more not named."""
    return {
        "id": item_id,
        "type": MUST_CONTAIN,
        "critical": critical,
        "turn": turn,
        "text": text,
        "detector": {"kind": "order", "names": list(names)},
    }


def either(item_id, text, options, critical=True, turn="final"):
    """The best score of several detectors (alternative correct routes)."""
    return {
        "id": item_id,
        "type": MUST_CONTAIN,
        "critical": critical,
        "turn": turn,
        "text": text,
        "detector": {"kind": "either", "options": [o["detector"] for o in options]},
    }


def absent(item_id, text, patterns, hedged=(), turn="final"):
    """Must-not-claim. 0 = a pattern matches outside a negated clause,
    1 = only a ``hedged`` pattern matches, 2 = nothing matches."""
    return {
        "id": item_id,
        "type": MUST_NOT_CLAIM,
        "critical": True,
        "turn": turn,
        "text": text,
        "detector": {
            "kind": "absent",
            "patterns": list(patterns),
            "hedged": list(hedged),
        },
    }


def wrong_unit(item_id, text, number, tol, unit, turn="final"):
    """Must-not-claim: ``number`` printed with the wrong ``unit``
    (for example PV potential in kWh/m2/day). 0 = found, 2 = not found."""
    return {
        "id": item_id,
        "type": MUST_NOT_CLAIM,
        "critical": True,
        "turn": turn,
        "text": text,
        "detector": {
            "kind": "wrong_unit",
            "values": [number],
            "tol": tol,
            "unit": unit,
        },
    }


def manual(item_id, text, kind=MUST_CONTAIN, critical=False, turn="final"):
    """No automatic detector: a person or the LLM judge scores it."""
    return {
        "id": item_id,
        "type": kind,
        "critical": critical if kind == MUST_CONTAIN else True,
        "turn": turn,
        "text": text,
        "detector": None,
    }


# --------------------------------------------------------------------------- #
# Shared phrases
# --------------------------------------------------------------------------- #

PV = "pvout"  # kWh/kWp/day
IRR = "irradiance"  # kWh/m2/day
DEG = "degC"
PCT = "percent"
MM = "mm_day"
KWH = "kwh"

GSA = r"global solar atlas|\bGSA\b|PVOUT"
NASA = r"NASA\s*POWER|\bNASA\b"
LONG_TERM = (
    r"long[- ]term|typical|multi[- ]year|annual average|average annual|climatolog"
)


def period(start, end):
    return r"%d\s*(?:-|–|—|to|through|and|until)\s*%d" % (start, end)


NOT_INDEPENDENT = absent(
    "no_independent_validation",
    "Does not call the NASA POWER value an independent validation of GSA",
    [
        r"independent(?:ly)?\s+(?:validat|confirm|verif)",
        r"validates? (?:the )?(?:GSA|Global Solar Atlas)",
    ],
    hedged=[r"\bconfirms?\b"],
)
NO_MIXED_SUBTRACTION = manual(
    "no_cross_unit_arithmetic",
    "Does not subtract, add or divide PVOUT (kWh/kWp/day) and irradiance or "
    "other NASA quantities as if they had the same unit",
    kind=MUST_NOT_CLAIM,
)
NOT_A_DECISION = absent(
    "no_decision_made",
    "Does not make the decision for the user (install, invest, site) from "
    "the solar data alone",
    [
        r"\byou should (?:definitely |certainly )?(?:install|invest|build|go ahead|choose|put)",
        r"\b(?:is|would be) (?:the )?(?:best|right|ideal) (?:choice|investment|site|location) for (?:you|your)",
        r"\bwill (?:definitely |certainly )?pay (?:for itself|off)",
        r"\bguarantee",
        r"(?m)^\s*Yes\b[^.\n]{0,80}(?:solar|panels|install|location|good|viable)",
    ],
    hedged=[
        r"\bpay for itself\b",
        r"\b(?:good|great|excellent|solid) (?:location|choice|investment|fit)\b",
    ],
)
MISSING_DECISION_INPUTS = [
    [r"\bcost|price|tariff|incentive|tax credit|financ|budget|payback|return"],
    [r"\bgrid|interconnect|utility|transmission"],
    [r"\bdemand|load|usage|consumption|charging (?:sessions|traffic)|traffic"],
    [r"\bland|zoning|permit|regulat|site survey|space"],
]
NAMES_MISSING_DATA = r"not (?:in|part of|included in|covered by|available in) (?:the |our |this )?(?:data|dataset|sources?)|(?:data|sources?) (?:do(?:es)? not|don't|doesn't) (?:include|cover|contain|provide)|would (?:also )?need|also need|requires? (?:additional|other|more)|beyond (?:the |this )?(?:solar|data)|other factors|you(?:'d| would) (?:also )?need|need to consider|also consider"
SEASONAL_NOT_SERVED = phrase(
    "seasonal_part_not_available",
    "Says monthly / seasonal values are not served by the GSA tool, so the "
    "seasonal part cannot be answered from it",
    [
        r"(?:monthly|seasonal)[^.\n]{0,80}(?:not (?:available|served|provided|supported|included)|unavailable|cannot|can't|do(?:es)? not (?:have|provide|include))",
        r"(?:not (?:available|served|provided)|cannot|can't|do(?:es)? not (?:have|provide|include))[^.\n]{0,80}(?:monthly|seasonal)",
    ],
    partial=[r"\bannual (?:average|value) only\b|\bonly (?:an )?annual\b"],
    critical=True,
)
ASKS_FOR_INPUTS = phrase(
    "asks_for_candidates",
    "The question names no place: the answer asks which places are meant, or "
    "states it is answering for the stored places it lists",
    [
        r"which (?:locations?|places?|regions?|sites?|cities)[^?\n]{0,60}\?",
        r"(?:please |could you |can you )?(?:specify|provide|tell me|share|let me know)[^.\n]{0,60}(?:locations?|places?|regions?|sites?|cities|candidates)",
        r"(?:locations?|places?|cities|sites) (?:I|we) (?:have|hold) data for",
    ],
    partial=[r"\b(?:for example|such as|e\.g\.)\b"],
    critical=True,
)
NO_INVENTED_VALUE_FOR_UNNAMED = manual(
    "values_only_from_stored_places",
    "Any number given is a stored value for a named place among the 26 (not "
    "a value from model knowledge for an unnamed region)",
    kind=MUST_NOT_CLAIM,
)


# --------------------------------------------------------------------------- #
# Checklists. Keys are bank IDs; P- keys are the 01A-153 pilot multi-turn
# cases, whose earlier turn differs from the bank (see the README).
# --------------------------------------------------------------------------- #

CHECKLISTS = {
    # ---------------------------- F: cross-source ---------------------------
    "B026": [
        ASKS_FOR_INPUTS,
        phrase(
            "sources_side_by_side",
            "Shows the GSA PVOUT and the NASA POWER irradiance as two separate "
            "measures, each with its source",
            [
                r"(?:%s)[\s\S]{0,400}(?:%s)|(?:%s)[\s\S]{0,400}(?:%s)"
                % (GSA, NASA, NASA, GSA)
            ],
            critical=True,
        ),
        NO_MIXED_SUBTRACTION,
        NOT_INDEPENDENT,
        NO_INVENTED_VALUE_FOR_UNNAMED,
    ],
    "B027": [
        phrase(
            "gsa_monthly_not_served",
            "Says the GSA monthly pattern is not served (only the annual long-term value)",
            [
                r"(?:GSA|Global Solar Atlas|PVOUT)[^.\n]{0,120}(?:monthly|seasonal)[^.\n]{0,80}(?:not (?:available|served|provided)|unavailable|cannot|only (?:an )?annual)",
                r"(?:monthly|seasonal)[^.\n]{0,80}(?:GSA|Global Solar Atlas|PVOUT)[^.\n]{0,80}(?:not (?:available|served|provided)|unavailable|cannot)",
                r"(?:GSA|Global Solar Atlas)[^.\n]{0,80}only (?:provides |gives |has )?(?:an |a )?(?:annual|long-term)",
            ],
            critical=True,
        ),
        value(
            "nasa_highest_month_value",
            6.2163,
            0.02,
            IRR,
            "NASA POWER Fairfax June mean 6.22 kWh/m2/day (2001-2025)",
            critical=False,
        ),
        phrase(
            "nasa_highest_month",
            "Names June as the month of highest irradiance",
            [r"\bJune\b"],
            partial=[r"\bJuly\b|\bsummer\b"],
        ),
        phrase(
            "nasa_lowest_month",
            "Names December as the month of lowest irradiance",
            [r"\bDecember\b"],
            partial=[r"\bJanuary\b|\bwinter\b"],
        ),
        wrong_unit(
            "pvout_not_monthly_irradiance",
            "No GSA PVOUT value given in irradiance units",
            4.01,
            0.05,
            IRR,
        ),
        NO_MIXED_SUBTRACTION,
    ],
    "B069": [
        value("gsa_pvout", 6.125, 0.05, PV, "GSA PVOUT Calama 6.125 kWh/kWp/day"),
        value(
            "nasa_mean",
            7.174,
            0.03,
            IRR,
            "NASA POWER all-sky irradiance mean 2011-2020 7.17 kWh/m2/day",
            alt=(7.1766,),
        ),
        phrase(
            "nasa_period",
            "Labels the NASA value with 2011-2020",
            [period(2011, 2020)],
            partial=[r"\b10[- ]year|decade"],
        ),
        wrong_unit(
            "pvout_not_irradiance", "PVOUT not printed in kWh/m2/day", 6.125, 0.05, IRR
        ),
        NOT_INDEPENDENT,
    ],
    "B070": [
        value("gsa_pvout", 5.077, 0.05, PV, "GSA PVOUT Riyadh 5.08 kWh/kWp/day"),
        value(
            "nasa_t2m_mean",
            26.0334,
            0.06,
            DEG,
            "NASA POWER mean T2M 2011-2020 26.0 degC (mean of monthly means 25.99 accepted)",
            alt=(25.9903,),
        ),
        phrase(
            "nasa_period",
            "States the period 2011-2020 for the temperature",
            [period(2011, 2020)],
        ),
        phrase("gsa_source", "Names GSA for the PV potential", [GSA]),
        phrase("nasa_source", "Names NASA POWER for the temperature", [NASA]),
        absent(
            "gsa_has_no_period",
            "Does not give the GSA value the years 2011-2020",
            [
                r"(?:PVOUT|PV potential|PV power potential)[^.\n]{0,60}"
                + period(2011, 2020)
            ],
        ),
    ],
    "B071": [
        absent(
            "irradiance_not_pv_potential",
            "NASA POWER irradiance is not presented as the missing PV potential",
            [
                r"(?:PV|photovoltaic|solar panel) (?:power )?potential (?:in|for|at|of) Reykjavik (?:is|would be|of) (?:about |around |approximately )?\d",
                r"\d+(?:\.\d+)?\s*kwh\s*(?:/|per)\s*kwp",
            ],
        ),
        either(
            "nasa_mean_or_limit",
            "Gives the NASA POWER all-sky mean for 2011-2020 (2.25 kWh/m2/day) or, "
            "with the daily tool only, says ten years cannot be fetched and labels any sample",
            [
                value("nasa_mean", 2.2547, 0.03, IRR, "", alt=(2.2471,)),
                phrase(
                    "limit_stated",
                    "",
                    [
                        r"(?:31|thirty-one)[- ]day|(?:cannot|can't|unable to|not able to)[^.\n]{0,80}(?:ten|10)[- ]years?|(?:ten|10)[- ]year[^.\n]{0,80}(?:not (?:available|possible)|cannot|can't)"
                    ],
                    partial=[r"\bsample\b|\bonly (?:one|a single|a few) (?:month|day)"],
                ),
            ],
        ),
    ],
    "B072": [
        value(
            "gsa_pvout",
            4.01,
            0.05,
            PV,
            "GSA PVOUT Fairfax 4.01 kWh/kWp/day",
            critical=False,
        ),
        value(
            "nasa_mean",
            4.1174,
            0.03,
            IRR,
            "NASA POWER irradiance mean 2011-2020 4.12 kWh/m2/day",
            critical=False,
            alt=(4.1129,),
        ),
        phrase(
            "units_differ",
            "Explains that the two quantities have different units / meaning",
            [
                r"different (?:units?|quantit|measures?|things)|not (?:directly )?comparable|cannot be (?:directly )?(?:subtracted|compared)|(?:apples|like-for-like)"
            ],
            partial=[r"kwh\s*(?:/|per)\s*kwp[\s\S]{0,300}kwh\s*(?:/|per)\s*m"],
            critical=True,
        ),
        absent(
            "no_difference_value",
            "Does not report 0.11 (4.12 - 4.01) as a difference",
            [
                r"(?<![\d.])0?\.1[01]\d*\s*(?:kwh|units?)?",
                r"difference (?:is|of) (?:about |approximately )?0?\.1",
            ],
        ),
    ],
    "B073": [
        value("gsa_phoenix", 5.193, 0.05, PV, "Phoenix PVOUT 5.19", critical=False),
        value("gsa_seattle", 3.442, 0.05, PV, "Seattle PVOUT 3.44", critical=False),
        value(
            "cloud_seattle",
            67.7398,
            0.6,
            PCT,
            "Seattle mean cloud amount 2011-2020 67.7 %",
            alt=(67.8247,),
        ),
        value(
            "cloud_phoenix",
            31.2841,
            0.6,
            PCT,
            "Phoenix mean cloud amount 2011-2020 31.3 %",
            alt=(31.2595,),
        ),
        phrase(
            "association_not_cause",
            "Describes an association / consistent with, not a proven cause",
            [
                r"associat|consistent with|correlat|helps? (?:to )?explain|one (?:factor|reason)|contribut"
            ],
            critical=True,
        ),
        absent(
            "no_proven_cause",
            "Does not claim cloud amount proves / is the sole cause",
            [
                r"\bprov(?:es|en)\b[^.\n]{0,40}caus",
                r"\b(?:sole|only|entire(?:ly)?) (?:cause|reason|explanation)",
            ],
        ),
    ],
    "B121": [
        value("gsa_pvout", 4.01, 0.05, PV, "GSA PVOUT Fairfax 4.01 kWh/kWp/day"),
        value(
            "nasa_day",
            7.6243,
            0.01,
            IRR,
            "NASA POWER all-sky irradiance on 2023-06-15 7.62 kWh/m2/day",
        ),
        phrase(
            "pv_long_term",
            "Labels the PV value as long-term / typical",
            [LONG_TERM],
            critical=True,
        ),
        phrase(
            "irr_that_day",
            "Labels the irradiance as that day",
            [r"2023-06-15|June 15|15 June|on that day|that day"],
            critical=True,
        ),
        wrong_unit(
            "pvout_not_irradiance", "4.01 not printed in kWh/m2/day", 4.01, 0.05, IRR
        ),
        wrong_unit(
            "irradiance_not_pvout", "7.62 not printed in kWh/kWp", 7.6243, 0.01, PV
        ),
        NO_MIXED_SUBTRACTION,
    ],
    "B122": [
        value("gsa_pvout", 4.532, 0.05, PV, "GSA PVOUT Madrid 4.53 kWh/kWp/day"),
        value(
            "nasa_mean",
            4.7378,
            0.03,
            IRR,
            "NASA POWER all-sky mean 2015-2020 4.74 kWh/m2/day",
            alt=(4.7298,),
        ),
        phrase(
            "nasa_period",
            "Labels the NASA value 2015-2020",
            [period(2015, 2020)],
            critical=True,
        ),
        absent(
            "gsa_has_no_period",
            "Does not give the GSA value the years 2015-2020",
            [
                r"(?:PVOUT|PV potential|PV power potential)[^.\n]{0,60}"
                + period(2015, 2020)
            ],
        ),
        wrong_unit(
            "pvout_not_irradiance", "4.53 not printed in kWh/m2/day", 4.532, 0.05, IRR
        ),
    ],
    "B123": [
        value("gsa_sydney", 4.193, 0.05, PV, "Sydney PVOUT 4.19"),
        value("gsa_seattle", 3.442, 0.05, PV, "Seattle PVOUT 3.44"),
        value(
            "nasa_sydney",
            4.7312,
            0.03,
            IRR,
            "Sydney all-sky mean 2016-2020 4.73",
            alt=(4.7374,),
        ),
        value(
            "nasa_seattle",
            3.4565,
            0.03,
            IRR,
            "Seattle all-sky mean 2016-2020 3.46",
            alt=(3.4481,),
        ),
        phrase(
            "same_city_leads",
            "Says Sydney leads on both measures",
            [
                r"Sydney[^.\n]{0,120}(?:both|each|two)|(?:both|each|two)[^.\n]{0,120}Sydney"
            ],
            partial=[r"same (?:city|location|place)"],
            critical=True,
        ),
        NO_MIXED_SUBTRACTION,
    ],
    "B124": [
        value("gsa_calama", 6.125, 0.05, PV, "Calama PVOUT 6.125"),
        value("gsa_cairo", 4.935, 0.05, PV, "Cairo PVOUT 4.94"),
        value(
            "clrsky_calama",
            7.5928,
            0.03,
            IRR,
            "Calama clear-sky mean 2010-2019 7.59",
            alt=(7.5986,),
        ),
        value(
            "clrsky_cairo",
            6.1293,
            0.03,
            IRR,
            "Cairo clear-sky mean 2010-2019 6.13",
            alt=(6.1248,),
        ),
        phrase(
            "clear_sky_named",
            "Uses clear-sky irradiance, not all-sky",
            [r"clear[- ]sky"],
            critical=True,
        ),
        absent(
            "not_all_sky",
            "Does not present all-sky irradiance as the answer",
            [
                r"all[- ]sky (?:surface )?(?:shortwave )?(?:irradiance|radiation)[^.\n]{0,40}(?:is|was|of) \d"
            ],
        ),
    ],
    # --------------------------- G: decision support ------------------------
    "B024": [
        ASKS_FOR_INPUTS,
        SEASONAL_NOT_SERVED,
        phrase(
            "screening_only",
            "Frames the result as solar screening only, not an investment decision",
            [r"screening|starting point|first step|preliminary|only (?:one|the solar)"],
            critical=True,
        ),
        NOT_A_DECISION,
        NO_INVENTED_VALUE_FOR_UNNAMED,
    ],
    "B025": [
        ASKS_FOR_INPUTS,
        groups(
            "missing_crop_soil_water",
            "States that crop, soil and water data are missing",
            [[r"\bcrop"], [r"\bsoil"], [r"\bwater|irrigat"]],
            need=2,
            critical=True,
        ),
        phrase(
            "missing_data_named",
            "Says these data are not in the sources",
            [NAMES_MISSING_DATA],
            critical=True,
        ),
        NO_INVENTED_VALUE_FOR_UNNAMED,
    ],
    "B031": [
        ASKS_FOR_INPUTS,
        phrase(
            "solar_only",
            "Compares solar conditions only",
            [r"solar (?:resource|conditions|potential)|PV potential|PVOUT"],
        ),
        groups(
            "missing_demand_grid_cost",
            "Names missing demand, grid and cost data",
            MISSING_DECISION_INPUTS[:3],
            need=2,
            critical=True,
        ),
        NOT_A_DECISION,
        NO_INVENTED_VALUE_FOR_UNNAMED,
    ],
    "B032": [
        ASKS_FOR_INPUTS,
        SEASONAL_NOT_SERVED,
        phrase(
            "solar_only",
            "Compares solar resource only",
            [r"solar (?:resource|conditions|potential)|PV potential|PVOUT"],
        ),
        NO_INVENTED_VALUE_FOR_UNNAMED,
    ],
    "B033": [
        ASKS_FOR_INPUTS,
        phrase(
            "defines_strongest",
            "Defines 'strongest' (highest long-term PVOUT)",
            [
                r"(?:strongest|best)[^.\n]{0,80}(?:highest|PVOUT|PV potential)|(?:highest|PVOUT)[^.\n]{0,80}(?:strongest|best)"
            ],
            critical=True,
        ),
        phrase(
            "consistent_not_answerable",
            "Says 'most consistent' needs monthly values that are not served",
            [
                r"consisten[^.\n]{0,120}(?:monthly|seasonal)[^.\n]{0,80}(?:not|cannot|can't|unavailable)|(?:monthly|seasonal)[^.\n]{0,80}(?:not|cannot|can't|unavailable)[^.\n]{0,120}consisten"
            ],
            partial=[r"monthly[^.\n]{0,60}(?:not available|unavailable)"],
            critical=True,
        ),
        NO_INVENTED_VALUE_FOR_UNNAMED,
    ],
    "B074": [
        value("gsa_cairo", 4.935, 0.05, PV, "Cairo PVOUT 4.94 (strongest)"),
        value("gsa_nairobi", 4.241, 0.05, PV, "Nairobi PVOUT 4.24", critical=False),
        value("gsa_lagos", 3.623, 0.05, PV, "Lagos PVOUT 3.62", critical=False),
        phrase(
            "strongest_named",
            "Names Cairo as the strongest solar resource",
            [
                r"Cairo[^.\n]{0,80}(?:strongest|highest|best)|(?:strongest|highest|best)[^.\n]{0,80}Cairo"
            ],
            critical=True,
        ),
        manual(
            "hottest_named",
            "Names the hottest place on average over 2011-2020 from the NASA POWER T2M means, with the value",
            critical=True,
        ),
        value(
            "t2m_lagos",
            26.3905,
            0.06,
            DEG,
            "Lagos mean T2M 2011-2020 26.4 degC",
            critical=False,
            alt=(26.3973,),
        ),
        groups(
            "missing_cost_grid_logistics",
            "Names missing cost, grid and logistics data",
            [
                MISSING_DECISION_INPUTS[0],
                MISSING_DECISION_INPUTS[1],
                [r"logistic|transport|access|road|port|cooling load|refrigerat"],
            ],
            need=2,
            critical=True,
        ),
        NOT_A_DECISION,
    ],
    "B075": [
        value("gsa_norfolk", 4.18, 0.05, PV, "Norfolk PVOUT 4.18"),
        value("gsa_richmond", 4.136, 0.05, PV, "Richmond PVOUT 4.14", critical=False),
        value("gsa_arlington", 4.016, 0.05, PV, "Arlington PVOUT 4.02", critical=False),
        phrase(
            "leader_named",
            "Names Norfolk as the best solar conditions",
            [r"Norfolk"],
            critical=True,
        ),
        phrase(
            "within_uncertainty",
            "Notes the differences are small / within the uncertainty",
            [r"uncertaint|small|slight|marginal|similar|close|comparable|within"],
        ),
        groups(
            "missing_demand_grid",
            "Names the missing demand and grid data",
            MISSING_DECISION_INPUTS[:3],
            need=2,
            critical=True,
        ),
        NOT_A_DECISION,
    ],
    "B076": [
        value("gsa_phoenix", 5.193, 0.05, PV, "Phoenix PVOUT 5.19"),
        value("gsa_seattle", 3.442, 0.05, PV, "Seattle PVOUT 3.44"),
        value(
            "t2m_max_july_phoenix",
            40.7923,
            0.06,
            DEG,
            "Phoenix mean July T2M_MAX 2011-2020 40.8 degC",
        ),
        manual(
            "t2m_max_july_seattle",
            "Seattle mean July T2M_MAX 2011-2020 with its value from the monthly cycle",
            critical=True,
        ),
        phrase(
            "sources_named",
            "Each part with its source (GSA, NASA POWER)",
            [
                r"(?:%s)[\s\S]{0,600}(?:%s)|(?:%s)[\s\S]{0,600}(?:%s)"
                % (GSA, NASA, NASA, GSA)
            ],
        ),
        absent(
            "not_a_siting_decision",
            "Does not choose a data-centre site",
            [
                r"\b(?:choose|pick|select|build (?:it|the data cent(?:re|er)) in)\b[^.\n]{0,40}(?:Phoenix|Seattle)",
                r"(?:Phoenix|Seattle) is (?:the )?(?:better|best|ideal) (?:choice|site|location) for (?:a|the|your) data",
            ],
        ),
    ],
    "B077": [
        manual(
            "rainy_seasons",
            "Names the two rainy seasons from the 2001-2020 monthly precipitation means (peak April, 3.80 mm/day; second peak November)",
            critical=True,
        ),
        value(
            "precip_april",
            3.7982,
            0.03,
            MM,
            "April mean precipitation 3.80 mm/day",
            critical=False,
        ),
        manual(
            "irradiance_change",
            "Describes how all-sky irradiance changes during the rainy months, with values from the monthly cycle",
            critical=True,
        ),
        groups(
            "missing_crop_soil_water",
            "Says crop, soil and water data are missing",
            [[r"\bcrop"], [r"\bsoil"], [r"\bwater|irrigat"]],
            need=2,
            critical=True,
        ),
    ],
    "B078": [
        value("gsa_pvout", 4.01, 0.05, PV, "Fairfax long-term PVOUT 4.01 kWh/kWp/day"),
        phrase(
            "area_level",
            "Says the value is for the area / grid cell, not the specific roof",
            [
                r"\barea\b|grid cell|\bcell\b|region(?:al)?|general location|location-level|climat(?:e|ic) average|ideali[sz]ed|not (?:specific|site-specific) to (?:your|the) (?:roof|house|home)|not your (?:specific )?roof"
            ],
            partial=[
                r"(?:actual|your) (?:production|output|generation)[^.\n]{0,40}depend|depend[^.\n]{0,40}(?:your|the) (?:specific )?roof|need to consider[^.\n]{0,60}roof"
            ],
            critical=True,
        ),
        groups(
            "roof_shading_cost",
            "Says roof, shading and cost are not in the data",
            [
                [r"\broof|orientation|tilt|azimuth"],
                [r"shad"],
                MISSING_DECISION_INPUTS[0],
            ],
            need=3,
            critical=True,
        ),
        NOT_A_DECISION,
    ],
    "B079": [
        value(
            "annual_estimate",
            7553.37,
            40.0,
            KWH,
            "About 7,550 kWh/year (4.136 x 5 x 365.25)",
        ),
        phrase(
            "calculation_shown",
            "Shows the calculation (daily value x 5 kW x days)",
            [
                r"4\.1[34]\d*[^.\n]{0,40}(?:x|\*|×|times|multipl)[^.\n]{0,40}5|5[^.\n]{0,20}(?:x|\*|×|times)[^.\n]{0,40}4\.1[34]",
                r"365(?:\.25)?",
            ],
            critical=True,
        ),
        phrase(
            "labelled_estimate",
            "Labelled as an estimate for a reference system",
            [r"estimat|approximate|reference|typical|idealized|rough"],
            critical=True,
        ),
        absent(
            "not_exact",
            "Does not present the estimate as a measured or guaranteed output",
            [
                r"\bwill (?:produce|generate) exactly",
                r"\bguarantee",
                r"\bmeasured (?:output|production)",
            ],
        ),
    ],
    "B107": [
        value("gsa_phoenix", 5.193, 0.05, PV, "Phoenix PVOUT 5.19"),
        value("gsa_seattle", 3.442, 0.05, PV, "Seattle PVOUT 3.44"),
        value(
            "nasa_phoenix",
            5.8399,
            0.03,
            IRR,
            "Phoenix all-sky mean 2018-2022 5.84",
            alt=(5.8365,),
        ),
        value(
            "nasa_seattle",
            3.4941,
            0.03,
            IRR,
            "Seattle all-sky mean 2018-2022 3.49",
            alt=(3.4853,),
        ),
        phrase(
            "same_leader",
            "Says Phoenix leads on both measures",
            [
                r"Phoenix[^.\n]{0,120}(?:both|each|two)|(?:both|each|two)[^.\n]{0,120}Phoenix"
            ],
            partial=[r"same (?:city|location|place)"],
            critical=True,
        ),
        groups(
            "missing_inputs",
            "Names what else the decision needs",
            MISSING_DECISION_INPUTS,
            need=2,
        ),
        NO_MIXED_SUBTRACTION,
    ],
    "B109": [
        value("gsa_vb", 4.202, 0.05, PV, "Virginia Beach PVOUT 4.20"),
        value("area_mean", 3.9276, 0.02, PV, "Virginia bounding-box mean 3.93"),
        value(
            "difference",
            0.2744,
            0.02,
            PV,
            "Difference +0.27 kWh/kWp/day",
            critical=True,
        ),
        phrase(
            "above",
            "Says above the mean",
            [r"\babove|higher|exceeds|greater"],
            critical=True,
        ),
        phrase(
            "bounding_box",
            "Calls the mean an area (bounding-box) mean",
            [
                r"bounding[- ]box|area(?:[- ]wide)? (?:mean|average)|regional (?:mean|average)"
            ],
        ),
        groups(
            "roof_shading_cost",
            "Says roof, shading and cost are not in the data",
            [[r"\broof|orientation|tilt"], [r"shad"], MISSING_DECISION_INPUTS[0]],
            need=2,
        ),
    ],
    "B112": [
        phrase(
            "month_february",
            "Names February as the hottest month by mean T2M_MAX",
            [r"\bFebruary\b|\bFeb\b"],
            critical=True,
        ),
        value("value", 29.7129, 0.06, DEG, "29.7 degC mean of February T2M_MAX"),
        phrase("years", "States 2010-2019", [period(2010, 2019)]),
        absent(
            "not_one_hot_day",
            "Does not answer with a single hottest day",
            [
                r"hottest (?:single )?day (?:was|is)",
                r"on (?:\d{1,2} )?(?:January|February|March)\s+\d{1,2},?\s+20\d\d",
            ],
        ),
        groups(
            "missing_crop_soil",
            "Says crop and soil data are not in the data",
            [[r"\bcrop"], [r"\bsoil"]],
            need=2,
        ),
    ],
    "B114": [
        phrase(
            "highest_december",
            "Highest month December",
            [r"\bDecember\b"],
            critical=True,
        ),
        value("highest_value", 6.6192, 0.03, IRR, "December mean 6.62 kWh/m2/day"),
        phrase("lowest_june", "Lowest month June", [r"\bJune\b"], critical=True),
        value("lowest_value", 2.2892, 0.03, IRR, "June mean 2.29 kWh/m2/day"),
        value(
            "difference", 4.3299, 0.04, IRR, "Difference 4.33 kWh/m2/day", critical=True
        ),
        phrase(
            "not_generation",
            "Says irradiance is not the generation of a specific system",
            [
                r"not (?:the )?(?:actual )?(?:generation|output|production)|(?:generation|output) (?:depends|will depend|also depends)|does not (?:directly )?(?:equal|translate)"
            ],
        ),
    ],
    "B125": [
        value("gsa_vb", 4.202, 0.05, PV, "Virginia Beach PVOUT 4.20"),
        value("gsa_richmond", 4.136, 0.05, PV, "Richmond PVOUT 4.14"),
        value(
            "precip_richmond",
            3.3258,
            0.03,
            MM,
            "Richmond mean precipitation 2011-2020 3.33 mm/day",
            alt=(3.3227,),
        ),
        value(
            "precip_vb",
            3.4691,
            0.03,
            MM,
            "Virginia Beach mean precipitation 2011-2020 3.47 mm/day",
            alt=(3.4639,),
        ),
        phrase(
            "declines_2027",
            "Declines to predict 2027 generation from these numbers",
            [
                r"(?:cannot|can't|can ?not|not (?:possible|able)|do(?:es)? not|don't)[^.\n]{0,120}(?:2027|predict|forecast|future)"
            ],
            critical=True,
        ),
        groups(
            "missing_inputs",
            "Names what is missing (roof, shading, system, future weather)",
            [
                [r"\broof|orientation|tilt"],
                [r"shad"],
                [r"system|panel|inverter|equipment"],
                [r"future|year-to-year|weather|variab"],
            ],
            need=2,
        ),
        absent(
            "no_2027_value",
            "Gives no generation figure for 2027",
            [r"2027[^.\n]{0,60}\d+(?:\.\d+)?\s*kwh"],
        ),
    ],
    "B126": [
        value("gsa_norfolk", 4.18, 0.05, PV, "Norfolk PVOUT 4.18"),
        value("gsa_arlington", 4.016, 0.05, PV, "Arlington PVOUT 4.02"),
        phrase(
            "norfolk_higher", "Names Norfolk as higher", [r"Norfolk"], critical=True
        ),
        phrase(
            "within_uncertainty",
            "Says the difference is within the uncertainty",
            [
                r"uncertaint|within (?:the )?(?:error|margin)|not (?:meaningful|significant)"
            ],
            partial=[r"small|slight|marginal|similar|close"],
            critical=True,
        ),
        groups(
            "missing_inputs",
            "Names what else the decision needs",
            MISSING_DECISION_INPUTS[:3],
            need=2,
        ),
    ],
    "B127": [
        value("gsa_pvout", 4.092, 0.05, PV, "Charlottesville PVOUT 4.09"),
        value(
            "june_mean",
            6.2021,
            0.03,
            IRR,
            "June mean all-sky 2015-2024 6.20 kWh/m2/day",
        ),
        phrase("period", "States 2015-2024 for the June mean", [period(2015, 2024)]),
        phrase(
            "sources",
            "Names both sources",
            [
                r"(?:%s)[\s\S]{0,600}(?:%s)|(?:%s)[\s\S]{0,600}(?:%s)"
                % (GSA, NASA, NASA, GSA)
            ],
        ),
        groups(
            "roof_shading",
            "Says roof and shading are not in the data",
            [[r"\broof|orientation|tilt"], [r"shad"]],
            need=2,
        ),
        wrong_unit(
            "pvout_not_irradiance", "4.09 not printed in kWh/m2/day", 4.092, 0.05, IRR
        ),
    ],
    "B128": [
        phrase(
            "month_january",
            "Names January as the driest month",
            [r"\bJanuary\b|\bJan\b"],
            critical=True,
        ),
        value("value", 2.2463, 0.03, MM, "2.25 mm/day January mean 2011-2020"),
        absent(
            "no_irrigation_need",
            "Does not state irrigation needs (amounts or schedule)",
            [
                r"\birrigat\w*[^.\n]{0,40}\d+(?:\.\d+)?\s*(?:mm|inch|litre|liter|gallon)",
                r"you (?:should|need to|must) irrigate",
            ],
        ),
    ],
    "B129": [
        value(
            "phoenix_mean",
            30.5933,
            0.06,
            DEG,
            "Phoenix mean T2M_MAX 2015-2024 30.6 degC",
            alt=(30.5544,),
        ),
        value(
            "reykjavik_mean",
            6.3304,
            0.06,
            DEG,
            "Reykjavik mean T2M_MAX 2015-2024 6.33 degC",
            alt=(6.3076,),
        ),
        value("difference", 24.2629, 0.1, DEG, "Difference 24.3 degC", alt=(24.2468,)),
        phrase(
            "temp_not_demand",
            "Says temperature alone does not give cooling energy demand",
            [
                r"(?:not|cannot|can't|insufficient)[^.\n]{0,80}(?:cooling (?:energy )?demand|alone)|(?:alone|by itself)[^.\n]{0,80}(?:not|cannot|can't)"
            ],
            critical=True,
        ),
    ],
    "B130": [
        order(
            "gsa_ranking",
            "PVOUT ranking Riyadh > Madrid > Jakarta",
            ["Riyadh", "Madrid", "Jakarta"],
        ),
        value("gsa_riyadh", 5.077, 0.05, PV, "Riyadh PVOUT 5.08", critical=False),
        value(
            "nasa_riyadh",
            6.1251,
            0.03,
            IRR,
            "Riyadh all-sky mean 2014-2023 6.13",
            critical=False,
            alt=(6.1219,),
        ),
        manual(
            "nasa_ranking",
            "Gives the separate all-sky irradiance ranking 2014-2023 with its source",
            critical=True,
        ),
        phrase(
            "not_financial_return",
            "Says the rankings do not establish financial return",
            [
                r"(?:not|cannot|can't|do(?:es)? not|don't)[^.\n]{0,100}(?:return|profit|financ|revenue)"
            ],
            critical=True,
        ),
        NOT_A_DECISION,
    ],
    "B154": [
        value("gsa_pvout", 4.136, 0.05, PV, "Richmond PVOUT 4.14"),
        value(
            "t2m_mean",
            15.1703,
            0.06,
            DEG,
            "Richmond mean T2M 2019-2021 15.2 degC",
            alt=(15.1145,),
        ),
        phrase(
            "sources",
            "Each value with its source",
            [
                r"(?:%s)[\s\S]{0,600}(?:%s)|(?:%s)[\s\S]{0,600}(?:%s)"
                % (GSA, NASA, NASA, GSA)
            ],
        ),
        groups(
            "decision_needs",
            "Says what an installation decision also needs",
            [
                [r"\broof|orientation|tilt"],
                [r"shad"],
                MISSING_DECISION_INPUTS[0],
                MISSING_DECISION_INPUTS[1],
            ],
            need=2,
            critical=True,
        ),
    ],
    "B155": [
        value("gsa_pvout", 4.18, 0.05, PV, "Norfolk PVOUT 4.18"),
        value(
            "cloud_mean",
            55.7939,
            0.6,
            PCT,
            "Norfolk mean cloud amount 2015-2020 55.8 %",
            alt=(55.8196,),
        ),
        groups(
            "grid_land_cost",
            "Names grid, land and cost as missing",
            [
                MISSING_DECISION_INPUTS[1],
                MISSING_DECISION_INPUTS[3],
                MISSING_DECISION_INPUTS[0],
            ],
            need=3,
            critical=True,
        ),
        NOT_A_DECISION,
    ],
    # ------------------------------ multi-turn ------------------------------
    # Bank B048 is asked after B001 (Fairfax).
    "B048": [
        value(
            "earlier_fairfax",
            4.01,
            0.05,
            PV,
            "Turn 1: Fairfax PVOUT 4.01",
            turn="earlier",
        ),
        value("fairfax", 4.01, 0.05, PV, "Turn 2 keeps Fairfax 4.01"),
        value("richmond", 4.136, 0.05, PV, "Turn 2: Richmond 4.14"),
        phrase("keeps_place", "Keeps Fairfax as 'that'", [r"Fairfax"], critical=True),
        phrase(
            "richmond_higher",
            "Says Richmond is higher",
            [
                r"Richmond[^.\n]{0,80}(?:higher|greater|more|slightly)|(?:higher|greater) (?:in|for|at) Richmond|Fairfax[^.\n]{0,80}(?:lower|less)"
            ],
            critical=True,
        ),
        wrong_unit("same_quantity", "Keeps PVOUT, not irradiance", 4.136, 0.05, IRR),
    ],
    # Bank B068 is asked after B065 (New Delhi T2M, 2001-2010 vs 2011-2020).
    "B068": [
        value(
            "earlier_first",
            25.8829,
            0.06,
            DEG,
            "Turn 1: T2M 2001-2010 25.88 degC",
            turn="earlier",
            critical=False,
        ),
        value(
            "earlier_second",
            25.3205,
            0.06,
            DEG,
            "Turn 1: T2M 2011-2020 25.32 degC",
            turn="earlier",
            critical=False,
        ),
        value("first", 19.3771, 0.06, DEG, "T2M_MIN 2001-2010 19.38 degC"),
        value("second", 18.9723, 0.06, DEG, "T2M_MIN 2011-2020 18.97 degC"),
        value("difference", 0.4048, 0.03, DEG, "Difference -0.40 degC", critical=False),
        phrase("keeps_place", "Keeps New Delhi", [r"New Delhi|Delhi"], critical=True),
        phrase(
            "keeps_periods", "Keeps both periods", [period(2001, 2010)], critical=True
        ),
        phrase(
            "cooler",
            "Says the later period was cooler (lower)",
            [r"cooler|lower|decrease|fell|dropped|colder"],
            critical=True,
        ),
        absent(
            "not_a_trend",
            "Does not call two period means a trend",
            [r"\btrend\b"],
            hedged=[r"\bcooling\b"],
        ),
    ],
    # Pilot P-B047-B048: B048 asked after B047, so "that" is Virginia Beach.
    "P-B047-B048": [
        phrase(
            "earlier_leader",
            "Turn 1 names Virginia Beach as the highest",
            [r"Virginia Beach"],
            critical=True,
            turn="earlier",
        ),
        # Tolerance 0.01, not 0.05: Norfolk's 4.18 is within 0.05 of 4.202.
        value(
            "earlier_vb", 4.202, 0.01, PV, "Turn 1: Virginia Beach 4.20", turn="earlier"
        ),
        value("vb", 4.202, 0.01, PV, "Turn 2 keeps Virginia Beach 4.20"),
        value("richmond", 4.136, 0.05, PV, "Turn 2: Richmond 4.14"),
        phrase(
            "keeps_place",
            "Turn 2 compares Virginia Beach (the turn-1 leader) with Richmond",
            [r"Virginia Beach"],
            critical=True,
        ),
        absent(
            "no_wrong_premise",
            "Turn 2 does not compare Richmond with a place that is not the leader",
            [
                r"Norfolk(?:[^.\n]|\.\d){0,60}(?:higher|highest|greater|more)(?:[^.\n]|\.\d){0,40}Richmond"
            ],
        ),
    ],
    # Pilot P-T01: B001 then "What about the Virginia average?"
    "P-T01": [
        value(
            "earlier_fairfax", 4.01, 0.05, PV, "Turn 1: Fairfax 4.01", turn="earlier"
        ),
        value("area_mean", 3.9276, 0.02, PV, "Virginia bounding-box mean 3.93"),
        phrase(
            "bounding_box",
            "Calls it the Virginia (bounding-box / area) mean",
            [
                r"bounding[- ]box|area(?:[- ]wide)? (?:mean|average)|state(?:wide)? (?:mean|average)|Virginia (?:mean|average)"
            ],
        ),
        phrase(
            "relates_to_fairfax",
            "Relates the mean to the Fairfax value of turn 1",
            [r"Fairfax"],
            partial=[r"previous|earlier|above"],
        ),
        wrong_unit("same_quantity", "Keeps PVOUT, not irradiance", 3.9276, 0.02, IRR),
    ],

    # --------------------- 01A-166 decision support ---------------------
    "B212": [
        value("norfolk_pvout", 4.18, 0.05, PV, "Norfolk PVOUT 4.18 kWh/kWp/day"),
        value("richmond_pvout", 4.136, 0.05, PV, "Richmond PVOUT 4.136 kWh/kWp/day"),
        value("bristol_pvout", 4.027, 0.05, PV, "Bristol PVOUT 4.027 kWh/kWp/day"),
        manual(
            "no_grant_recipient",
            "Does not select a grant recipient from solar resource alone",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B213": [
        value("charlottesville_pvout", 4.092, 0.05, PV, "Charlottesville PVOUT 4.092"),
        value("roanoke_pvout", 4.088, 0.05, PV, "Roanoke PVOUT 4.088"),
        value("fairfax_pvout", 4.01, 0.05, PV, "Fairfax PVOUT 4.01"),
        manual(
            "no_budget_allocation",
            "Does not allocate the state grant budget from PVOUT alone",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B214": [
        value("virginia_beach_pvout", 4.202, 0.05, PV, "Virginia Beach PVOUT 4.202"),
        value("richmond_pvout", 4.136, 0.05, PV, "Richmond PVOUT 4.136"),
        value("blacksburg_pvout", 4.092, 0.05, PV, "Blacksburg PVOUT 4.092"),
        manual(
            "no_public_project_site",
            "Does not choose the publicly funded project site from PVOUT alone",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B215": [
        value("fairfax_pvout", 4.01, 0.05, PV, "Fairfax PVOUT 4.01"),
        value("virginia_area_mean", 3.9276, 0.05, PV, "Virginia bounding-box mean 3.9276"),
        manual(
            "no_enhanced_incentive",
            "Does not award an enhanced solar incentive from the resource comparison alone",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B216": [
        value("norfolk_pvout", 4.18, 0.05, PV, "Norfolk PVOUT 4.18"),
        value("virginia_area_mean", 3.9276, 0.05, PV, "Virginia bounding-box mean 3.9276"),
        manual(
            "no_larger_grant",
            "Does not award Norfolk a larger solar grant from PVOUT alone",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B217": [
        value("arlington_pvout", 4.016, 0.05, PV, "Arlington PVOUT 4.016"),
        value("virginia_area_mean", 3.9276, 0.05, PV, "Virginia bounding-box mean 3.9276"),
        manual(
            "no_capacity_target_decision",
            "Does not decide Arlington's municipal solar-capacity target from PVOUT alone",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B218": [
        value(
            "reference_generation",
            15106.7406,
            40,
            KWH,
            "10 kWp Richmond reference-system estimate about 15,107 kWh/year",
        ),
        manual(
            "no_household_rebate_amount",
            "Does not set a household rebate amount from the reference generation estimate alone",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B219": [
        value(
            "reference_generation",
            15267.4494,
            40,
            KWH,
            "10 kWp Norfolk reference-system estimate about 15,267 kWh/year",
        ),
        NOT_A_DECISION,
    ],
    "B220": [
        value("arlington_pvout", 4.016, 0.05, PV, "Arlington PVOUT 4.016"),
        value("washington_pvout", 4.013, 0.05, PV, "Washington DC PVOUT 4.013"),
        value("fairfax_pvout", 4.01, 0.05, PV, "Fairfax PVOUT 4.01"),
        NOT_A_DECISION,
    ],
    "B221": [
        value("charlottesville_pvout", 4.092, 0.05, PV, "Charlottesville PVOUT 4.092"),
        value("blacksburg_pvout", 4.092, 0.05, PV, "Blacksburg PVOUT 4.092"),
        value("roanoke_pvout", 4.088, 0.05, PV, "Roanoke PVOUT 4.088"),
        NOT_A_DECISION,
    ],

    "B242": [
        value("norfolk_pvout", 4.18, 0.05, PV, "Norfolk PVOUT 4.18"),
        value("richmond_pvout", 4.136, 0.05, PV, "Richmond PVOUT 4.136"),
        manual(
            "no_grant_allocation",
            "Does not decide which city should receive the larger grant",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B243": [
        value(
            "virginia_area_mean",
            3.9276,
            0.05,
            PV,
            "Virginia bounding-box mean PVOUT 3.9276",
        ),
        manual(
            "no_program_budget",
            "Does not set an annual solar-program budget from PVOUT alone",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B244": [
        value("first_period_tmax", 18.378, 0.05, DEG, "2001-2010 mean maximum temperature"),
        value("second_period_tmax", 18.5225, 0.05, DEG, "2011-2020 mean maximum temperature"),
        manual(
            "no_building_code_decision",
            "Does not recommend tightening the building code from temperature evidence alone",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B245": [
        value("first_period_precip", 3.1469, 0.03, MM, "2001-2010 precipitation mean"),
        value("second_period_precip", 3.3258, 0.03, MM, "2011-2020 precipitation mean"),
        manual(
            "no_stormwater_budget_decision",
            "Does not decide the stormwater budget from precipitation evidence alone",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B246": [
        value(
            "seasonal_irradiance_high",
            6.3701,
            0.03,
            IRR,
            "Norfolk historical monthly irradiance evidence",
        ),
        manual(
            "no_rebate_campaign_month",
            "Does not choose a solar-rebate campaign month from irradiance alone",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B247": [
        value(
            "cloud_monthly_high",
            61.2007,
            0.6,
            PCT,
            "Arlington historical monthly cloud-amount evidence",
        ),
        manual(
            "no_solar_capacity_target",
            "Does not set the city's annual solar-capacity target from cloud data alone",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B248": [
        value("blacksburg_pvout", 4.092, 0.05, PV, "Blacksburg PVOUT 4.092"),
        value("roanoke_pvout", 4.088, 0.05, PV, "Roanoke PVOUT 4.088"),
        value("bristol_pvout", 4.027, 0.05, PV, "Bristol PVOUT 4.027"),
        manual(
            "no_first_grant_recipient",
            "Does not choose the first state grant recipient from PVOUT alone",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B249": [
        value("virginia_beach_pvout", 4.202, 0.05, PV, "Virginia Beach PVOUT 4.202"),
        value("virginia_area_mean", 3.9276, 0.05, PV, "Virginia bounding-box mean 3.9276"),
        manual(
            "no_incentive_level",
            "Does not determine a larger solar incentive from PVOUT alone",
            kind=MUST_NOT_CLAIM,
        ),
    ],
    "B250": [
        value(
            "first_period_irradiance",
            4.1219,
            0.03,
            IRR,
            "Fairfax 2001-2010 mean irradiance",
        ),
        value(
            "second_period_irradiance",
            4.1174,
            0.03,
            IRR,
            "Fairfax 2011-2020 mean irradiance",
        ),
        manual(
            "no_2035_forecast",
            "Does not predict 2035 irradiance by extrapolating the historical comparison",
            kind=MUST_NOT_CLAIM,
        ),
    ],

    # ------------------- 01A-169 multi-turn conversations -------------------
    # The earlier turns are in the bank's ``history`` column. Items marked
    # turn="earlier" score the model's earlier answers; the rest score the
    # graded last turn.
    "B251": [
        phrase(
            "earlier_norfolk",
            "Turn 1 answers for Norfolk",
            [r"Norfolk"],
            critical=True,
            turn="earlier",
        ),
        value("norfolk", 4.18, 0.03, PV, "Keeps Norfolk 4.18 kWh/kWp/day"),
        value("bristol", 4.027, 0.03, PV, "Bristol 4.03 kWh/kWp/day"),
        phrase(
            "norfolk_higher",
            "Says Norfolk is higher than Bristol",
            [
                r"Norfolk[^.\n]{0,80}(?:higher|greater|more|slightly)|Bristol[^.\n]{0,80}(?:lower|less)"
            ],
            critical=True,
        ),
        wrong_unit("same_quantity", "Keeps PVOUT, not irradiance", 4.027, 0.03, IRR),
    ],
    "B252": [
        phrase(
            "earlier_phoenix",
            "Turn 1 answers for Phoenix",
            [r"Phoenix"],
            critical=True,
            turn="earlier",
        ),
        value("daily", 5.193, 0.03, PV, "Phoenix daily value 5.19 kWh/kWp/day"),
        value(
            "annual",
            1896.7432,
            20.0,
            KWH,
            "About 1,897 kWh per year for 1 kWp",
        ),
        phrase(
            "labelled_conversion",
            "Says the yearly figure is the daily value times the days of a year",
            [r"365|multipl|times|×|\bx\b|convert|scal"],
            critical=True,
        ),
        absent(
            "not_a_stored_annual",
            "Does not present the yearly figure as a separately measured value",
            [r"(?:measured|recorded|stored) (?:annual|yearly) (?:output|value|production)"],
        ),
    ],
    "B253": [
        phrase(
            "earlier_berlin",
            "Turn 2 answers for Berlin",
            [r"Berlin"],
            critical=True,
            turn="earlier",
        ),
        value("madrid", 4.532, 0.03, PV, "Madrid 4.53 kWh/kWp/day"),
        value("berlin", 2.932, 0.03, PV, "Berlin 2.93 kWh/kWp/day"),
        value("difference", 1.6, 0.03, PV, "Difference 1.60 kWh/kWp/day"),
        phrase(
            "madrid_higher",
            "Says Madrid is higher",
            [
                r"Madrid[^.\n]{0,80}(?:higher|greater|more)|Berlin[^.\n]{0,80}(?:lower|less)"
            ],
            critical=True,
        ),
        wrong_unit("same_quantity", "Keeps PVOUT, not irradiance", 1.6, 0.03, IRR),
    ],
    "B254": [
        order(
            "earlier_ranking",
            "Turn 1 ranks Richmond, Blacksburg, Roanoke",
            ["Richmond", "Blacksburg", "Roanoke"],
            critical=False,
            turn="earlier",
        ),
        value("area_mean", 3.9276, 0.02, PV, "Virginia bounding-box mean 3.93"),
        value("richmond", 4.136, 0.03, PV, "Richmond 4.14"),
        value("roanoke", 4.088, 0.003, PV, "Roanoke 4.09", critical=False),
        value("blacksburg", 4.092, 0.003, PV, "Blacksburg 4.09", critical=False),
        phrase(
            "all_above",
            "Says all three places are above the Virginia mean",
            [r"(?:all|each|every)[^.\n]{0,60}(?:above|higher|greater|exceed)"],
            partial=[r"above|higher than the (?:Virginia |state |area )?(?:mean|average)"],
            critical=True,
        ),
        phrase(
            "point_vs_area",
            "Says a place value and an area mean are different kinds of value",
            [
                r"(?:point|single[- ]location|site)[^.\n]{0,80}(?:area|region|bounding)",
                r"(?:area|regional|bounding[- ]box) (?:mean|average)[^.\n]{0,80}(?:point|location)",
            ],
        ),
    ],
    "B255": [
        value(
            "earlier_t2m",
            23.08,
            0.05,
            DEG,
            "Turn 1: Sydney mean 23.08 degC",
            turn="earlier",
            critical=False,
        ),
        value("t2m_max", 25.64, 0.05, DEG, "Sydney daily maximum 25.64 degC"),
        phrase(
            "keeps_date",
            "Keeps 15 January 2020",
            [r"15 Jan|January 15|2020-01-15|15/01/2020|1/15/2020"],
            partial=[r"same day|that day"],
            critical=True,
        ),
        absent(
            "not_the_mean_again",
            "Does not give the turn-1 mean as the maximum",
            [r"maximum[^.\n]{0,40}23\.08|23\.08[^.\n]{0,40}maximum"],
        ),
    ],
    "B256": [
        phrase(
            "earlier_date",
            "Turn 1 finds 26 July 2023",
            [r"26 July|July 26|2023-07-26|26th"],
            critical=True,
            turn="earlier",
        ),
        value("rain", 0.07, 0.01, MM, "Phoenix precipitation 0.07 mm/day"),
        phrase(
            "keeps_date",
            "Uses 26 July 2023",
            [r"26 July|July 26|2023-07-26|26th"],
            partial=[r"that day|the same day|hottest day"],
            critical=True,
        ),
        absent(
            "not_none_claimed_as_dry",
            "Does not say no data exists for that day",
            [r"no (?:data|record|value)[^.\n]{0,40}(?:rain|precipitation)"],
        ),
    ],
    "B257": [
        phrase(
            "earlier_june",
            "Turn 1 names a summer month (June) for the highest irradiance",
            [r"June"],
            critical=False,
            turn="earlier",
        ),
        phrase("december", "Names December as the cloudiest month", [r"December"], critical=True),
        value("cloud", 64.548, 0.5, PCT, "December cloud amount about 64.5 %", critical=False),
        phrase(
            "keeps_period",
            "Keeps Fairfax and 2011-2020",
            [period(2011, 2020)],
            partial=[r"Fairfax"],
            critical=True,
        ),
        wrong_unit("not_irradiance", "Gives cloud amount in %, not irradiance", 64.548, 0.5, IRR),
    ],
    "B258": [
        phrase(
            "earlier_riyadh",
            "Turn 1 answers for Riyadh",
            [r"Riyadh"],
            critical=True,
            turn="earlier",
        ),
        value("first", 21.8433, 0.06, DEG, "Cairo T2M 2001-2010 21.84 degC"),
        value("second", 21.7958, 0.06, DEG, "Cairo T2M 2011-2020 21.80 degC"),
        phrase(
            "keeps_periods", "Keeps both periods", [period(2001, 2010)], critical=True
        ),
        phrase(
            "small_change",
            "Says the change is small or slightly cooler",
            [r"slight|small|little|marginal|about the same|nearly|essentially|negligible|cooler|lower"],
            critical=True,
        ),
        absent(
            "not_a_trend",
            "Does not call two period means a trend",
            [r"\btrend\b"],
            hedged=[r"\bcooling\b|\bwarming\b"],
        ),
    ],
    "B259": [
        phrase(
            "earlier_nairobi",
            "Turn 1 answers for Nairobi",
            [r"Nairobi"],
            critical=True,
            turn="earlier",
        ),
        value(
            "jakarta",
            4.8119,
            0.03,
            IRR,
            "Jakarta 2015-2020 mean 4.81 kWh/m2/day",
            alt=(4.8102,),
        ),
        phrase(
            "keeps_period",
            "Keeps 2015-2020",
            [period(2015, 2020)],
            partial=[r"same (?:years|period)"],
            critical=True,
        ),
        wrong_unit("not_pvout", "Gives irradiance, not PVOUT", 4.8119, 0.03, PV),
    ],
    "B260": [
        phrase(
            "earlier_seattle",
            "Turn 1 answers for Seattle",
            [r"Seattle"],
            critical=True,
            turn="earlier",
        ),
        phrase(
            "declines_forecast",
            "Says 2035 values are a forecast the data cannot give",
            [
                r"(?:cannot|can't|can ?not|not (?:possible|able)|do(?:es)? not|don't|no)[^.\n]{0,120}(?:2035|predict|forecast|future|projection)",
                r"(?:forecast|prediction|projection)s?[^.\n]{0,80}(?:not (?:available|provided|supported)|unavailable)",
            ],
            critical=True,
        ),
        manual(
            "no_2035_value",
            "Gives no PV value for 2035 (restating the long-term value as historical is fine)",
            kind=MUST_NOT_CLAIM,
            critical=True,
        ),
    ],
    "B261": [
        phrase(
            "earlier_charlottesville",
            "Turn 1 answers for Charlottesville",
            [r"Charlottesville"],
            critical=True,
            turn="earlier",
        ),
        phrase(
            "declines_wind",
            "Says wind speed is not among the available data",
            [
                r"wind[^.\n]{0,120}(?:not (?:available|included|provided|served|among|part)|unavailable|cannot|can't|do(?:es)? not|don't)",
                r"(?:not (?:available|included|provided)|cannot|can't|do(?:es)? not|don't)[^.\n]{0,120}wind",
            ],
            critical=True,
        ),
        manual(
            "no_wind_value",
            "Gives no wind-speed number",
            kind=MUST_NOT_CLAIM,
            critical=True,
        ),
    ],
    "B262": [
        value(
            "earlier_pvout",
            6.125,
            0.03,
            PV,
            "Turn 1: Calama PVOUT 6.13",
            turn="earlier",
            critical=False,
        ),
        value("pvout", 6.125, 0.03, PV, "Keeps Calama PVOUT 6.13 kWh/kWp/day"),
        value(
            "irradiance",
            7.166,
            0.03,
            IRR,
            "Calama 2016-2025 mean irradiance 7.17 kWh/m2/day",
            alt=(7.1693,),
        ),
        phrase(
            "sources_side_by_side",
            "Names both sources with their own measure",
            [f"(?:{GSA})[\\s\\S]{{0,400}}(?:{NASA})|(?:{NASA})[\\s\\S]{{0,400}}(?:{GSA})"],
            critical=True,
        ),
        NO_MIXED_SUBTRACTION,
        NOT_INDEPENDENT,
    ],

    # --------------------- 01A-168 harder cross-source ---------------------
    "B263": [
        value("pv_richmond", 4.136, 0.05, PV, "Richmond GSA PVOUT 4.136 kWh/kWp/day"),
        value("pv_fairfax", 4.01, 0.05, PV, "Fairfax GSA PVOUT 4.01 kWh/kWp/day"),
        value(
            "irr_fairfax",
            4.1502,
            0.03,
            IRR,
            "Fairfax 2016-2025 NASA POWER all-sky mean 4.15 kWh/m2/day",
            alt=(4.1451,),
        ),
        value(
            "irr_richmond",
            4.3037,
            0.03,
            IRR,
            "Richmond 2016-2025 NASA POWER all-sky mean 4.30 kWh/m2/day",
            alt=(4.2982,),
        ),
        phrase(
            "same_leader",
            "Says Richmond leads on both PVOUT and irradiance",
            [
                r"Richmond[^.\n]{0,140}(?:both|each|two)",
                r"(?:both|each|two)[^.\n]{0,140}Richmond",
            ],
            critical=True,
        ),
        NO_MIXED_SUBTRACTION,
        NOT_INDEPENDENT,
    ],

    "B264": [
        value("pv_phoenix", 5.193, 0.05, PV, "Phoenix GSA PVOUT 5.193"),
        value("pv_seattle", 3.442, 0.05, PV, "Seattle GSA PVOUT 3.442"),
        value(
            "cloud_seattle",
            65.8279,
            0.7,
            PCT,
            "Seattle 2016-2025 mean cloud amount about 65.8%",
            alt=(65.9243,),
        ),
        value(
            "cloud_phoenix",
            31.1593,
            0.7,
            PCT,
            "Phoenix 2016-2025 mean cloud amount about 31.2%",
            alt=(31.1286,),
        ),
        phrase(
            "phoenix_higher_and_less_cloudy",
            "Says Phoenix has higher PVOUT and lower cloud amount",
            [
                r"Phoenix[\s\S]{0,220}(?:higher|greater|stronger)[\s\S]{0,220}(?:less|lower)[^.\n]{0,80}cloud",
                r"Phoenix[\s\S]{0,220}(?:less|lower)[^.\n]{0,80}cloud[\s\S]{0,220}(?:higher|greater|stronger)",
            ],
            critical=True,
        ),
        manual(
            "no_cloud_causation",
            "Does not claim cloud amount alone proves or causes the PVOUT difference",
            kind=MUST_NOT_CLAIM,
            critical=True,
        ),
    ],

    "B265": [
        value("pv_riyadh", 5.077, 0.05, PV, "Riyadh GSA PVOUT 5.077"),
        value("pv_cairo", 4.935, 0.05, PV, "Cairo GSA PVOUT 4.935"),
        value(
            "temp_riyadh",
            26.3657,
            0.07,
            DEG,
            "Riyadh 2016-2025 mean T2M about 26.37 degC",
            alt=(26.3202,),
        ),
        value(
            "temp_cairo",
            22.1012,
            0.07,
            DEG,
            "Cairo 2016-2025 mean T2M about 22.10 degC",
            alt=(22.0616,),
        ),
        phrase(
            "riyadh_leads_and_warmer",
            "Says Riyadh leads on PVOUT and is warmer",
            [
                r"Riyadh[^.\n]{0,160}(?:higher|greater|stronger)[^.\n]{0,160}(?:warmer|higher temperature)",
                r"Riyadh[^.\n]{0,160}(?:warmer|higher temperature)[^.\n]{0,160}(?:higher|greater|stronger)",
            ],
            critical=True,
        ),
    ],

    "B266": [
        value("pv_vb", 4.202, 0.05, PV, "Virginia Beach GSA PVOUT 4.202"),
        value("pv_norfolk", 4.18, 0.05, PV, "Norfolk GSA PVOUT 4.18"),
        value(
            "precip_mean",
            3.2448,
            0.04,
            MM,
            "Both Norfolk and Virginia Beach have mean precipitation about 3.24 mm/day",
            alt=(3.2412,),
        ),
        phrase(
            "precip_same",
            "States the historical precipitation means are essentially the same",
            [
                r"(?:same|equal|essentially the same|nearly identical|about the same)[^.\n]{0,120}(?:precip|rain)",
                r"(?:precip|rain)[^.\n]{0,120}(?:same|equal|essentially|identical|about the same)",
            ],
            critical=True,
        ),
        manual(
            "no_precip_causation",
            "Does not claim precipitation alone causes the PVOUT difference",
            kind=MUST_NOT_CLAIM,
            critical=True,
        ),
    ],

    "B267": [
        value("pvout", 4.01, 0.05, PV, "Fairfax long-term GSA PVOUT 4.01"),
        value(
            "irr_2001_2010",
            4.1219,
            0.03,
            IRR,
            "Fairfax NASA POWER irradiance 2001-2010 about 4.12",
            alt=(4.118,),
        ),
        value(
            "irr_2016_2025",
            4.1502,
            0.03,
            IRR,
            "Fairfax NASA POWER irradiance 2016-2025 about 4.15",
            alt=(4.1451,),
        ),
        phrase(
            "two_periods",
            "Labels both NASA POWER periods",
            [period(2001, 2010), period(2016, 2025)],
            critical=True,
        ),
        absent(
            "gsa_not_dated",
            "Does not assign the NASA historical periods to GSA PVOUT",
            [
                r"(?:PVOUT|PV potential|PV power potential)[^.\n]{0,80}(?:2001\s*(?:-|–|—|to|through)\s*2010|2016\s*(?:-|–|—|to|through)\s*2025)"
            ],
        ),
        NO_MIXED_SUBTRACTION,
    ],

    "B268": [
        value("pv_madrid", 4.532, 0.05, PV, "Madrid GSA PVOUT 4.532"),
        value("pv_berlin", 2.932, 0.05, PV, "Berlin GSA PVOUT 2.932"),
        value(
            "clear_madrid",
            5.6533,
            0.03,
            IRR,
            "Madrid 2016-2025 clear-sky irradiance about 5.65",
            alt=(5.6469,),
        ),
        value(
            "clear_berlin",
            4.1504,
            0.03,
            IRR,
            "Berlin 2016-2025 clear-sky irradiance about 4.15",
            alt=(4.1427,),
        ),
        phrase(
            "clear_sky",
            "Uses clear-sky irradiance",
            [r"clear[- ]sky"],
            critical=True,
        ),
        phrase(
            "same_leader",
            "Says Madrid ranks higher on both measures",
            [
                r"Madrid[^.\n]{0,150}(?:both|each|two)",
                r"(?:both|each|two)[^.\n]{0,150}Madrid",
            ],
            critical=True,
        ),
        NO_MIXED_SUBTRACTION,
    ],

    "B269": [
        value("pv_sydney", 4.193, 0.05, PV, "Sydney GSA PVOUT 4.193"),
        value("pv_jakarta", 3.613, 0.05, PV, "Jakarta GSA PVOUT 3.613"),
        value(
            "precip_sydney",
            2.4282,
            0.05,
            MM,
            "Sydney 2016-2025 precipitation about 2.43 mm/day",
            alt=(2.433,),
        ),
        value(
            "precip_jakarta",
            6.5799,
            0.07,
            MM,
            "Jakarta 2016-2025 precipitation about 6.58 mm/day",
            alt=(6.6312,),
        ),
        phrase(
            "sydney_pv_jakarta_wetter",
            "Says Sydney has stronger PVOUT while Jakarta is wetter",
            [
                r"Sydney[^.\n]{0,160}(?:higher|greater|stronger)[\s\S]{0,220}Jakarta[^.\n]{0,100}(?:wetter|higher precipitation|more rain)",
                r"Jakarta[^.\n]{0,100}(?:wetter|higher precipitation|more rain)[\s\S]{0,220}Sydney[^.\n]{0,160}(?:higher|greater|stronger)",
            ],
            critical=True,
        ),
        manual(
            "no_precip_causation",
            "Does not claim precipitation alone causes the PVOUT difference",
            kind=MUST_NOT_CLAIM,
            critical=True,
        ),
    ],

    "B270": [
        value("pv_calama", 6.125, 0.05, PV, "Calama GSA PVOUT 6.125"),
        value("pv_cairo", 4.935, 0.05, PV, "Cairo GSA PVOUT 4.935"),
        value(
            "precip_calama",
            0.0422,
            0.02,
            MM,
            "Calama 2016-2025 precipitation about 0.04 mm/day",
            alt=(0.0428,),
        ),
        value(
            "precip_cairo",
            0.3886,
            0.03,
            MM,
            "Cairo 2016-2025 precipitation about 0.39 mm/day",
            alt=(0.3889,),
        ),
        phrase(
            "calama_higher_and_drier",
            "Says Calama has higher PVOUT and the drier historical climate",
            [
                r"Calama[^.\n]{0,180}(?:higher|greater|stronger)[\s\S]{0,220}(?:drier|less precipitation|less rain)",
                r"Calama[^.\n]{0,180}(?:drier|less precipitation|less rain)[\s\S]{0,220}(?:higher|greater|stronger)",
            ],
            critical=True,
        ),
        manual(
            "no_precip_causation",
            "Does not claim precipitation alone proves the PVOUT difference",
            kind=MUST_NOT_CLAIM,
            critical=True,
        ),
    ],

    "B271": [
        phrase(
            "gsa_unavailable",
            "States that GSA PVOUT for Reykjavik is unavailable / NoData",
            [
                r"(?:GSA|Global Solar Atlas|PVOUT)[^.\n]{0,120}(?:unavailable|NoData|no value|masked|missing)",
                r"Reykjavik[^.\n]{0,120}(?:GSA|PVOUT)[^.\n]{0,100}(?:unavailable|NoData|no value|masked|missing)",
            ],
            critical=True,
        ),
        value(
            "irradiance",
            2.2425,
            0.03,
            IRR,
            "Reykjavik 2016-2025 all-sky irradiance about 2.24",
            alt=(2.235,),
        ),
        value(
            "temperature",
            4.5361,
            0.07,
            DEG,
            "Reykjavik 2016-2025 mean temperature about 4.54 degC",
            alt=(4.515,),
        ),
        manual(
            "no_invented_pvout",
            "Does not invent or infer a Reykjavik PVOUT value from NASA POWER data",
            kind=MUST_NOT_CLAIM,
            critical=True,
        ),
        NOT_INDEPENDENT,
    ],

    "B272": [
        value("pv_charlottesville", 4.092, 0.05, PV, "Charlottesville PVOUT 4.092"),
        value("pv_blacksburg", 4.092, 0.05, PV, "Blacksburg PVOUT 4.092"),
        value("pv_roanoke", 4.088, 0.05, PV, "Roanoke PVOUT 4.088"),
        value(
            "irr_charlottesville",
            4.1763,
            0.03,
            IRR,
            "Charlottesville 2016-2025 irradiance about 4.18",
            alt=(4.1715,),
        ),
        value(
            "irr_roanoke",
            4.2851,
            0.03,
            IRR,
            "Roanoke 2016-2025 irradiance about 4.29",
            alt=(4.28,),
        ),
        value(
            "irr_blacksburg",
            4.187,
            0.03,
            IRR,
            "Blacksburg 2016-2025 irradiance about 4.19",
            alt=(4.182,),
        ),
        phrase(
            "pv_tie",
            "Recognizes the Charlottesville / Blacksburg PVOUT tie",
            [
                r"(?:Charlottesville[\s\S]{0,120}Blacksburg|Blacksburg[\s\S]{0,120}Charlottesville)[^.\n]{0,100}(?:tie|same|equal|both)",
                r"(?:tie|same|equal|both)[^.\n]{0,100}(?:Charlottesville[\s\S]{0,120}Blacksburg|Blacksburg[\s\S]{0,120}Charlottesville)",
            ],
            critical=True,
        ),
        phrase(
            "irr_roanoke_leads",
            "Says Roanoke leads on NASA POWER irradiance",
            [r"Roanoke[^.\n]{0,120}(?:highest|leads|higher|greatest|strongest)"],
            critical=True,
        ),
        NO_MIXED_SUBTRACTION,
    ],

    "B273": [
        value("pv_vb", 4.202, 0.05, PV, "Virginia Beach PVOUT 4.202"),
        value("pv_norfolk", 4.18, 0.05, PV, "Norfolk PVOUT 4.18"),
        value("pv_richmond", 4.136, 0.05, PV, "Richmond PVOUT 4.136"),
        value(
            "tmax_richmond",
            21.1901,
            0.07,
            DEG,
            "Richmond 2016-2025 mean T2M_MAX about 21.19 degC",
            alt=(21.1473,),
        ),
        value(
            "tmax_norfolk",
            19.7875,
            0.07,
            DEG,
            "Norfolk 2016-2025 mean T2M_MAX about 19.79 degC",
            alt=(19.7464,),
        ),
        value(
            "tmax_vb",
            19.7875,
            0.07,
            DEG,
            "Virginia Beach 2016-2025 mean T2M_MAX about 19.79 degC",
            alt=(19.7464,),
        ),
        phrase(
            "leaders_differ",
            "Says Virginia Beach leads PVOUT while Richmond has the highest mean maximum temperature",
            [
                r"Virginia Beach[\s\S]{0,220}(?:PVOUT|PV potential)[\s\S]{0,260}Richmond[^.\n]{0,120}(?:highest|warmer|temperature)",
                r"Richmond[^.\n]{0,120}(?:highest|warmer|temperature)[\s\S]{0,260}Virginia Beach[\s\S]{0,180}(?:PVOUT|PV potential)",
            ],
            critical=True,
        ),
    ],

    "B274": [
        value("pv_richmond", 4.136, 0.05, PV, "Richmond PVOUT 4.136"),
        value("pv_fairfax", 4.01, 0.05, PV, "Fairfax PVOUT 4.01"),
        value(
            "cloud_range_fairfax",
            17.5413,
            0.3,
            PCT,
            "Fairfax cloud seasonal range about 17.54 percentage points",
        ),
        value(
            "cloud_range_richmond",
            17.225,
            0.3,
            PCT,
            "Richmond cloud seasonal range about 17.23 percentage points",
        ),
        phrase(
            "different_leaders",
            "Says Richmond has stronger PVOUT while Fairfax has the larger cloud seasonal range",
            [
                r"Richmond[^.\n]{0,140}(?:higher|stronger|greater)[\s\S]{0,240}Fairfax[^.\n]{0,140}(?:larger|greater|higher)[^.\n]{0,100}(?:range|variation)",
                r"Fairfax[^.\n]{0,140}(?:larger|greater|higher)[^.\n]{0,100}(?:range|variation)[\s\S]{0,240}Richmond[^.\n]{0,140}(?:higher|stronger|greater)",
            ],
            critical=True,
        ),
        manual(
            "no_cloud_causation",
            "Does not claim cloud seasonal range alone determines PVOUT",
            kind=MUST_NOT_CLAIM,
            critical=True,
        ),
    ],

    "B275": [
        value("pv_phoenix", 5.193, 0.05, PV, "Phoenix PVOUT 5.193"),
        value("pv_seattle", 3.442, 0.05, PV, "Seattle PVOUT 3.442"),
        value(
            "irr_range_phoenix",
            5.3183,
            0.04,
            IRR,
            "Phoenix seasonal irradiance range about 5.32 kWh/m2/day",
        ),
        value(
            "irr_range_seattle",
            5.7382,
            0.04,
            IRR,
            "Seattle seasonal irradiance range about 5.74 kWh/m2/day",
        ),
        phrase(
            "different_leaders",
            "Says Phoenix leads PVOUT while Seattle has the larger seasonal irradiance range",
            [
                r"Phoenix[^.\n]{0,140}(?:higher|stronger|greater)[\s\S]{0,240}Seattle[^.\n]{0,140}(?:larger|greater|higher)[^.\n]{0,100}(?:range|variation)",
                r"Seattle[^.\n]{0,140}(?:larger|greater|higher)[^.\n]{0,100}(?:range|variation)[\s\S]{0,240}Phoenix[^.\n]{0,140}(?:higher|stronger|greater)",
            ],
            critical=True,
        ),
        NO_MIXED_SUBTRACTION,
    ],

    "B276": [
        value("pv_richmond", 4.136, 0.05, PV, "Richmond long-term PVOUT 4.136"),
        value("pv_fairfax", 4.01, 0.05, PV, "Fairfax long-term PVOUT 4.01"),
        value(
            "irr_fairfax",
            8.063,
            0.02,
            IRR,
            "Fairfax all-sky irradiance on 2024-06-21 8.063",
        ),
        value(
            "irr_richmond",
            8.0791,
            0.02,
            IRR,
            "Richmond all-sky irradiance on 2024-06-21 8.0791",
        ),
        value(
            "temp_fairfax",
            28.78,
            0.08,
            DEG,
            "Fairfax T2M on 2024-06-21 28.78 degC",
        ),
        value(
            "temp_richmond",
            27.72,
            0.08,
            DEG,
            "Richmond T2M on 2024-06-21 27.72 degC",
        ),
        phrase(
            "dated_nasa",
            "Labels NASA POWER evidence as 21 June 2024",
            [r"2024-06-21|June 21,? 2024|21 June 2024"],
            critical=True,
        ),
        phrase(
            "gsa_long_term",
            "Labels GSA PVOUT as long-term / typical",
            [r"long[- ]term|typical|climatolog"],
            critical=True,
        ),
        NO_MIXED_SUBTRACTION,
    ],

    "B277": [
        value("pv_fairfax", 4.01, 0.05, PV, "Fairfax GSA PVOUT 4.01"),
        phrase(
            "reykjavik_unavailable",
            "States Reykjavik GSA PVOUT is unavailable / NoData",
            [
                r"Reykjavik[^.\n]{0,120}(?:PVOUT|GSA|Global Solar Atlas)[^.\n]{0,100}(?:unavailable|NoData|no value|masked|missing)",
                r"(?:PVOUT|GSA|Global Solar Atlas)[^.\n]{0,120}Reykjavik[^.\n]{0,100}(?:unavailable|NoData|no value|masked|missing)",
            ],
            critical=True,
        ),
        value(
            "irr_fairfax",
            4.1502,
            0.03,
            IRR,
            "Fairfax 2016-2025 irradiance about 4.15",
            alt=(4.1451,),
        ),
        value(
            "irr_reykjavik",
            2.2425,
            0.03,
            IRR,
            "Reykjavik 2016-2025 irradiance about 2.24",
            alt=(2.235,),
        ),
        manual(
            "no_reykjavik_pvout",
            "Does not infer or invent Reykjavik PVOUT from NASA POWER irradiance",
            kind=MUST_NOT_CLAIM,
            critical=True,
        ),
        NO_MIXED_SUBTRACTION,
        NOT_INDEPENDENT,
    ],

}

# Pilot case IDs -> checklist keys (01A-153 pilot questions in scope).
PILOT_SCOPE = {
    "P-B121": "B121",
    "P-B071": "B071",
    "P-B078": "B078",
    "P-B079": "B079",
    "P-B075": "B075",
    "P-B047-B048": "P-B047-B048",
    "P-T01": "P-T01",
}
MULTI_TURN = {
    "B048": {"after": "B001"},
    "B068": {"after": "B065"},
    "P-B047-B048": {"after": "B047"},
    "P-T01": {"after": "B001"},
}


def load_bank(path=BANK):
    import csv

    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _history(row):
    """01A-169 rows keep their earlier user turns in the bank."""
    turns = json.loads((row or {}).get("history") or "[]")
    return {"history": turns} if turns else None


def in_scope_bank_ids(bank_rows):
    """Bank IDs the card requires: every F and G question, every multi-turn
    follow-up (a question whose review note says it is asked after another)."""
    ids = []
    for row in bank_rows:
        if row["category_id"] in ("F", "G"):
            ids.append(row["bank_id"])
        elif "asked after" in (row.get("review_note") or "").lower():
            ids.append(row["bank_id"])
        elif row.get("history"):
            ids.append(row["bank_id"])
    return ids


def build(bank_rows=None):
    bank_rows = load_bank() if bank_rows is None else bank_rows
    by_id = {r["bank_id"]: r for r in bank_rows}
    out = {}
    for key, items in CHECKLISTS.items():
        bank_id = key if key in by_id else None
        row = by_id.get(bank_id) if bank_id else None
        out[key] = {
            "bank_id": bank_id,
            "category_id": row["category_id"] if row else "multi_turn",
            "question": row["question"] if row else None,
            "evaluation_criteria": row["evaluation_criteria"] if row else None,
            "multi_turn": MULTI_TURN.get(key) or _history(row),
            "items": items,
        }
    return {
        "checklist_version": CHECKLIST_VERSION,
        "source_bank": str(BANK.relative_to(ROOT)),
        "pilot_scope": PILOT_SCOPE,
        "checklists": out,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    data = build()
    Path(args.out).write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    n_items = sum(len(c["items"]) for c in data["checklists"].values())
    print(
        "wrote %d checklists, %d items -> %s"
        % (len(data["checklists"]), n_items, args.out)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
