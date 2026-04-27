import tkinter as tk
from tkinter import ttk
import time
import threading

# ── FSM LOGIC ────────────────────────────────────────────────────────────────

STATES = [
    {"name": "NS_GREEN",  "bin": "00", "ns": "GREEN",  "ew": "RED",    "dur": 30},
    {"name": "NS_YELLOW", "bin": "01", "ns": "YELLOW", "ew": "RED",    "dur": 5},
    {"name": "EW_GREEN",  "bin": "10", "ns": "RED",    "ew": "GREEN",  "dur": 30},
    {"name": "EW_YELLOW", "bin": "11", "ns": "RED",    "ew": "YELLOW", "dur": 5},
]

LIGHT_COLORS = {"GREEN": "#22c55e", "YELLOW": "#eab308", "RED": "#ef4444"}
OFF_COLOR = "#2a2a2a"

def next_state_logic(s):
    Q1 = (s >> 1) & 1
    Q0 = s & 1
    D1 = Q1 ^ Q0
    D0 = 0 if Q0 else 1
    return (D1 << 1) | D0


# ── MAIN APP ─────────────────────────────────────────────────────────────────

class TrafficFSMApp:
    def __init__(self, root):
        self.root = root
        self.root.title("EEC383 — FSM Traffic Light Controller")
        self.root.configure(bg="#1e1e2e")
        self.root.resizable(False, False)

        self.state_idx = 0
        self.elapsed = 0.0
        self.running = False
        self.speed = 5
        self.cycle = 0
        self.log_lines = []

        self._build_ui()
        self._update_ui()

    # ── UI BUILDER ────────────────────────────────────────────────────────────

    def _build_ui(self):
        PAD = {"padx": 10, "pady": 8}

        # ── Header
        hdr = tk.Frame(self.root, bg="#12121f")
        hdr.pack(fill="x")
        tk.Label(hdr, text="FSM Traffic Light Controller",
                 font=("Arial", 16, "bold"), fg="#e0e0ff", bg="#12121f",
                 pady=12).pack()
        tk.Label(hdr, text="EEC383 Digital Systems — Moore Machine Simulation",
                 font=("Arial", 10), fg="#888aaa", bg="#12121f",
                 pady=2).pack()

        # ── Main content
        main = tk.Frame(self.root, bg="#1e1e2e")
        main.pack(padx=16, pady=12)

        left = tk.Frame(main, bg="#1e1e2e")
        left.pack(side="left", padx=(0, 16))

        right = tk.Frame(main, bg="#1e1e2e")
        right.pack(side="left", fill="both", expand=True)

        # ── Intersection canvas
        self.canvas = tk.Canvas(left, width=300, height=300,
                                bg="#3a3a3a", highlightthickness=0,
                                bd=0, relief="flat")
        self.canvas.pack()
        self._draw_intersection()

        # ── Controls
        ctrl = tk.Frame(left, bg="#1e1e2e")
        ctrl.pack(pady=(12, 0), fill="x")

        btn_style = {"font": ("Arial", 11, "bold"), "relief": "flat",
                     "cursor": "hand2", "padx": 14, "pady": 6, "bd": 0}

        self.btn_play = tk.Button(ctrl, text="▶  Play",
                                  bg="#2563eb", fg="white",
                                  command=self._toggle_play, **btn_style)
        self.btn_play.pack(side="left", padx=(0, 6))

        tk.Button(ctrl, text="⏭  Step", bg="#374151", fg="white",
                  command=self._step, **btn_style).pack(side="left", padx=(0, 6))

        tk.Button(ctrl, text="↺  Reset", bg="#374151", fg="white",
                  command=self._reset, **btn_style).pack(side="left")

        # ── Speed
        spd = tk.Frame(left, bg="#1e1e2e")
        spd.pack(pady=(10, 0), fill="x")
        tk.Label(spd, text="Speed:", fg="#aaa", bg="#1e1e2e",
                 font=("Arial", 10)).pack(side="left")
        self.speed_var = tk.IntVar(value=5)
        self.speed_label = tk.Label(spd, text="5x", fg="#e0e0ff",
                                    bg="#1e1e2e", font=("Arial", 10, "bold"),
                                    width=4)
        self.speed_label.pack(side="right")
        tk.Scale(spd, from_=1, to=30, orient="horizontal",
                 variable=self.speed_var, command=self._on_speed,
                 bg="#1e1e2e", fg="#aaa", troughcolor="#374151",
                 highlightthickness=0, sliderrelief="flat",
                 length=160, showvalue=False).pack(side="left", padx=6)

        # ── Right panel: state info + truth table + log
        self._build_state_card(right)
        self._build_truth_table(right)
        self._build_log(right)

    def _build_state_card(self, parent):
        card = tk.Frame(parent, bg="#12121f", bd=0)
        card.pack(fill="x", pady=(0, 10))

        tk.Label(card, text="CURRENT STATE", font=("Arial", 9),
                 fg="#666", bg="#12121f", anchor="w").pack(anchor="w", padx=12, pady=(10, 0))

        row = tk.Frame(card, bg="#12121f")
        row.pack(fill="x", padx=12, pady=4)

        self.lbl_state = tk.Label(row, text="NS_GREEN",
                                  font=("Arial", 20, "bold"),
                                  fg="#22c55e", bg="#12121f", anchor="w")
        self.lbl_state.pack(side="left")

        self.lbl_bin = tk.Label(row, text="Q1Q0 = 00",
                                font=("Courier", 12),
                                fg="#888", bg="#12121f", anchor="e")
        self.lbl_bin.pack(side="right")

        # Timer bar
        bar_bg = tk.Frame(card, bg="#2a2a3a", height=10, bd=0)
        bar_bg.pack(fill="x", padx=12, pady=(0, 4))
        bar_bg.pack_propagate(False)
        self.timer_canvas = tk.Canvas(bar_bg, height=10, bg="#2a2a3a",
                                      highlightthickness=0, bd=0)
        self.timer_canvas.pack(fill="both", expand=True)

        self.lbl_timer = tk.Label(card, text="30s remaining",
                                   font=("Arial", 10), fg="#666", bg="#12121f",
                                   anchor="w")
        self.lbl_timer.pack(anchor="w", padx=12, pady=(0, 4))

        # NS / EW lights row
        lrow = tk.Frame(card, bg="#12121f")
        lrow.pack(fill="x", padx=12, pady=(4, 12))

        def dir_cell(parent, label):
            f = tk.Frame(parent, bg="#1e1e2e", padx=10, pady=8)
            f.pack(side="left", fill="x", expand=True, padx=(0, 6))
            tk.Label(f, text=label, font=("Arial", 9), fg="#666",
                     bg="#1e1e2e").pack(anchor="w")
            dot_frame = tk.Frame(f, bg="#1e1e2e")
            dot_frame.pack(anchor="w")
            dot = tk.Canvas(dot_frame, width=14, height=14, bg="#1e1e2e",
                            highlightthickness=0)
            dot.pack(side="left")
            lbl = tk.Label(dot_frame, text="GREEN", font=("Arial", 12, "bold"),
                           fg="#22c55e", bg="#1e1e2e")
            lbl.pack(side="left", padx=4)
            return dot, lbl

        self.ns_dot, self.ns_lbl = dir_cell(lrow, "North–South")
        self.ew_dot, self.ew_lbl = dir_cell(lrow, "East–West")

    def _build_truth_table(self, parent):
        tk.Label(parent, text="STATE TRANSITION TRUTH TABLE",
                 font=("Arial", 9), fg="#666", bg="#1e1e2e",
                 anchor="w").pack(anchor="w", pady=(0, 4))

        cols = ("State", "Q1Q0", "Next State", "D1D0", "NS", "EW")
        data = [
            ("NS_GREEN",  "00", "NS_YELLOW",  "01", "GREEN",  "RED"),
            ("NS_YELLOW", "01", "EW_GREEN",   "10", "YELLOW", "RED"),
            ("EW_GREEN",  "10", "EW_YELLOW",  "11", "RED",    "GREEN"),
            ("EW_YELLOW", "11", "NS_GREEN",   "00", "RED",    "YELLOW"),
        ]

        style = ttk.Style()
        style.theme_use("default")
        style.configure("Dark.Treeview",
                        background="#12121f", foreground="#e0e0ff",
                        fieldbackground="#12121f", rowheight=26,
                        font=("Arial", 10))
        style.configure("Dark.Treeview.Heading",
                        background="#2563eb", foreground="white",
                        font=("Arial", 10, "bold"), relief="flat")
        style.map("Dark.Treeview",
                  background=[("selected", "#1d4ed8")],
                  foreground=[("selected", "white")])

        self.tree = ttk.Treeview(parent, columns=cols, show="headings",
                                  height=4, style="Dark.Treeview")
        widths = [100, 55, 100, 55, 70, 70]
        for col, w in zip(cols, widths):
            self.tree.heading(col, text=col)
            self.tree.column(col, width=w, anchor="center")

        self.tree_ids = []
        for row in data:
            iid = self.tree.insert("", "end", values=row)
            self.tree_ids.append(iid)

        self.tree.pack(fill="x", pady=(0, 10))

    def _build_log(self, parent):
        tk.Label(parent, text="EXECUTION LOG",
                 font=("Arial", 9), fg="#666", bg="#1e1e2e",
                 anchor="w").pack(anchor="w", pady=(0, 4))

        log_frame = tk.Frame(parent, bg="#12121f")
        log_frame.pack(fill="both", expand=True)

        scrollbar = tk.Scrollbar(log_frame)
        scrollbar.pack(side="right", fill="y")

        self.log_text = tk.Text(log_frame, height=6, bg="#12121f",
                                fg="#aaa", font=("Courier", 10),
                                yscrollcommand=scrollbar.set,
                                relief="flat", bd=0, state="disabled",
                                wrap="none")
        self.log_text.pack(fill="both", expand=True, padx=8, pady=6)
        scrollbar.config(command=self.log_text.yview)

        self.log_text.tag_config("highlight", foreground="#22c55e")
        self.log_text.tag_config("yellow",    foreground="#eab308")
        self.log_text.tag_config("red",       foreground="#ef4444")
        self.log_text.tag_config("dim",       foreground="#555")

    # ── INTERSECTION DRAWING ──────────────────────────────────────────────────

    def _draw_intersection(self):
        C = self.canvas
        C.delete("all")

        # Roads
        C.create_rectangle(0, 120, 300, 180, fill="#555", outline="")
        C.create_rectangle(120, 0, 180, 300, fill="#555", outline="")

        # Road markings
        for x in range(20, 115, 30):
            C.create_rectangle(x, 148, x+18, 152, fill="#FFD700", outline="")
        for x in range(185, 290, 30):
            C.create_rectangle(x, 148, x+18, 152, fill="#FFD700", outline="")
        for y in range(20, 115, 30):
            C.create_rectangle(148, y, 152, y+18, fill="#FFD700", outline="")
        for y in range(185, 290, 30):
            C.create_rectangle(148, y, 152, y+18, fill="#FFD700", outline="")

        # Compass labels
        for txt, x, y in [("N", 150, 10), ("S", 150, 290),
                           ("W", 10, 150), ("E", 290, 150)]:
            C.create_text(x, y, text=txt, fill="#aaa",
                          font=("Arial", 10, "bold"))

        # Traffic light poles & heads
        self.bulbs = {}
        self._draw_light(C, 90, 60, "ns", "vertical")    # NS top-left
        self._draw_light(C, 215, 240, "ns", "vertical")  # NS bot-right
        self._draw_light(C, 60, 215, "ew", "vertical")   # EW left
        self._draw_light(C, 240, 90, "ew", "vertical")   # EW right

    def _draw_light(self, C, x, y, direction, _):
        box_w, box_h = 24, 62
        rx, ry = x - box_w//2, y - box_h//2
        C.create_rectangle(rx, ry, rx+box_w, ry+box_h,
                            fill="#1a1a1a", outline="#444", width=1)
        centers = [ry+12, ry+31, ry+50]
        labels = ["r", "y", "g"]
        key_map = {("ns", "r"): "ns_red", ("ns", "y"): "ns_yellow",
                   ("ns", "g"): "ns_green", ("ew", "r"): "ew_red",
                   ("ew", "y"): "ew_yellow", ("ew", "g"): "ew_green"}
        for cy, lbl in zip(centers, labels):
            key = key_map[(direction, lbl)]
            oid = C.create_oval(rx+3, cy-8, rx+21, cy+8,
                                fill=OFF_COLOR, outline="")
            if key not in self.bulbs:
                self.bulbs[key] = []
            self.bulbs[key].append(oid)

    def _set_light(self, direction, color):
        on_key = f"{direction}_{color.lower()}"
        for sub in ["red", "yellow", "green"]:
            key = f"{direction}_{sub}"
            fill = LIGHT_COLORS.get(sub.upper(), OFF_COLOR) if key == on_key else OFF_COLOR
            for oid in self.bulbs.get(key, []):
                self.canvas.itemconfig(oid, fill=fill)

    def _draw_dot(self, canvas_widget, color):
        canvas_widget.delete("all")
        canvas_widget.create_oval(2, 2, 12, 12, fill=color, outline="")

    # ── UI UPDATE ─────────────────────────────────────────────────────────────

    def _update_ui(self):
        s = STATES[self.state_idx]
        ns_color = LIGHT_COLORS[s["ns"]]
        ew_color = LIGHT_COLORS[s["ew"]]
        state_color = "#22c55e" if s["ns"] == "GREEN" or s["ew"] == "GREEN" else \
                      "#eab308" if "YELLOW" in (s["ns"], s["ew"]) else "#ef4444"

        self.lbl_state.config(text=s["name"], fg=state_color)
        self.lbl_bin.config(text=f"Q1Q0 = {s['bin']}")

        remaining = max(0, s["dur"] - self.elapsed)
        pct = remaining / s["dur"]
        self.lbl_timer.config(text=f"{int(remaining)}s remaining")

        W = self.timer_canvas.winfo_width() or 340
        self.timer_canvas.delete("all")
        bar_color = LIGHT_COLORS[s["ns"]] if s["ns"] != "RED" else LIGHT_COLORS[s["ew"]]
        self.timer_canvas.create_rectangle(0, 0, W * pct, 10,
                                           fill=bar_color, outline="")

        self.ns_lbl.config(text=s["ns"], fg=ns_color)
        self.ew_lbl.config(text=s["ew"], fg=ew_color)
        self._draw_dot(self.ns_dot, ns_color)
        self._draw_dot(self.ew_dot, ew_color)

        self._set_light("ns", s["ns"])
        self._set_light("ew", s["ew"])

        for i, iid in enumerate(self.tree_ids):
            tag = "active" if i == self.state_idx else ""
            self.tree.item(iid, tags=(tag,))
        self.tree.tag_configure("active", background="#1d4ed8", foreground="white")

    def _add_log(self):
        s = STATES[self.state_idx]
        line = f"[Cycle {self.cycle:>3}]  {s['name']:<12}  NS:{s['ns']:<7} EW:{s['ew']:<7} ({s['dur']}s)\n"
        color = "highlight" if "GREEN" in (s["ns"], s["ew"]) else \
                "yellow" if "YELLOW" in (s["ns"], s["ew"]) else "dim"
        self.log_text.config(state="normal")
        self.log_text.insert("end", line, color)
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    # ── CONTROLS ─────────────────────────────────────────────────────────────

    def _toggle_play(self):
        self.running = not self.running
        self.btn_play.config(
            text="⏸  Pause" if self.running else "▶  Play",
            bg="#16a34a" if self.running else "#2563eb"
        )
        if self.running:
            self._tick()

    def _step(self):
        self.running = False
        self.btn_play.config(text="▶  Play", bg="#2563eb")
        self._transition()
        self._update_ui()

    def _reset(self):
        self.running = False
        self.btn_play.config(text="▶  Play", bg="#2563eb")
        self.state_idx = 0
        self.elapsed = 0
        self.cycle = 0
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.config(state="disabled")
        self._add_log()
        self._update_ui()

    def _on_speed(self, val):
        self.speed = int(val)
        self.speed_label.config(text=f"{self.speed}x")

    def _transition(self):
        self.state_idx = next_state_logic(self.state_idx)
        self.elapsed = 0
        self.cycle += 1
        self._add_log()

    def _tick(self):
        if not self.running:
            return
        interval_ms = 100
        dt = (interval_ms / 1000) * self.speed
        self.elapsed += dt
        if self.elapsed >= STATES[self.state_idx]["dur"]:
            self._transition()
        self._update_ui()
        self.root.after(interval_ms, self._tick)


# ── ENTRY POINT ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    root = tk.Tk()
    app = TrafficFSMApp(root)
    root.mainloop()
