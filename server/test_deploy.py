import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import deploy

class DeployTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.base = base
        releases = base / "releases"
        releases.mkdir()
        self.old = releases / ("a" * 40)
        self.new = releases / ("b" * 40)
        for path, version in ((self.old,"0.3.0"),(self.new,"0.3.1")):
            path.mkdir()
            (path/"version.json").write_text(json.dumps({"version":version}))
            (path/"index.html").write_text("const APP_VERSION='"+version+"';")
        self.current = base / "current"
        self.current.symlink_to(self.old)
        self.patches = patch.multiple(deploy, BASE=base, RELEASES=releases,
            CURRENT=self.current, JOURNAL=base/"pending-deploy.json",
            REJECTED=base/"rejected-commit")
        self.patches.start()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.patches.stop)

    def test_version_order(self):
        self.assertLess(deploy.version(self.old),deploy.version(self.new))
        (self.new/"version.json").write_text('{"version":"latest"}')
        with self.assertRaises(ValueError):
            deploy.version(self.new)

    def test_activation_and_recovery(self):
        deploy.durable_replace(deploy.JOURNAL,json.dumps({"previous":str(self.old),"candidate":self.new.name}))
        deploy.activate(self.new)
        self.assertEqual(self.current.resolve(),self.new)
        with patch.object(deploy,"restart"),patch.object(deploy,"health",return_value=True):
            deploy.rollback()
        self.assertEqual(self.current.resolve(),self.old)
        self.assertFalse(deploy.JOURNAL.exists())
        self.assertEqual(deploy.REJECTED.read_text().strip(),self.new.name)

    def test_candidate_health_failure_rolls_back(self):
        with patch.object(deploy,"fetch_candidate",return_value=self.new.name), \
             patch.object(deploy,"extract_candidate",return_value=self.new), \
             patch.object(deploy,"validate"),patch.object(deploy,"restart"), \
             patch.object(deploy,"health",side_effect=[False,True]):
            with self.assertRaises(RuntimeError):
                deploy.deploy()
        self.assertEqual(self.current.resolve(),self.old)
        self.assertEqual(deploy.REJECTED.read_text().strip(),self.new.name)

    def test_validation_failure_never_activates(self):
        with patch.object(deploy,"fetch_candidate",return_value=self.new.name), \
             patch.object(deploy,"extract_candidate",return_value=self.new), \
             patch.object(deploy,"validate",side_effect=ValueError("test failure")), \
             patch.object(deploy,"restart") as restart:
            with self.assertRaises(ValueError):
                deploy.deploy()
        restart.assert_not_called()
        self.assertEqual(self.current.resolve(),self.old)

    def test_successful_deploy(self):
        with patch.object(deploy,"fetch_candidate",return_value=self.new.name), \
             patch.object(deploy,"extract_candidate",return_value=self.new), \
             patch.object(deploy,"validate"),patch.object(deploy,"restart"), \
             patch.object(deploy,"health",return_value=True):
            deploy.deploy()
        self.assertEqual(self.current.resolve(),self.new)
        self.assertFalse(deploy.JOURNAL.exists())

    def test_same_version_is_not_activated(self):
        (self.new/"version.json").write_text('{"version":"0.3.0"}')
        with patch.object(deploy,"fetch_candidate",return_value=self.new.name), \
             patch.object(deploy,"extract_candidate",return_value=self.new), \
             patch.object(deploy,"validate") as validate:
            deploy.deploy()
        validate.assert_not_called()
        self.assertEqual(self.current.resolve(),self.old)

if __name__ == "__main__":
    unittest.main()
