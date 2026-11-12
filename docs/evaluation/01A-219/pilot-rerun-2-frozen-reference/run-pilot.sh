#!/bin/bash
set -u
cd ~/219-frozen-wt
set +x; set -a; source /etc/team-aurora/.env; set +a
export NASA_POWER_STORE=/srv/team-aurora/data/nasa_power_sprint3
unset NASA_POWER_INDEX NASA_POWER_RESULT_CACHE
O=~/219-out/rerun2
C="python -m scripts.integration.climategpt_mcp_nl --set pilot --mode mcp --repeats 1 --pause 0 --timeout 90 --max-requests 120 --out pilot-rerun-2-frozen-2026-11-03-vm.json --steps-out pilot-rerun-2-frozen-2026-11-03-vm-steps.json"
{ echo "started_utc=$(date -u +%FT%TZ)"; echo "commit=$(git rev-parse HEAD)"; echo "tracked_clean=$(git status --porcelain --untracked-files=no | wc -l)"
  echo "store_pointer_sha256=$(sha256sum $NASA_POWER_STORE/current.json | cut -d" " -f1)"; grep -E "dataset_version|\"sha256\"" $NASA_POWER_STORE/current.json
  echo "runner_sha256=$(sha256sum scripts/integration/climategpt_mcp_nl.py | cut -d" " -f1)"
  echo "server_sha256=$(cat src/mcp/*.py | sha256sum | cut -d" " -f1)"
  echo "python=$(~/venv-full/bin/python -V)"
  echo "frozen code: no NASA index or result cache exists (old reader); --pause 0 is the frozen equivalent of --no-pause"
  echo "cmd=$C"; } > $O/pilot-settings.txt
~/venv-full/bin/python -m scripts.integration.climategpt_mcp_nl --set pilot --mode mcp --repeats 1 --pause 0 --timeout 90 --max-requests 120 --out $O/pilot-rerun-2-frozen-2026-11-03-vm.json --steps-out $O/pilot-rerun-2-frozen-2026-11-03-vm-steps.json > $O/pilot-rerun.log 2>&1
echo "exit=$? finished_utc=$(date -u +%FT%TZ)" >> $O/pilot-settings.txt
