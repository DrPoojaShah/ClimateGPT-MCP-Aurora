#!/bin/bash
# Live comparison of the prompt and schema variants (draft card "Optimise the
# System Prompt and Tool Schemas", partner meeting 10 November 2026).
#
# NOT RUN YET. It sends ClimateGPT requests, so it refuses to start unless
# Campaign 1 (01A-171) is complete and Matt has approved the run:
#
#   CAMPAIGN_1_COMPLETE=yes LIVE_COMPARISON_APPROVED_BY_MATT=yes \
#   IDS_FILE=docs/evaluation/01A-223/inputs/sample-ids.txt BATCH=sample102 \
#   MAX_REQUESTS=1000 bash scripts/evaluation/run_prompt_schema_variants.sh
#
# For each variant (scripts/evaluation/prompt_schema_variants.py: frozen, date,
# wording, qualifications, schema, results, all) it runs, in MCP mode, one
# request at a time:
#   1. the benchmark questions of IDS_FILE (one batch per invocation; the
#      runner allows at most 1000 requests per run), three repeats;
#   2. the nine relative-date questions, resolved for today's UTC date
#      against the store, three repeats, every variant on the same date.
# Evidence: $OUT/<variant>--<batch>.json and $OUT/<variant>--relative.json,
# each with its -steps.json. Then the comparison is written to $OUT/comparison.
# Nothing here changes the frozen defaults: every variant is a setting.
set -u

WT=${WT:-$PWD}
OUT=${OUT:-$HOME/prompt-schema-variants/out}
PY=${PY:-$HOME/venv-full/bin/python}
TOKEN_DIR=${TOKEN_DIR:-$HOME/01A-220-tokenizer}
TOKENIZER_SHA=5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42
CHAT_TEMPLATE_SHA=5186f0defcd7f232382c7f0aebcd2252d073bb921ab240e407b7ae8745d2b29b
BANK=docs/testing/01A-151-question-generation/question_bank.csv
VARIANTS=${VARIANTS:-"frozen date wording qualifications schema results all"}
BATCH=${BATCH:-batch1}
IDS_FILE=${IDS_FILE:-}
MAX_REQUESTS=${MAX_REQUESTS:-}
REPEATS=${REPEATS:-3}
PAUSE=${PAUSE:-2}
TIMEOUT=${TIMEOUT:-90}
MODULE=scripts.evaluation.prompt_schema_variants

fail() { echo "PREFLIGHT FAILED: $*" >&2; exit 2; }

[ "${1:-}" = "--print-variants" ] && { echo "$VARIANTS"; exit 0; }
[ "${CAMPAIGN_1_COMPLETE:-}" = "yes" ] || fail "Campaign 1 (01A-171) must be complete first: set CAMPAIGN_1_COMPLETE=yes only then"
[ "${LIVE_COMPARISON_APPROVED_BY_MATT:-}" = "yes" ] || fail "Matt has not approved the live comparison (LIVE_COMPARISON_APPROVED_BY_MATT=yes)"
[ -n "$IDS_FILE" ] && [ -f "$IDS_FILE" ] || fail "IDS_FILE not set or not found (question IDs of this batch)"
[ -n "$MAX_REQUESTS" ] || fail "MAX_REQUESTS not set (at most 1000 per run)"
[ "$BATCH" != "relative" ] || fail "BATCH cannot be 'relative'"
cd "$WT" || fail "no worktree $WT"
[ -z "$(git status --porcelain --untracked-files=no)" ] || fail "worktree not clean"
[ -n "${NASA_POWER_STORE:-}" ] || fail "NASA_POWER_STORE not set"
[ "$(sha256sum "$TOKEN_DIR/tokenizer.json" 2>/dev/null | cut -d' ' -f1)" = "$TOKENIZER_SHA" ] || fail "tokenizer.json missing or not the pinned file in $TOKEN_DIR"
[ "$(sha256sum "$TOKEN_DIR/tokenizer_config.json" 2>/dev/null | cut -d' ' -f1)" = "$CHAT_TEMPLATE_SHA" ] || fail "tokenizer_config.json missing or not the pinned file in $TOKEN_DIR"
"$PY" -c "import tokenizers, jinja2" 2>/dev/null || fail "$PY has no tokenizers/jinja2"
TOKEN_ARGS=(--token-gate-mode log-only --tokenizer "$TOKEN_DIR/tokenizer.json" --chat-template "$TOKEN_DIR/tokenizer_config.json")
mapfile -t ONLY < <(grep -v '^[[:space:]]*$' "$IDS_FILE")
[ "${#ONLY[@]}" -gt 0 ] || fail "IDS_FILE is empty"
for variant in $VARIANTS; do
  "$PY" -m "$MODULE" args "$variant" >/dev/null || fail "unknown variant $variant"
done
mkdir -p "$OUT"

set +x; set -a; source /etc/team-aurora/.env; set +a
[ -n "${CLIMATEGPT_TEAM_A_KEY:-}" ] || fail "Team A key not loaded"

run() {  # run <variant> <batch> <bank> [--only IDs...]
  local variant=$1 batch=$2 bank=$3; shift 3
  local base=$OUT/$variant--$batch
  local -a prompt_args
  read -r -a prompt_args <<< "$("$PY" -m "$MODULE" args "$variant")"
  (
    eval "$("$PY" -m "$MODULE" env "$variant")"
    "$PY" -m scripts.integration.climategpt_mcp_nl --mode mcp \
      --bank "$bank" --repeats "$REPEATS" --pause "$PAUSE" --timeout "$TIMEOUT" \
      --max-requests "$MAX_REQUESTS" --continue-on-client-error \
      "${prompt_args[@]}" "${TOKEN_ARGS[@]}" "$@" \
      --out "$base.json" --steps-out "$base-steps.json"
  ) || fail "$variant ($batch) stopped; fix the cause before the next variant"
}

if [ "${SKIP_BENCHMARK:-}" != "yes" ]; then
  for variant in $VARIANTS; do
    run "$variant" "$BATCH" "$BANK" --only "${ONLY[@]}"
  done
fi

# The relative-date questions: every variant on the same UTC date, one after
# another, so that all of them are asked about the same dates and graded
# against the same expected answers. The runner stops before any request if
# its own run date is not $today (midnight passed): then delete this date's
# relative runs and start the script again with SKIP_BENCHMARK=yes.
today=$(date -u +%F)
relative=$OUT/relative-date-bank-$today.csv
"$PY" -m scripts.evaluation.relative_dates --run-date "$today" \
  --store "$NASA_POWER_STORE" --out "$relative" || fail "relative-date bank"
for variant in $VARIANTS; do
  run "$variant" relative "$relative" --expect-run-date "$today"
done

# Each relative run is scored against the bank resolved for its own run date.
"$PY" -m "$MODULE" compare --runs "$OUT" --ids-file "$IDS_FILE" --repeats "$REPEATS" --out "$OUT/comparison"
