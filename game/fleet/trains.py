"""Trains: loading and selling cargo, travel, automation, and the train status line."""

from ..economy.guess import leg_key, when
from .fuel import consume as fuel_consume, prepare as fuel_prepare, short as fuel_short
from .liveries import label, tag
from ..economy.clacks import refresh_known
from ..economy.building import arrival_note as track_note
from ..economy.contracts import arrival_note as contract_note
from ..economy.staff import book, perk, train_work
from ..world.rails import path
from .repairs import add_wear, arrival_note, new_wear
from .works import visit_works, wname
from ..world.weather import kind_in, severe, speed_factor, station_factor
from ..economy.passengers import board_pax, deliver_pax, pax_aboard, pax_cap
from ..core.config import WAIT
from ..core.data import FAMILY, MODELS, START_WAGONS, STATIONS, WAGONS, WAGON_GROWTH, WAGON_OF
from ..economy.market import buy_price, sell_price
from ..core.ui import clock_at, fmt_cargo, fmt_t, log, paint, pnl, usd
from ..world.grades import leg_speed
from ..world.world import S, dist, real, ttime


def type_cap(t, w):                    # units this train holds in trailer family w: that type plus any unique version of it
    return sum(n * WAGONS[x]["capacity"] for x, n in t["consist"].items() if FAMILY[x] == w)


def type_load(t, w): return sum(n for c, n in t["cargo"].items() if WAGON_OF[c] == w)

def room_for(t, c):                    # how much more of cargo c fits: it needs its own trailer type
    w = WAGON_OF[c]; return max(0, type_cap(t, w) - type_load(t, w))

def cap(t):                            # total freight capacity (passenger seats are counted separately)
    return sum(n * WAGONS[w]["capacity"] for w, n in t["consist"].items() if not WAGONS[w].get("pax"))


def attached(t): return sum(t["consist"].values())

def max_wagons(st, t): return MODELS[t["model"]][2] + int(perk(st, "engineer", "trailers", 0))      # the engineer adds trailers


def free_wagons(st, w): return st["wagons"].get(w, 0) - sum(t["consist"].get(w, 0) for t in st["trains"])   # in the depot

def wagon_price(st, w):                # dearer with every regular trailer you own (unique carriages aren't counted)
    return perk(st, "engineer", "trailer_price", 1.0) * WAGONS[w]["price"] * WAGON_GROWTH ** max(0, sum(n for x, n in st["wagons"].items() if not WAGONS[x].get("unique")) - START_WAGONS)


def set_consist(st, t, w, n):
    """Put exactly n trailers of type w on train t (from / back to the depot). Returns an error message, or None."""
    if t["dest"] is not None and not t["wait"]: return "the train has to be standing in a station to change its trailers"
    cur = t["consist"].get(w, 0); pax = WAGONS[w].get("pax"); fam = FAMILY[w]
    if n > cur:
        if MODELS[t["model"]][4] and not pax: return f"a {MODELS[t['model']][0]} only pulls passenger coaches"
        if n - cur > free_wagons(st, w): return f"only {free_wagons(st, w)} spare {w} in the depot - buy more with 'buytrailer'"
        if attached(t) + n - cur > max_wagons(st, t): return f"a {MODELS[t['model']][0]} can only pull {max_wagons(st, t)} trailers"
    elif pax:
        if pax_aboard(t) > pax_cap(t) - (cur - n) * WAGONS[w]["capacity"]:
            return "passengers aboard would lose their seats - let them off first ('unload passengers' sends them away)"
    elif type_load(t, fam) > type_cap(t, fam) - (cur - n) * WAGONS[w]["capacity"]:
        return "there is cargo aboard that wouldn't fit - sell it or 'unload' it first"
    if n: t["consist"][w] = n
    else: t["consist"].pop(w, None)
    return None


def add_train(st, model, loc):
    st["trains"].append({"id": len(st["trains"]) + 1, "model": model, "model_name": MODELS[model][0], "loc": loc, "dest": None,
                         "wait": False, "depart": 0.0, "arrive": 0.0, "cargo": {}, "cost": {}, "consist": {}, "pax": {}, "wear": new_wear(),
                         "route": [], "goal": None, "stop_all": False, "name": None, "livery": "plain", "owned": ["plain"], "km": 0.0})


def do_buy(st, t, c, qty):
    s = t["loc"]; p = st["markets"][s]["prod"].get(c); n = 0; cost = 0.0
    if not p: return 0, 0.0
    room = room_for(t, c)
    while n < qty and n < room and p["stock"] >= 1:
        pr = buy_price(st, s, c) * perk(st, "accountant", "buy", 1.0)
        if cost + pr > st["money"]: break
        cost += pr; p["stock"] -= 1; n += 1
    st["money"] -= cost; book(st, "purchases", -cost)
    if n:
        t["cargo"][c] = t["cargo"].get(c, 0) + n
        t["cost"][c] = t["cost"].get(c, 0.0) + cost
    return n, cost


def do_sell(st, t, only=None, qty=None):
    s = t["loc"]; m = st["markets"][s]; proc = STATIONS[s][4]; total = 0.0; profit = 0.0; sold = {}
    for c in list(t["cargo"]):
        if c not in m["dem"] or (only and c != only): continue
        n = min(t["cargo"][c], qty or 10 ** 9)
        d = m["dem"][c]; rev = 0.0
        for _ in range(n):
            rev += sell_price(st, s, c); d["sat"] = min(1.0, d["sat"] + 1 / 150)
        basis = t["cost"].get(c, 0.0) * n / t["cargo"][c]
        total += rev; profit += rev - basis; book(st, "profit:" + c, rev - basis); t["cost"][c] = t["cost"].get(c, 0.0) - basis
        if c in proc:                       # industries turn delivered goods into new cargo
            out, ratio = proc[c]; o = m["prod"][out]
            o["stock"] = min(o["cap"], o["stock"] + n * ratio)
        t["cargo"][c] -= n
        if t["cargo"][c] <= 0: del t["cargo"][c]; t["cost"].pop(c, None)
        sold[c] = n
    st["money"] += total; st["earned"] += total; book(st, "sales", total)
    return sold, total, profit


def _leg(st, t, nxt, first, dwell=0.0):
    """Start the train on its next leg, from its station to the next one along the track."""
    dwell += fuel_prepare(st, t, nxt)             # tops up if the tank won't do (a stop of its own), and works out whether it will last
    s = speed_factor(st, t, STATIONS[t["loc"]][5])    # weather, unique carriages and wear where the leg starts
    t["dest"] = nxt; t["wait"] = False; t["depart"] = st["t"]; t["spd"] = t["sb"] = s; t["held"] = None; t["calm"] = 0.0
    t["arrive"] = st["t"] + dwell + ((180 if first else 0) + dist(st, t["loc"], nxt) * 180 / leg_speed(st, MODELS[t["model"]][1], t["loc"], nxt)) / s


def dispatch(st, t, dest, stopping=False):
    """Send the train to `dest` by rail, along the shortest route. False if no track joins the two."""
    refresh_known(st, t["loc"])               # what you saw as you leave becomes your last report on this station
    p = path(st, t["loc"], dest)
    if not p or len(p) < 2: return False
    t["goal"] = dest; t["route"] = p[2:]; t["stop_all"] = stopping
    _leg(st, t, p[1], True); return True


def eta_left(st, t):
    """Game seconds until the train reaches its goal (or, when stopping at every station, its next stop)."""
    left = max(0.0, t["arrive"] - st["t"]); prev = t["dest"]; spd = t.get("sb", t.get("spd", 1.0)) or 1.0       # later legs: weather and wear, not this leg's hold-up
    if not t.get("stop_all"):
        for nxt in t.get("route", []): left += dist(st, prev, nxt) * 180 / leg_speed(st, MODELS[t["model"]][1], prev, nxt) / spd; prev = nxt
    return left


def arrive(st, t):
    a, b = t["loc"], t["dest"]
    rough = 1.4 if severe(kind_in(st, STATIONS[a][5])) or severe(kind_in(st, STATIONS[b][5])) else 1.0
    add_wear(t, dist(st, a, b), rough * perk(st, "mechanic", "wear", 1.0)); train_work(st, dist(st, a, b)); t["km"] = t.get("km", 0.0) + dist(st, a, b)      # each leg wears the train (before anything is unloaded)
    fuel_consume(st, t, a, b, rough)        # the stretch burns fuel (none on electrified track)
    t["loc"] = b
    n, _ = deliver_pax(st, t)               # passengers bound for this station get off and pay - even on a run-through
    if t["route"] and not t["stop_all"]:    # a station on the way: run through it (a minute's halt if anyone got off)
        nxt = t["route"].pop(0)
        if not n: log(st, f"{tag(t, True)} runs through {S(b)}")
        _leg(st, t, nxt, False, 60.0 if n else 0.0); return
    t["dest"] = None; t["wait"] = False
    if t["route"]: log(st, f"{tag(t, True)} stops at {S(b)}, on the way to {S(t['goal'])} - 'go' carries on")
    else: t["goal"] = None; t["stop_all"] = False; log(st, f"{tag(t, True)} arrived at {S(b)}")
    arrival_note(st, t)                     # a worn train says so
    visit_works(st, t)                      # a carriage works gives a quote on the first visit
    contract_note(st, t)                    # contracts you can fill here, and offers posted here
    track_note(st, t)                       # a track site here that you can supply


def train_line(st, t):
    m = MODELS[t["model"]]; here = S(t["loc"]); active = t["id"] - 1 == st["active"]
    if t["dest"] is None: where = f"at {here}" if active else f"stored in the depot at {here}"
    else:
        left = t["arrive"] - st["t"]; tot = t["arrive"] - t["depart"]; eta = eta_left(st, t)
        goal = f" (to {S(t['goal'])})" if t.get("goal") not in (None, t["dest"]) else ""
        where = (f"{here} -> {S(t['dest'])}{goal}  {max(0, min(100, 100 * (1 - left / tot) if tot else 100)):3.0f}%  "
                 f"ETA {when(st, eta, leg_key(t))}")
    trailers = " [" + ", ".join(f"{n} {wname(st, w, True)}" for w, n in t["consist"].items() if n) + "]" if attached(t) else " [no trailers]"
    seats = pax_cap(t); pax = f"  pax {pax_aboard(t)}/{seats}" if seats else ""
    freight = f"{sum(t['cargo'].values())}/{cap(t)} {fmt_cargo(t['cargo'])}" if cap(t) or t["cargo"] or not seats else ""
    shown = label(t, m[0]); pad = " " * max(0, 19 - len(t['name'] + ' (' + m[0] + ')' if t.get('name') else m[0]))
    fuel = f" | {fuel_short(st, t)}" if active else ""
    return f" {'*' if active else ' '}#{t['id']} {shown}{pad} {where} | {freight}{pax}{trailers}{fuel}"


def act(st): return st["trains"][st["active"]]
