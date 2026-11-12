#!/bin/bash
# 01A-229 follow-up run: Campaign 2 again in MCP mode with this card's
# switches ON, on the Campaign 2 commit, to compare with Campaign 2
# ("Campaign 2 vs Campaign 2 + #138", a Sprint 5 follow-up).
#
# NOT RUN YET. It sends ClimateGPT requests, so it refuses to start unless
# Campaign 2 is complete and Matt has approved the run. The switch applies to
# this command only: nothing has to be turned off again afterwards.
#
#   CAMPAIGN_2_COMPLETE=yes LIVE_COMPARISON_APPROVED_BY_MATT=yes \
#   FROZEN_COMMIT=<Campaign 2 commit> SIZE=sample \
#   bash scripts/evaluation/run_prompt_schema_followup.sh
#
# SIZE=sample  the 102 questions of the paired sample (docs/evaluation/01A-222/
#              sample.csv), or the IDs in IDS_FILE (for example the questions
#              that failed in Campaign 2), in batches of at most 69 questions
# SIZE=full    the four Campaign 2 MCP batches: B001-B069, B070-B139,
#              B140-B208, B209-B277
# SWITCH=short-schemas-date (default: short tool schemas and today's date in
#              the system prompt) or all-five (every opt-in change)
#
# MCP only, three repeats, --steps-out, new output files (the runner never
# overwrites one). The limits, pause and timeout must be those of the Campaign
# 2 command: the defaults below are those of scripts/evaluation/
# run_campaign_2.sh; set PAUSE_ARGS if Campaign 2 was run differently.
# Compare afterwards, offline, matched on question id and repeat:
#   python -m scripts.evaluation.prompt_schema_variants followup \
#     --campaign2 <Campaign 2 MCP evidence files> --followup $OUT/*[0-9].json \
#     --out $OUT/comparison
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
PAUSE_ARGS=${PAUSE_ARGS:---pause 2}
TIMEOUT=${TIMEOUT:-90}
LIMIT_ARGS=(--max-user-turns 5)
BATCH_SIZE=69   # 69 questions x 3 repeats x 4 requests = 828, under the cap of 1000

fail() { echo "PREFLIGHT FAILED: $*" >&2; exit 2; }

[ "${1:-}" = "--print-switches" ] && { echo "short-schemas-date all-five"; exit 0; }
[ "${CAMPAIGN_2_COMPLETE:-}" = "yes" ] || fail "Campaign 2 must be complete first: set CAMPAIGN_2_COMPLETE=yes only then"
[ "${LIVE_COMPARISON_APPROVED_BY_MATT:-}" = "yes" ] || fail "Matt has not approved the follow-up run (LIVE_COMPARISON_APPROVED_BY_MATT=yes)"
[ "$SIZE" = "sample" ] || [ "$SIZE" = "full" ] || fail "SIZE must be sample or full"
[ "$SWITCH" = "short-schemas-date" ] || [ "$SWITCH" = "all-five" ] || fail "SWITCH must be short-schemas-date or all-five"
[ -n "$FROZEN_COMMIT" ] || fail "FROZEN_COMMIT not set (the Campaign 2 commit)"
cd "$WT" || fail "no worktree $WT"
[ "$(git rev-parse HEAD)" = "$(git rev-parse "$FROZEN_COMMIT^{commit}" 2>/dev/null)" ] || fail "HEAD is not the Campaign 2 commit"
[ -z "$(git status --porcelain --untracked-files=no)" ] || fail "worktree not clean"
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
for index in "${!STARTS[@]}"; do
  only=("${IDS[@]:${STARTS[$index]}:${COUNTS[$index]}}")
  base=$OUT/01A-229-followup-$SWITCH-$SIZE-$stamp-batch$((index + 1))
  # shellcheck disable=SC2086
  "$PY" -m scripts.integration.climategpt_mcp_nl --mode mcp \
    --prompt-schema-variant "$SWITCH" \
    --bank "$BANK" --repeats "$REPEATS" $PAUSE_ARGS --timeout "$TIMEOUT" \
    --max-requests "$(( ${COUNTS[$index]} * REPEATS * 4 ))" --continue-on-client-error \
    --only "${only[@]}" \
    "${LIMIT_ARGS[@]}" "${TOKEN_ARGS[@]}" \
    --out "$base.json" --steps-out "$base-steps.json" \
    || fail "batch $((index + 1)) stopped; resume with IDS_FILE for the questions not completed"
done
