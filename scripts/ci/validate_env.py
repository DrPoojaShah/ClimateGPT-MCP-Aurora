"""Check explicitly provisioned controller credentials without displaying them."""

import os
from pathlib import Path
import shlex
import stat
import sys


def validate(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o077:
        raise ValueError("Credential file must be root-owned, regular and private")
    values = {}
    for line in path.read_text().splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            for assignment in shlex.split(line):
                key, value = assignment.split("=", 1)
                if key in values:
                    raise ValueError("Duplicate environment key")
                values[key] = value
    token = values.get("GITHUB_TOKEN", "")
    if not token or any(c.isspace() for c in token) or "\x00" in token:
        raise ValueError("Missing or invalid GITHUB_TOKEN")


if __name__ == "__main__":
    try:
        if os.geteuid() != 0:
            raise ValueError("Root required")
        validate(Path(sys.argv[1]))
    except (OSError, ValueError, IndexError):
        sys.exit(
            "Provision /etc/team-aurora-ci/env as a root-owned regular file "
            "with mode 0600 and a valid GITHUB_TOKEN before installing. "
            "No services were changed."
        )
