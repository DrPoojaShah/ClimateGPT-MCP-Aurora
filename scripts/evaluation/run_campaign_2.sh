#!/bin/bash
# 01A-174 Campaign 2 run command (prepared in 01A-217). Full bank, baseline then
# MCP, three repeats, --steps-out in both modes, one request at a time.
#
# Turn limit (01A-217): agreed at the 3 Nov 2026 partner meeting ("fail after
# about five turns, as a limit on conversation length"), i.e. at most 5 user
# turns per case. The per-turn cap of 4 model requests (MAX_ROUNDS) is kept;
# no per-case cap on model requests is passed.
#
# Frozen inputs are filled in at the 01A-224 re-freeze; until then the script
# refuses to run. It sends requests only when run, never on import or in tests.
set -u
CAMPAIGN2_LIMIT_ARGS=(--max-user-turns 5)

WT=${WT:-$HOME/01A-174-wt}
OUT=${OUT:-$HOME/01A-174-run/out}
PY=${PY:-$HOME/venv-full/bin/python}
BANK=docs/testing/01A-151-question-generation/question_bank.csv
FROZEN_COMMIT=""   # set at the 01A-224 re-freeze
MAX_REQUESTS=""    # per batch, from the 01A-224 batch plan (runner ceiling 1000)
ONLY=()            # question IDs of this batch, from the 01A-224 batch plan
BANK_SHA=0bf19f1f8a1b0a172d0fd8040b71586bb1d055828eea8305e60baef818f01e53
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
mkdir -p "$OUT"

set +x; set -a; source /etc/team-aurora/.env; set +a
[ -n "${CLIMATEGPT_TEAM_A_KEY:-}" ] || fail "Team A key not loaded"

for mode in baseline mcp; do
  base=$OUT/01A-174-$mode-$(date -u +%Y%m%d)
  "$PY" -m scripts.integration.climategpt_mcp_nl --mode "$mode" \
    --bank "$BANK" --repeats "$REPEATS" --pause "$PAUSE" --timeout "$TIMEOUT" \
    --max-requests "$MAX_REQUESTS" --continue-on-client-error \
    --only "${ONLY[@]}" \
    "${CAMPAIGN2_LIMIT_ARGS[@]}" \
    --out "$base.json" --steps-out "$base-steps.json"
done
