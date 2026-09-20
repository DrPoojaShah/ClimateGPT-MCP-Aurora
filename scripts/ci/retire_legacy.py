#!/usr/bin/env python3
"""Run once for a retired CI workdir, after the new controller is validated.

Removes credential-bearing Git remotes and legacy token files. Never prints them.
Retains historical logs, redacting the known legacy token if present.
"""

import configparser
from pathlib import Path
import shlex
import sys

root = Path(sys.argv[1]).resolve()
if root.name != "team-aurora-ci" or root.parent.name != "share":
    raise SystemExit("expected legacy ~/.local/share/team-aurora-ci directory")
tokens = []
tokenfile = root / "token"
if tokenfile.exists():
    tokens.append(tokenfile.read_text().strip())
envfile = root / "env"
if envfile.exists():
    for line in envfile.read_text().splitlines():
        if line.startswith("GITHUB_TOKEN="):
            tokens.append(shlex.split(line)[0].split("=", 1)[1])
config = root / "repo/.git/config"
if config.exists():
    parsed = configparser.ConfigParser(interpolation=None)
    parsed.read(config)
    for section in parsed.sections():
        if section.startswith("remote ") and parsed.has_option(section, "url"):
            from urllib.parse import urlsplit, urlunsplit

            parts = urlsplit(parsed.get(section, "url"))
            if parts.password:
                tokens.append(parts.password)
                parsed.set(
                    section,
                    "url",
                    urlunsplit(
                        (
                            parts.scheme,
                            parts.hostname,
                            parts.path,
                            parts.query,
                            parts.fragment,
                        )
                    ),
                )
    with config.open("w") as out:
        parsed.write(out)
    config.chmod(0o600)
for pattern in ("logs/*.log", "*.log", "*.err"):
    for path in root.glob(pattern):
        content = path.read_text(errors="replace")
        cleaned = content
        for token in tokens:
            if token:
                cleaned = cleaned.replace(token, "[REDACTED]")
        if cleaned != content:
            path.write_text(cleaned)
for path in (tokenfile, envfile):
    path.unlink(missing_ok=True)
oldscript = root / "ci_status.py"
if oldscript.exists():
    oldscript.write_text(
        'raise SystemExit("Legacy CI retired; use /opt/team-aurora-ci on the PC")\n'
    )
print("Legacy credentials removed and runner disabled:", root)
