"""Run under xvfb-run on a Linux runner, never open a desktop by default."""

import os
import unittest
from unittest.mock import patch


@unittest.skipUnless(os.environ.get("NXPNFC_HEADLESS_TEST") == "1", "requires virtual display")
class GuiTest(unittest.TestCase):
    def test_background(self):
        import time
        import tkinter as tk
        from tkinter import ttk

        from nxpnfc.gui import run

        window = tk.Tk()
        ticks = []
        menu_states = []

        def worker(args, stop):
            time.sleep(0.4)
            return 0

        def exercise():
            buttons = [
                w
                for frame in window.winfo_children()
                for w in frame.winfo_children()
                if isinstance(w, ttk.Button)
            ]
            download = next(w for w in buttons if w.cget("text") == "Download")
            controls = [w for frame in window.winfo_children() for w in frame.winfo_children()]
            advanced = next(w for w in controls if isinstance(w, ttk.Menubutton))
            menu = window.nametowidget(str(advanced.cget("menu")))
            toggle = next(w for w in controls if isinstance(w, ttk.Checkbutton))
            for _ in range(2):
                menu_states.append(
                    [
                        menu.entrycget(i, "label")
                        for i in range(menu.index("end") + 1)
                        if menu.type(i) != "separator"
                    ]
                )
                toggle.invoke()
            download.invoke()
            window.after(60, lambda: ticks.append(download.instate(["disabled"])))
            window.after(800, lambda: ticks.append(download.instate(["!disabled"])))

        window.after(40, exercise)
        window.after(1200, window.destroy)
        with (
            patch("nxpnfc.gui.tk.Tk", return_value=window),
            patch("nxpnfc.__main__.main", worker),
            patch("pathlib.Path.write_text"),
        ):
            run()
        self.assertEqual(ticks, [True, True])
        self.assertEqual([len(items) for items in menu_states], [6, 6])
        self.assertEqual([items[0] for items in menu_states], ["Set ref…", "Sync branches"])


class SummaryTest(unittest.TestCase):
    def test_missing_before_download(self):
        from nxpnfc.gui import result_summary

        rows = {"repo": {"error": "missing", "missing": True}}
        self.assertEqual(result_summary("status", rows), "0 OK · 1 not downloaded")
        self.assertIn("1 failed", result_summary("download", rows))

    def test_skipped(self):
        from nxpnfc.gui import result_summary

        self.assertEqual(
            result_summary("download", {"a": {"skipped": True}, "b": {"result": "sha"}}),
            "1 OK · 1 skipped",
        )


class FolderTest(unittest.TestCase):
    def test_destination(self):
        from pathlib import Path

        from nxpnfc.gui import destination, open_folder

        self.assertEqual(destination("~/source"), Path.home() / "source")
        self.assertEqual(destination("source"), Path.cwd() / "source")
        with self.assertRaises(ValueError):
            open_folder("")

    def test_native_open(self):
        from pathlib import Path

        from nxpnfc.gui import open_folder

        with patch("sys.platform", "darwin"), patch("subprocess.Popen") as launch:
            open_folder(".")
            launch.assert_called_once_with(["open", str(Path.cwd())])
