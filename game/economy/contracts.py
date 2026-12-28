"""Contracts: orders from towns, and now and then a big one from someone well known.

Mostly a town posts an order for some cargo it wants: a quantity, a price a good deal above the usual, and a bonus
for finishing the job. Rarely (once you've made some money) a named patron puts out a lucrative one: a much bigger
load at a much better price. Every offer names a real producer you can actually reach, and when you accept, the
deadline is worked out from the real route time of your own train, from where it stands now, with plenty of slack
(and room for several trips if the order is bigger than one load). Deliver at the town ('contract deliver'): each
unit is paid as it arrives, and the bonus comes with the last one. A contract that runs out costs only some standing
with that country (never money you've already earned, and never a fine), and a standing built up by finished
contracts makes that country's orders bigger and better. Wording and patrons: data/contracts.json."""
import json, math, os, random

from .guess import when
from ..core.config import ROOT
from ..core.data import FAMILY, MODELS, PRICES, STATIONS, WAGONS, WAGON_OF, COUNTRIES
from ..core.ui import clock_at, fmt_t, log, paint, usd
from ..life.events import news
from ..world.rails import path, rail_dist, route_time
from ..world.world import S, dist, real
from .market import sell_price
from .staff import book

try:
    with open(os.path.join(ROOT, "data", "contracts.json"), encoding="utf-8") as f: TEXT = json.load(f)
except (OSError, ValueError):
    TEXT = {}
TIERS = TEXT.get("tiers", ["Stranger", "Known", "Trusted", "Valued", "Honoured"])
TIER_AT = TEXT.get("tier_at", [0, 3, 8, 15, 30])
MAX_OFFERS = 6               # on the board at once
MAX_ACTIVE = 3               # you can run this many at once
GAP = 900                    # game seconds between new offers, on average
LIFE = 3 * 3600              # how long an ordinary offer stays up
LIFE_BIG = 8 * 3600          # a lucrative one stays up longer: they're rare
BIG_CHANCE = 0.06            # of new offers, once you're earning
BIG_AFTER = 4000.0           # total earned before the big ones start
BIG_GAP = 2 * 3600           # game seconds between big ones, at the very least


def board(st): return st.setdefault("contracts", {"offers": [], "active": [], "next": st["t"], "rep": {}, "seq": 0, "last_big": -1e9})


def standing(st, ci): return board(st)["rep"].get(str(ci), 0)


def tier(st, ci): return sum(1 for a in TIER_AT[1:] if standing(st, ci) >= a)


def _country(i): return STATIONS[i][5]


def _when(st, g): return f"{fmt_t(real(st, g))} ({clock_at(real(st, g))})"


def _fill(line, o):
    return line.format(n=o["qty"], cargo=o["cargo"].lower(), town=S(o["town"]), patron=o.get("patron") or "")


def _reason(c, o):
    pool = TEXT.get("by_cargo", {}).get(c) or TEXT.get("reasons") or ["{town} wants {n} {cargo}."]
    return _fill(random.choice(pool), o)


# ---------------------------------------------------------------- making offers
def _open(st, town, cargo):
    b = board(st); return any(o["town"] == town and o["cargo"] == cargo for o in b["offers"] + b["active"])


def _producer(st, c, d):
    """The producer of cargo c nearest the town by line, if track joins them."""
    prods = [i for i, m in enumerate(st["markets"]) if c in m["prod"] and i != d]
    if not prods: return None
    p = min(prods, key=lambda i: dist(st, i, d))
    return p if path(st, p, d) else None


def _make(st, big=False):
    mk = st["markets"]; b = board(st); names = [s[0] for s in STATIONS]; owned = {w for w, n in st.get("wagons", {}).items() if n > 0}
    for attempt in range(40):
        patron = None
        if big:
            ok = [p for p in TEXT.get("patrons", []) if all(t in names for t in p["towns"])]
            if ok:
                patron = random.choices(ok, [1 + tier(st, _country(names.index(p["towns"][0]))) for p in ok])[0]
                d = names.index(random.choice(patron["towns"])); c = random.choice(patron["cargo"])
            else:
                d = random.choice([i for i in range(len(mk)) if mk[i]["dem"]]); c = random.choice(list(mk[d]["dem"]))
        else:
            d = random.choice([i for i in range(len(mk)) if mk[i]["dem"]]); c = random.choice(list(mk[d]["dem"]))
        if c not in PRICES or c in mk[d]["prod"] or _open(st, d, c): continue
        if not big and attempt < 25 and WAGON_OF[c] not in owned: continue          # at first, orders you can fill with the trailers you have
        src = _producer(st, c, d)
        if src is None: continue
        km = rail_dist(st, src, d); tr = tier(st, _country(d)); ref = PRICES[c] if c not in mk[d]["dem"] else min(max(PRICES[c], sell_price(st, d, c)), PRICES[c] * 1.6)      # better than what the town pays today, within reason
        if not big and km > 1200: continue                      # ordinary orders stay within reach
        if big: qty = random.randint(30, 80); unit = ref * random.uniform(2.5, 3.5) * (1 + 0.05 * tr); share = 0.30
        else: qty = random.randint(8, 30 + 10 * tr); unit = max(PRICES[c] * (1.25 + min(0.6, km / 1500)), ref * 1.2) * random.uniform(0.95, 1.15) * (1 + 0.05 * tr); share = 0.15
        unit = max(1, round(unit))
        if big: qty = max(15, min(qty, int(max(6000, 2.5 * st["earned"]) / unit)))      # lucrative, but sized to where you've got to
        b["seq"] += 1
        o = {"id": b["seq"], "town": d, "cargo": c, "qty": qty, "price": unit, "bonus": round(qty * unit * share), "src": src, "km": round(km),
             "patron": patron["name"] if patron else ("A wealthy merchant" if big else None), "born": st["t"], "expires": st["t"] + (LIFE_BIG if big else LIFE), "big": big}
        o["text"] = _fill(random.choice(patron["lines"]), o) if patron else _fill(random.choice(TEXT.get("generic_big", ["{n} {cargo} wanted in {town}."])), o) if big else _reason(c, o)
        o["done"] = _fill(random.choice(patron["done"] if patron else TEXT.get("done", ["Paid in full."])), o)
        b["offers"].append(o); return o
    return None


def spawn(st):
    """Put a new offer on the board (now and then a lucrative one)."""
    b = board(st)
    if len(b["offers"]) >= MAX_OFFERS: return None
    big = (st["earned"] >= BIG_AFTER and random.random() < BIG_CHANCE and st["t"] - b.get("last_big", -1e9) >= BIG_GAP
           and not any(o["big"] for o in b["offers"] + b["active"]))
    o = _make(st, big)
    if o and big:
        b["last_big"] = st["t"]
        news(st, f"{o['patron']} wants {o['qty']} {o['cargo']} in {S(o['town'])} and is paying handsomely: 'contracts' has the details.")
    return o


def seed(st):
    for _ in range(3): _make(st)
    board(st)["next"] = st["t"] + GAP


def tick(st):
    """Every half-minute: old offers come down, late contracts lapse, and a new offer goes up now and then."""
    b = board(st)
    b["offers"] = [o for o in b["offers"] if o["expires"] > st["t"]]
    for a in [a for a in b["active"] if a["deadline"] <= st["t"]]: _lapse(st, a)
    if st["t"] >= b["next"]:
        b["next"] = st["t"] + random.uniform(0.6, 1.4) * GAP; spawn(st)


# ---------------------------------------------------------------- planning, accepting, delivering
def _model(st):
    t = st["trains"][st["active"]]
    if not MODELS[t["model"]][4]: return t["model"]
    return next((x["model"] for x in st["trains"] if not MODELS[x["model"]][4]), 0)


def _carry(st, c):
    """Units of c the active train takes in a load: what it has now, or two trailers if it would have to buy some."""
    t = st["trains"][st["active"]]; w = WAGON_OF[c]
    return max(sum(n * WAGONS[x]["capacity"] for x, n in t["consist"].items() if FAMILY[x] == w), 2 * WAGONS[w]["capacity"])


def allow(st, o):
    """Game seconds the whole job is given, counted from now: your own train's route times, trips as needed, and plenty of slack."""
    t = st["trains"][st["active"]]; here = t["loc"] if t["dest"] is None or t["wait"] else t["dest"]; model = _model(st)
    trips = max(1, math.ceil((o["qty"] - o.get("delivered", 0)) / _carry(st, o["cargo"])))
    first = route_time(st, model, here, o["src"]) + route_time(st, model, o["src"], o["town"])
    return 1.6 * (first + (trips - 1) * 2 * route_time(st, model, o["src"], o["town"])) + 1500


def accept(st, oid):
    b = board(st); o = next((x for x in b["offers"] if x["id"] == oid), None)
    if o is None: return "No such offer on the board ('contracts' lists them)."
    if len(b["active"]) >= MAX_ACTIVE: return f"You are already running {MAX_ACTIVE} contracts - finish or give one up first."
    b["offers"].remove(o); o.update(accepted=st["t"], deadline=st["t"] + allow(st, o), delivered=0, paid=0.0); b["active"].append(o)
    return (f"Contract #{o['id']} accepted: {o['qty']} {o['cargo']} to {S(o['town'])}. Buy from {S(o['src'])} (or anywhere you like), "
            f"and be there in {_when(st, o['deadline'] - st['t'])}.")


def _gain(st, ci, pts):
    b = board(st); before = tier(st, ci); b["rep"][str(ci)] = max(0, standing(st, ci) + pts)
    after = tier(st, ci)
    return f"Your standing in {COUNTRIES[ci]['name']} is now {TIERS[after]}." if after > before else ""


def deliver(st, t, oid=None):
    """Hand over whatever the train carries that an active contract here wants. Returns lines to print."""
    s = t["loc"]
    if t["dest"] is not None and not t["wait"]: return ["Deliver while the train is standing in the station."]
    b = board(st); here = [a for a in b["active"] if a["town"] == s and (oid is None or a["id"] == oid)]
    if not here: return [f"You have no contract for {S(s)}" + (f" with number #{oid}." if oid else ".")]
    lines = []
    for a in sorted(here, key=lambda x: x["deadline"]):
        c = a["cargo"]; have = t["cargo"].get(c, 0)
        if have <= 0: lines.append(f"Contract #{a['id']} wants {a['qty'] - a['delivered']} more {c} and the train has none."); continue
        n = min(have, a["qty"] - a["delivered"]); pay = n * a["price"]
        basis = t["cost"].get(c, 0.0) * n / have; t["cost"][c] = t["cost"].get(c, 0.0) - basis; t["cargo"][c] -= n
        if t["cargo"][c] <= 0: del t["cargo"][c]; t["cost"].pop(c, None)
        st["money"] += pay; st["earned"] += pay; book(st, "contracts", pay); book(st, "profit:" + c, pay - basis)
        a["delivered"] += n; a["paid"] += pay
        lines.append(f"Contract #{a['id']}: {n} {c} delivered at {usd(a['price'])} each: {usd(pay)}. ({a['delivered']}/{a['qty']})")
        if a["delivered"] >= a["qty"]:
            st["money"] += a["bonus"]; st["earned"] += a["bonus"]; book(st, "contracts", a["bonus"]); b["active"].remove(a)
            lines.append(paint(f"Contract #{a['id']} complete! {a['done']} Bonus {usd(a['bonus'])}.", "1;33" if a["big"] else "32"))
            more = _gain(st, _country(s), 3 if a["big"] else 1)
            if more: lines.append(more)
    return lines


def abandon(st, oid):
    b = board(st); a = next((x for x in b["active"] if x["id"] == oid), None)
    if a is None: return "No such contract running."
    b["active"].remove(a); keep = f" You keep the {usd(a['paid'])} already paid." if a["paid"] else ""
    if a["delivered"]: _gain(st, _country(a["town"]), -1); return f"Contract #{oid} given up; {S(a['town'])} will remember.{keep}"
    return f"Contract #{oid} given up before you'd started: no harm done."


def _lapse(st, a):
    b = board(st); b["active"].remove(a); _gain(st, _country(a["town"]), -1)
    log(st, paint(_fill(random.choice(TEXT.get("fail", ["{town} gave up waiting."])), a) + f" (contract #{a['id']}"
                  + (f", {a['delivered']}/{a['qty']} delivered and paid" if a["delivered"] else "") + ")", "31"))


# ---------------------------------------------------------------- what the player sees
def arrival_note(st, t):
    """On arriving at a town: contracts you can fill, and offers posted there."""
    b = board(st); s = t["loc"]
    for a in b["active"]:
        if a["town"] == s and t["cargo"].get(a["cargo"], 0) > 0: log(st, f"Contract #{a['id']}: {S(s)} wants {a['qty'] - a['delivered']} {a['cargo']} and you are carrying {t['cargo'][a['cargo']]} - 'contract deliver'")
    for o in b["offers"]:
        if o["town"] == s: log(st, f"A contract is posted at {S(s)}: {o['qty']} {o['cargo']} at {usd(o['price'])} each - 'contracts' has the details")


def station_lines(st, s):
    """For 'market': contracts at this station."""
    b = board(st); out = []
    for a in b["active"]:
        if a["town"] == s: out.append(f"  CONTRACT #{a['id']}: {a['qty'] - a['delivered']} {a['cargo']} wanted here at {usd(a['price'])} each, due in {_when(st, a['deadline'] - st['t'])}")
    for o in b["offers"]:
        if o["town"] == s: out.append(f"  CONTRACT POSTED #{o['id']}: {o['qty']} {o['cargo']} at {usd(o['price'])} each - 'contract accept {o['id']}'")
    return out


def summary(st):
    """One line for 'status', or '' if there is nothing to say."""
    b = board(st)
    if not b["active"] and not b["offers"]: return ""
    nxt = min((a["deadline"] for a in b["active"]), default=None)
    act = f"{len(b['active'])} running (next due in {fmt_t(real(st, nxt - st['t']))})" if nxt else "none running"
    big = " - and a big one is posted!" if any(o["big"] for o in b["offers"]) else ""
    return f"Contracts: {act}, {len(b['offers'])} on the board{big}"


def offer_lines(st, o):
    flag = paint("*", "1;33") + " " if o["big"] else "  "
    head = f"{flag}#{o['id']:<3} {S(o['town'])} wants {o['qty']} {o['cargo']} - {usd(o['price'])} each ({usd(o['qty'] * o['price'])}), +{usd(o['bonus'])} when finished"
    guess = when(st, allow(st, o), "allow:%d" % o["id"], False)
    return [paint(head, "1;33") if o["big"] else head,
            paint(f"      {o['text']}  [from {S(o['src'])}, {o['km']:,} km; {guess} to do it; open for {fmt_t(real(st, o['expires'] - st['t']))}]", "2")]


def active_line(st, a):
    return (f"  #{a['id']:<3} {S(a['town'])}: {a['delivered']}/{a['qty']} {a['cargo']} at {usd(a['price'])} each, bonus {usd(a['bonus'])}, "
            f"due in {_when(st, max(0, a['deadline'] - st['t']))}" + (f" - paid so far {usd(a['paid'])}" if a["paid"] else ""))


def standing_line(st):
    r = board(st)["rep"]
    return ", ".join(f"{COUNTRIES[int(k)]['name']} {TIERS[tier(st, int(k))]} ({v})" for k, v in sorted(r.items(), key=lambda kv: -kv[1]) if v > 0)


def remap(st, idx):
    """The world file gained towns: carry contracts over to the new station numbers."""
    b = board(st)
    for k in ("offers", "active"):
        b[k] = [{**o, "town": idx[o["town"]], "src": idx[o["src"]]} for o in b[k] if o["town"] in idx and o["src"] in idx]
