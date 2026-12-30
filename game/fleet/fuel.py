"""Fuel: coal for the steam locomotives, diesel for the rest, and no fuel at all on electrified track.

Every locomotive has a tank and burns fuel by the km, more with a heavy load, in rough weather and with a worn engine.
When a stretch begins and the tank won't do for it, the train tops up by itself (it stops a while and pays the local
price; 'autofuel off' leaves that to you with 'refuel'). You are never stranded: if you can't pay, the stationmaster lends
a ration, and a train that really runs short simply crawls the rest of the stretch. What the gauge tells you depends on
your engineer (economy/guess.py): a rough percentage at first, down to the kilometre at level 5. Electrify a line
('track electrify') and trains burn nothing on it; electrify them all and fuel is gone for good.
The numbers, the models' tanks and the wording are in data/fuel.json."""
import json, math, os, random

from ..core.config import ROOT
from ..core.data import COUNTRIES, MODELS, STATIONS, WAGONS
from ..core.ui import log, paint, usd
from ..economy.guess import distance, percent
from ..economy.staff import book
from ..world.grades import level, state
from ..world.world import S, dist
from .liveries import tag

try:
    with open(os.path.join(ROOT, "data", "fuel.json"), encoding="utf-8") as f: FUEL = json.load(f)
except (OSError, ValueError):
    FUEL = {}
RESERVE, LOW = FUEL.get("reserve", 0.15), FUEL.get("low_level", 0.2)
LOAD, DRY = FUEL.get("load", [0.75, 0.5]), FUEL.get("dry_speed", 0.3)


class _Safe(dict):
    def __missing__(self, key): return "{" + key + "}"


def _say(st, pool, sub=None, **kw):
    """Log one line from a pool in data/fuel.json (a list, or a dict of lists when `sub` is given)."""
    lines = FUEL.get(pool); lines = lines.get(sub) if isinstance(lines, dict) else lines
    if lines: log(st, random.choice(lines).format_map(_Safe(kw)))


def spec(model):
    """{fuel, tank, burn} for a locomotive model: from the table, or worked out from its size."""
    name, speed, maxt = MODELS[model][0], MODELS[model][1], MODELS[model][2]
    if name in FUEL.get("models", {}): return FUEL["models"][name]
    kind = "coal" if speed < 100 else "diesel"; k = 1.0 if kind == "coal" else 1.3
    return {"fuel": kind, "tank": round((150 + 12 * maxt) * k), "burn": round((0.25 + 0.03 * maxt) * k * 0.2, 3)}


def active(st): return not state(st).get("electric_all")


def electrified(st, a, b): return level(st, a, b, "elec") >= 1


def tank(t): return spec(t["model"])["tank"]


def kind(t): return spec(t["model"])["fuel"]


def ensure(t):
    if t.get("fuel") is None: t["fuel"] = float(tank(t))
    return t["fuel"]


def rate(st, t):
    """Units burnt per km right now: the model's burn, scaled by how loaded the train is and how worn its engine is."""
    held = sum(t["cargo"].values()) + sum(t["pax"].values()); room = sum(n * WAGONS[w]["capacity"] for w, n in t["consist"].items())
    frac = min(1.0, held / room) if room else 0.0; wear = (t.get("wear") or {}).get("engine", 0.0)
    return spec(t["model"])["burn"] * (LOAD[0] + LOAD[1] * frac) * (1 + FUEL.get("engine_wear", 0.3) * wear / 100)


def need(st, t, a, b, rough=1.0):
    """Units the stretch a-b will burn: none on electrified track or once the whole network is electric."""
    return 0.0 if not active(st) or electrified(st, a, b) else rate(st, t) * dist(st, a, b) * rough


def price(st, s, k):
    return FUEL.get("fuels", {}).get(k, {"price": 1.0})["price"] * COUNTRIES[STATIONS[s][5]]["wealth"] ** FUEL.get("wealth_exp", 0.5)


def refuel(st, t, units=None):
    """Buy fuel for the train at the station it's in: all it will hold, or `units`; as much as you can pay for. (units, cost)."""
    ensure(t); room = tank(t) - t["fuel"]; want = room if units is None else min(room, units)
    p = price(st, t["loc"], kind(t)); n = int(min(want, st["money"] // p)) if p > 0 else int(want)
    if room - n < 1 and want >= room: n = int(math.ceil(room)); n = min(n, int(st["money"] // p)) if p > 0 else n
    n = max(0, n); cost = round(n * p, 2)
    if n: st["money"] -= cost; book(st, "fuel", -cost); t["fuel"] = min(float(tank(t)), t["fuel"] + n); t["warned"] = False
    return n, cost


def prepare(st, t, nxt):
    """As a stretch starts: top up if the tank won't do, and see whether it will last. Returns extra seconds spent at the station."""
    ensure(t); t["limp"] = 1.0
    a = t["loc"]; want = need(st, t, a, nxt)
    if want <= 0: return 0.0
    cap = tank(t); extra = 0.0
    if st.get("fuel_auto", True) and t["fuel"] < want + RESERVE * cap:
        n, cost = refuel(st, t)
        if n:
            extra = FUEL.get("dwell_base", 90) + n * FUEL.get("dwell_per_unit", 0.6)
            log(st, flavour_line(st, t, n, cost))
        if t["fuel"] < min(want, cap):                                    # couldn't pay for enough: the stationmaster lends a ration
            t["fuel"] = min(float(cap), want + 1.0); _say(st, "ration", you=tag(t, True), station=S(a))
    if t["fuel"] < want:                                                  # the tank can't last the whole stretch: crawl the rest
        frac = t["fuel"] / want; t["limp"] = 1 / (frac + (1 - frac) / DRY)
        _say(st, "limp", you=tag(t, True), to=S(nxt), km=f"{(1 - frac) * dist(st, a, nxt):.0f}")
    return extra


def flavour_line(st, t, n, cost):
    """A line about taking on n units for `cost`."""
    lines = FUEL.get("refuel", {}).get(kind(t))
    return random.choice(lines).format_map(_Safe(you=tag(t, True), units=n, cost=f"{cost:,.0f}", station=S(t["loc"]))) if lines else f"{n} units taken on (${cost:,.0f})."


def consume(st, t, a, b, rough=1.0):
    """At the end of a stretch: burn what it needed (all that was left, if it was crawling)."""
    ensure(t); used = need(st, t, a, b, rough)
    t["fuel"] = 0.0 if t.get("limp", 1.0) < 1.0 else max(0.0, t["fuel"] - used); t["limp"] = 1.0
    if used > 0 and t["fuel"] < LOW * tank(t) and not t.get("warned") and not st.get("fuel_auto", True):    # with auto top-up on, it is dealt with as the next stretch begins
        t["warned"] = True; _say(st, "low", you=tag(t, True))


def gauge(st, t):
    """The fuel gauge as your engineer reads it."""
    if not active(st): return "electric: no fuel needed"
    ensure(t); key = f"gauge:{t['id']}:{int(t['fuel'] // max(1.0, tank(t) * 0.02))}"
    text = percent(st, t["fuel"] / tank(t), key); r = rate(st, t)
    rng = distance(st, t["fuel"] / r, key) if r > 0 else ""
    return text + (f", {rng} left" if rng else "")


def short(st, t):
    """For the trains list."""
    return "electric" if not active(st) else "fuel " + gauge(st, t).split(",")[0]


def detail(st, t):
    """Lines for the 'fuel' command."""
    if not active(st): return ["The whole network is electric: no fuel to buy, no gauge to read."]
    ensure(t); k = kind(t); name = FUEL["fuels"][k]["name"]
    return [f"  {tag(t, True)} burns {name}. Fuel gauge: {gauge(st, t)}.",
            f"  {name.capitalize()} costs ${price(st, t['loc'], k):.2f} a unit at {S(t['loc'])}.",
            "  Trains top up by themselves when the tank won't do (" + ("on" if st.get("fuel_auto", True) else "OFF - use 'refuel'") + "); electrified track burns nothing."]
