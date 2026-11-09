#!/bin/bash
# 01A-216 follow-up: B024 10-versus-10 rerun (agreed regression rule, 10-versus-10
# condition). Runs B024 ten times on the pre-compaction control commit and ten
# times on the compact commit, MCP mode, one request at a time, each from its
# own clean detached worktree, with the same settings as the earlier B024
# five-repeat comparison (pause 2 s, timeout 90 s, no 01A-217 limits, no token
# gate), then compares stops and loops offline.
#
# Sends live ClimateGPT requests (about 20 runs, roughly 60 requests). Run it
# only on the Aurora VM, with approval, never two runs at the same time.
#   COMPACT_COMMIT=<sha> scripts/evaluation/run_b024_10v10.sh
set -u
HERE=$(cd "$(dirname "$0")/../.." && pwd)   # checkout that holds this script and the comparison
CONTROL_COMMIT=802b34e745688f13b4e81da2d4c0f3dce455c95d   # parent of the first compaction commit
COMPACT_COMMIT=${COMPACT_COMMIT:-}                          # campaign head, e.g. the 01A-224 freeze commit
REPO=${REPO:-$HOME/team-aurora}
PY=${PY:-$HOME/venv-full/bin/python}
OUT=${OUT:-$HOME/01A-216-b024-10v10}
BANK=docs/testing/01A-151-question-generation/question_bank.csv
BANK_SHA=0bf19f1f8a1b0a172d0fd8040b71586bb1d055828eea8305e60baef818f01e53
REPEATS=10
PAUSE=2
TIMEOUT=90
MAX_REQUESTS=200

fail() { echo "PREFLIGHT FAILED: $*" >&2; exit 2; }

[ -n "$COMPACT_COMMIT" ] || fail "set COMPACT_COMMIT to the compact commit to test"
[ -x "$PY" ] || fail "no python at $PY"
mkdir -p "$OUT"
exec 9>"$OUT/.run-lock"
flock -n 9 || fail "another B024 run is in progress"

prepare() {  # $1 = label, $2 = commit
  local wt=$OUT/wt-$1
  git -C "$REPO" fetch -q origin || fail "git fetch"
  git -C "$REPO" worktree remove --force "$wt" 2>/dev/null
  git -C "$REPO" worktree add -q --detach "$wt" "$2" || fail "worktree $1 at $2"
  [ -z "$(git -C "$wt" status --porcelain)" ] || fail "$1 worktree not clean"
  [ "$(cd "$wt" && sha256sum "$BANK" | cut -d' ' -f1)" = "$BANK_SHA" ] || fail "$1 bank checksum"
}

prepare control "$CONTROL_COMMIT"
prepare compact "$COMPACT_COMMIT"

set +x; set -a; source /etc/team-aurora/.env; set +a
[ -n "${CLIMATEGPT_TEAM_A_KEY:-}" ] || fail "Team A key not loaded"

for side in control compact; do
  (cd "$OUT/wt-$side" && "$PY" -m scripts.integration.climategpt_mcp_nl --mode mcp \
    --bank "$BANK" --only B024 --repeats "$REPEATS" --pause "$PAUSE" \
    --timeout "$TIMEOUT" --max-requests "$MAX_REQUESTS" --continue-on-client-error \
    --out "$OUT/b024-$side-10x.json" --steps-out "$OUT/b024-$side-10x-steps.json") \
    || echo "runner exited non-zero for $side; check $OUT/b024-$side-10x.json" >&2
done

(cd "$HERE" && "$PY" -m scripts.evaluation.compare_stop_loop \
  "$OUT/b024-control-10x.json" "$OUT/b024-compact-10x.json" \
  --repeats "$REPEATS" --out "$OUT/b024-10v10-comparison.json")
echo "comparison exit code $? (0 no regression, 1 regression, 2 invalid)"
