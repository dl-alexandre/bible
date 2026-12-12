"""Exercise deployment using tiny generated fixtures outside the live document root."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import deploy_local


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve()
        scripts = self.project / "scripts"
        scripts.mkdir()
        for name in ("deploy-local.sh", "deploy_local.py", "check_features.py"):
            shutil.copy(deploy_local.PROJECT / "scripts" / name, scripts)
        build = scripts / "build.sh"
        build.write_text('#!/bin/sh\nset -eu\ntouch built\nmkdir -p "$OUT_DIR"\n'
                         'cp -R fixture "$OUT_DIR/bible"\n')
        build.chmod(0o755)
        self.site = self.project / "fixture"
        self.live = self.project / "public" / "bible"
        self.previous = self.live.with_name(".bible.previous")
        (self.site / "static").mkdir(parents=True)
        (self.site / "static/search-worker.js").write_text("worker")
        (self.site / "sw.js").write_text("sw")
        (self.site / "index.html").write_text("search-input search-version static/search.js static/study.html")
        versions = ["kjv", "asv", "bsb", "web"]
        (self.site / "manifest.json").write_text(json.dumps({"available_versions": versions}))
        for version in versions:
            chapter = self.site / version / "Genesis"
            chapter.mkdir(parents=True)
            (chapter / "1.html").write_text("comparison-panel bookmark-button verse-note clear-offline")
            (chapter / "1.json").write_text("{}")
            (self.site / f"search-index-{version}.json").write_text("[]")

    def run_script(self, *args, root=None, success=True):
        out = self.project / "out"
        if out.exists():
            shutil.rmtree(out)
        env = dict(os.environ, LOCAL_ROOT=str(root or self.live), OUT_DIR=str(out))
        result = subprocess.run(["scripts/deploy-local.sh", *args], cwd=self.project,
                                env=env, text=True, capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)

    def test_unsafe_destinations_are_rejected_before_build(self):
        self.live.mkdir(parents=True)
        sentinel = self.live / "unrelated"
        sentinel.write_text("keep")
        alias = self.project / "alias"
        alias.symlink_to(self.live)
        for dest in ("/", self.project, self.live, alias, "relative", self.project / "out/bible"):
            with self.subTest(dest=dest):
                self.run_script(root=dest, success=False)
                self.assertFalse((self.project / "built").exists())
                self.assertEqual(sentinel.read_text(), "keep")

    def test_repeated_deploy_and_rollback(self):
        self.live.mkdir(parents=True)
        self.run_script("--rollback", success=False)
        for release in ("first", "second", "third"):
            (self.site / "sw.js").write_text(release)
            self.run_script()
            self.assertEqual((self.live / "sw.js").read_text(), release)
        self.run_script("--rollback")
        self.assertEqual((self.live / "sw.js").read_text(), "second")
        self.assertEqual((self.previous / "sw.js").read_text(), "third")

    def test_bad_build_keeps_live_site(self):
        self.run_script()
        (self.site / "index.html").write_text("missing features")
        self.run_script(success=False)
        self.assertIn("search-input", (self.live / "index.html").read_text())
        self.assertFalse(self.previous.exists())

    def test_failed_rename_restores_both_sites(self):
        self.live.parent.mkdir()
        for target in (self.live, self.previous):
            target.mkdir()
            (target / "id").write_text(target.name)
        work = self.project / "stage"
        work.mkdir()
        with self.assertRaises(FileNotFoundError):
            deploy_local.publish(self.live, self.previous, work)
        for target in (self.live, self.previous):
            self.assertEqual((target / "id").read_text(), target.name)


if __name__ == "__main__":
    unittest.main()
