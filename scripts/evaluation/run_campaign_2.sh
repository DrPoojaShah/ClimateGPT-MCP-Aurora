#!/bin/bash
# SUPERSEDED, NOT USED. This was the 01A-217 plan for Campaign 2 (baseline and
# MCP, five-turn limit). Campaign 2 was run instead on 14 November 2026 in MCP
# mode only, without a turn limit, with scripts/evaluation/run_prompt_schema_followup.sh
# (evidence and settings: docs/evaluation/01A-174/). Kept as the record of the plan;
# it still refuses to run because FROZEN_COMMIT was never filled in.
#
# 01A-174 Campaign 2 run command (prepared in 01A-217). Full bank, baseline then
# MCP, three repeats, --steps-out in both modes, one request at a time.
#
# Turn limit (01A-217): agreed at the 3 Nov 2026 partner meeting ("fail after
# about five turns, as a limit on conversation length"), i.e. at most 5 user
# turns per case. The per-turn cap of 4 model requests (MAX_ROUNDS) is kept;
# no per-case cap on model requests is passed.
#
# Pre-send token gate (01A-220): the pinned Qwen3.6-35B-A3B tokenizer files are
# required, so that every request of the campaign is counted and its component
# counts are recorded. The mode is log-only unless TOKEN_GATE_MODE=enforce is set
# on purpose; enforce is not used until the schemas are shorter (01A-178).
#
# Frozen inputs are filled in at the 01A-224 re-freeze; until then the script
# refuses to run. It sends requests only when run, never on import or in tests.
set -u
CAMPAIGN2_LIMIT_ARGS=(--max-user-turns 5)

WT=${WT:-$HOME/01A-174-wt}
OUT=${OUT:-$HOME/01A-174-run/out}
PY=${PY:-$HOME/venv-full/bin/python}
TOKEN_DIR=${TOKEN_DIR:-$HOME/01A-220-tokenizer}   # tokenizer.json and tokenizer_config.json
TOKEN_GATE_MODE=${TOKEN_GATE_MODE:-log-only}
TOKENIZER_SHA=5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42
CHAT_TEMPLATE_SHA=5186f0defcd7f232382c7f0aebcd2252d073bb921ab240e407b7ae8745d2b29b
BANK=docs/testing/01A-151-question-generation/question_bank.csv
FROZEN_COMMIT=""   # set at the 01A-224 re-freeze
MAX_REQUESTS=""    # per batch, from the 01A-224 batch plan (runner ceiling 1000)
ONLY=()            # question IDs of this batch, from the 01A-224 batch plan
BANK_SHA=c0df51151c5b8b50a3f87e1eadb8c8ae4e82cc49cad0a3022774b36ad1e98b59  # after the 01A-224 re-freeze (01A-179 changed the bank)
REPEATS=3
PAUSE=2
TIMEOUT=90

fail() { echo "PREFLIGHT FAILED: $*" >&2; exit 2; }

[ "${1:-}" = "--print-args" ] && { echo "${CAMPAIGN2_LIMIT_ARGS[*]}"; exit 0; }
[ -n "$FROZEN_COMMIT" ] || fail "FROZEN_COMMIT not set; fill it in at the 01A-224 re-freeze"
[ -n "$MAX_REQUESTS" ] || fail "MAX_REQUESTS not set; use the 01A-224 batch plan"
[ "${#ONLY[@]}" -gt 0 ] || fail "ONLY not set; use the 01A-224 batch plan"
cd "$WT" || fail "no worktree $WT"
[ "$(git rev-parse HEAD)" = "$FROZEN_COMMIT" ] || fail "HEAD is not the frozen commit"
[ -z "$(git status --porcelain)" ] || fail "worktree not clean"
[ "$(sha256sum "$BANK" | cut -d' ' -f1)" = "$BANK_SHA" ] || fail "bank checksum"
[ "$TOKEN_GATE_MODE" = "log-only" ] || [ "$TOKEN_GATE_MODE" = "enforce" ] || fail "TOKEN_GATE_MODE must be log-only or enforce"
[ "$(sha256sum "$TOKEN_DIR/tokenizer.json" 2>/dev/null | cut -d' ' -f1)" = "$TOKENIZER_SHA" ] || fail "tokenizer.json missing or not the pinned file in $TOKEN_DIR"
[ "$(sha256sum "$TOKEN_DIR/tokenizer_config.json" 2>/dev/null | cut -d' ' -f1)" = "$CHAT_TEMPLATE_SHA" ] || fail "tokenizer_config.json missing or not the pinned file in $TOKEN_DIR"
"$PY" -c "import tokenizers, jinja2" 2>/dev/null || fail "$PY has no tokenizers/jinja2 (pip install tokenizers==0.23.3 Jinja2==3.1.6)"
CAMPAIGN2_TOKEN_ARGS=(--token-gate-mode "$TOKEN_GATE_MODE" --tokenizer "$TOKEN_DIR/tokenizer.json" --chat-template "$TOKEN_DIR/tokenizer_config.json")
mkdir -p "$OUT"

export TEAM_AURORA_FULL_RESULT_AUDIT="${TEAM_AURORA_FULL_RESULT_AUDIT:-$OUT/01A-174-mcp-full-results.jsonl}"

set +x; set -a; source /etc/team-aurora/.env; set +a
[ -n "${CLIMATEGPT_TEAM_A_KEY:-}" ] || fail "Team A key not loaded"

for mode in baseline mcp; do
  base=$OUT/01A-174-$mode-$(date -u +%Y%m%d)
  "$PY" -m scripts.integration.climategpt_mcp_nl --mode "$mode" \
    --bank "$BANK" --repeats "$REPEATS" --pause "$PAUSE" --timeout "$TIMEOUT" \
    --max-requests "$MAX_REQUESTS" --continue-on-client-error \
    --only "${ONLY[@]}" \
    "${CAMPAIGN2_LIMIT_ARGS[@]}" \
    "${CAMPAIGN2_TOKEN_ARGS[@]}" \
    --out "$base.json" --steps-out "$base-steps.json"
done
