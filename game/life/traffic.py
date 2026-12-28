"""Other trains on the Disc. Flavour on the surface, but what they carry is real.

A freight train from a rival company takes cargo off a station's stockpile when it leaves, and drops it at a town that
wants it when it arrives (pushing prices down there, and feeding an industry that turns it into something else). A
commuter train takes a share of the people waiting at a station. They are simulated all the time, everywhere, so the
world moves whether or not you are watching; but they favour the area around your train, and you only get a line about
one when you can see it: standing in the station as it leaves or arrives, or running over the same stretch of track.
The wording is in data/traffic.json. Turn it off with 'flavour off' (the stock still moves; you just don't see why)."""
import json, os, random, time

from ..core.config import NEW, OPT, ROOT
from ..core.data import RIVALS, STATIONS
from ..fleet.liveries import tag
from ..economy.passengers import waiting
from ..world.rails import path
from ..core.ui import paint, stamp
from ..world.world import S, dist

try:
    with open(os.path.join(ROOT, "data", "traffic.json"), encoding="utf-8") as f: TEXT = json.load(f)
except (OSError, ValueError):
    TEXT = {}
SPEED = 60              # km/h of the other trains, in the same units as your models'
MAX_TRIPS = 8           # other trains running at once
GAP = 480               # game seconds between new departures, on average
COOL = 1800             # game seconds before the same station is loaded from again
MIN_STOCK = 45          # nobody loads from a stockpile smaller than this, and never more than 30% of it
QUIET = (150, 420)      # real seconds of silence after you've been told about one
_quiet = [0.0]


class _Safe(dict):
    def __missing__(self, key): return "{" + key + "}"


def _state(st): return st.setdefault("traffic", {"trips": [], "next": st["t"] + 120})


def _here(st):
    """The station your active train is standing in, or None while it is moving."""
    t = st["trains"][st["active"]]
    return t["loc"] if t["dest"] is None or t["wait"] else None


def _focus(st):
    t = st["trains"][st["active"]]; return t["loc"] if t["dest"] is None or t["wait"] else t["dest"]


def _cooled(st, i):
    """Has station i been left alone long enough to be loaded from again?"""
    return st["t"] - _state(st).setdefault("last", {}).get(str(i), -1e9) >= COOL


def _km(st, p): return sum(dist(st, x, y) for x, y in zip(p, p[1:]))


def _say(st, kind, r, you):
    """One line about trip r, if the flavour is on and you haven't just had one. True if it was shown."""
    lines = TEXT.get(("pax_" if r["kind"] == "pax" else "") + kind)
    if not lines or not OPT.get("flavour", True) or time.time() < _quiet[0]: return False
    looks = TEXT.get("pax_looks", []) if r["kind"] == "pax" else TEXT.get("by_cargo", {}).get(r["c"], []) + TEXT.get("looks", [])
    text = random.choice(lines).format_map(_Safe({"name": r["name"], "co": r["co"], "n": r["n"], "cargo": (r["c"] or "passengers").lower(),
                                                  "a": S(r["a"]), "b": S(r["b"]), "look": random.choice(looks) if looks else "", "you": tag(you)}))
    NEW.append(paint(f"[{stamp()}] {text}", "2")); _quiet[0] = time.time() + random.uniform(*QUIET)
    return True


def _pick_freight(st, big):
    mk = st["markets"]; n = len(mk); f = _focus(st); local = random.random() < 0.35
    sources = [i for i in range(n) if _cooled(st, i) and any(p["stock"] >= MIN_STOCK for p in mk[i]["prod"].values())]
    if local: sources = [i for i in sources if dist(st, f, i) <= 220] or sources
    for _ in range(12):
        if not sources: return None
        a = random.choice(sources); c = random.choice([c for c, p in mk[a]["prod"].items() if p["stock"] >= MIN_STOCK])
        bs = [j for j in range(n) if j != a and c in mk[j]["dem"] and 40 <= dist(st, a, j) <= 400]
        if not bs: continue
        b = random.choice(bs); p = path(st, a, b)
        if not p or _km(st, p) > 600: continue
        cnt = min(random.randint(50, 90) if big else random.randint(20, 60), int(mk[a]["prod"][c]["stock"] * 0.3))
        if cnt >= 12: return {"kind": "freight", "c": c, "n": cnt, "a": a, "b": b, "path": p}
    return None


def _pick_pax(st):
    n = len(st["markets"]); f = _focus(st); local = random.random() < 0.35
    sources = [i for i in range(n) if _cooled(st, i) and sum(waiting(st, i).values()) >= 60]
    if local: sources = [i for i in sources if dist(st, f, i) <= 220] or sources
    for _ in range(12):
        if not sources: return None
        a = random.choice(sources); q = {j: k for j, k in waiting(st, a).items() if k >= 25 and j != a}
        if not q: continue
        b = random.choices(list(q), list(q.values()))[0]; p = path(st, a, b)
        if not p or _km(st, p) > 600: continue
        return {"kind": "pax", "c": None, "n": min(random.randint(30, 90), int(q[b] * 0.6)), "a": a, "b": b, "path": p}
    return None


def spawn(st, big=False):
    """Send another train off on a real trip (its cargo leaves the stockpile now). Returns the trip, or None if nothing fits."""
    tr = _state(st)
    trip = _pick_pax(st) if random.random() < 0.25 and not big else _pick_freight(st, big)
    if not trip: return None
    taken = {r["name"] for r in tr["trips"]} | {(t.get("name") or "").lower() for t in st["trains"]}
    names = [x for x in TEXT.get("names", ["The Other Train"]) if x.lower() not in taken] or ["The Other Train"]
    trip.update(name=random.choice(names), co=random.choice(RIVALS), t0=st["t"], seen=[])
    trip["t1"] = st["t"] + 120 + _km(st, trip["path"]) * 180 / SPEED
    m = st["markets"][trip["a"]]
    if trip["kind"] == "freight": m["prod"][trip["c"]]["stock"] -= trip["n"]
    else: m["pax"][str(trip["b"])] = max(0.0, m["pax"].get(str(trip["b"]), 0) - trip["n"])
    tr["trips"].append(trip); tr.setdefault("last", {})[str(trip["a"])] = st["t"]
    if _here(st) == trip["a"]: _say(st, "depart", trip, st["trains"][st["active"]])
    return trip


def _arrive(st, r):
    if r["kind"] == "freight":
        mk = st["markets"][r["b"]]; d = mk["dem"][r["c"]]; d["sat"] = min(1.0, d["sat"] + r["n"] / 250)
        if r["c"] in STATIONS[r["b"]][4]:                       # an industry there turns it into something else
            out, ratio = STATIONS[r["b"]][4][r["c"]]; o = mk["prod"][out]; o["stock"] = min(o["cap"], o["stock"] + r["n"] * ratio)
        if r["n"] >= 50:
            from .events import news
            news(st, f"The {r['co']} Railway hauled {r['n']} {r['c']} from {S(r['a'])} to {S(r['b'])} behind {r['name']} - stock and prices shifted.")
    if _here(st) == r["b"]: _say(st, "arrive", r, st["trains"][st["active"]])


def tick(st):
    """Every half-minute of game time: trains arrive, new ones leave, and you may pass one."""
    tr = _state(st); done = [r for r in tr["trips"] if r["t1"] <= st["t"]]
    for r in done: tr["trips"].remove(r); _arrive(st, r)
    if st["t"] >= tr["next"] and len(tr["trips"]) < MAX_TRIPS:
        spawn(st); tr["next"] = st["t"] + random.uniform(0.6, 1.4) * GAP
