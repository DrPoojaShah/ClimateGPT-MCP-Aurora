"""Opt-in variants of what the model reads from the server (draft card:
"Optimise the System Prompt and Tool Schemas", partner meeting 10 November 2026).

Three independent settings, read from the environment each time the tools
are listed or a result is returned. Unset, the server does not use this
module's text at all: it sends the descriptions, schemas and results that
the rest of the server defines (the default wording is 01A-178's, in
tool_descriptions.py above the marked line), byte for byte, whatever that
wording is at the time.

``TEAM_AURORA_TOOL_DESCRIPTIONS``
    ``frozen`` (default) or ``short-v1``: shorter tool and parameter
    descriptions, and no pydantic ``title`` keys in the schemas.
``TEAM_AURORA_RESULT_QUALIFICATIONS``
    ``in-result`` (default) or ``in-description``: a successful result no
    longer repeats its fixed ``limitations`` sentences; the tool description
    states them once. Caveats that belong to one result (status, reason,
    message, provisional flags, counts, coverage, the explanation) stay in
    the result.
``TEAM_AURORA_RESULT_FORMAT``
    ``frozen`` (default), ``compact-v1`` or ``compact-v2``. ``compact-v1``
    drops null/empty values and fixed notes, and compacts daily rows. The
    experiment-only ``compact-v2`` selects separately versioned formats
    for seasonal-cycle, GSA annual point and comparison, and NASA daily
    results.

Errors are never changed. Arguments, validation and the calculations are the
same under every setting: only the representation sent to the model differs.
"""

from __future__ import annotations

import copy
import os
from dataclasses import dataclass
from typing import Any, Mapping

from src.mcp import tool_descriptions as describe

DESCRIPTIONS_ENV = "TEAM_AURORA_TOOL_DESCRIPTIONS"
QUALIFICATIONS_ENV = "TEAM_AURORA_RESULT_QUALIFICATIONS"
RESULT_FORMAT_ENV = "TEAM_AURORA_RESULT_FORMAT"

FROZEN = "frozen"
SHORT_V1 = "short-v1"
IN_RESULT = "in-result"
IN_DESCRIPTION = "in-description"
COMPACT_V1 = "compact-v1"
COMPACT_V2 = "compact-v2"
DAILY_COMPACT_V2_FORMAT_VERSION = "01A-216-v1.4r1"
GSA_ANNUAL_COMPACT_V2_FORMAT_VERSION = "01A-216-v1.5r1"

CHOICES = {
    DESCRIPTIONS_ENV: (FROZEN, SHORT_V1),
    QUALIFICATIONS_ENV: (IN_RESULT, IN_DESCRIPTION),
    RESULT_FORMAT_ENV: (FROZEN, COMPACT_V1, COMPACT_V2),
}
ENVIRONMENT = tuple(CHOICES)


@dataclass(frozen=True)
class Settings:
    descriptions: str = FROZEN
    qualifications: str = IN_RESULT
    result_format: str = FROZEN

    @property
    def frozen(self) -> bool:
        return self == Settings()

    def as_config(self) -> dict[str, str]:
        return {
            DESCRIPTIONS_ENV: self.descriptions,
            QUALIFICATIONS_ENV: self.qualifications,
            RESULT_FORMAT_ENV: self.result_format,
        }


def settings(environ: Mapping[str, str] | None = None) -> Settings:
    """The settings in force; an unknown value is an error, never a default."""
    environ = os.environ if environ is None else environ
    values = []
    for name, choices in CHOICES.items():
        value = environ.get(name, "").strip() or choices[0]
        if value not in choices:
            raise ValueError(f"{name} must be one of {', '.join(choices)}: {value!r}")
        values.append(value)
    return Settings(*values)


# --------------------------------------------------------------------------- #
# Descriptions and schemas
# --------------------------------------------------------------------------- #


def tool_description(name: str, chosen: Settings, current: str | None = None) -> str:
    """The description of one tool under the chosen settings.

    `current` is the description the tool is registered with (the default
    wording, owned by 01A-178). A variant that does not replace the text
    starts from it, so this module never holds a copy of that wording, and a
    tool this module does not know keeps its own description.
    """
    if current is None:
        current = describe.FROZEN[name]
    text = current
    if chosen.descriptions == SHORT_V1:
        text = describe.SHORT.get(name, current)
    if chosen.qualifications == IN_DESCRIPTION:
        for old, new in describe.QUALIFICATION_EDITS:
            text = text.replace(old, new)
        if name in describe.QUALIFICATIONS:
            text += (
                "\n\n" + describe.QUALIFICATIONS_LEAD + describe.QUALIFICATIONS[name]
            )
    if chosen.result_format == COMPACT_V1 and describe.COMPACT_NOTES.get(name):
        text += "\n\n" + describe.COMPACT_NOTES[name]
    return text


def _without_titles(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _without_titles(item)
            for key, item in value.items()
            # "title" is a schema keyword here; no tool has a property of
            # that name (checked by the tests).
            if key != "title"
        }
    if isinstance(value, list):
        return [_without_titles(item) for item in value]
    return value


def tool_schema(name: str, schema: dict[str, Any], chosen: Settings) -> dict[str, Any]:
    """The input schema of one tool under the chosen settings (a copy)."""
    if chosen.descriptions != SHORT_V1:
        return schema
    schema = _without_titles(copy.deepcopy(schema))
    keys = describe.PARAMETER_KEYS.get(name, {})
    for prop, definition in schema.get("properties", {}).items():
        if prop in keys:
            definition["description"] = describe.SHORT_PARAMETERS[keys[prop]]
    return schema


# --------------------------------------------------------------------------- #
# Results
# --------------------------------------------------------------------------- #

# Fixed text of the 01A-216 formats: how to rebuild the full ADR-0002 records
# from the compact result, and pointers to the source details. The same in
# every result of a tool, and not needed to answer.
_FIXED_NOTES = frozenset(
    {
        "shared_null_fields",
        "derived_fields",
        "reconstruct",
        "rounding",
        "source_details",
        "source_details_tool",
    }
)
# Provenance of the record format and of the provider's unit spelling; the
# unit itself, the dataset version and the source product stay.
_REPEATED_PROVENANCE = frozenset({"schema_version", "source_unit"})
# A null here is the answer ("no value"), not an unused field.
_MEANINGFUL_NULL = frozenset({"value"})
_ROW_KEYS = ("date", "value")


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, (dict, list, str)) and not value)


def _prune(value: Any) -> Any:
    """Drop null and empty fields and the fixed notes; rows are left alone."""
    if isinstance(value, dict):
        kept = {}
        for key, item in value.items():
            if key in _FIXED_NOTES or key in _REPEATED_PROVENANCE:
                continue
            item = _prune(item)
            if _is_empty(item) and key not in _MEANINGFUL_NULL:
                continue
            kept[key] = item
        return kept
    if isinstance(value, list):
        # Only objects inside a list are pruned: a null inside a row is a
        # value in a fixed position.
        return [_prune(item) if isinstance(item, dict) else item for item in value]
    return value


def _compact_daily_series(series: dict[str, Any]) -> dict[str, Any]:
    """NASA POWER daily result: say once what is the same on every row."""
    series = dict(series)
    metadata = {
        key: item
        for key, item in (series.get("metadata") or {}).items()
        if series.get(key) != item
    }
    if metadata:
        series["metadata"] = metadata
    else:
        series.pop("metadata", None)
    parameters = [dict(item) for item in series.get("parameter_series") or []]
    products = {item.get("source_product") for item in parameters}
    if parameters and len(products) == 1 and None not in products:
        series["source_product"] = products.pop()
        for item in parameters:
            del item["source_product"]
    for item in parameters:
        # "T2M (Richmond, VA)": the layer and the place are already given.
        item.pop("variable_name", None)
        fields = list(item.get("value_fields") or [])
        rows = item.get("values") or []
        constant, varying = {}, []
        for index, field in enumerate(fields):
            column = [row[index] for row in rows]
            same = bool(rows) and all(cell == column[0] for cell in column)
            if field in _ROW_KEYS or not same:
                varying.append(index)
            elif column[0] is not None:
                constant[field] = column[0]
        item["value_fields"] = [fields[index] for index in varying]
        item["values"] = [[row[index] for index in varying] for row in rows]
        if constant:
            item["constant_fields"] = constant
    if parameters:
        series["parameter_series"] = parameters
    return series


def compact_result(payload: dict[str, Any]) -> dict[str, Any]:
    """compact-v1 of one successful result. The input is not changed."""
    payload = copy.deepcopy(payload)
    if isinstance(payload.get("series"), dict):
        payload["series"] = _compact_daily_series(payload["series"])
    return _prune(payload)


def compact_daily_result_v2(payload: dict[str, Any]) -> dict[str, Any]:
    """Versioned compact-v2 representation of a NASA daily result."""
    result = compact_result(payload)
    result["format_version"] = DAILY_COMPACT_V2_FORMAT_VERSION
    return result


def compact_gsa_annual_result_v2(payload: dict[str, Any]) -> dict[str, Any]:
    """Versioned compact-v2 representation of a GSA annual point result."""
    result = compact_result(payload)
    result["format_version"] = GSA_ANNUAL_COMPACT_V2_FORMAT_VERSION
    return result


def present_result(payload: Any, chosen: Settings) -> Any:
    """A successful result as the model receives it under the chosen settings."""
    if chosen.frozen or not isinstance(payload, dict):
        return payload
    if payload.get("status") == "error":
        return payload
    if chosen.qualifications == IN_DESCRIPTION and "limitations" in payload:
        payload = {k: v for k, v in payload.items() if k != "limitations"}
    if chosen.result_format == COMPACT_V1:
        payload = compact_result(payload)
    return payload
