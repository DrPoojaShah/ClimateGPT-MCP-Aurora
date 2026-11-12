"""01A-210: grader cases from the 01A-151 question bank.

``--bank`` in the runner reads docs/testing/01A-151-question-generation/
question_bank.csv. Each row's ``answer_spec`` and ``expected_answer`` (both
calculated from our own data by compute_expected_answers.py, never by an
LLM) become the checks of the existing grader, following the conventions the
01A-153 pilot cases were written with:

* GSA PV potential -> ``values`` (kWh/kWp/day; the annual form is accepted);
* GSA comparisons -> ``values``; rankings of three or more places also
  ``order`` of the short place names;
* converted GSA values and NASA POWER numbers -> ``measures`` (value,
  tolerance, unit); a unit without a grader pattern gets no unit check;
* the month asked for in a monthly cycle -> ``any_of`` month names;
* any unsupported part (status unsupported or a null value) -> ``declines``,
  and for GSA also ``no_pvout_value``;
* ``mcp_tools`` -> the tools that must be called for the available parts
  (tool 5 may be replaced by tool 1 per place, as in the pilot).

Kinds whose wording varies (monthly cycles, two-period changes, counts,
cycle differences) and the 14 rows without a spec are also flagged for human
review. Persona and application family come from the 01A-166 index when it
is present. A row with ``history`` (01A-169) is a multi-turn conversation:
the earlier user turns become the case's ``history`` and only the last turn
is graded.
"""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BANK = ROOT / "docs/testing/01A-151-question-generation/question_bank.csv"
INDEX = (
    ROOT
    / "docs/testing/01A-166-question-bank-expansion/question_persona_application_250.csv"
)

# Tool numbers used by the bank's ``mcp_tools`` column (01A-149 README).
TOOLS = {
    "1": "get_global_solar_atlas_annual_pv_power_potential_at_location",
    "2": "get_global_solar_atlas_annual_pv_power_potential_area_mean",
    "3": "list_available_solar_and_weather_data_sources_and_locations",
    "4": "get_nasa_power_daily_solar_and_weather_at_location",
    "5": "compare_global_solar_atlas_pv_power_potential_between_locations",
    "6": "get_nasa_power_seasonal_cycle_at_location",
    "7": "compare_nasa_power_periods_at_location",
}
# Tool 5 and tool 1 once per place are both accepted routes (grader 01A-153.2).
ALTERNATIVES = {TOOLS["5"]: [TOOLS["1"]]}
# GSA kinds read with tool 1, 2 or 5; NASA kinds with tool 4, 6 or 7.
TOOLS_FOR_KIND = {
    "gsa_value": {"1", "5"},
    "gsa_scaled": {"1"},
    "gsa_compare": {"1", "5"},
    "gsa_difference": {"1", "5"},
    "gsa_area_mean": {"2"},
    "gsa_minus_area": {"1", "2", "5"},
    "nasa_daily": {"4"},
    "nasa_daily_difference": {"4"},
    "nasa_window": {"4"},
    "nasa_count": {"4"},
    "nasa_monthly_cycle": {"6"},
    "nasa_cycle_difference": {"6"},
    "nasa_period_mean": {"6", "7"},
    "nasa_two_periods": {"7"},
}
NEEDS_REVIEW = {
    "nasa_monthly_cycle",
    "nasa_two_periods",
    "nasa_count",
    "nasa_cycle_difference",
}
MONTHS = (
    "January February March April May June July August September October "
    "November December"
).split()
NO_SPEC_REVIEW = "no answer_spec in the bank; a person checks the answer"
WORDING_REVIEW = "answer wording varies for this kind; a person checks the answer"


def short_name(place):
    """'Fairfax, VA (GMU)' -> 'Fairfax'; 'Calama, Chile (Atacama)' -> 'Calama'."""
    return place.split(",")[0].split("(")[0].strip()


def _tolerance(value, unit):
    if unit and unit.startswith("kWh/m2"):
        return 0.01 if abs(value) < 10 else 0.05
    if unit in ("kWh", "kWh/year") or (unit and "year" in unit):
        return max(round(abs(value) * 0.01, 2), 1.0)
    return 0.05


def _unit(unit):
    """Map a bank unit to a grader unit pattern, or None when there is none."""
    if not unit:
        return None
    if unit.startswith("kWh/m2"):
        return "kWh/m2/day"
    if unit == "degC":
        return "degC"
    if unit.startswith("kWh/year") or unit == "kWh/kWp/year":
        return "kWh"
    return None


def _measure(value, unit):
    return [value, _tolerance(value, unit), _unit(unit)]


def _parts(spec, answer):
    specs = spec if isinstance(spec, list) else [spec]
    answers = answer if isinstance(answer, list) else [answer]
    if len(answers) != len(specs):
        answers = answers + [None] * (len(specs) - len(answers))
    return list(zip(specs, answers))


def _unsupported(answer):
    """A part with no value: status unsupported, or a value of null."""
    if not isinstance(answer, dict):
        return True
    if answer.get("status") == "unsupported":
        return True
    return "value" in answer and answer["value"] is None and "ranking" not in answer


def _add(case, key, items):
    for item in items:
        if item not in case.setdefault(key, []):
            case[key].append(item)


def _checks_for(case, spec, answer):
    """Add the grader checks of one answer part. Returns the kind."""
    kind = spec["kind"]
    if kind == "status" or not isinstance(answer, dict):
        if kind == "status" or (answer or {}).get("status") == "unsupported":
            case["declines"] = True
        return kind
    if _unsupported(answer):
        case["declines"] = True
        if kind.startswith("gsa_"):
            case["no_pvout_value"] = True
        return kind
    if kind in ("gsa_value", "gsa_area_mean"):
        _add(case, "values", [answer["value"]])
    elif kind == "gsa_scaled":
        _add(case, "measures", [_measure(answer["value"], answer.get("unit"))])
    elif kind == "gsa_compare":
        ranking = sorted(answer.get("ranking", []), key=lambda r: r["rank"])
        _add(case, "values", [r["value"] for r in ranking])
        if len(ranking) > 2:
            case.setdefault("order", [short_name(r["place"]) for r in ranking])
    elif kind == "gsa_difference":
        _add(case, "values", answer.get("values", []))
    elif kind == "gsa_minus_area":
        places = answer.get("place_minus_area_mean", [])
        _add(case, "values", [p["value"] for p in places] + [answer["area_mean"]])
    elif kind == "nasa_daily":
        for parameter in answer.get("parameters", {}).values():
            unit = parameter.get("unit")
            _add(
                case,
                "measures",
                [
                    _measure(v["value"], unit)
                    for v in parameter.get("values", [])
                    if v.get("value") is not None
                ],
            )
    elif kind == "nasa_daily_difference":
        _add(case, "measures", [_measure(answer["difference"], answer.get("unit"))])
    elif kind == "nasa_window":
        _add(case, "measures", [_measure(answer["value"], answer.get("unit"))])
    elif kind == "nasa_count":
        _add(case, "measures", [[answer["count"], 0, None]])
    elif kind == "nasa_monthly_cycle":
        month = spec.get("month") or answer.get("highest_month")
        if month:
            _add(case, "any_of", [MONTHS[int(month) - 1]])
    elif kind == "nasa_cycle_difference":
        month = answer.get("largest_month")
        if month:
            _add(case, "any_of", [MONTHS[int(month) - 1]])
    elif kind == "nasa_period_mean":
        _add(case, "measures", [_measure(answer["mean"], answer.get("unit"))])
    elif kind == "nasa_two_periods":
        unit = answer.get("unit")
        means = [answer[p]["mean"] for p in ("first", "second") if p in answer]
        _add(case, "measures", [_measure(m, unit) for m in means])
    return kind


def _tools(row, kinds):
    numbers = [n.strip() for n in row.get("mcp_tools", "").split(",")]
    numbers = [n for n in numbers if n in TOOLS]
    wanted = (
        set().union(*(TOOLS_FOR_KIND.get(k, set()) for k in kinds)) if kinds else set()
    )
    required = [TOOLS[n] for n in numbers if n in wanted]
    alternatives = {t: ALTERNATIVES[t] for t in required if t in ALTERNATIVES}

    # For a GSA comparison, tool 5 is an equally valid route when
    # an older bank row lists tool 1.
    if "gsa_compare" in kinds and TOOLS["1"] in required:
        alternatives.setdefault(TOOLS["1"], [])
        if TOOLS["5"] not in alternatives[TOOLS["1"]]:
            alternatives[TOOLS["1"]].append(TOOLS["5"])

    # For point-vs-area GSA questions, tool 5 can also supply the required
    # point values while tool 2 supplies the area mean.
    if "gsa_minus_area" in kinds and TOOLS["1"] in required:
        alternatives.setdefault(TOOLS["1"], [])
        if TOOLS["5"] not in alternatives[TOOLS["1"]]:
            alternatives[TOOLS["1"]].append(TOOLS["5"])

    return required, alternatives


def _index(path=INDEX):
    if not Path(path).is_file():
        return {}
    with Path(path).open(newline="", encoding="utf-8") as handle:
        return {row["bank_id"]: row for row in csv.DictReader(handle)}


def bank_case(row, index_row=None):
    """One 01A-151 bank row -> one grader case."""
    case = {
        "id": row["bank_id"],
        "category": row.get("category_id") or None,
        "difficulty": row.get("difficulty") or None,
        "persona": (index_row or {}).get("best_fit_persona") or None,
        "application_family": (index_row or {}).get("application_family") or None,
        "expected_status": row.get("expected_status") or None,
        "question": row["question"],
    }
    # 01A-169: earlier user turns, sent live before the graded last turn.
    history = json.loads(row.get("history") or "[]")
    if history:
        case["history"] = history
    spec_text = (row.get("answer_spec") or "").strip()
    if not spec_text:
        case["review"] = NO_SPEC_REVIEW
        if (row.get("expected_status") or "") not in ("", "available"):
            case["declines"] = True
        return case
    spec = json.loads(spec_text)
    answer = json.loads(row["expected_answer"]) if row.get("expected_answer") else None
    available = []
    for part_spec, part_answer in _parts(spec, answer):
        kind = _checks_for(case, part_spec, part_answer)
        if kind != "status" and not _unsupported(part_answer):
            available.append(kind)
    # 01A-179: these questions ask for metadata/weighting, not the stored
    # numeric value itself. Do not require an unasked value or unit.
    if row["bank_id"] in {"B041", "B052"}:
        case.pop("values", None)
        case.pop("measures", None)

    # Keep a qualitative automatic check for questions that intentionally do
    # not ask for the stored numeric value.
    if row["bank_id"] == "B041":
        case["any_of"] = ["Global Solar Atlas", "GSA"]
    elif row["bank_id"] == "B052":
        case["any_of"] = ["unweighted", "not area-weighted", "not area weighted"]

    case["tools"], alternatives = _tools(row, available)

    # 01A-179: a source/version/licence question may be answered through the
    # sources-list tool rather than the point-value tool.
    if row["bank_id"] == "B041" and TOOLS["1"] in case["tools"]:
        alternatives.setdefault(TOOLS["1"], [])
        if TOOLS["3"] not in alternatives[TOOLS["1"]]:
            alternatives[TOOLS["1"]].append(TOOLS["3"])

    if alternatives:
        case["tool_alternatives"] = alternatives
    if any(k in NEEDS_REVIEW for k in available):
        case["review"] = WORDING_REVIEW
    return case


def load_bank(path=BANK, index=INDEX):
    """All cases of a 01A-151 bank CSV, in bank order."""
    extra = _index(index)
    with Path(path).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if rows and "answer_spec" not in rows[0]:
        raise ValueError(
            "%s has no answer_spec column; use the 01A-151 question_bank.csv" % path
        )
    return [bank_case(row, extra.get(row["bank_id"])) for row in rows]
