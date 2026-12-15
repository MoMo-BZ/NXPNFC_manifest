import json
import tempfile
import threading
import unittest
from pathlib import Path

from nxpnfc.core import CATALOG, manifest
from nxpnfc.profiles import diff, load, lock, revision
from nxpnfc.runner import batch


class Profiles(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "profile"
            for v, items in CATALOG.items():
                data = lock(v, items)
                f.write_text(json.dumps(data))
                self.assertFalse(diff(items, load(f)[1]))
                f.write_text(manifest(items))
                self.assertEqual(manifest(items), manifest(load(f)[1]))
                data["projects"][0]["path"] = "../outside"
                f.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    load(f)

    def test_invalid(self):
        for r in ["--config", "refs/heads/a..b", "refs/tags/../evil", "abcdef", None]:
            with self.assertRaises(ValueError):
                revision(r)
        for f in ["default.xml", "12.0D.xml"]:
            self.assertTrue(load(f)[1])

    def test_retry(self):
        calls = []

        def work(n, i):
            calls.append(n)
            if n == "bad" or calls.count(n) < 2:
                raise ConnectionError("offline")
            return n

        result = batch(dict(ok=1, bad=2), work, 2, 1)
        self.assertEqual(result["ok"]["result"], "ok")
        self.assertIn("error", result["bad"])

    def test_cancel(self):
        stop = threading.Event()
        stop.set()
        self.assertTrue(
            all(
                x.get("error") == "cancelled"
                for x in batch(dict(a=1, b=2), None, stop=stop).values()
            )
        )


class Network(unittest.TestCase):
    @unittest.skipIf(__import__("os").name == "nt", "POSIX helper")
    def test_interrupt(self):
        import os
        from unittest.mock import patch

        from nxpnfc.runner import git

        with tempfile.TemporaryDirectory() as d:
            command = Path(d) / "git"
            command.write_text("#!/bin/sh\nsleep 15\n")
            command.chmod(0o700)

            def worker(n, i):
                return git(".", "fetch", "origin")

            with patch.dict(os.environ, PATH=d + os.pathsep + os.environ["PATH"]):
                event = threading.Event()
                timer = threading.Timer(0.3, event.set)
                timer.start()
                result = batch(dict(a=1, b=2), worker, stop=event)
                timer.join()
                self.assertEqual(result["a"]["error"], "cancelled")
                self.assertEqual(
                    batch({"n": 1}, worker, retries=0, timeout=1)["n"]["error"], "Git timeout"
                )
