#!/usr/bin/python3
"""Git-only bridge; never copied into job images or repositories."""

import os
import sys

print("x-access-token" if "Username" in sys.argv[1] else os.environ["GITHUB_TOKEN"])
