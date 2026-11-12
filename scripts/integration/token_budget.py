"""Exact pre-send token accounting for the ClimateGPT runner (01A-220).

The raw tokenizer count, reconciliation offset, output allowance, safety
margin, and configured limit remain separate in evidence.  This makes the
count auditable and avoids hiding a server-reconciliation convention inside
the tokenizer result.
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

MODE_LOG_ONLY = "log-only"
MODE_ENFORCE = "enforce"
MODES = (MODE_LOG_ONLY, MODE_ENFORCE)

DEFAULT_LIMIT = 8000
DEFAULT_MARGIN = 128
DEFAULT_OUTPUT_ALLOWANCE = 2048
DEFAULT_COMPARISON_OFFSET = 0

# SHA-256 of the pinned Qwen3.6-35B-A3B files the counting was verified with
# (605 stored requests, difference 0). The runner refuses other files unless
# told to accept them.
PINNED_TOKENIZER_SHA256 = (
    "5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42"
)
PINNED_CHAT_TEMPLATE_SHA256 = (
    "5186f0defcd7f232382c7f0aebcd2252d073bb921ab240e407b7ae8745d2b29b"
)


@dataclass(frozen=True)
class TokenBudgetConfig:
    """Configuration for one pre-send budget decision."""

    mode: str = MODE_LOG_ONLY
    limit: int = DEFAULT_LIMIT
    margin: int = DEFAULT_MARGIN
    output_allowance: int = DEFAULT_OUTPUT_ALLOWANCE
    comparison_offset: int = DEFAULT_COMPARISON_OFFSET

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError(f"unknown token gate mode: {self.mode}")
        for name in ("limit", "margin", "output_allowance", "comparison_offset"):
            value = getattr(self, name)
            if not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} must be a non-negative integer")


def sha256_file(path):
    """Return the lowercase SHA-256 digest of a file."""

    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_sha256(path, expected):
    """Return None when the file has the expected SHA-256, else a message."""

    actual = sha256_file(path)
    if actual == expected.lower():
        return None
    return "%s has SHA-256 %s, expected %s" % (path, actual, expected.lower())


def without_additional_properties(value):
    """Return a copy with JSON-Schema additionalProperties keys removed.

    01A-215 found that the server-side Qwen prompt representation omitted these
    keys.  The caller chooses whether this normalization is used for a
    particular reconciliation convention.
    """

    if isinstance(value, dict):
        return {
            key: without_additional_properties(item)
            for key, item in value.items()
            if key != "additionalProperties"
        }
    if isinstance(value, list):
        return [without_additional_properties(item) for item in value]
    return value


def load_tokenizer(path):
    """Load tokenizer.json and return a callable that counts tokens."""

    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(path))
    return lambda text: len(tokenizer.encode(text).ids)


def load_chat_template(path):
    """Load tokenizer_config.json and return the Qwen chat-template renderer."""

    import jinja2

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    template = data["chat_template"]

    env = jinja2.Environment(extensions=["jinja2.ext.loopcontrols"])
    env.filters["tojson"] = lambda value, **_: json.dumps(value, ensure_ascii=False)

    def fail(message):
        raise ValueError(message)

    env.globals["raise_exception"] = fail
    compiled = env.from_string(template)

    def render(messages, tools, strip_additional_properties=True):
        rendered_messages = []
        for message in messages:
            item = dict(message)
            if item.get("tool_calls"):
                calls = json.loads(json.dumps(item["tool_calls"]))
                for call in calls:
                    arguments = call["function"].get("arguments")
                    if isinstance(arguments, str):
                        call["function"]["arguments"] = json.loads(arguments or "{}")
                item["tool_calls"] = calls
            if item.get("content") is None:
                item["content"] = ""
            rendered_messages.append(item)

        rendered_tools = list(tools or ())
        if strip_additional_properties:
            rendered_tools = without_additional_properties(rendered_tools)

        return compiled.render(
            messages=rendered_messages,
            tools=rendered_tools or None,
            add_generation_prompt=True,
        )

    return render


def _tool_name(tool):
    function = tool.get("function") or tool
    return function.get("name", "?")


def _json_text(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def component_counts(
    payload,
    count_tokens,
    *,
    strip_additional_properties=True,
):
    """Count model-visible request components independently.

    These component counts are diagnostic evidence.  They are not summed to
    obtain the authoritative prompt count because tokenization across chat
    template boundaries is not generally additive.
    """

    messages = list(payload.get("messages") or ())
    tools = list(payload.get("tools") or ())
    if strip_additional_properties:
        tools = without_additional_properties(tools)

    last_user = max(
        (
            index
            for index, message in enumerate(messages)
            if message.get("role") == "user"
        ),
        default=-1,
    )

    system_prompt = 0
    history = 0
    question = 0
    tool_calls = 0
    tool_results = 0

    for index, message in enumerate(messages):
        role = message.get("role")
        content = message.get("content")
        content_text = content if isinstance(content, str) else ""

        if role == "system":
            system_prompt += count_tokens(content_text)
            continue

        if role == "tool":
            tool_results += count_tokens(content_text)
            continue

        if message.get("tool_calls"):
            tool_calls += count_tokens(_json_text(message["tool_calls"]))

        if role == "user" and index == last_user:
            question += count_tokens(content_text)
        elif content_text:
            history += count_tokens(content_text)

    tool_schema_counts = {}
    for tool in tools:
        name = _tool_name(tool)
        tool_schema_counts[name] = count_tokens(json.dumps(tool, ensure_ascii=False))

    return {
        "system_prompt": system_prompt,
        "tool_schemas": tool_schema_counts,
        "history": history,
        "question": question,
        "tool_calls": tool_calls,
        "tool_results": tool_results,
    }


def _content_text(message):
    content = message.get("content")
    return content if isinstance(content, str) else ""


def _completed_turn_ranges(messages):
    """Return complete user-turn ranges, excluding the current user turn."""

    user_indexes = [
        index for index, message in enumerate(messages) if message.get("role") == "user"
    ]
    return [(start, end) for start, end in zip(user_indexes, user_indexes[1:])]


def _final_answer(group):
    """Return the final plain assistant answer from a completed turn."""

    for message in reversed(group):
        if message.get("role") != "assistant":
            continue
        if message.get("tool_calls"):
            continue
        content = _content_text(message)
        if content:
            return content
    return None


def compact_request(payload, budget_for):
    """Safely reduce completed history without cutting structured content.

    The current user turn, system messages, tool schemas, and all messages in
    the current turn are preserved.

    Reduction rule:
    1. Collapse old completed tool-heavy turns to their exact user question and
       exact final assistant answer.

    Completed turns are never evicted. Follow-up questions may depend on prior
    turns even when there is no lexical overlap, so if exact-history collapse is
    insufficient the caller must reject the request rather than remove context.

    Every action is returned as evidence.  The input payload is never mutated.
    """

    candidate = copy.deepcopy(payload)
    messages = candidate.get("messages")
    if not isinstance(messages, list):
        return candidate, []

    actions = []
    budget = budget_for(candidate)
    if not budget.get("over_limit"):
        return candidate, actions

    # Collapse old completed rounds.  No generated summary is introduced:
    # retain the exact question and exact final answer and remove only the
    # intermediate assistant tool-call/tool-result messages.
    while budget.get("over_limit"):
        changed = False

        for start, end in _completed_turn_ranges(messages):
            group = messages[start:end]
            final_answer = _final_answer(group)

            if len(group) <= 2 or final_answer is None:
                continue

            user_message = copy.deepcopy(group[0])
            replacement = [
                user_message,
                {"role": "assistant", "content": final_answer},
            ]

            removed = len(group) - len(replacement)
            messages[start:end] = replacement
            actions.append(
                {
                    "action": "collapse_completed_round",
                    "messages_removed": removed,
                    "kept": "exact_user_question_and_final_answer",
                }
            )

            budget = budget_for(candidate)
            changed = True
            break

        if not changed:
            break

    if not budget.get("over_limit"):
        return candidate, actions

    # Do not evict completed turns. A later follow-up can depend on earlier
    # context without sharing words with it. If the exact-history collapse above
    # is still over budget, Endpoint._send() will reject it before transport.
    return candidate, actions


def count_request(
    payload,
    count_tokens,
    render_chat,
    config=None,
    *,
    strip_additional_properties=True,
):
    """Return auditable pre-send token evidence for one rendered request."""

    config = config or TokenBudgetConfig()

    rendered = render_chat(
        payload.get("messages") or (),
        payload.get("tools") or (),
        strip_additional_properties=strip_additional_properties,
    )
    prompt_tokens_local = count_tokens(rendered)
    prompt_tokens_reconciled = prompt_tokens_local + config.comparison_offset

    components = component_counts(
        payload,
        count_tokens,
        strip_additional_properties=strip_additional_properties,
    )

    budget_total = prompt_tokens_reconciled + config.output_allowance + config.margin

    return {
        "mode": config.mode,
        "limit": config.limit,
        "prompt_tokens_local": prompt_tokens_local,
        "comparison_offset": config.comparison_offset,
        "prompt_tokens_reconciled": prompt_tokens_reconciled,
        "output_allowance": config.output_allowance,
        "safety_margin": config.margin,
        "budget_total": budget_total,
        # "Under the limit": a request whose total equals the limit is refused.
        "over_limit": budget_total >= config.limit,
        "components": components,
    }
