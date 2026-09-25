"""Credential preflight rejects unsafe inputs without logging their contents."""

import importlib.util
from pathlib import Path
import stat
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

SPEC = importlib.util.spec_from_file_location(
    "validate_env", Path(__file__).resolve().parents[2] / "scripts/ci/validate_env.py"
)
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class CredentialPreflightTests(unittest.TestCase):
    def path(self, content="GITHUB_TOKEN=fixture-secret\n", mode=0o600, uid=0):
        path = Mock()
        path.lstat.return_value = SimpleNamespace(
            st_mode=stat.S_IFREG | mode, st_uid=uid
        )
        path.read_text.return_value = content
        return path

    def test_private_root_owned_file(self):
        module.validate(self.path())

    def test_reject_unsafe_permissions_owner_and_symlink(self):
        for mode, uid in [(0o644, 0), (0o600, 1000)]:
            with self.subTest(mode=mode, uid=uid), self.assertRaises(ValueError):
                module.validate(self.path(mode=mode, uid=uid))
        path = self.path()
        path.lstat.return_value.st_mode = stat.S_IFLNK | 0o600
        with self.assertRaises(ValueError):
            module.validate(path)
        path.read_text.assert_not_called()

    def test_invalid_and_duplicate_credentials(self):
        for content in [
            "",
            "GITHUB_TOKEN=",
            "GITHUB_TOKEN='bad token'",
            "GITHUB_TOKEN=a\nGITHUB_TOKEN=b",
            "not-an-assignment",
        ]:
            with self.subTest(content=content), self.assertRaises(ValueError):
                module.validate(self.path(content))
