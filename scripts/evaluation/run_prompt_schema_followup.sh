#!/bin/bash
# 01A-229 follow-up run = Campaign 2 (plan of 13 November 2026, Matt): main
# after 01A-178 (#143, #154) and #138 are merged, in MCP mode with
# --campaign 2: --prompt-schema-variant short-schemas-date ON and the 01A-221
# conversation memory ON (--conversation-memory ledger, 01A-221 defaults: one
# dialogue turn, 40 facts), recorded in the evidence as campaign: 2 with each
# resolved setting and conversation_memory_01A_221, compared
# with Campaign 1
# (01A-171, commit bc10701, docs/evaluation/01A-171/) on question id and repeat.
# #139 place codes stay OFF: the script refuses to start if
# TEAM_AURORA_PLACE_CODES is set at all.
#
# RUN on 14 November 2026 as Campaign 2 (SIZE=full, 831 MCP runs; evidence in
# docs/evaluation/01A-174/). It sends ClimateGPT requests, so it refuses to start
# unless Matt has approved the run. The switch applies to this command only: nothing has to
# be turned off again afterwards.
#
#   LIVE_COMPARISON_APPROVED_BY_MATT=yes \
#   FROZEN_COMMIT=<merged main commit> SIZE=full \
#   bash scripts/evaluation/run_prompt_schema_followup.sh
#
# SIZE=full    Campaign 1's four MCP batches: B001-B069, B070-B139, B140-B208,
#              B209-B277 = 277 questions x 3 repeats = 831 runs
# SIZE=sample  the 102 questions of the paired sample (docs/evaluation/01A-222/
#              sample.csv) x 3 repeats = 306 runs, or the IDs in IDS_FILE, in
#              batches of at most 69 questions
# SWITCH=short-schemas-date (default and the plan: short tool schemas and
#              today's date in the system prompt); all-five stays available
#              (every opt-in change) but is not the plan
#
# MCP only, three repeats, --steps-out, new output files (the runner never
# overwrites one). Request settings default to those of Campaign 1
# (docs/evaluation/01A-224/README.md): --no-pause, --timeout 90, no turn limit,
# --continue-on-client-error. The commit is checked (FROZEN_COMMIT, clean
# tracked tree) and written to $OUT/<run>-commit.txt.
# The comparison also splits single-turn questions (#138 alone) from the 14
# multi-turn questions (#138 with the memory).
# Compare afterwards, offline, matched on question id and repeat (the Campaign 1
# files and the resume-2 repeat offset are the defaults):
#   python -m scripts.evaluation.prompt_schema_variants followup \
#     --followup $OUT/*batch[0-9].json --out $OUT/comparison
set -u

WT=${WT:-$PWD}
OUT=${OUT:-$HOME/01A-229-followup/out}
PY=${PY:-$HOME/venv-full/bin/python}
TOKEN_DIR=${TOKEN_DIR:-$HOME/01A-220-tokenizer}
TOKENIZER_SHA=5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42
CHAT_TEMPLATE_SHA=5186f0defcd7f232382c7f0aebcd2252d073bb921ab240e407b7ae8745d2b29b
BANK=docs/testing/01A-151-question-generation/question_bank.csv
SAMPLE=docs/evaluation/01A-222/sample.csv
SIZE=${SIZE:-}
SWITCH=${SWITCH:-short-schemas-date}
IDS_FILE=${IDS_FILE:-}
FROZEN_COMMIT=${FROZEN_COMMIT:-}
REPEATS=3
# 13 November plan: Campaign 2 is one runner flag, --campaign 2 (short schemas
# + date + the 01A-221 memory at its defaults; refuses with place codes set).
# The optional all-on run (SWITCH=all-five) keeps the separate switches.
MEMORY_ARGS=(--conversation-memory ledger --memory-dialogue-turns 1 --memory-max-facts 40)
if [ "$SWITCH" = "short-schemas-date" ]; then
  RUN_ARGS=(--campaign 2)
else
  RUN_ARGS=(--prompt-schema-variant "$SWITCH" "${MEMORY_ARGS[@]}")
fi
PAUSE_ARGS=${PAUSE_ARGS:---no-pause}
TIMEOUT=${TIMEOUT:-90}
# shellcheck disable=SC2206
LIMIT_ARGS=(${LIMIT_ARGS:-})   # Campaign 1 had no turn limit
BATCH_SIZE=69   # 69 questions x 3 repeats x 4 requests = 828, under the cap of 1000

fail() { echo "PREFLIGHT FAILED: $*" >&2; exit 2; }

[ "${1:-}" = "--print-switches" ] && { echo "short-schemas-date all-five"; exit 0; }
[ "${LIVE_COMPARISON_APPROVED_BY_MATT:-}" = "yes" ] || fail "Matt has not approved the follow-up run (LIVE_COMPARISON_APPROVED_BY_MATT=yes)"
[ -z "${TEAM_AURORA_PLACE_CODES+set}" ] || fail "TEAM_AURORA_PLACE_CODES is set: #139 place codes stay off for this run (unset it)"
[ "$SIZE" = "sample" ] || [ "$SIZE" = "full" ] || fail "SIZE must be sample or full"
[ "$SWITCH" = "short-schemas-date" ] || [ "$SWITCH" = "all-five" ] || fail "SWITCH must be short-schemas-date or all-five"
[ -n "$FROZEN_COMMIT" ] || fail "FROZEN_COMMIT not set (the merged main commit to run)"
cd "$WT" || fail "no worktree $WT"
[ "$(git rev-parse HEAD)" = "$(git rev-parse "$FROZEN_COMMIT^{commit}" 2>/dev/null)" ] || fail "HEAD is not FROZEN_COMMIT"
[ -z "$(git status --porcelain --untracked-files=no)" ] || fail "worktree not clean (tracked files changed)"
COMMIT=$(git rev-parse HEAD)
[ -n "${NASA_POWER_STORE:-}" ] || fail "NASA_POWER_STORE not set"
[ -z "${TEAM_AURORA_TOOL_DESCRIPTIONS:-}${TEAM_AURORA_RESULT_QUALIFICATIONS:-}${TEAM_AURORA_RESULT_FORMAT:-}" ] || fail "unset the TEAM_AURORA_* variant settings; the switch sets them"
[ "$(sha256sum "$TOKEN_DIR/tokenizer.json" 2>/dev/null | cut -d' ' -f1)" = "$TOKENIZER_SHA" ] || fail "tokenizer.json missing or not the pinned file in $TOKEN_DIR"
[ "$(sha256sum "$TOKEN_DIR/tokenizer_config.json" 2>/dev/null | cut -d' ' -f1)" = "$CHAT_TEMPLATE_SHA" ] || fail "tokenizer_config.json missing or not the pinned file in $TOKEN_DIR"
"$PY" -c "import tokenizers, jinja2" 2>/dev/null || fail "$PY has no tokenizers/jinja2"
TOKEN_ARGS=(--token-gate-mode log-only --tokenizer "$TOKEN_DIR/tokenizer.json" --chat-template "$TOKEN_DIR/tokenizer_config.json")

if [ "$SIZE" = "full" ]; then
  mapfile -t IDS < <(printf 'B%03d\n' $(seq 1 277))
  STARTS=(0 69 139 208); COUNTS=(69 70 69 69)
else
  if [ -n "$IDS_FILE" ]; then
    [ -f "$IDS_FILE" ] || fail "IDS_FILE not found"
    mapfile -t IDS < <(grep -v '^[[:space:]]*$' "$IDS_FILE")
  else
    mapfile -t IDS < <(tail -n +2 "$SAMPLE" | cut -d, -f1)
  fi
  [ "${#IDS[@]}" -gt 0 ] || fail "no question IDs"
  STARTS=(); COUNTS=()
  for ((start = 0; start < ${#IDS[@]}; start += BATCH_SIZE)); do
    left=$(( ${#IDS[@]} - start ))
    STARTS+=("$start"); COUNTS+=("$(( left < BATCH_SIZE ? left : BATCH_SIZE ))")
  done
fi
mkdir -p "$OUT"

set +x; set -a; source /etc/team-aurora/.env; set +a
[ -n "${CLIMATEGPT_TEAM_A_KEY:-}" ] || fail "Team A key not loaded"

stamp=$(date -u +%Y%m%dT%H%M%SZ)
printf '%s\n' "$COMMIT" > "$OUT/01A-229-followup-$SWITCH-$SIZE-$stamp-commit.txt"
for index in "${!STARTS[@]}"; do
  only=("${IDS[@]:${STARTS[$index]}:${COUNTS[$index]}}")
  base=$OUT/01A-229-followup-$SWITCH-$SIZE-$stamp-batch$((index + 1))
  # shellcheck disable=SC2086
  "$PY" -m scripts.integration.climategpt_mcp_nl --mode mcp \
    "${RUN_ARGS[@]}" \
    --bank "$BANK" --repeats "$REPEATS" $PAUSE_ARGS --timeout "$TIMEOUT" \
    --max-requests "$(( ${COUNTS[$index]} * REPEATS * 4 ))" --continue-on-client-error \
    --only "${only[@]}" \
    ${LIMIT_ARGS[@]+"${LIMIT_ARGS[@]}"} "${TOKEN_ARGS[@]}" \
    --out "$base.json" --steps-out "$base-steps.json" \
    || fail "batch $((index + 1)) stopped; resume with IDS_FILE for the questions not completed"
done
