"""
route_finder_app.py  -  Karachi Bus Route Finder  (Tkinter GUI)
================================================================
Run:    python route_finder_app.py
Needs:  Python 3.8+ (Tkinter comes with the normal Windows / macOS installer;
        on Ubuntu:  sudo apt install python3-tk).  No pip packages needed.

Keep route_engine.py in the same folder - it holds all the DSA code.

How to use
  * Type in From / To (suggestions appear - that is the Trie), press Find Route.
  * Or click on the map:  left-click = From,  right-click = To,
    double-click a stop = live bus board for that stop.
  * Scroll = zoom, drag = pan, hover a stop = next buses.
"""
from __future__ import annotations

import math
import tkinter as tk
from datetime import datetime
from tkinter import ttk

from route_engine import (BusNetwork, COAST, STOPS, fmt_dur, fmt_time, parse_time)

# ----------------------------------------------------------------- theme ----
BG, PANEL, CARD, CARD_HI = "#0b1220", "#111a2e", "#18243f", "#22345c"
TEXT, MUTED, ACCENT, WARN = "#e8eefc", "#8fa3c8", "#2dd4bf", "#fbbf24"
LAND, SEA, SEA_EDGE = "#0f1a2d", "#0a2a4a", "#1c5d92"
FONT, FONT_B, FONT_S = ("Segoe UI", 10), ("Segoe UI", 10, "bold"), ("Segoe UI", 9)
FONT_H = ("Segoe UI", 18, "bold")


def blend(c1, c2, a):
    """Mix colour c1 over c2 with opacity a (0..1) - Tk has no alpha channel."""
    r1, g1, b1 = (int(c1[i:i + 2], 16) for i in (1, 3, 5))
    r2, g2, b2 = (int(c2[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (round(r1 * a + r2 * (1 - a)), round(g1 * a + g2 * (1 - a)),
                              round(b1 * a + b2 * (1 - a)))


def on_color(hex_color):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return "#0b1220" if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "#ffffff"


def now_minutes():
    d = datetime.now()
    return d.hour * 60 + d.minute


def plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


# --------------------------------------------------------- scrollable frame --
class ScrollFrame(tk.Frame):
    def __init__(self, master, bg=PANEL):
        super().__init__(master, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.inner.bind("<Configure>",
                        lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb.pack(side="right", fill="y")
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.bind_all(seq, self._wheel, add="+")

    def _inside(self, widget):
        while widget is not None:
            if widget is self:
                return True
            widget = getattr(widget, "master", None)
        return False

    def _wheel(self, e):
        try:
            w = self.winfo_containing(e.x_root, e.y_root)
        except (KeyError, tk.TclError):
            return
        if not self._inside(w):
            return
        if e.num == 4:
            self.canvas.yview_scroll(-2, "units")
        elif e.num == 5:
            self.canvas.yview_scroll(2, "units")
        else:
            self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def clear(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.canvas.yview_moveto(0)


def bind_tree(widget, seq, fn):
    widget.bind(seq, fn)
    for c in widget.winfo_children():
        bind_tree(c, seq, fn)


# ------------------------------------------------- autocomplete entry (Trie) --
class AutoEntry(tk.Frame):
    def __init__(self, master, net, on_submit=None, on_change=None):
        super().__init__(master, bg=PANEL)
        self.net, self.on_submit, self.on_change = net, on_submit, on_change
        self.var = tk.StringVar()
        self.entry = tk.Entry(self, textvariable=self.var, font=("Segoe UI", 11), bg=CARD, fg=TEXT,
                              insertbackground=ACCENT, relief="flat", highlightthickness=2,
                              highlightbackground=CARD_HI, highlightcolor=ACCENT)
        self.entry.pack(fill="x", ipady=7)
        self.lb = None
        self.entry.bind("<KeyRelease>", self._key)
        self.entry.bind("<Down>", lambda e: self._move(1))
        self.entry.bind("<Up>", lambda e: self._move(-1))
        self.entry.bind("<Escape>", lambda e: self._hide())
        self.entry.bind("<Return>", self._enter)
        self.entry.bind("<FocusOut>", lambda e: self.after(180, self._hide))

    # public
    def get(self):
        return self.net.resolve(self.var.get())

    def set(self, name):
        self.var.set(name)
        self._hide()
        if self.on_change:
            self.on_change()

    # internals
    def _key(self, e):
        if e.keysym in ("Up", "Down", "Return", "Escape", "Tab", "Shift_L", "Shift_R"):
            return
        names = self.net.suggest_names(self.var.get(), 6)
        if not names or (len(names) == 1 and names[0].lower() == self.var.get().strip().lower()):
            self._hide()
        else:
            self._show(names)
        if self.on_change:
            self.on_change()

    def _show(self, names):
        top = self.winfo_toplevel()
        if self.lb is None:
            self.lb = tk.Listbox(top, font=FONT, bg=CARD_HI, fg=TEXT, selectbackground=ACCENT,
                                 selectforeground="#06231f", relief="flat", activestyle="none",
                                 highlightthickness=1, highlightbackground=ACCENT, borderwidth=0)
            self.lb.bind("<ButtonRelease-1>", self._click)
        self.lb.delete(0, "end")
        for n in names:
            self.lb.insert("end", "  " + n)
        x = self.winfo_rootx() - top.winfo_rootx()
        y = self.winfo_rooty() - top.winfo_rooty() + self.winfo_height()
        self.lb.configure(height=len(names))
        self.lb.place(x=x, y=y, width=self.winfo_width())
        self.lb.lift()

    def _hide(self):
        if self.lb is not None:
            self.lb.place_forget()

    def _move(self, d):
        if self.lb is None or not self.lb.winfo_ismapped():
            return
        cur = self.lb.curselection()
        i = (cur[0] + d) % self.lb.size() if cur else (0 if d > 0 else self.lb.size() - 1)
        self.lb.selection_clear(0, "end")
        self.lb.selection_set(i)
        self.lb.see(i)

    def _click(self, e):
        i = self.lb.nearest(e.y)
        if i >= 0:
            self.set(self.lb.get(i).strip())
            self.entry.focus_set()

    def _enter(self, e):
        if self.lb is not None and self.lb.winfo_ismapped():
            cur = self.lb.curselection()
            if cur:
                self.set(self.lb.get(cur[0]).strip())
                return
            if self.lb.size():
                self.set(self.lb.get(0).strip())
                return
        if self.on_submit:
            self.on_submit()


# ------------------------------------------------------------- the map ------
LAT0, LON0 = 24.90, 67.08
KX, KY = 111.32 * math.cos(math.radians(LAT0)), 110.57


def project(lat, lon):
    return (lon - LON0) * KX, -(lat - LAT0) * KY


class MapView(tk.Canvas):
    def __init__(self, master, app):
        super().__init__(master, bg=LAND, highlightthickness=0, cursor="arrow")
        self.app, self.net = app, app.net
        self.world = {n: project(*ll) for n, ll in STOPS.items()}
        self.scale, self.ox, self.oy, self.fit_scale = 1.0, 0.0, 0.0, 1.0
        self.journey = None        # Journey being highlighted
        self.hl_route = None       # route number highlighted from the Routes tab
        self.reach = {}            # BFS result {stop: rides}
        self.src = self.dst = None
        self.hover = None
        self._press = None
        self._moved = False
        self._fitted = False
        self.anim_pts, self.anim_len, self.anim_t = [], [], 0.0

        self.bind("<Configure>", self._resize)
        self.bind("<ButtonPress-1>", self._down)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._up)
        self.bind("<Button-3>", lambda e: self.app.on_map_click(self.nearest(e.x, e.y), 3))
        self.bind("<Button-2>", lambda e: self.app.on_map_click(self.nearest(e.x, e.y), 3))
        self.bind("<Double-Button-1>", lambda e: self.app.on_map_double(self.nearest(e.x, e.y)))
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", lambda e: (self.delete("tip"), setattr(self, "hover", None)))
        self.bind("<MouseWheel>", lambda e: self.zoom_at(e.x, e.y, 1.18 if e.delta > 0 else 1 / 1.18))
        self.bind("<Button-4>", lambda e: self.zoom_at(e.x, e.y, 1.18))
        self.bind("<Button-5>", lambda e: self.zoom_at(e.x, e.y, 1 / 1.18))

        for i, (txt, cmd) in enumerate((("+", lambda: self.zoom_at(*self.center(), 1.3)),
                                        ("\u2212", lambda: self.zoom_at(*self.center(), 1 / 1.3)),
                                        ("\u2302", self.reset_view))):
            b = tk.Button(self, text=txt, command=cmd, font=("Segoe UI", 12, "bold"), width=2,
                          bg=CARD, fg=TEXT, activebackground=CARD_HI, activeforeground=ACCENT,
                          relief="flat", cursor="hand2")
            b.place(relx=1.0, rely=1.0, x=-16, y=-16 - i * 38, anchor="se")
        self.after(33, self._tick)

    # ---- view helpers
    def center(self):
        return max(1, self.winfo_width()) / 2, max(1, self.winfo_height()) / 2

    def to_screen(self, wx, wy):
        return wx * self.scale + self.ox, wy * self.scale + self.oy

    def reset_view(self):
        W, H = max(1, self.winfo_width()), max(1, self.winfo_height())
        xs = [p[0] for p in self.world.values()]
        ys = [p[1] for p in self.world.values()]
        w, h = max(1e-6, max(xs) - min(xs)), max(1e-6, max(ys) - min(ys))
        self.scale = max(1.0, min((W - 140) / w, (H - 140) / h))
        self.fit_scale = self.scale
        self.ox = W / 2 - (min(xs) + max(xs)) / 2 * self.scale
        self.oy = H / 2 - (min(ys) + max(ys)) / 2 * self.scale
        self.redraw()

    def zoom_at(self, x, y, f):
        new = min(self.fit_scale * 30, max(self.fit_scale * 0.6, self.scale * f))
        wx, wy = (x - self.ox) / self.scale, (y - self.oy) / self.scale
        self.scale = new
        self.ox, self.oy = x - wx * new, y - wy * new
        self.redraw()

    def _resize(self, e):
        if not self._fitted and e.width > 50:
            self._fitted = True
            self.reset_view()
        else:
            self.redraw()

    def nearest(self, x, y, limit=14):
        best, bd = None, limit
        for n, (wx, wy) in self.world.items():
            sx, sy = self.to_screen(wx, wy)
            d = math.hypot(sx - x, sy - y)
            if d < bd:
                best, bd = n, d
        return best

    # ---- public state setters
    def set_journey(self, j):
        self.journey, self.hl_route = j, None
        self.anim_t = 0.0
        self.redraw()

    def set_route(self, no):
        self.hl_route, self.journey = no, None
        self.redraw()

    def set_reach(self, reach):
        self.reach = reach
        self.redraw()

    def set_endpoints(self, src, dst):
        self.src, self.dst = src, dst
        self.redraw()

    def clear(self):
        self.journey, self.hl_route, self.reach = None, None, {}
        self.redraw()

    # ---- mouse
    def _down(self, e):
        self._press, self._moved = (e.x, e.y), False

    def _drag(self, e):
        if not self._press:
            return
        dx, dy = e.x - self._press[0], e.y - self._press[1]
        if abs(dx) + abs(dy) > 3:
            self._moved = True
        if self._moved:
            self.ox += dx
            self.oy += dy
            self._press = (e.x, e.y)
            self.redraw()

    def _up(self, e):
        if self._press and not self._moved:
            self.app.on_map_click(self.nearest(e.x, e.y), 1)
        self._press = None

    def _motion(self, e):
        if self._press:
            return
        n = self.nearest(e.x, e.y)
        self.configure(cursor="hand2" if n else "arrow")
        if n == self.hover and n is None:
            return
        self.hover = n
        self.delete("tip")
        if n:
            self._tooltip(n, e.x, e.y)

    def _tooltip(self, name, x, y):
        t = now_minutes()
        lines = [name, "Buses: " + "  ".join(self.net.routes_at(name))]
        for d, ln, _ in self.net.upcoming(name, t, 3):
            lines.append(f"{ln.no} \u2192 {ln.headsign}   {fmt_time(d)}  (in {fmt_dur(d - t)})")
        txt = self.create_text(x + 16, y + 16, text="\n".join(lines), anchor="nw", fill=TEXT,
                               font=FONT_S, tags="tip")
        x1, y1, x2, y2 = self.bbox(txt)
        W, H = self.winfo_width(), self.winfo_height()
        dx = -(x2 - W + 20) if x2 > W - 10 else 0
        dy = -(y2 - y1 + 36) if y2 > H - 10 else 0
        self.move(txt, dx, dy)
        x1, y1, x2, y2 = self.bbox(txt)
        rect = self.create_rectangle(x1 - 8, y1 - 6, x2 + 8, y2 + 6, fill=CARD, outline=ACCENT,
                                     tags="tip")
        self.tag_lower(rect, txt)

    # ---- drawing
    def _label(self, x, y, text, color=TEXT, size=9, bold=False, anchor="s"):
        f = ("Segoe UI", size, "bold" if bold else "normal")
        self.create_text(x + 1, y + 1, text=text, fill=LAND, font=f, anchor=anchor)
        self.create_text(x, y, text=text, fill=color, font=f, anchor=anchor)

    def redraw(self):
        if self.winfo_width() < 50:
            return
        self.delete("all")
        W, H = self.winfo_width(), self.winfo_height()
        zoom = self.scale / self.fit_scale

        # sea
        flat = []
        for lat, lon in COAST:
            flat += self.to_screen(*project(lat, lon))
        self.create_polygon(*flat, fill=SEA, outline=SEA_EDGE, width=2)
        sx, sy = self.to_screen(*project(24.72, 67.05))
        self.create_text(sx, sy, text="A R A B I A N   S E A", fill="#2a6aa0",
                         font=("Segoe UI", 12, "italic"))

        dim = self.journey is not None or self.hl_route is not None
        j_stops = set()
        if self.journey:
            for lg in self.journey.legs:
                j_stops.update(lg.stop_names)

        # bus lines
        w = max(2, min(6, 2 + zoom * 0.8))
        for r in self.net.routes:
            pts = []
            for s in r["stops"]:
                pts += self.to_screen(*self.world[s])
            on = self.hl_route == r["no"]
            col = r["color"] if (not dim or on) else blend(r["color"], LAND, 0.22)
            self.create_line(*pts, fill=col, width=w + (3 if on else 0), capstyle="round",
                             joinstyle="round")

        # BFS reachable halo
        ring = {1: "#2dd4bf", 2: "#fbbf24", 3: "#f472b6", 4: "#a78bfa"}
        for s, k in self.reach.items():
            if k == 0:
                continue
            x, y = self.to_screen(*self.world[s])
            self.create_oval(x - 13, y - 13, x + 13, y + 13, outline=ring.get(k, "#fff"), width=3)

        # highlighted journey (drawn on top of the lines)
        self.anim_pts = []
        if self.journey:
            for lg in self.journey.legs:
                pts = []
                for s in lg.stop_names:
                    pts += self.to_screen(*self.world[s])
                self.create_line(*pts, fill="#050a14", width=w + 7, capstyle="round", joinstyle="round")
                self.create_line(*pts, fill="#ffffff", width=w + 4, capstyle="round", joinstyle="round")
                self.create_line(*pts, fill=lg.line.color, width=w + 1, capstyle="round",
                                 joinstyle="round")
                for i in range(0, len(pts), 2):
                    self.anim_pts.append((pts[i], pts[i + 1]))
            self.anim_len = [0.0]
            for a, b in zip(self.anim_pts, self.anim_pts[1:]):
                self.anim_len.append(self.anim_len[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))

        # stops
        r0 = 4 + min(4, (zoom - 1) * 1.6)
        for n, (wx, wy) in self.world.items():
            x, y = self.to_screen(wx, wy)
            if x < -40 or y < -40 or x > W + 40 or y > H + 40:
                continue
            deg = len(self.net.routes_at(n))
            hub = deg >= 2
            onj = n in j_stops
            rr = r0 + (2 if hub else 0) + (2 if onj else 0)
            fill = ACCENT if onj else ("#ffffff" if hub else "#cbd5e1")
            if dim and not onj:
                fill = blend(fill, LAND, 0.45)
            self.create_oval(x - rr, y - rr, x + rr, y + rr, fill=fill, outline="#050a14", width=2)
            if onj or deg >= 3 or zoom >= 1.6 or n in (self.src, self.dst):
                self._label(x, y - rr - 4, n, TEXT if (onj or not dim) else MUTED,
                            9 + (1 if zoom > 3 else 0), onj)

        # A / B pins
        for name, letter, col in ((self.src, "A", "#22c55e"), (self.dst, "B", "#ef4444")):
            if name:
                x, y = self.to_screen(*self.world[name])
                self.create_oval(x - 12, y - 12, x + 12, y + 12, fill=col, outline="#ffffff", width=2)
                self.create_text(x, y, text=letter, fill="#ffffff", font=("Segoe UI", 10, "bold"))

        # legend / hint
        self.create_text(14, H - 12, anchor="sw", fill=MUTED, font=FONT_S,
                         text="Left-click: set FROM   \u2022   Right-click: set TO   \u2022   "
                              "Double-click: live board   \u2022   Scroll: zoom   \u2022   Drag: pan")
        if self.reach:
            self.create_text(14, 14, anchor="nw", fill=TEXT, font=FONT_B,
                             text="Reachable stops (BFS):  \u25CF 1 bus   \u25CF 2 buses   \u25CF 3+ buses")
        self.create_text(W - 14, 12, anchor="ne", fill=blend(MUTED, LAND, 0.7), font=FONT_S,
                         text="Schematic map \u2022 sample timetable data")

    # ---- moving bus along the highlighted journey
    def _tick(self):
        self.delete("bus")
        if self.journey and len(self.anim_pts) > 1 and self.anim_len[-1] > 0:
            self.anim_t = (self.anim_t + 0.006) % 1.0
            target = self.anim_t * self.anim_len[-1]
            i = 1
            while i < len(self.anim_len) - 1 and self.anim_len[i] < target:
                i += 1
            seg = max(1e-6, self.anim_len[i] - self.anim_len[i - 1])
            f = min(1.0, max(0.0, (target - self.anim_len[i - 1]) / seg))
            (x1, y1), (x2, y2) = self.anim_pts[i - 1], self.anim_pts[i]
            x, y = x1 + (x2 - x1) * f, y1 + (y2 - y1) * f
            self.create_oval(x - 11, y - 11, x + 11, y + 11, outline=WARN, width=1, tags="bus")
            self.create_oval(x - 7, y - 7, x + 7, y + 7, fill=WARN, outline="#050a14", width=2,
                             tags="bus")
        self.after(33, self._tick)


# ------------------------------------------------------------ main app ------
class App:
    def __init__(self):
        self.net = BusNetwork()
        self.root = tk.Tk()
        self.root.title("Karachi Route Finder")
        self.root.geometry("1320x800")
        self.root.minsize(1060, 640)
        self.root.configure(bg=BG)
        self.journeys, self.cards, self.selected = [], [], None
        self.board_stop = None

        self._style()
        self._header()
        body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True)
        left = tk.Frame(body, bg=PANEL, width=440)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        self.map = MapView(body, self)
        self.map.pack(side="left", fill="both", expand=True)

        self.nb = ttk.Notebook(left)
        self.nb.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        self._tab_plan()
        self._tab_board()
        self._tab_routes()

        self.status = tk.Label(self.root, text="Ready \u2022 choose where you are going",
                               anchor="w", bg=BG, fg=MUTED, font=FONT_S, padx=12, pady=5)
        self.status.pack(fill="x", side="bottom")
        self._tick_count = 0
        self._tick()

    # ---- styling
    def _style(self):
        st = ttk.Style(self.root)
        st.theme_use("clam")
        st.configure("TNotebook", background=PANEL, borderwidth=0)
        st.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(14, 8),
                     font=FONT_B, borderwidth=0)
        st.map("TNotebook.Tab", background=[("selected", CARD)], foreground=[("selected", ACCENT)])
        st.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT,
                     rowheight=30, borderwidth=0, font=FONT)
        st.configure("Treeview.Heading", background=PANEL, foreground=MUTED, font=FONT_B,
                     relief="flat")
        st.map("Treeview", background=[("selected", CARD_HI)], foreground=[("selected", "#ffffff")])
        st.configure("Vertical.TScrollbar", background=CARD_HI, troughcolor=PANEL,
                     bordercolor=PANEL, arrowcolor=MUTED, relief="flat")

    def _header(self):
        h = tk.Frame(self.root, bg="#0a1424", height=62)
        h.pack(fill="x")
        h.pack_propagate(False)
        tk.Label(h, text="\U0001F68C", bg="#0a1424", font=("Segoe UI Emoji", 22)).pack(
            side="left", padx=(16, 6))
        box = tk.Frame(h, bg="#0a1424")
        box.pack(side="left")
        tk.Label(box, text="Karachi Route Finder", bg="#0a1424", fg=TEXT, font=FONT_H).pack(anchor="w")
        tk.Label(box, text="Find your bus \u2022 see timings \u2022 know where it starts",
                 bg="#0a1424", fg=MUTED, font=FONT_S).pack(anchor="w")
        self.clock = tk.Label(h, text="", bg="#0a1424", fg=ACCENT, font=("Segoe UI", 16, "bold"))
        self.clock.pack(side="right", padx=18)
        self.date = tk.Label(h, text="", bg="#0a1424", fg=MUTED, font=FONT_S)
        self.date.pack(side="right")

    def _button(self, master, text, cmd, primary=False):
        bg, fg = (ACCENT, "#04211d") if primary else (CARD_HI, TEXT)
        b = tk.Button(master, text=text, command=cmd, font=FONT_B, bg=bg, fg=fg, relief="flat",
                      activebackground=blend(bg, "#ffffff", 0.85), activeforeground=fg,
                      cursor="hand2", padx=12, pady=7, borderwidth=0)
        hover = blend(bg, "#ffffff", 0.85)
        b.bind("<Enter>", lambda e: b.configure(bg=hover))
        b.bind("<Leave>", lambda e: b.configure(bg=bg))
        return b

    def _lbl(self, master, text, **kw):
        return tk.Label(master, text=text, bg=kw.pop("bg", PANEL), fg=kw.pop("fg", MUTED),
                        font=kw.pop("font", FONT_S), **kw)

    # ---- tab 1: plan
    def _tab_plan(self):
        f = tk.Frame(self.nb, bg=PANEL)
        self.nb.add(f, text="  Plan trip  ")
        self._lbl(f, "FROM", font=FONT_B).pack(anchor="w", padx=16, pady=(14, 3))
        self.from_ent = AutoEntry(f, self.net, self.find, self._endpoints_changed)
        self.from_ent.pack(fill="x", padx=16)
        row = tk.Frame(f, bg=PANEL)
        row.pack(fill="x", padx=16, pady=(8, 0))
        self._button(row, "\u21C5  Swap", self.swap).pack(side="left")
        self._lbl(f, "TO", font=FONT_B).pack(anchor="w", padx=16, pady=(6, 3))
        self.to_ent = AutoEntry(f, self.net, self.find, self._endpoints_changed)
        self.to_ent.pack(fill="x", padx=16)

        row = tk.Frame(f, bg=PANEL)
        row.pack(fill="x", padx=16, pady=(12, 0))
        self._lbl(row, "Leave at").pack(side="left")
        self.time_var = tk.StringVar(value="now")
        tk.Entry(row, textvariable=self.time_var, width=10, font=FONT, bg=CARD, fg=TEXT,
                 insertbackground=ACCENT, relief="flat", justify="center", highlightthickness=2,
                 highlightbackground=CARD_HI, highlightcolor=ACCENT).pack(side="left", padx=8, ipady=4)
        self._lbl(row, "(now, 19:30, 7:30 pm)").pack(side="left")
        self._button(f, "\U0001F50D  Find route", self.find, True).pack(fill="x", padx=16, pady=(12, 6))

        row = tk.Frame(f, bg=PANEL)
        row.pack(fill="x", padx=16, pady=(0, 6))
        self._lbl(row, "Explore from A:").pack(side="left")
        self.rides_var = tk.IntVar(value=1)
        for k in (1, 2, 3):
            tk.Radiobutton(row, text=f"\u2264{k} bus", variable=self.rides_var, value=k, bg=PANEL,
                           fg=TEXT, selectcolor=CARD, activebackground=PANEL, activeforeground=ACCENT,
                           font=FONT_S).pack(side="left", padx=2)
        self._button(row, "Show", self.explore).pack(side="left", padx=(6, 4))
        self._button(row, "Clear", self.clear_map).pack(side="left")

        self.results = ScrollFrame(f)
        self.results.pack(fill="both", expand=True, padx=(10, 4), pady=(4, 8))
        self._welcome()

    def _welcome(self):
        self.results.clear()
        c = tk.Frame(self.results.inner, bg=CARD)
        c.pack(fill="x", padx=6, pady=6)
        tk.Label(c, text="Where to?", bg=CARD, fg=TEXT, font=("Segoe UI", 13, "bold")).pack(
            anchor="w", padx=14, pady=(12, 2))
        tk.Label(c, justify="left", anchor="w", bg=CARD, fg=MUTED, font=FONT, wraplength=340,
                 text="Type a place (try \u201CSurjani\u201D, \u201CClifton\u201D, \u201CAirport\u201D) or "
                      "click on the map.\n\nYou will get the best buses, the time each one "
                      "leaves, where it starts from, and where to change.").pack(
            anchor="w", padx=14, pady=(0, 14))

    # ---- tab 2: live board
    def _tab_board(self):
        f = tk.Frame(self.nb, bg=PANEL)
        self.nb.add(f, text="  Live board  ")
        self._lbl(f, "BUS STOP", font=FONT_B).pack(anchor="w", padx=16, pady=(14, 3))
        self.board_ent = AutoEntry(f, self.net, self.refresh_board, None)
        self.board_ent.pack(fill="x", padx=16)
        self._button(f, "Show next buses", self.refresh_board, True).pack(fill="x", padx=16, pady=10)
        self.board_title = tk.Label(f, text="Pick a stop to see which buses come next",
                                    bg=PANEL, fg=MUTED, font=FONT, anchor="w", wraplength=390,
                                    justify="left")
        self.board_title.pack(fill="x", padx=16)
        cols = ("bus", "dir", "time", "in")
        self.board = ttk.Treeview(f, columns=cols, show="headings", selectmode="browse")
        for c, t, w in (("bus", "Bus", 50), ("dir", "Starts from \u2192 Going to", 190),
                        ("time", "Leaves", 80), ("in", "In", 70)):
            self.board.heading(c, text=t)
            self.board.column(c, width=w, anchor="w" if c == "dir" else "center")
        self.board.pack(fill="both", expand=True, padx=16, pady=10)

    def show_board(self, stop):
        self.board_stop = stop
        self.board_ent.set(stop)
        self.nb.select(1)
        self.refresh_board()

    def refresh_board(self):
        stop = self.board_ent.get()
        if not stop:
            self.board_title.configure(text="Please pick a valid stop from the suggestions.")
            return
        self.board_stop = stop
        t = now_minutes()
        self.board_title.configure(
            text=f"{stop}  \u2022  buses: {'  '.join(self.net.routes_at(stop))}", fg=TEXT,
            font=FONT_B)
        self.board.delete(*self.board.get_children())
        for d, ln, _ in self.net.upcoming(stop, t, 12):
            tag = "bus_" + ln.no
            self.board.tag_configure(tag, foreground=ln.color)
            wait = d - t
            self.board.insert("", "end", tags=(tag,), values=(
                ln.no, f"{ln.origin} \u2192 {ln.headsign}", fmt_time(d),
                "now" if wait <= 0 else fmt_dur(wait)))

    # ---- tab 3: routes
    def _tab_routes(self):
        f = tk.Frame(self.nb, bg=PANEL)
        self.nb.add(f, text="  All routes  ")
        cols = ("no", "path", "first", "last", "freq")
        self.rt = ttk.Treeview(f, columns=cols, show="headings", selectmode="browse", height=11)
        for c, t, w, a in (("no", "Bus", 46, "center"), ("path", "Route", 170, "w"),
                           ("first", "First", 62, "center"), ("last", "Last", 62, "center"),
                           ("freq", "Every", 56, "center")):
            self.rt.heading(c, text=t)
            self.rt.column(c, width=w, anchor=a)
        for r in self.net.routes:
            self.rt.tag_configure(r["no"], foreground=r["color"])
            self.rt.insert("", "end", iid=r["no"], tags=(r["no"],), values=(
                r["no"], f"{r['stops'][0]} \u2192 {r['stops'][-1]}", r["first"], r["last"],
                f"{r['freq']} min"))
        self.rt.pack(fill="x", padx=12, pady=(12, 6))
        self.rt.bind("<<TreeviewSelect>>", self._route_selected)
        self.detail = tk.Text(f, bg=CARD, fg=TEXT, font=FONT, relief="flat", wrap="word",
                              padx=12, pady=10, height=10, borderwidth=0, state="disabled")
        self.detail.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.detail.tag_configure("h", font=("Segoe UI", 12, "bold"))
        self.detail.tag_configure("m", foreground=MUTED)

    def _route_selected(self, _e=None):
        sel = self.rt.selection()
        if not sel:
            return
        r = self.net.route(sel[0])
        self.map.set_route(r["no"])
        fwd, rev = self.net.lines[r["no"]], self.net.lines[r["no"] + "-R"]
        t = now_minutes()
        d = self.detail
        d.configure(state="normal")
        d.delete("1.0", "end")
        d.insert("end", f"Bus {r['no']} \u2013 {r['name']}\n", "h")
        d.insert("end", f"Starts from {fwd.origin} \u2022 first bus {r['first']}, last bus "
                        f"{r['last']} \u2022 about every {r['freq']} min "
                        f"(more often in rush hours)\n\n", "m")
        d.insert("end", "Stops (minutes after leaving the first stop):\n", "m")
        for s, o in zip(fwd.stops, fwd.offs):
            d.insert("end", f"  {o:>3} min   {s}\n")
        for ln in (fwd, rev):
            more, tt = [], t
            for _ in range(4):
                tt = ln.next_departure(0, tt)
                more.append(fmt_time(tt))
                tt += 1
            d.insert("end", f"\nNext from {ln.origin} \u2192 {ln.headsign}:\n", "m")
            d.insert("end", "  " + "   \u2022   ".join(more) + "\n")
        d.configure(state="disabled")

    # ---- actions
    def msg(self, text, color=WARN):
        self.status.configure(text=text, fg=color)

    def _endpoints_changed(self):
        self.map.set_endpoints(self.from_ent.get(), self.to_ent.get())

    def swap(self):
        a, b = self.from_ent.var.get(), self.to_ent.var.get()
        self.from_ent.var.set(b)
        self.to_ent.var.set(a)
        self._endpoints_changed()

    def clear_map(self):
        self.map.clear()
        self.selected = None
        for c in self.cards:
            c.configure(highlightbackground=CARD)
        self.msg("Map cleared", MUTED)

    def on_map_click(self, stop, button):
        if not stop:
            return
        (self.from_ent if button == 1 else self.to_ent).set(stop)
        self.nb.select(0)
        self._endpoints_changed()
        self.msg(f"{'From' if button == 1 else 'To'}: {stop}", MUTED)

    def on_map_double(self, stop):
        if stop:
            self.show_board(stop)

    def explore(self):
        a = self.from_ent.get()
        if not a:
            self.msg("Pick a valid FROM stop first (or left-click one on the map).")
            return
        k = self.rides_var.get()
        reach = self.net.reachable(a, k)
        self.map.set_reach(reach)
        self.msg(f"From {a}: {len(reach) - 1} stops reachable with at most "
                 f"{'1 bus' if k == 1 else f'{k} buses'}", ACCENT)

    def find(self):
        a, b = self.from_ent.get(), self.to_ent.get()
        if not a or not b:
            self.msg("Choose valid FROM and TO stops from the suggestions.")
            return
        if a == b:
            self.msg("FROM and TO are the same stop.")
            return
        try:
            start = parse_time(self.time_var.get(), now_minutes())
        except ValueError as e:
            self.msg(str(e))
            return
        self.map.set_endpoints(a, b)
        self.map.reach = {}
        self.journeys = self.net.suggest(a, b, start)
        self.show_journeys(a, b)
        if self.journeys:
            self.select(0)
            self.msg(f"{plural(len(self.journeys), 'option')} found from {a} to {b}", ACCENT)
        else:
            self.map.set_journey(None)
            self.msg("No bus connection found for these stops.")

    # ---- result cards
    def show_journeys(self, a, b):
        self.results.clear()
        self.cards = []
        if not self.journeys:
            c = tk.Frame(self.results.inner, bg=CARD)
            c.pack(fill="x", padx=6, pady=6)
            tk.Label(c, text="No bus found", bg=CARD, fg=WARN, font=("Segoe UI", 12, "bold")).pack(
                anchor="w", padx=14, pady=(12, 2))
            tk.Label(c, text="These two stops are not connected by the buses in the data.",
                     bg=CARD, fg=MUTED, font=FONT, wraplength=340, justify="left").pack(
                anchor="w", padx=14, pady=(0, 12))
            return
        for i, j in enumerate(self.journeys):
            self.cards.append(self._card(i, j))

    def _card(self, i, j):
        card = tk.Frame(self.results.inner, bg=CARD, highlightthickness=2, highlightbackground=CARD,
                        cursor="hand2")
        card.pack(fill="x", padx=6, pady=6)
        top = tk.Frame(card, bg=CARD)
        top.pack(fill="x", padx=12, pady=(10, 2))
        tk.Label(top, text=j.label.upper(), bg=CARD, fg=ACCENT, font=("Segoe UI", 8, "bold")).pack(
            side="left")
        tk.Label(top, text=f"Arrive {fmt_time(j.arrive)}", bg=CARD, fg=TEXT, font=FONT_B).pack(
            side="right")
        tk.Label(card, text=fmt_dur(j.total), bg=CARD, fg=TEXT, anchor="w",
                 font=("Segoe UI", 17, "bold")).pack(fill="x", padx=12)
        sub = ("Direct bus" if j.transfers == 0 else plural(j.transfers, "change")) + \
              f"  \u2022  leave {fmt_time(j.legs[0].dep)}"
        tk.Label(card, text=sub, bg=CARD, fg=MUTED, font=FONT_S, anchor="w").pack(
            fill="x", padx=12, pady=(0, 6))

        for k, lg in enumerate(j.legs):
            row = tk.Frame(card, bg=CARD)
            row.pack(fill="x", padx=12, pady=5)
            tk.Label(row, text=lg.line.no, bg=lg.line.color, fg=on_color(lg.line.color),
                     font=("Segoe UI", 11, "bold"), width=4, pady=6).pack(side="left", anchor="n")
            info = tk.Frame(row, bg=CARD)
            info.pack(side="left", fill="x", expand=True, padx=(10, 0))
            tk.Label(info, anchor="w", justify="left", bg=CARD, fg=TEXT, font=FONT_B, wraplength=300,
                     text=f"{lg.line.stops[lg.board]}  \u2192  {lg.line.stops[lg.alight]}").pack(fill="x")
            wait = "bus is here" if lg.wait <= 0 else f"wait {fmt_dur(lg.wait)}"
            then = []
            t = lg.dep
            for _ in range(2):
                t = lg.line.next_departure(lg.board, t + 1)
                then.append(fmt_time(t))
            tk.Label(info, anchor="w", justify="left", bg=CARD, fg=MUTED, font=FONT_S,
                     wraplength=300,
                     text=(f"Leaves {fmt_time(lg.dep)} ({wait})  \u2022  arrives {fmt_time(lg.arr)}\n"
                           f"{plural(lg.n_stops, 'stop')}  \u2022  towards {lg.line.headsign}\n"
                           f"Bus starts from {lg.line.origin}  \u2022  next after: {', '.join(then)}")
                     ).pack(fill="x")
            if k < len(j.legs) - 1:
                tk.Label(card, text=f"\u21BB  Change at {lg.line.stops[lg.alight]}", bg=CARD,
                         fg=WARN, font=FONT_S, anchor="w").pack(fill="x", padx=12)
        tk.Frame(card, bg=CARD, height=8).pack()
        bind_tree(card, "<Button-1>", lambda e, n=i: self.select(n))
        return card

    def select(self, i):
        self.selected = i
        for k, c in enumerate(self.cards):
            c.configure(highlightbackground=ACCENT if k == i else CARD)
        self.map.set_journey(self.journeys[i])

    # ---- clock
    def _tick(self):
        d = datetime.now()
        self.clock.configure(text=d.strftime("%I:%M:%S %p").lstrip("0"))
        self.date.configure(text=d.strftime("%A, %d %B %Y") + "   ")
        self._tick_count += 1
        if self._tick_count % 10 == 0 and self.board_stop and self.nb.index("current") == 1:
            self.refresh_board()
        self.root.after(1000, self._tick)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    try:                                    # sharper text on Windows high-DPI screens
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App().run()
