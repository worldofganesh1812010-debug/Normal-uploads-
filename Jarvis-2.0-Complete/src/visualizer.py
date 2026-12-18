"""Tkinter interface: main window, neon orb and floating desktop indicator.

All widgets are touched ONLY on the main thread. Workers send events through ui_q.
"""
import math
import os
import queue
import random
import time
import tkinter as tk

import config

BG = "#05070d"
PANEL = "#0b1020"
CYAN = "#00e5ff"
TEXT = "#cfe9ff"
DIM = "#5b6b85"
KEY = "#010102"      # colour made fully transparent on the floating orb

STATE_TEXT = {
    "starting": "Starting...",
    "idle": "Say \"Jarvis\"",
    "listening": "Listening...",
    "processing": "Thinking...",
    "speaking": "Speaking...",
    "followup": "Ready for next command",
    "disabled": "Stopped - press Start",
    "error": "Problem - see message",
}

# Logo palette: cyan -> blue -> magenta (bottom-right), like the JARVIS logo
_STOPS = [(0.00, (0, 229, 255)), (0.30, (40, 120, 255)), (0.55, (60, 70, 255)),
          (0.75, (210, 60, 255)), (0.90, (60, 90, 255)), (1.00, (0, 229, 255))]


def _grad(p):
    p %= 1.0
    for (a, ca), (b, cb) in zip(_STOPS, _STOPS[1:]):
        if a <= p <= b:
            k = (p - a) / (b - a)
            return tuple(ca[i] + (cb[i] - ca[i]) * k for i in range(3))
    return _STOPS[0][1]


def _hex(rgb, f=1.0, floor=(2, 4, 10)):
    r, g, b = (max(floor[i], min(255, int(rgb[i] * f))) for i in range(3))
    return f"#{r:02x}{g:02x}{b:02x}"


class Orb:
    """Neon ring + waveform drawn with plain Canvas items (items are reused, never recreated)."""
    SEG = 24
    BAR_PROFILE = [0.28, 0.45, 0.70, 1.0, 0.70, 0.45, 0.28]

    def __init__(self, canvas, cx, cy, r):
        self.c, self.cx, self.cy, self.r = canvas, cx, cy, r
        self.layers = []   # (width, brightness)
        self.arcs = []
        ext = 360 / self.SEG
        for width, bright in ((r * 0.16, 0.18), (r * 0.09, 0.45), (r * 0.035, 1.25)):
            row = []
            for i in range(self.SEG):
                a = canvas.create_arc(cx - r, cy - r, cx + r, cy + r, start=i * ext,
                                      extent=ext + 1.5, style="arc", width=max(1, width),
                                      outline="#000000")
                row.append(a)
            self.arcs.append((row, bright))
        n = len(self.BAR_PROFILE)
        self.gap = r * 0.18
        bw = r * 0.10
        self.bars_glow = [canvas.create_line(0, 0, 0, 0, width=bw * 2.2, capstyle="round",
                                             fill="#06304a") for _ in range(n)]
        self.bars = [canvas.create_line(0, 0, 0, 0, width=bw, capstyle="round", fill=CYAN)
                     for _ in range(n)]
        self.heights = [0.2] * n
        self.level = 0.0

    def draw(self, state, level, t):
        c, r = self.c, self.r
        # ---- ring ----
        if state == "disabled":
            bright, rot = 0.35, 0.0
        elif state == "idle":
            bright, rot = 0.65 + 0.25 * math.sin(t * 1.6), 0.0      # breathing
        elif state == "processing":
            bright, rot = 1.0, t * 0.35                                # slow rotation
        else:
            bright, rot = 1.0, 0.0
        for row, lb in self.arcs:
            for i, item in enumerate(row):
                rgb = _grad(i / self.SEG + rot)
                if state == "disabled":
                    rgb = (90, 110, 140)
                c.itemconfigure(item, outline=_hex(rgb, bright * lb))

        # ---- waveform ----
        self.level += (level - self.level) * 0.35
        n = len(self.bars)
        for i in range(n):
            prof = self.BAR_PROFILE[i]
            if state == "listening" or state == "followup":
                target = 0.15 + prof * min(1.0, self.level * 1.8) * (0.75 + 0.25 * random.random())
            elif state == "speaking":   # simulated, not synced to real audio
                target = 0.25 + 0.55 * prof * (0.5 + 0.5 * math.sin(t * 9 + i * 1.3))
            elif state == "processing":
                target = 0.2 + 0.3 * prof * (0.5 + 0.5 * math.sin(t * 4 - i * 0.8))
            elif state == "disabled":
                target = 0.12
            else:
                target = 0.12 + 0.30 * prof * (0.85 + 0.15 * math.sin(t * 1.6))
            self.heights[i] += (target - self.heights[i]) * 0.4
            x = self.cx + (i - (n - 1) / 2) * self.gap
            h = max(r * 0.04, self.heights[i] * r * 0.62)
            c.coords(self.bars[i], x, self.cy - h, x, self.cy + h)
            c.coords(self.bars_glow[i], x, self.cy - h, x, self.cy + h)
            col = (120, 140, 160) if state == "disabled" else _grad(0.02 + i * 0.012)
            c.itemconfigure(self.bars[i], fill=_hex(col, 1.15))
            c.itemconfigure(self.bars_glow[i], fill=_hex(col, 0.22))


class FloatingOrb:
    def __init__(self, root, on_show, on_exit):
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.configure(bg=KEY)
        try:
            self.win.attributes("-transparentcolor", KEY)
        except tk.TclError:
            pass
        size = 120
        self.canvas = tk.Canvas(self.win, width=size, height=size, bg=KEY,
                                highlightthickness=0, bd=0)
        self.canvas.pack()
        self.orb = Orb(self.canvas, size / 2, size / 2, size * 0.36)
        sw = root.winfo_screenwidth()
        self.win.geometry(f"{size}x{size}+{sw - size - 30}+60")
        self._drag = (0, 0)
        self.canvas.bind("<ButtonPress-1>", self._start)
        self.canvas.bind("<B1-Motion>", self._move)
        self.canvas.bind("<Double-Button-1>", lambda e: on_show())
        menu = tk.Menu(self.win, tearoff=0)
        menu.add_command(label="Show JARVIS", command=on_show)
        menu.add_command(label="Hide orb", command=self.hide)
        menu.add_separator()
        menu.add_command(label="Exit", command=on_exit)
        self.canvas.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))
        self.visible = True

    def _start(self, e):
        self._drag = (e.x, e.y)

    def _move(self, e):
        x = self.win.winfo_x() + e.x - self._drag[0]
        y = self.win.winfo_y() + e.y - self._drag[1]
        self.win.geometry(f"+{x}+{y}")

    def set_on_top(self, on):
        self.win.attributes("-topmost", bool(on))

    def show(self):
        self.win.deiconify()
        self.visible = True

    def hide(self):
        self.win.withdraw()
        self.visible = False


class App:
    def __init__(self, ui_q, settings, on_toggle, on_exit, on_setting):
        self.q = ui_q
        self.settings = settings
        self.on_toggle, self.on_exit, self.on_setting = on_toggle, on_exit, on_setting
        self.state = "starting"
        self.level = 0.0
        self.listening_enabled = True
        self.t0 = time.monotonic()

        self.root = tk.Tk()
        self.root.title("JARVIS")
        self.root.configure(bg=BG)
        self.root.geometry("380x560")
        self.root.resizable(False, False)
        if os.path.exists(config.ICON_ICO):
            try:
                self.root.iconbitmap(config.ICON_ICO)
            except tk.TclError:
                pass
        self.root.protocol("WM_DELETE_WINDOW", self._close_window)
        self._build()

        self.floating = FloatingOrb(self.root, self.show_main, self.request_exit)
        self.floating.set_on_top(settings.get("orb_on_top", True))
        if not settings.get("floating_orb", True):
            self.floating.hide()

    # ---------------- layout ----------------
    def _build(self):
        head = tk.Frame(self.root, bg=BG)
        head.pack(fill="x", padx=16, pady=(14, 4))
        self.logo_img = None
        if os.path.exists(config.LOGO_SMALL_PNG):
            try:
                self.logo_img = tk.PhotoImage(file=config.LOGO_SMALL_PNG)
                tk.Label(head, image=self.logo_img, bg=BG).pack(side="left")
            except tk.TclError:
                pass
        tk.Label(head, text="JARVIS", fg=CYAN, bg=BG,
                 font=("Segoe UI", 20, "bold")).pack(side="left", padx=10)
        mic = tk.Frame(head, bg=BG)
        mic.pack(side="right")
        self.mic_dot = tk.Canvas(mic, width=12, height=12, bg=BG, highlightthickness=0)
        self.mic_dot.pack(side="left")
        self.mic_dot_item = self.mic_dot.create_oval(2, 2, 11, 11, fill=DIM, outline="")
        self.mic_label = tk.Label(mic, text="Mic", fg=DIM, bg=BG, font=("Segoe UI", 9))
        self.mic_label.pack(side="left", padx=4)

        self.canvas = tk.Canvas(self.root, width=240, height=240, bg=BG, highlightthickness=0)
        self.canvas.pack(pady=(6, 0))
        self.orb = Orb(self.canvas, 120, 120, 88)

        self.state_label = tk.Label(self.root, text=STATE_TEXT["starting"], fg=TEXT, bg=BG,
                                    font=("Segoe UI", 13))
        self.state_label.pack(pady=(4, 0))
        self.heard_label = tk.Label(self.root, text="", fg=DIM, bg=BG, font=("Segoe UI", 9),
                                    wraplength=340)
        self.heard_label.pack(pady=(2, 8))

        box = tk.Frame(self.root, bg=PANEL, padx=12, pady=8)
        box.pack(fill="x", padx=16)
        tk.Label(box, text="Settings", fg=CYAN, bg=PANEL,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.vars = {}
        for key, label in (("floating_orb", "Show floating orb"),
                           ("orb_on_top", "Keep orb on top"),
                           ("start_with_windows", "Start with Windows"),
                           ("speak_confirmations", "Speak confirmations")):
            v = tk.BooleanVar(value=bool(self.settings.get(key, True)))
            self.vars[key] = v
            tk.Checkbutton(box, text=label, variable=v, fg=TEXT, bg=PANEL,
                           selectcolor=BG, activebackground=PANEL, activeforeground=TEXT,
                           font=("Segoe UI", 9), anchor="w",
                           command=lambda k=key: self._setting(k)).pack(fill="x")

        btns = tk.Frame(self.root, bg=BG)
        btns.pack(fill="x", padx=16, pady=12)
        self.toggle_btn = tk.Button(btns, text="Stop", width=12, command=self._toggle,
                                    bg="#0f2a40", fg=TEXT, activebackground="#16405f",
                                    relief="flat", font=("Segoe UI", 10, "bold"))
        self.toggle_btn.pack(side="left")
        tk.Button(btns, text="Exit", width=12, command=self.request_exit, bg="#3a1020",
                  fg=TEXT, activebackground="#5a1830", relief="flat",
                  font=("Segoe UI", 10, "bold")).pack(side="right")

    # ---------------- callbacks ----------------
    def _setting(self, key):
        val = self.vars[key].get()
        self.settings[key] = val
        if key == "floating_orb":
            self.floating.show() if val else self.floating.hide()
        elif key == "orb_on_top":
            self.floating.set_on_top(val)
        self.on_setting(key, val)

    def _toggle(self):
        self.set_enabled(not self.listening_enabled)
        self.on_toggle(self.listening_enabled)

    def set_enabled(self, enabled):
        self.listening_enabled = enabled
        self.toggle_btn.configure(text="Stop" if enabled else "Start")

    def _close_window(self):
        # Closing the window keeps JARVIS running in the floating orb.
        if self.floating.visible:
            self.root.withdraw()
        else:
            self.request_exit()

    def show_main(self):
        self.root.deiconify()
        self.root.lift()

    def request_exit(self):
        self.on_exit()

    # ---------------- loops ----------------
    def _poll(self):
        try:
            while True:
                ev = self.q.get_nowait()
                kind = ev[0]
                if kind == "state":
                    self.state = ev[1]
                    self.state_label.configure(text=STATE_TEXT.get(ev[1], ev[1]))
                    if ev[1] == "disabled":
                        self.set_enabled(False)
                    elif ev[1] == "idle":
                        self.set_enabled(True)
                elif kind == "level":
                    self.level = ev[1]
                elif kind == "heard":
                    self.heard_label.configure(text=f"Heard: \"{ev[1]}\"")
                elif kind == "mic":
                    ok, msg = ev[1], ev[2]
                    self.mic_dot.itemconfigure(self.mic_dot_item,
                                               fill="#22dd88" if ok else "#ff4466")
                    self.mic_label.configure(text="Mic on" if ok else "Mic error",
                                             fg=TEXT if ok else "#ff8899")
                    if not ok:
                        self.heard_label.configure(text=msg)
                elif kind == "error":
                    self.state_label.configure(text=STATE_TEXT["error"])
                    self.heard_label.configure(text=ev[1], fg="#ff8899")
                elif kind == "quit":
                    self.root.destroy()
                    return
        except queue.Empty:
            pass
        self.root.after(config.UI_POLL_MS, self._poll)

    def _animate(self):
        t = time.monotonic() - self.t0
        if self.root.state() != "withdrawn":
            self.orb.draw(self.state, self.level, t)
        if self.floating.visible:
            self.floating.orb.draw(self.state, self.level, t)
        self.root.after(int(1000 / config.ANIM_FPS), self._animate)

    def run(self):
        self.root.after(config.UI_POLL_MS, self._poll)
        self.root.after(50, self._animate)
        self.root.mainloop()
