import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from nxpnfc.__main__ import main
from nxpnfc.core import CATALOG, git, manifest, update


class CatalogTest(unittest.TestCase):
    def test_history(self):
        for filename, version in [
            ("default.xml", "13.09.00"),
            ("12.0D.xml", "12.0D.00"),
        ]:
            tree = ET.parse(filename)
            default = tree.find("default").get("revision")
            self.assertEqual(
                {p.get("name"): p.get("revision", default) for p in tree.findall("project")},
                {n: p["ref"] for n, p in CATALOG[version].items()},
            )

    def test_export(self):
        profile = CATALOG["17.07.00"]
        self.assertEqual(len(profile), 13)
        self.assertEqual(Path("manifests/17.07.00.xml").read_text(), manifest(profile))
        for p in ET.fromstring(manifest(profile)).findall("project"):
            self.assertRegex(p.get("revision"), "^[a-f0-9]{40}$")

    def test_bad_input(self):
        for args in [
            ["--release", "bad"],
            ["--release", "17.07.00", "--repos", "../bad"],
            ["--release", "13.09.00", "--latest"],
        ]:
            with self.assertRaises(SystemExit) as error:
                main(["download"] + args)
            self.assertEqual(error.exception.code, 2)


class CheckoutTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.repo = self.base / "origin"
        self.repo.mkdir()
        git(self.repo, "init", "-b", "main")
        self.commit(self.repo)
        self.item = dict(
            ref="refs/heads/main",
            latest="refs/heads/main",
            sha=git(self.repo, "rev-parse", "HEAD"),
        )
        mock = patch("nxpnfc.core.url", return_value=self.repo.as_uri())
        mock.start()
        self.addCleanup(mock.stop)

    def commit(self, path):
        git(
            path,
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.org",
            "commit",
            "--allow-empty",
            "-m",
            path.name,
        )

    def test_pin(self):
        self.commit(self.repo)
        for action in ("download", "download", "verify"):
            self.assertEqual(update(self.base, "pin", self.item, action), self.item["sha"])

    def test_latest(self):
        def run(action):
            return update(self.base, "live", self.item, action, True)

        run("download")
        self.commit(self.repo)
        self.assertEqual(run("sync"), git(self.repo, "rev-parse", "HEAD"))
        path = self.base / "live"
        self.commit(path)
        self.commit(self.repo)
        before = git(path, "rev-parse", "HEAD")
        with self.assertRaises(subprocess.CalledProcessError):
            run("sync")
        self.assertEqual(before, git(path, "rev-parse", "HEAD"))
        (path / "keep").write_text("local")
        with self.assertRaises(ValueError):
            run("sync")
