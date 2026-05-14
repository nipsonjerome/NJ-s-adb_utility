import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import subprocess
import threading
import os
import datetime
import sys

# ── Theme ──────────────────────────────────────────────────────────────────────
BG        = "#0f1119"
SURFACE   = "#1a1d27"
SURFACE2  = "#22263a"
BORDER    = "#2e3450"
ACCENT    = "#1D9E75"
ACCENT2   = "#378ADD"
TEXT      = "#e8eaf0"
TEXT_DIM  = "#7a80a0"
RED       = "#E24B4A"
AMBER     = "#EF9F27"
FONT_MONO = ("Consolas", 10)
FONT_UI   = ("Segoe UI", 10)
FONT_H    = ("Segoe UI", 11, "bold")

# ── ADB helper ────────────────────────────────────────────────────────────────
def run_adb(*args, timeout=15):
    cmd = ["adb"] + list(args)
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        )
        return result.stdout.strip(), result.stderr.strip(), result.returncode
    except FileNotFoundError:
        return "", "adb not found. Add Android SDK platform-tools to PATH.", 1
    except subprocess.TimeoutExpired:
        return "", f"Command timed out after {timeout}s.", 1

def run_adb_stream(args, callback, done_callback):
    """Run adb command and stream output line-by-line."""
    def _worker():
        cmd = ["adb"] + args
        try:
            proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            for line in proc.stdout:
                callback(line.rstrip())
            proc.wait()
        except FileNotFoundError:
            callback("[ERROR] adb not found. Add Android SDK platform-tools to PATH.")
        finally:
            done_callback()
    threading.Thread(target=_worker, daemon=True).start()

# ── Styled widgets ─────────────────────────────────────────────────────────────
def make_btn(parent, text, cmd, color=ACCENT, width=18):
    btn = tk.Button(
        parent, text=text, command=cmd,
        bg=color, fg=BG, font=FONT_UI,
        relief="flat", cursor="hand2",
        activebackground=color, activeforeground=BG,
        width=width, pady=6
    )
    btn.bind("<Enter>", lambda e: btn.config(bg=_lighten(color)))
    btn.bind("<Leave>", lambda e: btn.config(bg=color))
    return btn

def _lighten(hex_color):
    r, g, b = int(hex_color[1:3],16), int(hex_color[3:5],16), int(hex_color[5:7],16)
    r, g, b = min(255, r+30), min(255, g+30), min(255, b+30)
    return f"#{r:02x}{g:02x}{b:02x}"

def log_widget(parent):
    txt = scrolledtext.ScrolledText(
        parent, bg=SURFACE2, fg=TEXT, font=FONT_MONO,
        relief="flat", bd=0, insertbackground=TEXT,
        selectbackground=ACCENT2, wrap="word"
    )
    txt.config(state="disabled")
    txt.tag_config("ok",    foreground=ACCENT)
    txt.tag_config("err",   foreground=RED)
    txt.tag_config("info",  foreground=ACCENT2)
    txt.tag_config("warn",  foreground=AMBER)
    txt.tag_config("dim",   foreground=TEXT_DIM)
    return txt

def append_log(widget, msg, tag=""):
    widget.config(state="normal")
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    widget.insert("end", f"[{ts}] {msg}\n", tag)
    widget.see("end")
    widget.config(state="disabled")

def section_frame(parent, title):
    frame = tk.LabelFrame(
        parent, text=f"  {title}  ", bg=SURFACE, fg=TEXT_DIM,
        font=("Segoe UI", 9), relief="flat",
        bd=1, highlightbackground=BORDER,
        highlightthickness=1, padx=12, pady=10
    )
    return frame

# ══════════════════════════════════════════════════════════════════════════════
class ADBUtility(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("NJ's ADB Automation Utility")
        self.geometry("920x680")
        self.minsize(800, 580)
        self.configure(bg=BG)
        self.resizable(True, True)

        self._build_menu()
        self._build_header()
        ttk.Separator(self, orient="horizontal").pack(fill="x", padx=12, pady=(0,4))
        self._build_notebook()
        self._build_statusbar()

        # auto-refresh device list
        self.after(500, self.refresh_devices)

    # ── Menu ─────────────────────────────────────────────────────────────────
    def _build_menu(self):
        menubar = tk.Menu(self)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Refresh Devices", command=self.refresh_devices)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.destroy)
        menubar.add_cascade(label="File", menu=file_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="About", command=self._show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

        self.config(menu=menubar)

    # ── Header ───────────────────────────────────────────────────────────────
    def _build_header(self):
        hdr = tk.Frame(self, bg=SURFACE, pady=16, padx=20)
        hdr.pack(fill="x")

        title_box = tk.Frame(hdr, bg=SURFACE)
        title_box.pack(side="left", fill="x", expand=True)
        tk.Label(title_box, text="NJ's ADB Automation Utility",
                 bg=SURFACE, fg=ACCENT, font=("Segoe UI", 16, "bold")).pack(anchor="w")
        tk.Label(title_box, text="Device management, logs, screenshots, and shell commands in one place.",
                 bg=SURFACE, fg=TEXT_DIM, font=("Segoe UI", 9)).pack(anchor="w", pady=(6,0))

        right = tk.Frame(hdr, bg=SURFACE)
        right.pack(side="right")

        tk.Label(right, text="Device:", bg=SURFACE, fg=TEXT_DIM, font=FONT_UI).pack(side="left", padx=(0,6))
        self.device_var = tk.StringVar(value="No device")
        self.device_menu = ttk.Combobox(right, textvariable=self.device_var,
                                        state="readonly", width=28, font=FONT_MONO)
        self.device_menu.pack(side="left")
        make_btn(right, "⟳ Refresh", self.refresh_devices, color=ACCENT2, width=10).pack(side="left", padx=(8,0))

    # ── Notebook tabs ────────────────────────────────────────────────────────
    def _build_notebook(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook",           background=BG, borderwidth=0)
        style.configure("TNotebook.Tab",       background=SURFACE2, foreground=TEXT_DIM,
                                               padding=[14,7], font=FONT_UI)
        style.map("TNotebook.Tab",
                  background=[("selected", SURFACE)],
                  foreground=[("selected", TEXT)])
        style.configure("TCombobox",           fieldbackground=SURFACE2, background=SURFACE2,
                                               foreground=TEXT, selectbackground=ACCENT2)

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=12, pady=(8,0))

        self._tab_devices(nb)
        self._tab_logs(nb)
        self._tab_screenshot(nb)
        self._tab_screenrecord(nb)
        self._tab_shell(nb)

    # ── Status bar ───────────────────────────────────────────────────────────
    def _build_statusbar(self):
        bar = tk.Frame(self, bg=SURFACE2, pady=4)
        bar.pack(fill="x", side="bottom")
        self.status_var = tk.StringVar(value="Ready")
        tk.Label(bar, textvariable=self.status_var,
                 bg=SURFACE2, fg=TEXT_DIM, font=("Segoe UI", 9),
                 anchor="w", padx=14).pack(fill="x")

    def _show_about(self):
        messagebox.showinfo(
            "About NJ's ADB Automation Utility",
            "NJ's ADB Automation Utility\nVersion 1.0\n\nA compact ADB helper for device info, logs, screenshots, recordings, and shell commands."
        )

    def set_status(self, msg):
        self.status_var.set(msg)

    # ── Device helpers ───────────────────────────────────────────────────────
    def refresh_devices(self):
        out, err, code = run_adb("devices", "-l")
        lines = [l for l in out.splitlines() if l and "List of" not in l]
        devices = []
        for ln in lines:
            parts = ln.split()
            if len(parts) >= 2 and parts[1] == "device":
                serial = parts[0]
                model = next((p.split(":")[-1] for p in parts if p.startswith("model:")), serial)
                devices.append(f"{model}  [{serial}]")
        if devices:
            self.device_menu["values"] = devices
            self.device_menu.current(0)
            self.set_status(f"{len(devices)} device(s) connected")
        else:
            self.device_menu["values"] = ["No device connected"]
            self.device_menu.current(0)
            self.set_status("No ADB devices found")

    def _serial(self):
        val = self.device_var.get()
        if "[" in val and "]" in val:
            return val.split("[")[-1].rstrip("]")
        return None

    def _adb(self, *args, **kwargs):
        serial = self._serial()
        if serial:
            return run_adb("-s", serial, *args, **kwargs)
        return run_adb(*args, **kwargs)

    def _adb_stream(self, args, callback, done):
        serial = self._serial()
        if serial:
            args = ["-s", serial] + args
        run_adb_stream(args, callback, done)

    # ══════════════════════════════════════════════════════════════════════════
    # TAB 1 — Device Info
    # ══════════════════════════════════════════════════════════════════════════
    def _tab_devices(self, nb):
        frame = tk.Frame(nb, bg=SURFACE)
        nb.add(frame, text="  Device Info  ")

        top = tk.Frame(frame, bg=SURFACE, pady=10, padx=14)
        top.pack(fill="x")
        make_btn(top, "▶  Validate Device", self._validate_device).pack(side="left", padx=(0,8))
        make_btn(top, "  Clear", lambda: self._clear(self.dev_log), color=SURFACE2, width=10).pack(side="left")

        self.dev_log = log_widget(frame)
        self.dev_log.pack(fill="both", expand=True, padx=14, pady=(0,12))

    def _validate_device(self):
        self._clear(self.dev_log)
        append_log(self.dev_log, "Validating connected device...", "info")

        props = [
            ("ro.product.model",       "Model"),
            ("ro.product.brand",       "Brand"),
            ("ro.product.device",      "Device"),
            ("ro.build.version.release","Android"),
            ("ro.build.version.sdk",   "SDK"),
            ("ro.product.cpu.abi",     "ABI"),
            ("ro.build.fingerprint",   "Build"),
        ]

        def _run():
            all_ok = True
            for prop, label in props:
                out, err, code = self._adb("shell", "getprop", prop)
                val = out.strip() or "(empty)"
                tag = "ok" if code == 0 and out.strip() else "warn"
                if code != 0:
                    all_ok = False
                self.after(0, lambda l=label, v=val, t=tag: append_log(self.dev_log, f"  {l:<16}: {v}", t))

            # battery
            out, _, _ = self._adb("shell", "dumpsys", "battery")
            for line in out.splitlines():
                if "level:" in line:
                    self.after(0, lambda l=line.strip(): append_log(self.dev_log, f"  Battery        : {l.split(':')[1].strip()}%", "ok"))
                    break
            # uptime
            out, _, _ = self._adb("shell", "uptime", "-p")
            self.after(0, lambda u=out.strip(): append_log(self.dev_log, f"  Uptime         : {u}", "ok"))

            tag = "ok" if all_ok else "warn"
            msg = "✔ Device validation complete" if all_ok else "⚠ Validation finished with warnings"
            self.after(0, lambda: append_log(self.dev_log, msg, tag))
            self.after(0, lambda: self.set_status(msg))

        threading.Thread(target=_run, daemon=True).start()

    # ══════════════════════════════════════════════════════════════════════════
    # TAB 2 — Log Collection
    # ══════════════════════════════════════════════════════════════════════════
    def _tab_logs(self, nb):
        frame = tk.Frame(nb, bg=SURFACE)
        nb.add(frame, text="  Logcat  ")

        ctrl = tk.Frame(frame, bg=SURFACE, pady=10, padx=14)
        ctrl.pack(fill="x")

        self._log_running = False

        self.log_start_btn = make_btn(ctrl, "▶  Start Logcat", self._start_logcat)
        self.log_start_btn.pack(side="left", padx=(0,8))
        self.log_stop_btn  = make_btn(ctrl, "■  Stop", self._stop_logcat, color=RED, width=10)
        self.log_stop_btn.pack(side="left", padx=(0,8))
        self.log_stop_btn.config(state="disabled")

        make_btn(ctrl, "  Clear Logcat", lambda: self._adb("logcat", "-c") or append_log(self.logcat_box, "Buffer cleared.", "info"),
                 color=AMBER, width=14).pack(side="left", padx=(0,8))
        make_btn(ctrl, "💾 Save Log", self._save_log, color=ACCENT2, width=12).pack(side="left")

        # filter row
        frow = tk.Frame(frame, bg=SURFACE, padx=14, pady=4)
        frow.pack(fill="x")
        tk.Label(frow, text="Filter tag:", bg=SURFACE, fg=TEXT_DIM, font=FONT_UI).pack(side="left")
        self.log_filter = tk.Entry(frow, bg=SURFACE2, fg=TEXT, font=FONT_MONO,
                                   relief="flat", insertbackground=TEXT, width=20)
        self.log_filter.pack(side="left", padx=8)

        self.logcat_box = log_widget(frame)
        self.logcat_box.pack(fill="both", expand=True, padx=14, pady=(0,12))

        self._log_proc = None

    def _start_logcat(self):
        if self._log_running:
            return
        self._log_running = True
        self.log_start_btn.config(state="disabled")
        self.log_stop_btn.config(state="normal")
        tag_filter = self.log_filter.get().strip()

        cmd = ["logcat", "-v", "threadtime"]
        if tag_filter:
            cmd += [tag_filter + ":V", "*:S"]

        def _on_line(line):
            tg = "err" if " E " in line else "warn" if " W " in line else "info" if " I " in line else ""
            self.after(0, lambda l=line, t=tg: append_log(self.logcat_box, l, t))

        def _on_done():
            self.after(0, lambda: self.log_start_btn.config(state="normal"))
            self.after(0, lambda: self.log_stop_btn.config(state="disabled"))
            self._log_running = False

        serial = self._serial()
        args = (["-s", serial] if serial else []) + cmd
        self._log_proc = subprocess.Popen(
            ["adb"] + args,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        )

        def _reader():
            for line in self._log_proc.stdout:
                if not self._log_running:
                    break
                _on_line(line.rstrip())
            _on_done()

        threading.Thread(target=_reader, daemon=True).start()
        append_log(self.logcat_box, "Logcat started...", "info")
        self.set_status("Logcat streaming")

    def _stop_logcat(self):
        self._log_running = False
        if self._log_proc:
            try: self._log_proc.terminate()
            except: pass
        append_log(self.logcat_box, "Logcat stopped.", "dim")
        self.log_start_btn.config(state="normal")
        self.log_stop_btn.config(state="disabled")
        self.set_status("Logcat stopped")

    def _save_log(self):
        content = self.logcat_box.get("1.0", "end")
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files","*.txt"),("Log files","*.log"),("All","*.*")],
            initialfile=f"logcat_{datetime.datetime.now():%Y%m%d_%H%M%S}.txt"
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            self.set_status(f"Log saved → {path}")
            append_log(self.logcat_box, f"Saved to {path}", "ok")

    # ══════════════════════════════════════════════════════════════════════════
    # TAB 3 — Screenshot
    # ══════════════════════════════════════════════════════════════════════════
    def _tab_screenshot(self, nb):
        frame = tk.Frame(nb, bg=SURFACE)
        nb.add(frame, text="  Screenshot  ")

        ctrl = tk.Frame(frame, bg=SURFACE, pady=10, padx=14)
        ctrl.pack(fill="x")
        make_btn(ctrl, "📷  Capture Screenshot", self._capture_screenshot, width=22).pack(side="left", padx=(0,8))
        make_btn(ctrl, "  Clear", lambda: self._clear(self.ss_log), color=SURFACE2, width=10).pack(side="left")

        # save path row
        prow = tk.Frame(frame, bg=SURFACE, padx=14, pady=4)
        prow.pack(fill="x")
        tk.Label(prow, text="Save to:", bg=SURFACE, fg=TEXT_DIM, font=FONT_UI).pack(side="left")
        self.ss_path = tk.Entry(prow, bg=SURFACE2, fg=TEXT, font=FONT_MONO,
                                relief="flat", insertbackground=TEXT, width=42)
        self.ss_path.insert(0, os.path.join(os.path.expanduser("~"), "Desktop"))
        self.ss_path.pack(side="left", padx=8)
        make_btn(prow, "Browse", lambda: self._browse_dir(self.ss_path), color=SURFACE2, width=8).pack(side="left")

        self.ss_log = log_widget(frame)
        self.ss_log.pack(fill="both", expand=True, padx=14, pady=(4,12))

    def _capture_screenshot(self):
        self.set_status("Capturing screenshot...")
        save_dir = self.ss_path.get().strip() or os.path.expanduser("~")
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        fname = f"screenshot_{ts}.png"
        device_path = f"/sdcard/{fname}"
        local_path  = os.path.join(save_dir, fname)

        def _run():
            append_log(self.ss_log, f"Capturing to {device_path}...", "info")
            out, err, code = self._adb("shell", "screencap", "-p", device_path)
            if code != 0:
                self.after(0, lambda: append_log(self.ss_log, f"✗ screencap failed: {err}", "err"))
                return
            append_log(self.ss_log, "Pulling to PC...", "dim")
            out2, err2, code2 = self._adb("pull", device_path, local_path)
            if code2 == 0:
                self.after(0, lambda: append_log(self.ss_log, f"✔ Saved: {local_path}", "ok"))
                self.after(0, lambda: self.set_status(f"Screenshot saved → {local_path}"))
                # cleanup device
                self._adb("shell", "rm", device_path)
            else:
                self.after(0, lambda: append_log(self.ss_log, f"✗ Pull failed: {err2}", "err"))

        threading.Thread(target=_run, daemon=True).start()

    # ══════════════════════════════════════════════════════════════════════════
    # TAB 4 — Screen Record
    # ══════════════════════════════════════════════════════════════════════════
    def _tab_screenrecord(self, nb):
        frame = tk.Frame(nb, bg=SURFACE)
        nb.add(frame, text="  Screen Record  ")

        ctrl = tk.Frame(frame, bg=SURFACE, pady=10, padx=14)
        ctrl.pack(fill="x")

        self._rec_running = False
        self._rec_proc = None
        self._rec_device_path = None

        self.rec_start_btn = make_btn(ctrl, "⏺  Start Recording", self._start_record, color=RED, width=20)
        self.rec_start_btn.pack(side="left", padx=(0,8))
        self.rec_stop_btn  = make_btn(ctrl, "⏹  Stop & Pull", self._stop_record, color=ACCENT2, width=16)
        self.rec_stop_btn.pack(side="left")
        self.rec_stop_btn.config(state="disabled")

        opts = tk.Frame(frame, bg=SURFACE, padx=14, pady=4)
        opts.pack(fill="x")
        tk.Label(opts, text="Time limit (s):", bg=SURFACE, fg=TEXT_DIM, font=FONT_UI).pack(side="left")
        self.rec_time = tk.Entry(opts, bg=SURFACE2, fg=TEXT, font=FONT_MONO, relief="flat",
                                 insertbackground=TEXT, width=6)
        self.rec_time.insert(0, "180")
        self.rec_time.pack(side="left", padx=8)
        tk.Label(opts, text="Bit rate:", bg=SURFACE, fg=TEXT_DIM, font=FONT_UI).pack(side="left", padx=(12,0))
        self.rec_brate = tk.Entry(opts, bg=SURFACE2, fg=TEXT, font=FONT_MONO, relief="flat",
                                  insertbackground=TEXT, width=10)
        self.rec_brate.insert(0, "4000000")
        self.rec_brate.pack(side="left", padx=8)

        prow = tk.Frame(frame, bg=SURFACE, padx=14, pady=4)
        prow.pack(fill="x")
        tk.Label(prow, text="Save to:", bg=SURFACE, fg=TEXT_DIM, font=FONT_UI).pack(side="left")
        self.rec_path = tk.Entry(prow, bg=SURFACE2, fg=TEXT, font=FONT_MONO,
                                 relief="flat", insertbackground=TEXT, width=42)
        self.rec_path.insert(0, os.path.join(os.path.expanduser("~"), "Desktop"))
        self.rec_path.pack(side="left", padx=8)
        make_btn(prow, "Browse", lambda: self._browse_dir(self.rec_path), color=SURFACE2, width=8).pack(side="left")

        self.rec_log = log_widget(frame)
        self.rec_log.pack(fill="both", expand=True, padx=14, pady=(4,12))

    def _start_record(self):
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        fname = f"screenrecord_{ts}.mp4"
        self._rec_device_path = f"/sdcard/{fname}"
        self._rec_local_fname = fname
        time_limit = self.rec_time.get().strip() or "180"
        bit_rate   = self.rec_brate.get().strip() or "4000000"

        serial = self._serial()
        cmd = ["adb"] + (["-s", serial] if serial else []) + [
            "shell", "screenrecord",
            "--time-limit", time_limit,
            "--bit-rate", bit_rate,
            self._rec_device_path
        ]

        append_log(self.rec_log, f"Recording started → {self._rec_device_path}", "info")
        self.set_status("Screen recording in progress...")
        self._rec_running = True
        self.rec_start_btn.config(state="disabled")
        self.rec_stop_btn.config(state="normal")

        def _run():
            self._rec_proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            self._rec_proc.wait()
            if self._rec_running:
                self.after(0, lambda: append_log(self.rec_log, "Time limit reached — pulling file...", "warn"))
                self.after(0, self._pull_recording)

        threading.Thread(target=_run, daemon=True).start()

    def _stop_record(self):
        self._rec_running = False
        if self._rec_proc:
            try:
                serial = self._serial()
                run_adb(*(["-s", serial] if serial else []), "shell", "pkill", "-2", "screenrecord")
                self._rec_proc.terminate()
            except: pass
        append_log(self.rec_log, "Stop signal sent — pulling file...", "dim")
        self.after(1500, self._pull_recording)
        self.rec_start_btn.config(state="normal")
        self.rec_stop_btn.config(state="disabled")

    def _pull_recording(self):
        save_dir   = self.rec_path.get().strip() or os.path.expanduser("~")
        local_path = os.path.join(save_dir, self._rec_local_fname)
        out, err, code = self._adb("pull", self._rec_device_path, local_path)
        if code == 0:
            append_log(self.rec_log, f"✔ Saved: {local_path}", "ok")
            self.set_status(f"Recording saved → {local_path}")
            self._adb("shell", "rm", self._rec_device_path)
        else:
            append_log(self.rec_log, f"✗ Pull failed: {err}", "err")
            self.set_status("Pull failed")
        self.rec_start_btn.config(state="normal")
        self.rec_stop_btn.config(state="disabled")

    # ══════════════════════════════════════════════════════════════════════════
    # TAB 5 — Shell
    # ══════════════════════════════════════════════════════════════════════════
    def _tab_shell(self, nb):
        frame = tk.Frame(nb, bg=SURFACE)
        nb.add(frame, text="  Shell  ")

        # quick commands
        qf = section_frame(frame, "Quick Commands")
        qf.pack(fill="x", padx=14, pady=(10,6))

        quick_cmds = [
            ("List packages",         "shell pm list packages"),
            ("Battery info",          "shell dumpsys battery"),
            ("Memory info",           "shell cat /proc/meminfo"),
            ("CPU info",              "shell cat /proc/cpuinfo"),
            ("Installed APKs",        "shell pm list packages -3"),
            ("Network interfaces",    "shell ip addr"),
            ("Reboot device",         "reboot"),
            ("Reboot to recovery",    "reboot recovery"),
        ]
        for i, (label, cmd_str) in enumerate(quick_cmds):
            row, col = divmod(i, 4)
            make_btn(qf, label, lambda c=cmd_str: self._run_quick(c), color=SURFACE2, width=16).grid(
                row=row, column=col, padx=4, pady=3, sticky="ew"
            )
        for c in range(4):
            qf.columnconfigure(c, weight=1)

        # custom command row
        cr = tk.Frame(frame, bg=SURFACE, padx=14, pady=6)
        cr.pack(fill="x")
        tk.Label(cr, text="adb", bg=SURFACE, fg=ACCENT, font=FONT_MONO).pack(side="left")
        self.shell_entry = tk.Entry(cr, bg=SURFACE2, fg=TEXT, font=FONT_MONO,
                                    relief="flat", insertbackground=TEXT)
        self.shell_entry.pack(side="left", fill="x", expand=True, padx=8)
        self.shell_entry.bind("<Return>", lambda e: self._run_shell_cmd())
        make_btn(cr, "Run ↵", self._run_shell_cmd, width=10).pack(side="left")
        make_btn(cr, "Clear", lambda: self._clear(self.shell_log), color=SURFACE2, width=8).pack(side="left", padx=(6,0))

        self.shell_log = log_widget(frame)
        self.shell_log.pack(fill="both", expand=True, padx=14, pady=(0,12))

    def _run_quick(self, cmd_str):
        parts = cmd_str.split()
        self.shell_entry.delete(0, "end")
        self.shell_entry.insert(0, cmd_str)
        self._run_shell_cmd()

    def _run_shell_cmd(self):
        raw = self.shell_entry.get().strip()
        if not raw:
            return
        parts = raw.split()
        append_log(self.shell_log, f"$ adb {raw}", "info")

        def _run():
            out, err, code = self._adb(*parts, timeout=30)
            if out:
                for line in out.splitlines():
                    self.after(0, lambda l=line: append_log(self.shell_log, l))
            if err:
                for line in err.splitlines():
                    self.after(0, lambda l=line: append_log(self.shell_log, l, "err"))
            tag = "ok" if code == 0 else "err"
            self.after(0, lambda: append_log(self.shell_log, f"Exit code: {code}", tag))
            self.after(0, lambda: self.set_status(f"Command finished (exit {code})"))

        threading.Thread(target=_run, daemon=True).start()
        self.set_status(f"Running: adb {raw}")

    # ── Utilities ─────────────────────────────────────────────────────────────
    def _clear(self, widget):
        widget.config(state="normal")
        widget.delete("1.0", "end")
        widget.config(state="disabled")

    def _browse_dir(self, entry_widget):
        d = filedialog.askdirectory()
        if d:
            entry_widget.delete(0, "end")
            entry_widget.insert(0, d)

# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = ADBUtility()
    app.mainloop()
