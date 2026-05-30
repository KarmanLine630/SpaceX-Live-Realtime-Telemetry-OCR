#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Aerospace Launch Telemetry Data OCR Visualization Tool - GUI version.
Replaces keyboard input with button clicks.
Creator: Karman Line's sunset
"""

from __future__ import annotations

import sys
from check_deps import ensure_deps, ensure_deps_gui, _check_imports

# Check dependencies before heavy imports
if _check_imports():
    import tkinter as tk
    _root = tk.Tk()
    _root.withdraw()
    if not ensure_deps_gui(_root):
        _root.destroy()
        sys.exit(1)
    _root.destroy()

import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, scrolledtext, ttk

from screen_ocr import (
    MAX_REGIONS,
    SAMPLE_INTERVAL,
    TimedSample,
    VideoCaptureController,
    format_region_display,
    format_timestamp,
    get_ocr_engine,
    ocr_content_mode_label,
    ocr_multiple_regions,
    ocr_speed_mode_label,
    region_column_headers,
    save_multi_region_csv,
    save_multi_region_excel,
    save_timed_both,
    select_multiple_regions,
    _enable_windows_dpi_awareness,
)
from realtime_charts import (
    RealtimeChartManager,
    show_chart_config_dialog,
)

_enable_windows_dpi_awareness()

# ── Color & Font constants ──
CP = "#4A90D9"
CS = "#27AE60"
CW = "#E67E22"
CD = "#E74C3C"
CB = "#F5F6FA"
CT = "#2C3E50"
FT = ("Microsoft YaHei UI", 18, "bold")
FH = ("Microsoft YaHei UI", 12, "bold")
FN = ("Microsoft YaHei UI", 10)
FM = ("Consolas", 10)
FS = ("Microsoft YaHei UI", 9)


class OCRGuiApp:
    """Main GUI application for OCR."""

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Aerospace Launch Telemetry OCR Tool")
        self.root.geometry("800x880")
        self.root.minsize(600, 700)
        self.root.configure(bg=CB)

        self.mode: str = ""
        self.cm_var = tk.StringVar(value="all")
        self.sp_var = tk.StringVar(value="normal")
        self.rc: int = 1

        self.boxes = None
        self.ctrl = None
        self.sampling = False
        self.samples: list = []
        self.sc = 0

        # Thread-safe pause/stop signalling via threading.Event
        self._stop_evt = threading.Event()
        self._pause_evt = threading.Event()
        self._pause_evt.set()  # not paused initially
        self.chart = None
        self.csources: list = []

        self._setup_styles()
        self._build_ui()
        self._redirect_output()
        self._log("Welcome! Select a mode, then click Start.", "info")

    # ── Styles ──────────────────────────────────────────────
    def _setup_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TLabel", font=FN, background=CB, foreground=CT)
        style.configure("TButton", font=FN, padding=8)
        style.configure("TLabelframe", font=FH, background=CB, foreground=CT)
        style.configure("TLabelframe.Label", font=FH, background=CB, foreground=CT)
        style.configure("TRadiobutton", font=FN, background=CB, foreground=CT)
        style.configure("TFrame", background=CB)
        style.configure("Accent.TButton", font=(FN[0], FN[1], "bold"))
        style.map("Accent.TButton",
                  background=[("active", CP), ("!disabled", CP)],
                  foreground=[("active", "white"), ("!disabled", "white")])
        style.configure("Active.TButton", font=FN)
        style.map("Active.TButton",
                  background=[("active", CS), ("!disabled", CS)],
                  foreground=[("active", "white"), ("!disabled", "white")])
        style.configure("Region.TButton", font=FN, padding=4)
        style.map("Region.TButton",
                  background=[("active", CP), ("!disabled", CP)],
                  foreground=[("active", "white"), ("!disabled", "white")])

    # ── Build UI ───────────────────────────────────────────
    def _build_ui(self) -> None:
        mf = ttk.Frame(self.root, padding=15)
        mf.pack(fill=tk.BOTH, expand=True)

        # Title
        ttk.Label(mf, text="Aerospace Launch Telemetry OCR Tool", font=FT,
                  background=CB, foreground=CP).pack()
        # Creator
        tk.Label(mf, text="Creator: Karman Line's sunset",
                 font=FS, bg=CB, fg="#888888").pack(pady=(0, 10))

        # ---- Mode selection ----
        mode_lf = ttk.LabelFrame(mf, text="1. Mode", padding=10)
        mode_lf.pack(fill=tk.X, pady=(0, 8))
        br = ttk.Frame(mode_lf)
        br.pack(fill=tk.X)
        self.btn_ss = ttk.Button(br, text="Screenshot Mode\nCapture once, OCR & output",
                                 command=lambda: self._sel_mode("screenshot"))
        self.btn_ss.pack(side=tk.LEFT, padx=4, expand=True, fill=tk.X, ipady=6)
        self.btn_vid = ttk.Button(br, text="Video Mode\nContinuous sampling @ 0.2s",
                                  command=lambda: self._sel_mode("video"))
        self.btn_vid.pack(side=tk.LEFT, padx=4, expand=True, fill=tk.X, ipady=6)
        self.mi = ttk.Label(mode_lf, text="Mode: none", font=FS,
                            background=CB, foreground=CW)
        self.mi.pack(pady=(6, 0))

        # ---- Settings ----
        sf = ttk.LabelFrame(mf, text="2. Settings", padding=10)
        sf.pack(fill=tk.X, pady=(0, 8))

        r1 = ttk.Frame(sf)
        r1.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(r1, text="Content:", width=14).pack(side=tk.LEFT)
        ttk.Radiobutton(r1, text="Digits only", variable=self.cm_var, value="digits").pack(side=tk.LEFT, padx=6)
        ttk.Radiobutton(r1, text="All text+digits", variable=self.cm_var, value="all").pack(side=tk.LEFT, padx=6)
        self.cm_var.trace_add("write", lambda *_: self._log(
            f"Content: {ocr_content_mode_label(self.cm_var.get())}", "info"))

        r2 = ttk.Frame(sf)
        r2.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(r2, text="Regions:", width=14).pack(side=tk.LEFT)
        self.rbs: list = []
        for i in range(1, MAX_REGIONS + 1):
            btn = ttk.Button(r2, text=str(i), width=3,
                             command=lambda n=i: self._set_rc(n))
            btn.pack(side=tk.LEFT, padx=2)
            self.rbs.append(btn)
        self._hl_rc(1)
        ttk.Label(r2, text="  <- selected", font=FS,
                  background=CB, foreground=CP).pack(side=tk.LEFT, padx=4)

        self.sp_ct = ttk.Frame(sf)
        ttk.Label(self.sp_ct, text="Speed:", width=14).pack(side=tk.LEFT)
        ttk.Radiobutton(self.sp_ct, text="Normal (detection, accurate)",
                        variable=self.sp_var, value="normal").pack(side=tk.LEFT, padx=6)
        ttk.Radiobutton(self.sp_ct, text="Fast (no detection, quicker)",
                        variable=self.sp_var, value="fast").pack(side=tk.LEFT, padx=6)
        self.sp_var.trace_add("write", lambda *_: self._on_sp())

        self.fh_lbl = ttk.Label(sf,
            text="Fast mode: frame single-line text/digits, minimize background.",
            font=FS, background=CB, foreground=CW)

        # ---- Action buttons ----
        af = ttk.Frame(mf)
        af.pack(fill=tk.X, pady=(0, 8))
        self.btn_start = ttk.Button(af, text="Start & Select Region",
                                    command=self._start, style="Accent.TButton")
        self.btn_start.pack(side=tk.LEFT, padx=4, expand=True, fill=tk.X, ipady=4)
        self.btn_exit = ttk.Button(af, text="Exit", command=self._on_exit)
        self.btn_exit.pack(side=tk.LEFT, padx=4)

        # ---- Video controls (hidden initially) ----
        self.vcf = ttk.LabelFrame(mf, text="3. Video Controls", padding=8)

        # Primary row: Run | Pause | Settings
        cb1 = ttk.Frame(self.vcf)
        cb1.pack(fill=tk.X)
        self.btn_run = ttk.Button(cb1, text="▶  Run", command=self._v_run,
                                  state=tk.DISABLED, style="Accent.TButton")
        self.btn_run.pack(side=tk.LEFT, padx=3, expand=True, fill=tk.X, ipady=2)
        self.btn_pause = ttk.Button(cb1, text="⏸  Pause", command=self._v_pause,
                                    state=tk.DISABLED)
        self.btn_pause.pack(side=tk.LEFT, padx=3, expand=True, fill=tk.X, ipady=2)
        self.btn_settings = ttk.Button(cb1, text="⚙  Settings", command=self._chart_set,
                                       state=tk.DISABLED)
        self.btn_settings.pack(side=tk.LEFT, padx=3, expand=True, fill=tk.X, ipady=2)

        # Secondary row: Stop | Save Data
        cb2 = ttk.Frame(self.vcf)
        cb2.pack(fill=tk.X, pady=(4, 0))
        self.btn_stop = ttk.Button(cb2, text="⏹  Stop", command=self._v_stop,
                                   state=tk.DISABLED)
        self.btn_stop.pack(side=tk.LEFT, padx=3, expand=True, fill=tk.X)
        self.btn_save = ttk.Button(cb2, text="💾  Save Data", command=self._save_vdata,
                                   state=tk.DISABLED)
        self.btn_save.pack(side=tk.LEFT, padx=3, expand=True, fill=tk.X)

        self.vs_var = tk.StringVar(value="Status: waiting for region selection")
        ttk.Label(self.vcf, textvariable=self.vs_var, font=FS,
                  background=CB, foreground=CT).pack(pady=(4, 0))
        self.sc_var = tk.StringVar(value="Samples: 0")
        ttk.Label(self.vcf, textvariable=self.sc_var, font=FS,
                  background=CB, foreground=CP).pack()

        # ---- Live result (below video controls) ----
        self.live_frame = ttk.LabelFrame(mf, text="Live Result", padding=4)
        self.live_var = tk.StringVar(value="(waiting for data...)")
        ttk.Label(self.live_frame, textvariable=self.live_var,
                  font=("Consolas", 11), background="#F0F4F8",
                  foreground=CT, anchor=tk.W, wraplength=680).pack(fill=tk.X, padx=4, pady=2)

        # ---- Output area ----
        self.out_frame = ttk.LabelFrame(mf, text="Output / Results", padding=6)
        self.out_frame.pack(fill=tk.BOTH, expand=True)
        self.ot = scrolledtext.ScrolledText(self.out_frame, height=14, font=FM, wrap=tk.WORD,
                                            bg="#FFFFFF", fg=CT)
        self.ot.pack(fill=tk.BOTH, expand=True)

        # ---- Status bar ----
        self.sv = tk.StringVar(value="Ready - select mode then click Start")
        ttk.Label(mf, textvariable=self.sv, relief=tk.SUNKEN, anchor=tk.W,
                  font=FS, background="#E8EAF0", foreground=CT).pack(fill=tk.X, pady=(6, 0))

    # ── Mode / Settings helpers ────────────────────────────
    def _sel_mode(self, mode: str) -> None:
        self.mode = mode
        if mode == "screenshot":
            self.mi.config(text="Mode: Screenshot", foreground=CS)
            self.btn_ss.configure(style="Active.TButton")
            self.btn_vid.configure(style="TButton")
            self.sp_ct.pack_forget()
            self.fh_lbl.pack_forget()
            self.vcf.pack_forget()
            self.live_frame.pack_forget()
            self.btn_start.config(text="Start & Select Region", state=tk.NORMAL)
            self._log("Mode: Screenshot (capture once)", "info")
        else:
            self.mi.config(text="Mode: Video Capture", foreground=CS)
            self.btn_vid.configure(style="Active.TButton")
            self.btn_ss.configure(style="TButton")
            self.sp_ct.pack(fill=tk.X, pady=(0, 6))
            if self.sp_var.get() == "fast":
                self.fh_lbl.pack(fill=tk.X, pady=(0, 6))
            self.vcf.pack(fill=tk.X, pady=(0, 8), before=self.out_frame)
            self.live_frame.pack(fill=tk.X, pady=(0, 8), before=self.out_frame)
            self.btn_start.config(text="Select Region & Start Capture", state=tk.NORMAL)
            # Show Run button enabled right away; user can click it to start
            # (will auto-trigger region selection if not done yet)
            self.btn_run.config(state=tk.NORMAL)
            self.btn_pause.config(state=tk.DISABLED)
            self.btn_stop.config(state=tk.DISABLED)
            self.btn_save.config(state=tk.DISABLED)
            self.btn_settings.config(state=tk.DISABLED)
            self._log("Mode: Video Capture (continuous sampling)", "info")
        self.sv.set("Mode selected - click Start or Run")

    def _on_sp(self) -> None:
        if self.sp_var.get() == "fast":
            self.fh_lbl.pack(fill=tk.X, pady=(0, 6))
        else:
            self.fh_lbl.pack_forget()

    def _set_rc(self, n: int) -> None:
        self.rc = n
        self._hl_rc(n)
        self._log(f"Regions: {n}", "info")

    def _hl_rc(self, n: int) -> None:
        for i, btn in enumerate(self.rbs):
            btn.configure(style="Region.TButton" if i + 1 == n else "TButton")

    # ── Main action ────────────────────────────────────────
    def _start(self) -> None:
        if not self.mode:
            messagebox.showwarning("Hint", "Please select a mode first.")
            return

        cm = self.cm_var.get()
        sp = self.sp_var.get()

        self._log(f"Mode: {'Screenshot' if self.mode == 'screenshot' else 'Video'}", "info")
        self._log(f"Content: {ocr_content_mode_label(cm)}", "info")
        self._log(f"Regions: {self.rc}", "info")
        if self.mode == "video":
            self._log(f"Speed: {ocr_speed_mode_label(sp)}", "info")

        self.sv.set("Loading OCR model...")
        self.root.update()
        try:
            get_ocr_engine(cm, sp)
        except Exception as e:
            messagebox.showerror("Error", f"OCR model load failed: {e}")
            return

        # ── Region selection ──
        # Uses Toplevel (child of main window) + grab_set + wait_window.
        # This is the standard tkinter modal-dialog pattern and avoids the
        # multi-Tk-instance problems of the original select_region_with_mouse.
        boxes = self._gui_select_multiple_regions(self.rc)
        if boxes is None:
            self._log("Region selection cancelled.", "warn")
            self.sv.set("Ready - selection cancelled")
            return

        self.boxes = boxes
        for i, (x1, y1, x2, y2) in enumerate(boxes, 1):
            self._log(f"  Region {i}: ({x1},{y1})-({x2},{y2})", "info")

        if self.mode == "screenshot":
            try:
                self._do_ss()
            except Exception as e:
                self._log(f"Screenshot error: {e}", "error")
                messagebox.showerror("Error", f"Screenshot mode failed:\n{e}")
                self.sv.set("Ready - error occurred")
        else:
            try:
                self._start_vc()
            except Exception as e:
                self._log(f"Video capture error: {e}", "error")
                messagebox.showerror("Error", f"Video mode init failed:\n{e}")
                self.sv.set("Ready - error occurred")

    # ── Region selection helpers ───────────────────────────
    def _gui_select_multiple_regions(self, count: int) -> list | None:
        """Select N screen regions, one at a time. Returns None if cancelled."""
        boxes = []
        for i in range(1, count + 1):
            hint = f"Select region {i}/{count} — drag mouse, release to confirm; Esc to cancel"
            self._log(hint, "info")
            box = self._gui_select_single_region(hint)
            if box is None:
                return None
            boxes.append(box)
        return boxes

    def _gui_select_single_region(self, hint: str) -> tuple | None:
        """Modal fullscreen overlay for selecting one screen rectangle.

        Uses the standard tkinter modal pattern:
          Toplevel + transient + grab_set + wait_window
        The main window stays visible underneath (covered by the fullscreen overlay).
        """
        region: list | None = None
        start: list = [0, 0]
        rect_id: list = [None]

        top = tk.Toplevel(self.root)
        top.title("Select Region")
        top.transient(self.root)          # associate with parent
        top.attributes("-fullscreen", True)
        top.attributes("-topmost", True)
        top.attributes("-alpha", 0.35)
        top.configure(bg="black")

        canvas = tk.Canvas(top, cursor="cross", bg="black", highlightthickness=0)
        canvas.pack(fill=tk.BOTH, expand=True)

        canvas.create_text(
            top.winfo_screenwidth() // 2, 40,
            text=hint, fill="white",
            font=("Microsoft YaHei UI", 14),
        )

        # ── mouse handlers ──
        def on_press(event: tk.Event) -> None:
            start[0], start[1] = event.x, event.y
            if rect_id[0] is not None:
                canvas.delete(rect_id[0])
            rect_id[0] = canvas.create_rectangle(
                start[0], start[1], event.x, event.y,
                outline="#00ff88", width=2,
            )

        def on_drag(event: tk.Event) -> None:
            if rect_id[0] is not None:
                canvas.coords(rect_id[0], start[0], start[1], event.x, event.y)

        def on_release(event: tk.Event) -> None:
            nonlocal region
            x1 = min(start[0], event.x)
            y1 = min(start[1], event.y)
            x2 = max(start[0], event.x)
            y2 = max(start[1], event.y)
            if x2 - x1 >= 8 and y2 - y1 >= 8:
                region = [x1, y1, x2, y2]
            _close_top()

        def _close_top() -> None:
            """Release grab then destroy, ensuring clean event-loop state."""
            try:
                top.grab_release()
            except tk.TclError:
                pass
            top.destroy()

        canvas.bind("<ButtonPress-1>", on_press)
        canvas.bind("<B1-Motion>", on_drag)
        canvas.bind("<ButtonRelease-1>", on_release)
        top.bind("<Escape>", lambda _e: _close_top())
        top.protocol("WM_DELETE_WINDOW", _close_top)

        # ── Make modal & wait ──
        top.grab_set()
        self.root.wait_window(top)

        if region is None:
            return None
        return region[0], region[1], region[2], region[3]

    # ── Screenshot mode ────────────────────────────────────
    def _do_ss(self) -> None:
        self._log("Recognizing, please wait...", "info")
        self.sv.set("OCR recognizing...")
        self.root.update()
        cm = self.cm_var.get()
        try:
            regions = ocr_multiple_regions(self.boxes, content_mode=cm, settle=True)
        except Exception as e:
            self._log(f"Recognition error: {e}", "error")
            messagebox.showerror("Error", f"OCR failed: {e}")
            self.sv.set("Ready - recognition failed")
            return

        ts = format_timestamp()
        self._log("=" * 55, "info")
        self._log(f"  Screenshot OCR Result", "info")
        self._log(f"  Timestamp: {ts}", "info")
        if not any(regions):
            self._log("  (no content recognized)", "warn")
        else:
            for i, text in enumerate(regions, 1):
                self._log(f"  [Region {i}] {format_region_display(text)}", "info")
        self._log("=" * 55, "info")
        self.sv.set("Recognition complete")
        self._prompt_save_ss(ts, regions)

    def _prompt_save_ss(self, ts: str, regions: list) -> None:
        if not any(regions):
            return
        if not messagebox.askyesno("Save Result", "Save recognition result to file?"):
            return

        fd = tk.Toplevel(self.root)
        fd.title("Select Format")
        fd.geometry("300x160")
        fd.resizable(False, False)
        fd.transient(self.root)
        fd.grab_set()
        fd.configure(bg=CB)
        ttk.Label(fd, text="Select save format:", font=FH, background=CB).pack(pady=(15, 10))
        res = {"fmt": "csv"}

        def pick(f: str) -> None:
            res["fmt"] = f
            fd.destroy()

        bf = ttk.Frame(fd)
        bf.pack()
        ttk.Button(bf, text="CSV (.csv)", command=lambda: pick("csv"), width=20).pack(pady=4)
        ttk.Button(bf, text="Excel (.xlsx)", command=lambda: pick("xlsx"), width=20).pack(pady=4)
        self.root.wait_window(fd)
        fmt = res["fmt"]

        dn = f"ocr_result_{time.strftime('%Y%m%d_%H%M%S')}.{fmt}"
        ps = tk.filedialog.asksaveasfilename(
            parent=self.root, title="Save Result",
            defaultextension=f".{fmt}", initialfile=dn,
            filetypes=[("CSV", "*.csv"), ("Excel", "*.xlsx")])
        if not ps:
            return
        p = Path(ps)
        rows = [(ts, regions)]
        try:
            if p.suffix.lower() == ".csv":
                save_multi_region_csv(p, rows, self.rc)
            else:
                save_multi_region_excel(p, rows, self.rc)
            self._log(f"Saved: {p.resolve()}", "info")
            messagebox.showinfo("Saved", f"Result saved to:\n{p.resolve()}")
            self.sv.set(f"Saved -> {p.name}")
        except Exception as e:
            self._log(f"Save failed: {e}", "error")
            messagebox.showerror("Save Failed", str(e))

    # ── Video capture mode ─────────────────────────────────
    def _start_vc(self) -> None:
        self.samples.clear()
        self.sc = 0
        self.sc_var.set("Samples: 0")
        self.sampling = False
        self.live_var.set("(ready — click Run)")

        sp = self.sp_var.get()
        self.chart = None
        self.csources = list(range(self.rc))

        if self.cm_var.get() == "digits":
            if messagebox.askyesno("Real-time Chart",
                                   "Digits-only mode. Enable real-time chart?\n\n"
                                   "Chart will plot recognized numeric values in real time."):
                cs = show_chart_config_dialog(self.rc, parent=self.root)
                if cs is None:
                    self._log("Chart config cancelled.", "warn")
                elif cs.enabled:
                    self.chart = RealtimeChartManager(cs.channels)
                    self.chart.update_mapping(self.csources, self.rc)
                    self._log("Real-time chart opened.", "info")
                else:
                    self._log("Chart skipped.", "info")

        self.btn_run.config(state=tk.NORMAL)
        self.btn_pause.config(state=tk.DISABLED)
        self.btn_stop.config(state=tk.NORMAL)
        self.btn_save.config(state=tk.DISABLED)
        self.btn_settings.config(state=tk.NORMAL if self.chart else tk.DISABLED)
        self.btn_start.config(state=tk.DISABLED)
        self.vs_var.set("Status: Ready - click Run to start")
        self._log(f"Sample interval: {SAMPLE_INTERVAL}s", "info")
        self._log(" | ".join(region_column_headers(self.rc)), "info")
        self._log("Click Run to start sampling.", "info")
        self.sv.set("Video mode ready - click Run")

    def _v_run(self) -> None:
        # If paused, resume via event
        if self.sampling and not self._pause_evt.is_set():
            self._pause_evt.set()
            self.btn_run.config(state=tk.DISABLED)
            self.btn_pause.config(state=tk.NORMAL)
            self.btn_stop.config(state=tk.NORMAL)
            self.vs_var.set("Status: Running...")
            self.sv.set("Sampling...")
            self._log("[Control] Resumed.", "info")
            return

        if self.sampling:
            return  # Already running

        # If regions not yet selected, auto-trigger the full init flow
        if self.boxes is None:
            self._log("No regions selected — starting init...", "info")
            self.btn_run.config(state=tk.DISABLED)
            self.sv.set("Loading OCR model, please wait...")
            self.vs_var.set("Status: loading OCR model...")
            self.root.update()

            cm = self.cm_var.get()
            sp = self.sp_var.get()
            try:
                get_ocr_engine(cm, sp)
            except Exception as e:
                self._log(f"OCR model load failed: {e}", "error")
                messagebox.showerror("Error", f"OCR model load failed:\n{e}")
                self.btn_run.config(state=tk.NORMAL)
                self.vs_var.set("Status: OCR load failed")
                self.sv.set("Ready - OCR load failed")
                return

            self._log("OCR model ready.", "success")
            self.sv.set("Select regions — drag mouse, Esc to cancel")
            self.vs_var.set("Status: select regions")
            self.root.update()

            boxes = self._gui_select_multiple_regions(self.rc)
            if boxes is None:
                self._log("Region selection cancelled.", "warn")
                self.btn_run.config(state=tk.NORMAL)
                self.vs_var.set("Status: cancelled")
                self.sv.set("Ready - selection cancelled")
                return
            self.boxes = boxes
            for i, (x1, y1, x2, y2) in enumerate(boxes, 1):
                self._log(f"  Region {i}: ({x1},{y1})-({x2},{y2})", "info")

            self.sv.set("Initializing video capture...")
            self.root.update()
            try:
                self._start_vc()
            except Exception as e:
                self._log(f"Video init failed: {e}", "error")
                messagebox.showerror("Error", f"Video init failed:\n{e}")
                self.btn_run.config(state=tk.NORMAL)
                self.vs_var.set("Status: init failed")
                self.sv.set("Ready - init failed")
                return

        # ── Start sampling with threading.Event signalling ──
        _cm = self.cm_var.get()
        _sp = self.sp_var.get()
        _chart = self.chart

        self._stop_evt.clear()
        self._pause_evt.set()  # not paused
        self.sampling = True
        self.btn_run.config(state=tk.DISABLED)
        self.btn_pause.config(state=tk.NORMAL)
        self.btn_stop.config(state=tk.NORMAL)
        self.btn_settings.config(state=tk.NORMAL if _chart else tk.DISABLED)
        self.btn_start.config(state=tk.DISABLED)
        self.vs_var.set("Status: Running...")
        self.sv.set("Sampling...")
        self._log("[Control] Started.", "info")
        threading.Thread(target=self._sample_loop,
                         args=(_cm, _sp, _chart),
                         daemon=True).start()

    def _v_pause(self) -> None:
        """Toggle pause/resume via threading.Event — thread-safe."""
        if not self.sampling:
            return
        if self._pause_evt.is_set():
            # Currently running → pause
            self._pause_evt.clear()
            self.btn_run.config(state=tk.NORMAL)
            self.btn_pause.config(state=tk.DISABLED)
            self.btn_stop.config(state=tk.NORMAL)
            self.vs_var.set("Status: Paused")
            self.sv.set("Sampling paused")
            self._log("[Control] Paused.", "info")
        else:
            # Currently paused → resume
            self._pause_evt.set()
            self.btn_run.config(state=tk.DISABLED)
            self.btn_pause.config(state=tk.NORMAL)
            self.btn_stop.config(state=tk.NORMAL)
            self.vs_var.set("Status: Running...")
            self.sv.set("Sampling...")
            self._log("[Control] Resumed.", "info")

    def _v_stop(self) -> None:
        """Signal the sampling thread to exit via threading.Event."""
        self._stop_evt.set()
        self._pause_evt.set()  # unblock if paused, so thread can exit
        self.btn_run.config(state=tk.DISABLED)
        self.btn_pause.config(state=tk.DISABLED)
        self.btn_stop.config(state=tk.DISABLED)
        self.vs_var.set("Status: Stopping...")
        self.sv.set("Stopping...")
        self._log("[Control] Stop requested.", "info")

    def _sample_loop(self, cm: str, sp: str, chart) -> None:
        """Background sampling loop using threading.Event for pause/stop.

        - _stop_evt.is_set()  → exit loop, call _on_samp_done
        - _pause_evt.wait()   → blocks thread when paused (zero CPU)

        Chart mapping (self.csources) is read live on the main thread
        inside _chart_update, so Settings changes apply immediately.
        """
        engine = get_ocr_engine(cm, sp)
        boxes = self.boxes

        while not self._stop_evt.is_set():
            # Block here while paused (releases GIL, zero CPU)
            self._pause_evt.wait()
            if self._stop_evt.is_set():
                break

            t0 = time.perf_counter()
            try:
                ts = format_timestamp()
                regions = ocr_multiple_regions(boxes, engine=engine,
                                               content_mode=cm, speed_mode=sp, settle=False)
            except Exception as e:
                self.root.after(0, self._log, f"Sample error: {e}", "error")
                for _ in range(10):
                    if self._stop_evt.is_set():
                        break
                    time.sleep(0.01)
                continue

            s = TimedSample(timestamp=ts, regions=regions)
            self.samples.append(s)
            self.sc += 1

            self.root.after(0, self._update_disp, ts, regions)
            if chart is not None:
                self.root.after(0, self._chart_update, chart, ts, regions)

            # Wait until next sample interval, checking stop event frequently
            elapsed = time.perf_counter() - t0
            rem = SAMPLE_INTERVAL - elapsed
            if rem > 0:
                deadline = time.perf_counter() + rem
                while time.perf_counter() < deadline:
                    if self._stop_evt.is_set():
                        break
                    time.sleep(min(0.05, deadline - time.perf_counter()))

        self.root.after(0, self._on_samp_done)

    def _chart_update(self, chart, ts: str, regions: list) -> None:
        """Called on MAIN thread — reads self.csources live so Settings
        changes take effect immediately without restarting sampling."""
        try:
            chart.add_sample_mapped(ts, regions, self.csources, flush_gui=False)
        except Exception as e:
            self._log(f"Chart update error: {e}", "error")

    def _update_disp(self, ts: str, regions: list) -> None:
        cols = "  |  ".join(f"R{i}: {format_region_display(t)}" for i, t in enumerate(regions, 1))
        line = f"[{self.sc:04d}] {ts}  |  {cols}"
        self._log(line, "info")
        self.sc_var.set(f"Samples: {self.sc}")
        self.sv.set(f"Sampling... {self.sc} samples")
        # Update the live result display below video controls
        self.live_var.set(line)

    def _on_samp_done(self) -> None:
        """Called on main thread when the sampling loop exits (stopped)."""
        self.btn_run.config(state=tk.DISABLED)
        self.btn_pause.config(state=tk.DISABLED)
        self.btn_stop.config(state=tk.DISABLED)
        self.btn_save.config(state=tk.NORMAL if self.samples else tk.DISABLED)
        self.btn_start.config(state=tk.NORMAL)
        self.sampling = False
        self.vs_var.set(f"Status: Stopped ({len(self.samples)} samples)")
        self.sv.set(f"Done - {len(self.samples)} samples")
        self.live_var.set(f"(stopped — {len(self.samples)} samples total)")
        self._log("-" * 55, "info")
        self._log(f"Stopped. Total samples: {len(self.samples)}", "info")
        if self.chart:
            try:
                self.chart.close()
            except Exception:
                pass

    def _chart_set(self) -> None:
        if not self.chart:
            messagebox.showinfo("Hint", "No real-time chart active.")
            return

        # Pause sampling while configuring
        was_run = self._pause_evt.is_set()
        if was_run:
            self._pause_evt.clear()
            self.btn_run.config(state=tk.NORMAL)
            self.btn_pause.config(state=tk.DISABLED)
            self.vs_var.set("Status: Paused (settings)")
            self.sv.set("Chart mapping settings...")

        nm = self._gui_chart_mapping_dialog(len(self.csources), self.rc, self.csources)
        if nm is not None:
            self.csources = nm
            self.chart.update_mapping(nm, self.rc)
            self._log("[Settings] Chart mapping updated.", "info")
        self._log("[Settings] Done. Click Run to continue.", "info")
        self.sv.set("Settings done - click Run")

    def _gui_chart_mapping_dialog(
        self, chart_count: int, region_count: int, current: list
    ) -> list | None:
        """GUI dialog (Toplevel) for configuring chart ↔ region mapping."""
        mapping = [
            current[i] if i < len(current) else i
            for i in range(chart_count)
        ]
        for i in range(chart_count):
            mapping[i] = max(0, min(mapping[i], region_count - 1))

        result: list | None = None

        dlg = tk.Toplevel(self.root)
        dlg.title("Chart Mapping Settings")
        dlg.transient(self.root)
        dlg.resizable(False, False)
        dlg.configure(bg=CB)

        ttk.Label(dlg, text="Map each chart channel to an OCR region:",
                  font=FH, background=CB).pack(padx=20, pady=(15, 10))

        # Region choices: 1..region_count
        region_choices = [str(i) for i in range(1, region_count + 1)]
        vars_list: list[tk.StringVar] = []

        for ci in range(chart_count):
            row = ttk.Frame(dlg)
            row.pack(fill=tk.X, padx=20, pady=3)
            ttk.Label(row, text=f"Chart {ci + 1}  →  Region",
                      width=12).pack(side=tk.LEFT)
            var = tk.StringVar(value=str(mapping[ci] + 1))
            cb = ttk.Combobox(row, textvariable=var, values=region_choices,
                              state="readonly", width=5)
            cb.pack(side=tk.LEFT, padx=4)
            vars_list.append(var)

        # Buttons
        btn_frame = ttk.Frame(dlg)
        btn_frame.pack(pady=(12, 15))

        def on_apply() -> None:
            nonlocal result
            result = [int(v.get()) - 1 for v in vars_list]
            dlg.destroy()

        def on_cancel() -> None:
            dlg.destroy()

        ttk.Button(btn_frame, text="Apply", command=on_apply,
                   style="Accent.TButton").pack(side=tk.LEFT, padx=6)
        ttk.Button(btn_frame, text="Cancel", command=on_cancel).pack(side=tk.LEFT, padx=6)

        dlg.grab_set()
        self.root.wait_window(dlg)
        return result

    def _save_vdata(self) -> None:
        if not self.samples:
            messagebox.showinfo("Hint", "No data to save.")
            return
        if not messagebox.askyesno("Save Data",
                                   f"Save {len(self.samples)} samples?\n\n"
                                   "Will generate both CSV and Excel files."):
            return
        dn = f"video_ocr_{time.strftime('%Y%m%d_%H%M%S')}"
        ps = tk.filedialog.asksaveasfilename(
            parent=self.root, title="Save Data (base name, .csv & .xlsx generated)",
            initialfile=dn, filetypes=[("Supported", "*.csv;*.xlsx"), ("CSV", "*.csv")])
        if not ps:
            return
        base = Path(ps).with_suffix("")
        try:
            cp, xp = save_timed_both(self.samples, self.rc, base)
            self._log(f"Saved CSV:   {cp.resolve()}", "info")
            self._log(f"Saved Excel: {xp.resolve()}", "info")
            messagebox.showinfo("Saved",
                                f"Data saved:\n\nCSV:  {cp.resolve()}\nExcel: {xp.resolve()}")
            self.sv.set(f"Saved -> {cp.name} / {xp.name}")
        except Exception as e:
            self._log(f"Save failed: {e}", "error")
            messagebox.showerror("Save Failed", str(e))

    # ── Output / Logging ───────────────────────────────────
    def _redirect_output(self) -> None:
        import builtins
        orig = builtins.print

        def gp(*args, **kwargs):
            orig(*args, **kwargs)
            txt = " ".join(str(a) for a in args)
            self._log(txt, "print")

        builtins.print = gp

    def _log(self, msg: str, tag: str = "info") -> None:
        self.ot.insert(tk.END, msg + "\n")
        colors = {"info": CT, "warn": CW, "error": CD, "success": CS, "print": "#555"}
        c = colors.get(tag, CT)
        ls = self.ot.index("end-2l")
        le = self.ot.index("end-1c")
        tn = f"t_{tag}"
        self.ot.tag_configure(tn, foreground=c)
        self.ot.tag_add(tn, ls, le)
        self.ot.see(tk.END)
        self.root.update_idletasks()

    def _on_exit(self) -> None:
        if self.sampling:
            if not messagebox.askyesno("Confirm Exit", "Video sampling in progress. Exit?"):
                return
            self._stop_evt.set()
            self._pause_evt.set()  # unblock if paused
            self.sampling = False
        if self.chart:
            try:
                self.chart.close()
            except Exception:
                pass
        self.root.destroy()

    def run(self) -> None:
        self.root.update_idletasks()
        w, h = self.root.winfo_width(), self.root.winfo_height()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.root.geometry(f"+{(sw-w)//2}+{(sh-h)//2}")
        self.root.mainloop()


def main() -> int:
    OCRGuiApp().run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
