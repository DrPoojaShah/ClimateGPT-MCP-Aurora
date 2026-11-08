"""Offline unit tests for the 01A-220 pre-send token counter."""

import hashlib
import json

import pytest

from scripts.integration import token_budget as tb


def fake_count(text):
    """Stable synthetic tokenizer: one token per whitespace-separated word."""
    return len(text.split())


def fake_render(messages, tools, strip_additional_properties=True):
    data = {
        "messages": messages,
        "tools": (
            tb.without_additional_properties(tools)
            if strip_additional_properties
            else tools
        ),
    }
    return json.dumps(data, sort_keys=True)


def payload():
    return {
        "model": "qwen",
        "messages": [
            {"role": "system", "content": "system prompt"},
            {"role": "user", "content": "old question"},
            {"role": "assistant", "content": "old answer"},
            {"role": "user", "content": "current question"},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {
                            "name": "weather",
                            "arguments": '{"place":"Fairfax"}',
                        },
                    }
                ],
            },
            {
                "role": "tool",
                "tool_call_id": "call_1",
                "content": '{"status":"available","value":4.01}',
            },
        ],
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "weather",
                    "description": "weather tool",
                    "parameters": {
                        "type": "object",
                        "additionalProperties": False,
                    },
                },
            }
        ],
        "max_tokens": 2048,
    }


def test_defaults_are_log_only_and_configurable():
    config = tb.TokenBudgetConfig()
    assert config.mode == "log-only"
    assert config.limit == 8000
    assert config.margin == 128
    assert config.output_allowance == 2048
    assert config.comparison_offset == 0

    strict = tb.TokenBudgetConfig(
        mode="enforce",
        limit=5000,
        margin=64,
        output_allowance=1024,
        comparison_offset=0,
    )
    assert strict.mode == "enforce"
    assert strict.limit == 5000
    assert strict.margin == 64
    assert strict.output_allowance == 1024
    assert strict.comparison_offset == 0


@pytest.mark.parametrize(
    "kwargs",
    [
        {"mode": "unknown"},
        {"limit": -1},
        {"margin": -1},
        {"output_allowance": -1},
        {"comparison_offset": -1},
    ],
)
def test_invalid_config_is_rejected(kwargs):
    with pytest.raises(ValueError):
        tb.TokenBudgetConfig(**kwargs)


def test_additional_properties_is_removed_without_mutating_original():
    original = payload()["tools"]
    cleaned = tb.without_additional_properties(original)

    assert "additionalProperties" not in json.dumps(cleaned)
    assert "additionalProperties" in json.dumps(original)


def test_component_counts_include_required_categories():
    counts = tb.component_counts(payload(), fake_count)

    assert counts["system_prompt"] > 0
    assert counts["history"] > 0
    assert counts["question"] > 0
    assert counts["tool_calls"] > 0
    assert counts["tool_results"] > 0
    assert counts["tool_schemas"]["weather"] > 0


def test_budget_keeps_raw_count_offset_allowance_and_margin_separate():
    config = tb.TokenBudgetConfig(
        mode="log-only",
        limit=10000,
        margin=128,
        output_allowance=2048,
        comparison_offset=35,
    )
    result = tb.count_request(payload(), fake_count, fake_render, config)

    assert result["prompt_tokens_reconciled"] == (result["prompt_tokens_local"] + 35)
    assert result["budget_total"] == (result["prompt_tokens_reconciled"] + 2048 + 128)
    assert result["over_limit"] is False


def test_over_limit_is_reported_without_changing_payload():
    request = payload()
    before = json.loads(json.dumps(request))

    config = tb.TokenBudgetConfig(
        mode="enforce",
        limit=1,
        margin=128,
        output_allowance=2048,
        comparison_offset=35,
    )
    result = tb.count_request(request, fake_count, fake_render, config)

    assert result["over_limit"] is True
    assert request == before


def test_sha256_file(tmp_path):
    path = tmp_path / "tokenizer.json"
    path.write_bytes(b"exact tokenizer bytes")

    expected = hashlib.sha256(b"exact tokenizer bytes").hexdigest()
    assert tb.sha256_file(path) == expected


def test_tool_schema_component_counts_use_rendered_normalization():
    request = payload()

    normalized = tb.component_counts(
        request,
        fake_count,
        strip_additional_properties=True,
    )
    raw = tb.component_counts(
        request,
        fake_count,
        strip_additional_properties=False,
    )

    assert normalized["tool_schemas"]["weather"] < raw["tool_schemas"]["weather"]


def test_count_request_passes_schema_normalization_to_components():
    request = payload()
    config = tb.TokenBudgetConfig(comparison_offset=0)

    normalized = tb.count_request(
        request,
        fake_count,
        fake_render,
        config,
        strip_additional_properties=True,
    )
    raw = tb.count_request(
        request,
        fake_count,
        fake_render,
        config,
        strip_additional_properties=False,
    )

    assert (
        normalized["components"]["tool_schemas"]["weather"]
        < raw["components"]["tool_schemas"]["weather"]
    )


def test_compaction_collapses_complete_tool_round_without_mutating_payload():
    request = {
        "model": "qwen",
        "messages": [
            {"role": "system", "content": "system"},
            {"role": "user", "content": "old solar question"},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {
                            "name": "solar",
                            "arguments": '{"place":"Fairfax"}',
                        },
                    }
                ],
            },
            {
                "role": "tool",
                "tool_call_id": "call_1",
                "content": '{"rows":[{"value":4.01},{"value":4.02}]}',
            },
            {"role": "assistant", "content": "Fairfax solar value is 4.01."},
            {"role": "user", "content": "current solar question"},
        ],
    }
    before = json.loads(json.dumps(request))
    calls = []

    def budget_for(candidate):
        calls.append(json.loads(json.dumps(candidate)))
        return {"over_limit": len(calls) == 1}

    compacted, actions = tb.compact_request(request, budget_for)

    assert request == before
    assert compacted["messages"] == [
        {"role": "system", "content": "system"},
        {"role": "user", "content": "old solar question"},
        {"role": "assistant", "content": "Fairfax solar value is 4.01."},
        {"role": "user", "content": "current solar question"},
    ]
    assert actions == [
        {
            "action": "collapse_completed_round",
            "messages_removed": 2,
            "kept": "exact_user_question_and_final_answer",
        }
    ]


def test_compaction_preserves_completed_round_without_lexical_overlap():
    request = {
        "model": "qwen",
        "messages": [
            {"role": "system", "content": "system"},
            {"role": "user", "content": "tell me about rainfall in Seattle"},
            {"role": "assistant", "content": "Seattle rainfall fact"},
            {"role": "user", "content": "compare Fairfax solar output"},
        ],
    }
    before = json.loads(json.dumps(request))

    def budget_for(candidate):
        return {"over_limit": True}

    compacted, actions = tb.compact_request(request, budget_for)

    assert request == before
    assert compacted == before
    assert actions == []


def test_compaction_never_removes_current_tool_results():
    request = {
        "model": "qwen",
        "messages": [
            {"role": "system", "content": "system"},
            {"role": "user", "content": "current solar question"},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {
                            "name": "solar",
                            "arguments": '{"place":"Fairfax"}',
                        },
                    }
                ],
            },
            {
                "role": "tool",
                "tool_call_id": "call_1",
                "content": '{"rows":[{"value":4.01},{"value":4.02}]}',
            },
        ],
    }
    before = json.loads(json.dumps(request))

    compacted, actions = tb.compact_request(
        request,
        lambda candidate: {"over_limit": True},
    )

    assert compacted == before
    assert request == before
    assert actions == []


def test_a_total_equal_to_the_limit_is_over_the_limit():
    config = tb.TokenBudgetConfig(mode="enforce", limit=1, margin=0, output_allowance=0)
    total = tb.count_request(payload(), fake_count, fake_render, config)["budget_total"]

    at_limit = tb.TokenBudgetConfig(
        mode="enforce", limit=total, margin=0, output_allowance=0
    )
    above = tb.TokenBudgetConfig(
        mode="enforce", limit=total + 1, margin=0, output_allowance=0
    )

    assert tb.count_request(payload(), fake_count, fake_render, at_limit)["over_limit"]
    assert not tb.count_request(payload(), fake_count, fake_render, above)["over_limit"]


def test_verify_sha256_names_a_mismatch(tmp_path):
    path = tmp_path / "tokenizer.json"
    path.write_bytes(b"abc")
    good = hashlib.sha256(b"abc").hexdigest()

    assert tb.verify_sha256(path, good) is None
    assert tb.verify_sha256(path, good.upper()) is None
    assert "expected " + "0" * 64 in tb.verify_sha256(path, "0" * 64)


def test_real_tokenizer_and_template_files_are_loaded_and_rendered(tmp_path):
    """The real loading path (tokenizers + Jinja2), on a tiny tokenizer and template."""
    from tokenizers import Tokenizer, models, pre_tokenizers

    words = ["[UNK]", "system:", "user:", "assistant:", "hello", "world", "{"]
    tokenizer = Tokenizer(
        models.WordLevel({w: i for i, w in enumerate(words)}, unk_token="[UNK]")
    )
    tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    tokenizer_path = tmp_path / "tokenizer.json"
    tokenizer.save(str(tokenizer_path))
    template_path = tmp_path / "tokenizer_config.json"
    template_path.write_text(
        json.dumps(
            {
                "chat_template": (
                    "{%- for m in messages %}{{ m.role }}: {{ m.content }}\n"
                    "{%- endfor %}{%- if tools %} {{ tools | tojson }}{%- endif %}"
                    "{%- if add_generation_prompt %} assistant:{%- endif %}"
                )
            }
        )
    )

    count = tb.load_tokenizer(tokenizer_path)
    render = tb.load_chat_template(template_path)
    request = {
        "messages": [{"role": "user", "content": "hello world"}],
        "tools": [{"type": "function", "additionalProperties": False}],
    }

    text = render(request["messages"], request["tools"])
    assert text.startswith("user: hello world")
    assert "additionalProperties" not in text  # removed, as the server prompt has it
    assert "additionalProperties" in render(
        request["messages"], request["tools"], strip_additional_properties=False
    )
    assert count("hello world") == 2
    result = tb.count_request(request, count, render, tb.TokenBudgetConfig())
    assert result["prompt_tokens_local"] == count(text)
