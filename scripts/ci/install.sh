#!/bin/bash
# Run via sudo on an Ubuntu CI host from a reviewed staging copy. Never from PR code.
set -euo pipefail
if [ "$(id -u)" -ne 0 ]; then
    echo 'Run this reviewed installer as root.' >&2
    exit 1
fi
# Provision this root-only file explicitly on new hosts. Never search a user's home.
python3 "$(dirname "$0")/validate_env.py" /etc/team-aurora-ci/env
ci_source=$(cd "$(dirname "$0")/.." && pwd)
ci_image=$(docker image inspect team-aurora-ci:isolated-v2 --format '{{.Id}}')
case "$ci_image" in sha256:*) ;; *) exit 1 ;; esac
# Fresh hosts have no timer yet. Other systemctl failures must remain fatal.
if [ "$(systemctl show team-aurora-ci.timer -p LoadState --value)" != "not-found" ]; then
    systemctl stop team-aurora-ci.timer
fi
if systemctl is-active --quiet team-aurora-ci.service; then
    echo 'A CI job is active; let it finish before deploying.' >&2
    exit 1
fi
id aurora-ci >/dev/null 2>&1 || useradd --system --user-group --home-dir /var/lib/team-aurora-ci --shell /usr/sbin/nologin aurora-ci
install -d -m 700 /etc/team-aurora-ci
install -d -m 700 -o aurora-ci -g aurora-ci /var/lib/team-aurora-ci /var/lib/team-aurora-ci/logs
ci_release=$(date -u +%Y%m%dT%H%M%SZ)
ci_dest=/opt/team-aurora-ci-releases/$ci_release
install -d -m 755 "$ci_dest/ci"
install -m 644 "$ci_source/ci_status.py" "$ci_dest/ci_status.py"
install -m 644 "$ci_source"/ci/*.{py,txt,service,timer} "$ci_dest/ci/"
install -m 755 "$ci_source/ci/askpass.py" "$ci_source/ci/cleanup.sh" "$ci_dest/ci/"
install -m 644 "$ci_source/ci/README.md" "$ci_source/ci/VM-MIGRATION.md" "$ci_source/ci/VM-EVIDENCE.md" "$ci_source/ci/Dockerfile" "$ci_dest/ci/"
CI_INSTALL_IMAGE="$ci_image" CI_INSTALL_DEST="$ci_dest" python3 - <<'PY'
import hashlib
import json
import os
from pathlib import Path
root = Path(os.environ['CI_INSTALL_DEST'])
manifest = {'image': os.environ['CI_INSTALL_IMAGE'], 'files': {}}
for file in sorted(root.rglob('*')):
    if file.is_file():
        manifest['files'][str(file.relative_to(root))] = hashlib.sha256(file.read_bytes()).hexdigest()
(root / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
PY
CI_INSTALL_IMAGE="$ci_image" python3 - <<'PY'
import os
from pathlib import Path
import shlex
os.umask(0o077)
target = Path('/etc/team-aurora-ci/env')
source = target
values = {}
for line in source.read_text().splitlines():
    if line.strip() and not line.lstrip().startswith('#'):
        for assignment in shlex.split(line):
            key, value = assignment.split('=', 1)
            values[key] = value
token = values['GITHUB_TOKEN']
assert token and '\n' not in token and ' ' not in token
temporary = target.with_suffix('.new')
temporary.write_text('GITHUB_TOKEN=' + token + '\nCI_IMAGE=' + os.environ['CI_INSTALL_IMAGE'] + '\n')
temporary.chmod(0o600)
temporary.replace(target)
PY
ln -s "$ci_dest" /opt/team-aurora-ci.next
mv -Tf /opt/team-aurora-ci.next /opt/team-aurora-ci
install -m 644 "$ci_source/ci/team-aurora-ci.service" "$ci_source/ci/team-aurora-ci.timer" /etc/systemd/system/
systemctl daemon-reload
systemd-analyze verify /etc/systemd/system/team-aurora-ci.service /etc/systemd/system/team-aurora-ci.timer
echo "Installed reviewed release $ci_release with image $ci_image. Timer remains paused until validation."
