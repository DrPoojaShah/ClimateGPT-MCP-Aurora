"""Client-side conversation memory for the ClimateGPT runner (01A-221).

The model is stateless: the client resends the conversation on every request.
The runner keeps the full conversation as the audit log (every message, tool
call, raw tool result and answer). This module builds, from that audit log and
from nothing else, the bounded view that is sent to the model:

1. the system prompt, followed by the fact ledger;
2. a short dialogue window: the last completed turn(s), as the exact user
   question and the final answer;
3. the current turn, unchanged: the user question and every tool call and tool
   result of this turn.

The tool schemas are sent as before (they are not part of the messages).

The fact ledger holds what the earlier turns established. It is taken from two
sources only: the tool results of the earlier turns and the user's own words.
It never reads the model's answers, the model's reasoning, expected answers or
question-bank labels, and no model call is made to summarise anything.

Earlier turns' tool calls and tool results are never resent. A call and its
result are always dropped together, so no tool-call ID is left without its
result or its call. If a fact was not kept (a long series, a list, an unknown
result format, or the ledger limit), the ledger says so and tells the model to
call the tool again; it never invents a value.

With the first user turn there is nothing to remember, so the view is the audit
log itself and single-turn requests are unchanged.
"""

from __future__ import annotations

import copy
import json
from dataclasses import asdict, dataclass

VERSION = "01A-221.1"
MODE_OFF = "off"
MODE_LEDGER = "ledger"
MODES = (MODE_OFF, MODE_LEDGER)

DEFAULT_DIALOGUE_TURNS = 1
DEFAULT_MAX_FACTS = 40
DEFAULT_MAX_ANSWER_CHARS = 2000
DEFAULT_MAX_USER_CHARS = 600
DEFAULT_SERIES_VALUES_KEPT = 3
MAX_MESSAGE_CHARS = 200

LEDGER_HEADER = (
    "Conversation memory, kept by the client. The lines below are the facts "
    "established in earlier turns of this conversation. They come only from "
    "tool results and from the user's own words. Earlier tool results are not "
    "sent again. If you need a value that is not listed here, call a tool "
    "again. Do not guess a value."
)
MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


@dataclass(frozen=True)
class MemoryConfig:
    """Bounds of the request view. All values are counts or characters."""

    dialogue_turns: int = DEFAULT_DIALOGUE_TURNS
    max_facts: int = DEFAULT_MAX_FACTS
    max_answer_chars: int = DEFAULT_MAX_ANSWER_CHARS
    max_user_chars: int = DEFAULT_MAX_USER_CHARS
    series_values_kept: int = DEFAULT_SERIES_VALUES_KEPT

    def __post_init__(self):
        for name, minimum in (
            ("dialogue_turns", 0),
            ("max_facts", 1),
            ("max_answer_chars", 1),
            ("max_user_chars", 1),
            ("series_values_kept", 0),
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
                raise ValueError("%s must be an integer >= %d" % (name, minimum))

    def as_config(self):
        return {"mode": MODE_LEDGER, "version": VERSION, **asdict(self)}


@dataclass
class RequestView:
    """What one model request carries, and how it was derived.

    `messages` is the request view. `source_index` gives, for every message of
    the view, its index in the audit log, or None for a message the client
    wrote (the system prompt with the ledger). `info` is the small evidence
    block stored with the request. `ledger` is the structured ledger, or None
    on the first turn.
    """

    messages: list
    source_index: list
    info: dict
    ledger: dict | None = None


# --------------------------------------------------------------------------- #
# Reading the audit log
# --------------------------------------------------------------------------- #


def _text(message):
    content = message.get("content")
    return content if isinstance(content, str) else ""


def split_turns(messages):
    """Return (index of the first user message, [(start, end), ...]).

    One range per user turn: from its user message up to the next user
    message. Messages before the first user message are the system prompt.
    """
    users = [i for i, m in enumerate(messages) if m.get("role") == "user"]
    if not users:
        return len(messages), []
    ends = users[1:] + [len(messages)]
    return users[0], list(zip(users, ends))


def _final_answer(messages, start, end):
    """Index of the final plain assistant answer of a completed turn, or None."""
    for index in range(end - 1, start, -1):
        message = messages[index]
        if message.get("role") != "assistant" or message.get("tool_calls"):
            continue
        if _text(message):
            return index
    return None


def _arguments(call):
    function = call.get("function") or {}
    arguments = function.get("arguments")
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments or "{}")
        except ValueError:
            arguments = {}
    return arguments if isinstance(arguments, dict) else {}


def _json(content):
    if not isinstance(content, str):
        return content
    try:
        return json.loads(content)
    except ValueError:
        return None


# --------------------------------------------------------------------------- #
# Facts from one tool result
# --------------------------------------------------------------------------- #

FACT_FIELDS = (
    "place",
    "parameter",
    "period",
    "statistic",
    "value",
    "unit",
    "status",
    "reason",
    "provisional",
    "coverage",
    "note",
)


def _fact(**fields):
    return {name: fields.get(name) for name in FACT_FIELDS}


def _short(text, limit=MAX_MESSAGE_CHARS):
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def _period_of(record):
    start, end = record.get("period_start"), record.get("period_end")
    if start and end:
        period = start if start == end else "%s to %s" % (start, end)
    else:
        period = _first_clause(record.get("period_description"))
    month = record.get("month")
    if isinstance(month, int) and 1 <= month <= 12:
        period = "%s, %s" % (MONTHS[month - 1], period) if period else MONTHS[month - 1]
    return period


def _first_clause(description):
    """ "long-term average; regional window ..." is kept as "long-term average"."""
    if not isinstance(description, str):
        return None
    return description.split(";")[0].strip() or None


def _places_minus(places, direction):
    """ "A minus B" written with the two place names."""
    if isinstance(places, list) and len(places) == 2:
        return "difference, %s minus %s" % (places[0], places[1])
    return "difference, %s" % (direction or "A minus B")


def _years(pair):
    if isinstance(pair, (list, tuple)) and len(pair) == 2:
        return "%s-%s" % (pair[0], pair[1])
    return None


def _coverage_of(record):
    coverage, completeness = record.get("coverage"), record.get("completeness")
    if coverage is None:
        return None
    if completeness:
        return "%s (%s)" % (json.dumps(coverage), completeness)
    return json.dumps(coverage)


def _record_fact(record, place=None, parameter=None):
    """One ADR-0002 record (a value with its unit, status and period)."""
    kind = record.get("record_kind")
    statistic = record.get("statistic")
    if not statistic:
        statistic = "difference" if kind == "comparison" else "value"
    layer = record.get("layer")
    name = parameter or layer
    if parameter and layer and layer != parameter:
        name = "%s (%s)" % (parameter, layer)
    return _fact(
        place=place or record.get("area_name") or record.get("record_id"),
        parameter=name,
        period=_period_of(record),
        statistic=statistic,
        value=record.get("value"),
        unit=record.get("unit"),
        status=record.get("status"),
        reason=record.get("reason"),
        provisional=record.get("provisional"),
        coverage=_coverage_of(record),
    )


def _is_record(value):
    return (
        isinstance(value, dict)
        and "value" in value
        and ("record_id" in value or "record_kind" in value)
    )


def _status_fact(result, arguments):
    """A result that carries a status and a reason but no value."""
    places = arguments.get("places")
    place = arguments.get("place") or arguments.get("area_name")
    if not place and isinstance(places, list):
        place = " and ".join(str(p) for p in places)
    parameter = arguments.get("parameter")
    if not parameter and isinstance(arguments.get("parameters"), list):
        parameter = ", ".join(str(p) for p in arguments["parameters"])
    period = None
    if arguments.get("start_date") or arguments.get("end_date"):
        period = "%s to %s" % (arguments.get("start_date"), arguments.get("end_date"))
    elif arguments.get("start_year") or arguments.get("end_year"):
        period = "%s-%s" % (arguments.get("start_year"), arguments.get("end_year"))
    elif arguments.get("period_1_start_year") or arguments.get("period_2_start_year"):
        period = "%s-%s and %s-%s" % tuple(
            arguments.get(key)
            for key in (
                "period_1_start_year",
                "period_1_end_year",
                "period_2_start_year",
                "period_2_end_year",
            )
        )
    message = result.get("message")
    return _fact(
        place=place,
        parameter=parameter,
        period=period,
        statistic="no value",
        status=result.get("status"),
        reason=result.get("reason"),
        note=_short(message) if message else None,
    )


def _series_facts(series, config):
    """The daily tool: every value of a short series, else highest and lowest."""
    place = series.get("place")
    groups = []  # (parameter, unit, [(date, value, status, reason, provisional)])
    for entry in series.get("parameter_series") or []:
        fields = entry.get("value_fields") or []
        rows = []
        for row in entry.get("values") or []:
            item = dict(zip(fields, row))
            rows.append(
                (
                    item.get("date"),
                    item.get("value"),
                    item.get("status"),
                    item.get("reason"),
                    item.get("provisional"),
                )
            )
        name = entry.get("parameter")
        layer = entry.get("layer")
        if name and layer and name != layer:
            name = "%s (%s)" % (name, layer)
        groups.append((name or layer, entry.get("unit"), rows))
    by_layer = {}
    for record in series.get("records") or []:  # format before 01A-176
        if not isinstance(record, dict):
            continue
        key = (record.get("layer"), record.get("unit"))
        by_layer.setdefault(key, []).append(
            (
                record.get("period_start"),
                record.get("value"),
                record.get("status"),
                record.get("reason"),
                record.get("provisional"),
            )
        )
    groups += [(layer, unit, rows) for (layer, unit), rows in by_layer.items()]

    facts = []
    for parameter, unit, rows in groups:
        if len(rows) <= config.series_values_kept:
            for date, value, status, reason, provisional in rows:
                facts.append(
                    _fact(
                        place=place,
                        parameter=parameter,
                        period=date,
                        statistic="daily value",
                        value=value,
                        unit=unit,
                        status=status,
                        reason=reason,
                        provisional=provisional,
                    )
                )
            continue
        valid = [r for r in rows if isinstance(r[1], (int, float))]
        span = "%s to %s" % (series.get("start_date"), series.get("end_date"))
        dropped = (
            "series of %d daily values, %d with a value; only the highest and "
            "the lowest are kept, call the tool again for any other day"
            % (len(rows), len(valid))
        )
        if not valid:
            facts.append(
                _fact(
                    place=place,
                    parameter=parameter,
                    period=span,
                    statistic="no value",
                    unit=unit,
                    status=rows[0][2] if rows else None,
                    reason=rows[0][3] if rows else None,
                    note="series of %d daily values, none with a value" % len(rows),
                )
            )
            continue
        for label, pick in (("highest", max), ("lowest", min)):
            extreme = pick(r[1] for r in valid)
            days = [r for r in valid if r[1] == extreme]
            first = days[0]
            note = dropped
            if len(days) > 1:
                note = "same value on %d days (%s); %s" % (
                    len(days),
                    ", ".join(str(d[0]) for d in days[:5]),
                    dropped,
                )
            facts.append(
                _fact(
                    place=place,
                    parameter=parameter,
                    period=first[0],
                    statistic="%s daily value in %s" % (label, span),
                    value=extreme,
                    unit=unit,
                    status=first[2],
                    reason=first[3],
                    provisional=first[4],
                    note=note,
                )
            )
    return facts


def _months_text(pairs):
    return ", ".join(
        "%s %s" % (MONTHS[m - 1], json.dumps(v))
        for m, v in pairs
        if isinstance(m, int) and 1 <= m <= 12
    )


def _month_name(month):
    return MONTHS[month - 1] if isinstance(month, int) and 1 <= month <= 12 else None


def _seasonal_fact(place, parameter, years, unit, status, reason, summary, pairs):
    """The seasonal-cycle tool: twelve monthly means and their summary."""
    extras = []
    for label, key in (("highest month", "max_month"), ("lowest month", "min_month")):
        if _month_name(summary.get(key)):
            extras.append("%s %s" % (label, _month_name(summary[key])))
    if summary.get("seasonal_range") is not None:
        extras.append("seasonal range %s" % json.dumps(summary["seasonal_range"]))
    if summary.get("mean_daily_over_period") is not None:
        extras.append(
            "mean over the period %s" % json.dumps(summary["mean_daily_over_period"])
        )
    coverage = None
    if summary.get("n_expected") and summary.get("n_valid") is not None:
        coverage = "%s of %s days" % (summary["n_valid"], summary["n_expected"])
    return _fact(
        place=place,
        parameter=parameter,
        period=years,
        statistic="monthly means",
        value=_months_text(pairs) or None,
        unit=unit,
        status=status,
        reason=reason,
        provisional=summary.get("provisional"),
        coverage=coverage,
        note="; ".join(extras) or None,
    )


def _named(parameter, layer):
    if parameter and layer and parameter != layer:
        return "%s (%s)" % (parameter, layer)
    return parameter or layer


def facts_from_result(tool, arguments, content, config=None):
    """The facts one tool result established, as a list of dicts.

    `content` is the tool message as stored in the audit log (a JSON string) or
    the parsed result. Unknown formats give one fact that says the result was
    not kept, so the model retrieves it again instead of guessing.
    """
    config = config or MemoryConfig()
    arguments = arguments if isinstance(arguments, dict) else {}
    result = _json(content)
    if not isinstance(result, dict):
        return [
            _fact(
                statistic="no value",
                status="not_kept",
                note="result of %s is not kept in memory; call the tool again" % tool,
            )
        ]
    error = result.get("error")
    if isinstance(error, dict):
        # What was asked for comes from the call arguments, so that with
        # several calls in one turn the ledger says which one failed.
        fact = _status_fact({}, arguments)
        fact.update(
            status="error",
            reason=error.get("stop_reason") or error.get("type"),
            note=_short(error.get("message") or "") or None,
        )
        return [fact]

    header = result.get("header") if isinstance(result.get("header"), dict) else {}
    summary = result.get("summary") if isinstance(result.get("summary"), dict) else {}
    version = str(result.get("format_version") or "")

    # 01A-216 compact GSA comparison (v1.3)
    if "values" in result and "rows" in result and "comparison" in result:
        fields = result.get("row_fields") or []
        facts = []
        for row in result.get("rows") or []:
            item = dict(zip(fields, row))
            operand = item.get("operand")
            facts.append(
                _fact(
                    place=item.get("place"),
                    parameter=header.get("layer"),
                    period=_first_clause(header.get("period_description")),
                    statistic="value",
                    value=(result.get("values") or {}).get(operand),
                    unit=header.get("unit"),
                    status=item.get("status"),
                    provisional=header.get("provisional"),
                )
            )
        comparison = result.get("comparison") or {}
        notes = []
        if comparison.get("relative_difference") is not None:
            notes.append(
                "relative difference %s" % json.dumps(comparison["relative_difference"])
            )
        if comparison.get("within_uncertainty") is not None:
            notes.append(
                "within the comparison threshold: %s"
                % json.dumps(comparison["within_uncertainty"])
            )
        facts.append(
            _fact(
                place=" and ".join(str(p) for p in summary.get("places") or []),
                parameter=header.get("layer"),
                period=_first_clause(header.get("period_description")),
                statistic=_places_minus(
                    summary.get("places"), summary.get("direction")
                ),
                value=comparison.get("difference"),
                unit=header.get("unit"),
                status=comparison.get("status") or result.get("status"),
                reason=comparison.get("reason"),
                note="; ".join(notes) or None,
            )
        )
        return facts

    # 01A-216 compact period comparison (v1.2)
    if "period_rows" in result:
        fields = result.get("period_row_fields") or []
        parameter = _named(summary.get("parameter"), header.get("layer"))
        exceptions = result.get("period_exceptions") or {}
        facts = []
        for row in result.get("period_rows") or []:
            item = dict(zip(fields, row))
            coverage = None
            if item.get("n_expected") is not None:
                coverage = "%s of %s years" % (item.get("n_valid"), item["n_expected"])
            facts.append(
                _fact(
                    place=summary.get("place"),
                    parameter=parameter,
                    period="%s-%s" % (item.get("start_year"), item.get("end_year")),
                    statistic="period %s mean" % item.get("period"),
                    value=item.get("value"),
                    unit=header.get("unit"),
                    status=item.get("status"),
                    provisional=item.get("provisional"),
                    coverage=coverage,
                    note=(
                        "this period has exceptions; call the tool again for them"
                        if exceptions
                        else None
                    ),
                )
            )
        comparison = result.get("comparison") or {}
        notes = []
        for label, key in (
            ("relative difference", "relative_difference"),
            ("year-to-year standard deviation", "interannual_sd_all_years"),
            ("difference in standard deviations", "difference_in_sd_units"),
        ):
            if comparison.get(key) is not None:
                notes.append("%s %s" % (label, json.dumps(comparison[key])))
        notes.append("annual means are not kept; call the tool again for them")
        facts.append(
            _fact(
                place=summary.get("place"),
                parameter=parameter,
                period="%s and %s"
                % (_years(summary.get("period_1")), _years(summary.get("period_2"))),
                statistic="difference, %s"
                % (summary.get("direction") or "period 2 minus period 1"),
                value=comparison.get("difference"),
                unit=header.get("unit"),
                status=comparison.get("status") or result.get("status"),
                reason=comparison.get("reason"),
                provisional=comparison.get("provisional"),
                note="; ".join(notes),
            )
        )
        return facts

    # 01A-216 compact seasonal cycle (v1.1)
    if version.startswith("01A-216-v1.1") or (
        "rows" in result and result.get("row_fields") == ["month", "value"]
    ):
        pairs = [tuple(row[:2]) for row in result.get("rows") or [] if len(row) >= 2]
        merged = dict(summary)
        merged.setdefault("provisional", header.get("provisional"))
        fact = _seasonal_fact(
            summary.get("place"),
            _named(summary.get("parameter"), header.get("layer")),
            _years(summary.get("years")),
            header.get("unit"),
            result.get("status"),
            result.get("reason"),
            merged,
            pairs,
        )
        if result.get("exceptions") or result.get("failing_months"):
            extra = "some months have exceptions; call the tool again for them"
            fact["note"] = "; ".join(x for x in (fact["note"], extra) if x)
        return [fact]

    # The daily tool, compact (01A-176) or with one record per day
    if isinstance(result.get("series"), dict):
        facts = _series_facts(result["series"], config)
        if facts:
            return facts

    records = result.get("records")
    if isinstance(records, list) and records:
        records = [r for r in records if _is_record(r)]
        # seasonal cycle before 01A-216: twelve monthly records and a range
        if isinstance(result.get("monthly_means"), dict):
            first = records[0] if records else {}
            pairs = sorted(
                (int(month), value)
                for month, value in result["monthly_means"].items()
                if str(month).isdigit()
            )
            return [
                _seasonal_fact(
                    result.get("place"),
                    _named(result.get("parameter"), first.get("layer")),
                    _years(result.get("years")),
                    first.get("unit"),
                    result.get("status"),
                    result.get("reason"),
                    {**result, "provisional": first.get("provisional")},
                    pairs,
                )
            ]
        # comparisons before 01A-216: operand records and a comparison record
        places = arguments.get("places")
        points = [r for r in records if r.get("record_kind") != "comparison"]
        facts = []
        for record in records:
            place = result.get("place")
            if not place and record.get("record_kind") == "comparison":
                if isinstance(places, list):
                    place = " and ".join(str(p) for p in places)
            elif not place and isinstance(places, list):
                position = points.index(record)
                place = places[position] if position < len(places) else None
            fact = _record_fact(record, place, result.get("parameter"))
            if record.get("record_kind") == "comparison":
                fact["statistic"] = (
                    _places_minus(places, result.get("direction"))
                    if isinstance(places, list)
                    else "difference, %s" % (result.get("direction") or "A minus B")
                )
                if result.get("relative_difference") is not None:
                    fact["note"] = "relative difference %s" % json.dumps(
                        result["relative_difference"]
                    )
            facts.append(fact)
        if facts:
            return facts

    if _is_record(result):
        place = arguments.get("place") or arguments.get("area_name")
        return [_record_fact(result, place)]

    if result.get("status") and "value" in result and result.get("value") is None:
        return [_status_fact(result, arguments)]

    if isinstance(result.get("sources"), list):
        return [
            _fact(
                statistic="no value",
                status="not_kept",
                note="the list of data sources and locations was returned; it is "
                "not kept in memory, call %s again if you need it" % tool,
            )
        ]
    return [
        _fact(
            statistic="no value",
            status="not_kept",
            note="result of %s is not kept in memory; call the tool again" % tool,
        )
    ]


# --------------------------------------------------------------------------- #
# The ledger
# --------------------------------------------------------------------------- #


def _shorten(text, limit, what):
    """Cut a long text at a paragraph, line or sentence end, and say so."""
    if len(text) <= limit:
        return text, False
    head = text[:limit]
    cut = max(head.rfind("\n\n"), head.rfind("\n"), head.rfind(". ") + 1)
    if cut < limit // 2:
        cut = limit
    head = head[:cut].rstrip()
    marker = "[%s shortened by the client: first %d of %d characters shown.]" % (
        what,
        len(head),
        len(text),
    )
    return head + "\n" + marker, True


def build_ledger(messages, config=None, quote_until=None):
    """The ledger of every completed turn of the audit log.

    Returns a dict with `user_turns` (the user's own words, for the turns
    before `quote_until`), `facts` (from tool results, each with its turn and
    the ordinal of the tool call it came from), `dropped` (how many of the
    oldest facts the limit removed) and the counts of the earlier tool calls
    and results. The last turn is the current one and is not read.
    """
    config = config or MemoryConfig()
    _, turns = split_turns(messages)
    completed = turns[:-1]
    if quote_until is None:
        quote_until = len(completed)
    ordinal = 0
    names = {}
    facts, user_turns = [], []
    seen = set()
    calls_dropped = results_dropped = 0
    for number, (start, end) in enumerate(completed, start=1):
        if number <= quote_until:
            text, shortened = _shorten(
                _text(messages[start]), config.max_user_chars, "User message"
            )
            user_turns.append({"turn": number, "text": text, "shortened": shortened})
        for message in messages[start + 1 : end]:
            for call in message.get("tool_calls") or []:
                ordinal += 1
                calls_dropped += 1
                function = call.get("function") or {}
                names[call.get("id")] = (
                    "call_%d" % ordinal,
                    function.get("name") or "?",
                    _arguments(call),
                )
            if message.get("role") != "tool":
                continue
            results_dropped += 1
            evidence, tool, arguments = names.get(
                message.get("tool_call_id"), ("call_?", "?", {})
            )
            for fact in facts_from_result(tool, arguments, _text(message), config):
                key = json.dumps(fact, sort_keys=True, default=str)
                if key in seen:
                    continue  # the same fact again, from a repeated or later call
                seen.add(key)
                facts.append(
                    {"turn": number, "evidence": evidence, "tool": tool, **fact}
                )
    dropped = max(len(facts) - config.max_facts, 0)
    return {
        "version": VERSION,
        "user_turns": user_turns,
        "facts": facts[dropped:],
        "dropped": dropped,
        "earlier_tool_calls": calls_dropped,
        "earlier_tool_results": results_dropped,
    }


def _fact_line(fact):
    parts = [str(fact[k]) for k in ("place", "parameter", "period") if fact.get(k)]
    statistic = fact.get("statistic") or "value"
    if fact.get("value") is not None:
        value = fact["value"]
        value = value if isinstance(value, str) else json.dumps(value)
        unit = " %s" % fact["unit"] if fact.get("unit") else ""
        parts.append("%s: %s%s" % (statistic, value, unit))
    elif statistic != "no value":
        parts.append("%s: no value" % statistic)
    if fact.get("status"):
        status = "status %s" % fact["status"]
        if fact.get("reason"):
            status += " (%s)" % fact["reason"]
        parts.append(status)
    if fact.get("provisional") is True:
        parts.append("provisional")
    if fact.get("coverage"):
        parts.append("coverage %s" % fact["coverage"])
    if fact.get("note"):
        parts.append(str(fact["note"]))
    return "- [turn %d, %s] %s" % (fact["turn"], fact["evidence"], "; ".join(parts))


def render_ledger(ledger):
    """The ledger as the text the model reads."""
    lines = [LEDGER_HEADER]
    if ledger["dropped"]:
        lines.append(
            "- %d older facts are no longer in this memory; call a tool again "
            "if you need them." % ledger["dropped"]
        )
    said = {entry["turn"]: entry for entry in ledger["user_turns"]}
    by_turn = {}
    for fact in ledger["facts"]:
        by_turn.setdefault(fact["turn"], []).append(fact)
    for turn in sorted(set(said) | set(by_turn)):
        if turn in said:
            lines.append(
                "- [turn %d, user] %s" % (turn, json.dumps(said[turn]["text"]))
            )
        lines += [_fact_line(fact) for fact in by_turn.get(turn, [])]
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# The request view
# --------------------------------------------------------------------------- #


def build_view(messages, config=None):
    """Build the bounded request view from the audit log. Never mutates it.

    A turn of the dialogue window that has no final answer is sent as its user
    question alone, so two user messages can follow each other. The runner does
    not reach this (it stops a conversation after a failed turn); the replay
    and the token profile can, on a stored run that ended that way.
    """
    config = config or MemoryConfig()
    first_user, turns = split_turns(messages)
    if len(turns) <= 1:
        return RequestView(
            messages=copy.deepcopy(list(messages)),
            source_index=list(range(len(messages))),
            info={
                "mode": MODE_LEDGER,
                "version": VERSION,
                "turn": len(turns),
                "ledger_facts": 0,
                "ledger_chars": 0,
                "earlier_tool_results_not_resent": 0,
                "audit_messages": len(messages),
                "messages_sent": len(messages),
            },
        )
    completed = turns[:-1]
    kept = min(config.dialogue_turns, len(completed))
    window = completed[len(completed) - kept :] if kept else []
    # The turns of the dialogue window are sent word for word, so only the
    # user's words of the turns before the window are quoted in the ledger.
    ledger = build_ledger(messages, config, quote_until=len(completed) - len(window))
    text = render_ledger(ledger)

    view, source = [], []
    system = [m for m in messages[:first_user] if m.get("role") == "system"]
    prompt = "\n\n".join(_text(m) for m in system if _text(m))
    view.append({"role": "system", "content": (prompt + "\n\n" + text).strip()})
    source.append(None)

    shortened = 0
    for start, end in window:
        view.append(copy.deepcopy(messages[start]))
        source.append(start)
        answer = _final_answer(messages, start, end)
        if answer is None:
            continue
        content, cut = _shorten(
            _text(messages[answer]), config.max_answer_chars, "Earlier answer"
        )
        shortened += cut
        view.append({"role": "assistant", "content": content})
        source.append(answer)

    start, end = turns[-1]
    for index in range(start, end):
        view.append(copy.deepcopy(messages[index]))
        source.append(index)

    info = {
        "mode": MODE_LEDGER,
        "version": VERSION,
        "turn": len(turns),
        "ledger_facts": len(ledger["facts"]),
        "ledger_facts_dropped": ledger["dropped"],
        "ledger_user_turns": len(ledger["user_turns"]),
        "ledger_chars": len(text),
        "dialogue_turns_sent": len(window),
        "earlier_answers_shortened": shortened,
        "earlier_tool_calls_not_resent": ledger["earlier_tool_calls"],
        "earlier_tool_results_not_resent": ledger["earlier_tool_results"],
        "audit_messages": len(messages),
        "messages_sent": len(view),
    }
    ledger = {**ledger, "turn": len(turns), "text": text}
    return RequestView(messages=view, source_index=source, info=info, ledger=ledger)


def unpaired_tool_call_ids(messages):
    """Tool-call IDs without their result, and results without their call."""
    called, answered = [], []
    for message in messages:
        for call in message.get("tool_calls") or []:
            called.append(call.get("id"))
        if message.get("role") == "tool":
            answered.append(message.get("tool_call_id"))
    return {
        "calls_without_result": [i for i in called if i not in answered],
        "results_without_call": [i for i in answered if i not in called],
    }
