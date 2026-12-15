import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nxpnfc.discovery import SOURCES, evidence, key, scan, updates


class Discovery(unittest.TestCase):
    def test_chip_and_peel(self):
        a = "refs/tags/NFC_AR_00_777_17.07.00_OpnSrc"
        b = a.replace("17.07", "18.0A")
        rows = {SOURCES[0]: {"result": f"commit {a}^{{}}\ntag {a}\nnew {b}\nx refs/heads/main"}}
        self.assertEqual(updates(rows), [b, a])
        self.assertEqual(updates(rows, "16"), [b])
        self.assertEqual(evidence(rows)[a][SOURCES[0]]["sha"], "commit")
        known = a.replace("777", "7E800")
        self.assertFalse(evidence({"legacy": {"result": "x " + known}}))
        self.assertGreater(key("17.10.00"), key("17.0F.00"))

    @patch("nxpnfc.discovery.publications", lambda timeout: {})
    @patch("nxpnfc.discovery.batch")
    def test_cache(self, batch):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "refs"
            p.write_text("broken")
            batch.return_value = {n: {"result": "x refs/heads/master"} for n in SOURCES}
            live = scan(p)
            self.assertEqual(scan(p)[0], "Cached")
            batch.assert_called_once()
            batch.return_value = {n: {"error": "offline"} for n in SOURCES}
            fallback = scan(p, True)
            self.assertIn("fallback", fallback[0])
            self.assertEqual(fallback[2], live[2])
