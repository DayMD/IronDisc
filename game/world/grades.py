"""What a line is like: its grade (speed limit) and its capacity (how well trains pass each other).

Every line starts as a Light railway on single track; upgrades (bought as sites, see economy/building.py) raise either.
This module only knows the facts and the arithmetic: the numbers are in data/lines.json. It depends on nothing else in
the game, so journey-time code anywhere can use it."""
import json, os

from ..core.config import ROOT

try:
    with open(os.path.join(ROOT, "data", "lines.json"), encoding="utf-8") as f: DATA = json.load(f)
except (OSError, ValueError):
    DATA = {}
GRADES = DATA.get("grades") or [{"name": "Light railway", "limit": 120}]
CAPS = DATA.get("capacity") or [{"name": "Single track", "relief": 0.0, "rate": 1.0, "spacing": 0}]
TRAFFIC = DATA.get("traffic", {})
ELEC = DATA.get("electric") or [{"name": "Not electrified"}]
KINDS = {"grade": GRADES, "cap": CAPS, "elec": ELEC}


def state(st):
    """Everything about track that is saved: sites, your own lines, and each line's level, delays and hold-ups."""
    s = st.setdefault("track", {"projects": [], "built": [], "seq": 0})
    for k, v in (("lines", {}), ("delays", {}), ("holds", {}), ("hints", 0)): s.setdefault(k, v)
    return s


def key(a, b): return f"{min(a, b)}-{max(a, b)}"


def line(st, a, b): return st.get("track", {}).get("lines", {}).get(key(a, b)) or {"grade": 0, "cap": 0}


def level(st, a, b, kind): return min(len(KINDS[kind]) - 1, line(st, a, b).get(kind, 0))


def limit(st, a, b): return GRADES[level(st, a, b, "grade")].get("limit")


def leg_speed(st, speed, a, b):
    """A locomotive's speed on the line between a and b: its own, or the line's limit if that's lower."""
    lim = limit(st, a, b)
    return speed if lim is None else min(speed, lim)


def set_level(st, a, b, kind, n): state(st)["lines"].setdefault(key(a, b), {"grade": 0, "cap": 0})[kind] = n


def line_note(st, speed, a, b):
    """For the route display: ' [limit 120, passing loops]', or '' for an ordinary line a train isn't held back on."""
    g, c, lim = level(st, a, b, "grade"), level(st, a, b, "cap"), limit(st, a, b); bits = []
    if lim is not None and lim < speed: bits.append(f"limit {lim}")
    elif g: bits.append(GRADES[g]["name"].lower())
    if c: bits.append(CAPS[c]["name"].lower())
    if level(st, a, b, "elec"): bits.append("electric")
    return f"  [{', '.join(bits)}]" if bits else ""


def leg_left(st, t):
    """Seconds left on the current stretch as it will really go. The stored arrival time assumes the present speed lasts, so
    while a hold-up is on (and just after it ends, before the next re-time) that would show a crawl all the way to the end."""
    left = max(0.0, t["arrive"] - st["t"]); s_cur = t.get("spd", 1.0) or 1.0; s_base = t.get("sb", s_cur) or s_cur
    h = t.get("held")
    if h and st["t"] < h["until"]:
        hold = h["until"] - st["t"]; work = left * s_cur                                   # work left, in seconds at full speed
        return hold + (work - s_cur * hold) / s_base if work > s_cur * hold else left      # the rest of the hold, then normal speed
    return left * s_cur / s_base if abs(s_cur - s_base) > 1e-9 else left


def held_factor(st, t):
    """1, or the fraction of its speed a train is held to while stuck behind (or waiting for) another train."""
    h = t.get("held")
    return h["factor"] if h and st["t"] < h["until"] else 1.0
