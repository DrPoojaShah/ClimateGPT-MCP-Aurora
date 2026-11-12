#!/bin/bash
# 01A-223: run the frozen version (7d2da23) once on the 102-question sample of
# 01A-222, baseline then MCP, primary pass only. This wrapper lives OUTSIDE the
# frozen worktree and changes nothing in it: it checks the frozen inputs, loads
# the Team A key silently and calls the frozen runner with the 102 bank IDs.
set -u
WT=~/01A-223-wt
RUN=~/01A-223-run
OUT=$RUN/out
LOG=$OUT/run-log.txt
PY=~/venv-full/bin/python
STORE=/srv/team-aurora/data/nasa_power_sprint3
BANK=docs/testing/01A-151-question-generation/question_bank.csv
FROZEN_COMMIT=7d2da23c1cd3d7d7a3162a6ec764d52eb202d346
FROZEN_STORE=nasa-power-daily-20261027-r20261030T061501236256Z
FROZEN_STORE_SHA=f572b88ec9868d9755f427f9ff18488f9321d3c7af3e133e87f8bdaa105ad13d
BANK_SHA=0bf19f1f8a1b0a172d0fd8040b71586bb1d055828eea8305e60baef818f01e53
MANIFEST_SHA=d091e75042fedf97196b434f526e33b5c8d62bd1b1b94ba94074c619b49be0bc
SAMPLE_SHA=3372c1f461b9aa664f4a37f24128bd2ebe0a4dd302a1dae948b29c1af6ba7a0c

log() { echo "$(date -u +%FT%T.%3NZ) $*" | tee -a "$LOG"; }
fail() { log "PREFLIGHT FAILED: $*"; exit 2; }

[ -e "$LOG" ] && { echo "run log exists; refusing to overwrite"; exit 2; }
log "01A-223 preflight start host=$(hostname)"

cd "$WT" || fail "no worktree"
[ "$(git rev-parse HEAD)" = "$FROZEN_COMMIT" ] || fail "HEAD is not the frozen commit"
[ -z "$(git status --porcelain)" ] || fail "worktree not clean"
log "commit=$(git rev-parse HEAD) clean_tree=yes (git status --porcelain empty)"

b=$(sha256sum "$BANK" | cut -d' ' -f1)
[ "$b" = "$BANK_SHA" ] || fail "bank checksum $b"
log "bank_sha256=$b OK"

v=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["dataset_version"])' "$STORE/current.json")
[ "$v" = "$FROZEN_STORE" ] || fail "store version $v"
dp=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["data_path"])' "$STORE/current.json")
s=$(sha256sum "$STORE/$dp" | cut -d' ' -f1)
[ "$s" = "$FROZEN_STORE_SHA" ] || fail "store data checksum $s"
log "store=$STORE version=$v data_sha256=$s OK"

m=$(sha256sum "$RUN/inputs/manifest.json" | cut -d' ' -f1)
[ "$m" = "$MANIFEST_SHA" ] || fail "manifest checksum $m"
c=$(sha256sum "$RUN/inputs/sample.csv" | cut -d' ' -f1)
[ "$c" = "$SAMPLE_SHA" ] || fail "sample.csv checksum $c"
i=$(sha256sum "$RUN/inputs/sample-ids.txt" | cut -d' ' -f1)
mapfile -t IDS < "$RUN/inputs/sample-ids.txt"
[ "${#IDS[@]}" = 102 ] || fail "expected 102 IDs, got ${#IDS[@]}"
log "manifest_sha256=$m sample_csv_sha256=$c sample_ids_sha256=$i ids=${#IDS[@]} OK"

# Request caps: the freeze formula (baseline ceil(1.2 x n), MCP 4 x n), with
# n = user turns, because a multi-turn case sends one request per user turn.
# The cap only stops a runaway run; it does not change any request.
TURNS=$("$PY" -c '
import sys; sys.path.insert(0, ".")
from scripts.integration.climategpt_mcp_nl import load_bank
ids = set(open(sys.argv[2]).read().split())
print(sum(1 + len(q.get("history", [])) for q in load_bank(sys.argv[1]) if q["id"] in ids))
' "$BANK" "$RUN/inputs/sample-ids.txt")
CAP_B=$(( (TURNS * 12 + 9) / 10 ))
CAP_M=$(( TURNS * 4 ))
log "user_turns=$TURNS cap_baseline=$CAP_B cap_mcp=$CAP_M pause=2 timeout=90 repeats=1"

# Key: loaded silently from the shared file, never printed.
set +x; set -a; source /etc/team-aurora/.env; set +a
unset OPENROUTER_API_KEY
[ -n "${CLIMATEGPT_TEAM_A_KEY:-}" ] || fail "Team A key not loaded"
[ "${CLIMATEGPT_BASE_URL%/}" = "https://models.climategpt.app/v1" ] || fail "unexpected base URL"
[ "${CLIMATEGPT_MODEL:-climategpt4-moe36-int4}" = "climategpt4-moe36-int4" ] || fail "unexpected model"
export NASA_POWER_STORE=$STORE
log "key loaded (not printed); endpoint and model match the freeze"

run_mode() {
  local mode=$1 cap=$2
  local base=$OUT/01A-223-$mode-$(date -u +%Y%m%d)
  log "START mode=$mode out=$(basename "$base").json"
  "$PY" -m scripts.integration.climategpt_mcp_nl --mode "$mode" \
    --bank "$BANK" --only "${IDS[@]}" \
    --repeats 1 --pause 2 --timeout 90 --max-requests "$cap" \
    --continue-on-client-error \
    --out "$base.json" --steps-out "$base-steps.json" 2>&1 | tee -a "$LOG"
  local rc=${PIPESTATUS[0]}
  log "END mode=$mode exit=$rc"
  return $rc
}

log "RUN START"
run_mode baseline "$CAP_B"; RC_B=$?
run_mode mcp "$CAP_M"; RC_M=$?
unset CLIMATEGPT_TEAM_A_KEY CLIMATEGPT_BASE_URL CLIMATEGPT_MODEL
log "RUN END baseline_exit=$RC_B mcp_exit=$RC_M"
log "repeat panel: not run (does not fit the 2,880 s gate at today's speed; approved scope is the primary pass only)"
log "01A-223-RUN-DONE"
