# 01A-216 — Aurora adapter one-representation verification

## Exit criterion

Verify through the Aurora adapter or partner client that the model receives
one compact result representation, not both the MCP structured result and a
duplicate text copy.

## Adapter path checked

The Campaign runner is:

`scripts/integration/climategpt_mcp_nl.py`

Its `_mcp_payload(result)` function selects `result.structured_content` when
that field is available. Only if structured content is absent does it fall
back to the MCP text content.

During an MCP tool round the runner then:

1. calls the MCP tool;
2. obtains `tool_result = _mcp_payload(result)`;
3. stores that payload as evidence;
4. appends one model message with:
   - role: `tool`
   - content: `json.dumps(tool_result)`

The runner does not append `result.content` separately after selecting
`structured_content`.

Therefore the MCP SDK object may contain both `structured_content` and its
text serialization, but the Aurora adapter sends only one canonical
representation into the model conversation.

## Regression test

`tests/unit/test_climategpt_mcp_nl.py` includes:

- `test_mcp_payload_prefers_structured_content_over_text_copy`
- `test_mcp_payload_uses_text_only_when_structured_content_is_absent`

The first test intentionally supplies different structured and text
representations, including the marker
`FULL_DUPLICATE_SHOULD_NOT_REACH_MODEL`, and verifies that only the structured
payload is selected.

The second test preserves the fallback behavior for MCP results that do not
provide structured content.

This covers the 01A-216 adapter/client exit criterion without changing the
production adapter path.
