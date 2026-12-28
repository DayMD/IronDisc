"""Map geometry (positions, distances, travel times) and name lookups."""

import math, random
from .grades import leg_speed
from ..core.config import SPEEDS
from ..core.data import (
    COUNTRIES, H, MODELS, POSITIONS, PRICES, START_PAIR, STATIONS, W, WAGONS, WAGON_OF
)


def S(i): return STATIONS[i][0]


def dist(st, a, b):
    m = st["markets"]; return math.hypot(m[a]["x"] - m[b]["x"], m[a]["y"] - m[b]["y"])


def ttime(st, model, a, b): return 180 + dist(st, a, b) * 180 / leg_speed(st, MODELS[model][1], a, b)   # at least 3 minutes, and no faster than the line allows


LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"

def cl(ci): return LETTERS[ci % len(LETTERS)]                  # the letter a country gets on the map

def _norm(s): return "".join(ch for ch in s.lower() if ch.isalnum())   # "Sto Lat", "sto_lat" and "stolat" all match

def find_station(a):
    if a.isdigit(): return int(a) - 1 if 1 <= int(a) <= len(STATIONS) else None
    q = _norm(a)
    if not q: return None
    exact = [i for i, s in enumerate(STATIONS) if _norm(s[0]) == q]
    if exact: return exact[0]
    m = [i for i, s in enumerate(STATIONS) if _norm(s[0]).startswith(q)]
    if len(m) > 1: print(f"  '{a}' matches {', '.join(S(i) for i in m[:6])} - type more of the name, or use its number.")
    return m[0] if len(m) == 1 else None

def find_country(a):
    q = _norm(a)
    if not q: return None
    for test in (lambda n: n == q, lambda n: n.startswith(q), lambda n: q in n):
        m = [i for i, c in enumerate(COUNTRIES) if test(_norm(c["name"]))]
        if len(m) == 1: return m[0]
    return None


def find_wagon(a):                     # "grain", "hopper" or a cargo name like "coal" all work
    q = _norm(a)
    if not q: return None
    for test in (lambda n: n == q, lambda n: n.startswith(q)):
        m = [w for w in WAGONS if test(_norm(w))]
        if len(m) == 1: return m[0]
    c = find_cargo(a)
    return WAGON_OF[c] if c else None


def find_cargo(a):
    m = [c for c in PRICES if c.lower().startswith(a.lower())]
    return m[0] if len(m) == 1 else None


def find_train(st, a):
    if a.isdigit(): return int(a) - 1 if 1 <= int(a) <= len(st["trains"]) else None
    q = a.lower().replace("_", " ").strip(); hit = [i for i, t in enumerate(st["trains"]) if q and (t.get("name") or "").lower().startswith(q)]
    return hit[0] if len(hit) == 1 else None


def place_stations():
    """Positions come from the world file; towns without x/y are scattered at random, clustered by country."""
    pts = list(POSITIONS); fixed = [q for q in pts if q]
    todo = sorted({STATIONS[i][5] for i, q in enumerate(pts) if q is None})
    if not todo: return pts
    rad = {ci: 45 * math.sqrt(sum(1 for i, q in enumerate(pts) if q is None and STATIONS[i][5] == ci)) + 40 for ci in todo}
    centres, gap = [], 250
    for ci in todo:
        tries = 0
        while True:
            tries += 1
            if tries % 200 == 0: gap = max(0, gap - 25)
            x = random.uniform(min(rad[ci] + 20, W / 2), max(W - rad[ci] - 20, W / 2))
            y = random.uniform(min(rad[ci] + 20, H / 2), max(H - rad[ci] - 20, H / 2))
            if (all(math.hypot(x - cx, y - cy) >= rad[ci] + r + gap for cx, cy, r in centres)
                    and all(math.hypot(x - a, y - b) >= rad[ci] + 100 for a, b in fixed)):
                centres.append((x, y, rad[ci])); break
    placed = list(fixed)
    for (cx, cy, _), ci in zip(centres, todo):
        for i in [i for i, q in enumerate(pts) if q is None and STATIONS[i][5] == ci]:
            gap, fails = 70, 0
            while pts[i] is None:
                ang = random.uniform(0, 2 * math.pi)
                if START_PAIR and i == START_PAIR[1] and pts[START_PAIR[0]] and STATIONS[START_PAIR[0]][5] == ci:
                    d, bx, by = random.uniform(90, 180), pts[START_PAIR[0]][0], pts[START_PAIR[0]][1]   # keep the starter route short
                else:
                    d, bx, by = rad[ci] * math.sqrt(random.random()), cx, cy
                x = min(max(bx + d * math.cos(ang), 30), W - 30); y = min(max(by + d * math.sin(ang), 30), H - 30)
                if all(math.hypot(x - a, y - b) >= gap for a, b in placed):
                    pts[i] = (round(x), round(y)); placed.append(pts[i])
                else:
                    fails += 1
                    if fails % 300 == 0: gap -= 5
    return pts


def real(st, g): return g / SPEEDS[st["scale"]]          # game seconds -> real seconds at the current time scale
