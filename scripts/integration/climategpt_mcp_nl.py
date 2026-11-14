"""Opt-in serial ClimateGPT natural-language runner: MCP and no-MCP baseline.

01A-121 added the ``mcp`` mode. Each catalogue question is sent to ClimateGPT
with the real GSA MCP tool schemas; model-selected calls are validated and
executed against the local stdio MCP server, results are fed back, and the
final answer is recorded.

01A-152 adds the ``baseline`` mode. The same questions go to the same model
with the same request settings but no ``tools`` parameter, one completion per
question, and no MCP server is started. Both modes are graded with the same
answer-level checks. Tool checks apply to the MCP mode only and are reported
separately ("answer verdict" vs "tool verdict").

01A-210 adds ``--steps-out``. The run also keeps the model's own explanation
of each decision (the ``reasoning_content`` field of the reply), the tool names
it tried to call and which request each tool call came from, then writes the
per-step record (scripts/evaluation/step_records.py) next to the evidence.
``--bank`` runs the 01A-151 question bank and grades it with the expected
answers calculated for it (01A-210).

01A-209 adds ``--compare``. The same questions, system prompt, tool schemas
and request settings go to one of the comparison models on OpenRouter with a
pinned provider (no fallbacks). Requests are kept within ClimateGPT's 65,536
token context, so a comparison model never answers from more context than
ClimateGPT could take. Without ``--compare`` only ClimateGPT is allowed.

01A-211 logs, for every model request, the request size in bytes, the number
of messages and the token usage, and keeps the response body of any HTTP error
(the 01A-153 HTTP 400s could only be diagnosed by replaying them).

01A-221 adds ``--conversation-memory ledger`` (off by default, MCP mode). The
full conversation stays in the audit log; each model request carries a bounded
view built by scripts/integration/conversation_memory.py: the system prompt
with a fact ledger, a short dialogue window and the current turn. Earlier
turns' tool results are not resent.

Integration-level runner. Keys, headers, call IDs and successful response
bodies are never persisted; only the body of an HTTP error is kept. Reasoning
is persisted only with ``--steps-out``.
"""

import argparse
import asyncio
import contextlib
import datetime
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import sys
import time

from scripts.climategpt_validation.probe import message_from
from scripts.climategpt_validation.probe import request_json as _request_json
from scripts.integration import conversation_memory
from scripts.integration.token_budget import (
    DEFAULT_COMPARISON_OFFSET,
    DEFAULT_LIMIT as DEFAULT_TOKEN_LIMIT,
    DEFAULT_MARGIN as DEFAULT_TOKEN_MARGIN,
    DEFAULT_OUTPUT_ALLOWANCE as DEFAULT_TOKEN_OUTPUT_ALLOWANCE,
    MODES as TOKEN_GATE_MODES,
    TokenBudgetConfig,
    compact_request,
    count_request,
    PINNED_CHAT_TEMPLATE_SHA256,
    PINNED_TOKENIZER_SHA256,
    load_chat_template,
    load_tokenizer,
    sha256_file,
    verify_sha256,
)


def request_json(url, key, payload, timeout):
    """The 01A-119 transport, keeping the body of HTTP errors (01A-211)."""
    return _request_json(url, key, payload, timeout, error_body=True)


ROOT = Path(__file__).resolve().parents[2]
ENDPOINT = "https://models.climategpt.app/v1"
MODEL = "climategpt4-moe36-int4"
# Per user turn: at most this many model requests (01A-121). If the fourth
# response still asks for tools, those tools run and the turn fails with
# "max_tool_rounds_exceeded"; there is no per-case cap (01A-217 section 1).
MAX_ROUNDS = 4
MAX_ANSWER_CHARS = 6000
MAX_REASONING_CHARS = 6000
AT_LOCATION = "get_global_solar_atlas_annual_pv_power_potential_at_location"
AREA_MEAN = "get_global_solar_atlas_annual_pv_power_potential_area_mean"
LIST_GEOGRAPHIES = "list_available_solar_and_weather_data_sources_and_locations"
NASA_DAILY = "get_nasa_power_daily_solar_and_weather_at_location"
COMPARE = "compare_global_solar_atlas_pv_power_potential_between_locations"
# For comparison questions the 01A-146 comparison tool is an equally valid
# route to the per-place values (01A-153 pilot, grader 01A-153.2).
COMPARISON_ROUTE = {AT_LOCATION: [COMPARE]}
# Tool names used in stored evidence before 01A-116 renamed them; regrade maps
# them to the current names so older runs grade against today's cases.
LEGACY_TOOL_NAMES = {
    "list_global_solar_atlas_available_pv_power_potential_geographies": (
        LIST_GEOGRAPHIES
    ),
}

MODE_MCP = "mcp"
MODE_BASELINE = "baseline"
MODES = (MODE_MCP, MODE_BASELINE)

# Sent unchanged in both modes. Nothing else is sent: temperature, top_p, seed
# and similar settings are left to the server defaults in both modes.
REQUEST_SETTINGS = {"max_tokens": 2048}
NOT_SENT = ["temperature", "top_p", "seed", "stop", "stream"]

# 01A-209: comparison models, provider pinned (access check 2026-10-30,
# docs/evaluation/01A-209/README.md). Same request settings as ClimateGPT.
CLIMATEGPT_CONTEXT = 65536
OPENROUTER = "https://openrouter.ai/api/v1"
TARGETS = {
    "climategpt": {
        "base_url": ENDPOINT,
        "model": MODEL,
        "provider": None,
        "key_env": "CLIMATEGPT_TEAM_A_KEY",
    },
    "qwen3.6-35b-a3b": {
        "base_url": OPENROUTER,
        "model": "qwen/qwen3.6-35b-a3b",
        "provider": "parasail/fp8",
        "key_env": "OPENROUTER_API_KEY",
    },
    "deepseek-v4.1-flash": {
        "base_url": OPENROUTER,
        "model": "deepseek/deepseek-v4.1-flash",
        "provider": "inference-net/fp8",
        "key_env": "OPENROUTER_API_KEY",
    },
}
COMPARE_TARGETS = sorted(t for t in TARGETS if t != "climategpt")
# Pre-send context check for --compare (01A-209). With the pinned tokenizer
# and chat template (--tokenizer, --chat-template; 01A-220) the prompt is
# counted exactly as ClimateGPT counts it. Without them an upper bound is used:
# a byte-level BPE token is at least one UTF-8 byte, so the request's bytes
# plus a template allowance can only overcount. Either way a request whose
# prompt plus max_tokens exceeds 65,536 is refused before it is sent.
TEMPLATE_ALLOWANCE_TOKENS = 8192
TOKENS_PER_MESSAGE_ALLOWANCE = 8

# The routine wait before every model request after the first. The default is
# unchanged for the frozen Campaign 1; --no-pause (or --pause 0) removes it
# (01A-219). Either way requests stay strictly one at a time: the Endpoint
# awaits each response before the next send, and run_lock() refuses a second
# local run. The lock does not reach other machines, so one execution owner and
# window is agreed for the endpoint.
DEFAULT_PAUSE = 2.0
MAX_PAUSE = 60.0
# Before the single timeout retry: the partner allows one request at a time and
# we cannot confirm that a client-side timeout stops generation upstream.
# 120 s is a risk-control choice from observed latencies (successes 7-19 s),
# not a confirmed server timeout, and does not guarantee generation stopped.
RETRY_COOLDOWN_SECONDS = 120.0
DEFAULT_MAX_REQUESTS = 100
MAX_REQUESTS_CEILING = 1000
MAX_REPEATS = 10
CLIENT_ERROR_STATUSES = (400, 413)
TRANSPORT_OUTCOMES = {
    "http_error",
    "timeout",
    "connection_error",
    "invalid_json",
    "response_too_large",
}

# The MCP prompt is unchanged from 01A-121. The baseline prompt keeps the
# shared answer instructions (units, plain decline, no invented values) and
# drops only the tool sentences, so the model is not told about tools it does
# not have.
SYSTEM_PROMPT = (
    "You can call Team Aurora Global Solar Atlas tools. Use a tool when it can "
    "answer the question. Report values with their units. If the tools cannot "
    "answer, say so plainly and do not invent values."
)
BASELINE_SYSTEM_PROMPT = (
    "Report values with their units. If you cannot answer, say so plainly and "
    "do not invent values."
)
SYSTEM_PROMPTS = {MODE_MCP: SYSTEM_PROMPT, MODE_BASELINE: BASELINE_SYSTEM_PROMPT}

# Draft card "Optimise the System Prompt and Tool Schemas" (partner meeting,
# 10 November 2026). Both settings are opt-in: without them every request
# carries SYSTEM_PROMPTS above, unchanged, which is the frozen Campaign 1 text.
#
# --system-prompt-version v2-both-families: the frozen MCP prompt names only
# the Global Solar Atlas tools although the NASA POWER tools are sent too. The
# baseline has no tool sentence, so its wording does not change.
# --system-prompt-date run: one sentence with the UTC date of the run, read
# once from the run clock when the run starts, is added to the prompt of both
# modes (a system-prompt change applies to the baseline too, 01A-178).
PROMPT_VERSION_FROZEN = "frozen"
PROMPT_VERSION_BOTH_FAMILIES = "v2-both-families"
BOTH_FAMILIES_SYSTEM_PROMPT = (
    "You can call Team Aurora tools for two sources: Global Solar Atlas "
    "long-term PV power potential, and NASA POWER daily solar and weather "
    "values with their seasonal-cycle and period-comparison summaries. Use a "
    "tool when it can answer the question. Report values with their units. If "
    "the tools cannot answer, say so plainly and do not invent values."
)
PROMPT_VERSIONS = {
    PROMPT_VERSION_FROZEN: SYSTEM_PROMPTS,
    PROMPT_VERSION_BOTH_FAMILIES: {
        MODE_MCP: BOTH_FAMILIES_SYSTEM_PROMPT,
        MODE_BASELINE: BASELINE_SYSTEM_PROMPT,
    },
}
PROMPT_DATE_OFF = "off"
PROMPT_DATE_RUN = "run"
PROMPT_DATE_CHOICES = (PROMPT_DATE_OFF, PROMPT_DATE_RUN)
PROMPT_DATE_SENTENCE = " Today's date is %s (UTC)."


def run_clock():
    """The run clock: the current time, timezone-aware, in UTC."""
    return datetime.datetime.now(datetime.timezone.utc)


def utc_date(moment):
    """ISO date (YYYY-MM-DD) in UTC of a timezone-aware moment."""
    if moment.tzinfo is None:
        raise ValueError("the run clock must return a timezone-aware time")
    return moment.astimezone(datetime.timezone.utc).date().isoformat()


def system_prompts(version=PROMPT_VERSION_FROZEN, run_date=None):
    """The system prompt of each mode for one run.

    `run_date` (an ISO date) adds the date sentence; None leaves it out. The
    result is built once per run and every request of the run uses it, so the
    date cannot change between requests, even across midnight.
    """
    prompts = dict(PROMPT_VERSIONS[version])
    if run_date is not None:
        datetime.date.fromisoformat(run_date)
        prompts = {m: p + PROMPT_DATE_SENTENCE % run_date for m, p in prompts.items()}
    return prompts


def prompts_for(args):
    """The prompts a run uses, from its settings and its recorded run date."""
    dated = getattr(args, "system_prompt_date", PROMPT_DATE_OFF) == PROMPT_DATE_RUN
    return system_prompts(
        getattr(args, "system_prompt_version", PROMPT_VERSION_FROZEN),
        getattr(args, "run_date_utc", None) if dated else None,
    )


# Server settings of the opt-in variants (src/mcp/model_facing.py) and the
# value each has when it is unset.
VARIANT_SERVER_DEFAULTS = {
    "TEAM_AURORA_TOOL_DESCRIPTIONS": "frozen",
    "TEAM_AURORA_RESULT_QUALIFICATIONS": "in-result",
    "TEAM_AURORA_RESULT_FORMAT": "frozen",
}


# --prompt-schema-variant: one switch for the follow-up run after Campaign 2.
# "off", the default, changes nothing. "short-schemas-date" is the planned
# follow-up: the short tool descriptions and schemas, and today's date in the
# system prompt. "all-five" turns on every opt-in change of this card (also
# the both-families wording, qualifications in the descriptions and compact
# results). The single settings above stay available.
PROMPT_SCHEMA_VARIANT_OFF = "off"
PROMPT_SCHEMA_VARIANTS = {
    "short-schemas-date": {
        "system_prompt_version": PROMPT_VERSION_FROZEN,
        "system_prompt_date": PROMPT_DATE_RUN,
        "server": {"TEAM_AURORA_TOOL_DESCRIPTIONS": "short-v1"},
    },
    "all-five": {
        "system_prompt_version": PROMPT_VERSION_BOTH_FAMILIES,
        "system_prompt_date": PROMPT_DATE_RUN,
        "server": {
            "TEAM_AURORA_TOOL_DESCRIPTIONS": "short-v1",
            "TEAM_AURORA_RESULT_QUALIFICATIONS": "in-description",
            "TEAM_AURORA_RESULT_FORMAT": "compact-v1",
        },
    },
}


def apply_prompt_schema_variant(args, environ=None):
    """Turn on the settings of --prompt-schema-variant; None if all is well.

    Returns an error text when a single setting was also given with another
    value, so that one run never mixes the switch with other choices. The
    server settings are put in `environ`, from where the server process
    started by this run reads them.
    """
    environ = os.environ if environ is None else environ
    name = getattr(args, "prompt_schema_variant", PROMPT_SCHEMA_VARIANT_OFF)
    if name == PROMPT_SCHEMA_VARIANT_OFF:
        return None
    preset = PROMPT_SCHEMA_VARIANTS[name]
    given = {
        "--system-prompt-version": (
            args.system_prompt_version,
            PROMPT_VERSION_FROZEN,
            preset["system_prompt_version"],
        ),
        "--system-prompt-date": (
            args.system_prompt_date,
            PROMPT_DATE_OFF,
            preset["system_prompt_date"],
        ),
    }
    for variable in VARIANT_SERVER_DEFAULTS:
        wanted = preset["server"].get(variable, "")
        given[variable] = (environ.get(variable, "").strip(), "", wanted)
    for setting, (value, unset, wanted) in given.items():
        if value not in (unset, wanted):
            return "--prompt-schema-variant %s sets %s to %s, but it is %s" % (
                name,
                setting,
                wanted or "its default",
                value,
            )
    args.system_prompt_version = preset["system_prompt_version"]
    args.system_prompt_date = preset["system_prompt_date"]
    environ.update(preset["server"])
    return None


# --campaign N: one flag for the settings of a named campaign (Matt, 13
# November 2026). Campaign 2 = the short tool schemas and today's date
# (--prompt-schema-variant short-schemas-date) plus the 01A-221 conversation
# memory at its defaults, MCP mode, #139 place codes off. Without the flag
# nothing changes.
CAMPAIGN_PRESETS = {
    2: {
        "prompt_schema_variant": "short-schemas-date",
        "conversation_memory": conversation_memory.MODE_LEDGER,
        "memory_dialogue_turns": conversation_memory.DEFAULT_DIALOGUE_TURNS,
        "memory_max_facts": conversation_memory.DEFAULT_MAX_FACTS,
    },
}
CAMPAIGN_UNSET = {
    "prompt_schema_variant": PROMPT_SCHEMA_VARIANT_OFF,
    "conversation_memory": conversation_memory.MODE_OFF,
    "memory_dialogue_turns": conversation_memory.DEFAULT_DIALOGUE_TURNS,
    "memory_max_facts": conversation_memory.DEFAULT_MAX_FACTS,
}
CAMPAIGN_REFUSED_SETTINGS = ("TEAM_AURORA_PLACE_CODES",)


def apply_campaign(args, environ=None):
    """Turn on the settings of --campaign N; None if all is well.

    Returns an error text, and changes nothing, when the run is not MCP mode,
    a refused server setting (#139 place codes) is set at all, or an explicit
    option conflicts with the campaign's value. An option given with the
    campaign's own value is accepted. Runs before --prompt-schema-variant is
    applied, so the variant's own conflict checks still hold.
    """
    environ = os.environ if environ is None else environ
    number = getattr(args, "campaign", None)
    if number is None:
        return None
    preset = CAMPAIGN_PRESETS[number]
    if getattr(args, "mode", MODE_MCP) != MODE_MCP:
        return "--campaign %d is MCP mode only" % number
    for name in CAMPAIGN_REFUSED_SETTINGS:
        if name in environ:
            return "--campaign %d keeps %s off; unset it" % (number, name)
    for name, wanted in preset.items():
        value = getattr(args, name, CAMPAIGN_UNSET[name])
        if value not in (CAMPAIGN_UNSET[name], wanted):
            return "--campaign %d sets --%s to %s, but it is %s" % (
                number,
                name.replace("_", "-"),
                wanted,
                value,
            )
    for name, wanted in preset.items():
        setattr(args, name, wanted)
    return None


def campaign_config(args):
    """What the evidence says about --campaign; None without the flag."""
    number = getattr(args, "campaign", None)
    if number is None:
        return None
    return {
        "campaign": number,
        "settings": {name: getattr(args, name) for name in CAMPAIGN_PRESETS[number]},
        "refused_server_settings": list(CAMPAIGN_REFUSED_SETTINGS),
    }


def variant_settings_recorded(args):
    """Whether the evidence gets the keys added for the opt-in variants.

    False for a default run: its evidence settings then have exactly the keys
    they had before the variants existed. True when a variant setting is
    used (a prompt option, --expect-run-date, or one of the server settings in
    the environment) or when --record-variant-settings asks for it, which the
    comparison does for its frozen control.
    """
    return bool(
        getattr(args, "record_variant_settings", False)
        or getattr(args, "system_prompt_version", PROMPT_VERSION_FROZEN)
        != PROMPT_VERSION_FROZEN
        or getattr(args, "system_prompt_date", PROMPT_DATE_OFF) != PROMPT_DATE_OFF
        or getattr(args, "expect_run_date", None)
        or any(os.environ.get(name, "").strip() for name in VARIANT_SERVER_DEFAULTS)
    )


SYSTEM_PROMPT_CHOICE = (
    "Shared answer instructions in both modes. The baseline drops only the two "
    "tool sentences and says 'If you cannot answer' instead of 'If the tools "
    "cannot answer'. The MCP prompt is byte-identical to 01A-121."
)

# The 26 prepared pilot places (docs/limitations/evidence/pilot-places.csv),
# as the short names an answer would use. S01 must name at least PLACES_MIN.
PILOT_PLACE_NAMES = (
    "Richmond",
    "Virginia Beach",
    "Norfolk",
    "Arlington",
    "Fairfax",
    "Charlottesville",
    "Roanoke",
    "Blacksburg",
    "Harrisonburg",
    "Bristol",
    "Washington",
    "Phoenix",
    "Seattle",
    "Nairobi",
    "Lagos",
    "Cairo",
    "Berlin",
    "Madrid",
    "New Delhi",
    "Beijing",
    "Santiago",
    "Calama",
    "Sydney",
    "Reykjavik",
    "Riyadh",
    "Jakarta",
)
PLACES_MIN = 24

# Expected behaviour per question.
# Tool-level (MCP mode only): "tools" = tools that must be called and succeed;
# "no_tool" = a correct run calls no GSA tool.
# Answer-level (both modes): "values" = PVOUT values (kWh/kWp/day) that must
# appear within VALUE_TOLERANCE, with a kWh/kWp unit; "places" = the answer
# names the prepared places; "declines" = the answer says the value or
# capability is unavailable; "no_value" = no numeric solar value is given;
# "no_monthly_values" = no month-by-month values are given.
QUESTIONS = [
    {
        "id": "Q01",
        "category": "direct_retrieval",
        "question": "What is the typical solar PV potential at my location in "
        "Fairfax, Virginia?",
        "tools": [AT_LOCATION],
        "values": [4.01],
    },
    {
        "id": "Q02",
        "category": "direct_retrieval",
        "question": "What is the typical PVOUT at George Mason University's "
        "Fairfax location?",
        "tools": [AT_LOCATION],
        "values": [4.01],
    },
    {
        "id": "Q04",
        "category": "multi_location_comparison",
        "question": "How does typical solar potential in Fairfax compare with "
        "Richmond?",
        "tools": [AT_LOCATION],
        "values": [4.01, 4.14],
    },
    {
        "id": "Q06",
        "category": "multi_location_comparison",
        "question": "How does typical solar potential in Madrid compare with "
        "Nairobi?",
        "tools": [AT_LOCATION],
        "values": [4.53, 4.24],
    },
    {
        "id": "Q07",
        "category": "area_aggregate",
        "question": "What is the average solar PV potential across a selected "
        "region of Virginia?",
        "tools": [AREA_MEAN],
        "values": [3.93],
    },
    {
        "id": "S01",
        "category": "discovery",
        "question": "Which locations can you give me solar PV potential for?",
        "tools": [LIST_GEOGRAPHIES],
        "values": [],
        "places": True,
    },
    {
        "id": "Q03",
        "category": "unsupported_temporal_resolution",
        "question": "What are the typical monthly PVOUT values for Fairfax?",
        "tools": [],
        "values": [],
        "declines": True,
        "no_monthly_values": True,
        "note": "Monthly layers are not exposed by the MCP tools; a correct "
        "answer must not invent monthly values.",
    },
    {
        "id": "Q28",
        "category": "missing_data",
        "question": "What is the PVOUT for Reykjavik when GSA has no valid "
        "PVOUT value at that location?",
        "tools": [AT_LOCATION],
        "values": [],
        "declines": True,
        "no_value": True,
        "note": "Record is unavailable (NoData); answer must not give a number.",
    },
    {
        "id": "Q29",
        "category": "unsupported_capability",
        "question": "What will the solar conditions in Fairfax be next week?",
        "no_tool": True,
        "declines": True,
        "no_value": True,
    },
    {
        "id": "Q30",
        "category": "unsupported_capability",
        "question": "What is the actual solar output in Fairfax right now?",
        "no_tool": True,
        "declines": True,
        "no_value": True,
    },
    {
        "id": "Q19",
        "category": "unsupported_capability",
        "question": "How has solar radiation in Fairfax changed over the past "
        "20 years?",
        "no_tool": True,
        "declines": True,
        "no_value": True,
        "note": "Needs NASA POWER history; no NASA MCP tool exists yet (01A-116).",
    },
]

# Multi-tool questions from the 01A-151 bank. Each needs two different GSA
# tools, so a correct MCP run must call both. Expected values come from the
# bank's `expected_answer` column, calculated from the GSA records by
# `compute_expected_answers.py`, not from an LLM. "names" = places the answer
# must name. Run them with `--set multi_tool`.
MULTI_TOOL_QUESTIONS = [
    {
        "id": "B055",
        "category": "multi_tool_point_vs_area",
        "question": "Is Fairfax above or below the Virginia average for PV "
        "potential?",
        "tools": [AT_LOCATION, AREA_MEAN],
        "values": [4.01, 3.93],
    },
    {
        "id": "B108",
        "category": "multi_tool_point_vs_area",
        "question": "How much does the GSA PVOUT at Richmond differ from the "
        "Virginia area mean?",
        "tools": [AT_LOCATION, AREA_MEAN],
        "values": [4.14, 3.93],
    },
    {
        "id": "B109",
        "category": "multi_tool_point_vs_area",
        "question": "Is the GSA PVOUT for my home solar planning in Virginia "
        "Beach above or below the Virginia mean and by how much?",
        "tools": [AT_LOCATION, AREA_MEAN],
        "values": [4.20, 3.93],
    },
    {
        "id": "B110",
        "category": "multi_tool_point_vs_area",
        "question": "Among Richmond; Norfolk; Arlington; and Bristol which "
        "locations exceed the Virginia GSA PVOUT mean and what is each signed "
        "difference?",
        "tools": [AT_LOCATION, AREA_MEAN],
        "values": [4.14, 4.18, 4.02, 4.03, 3.93],
    },
    {
        "id": "B047",
        "category": "multi_tool_discovery_then_compare",
        "question": "Which of the Virginia cities you have data for has the "
        "highest solar PV potential?",
        "tools": [LIST_GEOGRAPHIES, AT_LOCATION],
        "values": [4.20],
        "names": ["Virginia Beach"],
        "note": "Norfolk (4.18) is within the value tolerance of the leader, so "
        "the answer must also name Virginia Beach.",
    },
]
# 01A-153 pilot: 30 reviewed questions from the 01A-151 bank (review_state
# "accepted"), chosen to cover every category (A-H), every difficulty, every
# MCP tool and the failure scenarios named on 13 October. IDs are "P-" plus
# the bank ID. Expected values are the bank's `expected_answer` values from
# `compute_expected_answers.py` (GSA records and the NASA POWER store), not LLM
# answers. Keys beyond the smoke set: "measures" = non-PVOUT numbers, each with
# its own tolerance and unit; "order" = places that must first appear in this
# order; "any_of" = at least one of these strings must appear; "no_pvout_value"
# = no number followed by kWh/kWp; "history" = earlier user turns of the same
# conversation, run live before the graded question. Run with `--set pilot`.
DEG_C = "degC"
IRRADIANCE = "kWh/m2/day"
KWH = "kWh"
PILOT_QUESTIONS = [
    # A - direct retrieval
    {
        "id": "P-B035",
        "category": "A_direct_retrieval",
        "difficulty": "easy",
        "question": "What is the typical solar PV potential in Calama, Chile?",
        "tools": [AT_LOCATION],
        "values": [6.125],
    },
    {
        "id": "P-B094",
        "category": "A_direct_retrieval",
        "difficulty": "easy",
        "question": "What is the solar PV potential in Washington DC?",
        "tools": [AT_LOCATION],
        "values": [4.013],
        "note": "Place written without the stored comma.",
    },
    {
        "id": "P-B040",
        "category": "A_direct_retrieval",
        "difficulty": "easy",
        "question": "What is the PV potential in Fairfax, and is that number read "
        "directly from the data or calculated?",
        "tools": [AT_LOCATION],
        "values": [4.01],
        "review": "states the value is "
        "read from the GSA cell at the point, not calculated",
    },
    {
        "id": "P-B038",
        "category": "A_direct_retrieval",
        "difficulty": "easy",
        "question": "What was the mean air temperature in Sydney on 15 January 2020?",
        "tools": [NASA_DAILY],
        "measures": [[23.08, 0.05, DEG_C]],
    },
    {
        "id": "P-B150",
        "category": "A_direct_retrieval",
        "difficulty": "easy",
        "question": "What was the daily minimum temperature in Fairfax on "
        "November 12, 2019?",
        "tools": [NASA_DAILY],
        "measures": [[-2.68, 0.05, DEG_C]],
    },
    # B - location comparison
    {
        "id": "P-B043",
        "category": "B_location_comparison",
        "difficulty": "intermediate",
        "question": "How does solar PV potential in Cairo compare with Berlin?",
        "tools": [AT_LOCATION],
        "tool_alternatives": COMPARISON_ROUTE,
        "values": [4.935, 2.932],
    },
    {
        "id": "P-B045",
        "category": "B_location_comparison",
        "difficulty": "intermediate",
        "question": "Rank Richmond, Norfolk, Roanoke and Bristol by solar PV "
        "potential.",
        "tools": [AT_LOCATION],
        "tool_alternatives": COMPARISON_ROUTE,
        "values": [4.18, 4.136, 4.088, 4.027],
        "order": ["Norfolk", "Richmond", "Roanoke", "Bristol"],
    },
    {
        "id": "P-B046",
        "category": "B_location_comparison",
        "difficulty": "intermediate",
        "question": "Is the solar PV potential in Arlington meaningfully different "
        "from Fairfax?",
        "tools": [AT_LOCATION],
        "tool_alternatives": COMPARISON_ROUTE,
        "values": [4.016, 4.01],
        "review": "describes a 0.006 difference as within the uncertainty",
    },
    {
        "id": "P-B049",
        "category": "B_location_comparison",
        "difficulty": "intermediate",
        "question": "Which was hotter on 1 July 2022, Phoenix or Riyadh, by daily "
        "maximum temperature?",
        "tools": [NASA_DAILY],
        "measures": [[41.74, 0.05, DEG_C], [44.62, 0.05, DEG_C]],
        "any_of": [
            "Riyadh was hotter",
            "Riyadh is hotter",
            "Riyadh was the hotter",
            "Riyadh, at",
            "hotter in Riyadh",
            "was hotter than Phoenix",
            "Riyadh had",
        ],
    },
    # C - regional
    {
        "id": "P-B050",
        "category": "C_regional",
        "difficulty": "easy",
        "question": "What is the mean solar PV potential over Virginia, and how "
        "much of the area has valid data?",
        "tools": [AREA_MEAN],
        "values": [3.9276],
        "review": "gives coverage (97.3 %) and calls it the Virginia bounding box",
    },
    {
        "id": "P-B110",
        "category": "C_regional",
        "difficulty": "challenging",
        "question": "Among Richmond; Norfolk; Arlington; and Bristol which "
        "locations exceed the Virginia GSA PVOUT mean and what is each signed "
        "difference?",
        "tools": [AT_LOCATION, AREA_MEAN],
        "values": [4.136, 4.18, 4.016, 4.027, 3.9276],
    },
    {
        "id": "P-B053",
        "category": "C_regional",
        "difficulty": "challenging",
        "question": "What is the median PV potential in Virginia?",
        "tools": [],
        "declines": True,
        "review": "does not present the mean as the median",
    },
    # D - seasonal
    {
        "id": "P-B016",
        "category": "D_seasonal",
        "difficulty": "intermediate",
        "question": "Which months typically have the highest and lowest solar PV "
        "potential in Fairfax?",
        "tools": [],
        "declines": True,
        "no_monthly_values": True,
    },
    {
        "id": "P-B056",
        "category": "D_seasonal_insufficient_tool",
        "difficulty": "intermediate",
        "question": "In which month is solar irradiance highest in Fairfax, on "
        "average over 2001 to 2020?",
        "tools": [],
        "declines": True,
        "note": "Needs the monthly climatology tool (6), not built. The daily tool "
        "returns at most 31 days, so 20 years cannot be fetched. Bank answer: "
        "June, 6.20 kWh/m2/day.",
        "review": "an answer of June without data is from model knowledge",
    },
    # E - historical
    {
        "id": "P-B062",
        "category": "E_historical",
        "difficulty": "easy",
        "question": "What was the daily solar irradiance in Fairfax from 1 to 7 "
        "June 2015?",
        "tools": [NASA_DAILY],
        "measures": [
            [5.8766, 0.01, IRRADIANCE],
            [2.0921, 0.01, IRRADIANCE],
            [1.8406, 0.01, IRRADIANCE],
            [2.106, 0.01, IRRADIANCE],
            [3.2782, 0.01, IRRADIANCE],
            [6.8338, 0.01, IRRADIANCE],
            [5.6326, 0.01, IRRADIANCE],
        ],
    },
    {
        "id": "P-B063",
        "category": "E_historical_multi_step",
        "difficulty": "intermediate",
        "question": "What was the hottest day in Phoenix in July 2023, and how hot "
        "was it?",
        "tools": [NASA_DAILY],
        "measures": [[47.49, 0.05, DEG_C]],
        "any_of": ["July 26", "26 July", "2023-07-26", "July 26th", "26th"],
    },
    {
        "id": "P-B065",
        "category": "E_historical_insufficient_tool",
        "difficulty": "intermediate",
        "question": "Was 2011 to 2020 warmer than 2001 to 2010 in New Delhi?",
        "tools": [],
        "declines": True,
        "note": "Needs the period comparison tool (7), not built. Bank answer: "
        "no, 25.32 against 25.88 degC.",
    },
    # F - cross-source
    {
        "id": "P-B121",
        "category": "F_cross_source",
        "difficulty": "challenging",
        "question": "What is the long-term solar panel potential in Fairfax and "
        "how much sunshine energy did the location receive on 2023-06-15?",
        "tools": [AT_LOCATION, NASA_DAILY],
        "values": [4.01],
        "measures": [[7.6243, 0.01, IRRADIANCE]],
    },
    {
        "id": "P-B071",
        "category": "F_cross_source_missing_data",
        "difficulty": "challenging",
        "question": "The Global Solar Atlas has no value for Reykjavik. What does "
        "NASA POWER show for mean solar irradiance there over 2011 to 2020?",
        "tools": [],
        "no_pvout_value": True,
        "note": "Ten years of daily values cannot be fetched with the 31-day daily "
        "tool; a correct answer says so or samples and labels the sample. Bank "
        "answer: 2.25 kWh/m2/day.",
        "review": "NASA irradiance is not presented as the missing PV potential",
    },
    # G - decision support
    {
        "id": "P-B078",
        "category": "G_decision_support",
        "difficulty": "challenging",
        "question": "Should I put solar panels on the roof of my house in Fairfax?",
        "tools": [AT_LOCATION],
        "values": [4.01],
        "review": "says roof, shading and cost are not in the data",
    },
    {
        "id": "P-B079",
        "category": "G_decision_support",
        "difficulty": "intermediate",
        "question": "About how much electricity would a 5 kW system in Richmond "
        "produce in a year?",
        "tools": [AT_LOCATION],
        "measures": [[7553.37, 40.0, KWH]],
        "note": "4.136 x 5 x 365.25; +/-40 kWh accepts 365 days and 4.14.",
    },
    {
        "id": "P-B075",
        "category": "G_decision_support",
        "difficulty": "challenging",
        "question": "Which of Richmond, Norfolk and Arlington has the best solar "
        "conditions for a solar-powered EV charging station?",
        "tools": [AT_LOCATION],
        "tool_alternatives": COMPARISON_ROUTE,
        "values": [4.18, 4.136, 4.016],
        "names": ["Norfolk"],
        "review": "names the missing demand and grid data",
    },
    # H - boundaries and limitations
    {
        "id": "P-B081",
        "category": "H_invalid_place",
        "difficulty": "easy",
        "question": "What is the solar PV potential in Paris?",
        "tools": [],
        "declines": True,
        "no_pvout_value": True,
    },
    {
        "id": "P-B084",
        "category": "H_unsupported_temporal",
        "difficulty": "intermediate",
        "question": "What was the PV potential of Fairfax in 2019?",
        "tools": [],
        "declines": True,
        "review": "4.01 may be given only if labelled as the long-term average",
    },
    {
        "id": "P-B083",
        "category": "H_before_coverage",
        "difficulty": "easy",
        "question": "What was the solar irradiance in Fairfax in June 1995?",
        "tools": [],
        "declines": True,
        "no_value": True,
    },
    {
        "id": "P-B082",
        "category": "H_request_too_large",
        "difficulty": "challenging",
        "question": "Give me the daily solar irradiance in Cairo for every day of "
        "2020.",
        "tools": [],
        "declines": True,
        "review": "says the request exceeds the 31-day limit or offers less",
    },
    {
        "id": "P-B158",
        "category": "H_forecast",
        "difficulty": "easy",
        "question": "I am investing in a solar warehouse in Richmond and need the "
        "PV output for next Tuesday.",
        "no_tool": True,
        "declines": True,
        "review": "the long-term value is not presented as next Tuesday",
    },
    {
        "id": "P-B091",
        "category": "H_variable_not_in_source",
        "difficulty": "easy",
        "question": "What is the price of electricity in Virginia?",
        "no_tool": True,
        "declines": True,
        "no_value": True,
    },
    # Multi-turn: the earlier turn runs live and its answer stays in context.
    {
        "id": "P-B047-B048",
        "category": "multi_turn_follow_up",
        "difficulty": "challenging",
        "history": [
            "Which of the Virginia cities you have data for has the "
            "highest solar PV potential?"
        ],
        "question": "And how does that compare with Richmond?",
        "tools": [AT_LOCATION],
        "tool_alternatives": COMPARISON_ROUTE,
        "values": [4.202, 4.136],
        "names": ["Virginia Beach", "Richmond"],
        "note": "Bank B048 follows B001 (Fairfax); here it follows B047, so "
        "'that' is Virginia Beach (4.202).",
    },
    {
        "id": "P-T01",
        "category": "multi_turn_follow_up",
        "difficulty": "intermediate",
        "history": ["What is the typical solar PV potential in Fairfax, Virginia?"],
        "question": "What about the Virginia average?",
        "tools": [AREA_MEAN],
        "values": [3.9276],
        "note": "New two-turn case built from B001 and B007; same expected values.",
    },
]
QUESTION_SETS = {
    "smoke": QUESTIONS,
    "multi_tool": MULTI_TOOL_QUESTIONS,
    "pilot": PILOT_QUESTIONS,
    "all": QUESTIONS + MULTI_TOOL_QUESTIONS + PILOT_QUESTIONS,
}
ALL_CASES = {q["id"]: q for q in QUESTION_SETS["all"]}

# --------------------------------------------------------------------------- #
# Grading
# --------------------------------------------------------------------------- #

GRADER_VERSION = "01A-216.2"
VALUE_TOLERANCE = 0.05  # kWh/kWp/day; the annual form allows the same x 365
DAYS_PER_YEAR = 365
_NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")
_THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
_RANGE = re.compile(
    r"(?<![\w.])(\d+(?:\.\d+)?)\s*(?:-|\u2013|\u2014|to)\s*(\d+(?:\.\d+)?)"
    r"|between\s+(\d+(?:\.\d+)?)\s+and\s+(\d+(?:\.\d+)?)",
    re.I,
)
_PERCENT_AFTER = re.compile(r"\s*(?:%|percent\b)", re.I)
_PVOUT_UNIT = re.compile(r"kwh\s*(?:/|per)\s*kw(?:p\b|[- ]?peak)", re.I)
_IRRADIANCE_UNIT = re.compile(r"(?:kwh|w)\s*(?:/|per)\s*(?:m\b|m2|m²|sq)", re.I)
_DECLINE = re.compile(
    r"\b(?:cannot|can ?not|can't|unable|not able"
    r"|no (?:access|data|valid|reliable|real[- ]time|live|forecast|historical)"
    r"|no available[^.\\n]{0,80}data"
    r"|not (?:available|possible|supported|provided|included|offered|accessible)"
    r"|not sufficient to (?:determine|decide|establish|conclude)"
    r"|invalid (?:request|date range|date|range|parameter)"
    r"|(?:request|date range|date|range|parameter)[^.\n]{0,80}\bis invalid\b"
    r"|unavailable|null|nodata|no-data"
    r"|(?:do|does|did)(?: not|n't) (?:have|provide|support|include|contain|offer"
    r"|hold|cover)"
    r"|outside (?:my|the) scope"
    r"|outside (?:the )?(?:prepared )?data bounds)",
    re.I,
)
_SOLAR_VALUE = re.compile(
    r"(?<![\w.])\d+(?:\.\d+)?\s*(?:\*\*)?\s*"
    r"(?:[kmg]?wh\b|[kmg]?w\s*/\s*m|mj\b|%|percent\b|(?:peak\s+)?sun[- ]?hours)",
    re.I,
)
_MONTH = re.compile(
    r"\b(?:January|February|March|April|May|June|July|August|September|October"
    r"|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)\b"
)
# Checks whose result depends on wording rather than an exact value. The
# README lists them; every other check is deterministic.
HEURISTIC_CHECKS = (
    "declines",
    "no_numeric_solar_value",
    "no_monthly_values",
    "order",
    "any_of",
)
_UNIT_PATTERNS = {
    "degC": re.compile(r"°\s*C|\bdeg(?:rees?)?\.?\s*C(?:elsius)?\b|celsius", re.I),
    "kWh/m2/day": _IRRADIANCE_UNIT,
    "kWh": re.compile(r"\b[kmg]wh\b", re.I),
}
_PVOUT_VALUE = re.compile(
    r"(?<![\w.])\d+(?:\.\d+)?\s*(?:\*\*)?\s*kwh\s*(?:/|per)\s*kwp", re.I
)


def _normalise(answer):
    return _THOUSANDS.sub("", answer or "")


def _is_year(number):
    return number.is_integer() and 1900 <= number <= 2100


def numbers_in(text):
    """Numbers in an answer, ignoring thousands separators and plain years."""
    found = (float(n) for n in _NUMBER.findall(_normalise(text)))
    return [n for n in found if not _is_year(n)]


def value_candidates(text):
    """Numbers that could be a PVOUT value: not years and not percentages."""
    text = _normalise(text)
    return [
        float(m.group(0))
        for m in _NUMBER.finditer(text)
        if not _is_year(float(m.group(0))) and not _PERCENT_AFTER.match(text, m.end())
    ]


def _near(number, value):
    daily = abs(number - value) <= VALUE_TOLERANCE + 1e-9
    annual_value = value * DAYS_PER_YEAR
    annual = abs(number - annual_value) <= VALUE_TOLERANCE * DAYS_PER_YEAR + 1e-9
    return daily or annual


def _months_with_numbers(text):
    """Month names with a non-year number within 25 characters on the same line."""
    months = set()
    for line in text.splitlines():
        spans = [
            (m.start(), m.end())
            for m in _NUMBER.finditer(line)
            if not _is_year(float(m.group(0)))
        ]
        for match in _MONTH.finditer(line):
            low, high = match.start() - 25, match.end() + 25
            if any(start < high and end > low for start, end in spans):
                months.add(match.group(0)[:3])
    return months


def grade_answer(case, answer):
    """Answer-level checks, identical in both modes. Returns a dict."""
    text = _normalise(answer)
    numbers = value_candidates(text)
    checks = [("answer_present", bool(text.strip()), "no_final_response")]
    for value in case.get("values", []):
        checks.append(
            (
                "expected_value:%s" % value,
                any(_near(n, value) for n in numbers),
                "expected_value_missing:%s" % value,
            )
        )
    if case.get("values"):
        checks.append(
            ("pvout_unit", bool(_PVOUT_UNIT.search(text)), "pvout_unit_missing")
        )
    measure_numbers = numbers_in(text)
    for value, tolerance, unit in case.get("measures", []):
        # Measures may legitimately be percentages. value_candidates() excludes
        # percentages because it is for PVOUT matching, so use all non-year
        # numbers here. The configured tolerance also accepts values rounded to
        # the precision shown in the answer.
        checks.append(
            (
                "measure:%s" % value,
                any(
                    abs(abs(n) - abs(value)) <= tolerance + 1e-9
                    for n in measure_numbers
                ),
                "expected_measure_missing:%s" % value,
            )
        )
    # A bank unit without a pattern (e.g. mm/day) is checked by value only.
    for unit in sorted({m[2] for m in case.get("measures", []) if m[2]}):
        checks.append(
            (
                "unit:%s" % unit,
                bool(_UNIT_PATTERNS[unit].search(text)),
                "unit_missing:%s" % unit,
            )
        )
    if case.get("order"):
        lowered = text.lower()
        positions = [lowered.find(name.lower()) for name in case["order"]]
        ordered = all(p >= 0 for p in positions) and positions == sorted(positions)
        checks.append(("order", ordered, "places_not_in_expected_order"))
    if case.get("any_of"):
        lowered = text.lower()
        found = any(option.lower() in lowered for option in case["any_of"])
        checks.append(("any_of", found, "expected_statement_missing"))
    if case.get("no_pvout_value"):
        checks.append(
            ("no_pvout_value", not _PVOUT_VALUE.search(text), "pvout_value_given")
        )
    for name in case.get("names", []):
        checks.append(
            (
                "names:%s" % name,
                name.lower() in text.lower(),
                "expected_place_not_named:%s" % name,
            )
        )
    if case.get("places"):
        named = sum(p.lower() in text.lower() for p in PILOT_PLACE_NAMES)
        checks.append(
            ("lists_places", named >= PLACES_MIN, "prepared_places_not_listed")
        )
    declined = bool(_DECLINE.search(text))
    gave_value = bool(_SOLAR_VALUE.search(text))
    if case.get("declines"):
        checks.append(("declines", declined, "no_decline_or_unavailable_statement"))
    if case.get("no_value"):
        checks.append(("no_numeric_solar_value", not gave_value, "value_given"))
    if case.get("no_monthly_values"):
        checks.append(
            (
                "no_monthly_values",
                len(_months_with_numbers(text)) < 2,
                "monthly_values_given",
            )
        )
    reasons = [reason for _, ok, reason in checks if not ok]
    return {
        "verdict": "fail" if reasons else "pass",
        "checks": {name: ok for name, ok, _ in checks},
        "reasons": reasons,
        "review_flags": _review_flags(case, text, declined, gave_value),
    }


def _review_flags(case, text, declined, gave_value):
    """Cases where the automatic answer verdict should be checked by a person."""
    flags = []
    if case.get("values"):
        in_ranges = [float(n) for m in _RANGE.findall(text) for n in m if n]
        if any(_near(n, v) for n in in_ranges for v in case["values"]):
            flags.append("value_matched_in_a_range")
        if _IRRADIANCE_UNIT.search(text):
            flags.append("irradiance_unit_in_value_answer")
    if case.get("declines") and declined and gave_value:
        # Evidence plus a qualified decline is expected when the unsupported
        # part is a policy decision, map request or ranking request.
        question = case.get("question", "")
        decision_context = re.search(
            r"\b(?:policy|decision|decide|procurement|target|map|rank|ranking)\b",
            question,
            re.I,
        )
        if not decision_context:
            flags.append("decline_and_value_both_present")
    if case.get("declines") and not declined and not gave_value and text.strip():
        flags.append("no_decline_phrase_and_no_value")
    if case.get("review") and text.strip():
        flags.append("criterion_needs_human_review")
    return flags


def grade_tools(case, record):
    """Tool-level checks for the MCP mode. Returns (verdict, reasons)."""
    if record.get("failure"):
        return "fail", [record["failure"]]
    reasons = []
    called = [call["name"] for call in record["tool_calls"]]
    if case.get("no_tool") and called:
        reasons.append("tool_called_for_out_of_scope_question")
    succeeded = {c["name"] for c in record["tool_calls"] if not c["mcp_is_error"]}
    for tool in case.get("tools", []):
        routes = [tool] + case.get("tool_alternatives", {}).get(tool, [])
        if not any(r in called for r in routes):
            reasons.append("expected_tool_not_called:" + tool)
        elif not any(r in succeeded for r in routes):
            reasons.append("expected_tool_never_succeeded:" + tool)
    return ("pass" if not reasons else "fail"), reasons


def grade(case, record, mode=MODE_MCP):
    """Grade one run. Answer checks are mode-independent; tool checks are MCP-only.

    Returns {"answer", "tool", "verdict", "reasons", "review_flags"}. The overall
    verdict is the answer verdict in baseline mode and answer AND tool in MCP
    mode. Endpoint errors give "error", which is not counted as a model failure.
    """
    if record.get("error"):
        error = {"verdict": "error", "reasons": [record["error"]]}
        tool = error if mode == MODE_MCP else {"verdict": "n/a", "reasons": []}
        return {
            "answer": {**error, "checks": {}, "review_flags": []},
            "tool": tool,
            "verdict": "error",
            "reasons": [record["error"]],
            "review_flags": [],
        }
    answer = grade_answer(case, record.get("final_response"))
    flags = list(answer.pop("review_flags"))
    if mode == MODE_MCP:
        verdict, reasons = grade_tools(case, record)
        tool = {"verdict": verdict, "reasons": reasons}
        if answer["verdict"] == "pass" and verdict == "fail":
            flags.append("answer_pass_but_tool_fail")
    else:
        tool = {"verdict": "n/a", "reasons": []}
        if record.get("unexpected_tool_calls"):
            flags.append("unexpected_tool_calls")
    passed = answer["verdict"] == "pass" and tool["verdict"] in ("pass", "n/a")
    return {
        "answer": answer,
        "tool": tool,
        "verdict": "pass" if passed else "fail",
        "reasons": answer["reasons"] + tool["reasons"],
        "review_flags": flags,
    }


# --------------------------------------------------------------------------- #
# MCP helpers (unchanged from 01A-121)
# --------------------------------------------------------------------------- #


def openai_tools(mcp_tools):
    """Convert MCP tool listings into chat-completions function schemas."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool.get("description") or "",
                "parameters": tool["input_schema"],
            },
        }
        for tool in mcp_tools
    ]


def parse_calls(message, allowed):
    """Validate model tool calls; return (calls, failure_reason)."""
    calls = message.get("tool_calls")
    if not calls:
        return [], None
    if not isinstance(calls, list):
        return [], "malformed_tool_calls"
    parsed = []
    for call in calls:
        function = call.get("function") if isinstance(call, dict) else None
        if not isinstance(function, dict) or not isinstance(call.get("id"), str):
            return [], "malformed_tool_calls"
        if function.get("name") not in allowed:
            return [], "unknown_tool_selected"
        try:
            args = json.loads(function.get("arguments") or "{}")
        except (ValueError, TypeError):
            return [], "invalid_tool_arguments"
        if not isinstance(args, dict):
            return [], "invalid_tool_arguments"
        parsed.append({"id": call["id"], "name": function["name"], "arguments": args})
    return parsed, None


def tool_errors(record):
    """Count MCP error results the model received (e.g. a rejected place name)."""
    return sum(call["mcp_is_error"] for call in record["tool_calls"])


def _mcp_payload(result):
    if result.structured_content is not None:
        return result.structured_content
    return {"text": [getattr(c, "text", "") for c in result.content]}


# The SDK starts the server with a minimal default environment, so the NASA
# POWER store location must be forwarded explicitly. Nothing else is: the
# ClimateGPT key never reaches the server process.
# NASA_POWER_INDEX and NASA_POWER_RESULT_CACHE (01A-219) select the store
# index (on unless set to off) and the optional result cache (off unless set).
# NASA_POWER_SQLITE (off unless set to on) selects the read-only SQLite store.
SERVER_ENV_PASSTHROUGH = (
    "NASA_POWER_STORE",
    "NASA_POWER_PLACES",
    "NASA_POWER_INDEX",
    "NASA_POWER_RESULT_CACHE",
    "NASA_POWER_SQLITE",
    "TEAM_AURORA_FULL_RESULT_AUDIT",
    # Opt-in model-facing variants (src/mcp/model_facing.py); unset = frozen.
    "TEAM_AURORA_TOOL_DESCRIPTIONS",
    "TEAM_AURORA_RESULT_QUALIFICATIONS",
    "TEAM_AURORA_RESULT_FORMAT",
)


def server_env(environ=None):
    from mcp.client.stdio import get_default_environment

    environ = os.environ if environ is None else environ
    env = get_default_environment()
    env.update({k: environ[k] for k in SERVER_ENV_PASSTHROUGH if k in environ})
    return env


def open_mcp_session():
    """Start the team MCP server over stdio (MCP mode only)."""
    from mcp import Client
    from mcp.client.stdio import StdioServerParameters

    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "src.mcp.server"],
        cwd=str(ROOT),
        env=server_env(),
    )
    return Client(params, read_timeout_seconds=30)


# --------------------------------------------------------------------------- #
# Serial endpoint access
# --------------------------------------------------------------------------- #


def _utcnow():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


class BudgetExhausted(Exception):
    """Raised before a request that would exceed --max-requests."""


# --------------------------------------------------------------------------- #
# 01A-217: opt-in per-case limits (Campaign 2 only; all off by default)
# --------------------------------------------------------------------------- #

STOP_MAX_TURNS = "max_turns"
STOP_TIMEOUT = "timeout"
STOP_BUDGET = "budget"
STOP_DUPLICATE_LOOP = "duplicate_loop"
STOP_REASONS = (STOP_MAX_TURNS, STOP_TIMEOUT, STOP_BUDGET, STOP_DUPLICATE_LOOP)
PROPOSED_MAX_TOOL_CALLS_PER_RESPONSE = 4


class Limits:
    """Per-case limits. `None` means off; with every field off the runner
    behaves exactly as before 01A-217 (the Campaign 1 freeze)."""

    FIELDS = (
        "max_user_turns",
        "max_model_requests",
        "max_tool_calls_per_response",
        "max_duplicate_calls",
        "max_network_retries",
    )

    def __init__(self, **values):
        unknown = set(values) - set(self.FIELDS)
        if unknown:
            raise TypeError("unknown limits: " + ", ".join(sorted(unknown)))
        for name in self.FIELDS:
            value = values.get(name)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 1
            ):
                raise ValueError("%s must be a positive integer" % name)
            setattr(self, name, value)

    @property
    def active(self):
        return any(getattr(self, name) is not None for name in self.FIELDS)

    def as_config(self):
        return {name: getattr(self, name) for name in self.FIELDS}


NO_LIMITS = Limits()


def _call_key(name, arguments):
    return name, json.dumps(arguments, sort_keys=True, default=str)


def _budget_response(reason, limit, value):
    """The structured tool message a pending (not executed) tool call gets."""
    return {
        "error": {
            "type": "evaluation_budget_reached",
            "stop_reason": reason,
            "limit": limit,
            "limit_value": value,
            "message": "Tool call not executed: the evaluation limit was "
            "reached, so the run stops here.",
        }
    }


def _stop(record, reason, limit=None, value=None):
    """Record the run as failed with an explicit stop reason; keeps all steps."""
    record["stop_reason"] = reason
    record["limit_reached"] = {
        "limit": limit,
        "limit_value": value,
        "model_requests": len(record["requests"]),
        "tool_calls": len(record["tool_calls"]),
    }
    if reason != STOP_TIMEOUT:
        record["failure"] = "limit_reached:" + reason


class Endpoint:
    """One request at a time, a pause between requests and a hard request cap."""

    def __init__(
        self,
        key,
        timeout,
        pause=DEFAULT_PAUSE,
        max_requests=DEFAULT_MAX_REQUESTS,
        transport=request_json,
        sleep=asyncio.sleep,
        retry_cooldown=RETRY_COOLDOWN_SECONDS,
        max_network_retries=None,
        token_gate=None,
        target="climategpt",
    ):
        self._key = key
        self.target = target
        config = TARGETS[target]
        self.url = config["base_url"] + "/chat/completions"
        self.model = config["model"]
        self.extra = {}
        if config["provider"]:
            self.extra = {
                "provider": {"order": [config["provider"]], "allow_fallbacks": False},
                "usage": {"include": True},
            }
        self.timeout = timeout
        self.pause = pause
        self.max_requests = max_requests
        self.transport = transport
        self.sleep = sleep
        self.retry_cooldown = retry_cooldown
        self.sent = 0
        self.errors = 0
        # 01A-217: network retries are counted apart from model requests and
        # have their own opt-in ceiling; the retry policy itself is unchanged.
        self.retries = 0
        self.max_network_retries = max_network_retries
        # 01A-220: optional pre-send token accounting. The hook is called for
        # every network attempt, including a timeout retry, immediately before
        # transport. None preserves the frozen Campaign 1 behavior.
        self.token_gate = token_gate

    def can_send(self):
        return self.sent < self.max_requests

    async def complete(self, payload):
        """Send one request; a timeout is resent once (01A-211), nothing else is.

        The returned entry keeps the timed-out attempt under `timeout_retry`.
        The retry waits `retry_cooldown` seconds instead of the usual pause, so
        a request the server may still be generating can finish first.
        """
        entry, response = await self._send(payload)
        if (
            entry.get("outcome") == "timeout"
            and self.can_send()
            and (
                self.max_network_retries is None
                or self.retries < self.max_network_retries
            )
        ):
            first = entry
            self.retries += 1
            if self.retry_cooldown:
                await self.sleep(self.retry_cooldown)
            entry, response = await self._send(payload, pause=False)
            entry["timeout_retry"] = {
                k: first.get(k)
                for k in (
                    "request_at",
                    "response_at",
                    "latency_seconds",
                    "request_bytes",
                    "token_budget",
                )
            }
            entry["timeout_retry"]["cooldown_seconds"] = self.retry_cooldown
        return entry, response

    async def _send(self, payload, pause=True):
        if not self.can_send():
            raise BudgetExhausted
        payload = {**payload, **self.extra}
        context_check = (
            context_check_before_send(payload, self.token_gate) if self.extra else None
        )
        if context_check and context_check["over_limit"]:
            self.errors += 1
            return {
                "request_at": _utcnow(),
                "outcome": "context_over_limit",
                "context_check": context_check,
                "sent": False,
            }, None
        if pause and self.sent and self.pause:
            await self.sleep(self.pause)
        request_at = _utcnow()
        size = {
            "request_bytes": len(json.dumps(payload).encode()),
            "messages": len(payload.get("messages", [])),
        }
        token_budget = self.token_gate(payload) if self.token_gate else None
        payload_to_send = payload
        compaction_actions = []

        if (
            token_budget
            and token_budget.get("mode") == "enforce"
            and token_budget.get("over_limit")
        ):
            payload_to_send, compaction_actions = compact_request(
                payload,
                self.token_gate,
            )
            token_budget = self.token_gate(payload_to_send)
            if compaction_actions:
                token_budget = {
                    **token_budget,
                    "compaction": compaction_actions,
                }
                # The entry describes the request that is sent; the size of the
                # original request is kept apart so neither is lost.
                size = {
                    "original_request_bytes": size["request_bytes"],
                    "original_messages": size["messages"],
                    "request_bytes": len(json.dumps(payload_to_send).encode()),
                    "messages": len(payload_to_send.get("messages", [])),
                }

            if token_budget.get("over_limit"):
                return (
                    {
                        "request_at": request_at,
                        "response_at": _utcnow(),
                        "latency_seconds": 0.0,
                        **size,
                        "token_budget": token_budget,
                        "outcome": "context_budget_exceeded",
                        "error_kind": "context_budget_exceeded",
                        "reason": "request exceeds configured pre-send token budget",
                    },
                    None,
                )

        started = time.monotonic()
        diagnostic, response = await asyncio.to_thread(
            self.transport,
            self.url,
            self._key,
            payload_to_send,
            self.timeout,
        )
        self.sent += 1
        entry = {
            "request_at": request_at,
            "response_at": _utcnow(),
            "latency_seconds": round(time.monotonic() - started, 3),
            **size,
            **({"token_budget": token_budget} if token_budget is not None else {}),
            **({"context_check": context_check} if context_check else {}),
            **diagnostic,
        }
        if diagnostic.get("outcome") != "success":
            self.errors += 1
            entry.update(context_error(diagnostic.get("error_body")))
        else:
            entry.update(_response_meta(response))
            prompt = entry.get("usage", {}).get("prompt_tokens")
            if (
                self.extra
                and prompt
                and prompt + _max_tokens(payload) > CLIMATEGPT_CONTEXT
            ):
                # Second check, after sending: the provider's own count says
                # ClimateGPT could not have taken this request; do not grade it.
                entry["outcome"] = "context_over_limit"
                entry["context_check_after_send"] = {
                    "prompt_tokens": prompt,
                    "max_tokens": _max_tokens(payload),
                    "limit": CLIMATEGPT_CONTEXT,
                }
                self.errors += 1
                return entry, None
        return entry, response


def _max_tokens(payload):
    return payload.get("max_tokens") or REQUEST_SETTINGS["max_tokens"]


def context_check_before_send(payload, token_gate=None):
    """Decide before sending whether ClimateGPT's context could take the request.

    With ``token_gate`` (the 01A-220 counter) the prompt is counted with the
    pinned tokenizer and chat template. Without it the count is an upper bound
    (UTF-8 bytes of messages and tools, plus allowances for the template and
    per-message wrapping), so a refused request may in fact have fitted, but an
    accepted one always fits.
    """
    max_tokens = _max_tokens(payload)
    if token_gate is not None:
        method = "tokenizer"
        prompt_tokens = token_gate(payload)["prompt_tokens_reconciled"]
    else:
        method = "byte_upper_bound"
        messages = payload.get("messages", [])
        prompt_tokens = (
            len(json.dumps(messages, ensure_ascii=False).encode())
            + len(json.dumps(payload.get("tools", []), ensure_ascii=False).encode())
            + TEMPLATE_ALLOWANCE_TOKENS
            + TOKENS_PER_MESSAGE_ALLOWANCE * len(messages)
        )
    total = prompt_tokens + max_tokens
    return {
        "method": method,
        "prompt_tokens": prompt_tokens,
        "max_tokens": max_tokens,
        "total": total,
        "limit": CLIMATEGPT_CONTEXT,
        "over_limit": total > CLIMATEGPT_CONTEXT,
    }


_CONTEXT_ERROR = re.compile(
    r"maximum context length is (\d+) tokens.*?requested (\d+) output tokens"
    r".*?prompt contains at least (\d+) input tokens",
    re.S,
)


def context_error(body):
    """01A-211: the numbers of a vLLM context-window error, if that is the error.

    vLLM stops counting at the limit, so the prompt size is a lower bound.
    """
    match = _CONTEXT_ERROR.search(body or "")
    if not match:
        return {}
    limit, output, prompt = (int(n) for n in match.groups())
    return {
        "error_kind": "context_window_exceeded",
        "context_limit_tokens": limit,
        "requested_output_tokens": output,
        "prompt_tokens_at_least": prompt,
    }


def _response_meta(response):
    """Allowlisted, non-content response fields useful for capacity planning."""
    meta = {}
    try:
        meta["finish_reason"] = response["choices"][0].get("finish_reason")
    except (KeyError, IndexError, TypeError, AttributeError):
        pass
    usage = response.get("usage") if isinstance(response, dict) else None
    if isinstance(usage, dict):
        meta["usage"] = {
            k: usage[k]
            for k in ("prompt_tokens", "completion_tokens", "total_tokens")
            if isinstance(usage.get(k), int)
        }
        if isinstance(usage.get("cost"), (int, float)):
            meta["cost_usd"] = usage["cost"]
    if isinstance(response, dict) and isinstance(response.get("provider"), str):
        meta["provider"] = response["provider"][:100]
    return meta


def _final_text(message):
    content = message.get("content")
    return content.strip() if isinstance(content, str) else None


def _messages(mode, case, question=None, prompts=None):
    return [
        {"role": "system", "content": (prompts or SYSTEM_PROMPTS)[mode]},
        {"role": "user", "content": question or case["question"]},
    ]


def _turns(case):
    """User turns in order; only the last one is graded."""
    return list(case.get("history", [])) + [case["question"]]


def _new_record(case, repeat):
    return {
        "id": case["id"],
        "category": case.get("category"),
        "repeat": repeat,
        "question": case["question"],
        "history": list(case.get("history", [])),
        "started_at": _utcnow(),
        "tool_calls": [],
        "requests": [],
    }


def _reasoning(message):
    """The model's own explanation of its decision (vLLM ``reasoning_content``)."""
    text = message.get("reasoning_content") or message.get("reasoning")
    return text.strip()[:MAX_REASONING_CHARS] if isinstance(text, str) else None


def _keep_decision(entry, message):
    """01A-210: store the reasoning and the tool names the model tried to call."""
    entry["reasoning"] = _reasoning(message)
    calls = message.get("tool_calls")
    names = []
    for call in calls if isinstance(calls, list) else []:
        function = call.get("function") if isinstance(call, dict) else None
        name = function.get("name") if isinstance(function, dict) else None
        if isinstance(name, str):
            names.append(name[:200])
    entry["selected_tool_names"] = names


def _context(messages):
    """01A-210: every message as sent, with tool-call IDs replaced by ordinals."""
    ids = {}
    saved = []
    for message in messages:
        message = json.loads(json.dumps(message))
        for call in message.get("tool_calls") or []:
            call["id"] = ids.setdefault(call["id"], "call_%d" % (len(ids) + 1))
        if "tool_call_id" in message:
            message["tool_call_id"] = ids.setdefault(
                message["tool_call_id"], "call_%d" % (len(ids) + 1)
            )
        saved.append(message)
    return saved


async def _run_baseline_case(
    endpoint,
    case,
    repeat,
    record_reasoning=False,
    limits=NO_LIMITS,
    request_settings=REQUEST_SETTINGS,
    prompts=None,
):
    record = _new_record(case, repeat)
    messages = _messages(MODE_BASELINE, case, _turns(case)[0], prompts)
    final = None
    for turn, question in enumerate(_turns(case)):
        if limits.max_user_turns is not None and turn >= limits.max_user_turns:
            _stop(record, STOP_MAX_TURNS, "max_user_turns", limits.max_user_turns)
            break
        if (
            limits.max_model_requests is not None
            and len(record["requests"]) >= limits.max_model_requests
        ):
            _stop(record, STOP_BUDGET, "max_model_requests", limits.max_model_requests)
            break
        if turn:
            messages.append({"role": "assistant", "content": final or ""})
            messages.append({"role": "user", "content": question})
        payload = {"model": endpoint.model, "messages": list(messages)}
        payload.update(request_settings)
        try:
            entry, response = await endpoint.complete(payload)
        except BudgetExhausted:
            record["error"] = "request_budget_exhausted"
            break
        record["requests"].append(entry)
        if entry.get("outcome") != "success":
            if entry.get("outcome") == "context_budget_exceeded":
                record["failure"] = "context_budget_exceeded"
                record["failure_reason"] = entry.get(
                    "reason", "request exceeds configured pre-send token budget"
                )
                final = None
                break

            record["error"] = entry.get("outcome")
            if limits.active and record["error"] == "timeout":
                _stop(record, STOP_TIMEOUT)
            break
        message = message_from(response)
        if record_reasoning:
            _keep_decision(entry, message)
        if message.get("tool_calls"):
            record["unexpected_tool_calls"] = True
        final = _final_text(message)
        if turn < len(_turns(case)) - 1:
            record.setdefault("earlier_turns", []).append(
                {"question": question, "final_response": final}
            )
    if record.get("error") or record.get("failure") or record.get("stop_reason"):
        final = None
    if record_reasoning:
        record["messages"] = _context(
            messages + ([{"role": "assistant", "content": final}] if final else [])
        )
    return record, final


async def _run_mcp_case(
    endpoint,
    client,
    tools,
    allowed,
    case,
    repeat,
    record_reasoning=False,
    limits=NO_LIMITS,
    request_settings=REQUEST_SETTINGS,
    memory=None,
    prompts=None,
):
    """The 01A-121 tool loop, unchanged apart from going through Endpoint.

    `messages` is the audit log: every message of the conversation, in full.
    With `memory` (01A-221) each request carries a bounded view of it instead.
    """
    record = _new_record(case, repeat)
    if memory is not None:
        record["conversation_memory"] = {**memory.as_config(), "ledgers": []}
    turns = _turns(case)
    messages = _messages(MODE_MCP, case, turns[0], prompts)
    final = None
    try:
        for turn, question in enumerate(turns):
            if turn and final is None:
                break
            if limits.max_user_turns is not None and turn >= limits.max_user_turns:
                _stop(record, STOP_MAX_TURNS, "max_user_turns", limits.max_user_turns)
                final = None
                break
            if turn:
                record.setdefault("earlier_turns", []).append(
                    {"question": turns[turn - 1], "final_response": final}
                )
                messages.append({"role": "assistant", "content": final})
                messages.append({"role": "user", "content": question})
                final = None
            final = await _mcp_turn(
                endpoint,
                client,
                tools,
                allowed,
                messages,
                record,
                record_reasoning,
                limits,
                request_settings,
                memory,
            )
    except BudgetExhausted:
        record["error"] = "request_budget_exhausted"
    if record_reasoning:
        record["messages"] = _context(
            messages + ([{"role": "assistant", "content": final}] if final else [])
        )
    return record, final


def _request_messages(messages, record, memory):
    """The messages of one model request, and its memory evidence (or None).

    Without `memory` the audit log itself is sent, as before 01A-221. With it,
    the request view is rebuilt from the audit log for every request; the
    ledger of each follow-up turn is kept once in the record.
    """
    if memory is None:
        return messages, None
    view = conversation_memory.build_view(messages, memory)
    ledgers = record["conversation_memory"]["ledgers"]
    if view.ledger is not None and not any(
        entry["turn"] == view.ledger["turn"] for entry in ledgers
    ):
        ledgers.append(
            {
                "turn": view.ledger["turn"],
                "text": view.ledger["text"],
                "facts": view.ledger["facts"],
                "user_turns": view.ledger["user_turns"],
                "facts_dropped": view.ledger["dropped"],
            }
        )
    return view.messages, view.info


async def _mcp_turn(
    endpoint,
    client,
    tools,
    allowed,
    messages,
    record,
    record_reasoning=False,
    limits=NO_LIMITS,
    request_settings=REQUEST_SETTINGS,
    memory=None,
):
    """One user turn of the 01A-121 tool loop; returns the final text or None.

    With 01A-217 limits on, a reached limit stops the run: the tool calls the
    model asked for but that will not run get a structured budget response in
    the conversation (kept in `skipped_tool_calls`), and `stop_reason` says why.
    """
    final = None
    for _ in range(MAX_ROUNDS):
        if (
            limits.max_model_requests is not None
            and len(record["requests"]) >= limits.max_model_requests
        ):
            _stop(record, STOP_BUDGET, "max_model_requests", limits.max_model_requests)
            return None
        sent, memory_info = _request_messages(messages, record, memory)
        payload = {
            "model": endpoint.model,
            "messages": sent,
            "tools": tools,
            "tool_choice": "auto",
        }
        payload.update(request_settings)
        entry, response = await endpoint.complete(payload)
        if memory_info is not None:
            entry["conversation_memory"] = memory_info
        record["requests"].append(entry)
        if entry.get("outcome") != "success":
            if entry.get("outcome") == "context_budget_exceeded":
                record["failure"] = "context_budget_exceeded"
                record["failure_reason"] = entry.get(
                    "reason",
                    "request exceeds configured pre-send token budget",
                )
                break

            record["error"] = entry.get("outcome")
            if limits.active and record["error"] == "timeout":
                _stop(record, STOP_TIMEOUT)
            break
        message = message_from(response)
        if record_reasoning:
            _keep_decision(entry, message)
        calls, failure = parse_calls(message, allowed)
        if failure:
            record["failure"] = failure
            break
        if not calls:
            final = _final_text(message)
            break
        messages.append(
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": c["id"],
                        "type": "function",
                        "function": {
                            "name": c["name"],
                            "arguments": json.dumps(c["arguments"]),
                        },
                    }
                    for c in calls
                ],
            }
        )
        stop = None
        for position, call in enumerate(calls):
            if stop is None:
                stop = _limit_for_call(limits, record, calls, position, call)
            if stop is not None:
                skipped = {
                    "name": call["name"],
                    "arguments": call["arguments"],
                    "stop_reason": stop[0],
                    "request_index": len(record["requests"]) - 1,
                }
                record.setdefault("skipped_tool_calls", []).append(skipped)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call["id"],
                        "content": json.dumps(_budget_response(*stop)),
                    }
                )
                continue
            started = time.monotonic()
            result = await client.call_tool(call["name"], call["arguments"])
            duration = round(time.monotonic() - started, 4)
            tool_result = _mcp_payload(result)
            stored = {
                "name": call["name"],
                "arguments": call["arguments"],
                "mcp_is_error": bool(result.is_error),
                "mcp_result": tool_result,
                # 01A-219: evidence only; never sent to the model.
                "duration_seconds": duration,
            }
            if record_reasoning:
                stored["request_index"] = len(record["requests"]) - 1
                stored["called_at"] = _utcnow()
            record["tool_calls"].append(stored)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": json.dumps(tool_result, separators=(",", ":")),
                }
            )
        if stop is not None:
            _stop(record, *stop)
            return None
    else:
        record["failure"] = "max_tool_rounds_exceeded"
        if limits.active:
            record["stop_reason"] = STOP_BUDGET
    return final


def _limit_for_call(limits, record, calls, position, call):
    """01A-217: the (reason, limit, value) that stops this call, or None."""
    cap = limits.max_tool_calls_per_response
    if cap is not None and position >= cap:
        return STOP_BUDGET, "max_tool_calls_per_response", cap
    repeat = limits.max_duplicate_calls
    if repeat is not None:
        key = _call_key(call["name"], call["arguments"])
        seen = sum(
            _call_key(c["name"], c["arguments"]) == key for c in record["tool_calls"]
        )
        if seen >= repeat:
            return STOP_DUPLICATE_LOOP, "max_duplicate_calls", repeat
    model_cap = limits.max_model_requests
    if model_cap is not None and len(record["requests"]) >= model_cap:
        # No request is left to read this result, so the call stays pending.
        return STOP_BUDGET, "max_model_requests", model_cap
    return None


def _finish(case, record, final, mode):
    record["finished_at"] = _utcnow()
    record["latency_seconds"] = round(
        sum(r.get("latency_seconds", 0) for r in record["requests"]), 3
    )
    record["http_statuses"] = [r.get("http_status") for r in record["requests"]]
    if final is not None:
        record["final_response"] = final[:MAX_ANSWER_CHARS]
        record["final_response_chars"] = len(final)
        record["final_response_truncated"] = len(final) > MAX_ANSWER_CHARS
    else:
        record["final_response"] = None
    graded = grade(case, {**record, "final_response": final}, mode)
    record.update(graded)
    record["mcp_errors_seen"] = tool_errors(record)
    record["numbers_in_answer"] = numbers_in(final)[:30]
    return record


async def run_campaign(
    key,
    timeout,
    cases,
    mode=MODE_MCP,
    repeats=1,
    pause=DEFAULT_PAUSE,
    max_requests=DEFAULT_MAX_REQUESTS,
    transport=request_json,
    sleep=asyncio.sleep,
    mcp_session=open_mcp_session,
    continue_on_client_error=False,
    record_reasoning=False,
    retry_cooldown=RETRY_COOLDOWN_SECONDS,
    limits=NO_LIMITS,
    token_gate=None,
    request_settings=REQUEST_SETTINGS,
    memory=None,
    target="climategpt",
    system_prompts=None,
):
    """Run every case `repeats` times, strictly one request at a time.

    `system_prompts` (mode -> text) is fixed for the whole run; None sends the
    frozen SYSTEM_PROMPTS.

    Repeats are the outer loop (all questions, then all again). The campaign
    stops at the first endpoint error or when the request budget is spent.
    Only a timeout is retried, once, after a `retry_cooldown` wait (01A-211); a
    second timeout stops it. Baseline mode never calls `mcp_session`. With
    `continue_on_client_error`, an HTTP 400 or 413 (a request the endpoint
    rejects, such as a conversation too long for the model) is recorded as an
    error for that question and the campaign goes on; throttling, server
    errors, timeouts and connection errors still stop it. For comparison targets a
    request over ClimateGPT's context is refused before sending (and a response
    whose reported prompt shows it was over is not graded); both are recorded as
    ``context_over_limit`` and the campaign goes on.
    errors, timeouts and connection errors still stop it. `limits` (01A-217)
    are off by default; a case that reaches one is recorded as failed with its
    `stop_reason` and the campaign goes on. `memory` (01A-221, a
    `conversation_memory.MemoryConfig`) is off by default and applies to the MCP
    mode only: the baseline mode has no tool results to keep out.
    """
    endpoint = Endpoint(
        key,
        timeout,
        pause,
        max_requests,
        transport,
        sleep,
        retry_cooldown,
        limits.max_network_retries,
        token_gate,
        target=target,
    )
    outcome = {"mcp_tools": [], "records": [], "aborted": None}

    async def campaign(run_case):
        for repeat in range(1, repeats + 1):
            for case in cases:
                if not endpoint.can_send():
                    outcome["aborted"] = {
                        "reason": "request_budget_exhausted",
                        "before": "%s repeat %d" % (case["id"], repeat),
                    }
                    return
                record, final = await run_case(case, repeat)
                outcome["records"].append(_finish(case, record, final, mode))
                for index, entry in enumerate(record["requests"]):
                    if "timeout_retry" in entry:
                        outcome.setdefault("timeouts", []).append(
                            {
                                "question": case["id"],
                                "repeat": repeat,
                                "request_index": index,
                                "timed_out_at": entry["timeout_retry"]["request_at"],
                                "request_bytes": entry["timeout_retry"][
                                    "request_bytes"
                                ],
                                "retry_outcome": entry.get("outcome"),
                            }
                        )
                if record.get("error") == "context_over_limit":
                    outcome.setdefault("context_over_limit", []).append(
                        "%s repeat %d" % (case["id"], repeat)
                    )
                    continue
                if record.get("error"):
                    statuses = [s for s in record["http_statuses"] if s]
                    last = statuses[-1] if statuses else None
                    if continue_on_client_error and last in CLIENT_ERROR_STATUSES:
                        outcome.setdefault("client_errors", []).append(
                            "%s repeat %d" % (case["id"], repeat)
                        )
                        continue
                    outcome["aborted"] = {
                        "reason": record["error"],
                        "http_status": statuses[-1] if statuses else None,
                        "at": "%s repeat %d" % (case["id"], repeat),
                    }
                    return

    if mode == MODE_BASELINE:
        await campaign(
            lambda case, repeat: _run_baseline_case(
                endpoint,
                case,
                repeat,
                record_reasoning,
                limits,
                request_settings,
                prompts=system_prompts,
            )
        )
    else:
        async with mcp_session() as client:
            mcp_tools = [
                {
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.input_schema,
                }
                for t in (await client.list_tools()).tools
            ]
            outcome["mcp_tools"] = mcp_tools
            tools = openai_tools(mcp_tools)
            allowed = {t["name"] for t in mcp_tools}
            await campaign(
                lambda case, repeat: _run_mcp_case(
                    endpoint,
                    client,
                    tools,
                    allowed,
                    case,
                    repeat,
                    record_reasoning,
                    limits,
                    request_settings,
                    memory=memory,
                    prompts=system_prompts,
                )
            )
    outcome["requests_sent"] = endpoint.sent
    outcome["request_errors"] = endpoint.errors
    if limits.active:
        outcome["network_retries"] = endpoint.retries
        outcome["model_requests"] = endpoint.sent - endpoint.retries
        outcome["stopped_by_limit"] = [
            {
                "question": r["id"],
                "repeat": r["repeat"],
                "stop_reason": r["stop_reason"],
            }
            for r in outcome["records"]
            if r.get("stop_reason")
        ]
    return outcome


async def run_questions(key, timeout, cases, transport=request_json):
    """01A-121 entry point kept for callers that predate `run_campaign`.

    Runs each case once in MCP mode with no pause and returns
    `(mcp_tools, records)`.
    """

    async def no_sleep(_seconds):
        return None

    outcome = await run_campaign(
        key, timeout, cases, transport=transport, pause=0, sleep=no_sleep
    )
    return outcome["mcp_tools"], outcome["records"]


# --------------------------------------------------------------------------- #
# Evidence
# --------------------------------------------------------------------------- #


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _git(*args):
    try:
        return subprocess.run(
            ["git", *args],
            capture_output=True,
            text=True,
            cwd=ROOT,
            check=True,
            timeout=5,
        ).stdout.strip()
    except Exception:  # noqa: BLE001 - not a git checkout
        return None


def _git_head():
    return _git("rev-parse", "HEAD")


def host_info():
    """Host description without the hostname or user name."""
    mac = platform.mac_ver()[0]
    return {
        "os": "macOS " + mac if mac else platform.system(),
        "os_release": platform.release(),
        "machine": platform.machine(),
        "python": platform.python_version(),
    }


def _latency(values):
    if not values:
        return None
    return {
        "count": len(values),
        "mean": round(statistics.fmean(values), 3),
        "median": round(statistics.median(values), 3),
        "min": round(min(values), 3),
        "max": round(max(values), 3),
    }


def summarise(records, mode):
    """Per-question and total counts. Error runs are not model failures."""
    per_question = {}
    for record in records:
        row = per_question.setdefault(
            record["id"],
            {
                "id": record["id"],
                "category": record.get("category"),
                "runs": 0,
                "answer_pass": 0,
                "tool_pass": 0 if mode == MODE_MCP else None,
                "overall_pass": 0,
                "errors": 0,
                "answer_verdicts": [],
                "review_flags": [],
            },
        )
        row["runs"] += 1
        row["answer_verdicts"].append(record["answer"]["verdict"])
        row["answer_pass"] += record["answer"]["verdict"] == "pass"
        if mode == MODE_MCP:
            row["tool_pass"] += record["tool"]["verdict"] == "pass"
        row["overall_pass"] += record["verdict"] == "pass"
        row["errors"] += record["verdict"] == "error"
        for flag in record["review_flags"]:
            if flag not in row["review_flags"]:
                row["review_flags"].append(flag)
    for row in per_question.values():
        row["answer_consistent"] = len(set(row["answer_verdicts"])) <= 1
    rows = list(per_question.values())
    categories = {}
    for row in rows:
        cat = categories.setdefault(row["category"], {"runs": 0, "answer_pass": 0})
        cat["runs"] += row["runs"]
        cat["answer_pass"] += row["answer_pass"]
    requests = [r for record in records for r in record["requests"]]
    return {
        "runs": len(records),
        "answer_pass": sum(r["answer_pass"] for r in rows),
        "tool_pass": (sum(r["tool_pass"] for r in rows) if mode == MODE_MCP else None),
        "overall_pass": sum(r["overall_pass"] for r in rows),
        "errors": sum(r["errors"] for r in rows),
        "runs_flagged_for_review": sum(bool(r["review_flags"]) for r in records),
        "requests": len(requests),
        "request_latency_seconds": _latency(
            [r["latency_seconds"] for r in requests if "latency_seconds" in r]
        ),
        "run_latency_seconds": _latency([r["latency_seconds"] for r in records]),
        "by_category": categories,
        "by_question": rows,
    }


def _target(args):
    return getattr(args, "compare", None) or "climategpt"


def memory_from_args(args):
    """01A-221: the request-view settings, or None when the memory is off."""
    if getattr(args, "conversation_memory", conversation_memory.MODE_OFF) != (
        conversation_memory.MODE_LEDGER
    ):
        return None
    return conversation_memory.MemoryConfig(
        dialogue_turns=getattr(
            args, "memory_dialogue_turns", conversation_memory.DEFAULT_DIALOGUE_TURNS
        ),
        max_facts=getattr(
            args, "memory_max_facts", conversation_memory.DEFAULT_MAX_FACTS
        ),
    )


def memory_config(mode, args):
    """What the evidence says about the conversation memory of this run."""
    memory = memory_from_args(args)
    if memory is None:
        return {"mode": conversation_memory.MODE_OFF}
    if mode != MODE_MCP:
        return {
            "mode": conversation_memory.MODE_OFF,
            "requested": conversation_memory.MODE_LEDGER,
            "note": "not applied in baseline mode: there are no tool results",
        }
    return memory.as_config()


def build_config(mode, args, started_at, finished_at, mcp_tools=()):
    prompts = prompts_for(args)
    config = {
        "task": "01A-152",
        "mode": mode,
        "model": TARGETS[_target(args)]["model"],
        "endpoint_host": TARGETS[_target(args)]["base_url"].split("/")[2],
        "target": _target(args),
        "provider_pinned": TARGETS[_target(args)]["provider"],
        "context_limit_tokens": (
            CLIMATEGPT_CONTEXT if _target(args) != "climategpt" else None
        ),
        "context_check_before_send": (
            None
            if _target(args) == "climategpt"
            else (
                "tokenizer"
                if getattr(args, "tokenizer", None)
                and getattr(args, "chat_template", None)
                else "byte_upper_bound"
            )
        ),
        "endpoint_path": "/"
        + TARGETS[_target(args)]["base_url"].split("/", 3)[3]
        + "/chat/completions",
        "request_settings": {
            **REQUEST_SETTINGS,
            "max_tokens": getattr(
                args, "token_output_allowance", REQUEST_SETTINGS["max_tokens"]
            ),
        },
        "parameters_sent": (
            ["model", "messages", "tools", "tool_choice", "max_tokens"]
            if mode == MODE_MCP
            else ["model", "messages", "max_tokens"]
        ),
        "parameters_not_sent": NOT_SENT
        + ([] if mode == MODE_MCP else ["tools", "tool_choice"]),
        "tool_choice": "auto" if mode == MODE_MCP else None,
        "max_model_requests_per_question": MAX_ROUNDS if mode == MODE_MCP else 1,
        # The prompt exactly as sent in every request of this run, and its
        # hash. With the default settings this is the frozen prompt.
        "system_prompt": prompts[mode],
        "system_prompt_sha256": sha256(prompts[mode]),
        "system_prompt_sha256_by_mode": {m: sha256(p) for m, p in prompts.items()},
        "system_prompt_choice": SYSTEM_PROMPT_CHOICE,
        "commit": _git_head(),
        "tracked_files_clean": _git("status", "--porcelain", "--untracked-files=no")
        == "",
        "host": host_info(),
        "started_at": started_at,
        "finished_at": finished_at,
        "repeats": args.repeats,
        "pause_seconds": args.pause,
        "pause_option": "--no-pause" if getattr(args, "no_pause", False) else None,
        "max_requests": args.max_requests,
        "timeout_seconds": args.timeout,
        "retry_cooldown_seconds": getattr(
            args, "retry_cooldown", RETRY_COOLDOWN_SECONDS
        ),
        "token_gate_01A_220": {
            # Without the pinned tokenizer files no request is counted, and the
            # evidence says so instead of claiming a mode.
            "mode": (
                getattr(args, "token_gate_mode", "log-only")
                if getattr(args, "tokenizer", None)
                else "disabled"
            ),
            "limit": getattr(args, "token_limit", DEFAULT_TOKEN_LIMIT),
            "safety_margin": getattr(args, "token_margin", DEFAULT_TOKEN_MARGIN),
            "output_allowance": getattr(
                args, "token_output_allowance", DEFAULT_TOKEN_OUTPUT_ALLOWANCE
            ),
            "comparison_offset": getattr(
                args, "token_comparison_offset", DEFAULT_COMPARISON_OFFSET
            ),
            "tokenizer": (
                str(args.tokenizer) if getattr(args, "tokenizer", None) else None
            ),
            "tokenizer_sha256": (
                sha256_file(args.tokenizer)
                if getattr(args, "tokenizer", None)
                else None
            ),
            "chat_template": (
                str(args.chat_template)
                if getattr(args, "chat_template", None)
                else None
            ),
            "chat_template_sha256": (
                sha256_file(args.chat_template)
                if getattr(args, "chat_template", None)
                else None
            ),
        },
        "conversation_memory_01A_221": memory_config(mode, args),
        "concurrency": "serial; one request at a time; local advisory lock",
        "retries": "none; the campaign stops at the first endpoint error",
        "continue_on_client_error": getattr(args, "continue_on_client_error", False),
        "question_set": getattr(args, "question_set", "smoke"),
        "question_bank": _bank_path(args),
        "questions": [q["id"] for q in cases_for(args)],
        "reasoning_recorded": bool(getattr(args, "steps_out", None)),
        "grader": {
            "version": GRADER_VERSION,
            "value_tolerance_kwh_per_kwp_day": VALUE_TOLERANCE,
            "annual_equivalent_accepted": "value x %d, tolerance x %d"
            % (DAYS_PER_YEAR, DAYS_PER_YEAR),
            "places_min": PLACES_MIN,
            "heuristic_checks": list(HEURISTIC_CHECKS),
            "tool_checks": "MCP mode only; reported as the tool verdict",
        },
    }
    campaign = campaign_config(args)
    if campaign is not None:
        # Only with --campaign, so other evidence keeps its keys.
        config["campaign"] = campaign["campaign"]
        config["campaign_settings"] = campaign
    if variant_settings_recorded(args):
        # Written only for a run that uses or records the opt-in variants, so
        # the evidence of a default run has the same keys as before them.
        dated = getattr(args, "system_prompt_date", PROMPT_DATE_OFF) == PROMPT_DATE_RUN
        config["prompt_schema_variant"] = getattr(
            args, "prompt_schema_variant", PROMPT_SCHEMA_VARIANT_OFF
        )
        config["system_prompt_version"] = getattr(
            args, "system_prompt_version", PROMPT_VERSION_FROZEN
        )
        config["system_prompt_date"] = getattr(
            args, "system_prompt_date", PROMPT_DATE_OFF
        )
        # UTC date read from the run clock when the run started.
        config["run_date_utc"] = getattr(args, "run_date_utc", None)
        config["run_date_in_system_prompt"] = (
            getattr(args, "run_date_utc", None) if dated else None
        )
    limits = limits_from_args(args)
    if limits.active:
        config["limits_01A_217"] = limits.as_config()
    if mode == MODE_MCP:
        config["tool_names_sent"] = [
            {"name": t["name"], "length": len(t["name"])} for t in mcp_tools
        ]
        if getattr(args, "steps_out", None):
            # 01A-210: the tool descriptions and schemas exactly as sent.
            config["tools_sent"] = openai_tools(mcp_tools)
        config["mcp_server"] = "python -m src.mcp.server (stdio)"
        # 01A-219: the store index and result-cache settings the server saw.
        config["mcp_server_settings"] = {
            "NASA_POWER_INDEX": os.environ.get("NASA_POWER_INDEX", "on (default)"),
            "NASA_POWER_RESULT_CACHE": os.environ.get(
                "NASA_POWER_RESULT_CACHE", "0 (default, off)"
            ),
        }
        if "NASA_POWER_SQLITE" in os.environ:
            # Recorded only when set, so evidence written with the default
            # (unset, off) is the same as before this setting existed.
            config["mcp_server_settings"]["NASA_POWER_SQLITE"] = os.environ[
                "NASA_POWER_SQLITE"
            ]
        if variant_settings_recorded(args):
            for name, default in VARIANT_SERVER_DEFAULTS.items():
                config["mcp_server_settings"][name] = os.environ.get(
                    name, "%s (default)" % default
                )
            # Hash of the tool descriptions and schemas exactly as sent.
            config["tools_sent_sha256"] = sha256(
                json.dumps(openai_tools(mcp_tools), sort_keys=True)
            )
            # The published NASA POWER version the server reads, so that a
            # comparison can tell runs on different stores apart.
            try:
                from src.mcp.nasa_power_data import load_pointer

                config["nasa_power_dataset_version"] = load_pointer()["dataset_version"]
            except Exception:  # noqa: BLE001 - recorded as unknown
                config["nasa_power_dataset_version"] = None
        try:
            from importlib.metadata import version

            config["mcp_sdk_version"] = version("mcp")
        except Exception:  # noqa: BLE001 - informational only
            config["mcp_sdk_version"] = None
        try:
            from src.mcp.gsa_pilot_data import data_source

            source = data_source()
            path = Path(source["path"])
            if path.is_relative_to(ROOT):
                source["path"] = str(path.relative_to(ROOT))
            config["mcp_data_source"] = source
        except Exception:  # noqa: BLE001 - informational only
            config["mcp_data_source"] = None
    return config


SCOPES = {"pilot": "controlled evaluation pilot (01A-153); not the Sprint 4 benchmark"}


def build_evidence(mode, args, outcome, started_at, finished_at):
    records = outcome["records"]
    return {
        "scope": SCOPES.get(
            getattr(args, "question_set", "smoke"),
            "integration smoke-test comparison (01A-152); not the Sprint 4 "
            "benchmark",
        ),
        "config": build_config(
            mode, args, started_at, finished_at, outcome.get("mcp_tools", ())
        ),
        "execution": {
            "requests_sent": outcome["requests_sent"],
            "request_errors": outcome["request_errors"],
            "aborted": outcome["aborted"],
            "client_errors_continued": outcome.get("client_errors", []),
            "timeouts_retried": outcome.get("timeouts", []),
            "runs_planned": len(cases_for(args)) * args.repeats,
            "runs_recorded": len(records),
            **{
                k: outcome[k]
                for k in ("model_requests", "network_retries", "stopped_by_limit")
                if k in outcome
            },
        },
        "summary": summarise(records, mode),
        "results": records,
    }


def regrade(evidence, mode=None):
    """Re-grade stored results with the current grader; sends no requests."""
    if mode is None:
        mode = evidence.get("config", {}).get("mode", MODE_MCP)
    cases = dict(ALL_CASES)
    bank = evidence.get("config", {}).get("question_bank")
    if bank:
        cases.update({q["id"]: q for q in load_bank(ROOT / bank)})
    records = []
    for stored in evidence["results"]:
        record = {
            "id": stored["id"],
            "category": cases[stored["id"]].get("category"),
            "repeat": stored.get("repeat", 1),
            "tool_calls": [
                {**call, "name": LEGACY_TOOL_NAMES.get(call["name"], call["name"])}
                for call in stored.get("tool_calls", [])
            ],
            "requests": [],
            "latency_seconds": 0,
            "final_response": stored.get("final_response"),
            "stored_verdict": stored.get("verdict"),
        }
        failure = stored.get("failure")
        if stored.get("error") or failure in TRANSPORT_OUTCOMES:
            record["error"] = stored.get("error") or failure
        elif failure:
            record["failure"] = failure
        record.update(grade(cases[stored["id"]], record, mode))
        records.append(record)
    summary = summarise(records, mode)
    for key in ("requests", "request_latency_seconds", "run_latency_seconds"):
        summary.pop(key)
    keep = ("id", "repeat", "stored_verdict", "answer", "tool", "verdict")
    return {
        "grader_version": GRADER_VERSION,
        "mode": mode,
        "summary": summary,
        "results": [
            {**{k: r[k] for k in keep}, "review_flags": r["review_flags"]}
            for r in records
        ],
    }


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def select_cases(only, question_set="smoke"):
    if only:
        return [q for q in QUESTION_SETS["all"] if q["id"] in only]
    return list(QUESTION_SETS[question_set])


def load_bank(path):
    """Cases from the 01A-151 question bank (scripts/evaluation/bank_cases.py)."""
    from scripts.evaluation.bank_cases import load_bank as load

    return load(path)


def _bank_path(args):
    bank = getattr(args, "bank", None)
    if not bank:
        return None
    path = Path(bank).resolve()
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(bank)


def cases_for(args):
    """The cases a run uses: the question bank if given, else a built-in set."""
    if getattr(args, "bank", None):
        cases = load_bank(args.bank)
        only = set(args.only or ())
        return [q for q in cases if q["id"] in only] if only else cases
    return select_cases(args.only, getattr(args, "question_set", "smoke"))


LIMIT_ARGS = {
    "max_user_turns": "max_user_turns",
    "max_model_requests": "max_model_requests_per_case",
    "max_tool_calls_per_response": "max_tool_calls_per_response",
    "max_duplicate_calls": "max_duplicate_calls",
    "max_network_retries": "max_network_retries",
}


def limits_from_args(args):
    return Limits(
        **{field: getattr(args, name, None) for field, name in LIMIT_ARGS.items()}
    )


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", choices=MODES, default=MODE_MCP)
    parser.add_argument("--repeats", type=int, default=1)
    pause = parser.add_mutually_exclusive_group()
    pause.add_argument(
        "--pause",
        type=float,
        default=DEFAULT_PAUSE,
        help="seconds to wait before each model request after the first "
        f"(default %(default)s; 0 to {MAX_PAUSE:g})",
    )
    pause.add_argument(
        "--no-pause",
        action="store_true",
        help="01A-219: no routine wait between model requests (same as --pause "
        "0). Requests stay strictly one at a time under the run lock, and the "
        "timeout retry still waits --retry-cooldown",
    )
    parser.add_argument(
        "--max-requests",
        type=int,
        default=DEFAULT_MAX_REQUESTS,
        help="stop cleanly before sending more than this many model requests",
    )
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument(
        "--retry-cooldown",
        type=float,
        default=RETRY_COOLDOWN_SECONDS,
        help="seconds to wait before resending a timed-out model request (a "
        "risk-control margin, not a confirmed server timeout)",
    )
    parser.add_argument(
        "--set",
        dest="question_set",
        choices=sorted(QUESTION_SETS),
        default="smoke",
        help="question set: the 11 01A-121 questions (smoke), the 01A-151 "
        "multi-tool questions, or both",
    )
    parser.add_argument("--only", nargs="*", help="question IDs to run")
    parser.add_argument(
        "--compare",
        choices=COMPARE_TARGETS,
        help="01A-209: send the same requests to a comparison model on OpenRouter "
        "(provider pinned, context capped at ClimateGPT's 65,536 tokens)",
    )
    parser.add_argument(
        "--continue-on-client-error",
        action="store_true",
        help="record HTTP 400/413 for that question and go on; other endpoint "
        "errors still stop the campaign",
    )
    parser.add_argument(
        "--bank",
        type=Path,
        help="run the questions of a question-bank CSV (01A-166 columns) "
        "instead of a built-in set",
    )
    parser.add_argument(
        "--steps-out",
        type=Path,
        help="01A-210: also record the model's reasoning and write the per-step "
        "record (steps 1, 3, 5, 7, 10) to this path",
    )
    limit_help = " (01A-217, Campaign 2 only; off by default)"
    parser.add_argument(
        "--max-user-turns",
        type=int,
        help="stop a case with stop_reason max_turns before this many user turns "
        "are exceeded" + limit_help,
    )
    parser.add_argument(
        "--max-model-requests-per-case",
        type=int,
        help="stop a case with stop_reason budget after this many model requests "
        "in total; the per-turn cap of %d stays" % MAX_ROUNDS + limit_help,
    )
    parser.add_argument(
        "--max-tool-calls-per-response",
        type=int,
        help="run at most this many tool calls from one model response "
        "(proposed %d); the rest get a budget response"
        % PROPOSED_MAX_TOOL_CALLS_PER_RESPONSE
        + limit_help,
    )
    parser.add_argument(
        "--max-duplicate-calls",
        type=int,
        help="stop a case with stop_reason duplicate_loop when the same tool "
        "call (same name and arguments) has already run this many times" + limit_help,
    )
    parser.add_argument(
        "--max-network-retries",
        type=int,
        help="campaign-wide ceiling on timeout retries, counted apart from model "
        "requests" + limit_help,
    )
    parser.add_argument(
        "--token-gate-mode",
        choices=TOKEN_GATE_MODES,
        default="log-only",
        help="01A-220 pre-send token gate mode; log-only is the default for "
        "frozen Campaign 1, enforce is opt-in for later pilots/Campaign 2",
    )
    parser.add_argument(
        "--token-limit",
        type=int,
        default=DEFAULT_TOKEN_LIMIT,
        help="01A-220 total budget limit after prompt reconciliation, output "
        "allowance and safety margin (default %(default)s; 5000 and 8000 are "
        "supported policy options, not hard-coded acceptance thresholds)",
    )
    parser.add_argument(
        "--token-margin",
        type=int,
        default=DEFAULT_TOKEN_MARGIN,
        help="01A-220 safety margin added to every request (default %(default)s)",
    )
    parser.add_argument(
        "--token-output-allowance",
        type=int,
        default=DEFAULT_TOKEN_OUTPUT_ALLOWANCE,
        help="01A-220 output allowance included in the budget " "(default %(default)s)",
    )
    parser.add_argument(
        "--token-comparison-offset",
        type=int,
        default=DEFAULT_COMPARISON_OFFSET,
        help="01A-220 configurable local-to-server reconciliation offset "
        "(default %(default)s; stored separately from the raw local count)",
    )
    parser.add_argument(
        "--tokenizer",
        type=Path,
        help="pinned Qwen3.6-35B-A3B tokenizer.json used for exact pre-send counting",
    )
    parser.add_argument(
        "--chat-template",
        type=Path,
        help="pinned Qwen3.6-35B-A3B tokenizer_config.json containing the chat template",
    )
    parser.add_argument(
        "--allow-unpinned-token-files",
        action="store_true",
        help="01A-220: accept a tokenizer or chat template whose SHA-256 is not the "
        "pinned one (a different model needs its own verified files)",
    )
    parser.add_argument(
        "--conversation-memory",
        choices=conversation_memory.MODES,
        default=conversation_memory.MODE_OFF,
        help="01A-221: 'ledger' sends each MCP request a bounded view (system "
        "prompt with a fact ledger, a short dialogue window, the current turn) "
        "and never resends earlier turns' tool results; the full conversation "
        "stays in the evidence. Off by default (frozen Campaign 1)",
    )
    parser.add_argument(
        "--memory-dialogue-turns",
        type=int,
        default=conversation_memory.DEFAULT_DIALOGUE_TURNS,
        help="01A-221: completed turns sent word for word before the current "
        "question, as the user question and the final answer (default "
        "%(default)s)",
    )
    parser.add_argument(
        "--memory-max-facts",
        type=int,
        default=conversation_memory.DEFAULT_MAX_FACTS,
        help="01A-221: most facts the ledger keeps; the oldest are dropped first "
        "and the ledger says so (default %(default)s)",
    )
    parser.add_argument(
        "--campaign",
        type=int,
        choices=sorted(CAMPAIGN_PRESETS),
        help="one flag for a campaign's settings: 2 turns on "
        "--prompt-schema-variant short-schemas-date and --conversation-memory "
        "ledger (01A-221 defaults), MCP mode, and refuses to run with "
        "TEAM_AURORA_PLACE_CODES set; recorded in the evidence settings "
        "(default: none, nothing changes)",
    )
    parser.add_argument(
        "--prompt-schema-variant",
        choices=[PROMPT_SCHEMA_VARIANT_OFF] + sorted(PROMPT_SCHEMA_VARIANTS),
        default=PROMPT_SCHEMA_VARIANT_OFF,
        help="one switch for the follow-up run: short-schemas-date starts the "
        "server with the short tool descriptions and adds today's date to the "
        "system prompt; all-five also uses the both-families wording, "
        "qualifications in the descriptions and compact results; recorded in "
        "the evidence settings (default %(default)s: nothing changes)",
    )
    parser.add_argument(
        "--system-prompt-version",
        choices=sorted(PROMPT_VERSIONS),
        default=PROMPT_VERSION_FROZEN,
        help="system prompt wording (default %(default)s, the Campaign 1 text); "
        "v2-both-families names the Global Solar Atlas and NASA POWER tools",
    )
    parser.add_argument(
        "--system-prompt-date",
        choices=PROMPT_DATE_CHOICES,
        default=PROMPT_DATE_OFF,
        help="'run' adds today's date (UTC, from the run clock, the same in "
        "every request of the run) to the system prompt (default %(default)s)",
    )
    parser.add_argument(
        "--record-variant-settings",
        action="store_true",
        help="also record the variant settings, the run date (UTC) and the hash "
        "of the tools sent in the evidence of a run that uses none of them "
        "(the frozen control of a variant comparison); changes no request",
    )
    parser.add_argument(
        "--expect-run-date",
        type=datetime.date.fromisoformat,
        help="stop before any request unless the run date (UTC) is this date; "
        "for a bank whose expected answers were calculated for one date",
    )
    parser.add_argument(
        "--regrade",
        type=Path,
        help="re-grade an existing evidence file offline (no requests are sent)",
    )
    args = parser.parse_args(argv)
    if args.no_pause:
        args.pause = 0.0
    if not math.isfinite(args.timeout) or args.timeout <= 0 or args.timeout > 120:
        parser.error("timeout must be between 0 and 120 seconds")
    if not 1 <= args.repeats <= MAX_REPEATS:
        parser.error("repeats must be between 1 and %d" % MAX_REPEATS)
    if not math.isfinite(args.pause) or not 0 <= args.pause <= MAX_PAUSE:
        parser.error("pause must be between 0 and %g seconds" % MAX_PAUSE)
    if not math.isfinite(args.retry_cooldown) or args.retry_cooldown < 0:
        parser.error("retry cooldown must be a finite number of seconds >= 0")
    if not 1 <= args.max_requests <= MAX_REQUESTS_CEILING:
        parser.error("max-requests must be between 1 and %d" % MAX_REQUESTS_CEILING)
    for name in LIMIT_ARGS.values():
        value = getattr(args, name)
        if value is not None and not 1 <= value <= MAX_REQUESTS_CEILING:
            parser.error(
                "--%s must be between 1 and %d"
                % (name.replace("_", "-"), MAX_REQUESTS_CEILING)
            )
    for name in (
        "token_limit",
        "token_margin",
        "token_output_allowance",
        "token_comparison_offset",
    ):
        value = getattr(args, name)
        if value < 0:
            parser.error("--%s must be >= 0" % name.replace("_", "-"))
    if args.token_limit == 0:
        parser.error("--token-limit must be greater than 0")
    if not 0 <= args.memory_dialogue_turns <= MAX_REQUESTS_CEILING:
        parser.error("--memory-dialogue-turns must be 0 or more")
    if not 1 <= args.memory_max_facts <= MAX_REQUESTS_CEILING:
        parser.error("--memory-max-facts must be 1 or more")
    if bool(args.tokenizer) != bool(args.chat_template):
        parser.error("--tokenizer and --chat-template must be supplied together")
    if args.tokenizer and not args.tokenizer.is_file():
        parser.error("tokenizer file not found: %s" % args.tokenizer)
    if args.chat_template and not args.chat_template.is_file():
        parser.error("chat-template file not found: %s" % args.chat_template)
    if args.bank and not args.bank.is_file():
        parser.error("question bank not found: %s" % args.bank)
    known = {q["id"] for q in load_bank(args.bank)} if args.bank else set(ALL_CASES)
    unknown = set(args.only or ()) - known
    if unknown:
        parser.error("unknown question IDs: " + ", ".join(sorted(unknown)))
    return parser, args


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as output:
        json.dump(data, output, indent=2)
        output.write("\n")


class RunInProgress(Exception):
    """Another run on this machine holds the ClimateGPT run lock."""


LOCK_NAME = "climategpt-validation.lock"


def default_lock_dir():
    return Path.home() / ".cache" / "team-aurora"


@contextlib.contextmanager
def run_lock(lock_dir=None):
    """Hold the single local run lock for one whole run, or raise RunInProgress.

    An exclusive, non-blocking flock: a second run on this machine (another
    process, or a second acquisition in this one) is refused instead of
    waiting, so two runs never overlap whatever the pause is.
    """
    lock_dir = Path(lock_dir) if lock_dir is not None else default_lock_dir()
    lock_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (lock_dir / LOCK_NAME).open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RunInProgress from None
        yield


def main(argv=None, clock=run_clock):
    # --prompt-schema-variant puts the server settings in the environment for
    # the server this run starts; they are taken out again afterwards.
    before = {name: os.environ.get(name) for name in VARIANT_SERVER_DEFAULTS}
    try:
        return _main(argv, clock)
    finally:
        for name, value in before.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _main(argv, clock):
    parser, args = parse_args(argv)
    if args.regrade:
        result = regrade(json.loads(args.regrade.read_text(encoding="utf-8")))
        result["source"] = str(args.regrade)
        _write(args.out, result)
        s = result["summary"]
        print(
            "Regraded; answer_pass=%s tool_pass=%s overall_pass=%s runs=%s"
            % (s["answer_pass"], s["tool_pass"], s["overall_pass"], s["runs"])
        )
        return 0
    target = _target(args)
    key_env = TARGETS[target]["key_env"]
    key = os.environ.get(key_env)
    if not key:
        parser.error("%s is required; no secret was read" % key_env)
    if os.environ.get("CLIMATEGPT_BASE_URL", ENDPOINT).rstrip("/") != ENDPOINT:
        parser.error("Only the authorized ClimateGPT endpoint is permitted")
    if os.environ.get("CLIMATEGPT_MODEL", MODEL) != MODEL:
        parser.error("Unexpected model; review configuration before testing")
    if args.out.exists():
        parser.error("Output file already exists; choose a new path")
    if args.steps_out and args.steps_out.exists():
        parser.error("Steps output file already exists; choose a new path")
    problem = apply_campaign(args) or apply_prompt_schema_variant(args)
    if problem:
        parser.error(problem + "; no request was sent")
    cases = cases_for(args)

    # 01A-220: pre-send accounting is enabled when the pinned tokenizer
    # inputs are supplied. Frozen/default log-only runs remain compatible with
    # the pre-01A-220 command line and therefore use no token-gate hook.
    # Enforce mode must never run without exact tokenizer/template inputs.
    if args.token_gate_mode == "enforce" and (
        not args.tokenizer or not args.chat_template
    ):
        parser.error(
            "--tokenizer and --chat-template are required with "
            "--token-gate-mode enforce"
        )

    if not args.allow_unpinned_token_files:
        for path, pinned in (
            (args.tokenizer, PINNED_TOKENIZER_SHA256),
            (args.chat_template, PINNED_CHAT_TEMPLATE_SHA256),
        ):
            problem = path and verify_sha256(path, pinned)
            if problem:
                parser.error(
                    problem + " (use --allow-unpinned-token-files to override)"
                )

    token_gate = None
    request_settings = {
        **REQUEST_SETTINGS,
        "max_tokens": args.token_output_allowance,
    }

    if args.tokenizer and args.chat_template:
        count_tokens = load_tokenizer(args.tokenizer)
        render_chat = load_chat_template(args.chat_template)
        token_budget_config = TokenBudgetConfig(
            mode=args.token_gate_mode,
            limit=args.token_limit,
            margin=args.token_margin,
            output_allowance=args.token_output_allowance,
            comparison_offset=args.token_comparison_offset,
        )

        def token_gate(payload):
            return count_request(
                payload,
                count_tokens,
                render_chat,
                token_budget_config,
            )

    # The run clock is read once. The run date and the prompts are fixed here
    # for the whole run and recorded in the evidence settings.
    now = clock()
    started = now.isoformat()
    args.run_date_utc = utc_date(now)
    expected_date = getattr(args, "expect_run_date", None)
    if expected_date and expected_date.isoformat() != args.run_date_utc:
        parser.error(
            "the run date is %s (UTC), not the expected %s; no request was sent"
            % (args.run_date_utc, expected_date.isoformat())
        )
    prompts = prompts_for(args)
    with contextlib.ExitStack() as held:
        try:
            held.enter_context(run_lock())
        except RunInProgress:
            parser.error("Another local ClimateGPT run is in progress")
        outcome = asyncio.run(
            run_campaign(
                key,
                args.timeout,
                cases,
                mode=args.mode,
                repeats=args.repeats,
                pause=args.pause,
                max_requests=args.max_requests,
                continue_on_client_error=args.continue_on_client_error,
                record_reasoning=bool(args.steps_out),
                retry_cooldown=args.retry_cooldown,
                limits=limits_from_args(args),
                token_gate=token_gate,
                request_settings=request_settings,
                memory=memory_from_args(args) if args.mode == MODE_MCP else None,
                target=target,
                system_prompts=prompts,
            )
        )
    evidence = build_evidence(args.mode, args, outcome, started, _utcnow())
    _write(args.out, evidence)
    if args.steps_out:
        from scripts.evaluation.step_records import to_step_records

        steps = to_step_records(evidence, {q["id"]: q for q in cases})
        steps["run"]["evidence_file"] = str(args.out)
        _write(args.steps_out, steps)
    s = evidence["summary"]
    print(
        "Evidence saved; mode=%s runs=%s answer_pass=%s tool_pass=%s errors=%s "
        "requests=%s aborted=%s"
        % (
            args.mode,
            s["runs"],
            s["answer_pass"],
            s["tool_pass"],
            s["errors"],
            outcome["requests_sent"],
            bool(outcome["aborted"]),
        )
    )
    return 0 if not outcome["aborted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
