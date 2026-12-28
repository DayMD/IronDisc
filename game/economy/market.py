"""Prices, stockpiles, and how world events change them."""

import math, random
from ..world.seasons import season_mult
from ..core.data import COUNTRIES, PRICES, STATIONS


def buy_price(st, s, c):      # cheap when the stockpile is full, dear when it's nearly empty
    p = st["markets"][s]["prod"][c]
    return PRICES[c] * p["mult"] * (1.0 - 0.4 * p["stock"] / p["cap"])


def country_mult(st, s):      # how much the country around station s can pay: its wealth times its current economy
    ci = STATIONS[s][5]
    return COUNTRIES[ci]["wealth"] * st["countries"][ci]["econ"]

def tick_countries(st, dt):   # each economy drifts randomly and is pulled back towards normal
    for c in st["countries"]:
        c["econ"] += (1.0 - c["econ"]) * min(1.0, dt / 7200) + random.gauss(0, 0.04) * math.sqrt(dt / 3600)
        c["econ"] = max(0.75, min(1.35, c["econ"]))

def sell_price(st, s, c):     # drops as you flood the market, recovers over ~30 minutes; economy and events move it
    d = st["markets"][s]["dem"][c]
    return PRICES[c] * d["mult"] * (1.5 - 0.7 * min(1.0, d["sat"])) * country_mult(st, s) * fx(st, "demand", c, s) * season_mult(st, "demand", c)


def ref_cost(st, c):
    """Per-unit cost of cargo c: what your trains paid for what they carry, else the cheapest source now."""
    n = sum(t["cargo"].get(c, 0) for t in st["trains"])
    if n: return sum(t["cost"].get(c, 0.0) for t in st["trains"]) / n, "avg paid for your cargo"
    prices = [buy_price(st, i, c) for i, m in enumerate(st["markets"]) if c in m["prod"]]
    return (min(prices), "cheapest source right now") if prices else (None, "")


def tick_markets(st, dt):
    if dt <= 0: return
    tick_countries(st, dt)
    for i, m in enumerate(st["markets"]):
        for c, p in m["prod"].items():
            if p["rate"]: p["stock"] = min(p["cap"], p["stock"] + p["rate"] * fx(st, "prod", c, i) * season_mult(st, "prod", c) * dt / 60)
        for d in m["dem"].values(): d["sat"] = max(0.0, d["sat"] - dt / 1800)


def fx(st, k, c=None, s=None):                              # product of all active event multipliers that apply
    m = 1.0; ci = STATIONS[s][5] if s is not None else None
    for e in st["fx"]:
        if (e["k"] == k and e["until"] > st["t"] and e["c"] in (None, c) and e["s"] in (None, s)
                and e.get("cn") in (None, ci)): m *= e["m"]
    return m


