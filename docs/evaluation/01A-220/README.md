# 01A-220 — Pre-Send Token Gate

## Result

The ClimateGPT runner now supports a configurable pre-send token gate.

Modes:

- `log-only`: count and record every request, but still send it.
- `enforce`: refuse transport when the configured token budget is exceeded.
- `disabled`: what a run records when no tokenizer files are supplied. Nothing
  is counted, no `token_budget` is written, and the run evidence says
  `"mode": "disabled"` instead of claiming a mode. This keeps the frozen
  Campaign 1 command line unchanged.

Counting needs the pinned tokenizer files (see "Tokenizer files" below).
Campaign 2 always supplies them (`scripts/evaluation/run_campaign_2.sh`), so
every Campaign 2 request is counted. A total that equals the limit is refused:
the request must be under the limit.

Default policy:

- token limit: 8,000
- output allowance: 2,048
- safety margin: 128
- reconciliation offset: 0
- default mode: `log-only`

The output allowance is also used as request `max_tokens`, so the gate and
actual request cannot silently use different output budgets.

## Runner flags

01A-220 adds these runner options:

- `--token-gate-mode {log-only,enforce}`
- `--token-limit N`
- `--token-margin N`
- `--token-output-allowance N`
- `--token-comparison-offset N`
- `--tokenizer PATH`
- `--chat-template PATH`
- `--allow-unpinned-token-files` (accept a tokenizer or template whose SHA-256 is
  not the pinned one, for another model)

Runs without `--tokenizer` and `--chat-template` work as before and record
`"mode": "disabled"`. Supplying only one of the two is an error. `enforce` mode
requires both. At start-up the runner checks the SHA-256 of both files against
the pinned values below and stops on a mismatch.

### Which limits are usable

The limit is compared with the whole budget: prompt tokens, plus the output
allowance (2,048), plus the safety margin (128). So the largest prompt that
passes is the limit minus 2,176 tokens. The tool schemas alone are about 4,792
tokens, and the 01A-223 before sample gives (MCP mode, 237 requests):

| `--token-limit` | Largest prompt allowed | MCP requests over it |
|---|---|---|
| 5,000 | 2,824 | 237 (all of them) |
| 8,000 (default) | 5,824 | 106 (45 %) |
| 10,000 | 7,824 | 55 (23 %) |
| 65,536 | 63,360 | 0 |

Baseline mode (no tools) has no request over any of these limits. In MCP mode
an `enforce` run with 5,000 would refuse every request until the tool schemas
are shorter (01A-178), and 8,000 would compact or refuse almost half of them.
Campaign 2 therefore runs in `log-only`; `enforce` is for pilots, and needs a
pilot of its own because compaction changes what the model sees. The 5,000 and
8,000 values are configurable policy options, not fixed model acceptance
thresholds. Example (the files are the ones of "Tokenizer files"):

```
python3 -m scripts.integration.climategpt_mcp_nl --mode mcp --only Q01 \
  --token-gate-mode enforce --token-limit 10000 \
  --tokenizer ~/01A-220-tokenizer/tokenizer.json \
  --chat-template ~/01A-220-tokenizer/tokenizer_config.json --out out.json
```

### Tokenizer files

Put both files in one folder, for example `~/01A-220-tokenizer/` (the default
of `run_campaign_2.sh`, or set `TOKEN_DIR`). They are not committed. Get them
from the model repository (links below) or from the team's shared copy, and
check them with `sha256sum`; the runner and the Campaign 2 script both refuse
any other file. The environment that runs the runner needs two packages:
`pip install tokenizers==0.23.3 Jinja2==3.1.6`; check with
`python -c "import tokenizers, jinja2"`. Both are pinned in `requirements.txt`,
`scripts/ci/dependencies.txt` and the hash-locked `requirements-mcp.txt` (with
their dependencies), so an environment built from `requirements-mcp.txt`
already has them. The MCP server itself does not use them; only the runner does.

## Exact tokenizer and template

Model tokenizer/template: Qwen3.6-35B-A3B.

Source files (the branch can change, so the SHA-256 below is the pin and is
checked at start-up):

- `https://huggingface.co/Qwen/Qwen3.6-35B-A3B/resolve/main/tokenizer.json`
- `https://huggingface.co/Qwen/Qwen3.6-35B-A3B/resolve/main/tokenizer_config.json`

SHA-256:

- `tokenizer.json`:
  `5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42`
- `tokenizer_config.json`:
  `5186f0defcd7f232382c7f0aebcd2252d073bb921ab240e407b7ae8745d2b29b`

Pinned dependencies:

- `tokenizers==0.23.3`
- `Jinja2==3.1.6`

## Counting behavior

Every outbound request is rendered with the Qwen chat template and counted
immediately before transport.

The rendered request includes:

- system prompt
- question
- conversation history
- tool schemas
- assistant tool calls
- tool results
- template wrappers

Tool-call argument strings are normalized to JSON objects before rendering.

`additionalProperties` is recursively removed from tool schemas for token
counting because the server-rendered prompt does not include it.

The runner does not cut JSON strings or partially trim structured tool results.

Structured and text representations of the same MCP result are not duplicated:
the runner uses structured content when available and otherwise uses text.

## 605-request reconciliation

The reproducible stored request set contains:

| Evidence | Requests |
|---|---:|
| 01A-223 baseline | 117 |
| 01A-223 MCP | 237 |
| 01A-180 MCP | 168 |
| 01A-219 pilot rerun 1 | 70 |
| 01A-170 freeze smoke test | 13 |
| **Total** | **605** |

Replay artifacts:

- `token-replay-profile.md`
- `token-replay-requests.csv`

Replay command (from the repository root, with the pinned files in
`~/01A-220-tokenizer/`; it reproduces both artifacts byte for byte and sends no
request):

```
python3 -m scripts.evaluation.token_profile \
  --steps docs/evaluation/01A-223/01A-223-baseline-20261103-steps.json \
          docs/evaluation/01A-223/01A-223-mcp-20261103-steps.json \
          docs/evaluation/01A-180/climategpt-mcp-steps-2026-10-30.json \
          docs/evaluation/01A-219/pilot-rerun-1/pilot-rerun-2026-11-03-vm-steps.json \
          docs/evaluation/01A-170/smoke-test-2026-10-31/smoke-20261031-mcp-steps.json \
  --tokenizer ~/01A-220-tokenizer/tokenizer.json \
  --chat-template ~/01A-220-tokenizer/tokenizer_config.json \
  --out OUT_DIR
```

In `OUT_DIR`, `requests.csv` and `profile.md` are the two artifacts; the
`template_diff` column is the local count minus the server's prompt tokens, and
every row is 0.

Replay result:

- requests: 605
- exact server prompt-token matches: 605
- nonzero differences: 0
- minimum difference: 0
- maximum difference: 0

Therefore the correct default reconciliation offset is `0`.

## Issue-card correction

The original 01A-220 issue text states that the local count plus a constant
35-token offset reproduces server `prompt_tokens`. That statement reflects the
earlier 01A-215 rendering method.

The corrected replay used by 01A-220 renders tool schemas the same way as the
server by excluding `additionalProperties`. With that correction, all 605
stored requests match the server exactly with a reconciliation offset of `0`.

Therefore:

- the implementation default remains `comparison_offset = 0`;
- the configurable offset is retained for diagnostics;
- the earlier `+35` result is preserved as historical evidence, not used as
  the production default.

This is a correction to the issue-card evidence statement, not a change to the
token-budget policy, safety margin, or output allowance.

## Why an earlier 35-token offset existed

01A-215 documented an earlier counting version that was 35 tokens high for
MCP requests.

The stored seven tool schemas contained `additionalProperties`, while the
server-rendered prompt did not count those fields.

Each field contributed 5 tokens:

`7 tools × 5 tokens = 35 tokens`

After rendering schemas the same way as the server, the difference became
exactly 0.

01A-220 independently reproduces that corrected result across all 605 stored
requests, so no hardcoded 35-token correction is required.

The comparison offset remains configurable for diagnostics.

## Pre-send enforcement

The gate runs at the Endpoint transport boundary before every send.

This includes:

- first request
- requests after tool results
- requests with accumulated history
- timeout retries

In `enforce` mode, an over-budget request:

- is not sent to transport
- records `context_budget_exceeded`
- records the failure reason
- keeps token-budget evidence

In `log-only` mode, the request is still sent and the evidence is retained.

## Evidence recorded per request

A run without the tokenizer files writes none of this and records
`"mode": "disabled"` for the run. When a request is compacted, the entry's
`request_bytes` and `messages` describe the request that was sent, and
`original_request_bytes` and `original_messages` the request before compaction.
The run's `request_settings.max_tokens` is the output allowance actually sent.

Token-budget evidence records:

- mode
- configured limit
- rendered prompt tokens
- comparison offset
- reconciled prompt tokens
- component token counts
- output allowance
- safety margin
- total budget
- over-limit decision

Component counts include:

- system prompt
- history
- question
- tool calls
- tool results
- each tool schema

The standard step-record conversion preserves:

- run-level `token_gate_01A_220`
- per-round `token_budget`

Older evidence without token-gate information remains valid and records these
fields as null.

## Expected-answer isolation

The token gate only receives the outbound request payload.

A regression test injects sentinel values into case-only metadata including:

- `expected_answer`
- `expected_value`
- `bank_label`
- `review`

and verifies that none appear in the transport payload, in baseline and in MCP
mode. The case object also raises an error if any of these fields, or the real
expected-data fields `values`, `any_of` and `names`, is read while the request
is being built (before transport). A check that adds a read of `values` to the
request builder fails both modes.

Expected-answer information may still be used by grading after the model run,
but it is not used to construct or count the request.

## Safe trimming and compaction

The existing runner already prevents duplicate structured/text tool-result
representations.

In `enforce` mode, if the first count is over budget, the runner attempts safe,
deterministic reduction before refusing the request:

1. Old completed tool-heavy rounds are collapsed to the exact user question and
   exact final assistant answer. Intermediate assistant tool-call messages and
   complete tool-result messages from that completed round are removed together.
2. Completed conversation turns are never evicted. A follow-up question may
   depend on earlier context even when there is no lexical overlap.

The current user turn, system prompt, tool schemas and current-turn tool results
are preserved. The input request object is not mutated.

Every compaction action is recorded in token-budget evidence and the request is
recounted after each reduction. No JSON string is cut, no structured result is
partially truncated, and rows are never silently removed from a retained result.

If exact-history collapse is insufficient and the request still exceeds the
configured budget, it is not sent and `context_budget_exceeded` is recorded
with its reason.

## Verification

```
python -m pytest tests/unit -q
black --check src tests scripts/integration scripts/evaluation
flake8 src tests --count --select=E9,F63,F7,F82 --show-source --statistics
git diff --check origin/main...HEAD
bash -n scripts/evaluation/run_campaign_2.sh && grep -n -- '--tokenizer' scripts/evaluation/run_campaign_2.sh
python -c "import tokenizers, jinja2"
```

The unit tests cover: counting and the component counts, the limit boundary, the
pinned-hash check, the real tokenizer and template loading path (a tiny
tokenizer and template), a run without the files (no gate, `disabled`), enforce
without the files (refused), the size of a compacted request, and the output
allowance in the evidence. CI (`team-aurora/local-ci`) must pass on the final
commit.
