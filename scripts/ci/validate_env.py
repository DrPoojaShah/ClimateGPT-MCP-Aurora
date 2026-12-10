"""Check explicitly provisioned controller credentials without displaying them."""

import os
from pathlib import Path
import re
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
    login = values.get("CI_EXPECTED_LOGIN", "")
    if not login or any(c.isspace() for c in login) or "\x00" in login:
        raise ValueError("Missing or invalid CI_EXPECTED_LOGIN")
    return values


def render_installed(values, image):
    """Return the env file the installer writes: the credentials it validated
    plus the reviewed image. Nothing the controller needs may be dropped."""
    # Same contract as the controller (scripts/ci_status.py).
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        raise ValueError("Invalid CI image id")
    return (
        f"GITHUB_TOKEN={values['GITHUB_TOKEN']}\n"
        f"CI_EXPECTED_LOGIN={values['CI_EXPECTED_LOGIN']}\n"
        f"CI_IMAGE={image}\n"
    )


if __name__ == "__main__":
    try:
        if os.geteuid() != 0:
            raise ValueError("Root required")
        validate(Path(sys.argv[1]))
    except (OSError, ValueError, IndexError):
        sys.exit(
            "Provision /etc/team-aurora-ci/env as a root-owned regular file "
            "with mode 0600, a valid GITHUB_TOKEN and CI_EXPECTED_LOGIN "
            "(the GitHub login the token belongs to) before installing. "
            "No services were changed."
        )
