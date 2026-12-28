"""Passengers: people turn up at stations wanting to go to one particular place, in numbers that follow the time of day.

Waiting passengers live in each station's market ('pax': {destination: count}); passengers aboard a train are in
train['pax'] as {"origin>destination": count}. They need passenger coaches (seats), they only get off - and only pay -
at their own destination, and demand follows the real-world clock (rush hours are busy, nights are quiet)."""
import time

from ..fleet.liveries import tag
from ..world.seasons import season_pax
from .staff import book, perk
from ..world.rails import rail_dist
from ..core.data import PEOPLE, STATIONS, WAGONS
from .market import country_mult, fx
from ..core.ui import log, usd
from ..world.world import S, dist

PAX_BASE = 1.5         # fare = a base amount plus so much per km, scaled by the wealth and economy of both ends
PAX_KM = 0.085
PAX_CAP = 400          # most that will queue for one destination at one station
PAX_HALF_LIFE = 5400   # game seconds: waiting passengers lose patience and drift away
TOP_DESTINATIONS = 15  # each station sends its people to its 15 likeliest destinations (nearer and bigger = likelier)

# (hour the period starts, demand multiplier, name) - real-world local time
DAY = [(0, 0.15, "night"), (5, 0.5, "early morning"), (6, 1.2, "morning build-up"), (7, 2.0, "morning rush hour"),
       (9, 1.0, "mid-morning"), (12, 1.3, "lunchtime"), (14, 0.9, "afternoon"), (16, 1.8, "evening rush hour"),
       (19, 1.0, "evening"), (21, 0.5, "late evening"), (23, 0.25, "late night")]
_cache = {"key": None, "w": None}


def rush(now=None):
    """(demand multiplier, description) for the real-world time of day; weekends have gentler rush hours."""
    now = now or time.localtime()
    mult, name = next((m, n) for h, m, n in reversed(DAY) if now.tm_hour >= h)
    if now.tm_wday >= 5: return min(mult, 1.2) * 0.8, name + ", weekend"
    return mult, name


def period(now=None):
    """(name of the time-of-day period, is it a weekend) by the real-world clock."""
    now = now or time.localtime()
    return next(n for h, m, n in reversed(DAY) if now.tm_hour >= h), now.tm_wday >= 5


def _weights(st):
    """For each station, where its people want to go: [(destination, share)], bigger and nearer places likelier."""
    mk = st["markets"]; key = (id(mk), len(mk), mk[0]["x"], mk[-1]["y"])
    if _cache["key"] != key:
        w = []
        for i in range(len(mk)):
            c = sorted(((PEOPLE[j] / (1 + dist(st, i, j) / 120) ** 2, j) for j in range(len(mk)) if j != i), reverse=True)[:TOP_DESTINATIONS]
            tot = sum(x for x, _ in c) or 1
            w.append([(j, x / tot) for x, j in c])
        _cache["key"], _cache["w"] = key, w
    return _cache["w"]


def tick_passengers(st, dt):
    """New passengers arrive at every station (more at rush hour); the ones who've waited too long give up."""
    if dt <= 0: return
    mult, _ = rush(); mult *= season_pax(st); w = _weights(st); decay = 0.5 ** (dt / PAX_HALF_LIFE)
    for i, m in enumerate(st["markets"]):
        q = m.setdefault("pax", {})
        for k in q: q[k] *= decay
        gen = PEOPLE[i] * mult * fx(st, "pax", None, i) * dt / 60
        for j, share in w[i]:
            k = str(j); q[k] = min(PAX_CAP, q.get(k, 0.0) + gen * share)


def waiting(st, s): return {int(k): int(v) for k, v in st["markets"][s].get("pax", {}).items() if v >= 1}

def pax_cap(t): return sum(n * WAGONS[w]["capacity"] for w, n in t["consist"].items() if WAGONS[w].get("pax"))   # seats

def pax_aboard(t): return sum(t["pax"].values())

def fare(st, o, d):
    return (PAX_BASE + PAX_KM * rail_dist(st, o, d)) * (country_mult(st, o) + country_mult(st, d)) / 2


def board_pax(st, t, dest, want):
    """Board up to `want` passengers bound for `dest` from the train's station, as far as seats allow."""
    s = t["loc"]; q = st["markets"][s].setdefault("pax", {})
    n = min(int(q.get(str(dest), 0)), want, pax_cap(t) - pax_aboard(t))
    if n <= 0: return 0
    q[str(dest)] -= n; key = f"{s}>{dest}"; t["pax"][key] = t["pax"].get(key, 0) + n
    return n


def deliver_pax(st, t):
    """Passengers whose destination is the train's station get off and pay their fare."""
    s = t["loc"]; n, total = 0, 0.0
    for key in list(t["pax"]):
        o, d = map(int, key.split(">"))
        if d == s: cnt = t["pax"].pop(key); n += cnt; total += cnt * fare(st, o, d)
    if n:
        total *= perk(st, "accountant", "fares", 1.0)
        st["money"] += total; st["earned"] += total; book(st, "fares", total)
        log(st, f"{tag(t, True)} set down {n} passengers at {S(s)} and collected {usd(total)} in fares")
    return n, total
