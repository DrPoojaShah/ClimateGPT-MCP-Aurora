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
    def path(
        self,
        content="GITHUB_TOKEN=fixture-secret\nCI_EXPECTED_LOGIN=team-ci\n",
        mode=0o600,
        uid=0,
    ):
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

    def test_installed_file_keeps_every_required_value(self):
        values = module.validate(self.path())
        image = "sha256:" + "a" * 64
        rendered = module.render_installed(values, image)
        # The installer's output must itself pass the preflight the next deploy runs.
        installed = module.validate(self.path(rendered))
        self.assertEqual(installed["CI_EXPECTED_LOGIN"], "team-ci")
        self.assertEqual(installed["GITHUB_TOKEN"], "fixture-secret")
        self.assertEqual(installed["CI_IMAGE"], image)
        for bad in ["", "latest", "sha256:a b", "sha256:", "sha256:" + "A" * 64]:
            with self.subTest(image=bad), self.assertRaises(ValueError):
                module.render_installed(values, bad)

    def test_installer_writes_through_render_installed(self):
        script = (
            Path(__file__).resolve().parents[2] / "scripts/ci/install.sh"
        ).read_text()
        self.assertIn("validate_env.render_installed(values", script)
        self.assertNotIn("'GITHUB_TOKEN=' + token", script)

    def test_invalid_and_duplicate_credentials(self):
        for content in [
            "",
            "GITHUB_TOKEN=",
            "GITHUB_TOKEN='bad token'",
            "GITHUB_TOKEN=a\nGITHUB_TOKEN=b",
            "not-an-assignment",
            "GITHUB_TOKEN=fixture-secret",
            "GITHUB_TOKEN=fixture-secret\nCI_EXPECTED_LOGIN=",
            "GITHUB_TOKEN=fixture-secret\nCI_EXPECTED_LOGIN='two words'",
        ]:
            with self.subTest(content=content), self.assertRaises(ValueError):
                module.validate(self.path(content))
