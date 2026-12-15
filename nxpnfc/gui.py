import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, ttk
from tkinter.scrolledtext import ScrolledText

from .core import CATALOG, manifest


def run():
    root = tk.Tk()
    root.title("NXP NFC Middleware Downloader")
    bar = ttk.Frame(root, padding=10)
    bar.pack(fill="x")
    release = ttk.Combobox(bar, values=list(CATALOG), state="readonly")
    release.current(len(CATALOG) - 1)
    release.pack(side="left")
    latest = tk.BooleanVar()
    mode = ttk.Checkbutton(bar, text="Latest", variable=latest)
    mode.pack(side="left")
    dest = tk.StringVar(value="NXPNFCMW_Repos")
    ttk.Entry(bar, textvariable=dest, width=40).pack(side="left", expand=True, fill="x")
    ttk.Button(bar, text="Browse", command=lambda: dest.set(
        filedialog.askdirectory() or dest.get())).pack(side="left")
    names = tk.Listbox(root, selectmode="multiple", exportselection=False, height=16)
    names.pack(fill="both", expand=True, padx=10)

    def refresh(event=None):
        profile = CATALOG[release.get()]
        names.delete(0, "end")
        names.insert("end", *profile)
        names.selection_set(0, "end")
        latest.set(False)
        mode.configure(state="normal" if "latest" in next(iter(profile.values())) else "disabled")

    refresh()
    release.bind("<<ComboboxSelected>>", refresh)
    buttons = ttk.Frame(root, padding=10)
    buttons.pack()
    log = ScrolledText(root, height=10)
    log.pack(fill="both", expand=True)

    def start(action):
        selected = [names.get(i) for i in names.curselection()]
        if not selected or not dest.get().strip():
            log.insert("end", "Select repositories and destination\n")
            return
        if action == "export":
            path = filedialog.asksaveasfilename(defaultextension=".xml")
            if path:
                with open(path, "w", encoding="utf-8") as output:
                    output.write(manifest({n: CATALOG[release.get()][n] for n in selected}, latest.get()))
            return
        cmd = [sys.executable, "-m", "nxpnfc", action, "--release", release.get(),
               "--target-dir", dest.get(), "--repos", ",".join(selected)]
        if latest.get():
            cmd.append("--latest")
        for button in buttons.winfo_children():
            button.configure(state="disabled")
        log.insert("end", action + "...\n")

        def finish(text):
            log.insert("end", text)
            log.see("end")
            for button in buttons.winfo_children():
                button.configure(state="normal")

        def work():
            try:
                result = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                text = result.stdout + f"Exit {result.returncode}\n"
            except OSError as error:
                text = str(error)
            root.after(0, finish, text)

        threading.Thread(target=work, daemon=True).start()

    for action in "download status sync verify refs export".split():
        ttk.Button(buttons, text=action.title(), command=lambda a=action: start(a)).pack(side="left")
    root.mainloop()
