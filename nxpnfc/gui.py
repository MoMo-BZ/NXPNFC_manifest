import io
import json
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

from .core import CATALOG
from .discovery import evidence, key, scan, updates
from .profiles import revision


def category(n):
    if n == "NXPAndroidDTA":
        return "DTA"
    if n.startswith("nfc-"):
        return "Firmware"
    if "Driver" in n:
        return "Driver"
    if "hidlimpl" in n:
        return "HAL"
    if n.endswith(("docs", "Reference")):
        return "Docs"
    return "Platform"


def destination(value):
    if not value.strip():
        raise ValueError("Choose a download directory first.")
    return Path(value).expanduser().absolute()


def open_folder(value):
    path = destination(value)
    if not path.is_dir():
        raise ValueError("Directory not found. Choose an existing folder or download first.")
    if sys.platform == "win32":
        os.startfile(str(path))
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])


def result_summary(action, rows):
    missing = (
        sum(bool(r.get("missing")) for r in rows.values())
        if action in ("status", "verify")
        else 0
    )
    skipped = sum(bool(r.get("skipped")) for r in rows.values())
    errors = sum("error" in r for r in rows.values())
    parts = [f"{len(rows) - errors - skipped} OK"]
    if skipped:
        parts.append(f"{skipped} skipped")
    if missing:
        parts.append(f"{missing} not downloaded")
    if errors > missing:
        parts.append(f"{errors - missing} failed · see Advanced → Show log")
    return " · ".join(parts)


def run():
    from .__main__ import main

    root = tk.Tk()
    root.title("NXP NFC · Middleware")
    root.geometry("980x600")

    def row():
        frame = ttk.Frame(root, padding=5)
        frame.pack(fill="x")
        return frame

    def button(frame, label, fn):
        b = ttk.Button(frame, text=label, command=fn)
        b.pack(side="left")
        return b

    def combo(frame, values, width):
        widget = ttk.Combobox(frame, values=values, width=width, state="readonly")
        widget.current(0)
        widget.pack(side="left", padx=4)
        return widget

    top = row()
    versions = sorted(CATALOG, key=key, reverse=True)
    ttk.Label(top, text="Android").pack(side="left")
    android = combo(top, list(dict.fromkeys(v[:2] for v in versions)), 4)
    ttk.Label(top, text="MW Release").pack(side="left")
    release = combo(top, [v for v in versions if v.startswith(android.get())], 12)
    mode = tk.StringVar(value="Latest Release")
    tracking = ttk.Checkbutton(
        top,
        text="Follow branches",
        variable=mode,
        onvalue="Latest Branch",
        offvalue="Latest Release",
        command=lambda: refresh(),
    )
    reset = ttk.Button(
        top, text="Back to release", command=lambda: (mode.set("Latest Release"), refresh())
    )
    history = Path.home() / ".nxpnfc-recent.json"
    try:
        recent = json.loads(history.read_text())
        if not isinstance(recent, list) or not all(isinstance(x, str) for x in recent):
            recent = []
        recent = [x for x in recent if Path(x).is_absolute()]
    except (OSError, ValueError):
        recent = []
    discovery = tk.StringVar(value="Checking upstream…")
    checking = False
    dates = {}
    upstream = {}

    def show_candidates():
        if not upstream:
            return
        tags = updates(upstream, android.get())
        groups = evidence(upstream)
        lines = []
        for ref in tags:
            tag = ref.removeprefix("refs/tags/")
            lines.append(
                tag
                + " · "
                + ", ".join(sorted(groups[ref]))
                + " · "
                + (dates.get(tag) or "date unknown")
            )
        candidate_row.pack_forget()
        if lines:
            candidates.configure(values=lines)
            candidates.current(0)
            candidate_row.pack(fill="x", before=table)
        discovery.set(scan_summary[0] + (f" · {len(lines)} unverified" if lines else ""))

    scan_summary = [""]

    def check_remote(force=True):
        nonlocal checking
        if checking:
            return
        checking = True
        discovery.set("Checking upstream…")

        def fetch():
            try:
                state, stamp, rows = scan(Path.home() / ".nxpnfc-refs.json", force)
                summary = time.strftime("%Y-%m-%d %H:%M", time.localtime(stamp))
                events.put(("scan", (state + " · " + summary, rows)))
            except Exception as e:
                events.put(
                    ("scan", ("Refresh failed · using built-in profiles · " + str(e), {}))
                )

        threading.Thread(target=fetch, daemon=True).start()

    refresh_button = button(top, "Refresh", check_remote)
    candidate_row = ttk.Frame(root, padding=5)
    candidates = combo(candidate_row, [""], 85)
    info = row()
    ttk.Label(info, textvariable=discovery).pack(side="right")
    directory = row()
    ttk.Label(directory, text="Download directory").pack(side="left")
    dest = ttk.Combobox(directory, values=recent)
    dest.set(str(Path.home() / "NXPNFCMW_Repos"))
    dest.pack(side="left", expand=True, fill="x")
    button(directory, "Browse", lambda: dest.set(filedialog.askdirectory() or dest.get()))
    directory.pack_forget()
    advanced = ttk.Menubutton(top, text="Advanced")
    menu = tk.Menu(advanced, tearoff=False)
    advanced.configure(menu=menu)
    advanced.pack(side="right")
    shallow = tk.BooleanVar(value=True)

    label = tk.StringVar()
    ttk.Label(info, textvariable=label).pack(side="left")
    cols = [
        "✓",
        "Repository",
        "Category",
        "Revision",
        "Local SHA",
        "Target SHA",
        "Status",
        "Progress",
    ]
    table = ttk.Frame(root)
    table.pack(fill="both", expand=True, padx=8)
    tree = ttk.Treeview(table, columns=cols, show="headings", height=13)
    compact = ("✓", "Repository", "Revision", "Status", "Progress")
    details = tk.BooleanVar()

    def columns():
        tree.configure(displaycolumns=cols if details.get() else compact)
        if details.get():
            scroll.pack(fill="x", before=directory)
        else:
            scroll.pack_forget()

    for c, w in zip(cols, [38, 300, 90, 340, 110, 110, 120, 110]):
        tree.heading(c, text="Branch / Tag" if c == "Revision" else c, anchor="w")
        tree.column(c, width=w, minwidth=w if c != "✓" else 36, anchor="w", stretch=c != "✓")
    tree.configure(displaycolumns=compact)
    scroll = ttk.Scrollbar(root, orient="horizontal", command=tree.xview)

    def scroll_range(first, last):
        scroll.set(first, last)
        if float(first) > 0 or float(last) < 1:
            if not scroll.winfo_manager():
                scroll.pack(fill="x", before=directory)
        else:
            scroll.pack_forget()

    tree.configure(xscrollcommand=scroll_range)
    vertical = ttk.Scrollbar(table, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vertical.set)
    vertical.pack(side="right", fill="y")
    tree.pack(side="left", fill="both", expand=True)
    directory.pack(fill="x")
    actions = row()
    summary = tk.StringVar()
    ttk.Label(actions, textvariable=summary).pack(side="left")
    progress = ttk.Progressbar(root)
    log = ScrolledText(root, height=5)
    logs = tk.BooleanVar()

    def toggle_log():
        if logs.get():
            log.pack(fill="x", padx=8, pady=5)
        else:
            log.pack_forget()

    selected = set()
    overrides = {}
    events = queue.Queue()
    stop = threading.Event()
    profile = {}
    busy = False
    failed = set()

    def selection_status():
        summary.set(f"{len(selected)} of {len(profile)} repositories selected")
        download.configure(state="normal" if selected else "disabled")
        tree.heading("✓", text="☑" if len(selected) == len(profile) else "☐")

    def refresh(*_):
        nonlocal profile
        if busy:
            return
        profile = CATALOG[release.get()]
        if mode.get() == "Latest Branch" and not all("latest" in i for i in profile.values()):
            mode.set("Latest Release")
        tracking.pack_forget()
        reset.pack_forget()
        if all("latest" in i for i in profile.values()):
            tracking.pack(side="left", before=refresh_button)
        live = mode.get() == "Latest Branch"
        menu.entryconfigure(
            0,
            label="Sync branches" if live else "Set ref…",
            command=sync_branches if live else edit,
        )
        for n in tree.get_children():
            tree.delete(n)
        failed.clear()
        overrides.clear()
        selected.clear()
        selected.update(profile)
        for n, i in profile.items():
            live = mode.get() == "Latest Branch"
            tree.insert(
                "",
                "end",
                iid=n,
                values=(
                    "☑",
                    n,
                    category(n),
                    i["latest"] if live else i["ref"],
                    "",
                    "" if live else (i["sha"] or "")[:10],
                    "Ready",
                    "",
                ),
            )
        retry_button.pack_forget()
        selection_status()
        show_profile()

    def show_profile():
        live = mode.get() == "Latest Branch"
        note = "Pinned"
        if live:
            note = " · Dynamic branches · firmware follows master · not a release"
        elif mode.get() == "Custom":
            note = " · Custom · unverified"
        elif release.get().startswith("17"):
            note = "Pinned · Firmware tag · DTA snapshot"
        elif release.get()[:2] in ("12", "13"):
            note = " · Legacy · no separate firmware"
        if mode.get() == "Latest Release":
            tag = profile.get("NFC_NCIHAL_docs", {}).get("ref", "").removeprefix("refs/tags/")
            if dates.get(tag):
                note += " · Published " + dates[tag][:10]
        label.set(
            note.strip(" ·")
            + (" · Experimental" if release.get()[:2] in ("14", "15", "16") else "")
        )

    def choose(rows, value):
        if busy:
            return
        for n in rows:
            (selected.add if value else selected.discard)(n)
            tree.set(n, "✓", "☑" if value else "☐")

        selection_status()

    def click(e):
        n = tree.identify_row(e.y)
        if n and tree.identify_column(e.x) == "#1":
            choose([n], n not in selected)

    tree.bind("<Button-1>", click)

    def platform_changed(event):
        show_candidates()
        release.configure(values=[v for v in versions if v.startswith(android.get())])
        release.current(0)
        mode.set("Latest Release")
        refresh()

    android.bind("<<ComboboxSelected>>", platform_changed)
    release.bind("<<ComboboxSelected>>", lambda e: (mode.set("Latest Release"), refresh()))

    def edit():
        if busy:
            return
        if not tree.selection():
            return messagebox.showinfo("Set ref", "Highlight a repository row first.")
        r = simpledialog.askstring(
            "Custom", "Full refs/heads/…, refs/tags/… or SHA for highlighted rows"
        )
        if not r:
            return
        try:
            revision(r)
        except ValueError:
            return messagebox.showerror("Revision", "Invalid ref")
        if mode.get() == "Latest Branch":
            return messagebox.showinfo(
                "Custom", "Turn off Follow branches before editing a ref."
            )
        tracking.pack_forget()
        reset.pack(side="left", before=refresh_button)
        mode.set("Custom")
        label.set("Custom · unverified")
        for n in tree.selection():
            overrides[n] = r
            tree.set(n, "Revision", r)
            tree.set(n, "Target SHA", "")

    tree.heading(
        "✓",
        command=lambda: choose(
            tree.get_children(), not set(tree.get_children()).issubset(selected)
        ),
    )

    def browse_downloads():
        try:
            open_folder(dest.get())
        except (OSError, ValueError, RuntimeError) as exc:
            messagebox.showerror("Download directory", str(exc))

    def sync_branches():
        start("sync")

    menu.add_command(label="Set ref…", command=edit)
    menu.add_checkbutton(label="Shallow clone (depth 1)", variable=shallow)
    menu.add_separator()
    menu.add_command(label="Verify download", command=lambda: start("verify"))
    menu.add_command(label="Open download folder", command=browse_downloads)
    menu.add_separator()
    menu.add_checkbutton(label="Category and commit IDs", variable=details, command=columns)
    menu.add_checkbutton(label="Show log", variable=logs, command=toggle_log)

    class Stream:
        def write(self, s):
            if s.strip():
                events.put(("line", s))
            return len(s)

        def flush(self):
            pass

    def start(action, retry=False):
        if busy or not selected or not dest.get().strip():
            return
        subset = failed.intersection(selected) if retry else selected.copy()
        if not subset:
            return
        try:
            target = str(destination(dest.get()))
        except (OSError, ValueError, RuntimeError) as exc:
            return messagebox.showerror("Download directory", str(exc))
        dest.set(target)
        args = [
            action,
            "--target-dir",
            target,
            "--repos",
            ",".join(sorted(subset)),
            "--json",
        ]
        if shallow.get() and action == "download":
            args += ["--depth", "1"]
        args += ["--release", release.get()]
        if mode.get() == "Latest Branch":
            args.append("--latest")
        for n in subset:
            if n in overrides:
                args += ["--set", n + "=" + overrides[n]]
        launch(args, subset)

    last = []

    def launch(args, subset):
        nonlocal busy
        busy = True
        summary.set(args[0].title() + "…")
        retry_button.pack_forget()
        cancel.pack(side="right")
        progress.pack(fill="x", padx=8, before=directory)
        advanced.configure(state="disabled")
        for name in subset:
            tree.set(name, "Status", "Queued")
            tree.set(name, "Progress", "")
            tree.set(name, "Local SHA", "")
        stop.clear()
        failed.clear()
        last[:] = [args[0]]
        progress.configure(value=0, maximum=len(subset))
        for w in (android, release, tracking, dest):
            w.configure(state="disabled")
        for w in top.winfo_children() + directory.winfo_children() + actions.winfo_children():
            if isinstance(w, ttk.Button) and w != cancel:
                w.configure(state="disabled")

        def work():
            buf = io.StringIO()
            try:
                with redirect_stdout(buf), redirect_stderr(Stream()):
                    code = main(args, stop)
                events.put(("done", (code, buf.getvalue())))
            except (Exception, SystemExit) as e:
                events.put(("done", (1, str(e))))

        threading.Thread(target=work).start()

    def poll():
        nonlocal busy, checking
        for _ in range(100):
            if events.empty():
                break
            kind, value = events.get()
            if kind == "scan":
                checking = False
                scan_status, rows = value
                if not rows:
                    discovery.set(scan_status)
                    candidate_row.pack_forget()
                    upstream.clear()
                    continue
                scan_summary[0] = scan_status
                upstream.clear()
                upstream.update(rows)
                dates.clear()
                dates.update(rows["NFC_NCIHAL_docs"].get("published", {}))
                show_profile()
                show_candidates()
                continue
            if kind == "line":
                n, _, detail = value.partition(" ")
                if tree.exists(n):
                    if "%" in detail:
                        tree.set(n, "Progress", detail.split(":")[-1].strip())
                    elif not detail.startswith("retry"):
                        tree.set(n, "Status", detail)
                        progress["value"] += 1
                        if detail != "OK":
                            failed.add(n)
                log.insert("end", value + "\n")
            else:
                busy = False
                progress.pack_forget()
                cancel.pack_forget()
                advanced.configure(state="normal")
                for w in (
                    top.winfo_children() + directory.winfo_children() + actions.winfo_children()
                ):
                    if isinstance(w, ttk.Button):
                        w.configure(state="normal")
                android.configure(state="readonly")
                release.configure(state="readonly")
                tracking.configure(state="normal")
                dest.configure(state="normal")
                code, text = value
                if text.startswith("{"):
                    rows = json.loads(text)["projects"]
                    for n, r in rows.items():
                        if r.get("missing"):
                            tree.set(
                                n,
                                "Status",
                                "Not downloaded"
                                if last[0] in ("status", "verify")
                                else "Failed",
                            )
                        if r.get("skipped"):
                            tree.set(n, "Status", "Skipped")
                        if "result" in r:
                            tree.set(n, "Local SHA", r["result"][:10])
                            tree.set(n, "Target SHA", r["result"][:10])
                    failed.clear()
                    failed.update(n for n, r in rows.items() if "error" in r)
                    text = result_summary(last[0], rows)
                    summary.set(text)
                    if failed and last[0] in ("download", "sync"):
                        retry_button.pack(side="right")
                else:
                    summary.set(
                        last[0].title()
                        + (" failed · see Advanced → Show log" if code else " complete")
                    )
                log.insert("end", f"{text}\nExit {code}\n")
                if not code and last[0] in ("download", "sync"):
                    recent[:] = list(dict.fromkeys([dest.get(), *recent]))[:6]
                    dest.configure(values=recent)
                    try:
                        history.write_text(json.dumps(recent))
                    except OSError:
                        pass
            log.see("end")
        root.after(80, poll)

    download = ttk.Button(actions, text="Download", command=lambda: start("download"))
    download.pack(side="right")
    retry_button = ttk.Button(
        actions, text="Retry Failed", command=lambda: start(last[0], True)
    )
    cancel = ttk.Button(actions, text="Cancel", command=stop.set)
    root.protocol("WM_DELETE_WINDOW", lambda: stop.set() if busy else root.destroy())
    refresh()
    poll()
    check_remote(False)
    root.mainloop()
