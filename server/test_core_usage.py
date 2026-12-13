"""Offline checks of the installed collector contract; no credentials or network."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import MagicMock, patch

SCRIPT = Path(__file__).with_name("forge-usage.py")


class CoreUsageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.cfg = self.home / ".config/shopbrain/usage.json"
        self.cfg.parent.mkdir(parents=True)
        self.cfg.write_text(json.dumps({
            "origin": "https://unused.invalid",
            "codex": "/usr/local/bin/forge-codex",
            "key": "a" * 64
        }))
        self.cfg.chmod(0o600)
        self.sample = {"fiveHour": {"remaining": 50, "reset": 1900000000},
                       "weekly": {"remaining": 62, "reset": 1900500000}}

    def run_collector(self):
        with patch("sys.path", list(__import__("sys").path)), \
             patch("pathlib.Path.home", return_value=self.home), \
             patch("publish_usage.read_windows", return_value=self.sample) as read, \
             patch("urllib.request.build_opener") as opener:
            opener.return_value.open.return_value.__enter__.return_value.status = 200
            runpy.run_path(str(SCRIPT))
            read.assert_called_once_with("/usr/local/bin/forge-codex")
            req = opener.return_value.open.call_args.args[0]
            self.assertEqual(req.full_url, "http://127.0.0.1:8765/api/system/codex")
            self.assertEqual(req.get_header("Authorization"), "Bearer " + "a" * 64)
            self.assertEqual(json.loads(req.data), self.sample)
            self.assertEqual(opener.return_value.open.call_args.kwargs["timeout"], 15)

    def test_local_upload(self):
        self.run_collector()

    def test_reject_public_config(self):
        self.cfg.chmod(0o644)
        with self.assertRaises(PermissionError):
            self.run_collector()

    def test_reject_symlink_config(self):
        actual = self.cfg.with_name("actual.json")
        self.cfg.rename(actual)
        self.cfg.symlink_to(actual)
        with self.assertRaises(PermissionError):
            self.run_collector()
