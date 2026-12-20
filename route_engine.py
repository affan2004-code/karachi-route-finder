"""
route_engine.py  -  DSA core of the Karachi Route Finder
=========================================================

No GUI code lives here, so this file can be tested and explained on its own.

Data structures / algorithms used (good for your viva / report):

  * Graph (adjacency list, dict of dicts)   -> bus stops = vertices, bus hops = edges
  * Hash maps (dict / set)                  -> O(1) stop and line lookup
  * Trie (prefix tree)                      -> stop-name autocomplete while typing
  * Binary search (bisect)                  -> "next bus after time t" in a sorted timetable
  * Min-heap / priority queue (heapq)       -> Dijkstra, and k-way merge of upcoming buses
  * Time-dependent Dijkstra                 -> earliest-arrival / fewest-transfer journeys
  * BFS (queue / deque)                     -> "which stops can I reach within N bus rides?"

IMPORTANT: the stops are real Karachi places, but the bus numbers, stop order and
timings below are SAMPLE DATA for the project.  Replace STOPS / ROUTES with real
data (from your own survey, Sindh Mass Transit, People's Bus Service, etc.) and the
whole app keeps working unchanged.
"""
from __future__ import annotations

import heapq
import math
import re
from bisect import bisect_left
from collections import deque
from dataclasses import dataclass

# --------------------------------------------------------------------------
#  1. DATA  (edit this section to use real data)
# --------------------------------------------------------------------------

# name: (latitude, longitude)
STOPS = {
    "Surjani Town":      (25.0300, 67.0480),
    "North Karachi":     (24.9870, 67.0720),
    "Nagan Chowrangi":   (24.9690, 67.0640),
    "North Nazimabad":   (24.9390, 67.0400),
    "Board Office":      (24.9170, 67.0430),
    "Nazimabad":         (24.9150, 67.0290),
    "Lasbela":           (24.8840, 67.0260),
    "Numaish":           (24.8740, 67.0330),
    "Liaquatabad":       (24.9020, 67.0480),
    "Water Pump":        (24.9280, 67.0780),
    "Sohrab Goth":       (24.9480, 67.1250),
    "Orangi Town":       (24.9500, 66.9900),
    "Lyari":             (24.8700, 66.9970),
    "Keamari":           (24.8350, 66.9800),
    "Tower":             (24.8450, 67.0080),
    "Saddar":            (24.8590, 67.0100),
    "Teen Talwar":       (24.8230, 67.0330),
    "DHA Phase 2":       (24.8050, 67.0750),
    "Sea View":          (24.8000, 67.0350),
    "Karsaz":            (24.8670, 67.0870),
    "Tariq Road":        (24.8740, 67.0610),
    "NIPA Chowrangi":    (24.9170, 67.0930),
    "Johar Mor":         (24.9180, 67.1220),
    "Safoora Chowrangi": (24.9420, 67.1400),
    "Airport":           (24.9060, 67.1610),
    "Malir Halt":        (24.8920, 67.1850),
    "Landhi":            (24.8500, 67.2050),
    "Korangi Crossing":  (24.8340, 67.1330),
}

# Other names people use -> real stop name (used by the search box)
ALIASES = {
    "Clifton": "Teen Talwar", "Gulshan-e-Iqbal": "NIPA Chowrangi",
    "Gulistan-e-Jauhar": "Johar Mor", "Jinnah Airport": "Airport",
    "DHA": "DHA Phase 2", "Orangi": "Orangi Town", "Surjani": "Surjani Town",
    "Malir": "Malir Halt", "Korangi": "Korangi Crossing", "PECHS": "Tariq Road",
    "Seaview": "Sea View", "Karachi Port": "Keamari", "Nipa": "NIPA Chowrangi",
    "Safoora": "Safoora Chowrangi", "Nagan": "Nagan Chowrangi",
    "Karsaz Road": "Karsaz", "Mazar-e-Quaid": "Numaish",
}

# no, name, colour, first bus, last bus (from the first stop), headway in minutes,
# average bus speed km/h, stops in order.
ROUTES = [
    dict(no="GL", name="Green Line BRT", color="#22c55e", first="06:00", last="22:00",
         freq=8, speed=30,
         stops=["Surjani Town", "North Karachi", "Nagan Chowrangi", "North Nazimabad",
                "Board Office", "Nazimabad", "Lasbela", "Numaish"]),
    dict(no="RL", name="Red Line BRT", color="#ef4444", first="06:00", last="22:00",
         freq=10, speed=30,
         stops=["Malir Halt", "Airport", "Karsaz", "Tariq Road", "Numaish"]),
    dict(no="2K", name="University Road", color="#3b82f6", first="05:45", last="21:30",
         freq=12, speed=20,
         stops=["Safoora Chowrangi", "Johar Mor", "NIPA Chowrangi", "Karsaz",
                "Tariq Road", "Numaish", "Saddar"]),
    dict(no="9B", name="Orangi - Numaish", color="#f97316", first="05:30", last="21:00",
         freq=15, speed=18,
         stops=["Orangi Town", "North Nazimabad", "Nazimabad", "Liaquatabad", "Numaish"]),
    dict(no="G3", name="Keamari - Lasbela", color="#a855f7", first="06:00", last="21:30",
         freq=12, speed=18,
         stops=["Keamari", "Tower", "Saddar", "Numaish", "Lasbela"]),
    dict(no="C1", name="Clifton Shuttle", color="#06b6d4", first="07:00", last="22:30",
         freq=20, speed=22,
         stops=["Saddar", "Teen Talwar", "DHA Phase 2", "Sea View"]),
    dict(no="5C", name="Landhi - Saddar", color="#eab308", first="05:30", last="21:00",
         freq=15, speed=20,
         stops=["Landhi", "Korangi Crossing", "DHA Phase 2", "Teen Talwar", "Saddar"]),
    dict(no="W8", name="Sohrab Goth - Saddar", color="#ec4899", first="05:45", last="21:15",
         freq=15, speed=18,
         stops=["Sohrab Goth", "Water Pump", "Liaquatabad", "Lasbela", "Saddar"]),
    dict(no="AX", name="Airport Express", color="#84cc16", first="06:30", last="23:00",
         freq=25, speed=28,
         stops=["Airport", "Karsaz", "Saddar", "Tower"]),
    dict(no="L10", name="Orangi - Keamari", color="#14b8a6", first="06:00", last="20:30",
         freq=20, speed=18,
         stops=["Orangi Town", "Lyari", "Keamari"]),
    dict(no="M1", name="Landhi - Airport", color="#818cf8", first="06:00", last="21:00",
         freq=20, speed=22,
         stops=["Landhi", "Malir Halt", "Airport"]),
]

# Karachi coastline (lat, lon) - only used to draw the sea on the map
COAST = [(24.60, 66.78), (24.86, 66.82), (24.84, 66.90), (24.80, 66.96), (24.82, 66.985),
         (24.79, 67.00), (24.785, 67.04), (24.775, 67.10), (24.79, 67.14),
         (24.78, 67.22), (24.80, 67.32), (24.60, 67.32)]

# --- model constants ------------------------------------------------------
ROAD_FACTOR = 1.35          # road distance = straight line * 1.35
DWELL = 1                   # minutes a bus waits at each stop
TRANSFER_BUFFER = 2         # minutes to get off one bus and walk to the next
MAX_RIDES = 4               # never plan more than 4 buses
PEAK_HOURS = ((7 * 60, 10 * 60), (16 * 60, 20 * 60))   # buses come more often
DAY = 24 * 60


# --------------------------------------------------------------------------
#  2. SMALL HELPERS
# --------------------------------------------------------------------------
def haversine(a, b):
    """Great-circle distance in km between two (lat, lon) points."""
    r = 6371.0
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp = p2 - p1
    dl = math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def hhmm(text):
    h, m = text.split(":")
    return int(h) * 60 + int(m)


def fmt_time(t):
    """Minutes since midnight -> '7:05 PM' (adds '(+1d)' after midnight)."""
    t = int(round(t))
    day, mm = divmod(t, DAY)
    h, m = divmod(mm, 60)
    ap = "AM" if h < 12 else "PM"
    s = f"{h % 12 or 12}:{m:02d} {ap}"
    return s + (f" (+{day}d)" if day else "")


def fmt_dur(m):
    m = int(round(m))
    if m < 60:
        return f"{m} min"
    return f"{m // 60} h {m % 60:02d} min"


def parse_time(text, now):
    """'now', '7:30 pm', '19:30', '7pm' -> minutes since midnight."""
    s = text.strip().lower()
    if s in ("", "now"):
        return now
    m = re.match(r"^(\d{1,2})\s*[:.]\s*(\d{2})\s*(am|pm)?$", s) or \
        re.match(r"^(\d{1,2})()\s*(am|pm)$", s)
    if not m:
        raise ValueError("Use a time like 'now', '19:30' or '7:30 pm'")
    h = int(m.group(1))
    mi = int(m.group(2)) if m.group(2) else 0
    ap = m.group(3)
    if ap == "pm" and h < 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    if h > 23 or mi > 59:
        raise ValueError("That is not a valid time")
    return h * 60 + mi


# --------------------------------------------------------------------------
#  3. TRIE  (autocomplete)
# --------------------------------------------------------------------------
class _TrieNode:
    __slots__ = ("kids", "targets")

    def __init__(self):
        self.kids = {}
        self.targets = set()     # canonical stop names that end below/at this node


class Trie:
    """Prefix tree.  Every *word* of a name is inserted, so typing 'iqbal' or
    'chow' finds 'Gulshan-e-Iqbal' / 'Nagan Chowrangi' too."""

    def __init__(self):
        self.root = _TrieNode()

    def insert(self, key, target):
        words = [w for w in re.split(r"[\s\-]+", key.lower()) if w]
        for w in words:
            node = self.root
            for ch in w:
                node = node.kids.setdefault(ch, _TrieNode())
                node.targets.add(target)

    def search(self, prefix, limit=8):
        prefix = prefix.strip().lower()
        if not prefix:
            return []
        # Multi-word query: match the first word in the trie, filter by the rest
        parts = prefix.split()
        node = self.root
        for ch in parts[0]:
            node = node.kids.get(ch)
            if node is None:
                return []
        found = [t for t in node.targets if all(p in t.lower() for p in parts[1:])]
        found.sort(key=lambda n: (not n.lower().startswith(prefix), len(n), n))
        return found[:limit]


# --------------------------------------------------------------------------
#  4. LINES  (one direction of a route = one 'Line')
# --------------------------------------------------------------------------
def build_departures(first, last, freq, offset=0):
    """Sorted list of departure minutes from the first stop of a line."""
    out, t = [], first + offset
    while t <= last + offset:
        out.append(t)
        peak = any(a <= t % DAY < b for a, b in PEAK_HOURS)
        t += max(3, round(freq * 0.7)) if peak else freq
    return out


class Line:
    """A bus running in ONE direction.  offs[i] = minutes after leaving the
    first stop that the bus is at stop i; deps = sorted departures from stop 0."""

    def __init__(self, lid, route, reverse):
        self.id = lid
        self.no = route["no"]
        self.name = route["name"]
        self.color = route["color"]
        self.freq = route["freq"]
        self.stops = route["stops"][::-1] if reverse else list(route["stops"])
        self.offs = [0]
        acc = 0.0
        for a, b in zip(self.stops, self.stops[1:]):
            km = haversine(STOPS[a], STOPS[b]) * ROAD_FACTOR
            acc += max(2.0, km / route["speed"] * 60) + DWELL
            self.offs.append(max(self.offs[-1] + 1, int(round(acc))))
        self.deps = build_departures(hhmm(route["first"]), hhmm(route["last"]),
                                     route["freq"], 3 if reverse else 0)

    @property
    def origin(self):
        return self.stops[0]

    @property
    def headsign(self):
        return self.stops[-1]

    def next_departure(self, idx, t):
        """First time >= t at which this bus leaves stop number idx.
        Binary search on the sorted timetable: O(log n)."""
        off = self.offs[idx]
        day, local = divmod(int(math.ceil(t)) - off, DAY)
        i = bisect_left(self.deps, local)
        if i < len(self.deps):
            return day * DAY + self.deps[i] + off
        return (day + 1) * DAY + self.deps[0] + off     # first bus tomorrow


@dataclass
class Leg:
    line: Line
    board: int          # index of boarding stop in line.stops
    alight: int         # index of alighting stop
    ready: int          # when the passenger was at the boarding stop
    dep: int
    arr: int

    @property
    def wait(self):
        return self.dep - self.ready

    @property
    def n_stops(self):
        return self.alight - self.board

    @property
    def stop_names(self):
        return self.line.stops[self.board:self.alight + 1]


@dataclass
class Journey:
    legs: list
    start: int
    label: str = ""

    @property
    def arrive(self):
        return self.legs[-1].arr

    @property
    def total(self):
        return self.arrive - self.start

    @property
    def transfers(self):
        return len(self.legs) - 1

    def signature(self):
        return tuple((lg.line.id, lg.board, lg.alight, lg.dep) for lg in self.legs)


# --------------------------------------------------------------------------
#  5. THE NETWORK  (graph + algorithms)
# --------------------------------------------------------------------------
class BusNetwork:
    def __init__(self, stops=None, routes=None, aliases=None):
        self.stops = dict(stops or STOPS)
        self.routes = list(routes or ROUTES)
        self.aliases = dict(aliases if aliases is not None else ALIASES)

        self.lines = {}                         # line id -> Line
        self.at_stop = {s: [] for s in self.stops}   # stop -> [(line id, index)]
        self.adj = {s: {} for s in self.stops}       # GRAPH: stop -> {stop: [(route no, minutes)]}
        self.trie = Trie()
        self._lower = {}                        # lower-case name -> canonical

        for r in self.routes:
            for rev in (False, True):
                lid = f"{r['no']}{'-R' if rev else ''}"
                ln = Line(lid, r, rev)
                self.lines[lid] = ln
                for i, s in enumerate(ln.stops):
                    self.at_stop[s].append((lid, i))
                for i in range(len(ln.stops) - 1):
                    u, v = ln.stops[i], ln.stops[i + 1]
                    self.adj[u].setdefault(v, []).append((ln.no, ln.offs[i + 1] - ln.offs[i]))

        for s in self.stops:
            self.trie.insert(s, s)
            self._lower[s.lower()] = s
        for a, s in self.aliases.items():
            self.trie.insert(a, s)
            self._lower[a.lower()] = s

    # ---- lookup ----------------------------------------------------------
    def suggest_names(self, text, limit=8):
        return self.trie.search(text, limit)

    def resolve(self, text):
        """Typed text -> canonical stop name, or None if ambiguous / unknown."""
        s = text.strip().lower()
        if s in self._lower:
            return self._lower[s]
        hits = self.trie.search(s, 2)
        return hits[0] if len(hits) == 1 else None

    def routes_at(self, stop):
        """Distinct route numbers serving a stop (sorted)."""
        return sorted({self.lines[lid].no for lid, _ in self.at_stop[stop]})

    def route(self, no):
        return next(r for r in self.routes if r["no"] == no)

    # ---- Dijkstra (time dependent) ------------------------------------------
    def plan(self, src, dst, start, mode="fastest"):
        """Best journey from src to dst leaving at minute `start`.

        mode 'fastest'  : earliest arrival, ties -> fewer buses
        mode 'fewest'   : fewest buses,     ties -> earlier arrival

        Vertices are stops.  An 'edge' is a whole bus ride: from the stop where we
        board to ANY later stop of that line.  Its cost depends on the clock
        (we wait for the next bus - found by binary search), so this is Dijkstra
        with a min-heap over earliest-arrival labels.
        """
        if src == dst or src not in self.stops or dst not in self.stops:
            return None

        def key(arr, rides):
            return (arr, rides) if mode == "fastest" else (rides, arr)

        arr, rides, pred = {src: start}, {src: 0}, {}
        heap, tie = [(key(start, 0), 0, src)], 1
        done = set()
        while heap:
            _, _, u = heapq.heappop(heap)
            if u in done:
                continue
            done.add(u)
            if u == dst:
                break
            r = rides[u]
            if r >= MAX_RIDES:
                continue
            t = arr[u]
            ready = t if u == src else t + TRANSFER_BUFFER
            for lid, idx in self.at_stop[u]:
                ln = self.lines[lid]
                if idx == len(ln.stops) - 1:
                    continue                       # terminus: nobody boards here
                dep = ln.next_departure(idx, ready)
                for j in range(idx + 1, len(ln.stops)):
                    v = ln.stops[j]
                    if v in done:
                        continue
                    a = dep + ln.offs[j] - ln.offs[idx]
                    if v not in arr or key(a, r + 1) < key(arr[v], rides[v]):
                        arr[v], rides[v] = a, r + 1
                        pred[v] = (u, lid, idx, j, ready, dep, a)
                        heapq.heappush(heap, (key(a, r + 1), tie, v))
                        tie += 1
        if dst not in pred:
            return None
        legs, v = [], dst
        while v != src:
            u, lid, idx, j, ready, dep, a = pred[v]
            legs.append(Leg(self.lines[lid], idx, j, ready, dep, a))
            v = u
        legs.reverse()
        return Journey(legs, start)

    def suggest(self, src, dst, start):
        """Up to 3 different options: fastest, fewest transfers, and 'leave later'."""
        options = []
        for mode, st, label in (("fastest", start, "Fastest"),
                                ("fewest", start, "Fewest transfers"),
                                ("fastest", start + 20, "If you leave 20 min later")):
            j = self.plan(src, dst, st, mode)
            if not j:
                continue
            j.label = label
            dup = next((o for o in options if o.signature() == j.signature()), None)
            if dup:
                if label != "If you leave 20 min later" and label not in dup.label:
                    dup.label += " + " + label.lower()
                continue
            options.append(j)
        return options

    # ---- BFS ----------------------------------------------------------------
    def reachable(self, src, max_rides):
        """BFS over 'bus rides': {stop: minimum number of buses needed}."""
        dist, q = {src: 0}, deque([src])
        while q:
            u = q.popleft()
            if dist[u] == max_rides:
                continue
            for lid, idx in self.at_stop[u]:
                for v in self.lines[lid].stops[idx + 1:]:
                    if v not in dist:
                        dist[v] = dist[u] + 1
                        q.append(v)
        return dist

    # ---- Min-heap k-way merge --------------------------------------------------
    def upcoming(self, stop, t, n=8):
        """Next n buses at a stop, from ALL lines, in time order -> [(time, Line, idx)].
        A min-heap holds the next departure of each line (k-way merge)."""
        heap = []
        for lid, idx in self.at_stop[stop]:
            ln = self.lines[lid]
            if idx < len(ln.stops) - 1:
                heapq.heappush(heap, (ln.next_departure(idx, t), lid, idx))
        out = []
        while heap and len(out) < n:
            d, lid, idx = heapq.heappop(heap)
            ln = self.lines[lid]
            out.append((d, ln, idx))
            heapq.heappush(heap, (ln.next_departure(idx, d + 1), lid, idx))
        return out


# --------------------------------------------------------------------------
#  Quick command-line demo:  python route_engine.py "Surjani Town" "Saddar"
# --------------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    from datetime import datetime

    net = BusNetwork()
    a = net.resolve(sys.argv[1]) if len(sys.argv) > 1 else "Surjani Town"
    b = net.resolve(sys.argv[2]) if len(sys.argv) > 2 else "Saddar"
    now = datetime.now().hour * 60 + datetime.now().minute
    for opt in net.suggest(a, b, now):
        print(f"\n== {opt.label}: {fmt_dur(opt.total)}, arrive {fmt_time(opt.arrive)}, "
              f"{opt.transfers} transfer(s)")
        for lg in opt.legs:
            print(f"  Bus {lg.line.no}  {lg.line.stops[lg.board]} {fmt_time(lg.dep)} -> "
                  f"{lg.line.stops[lg.alight]} {fmt_time(lg.arr)}  "
                  f"({lg.n_stops} stops, wait {lg.wait} min, towards {lg.line.headsign})")
