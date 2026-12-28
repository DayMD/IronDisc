"""Carriage works: every country has one factory where you deliver materials to build that country's unique carriage.

The works quote a price (about ten regular trailers' worth) the first time you visit, as a bill of materials - a couple of
industrial goods and a couple of commercial ones. The quote stays the same until the carriage is finished, then it is
re-drawn. Unique carriages hold more than a regular one, add a speed bonus (which stacks) in their home country, are
purple in the menus, and turn gold while your train is in the country they belong to."""
import random

from .liveries import tag
from ..core.data import COUNTRIES, PRICES, UNIQUE_OF, WAGONS, WORKS, WORKS_OF
from ..core.ui import log, paint, usd
from ..world.weather import where_country
from ..world.world import S

PURPLE, GOLD = "38;5;135", "38;5;220"
INDUSTRIAL = ["Steel", "Planks", "Cement", "Wire", "Tools", "Glass", "Fuel", "Copper", "Stone"]
COMMERCIAL = ["Goods", "Clothing", "Fabric", "Electronics", "Food", "Beer", "Sausages", "Treacle", "Spice"]


def wname(st, w, short=False, width=0):
    """A trailer type's name for menus: unique carriages are purple, and gold while your train is in their home country."""
    text = (w.split()[0] if short else w).ljust(width)
    if not WAGONS[w].get("unique"): return text
    return paint(text, GOLD if WAGONS[w]["host"] == where_country(st, st["trains"][st["active"]]) else PURPLE)


def _new_commission():
    ps = [d["price"] for d in WAGONS.values() if not d.get("unique")]
    target = random.uniform(8.5, 11.5) * sum(ps) / len(ps)             # about ten times what a regular trailer costs
    picks = []
    for pool in (INDUSTRIAL, COMMERCIAL):
        have = [c for c in pool if c in PRICES]; picks += random.sample(have, min(2, len(have)))
    picks = picks or random.sample(list(PRICES), min(4, len(PRICES)))
    bill = {c: max(3, round(target / len(picks) / PRICES[c])) for c in picks}
    return {"bill": bill, "got": {c: 0 for c in bill}, "price": sum(n * PRICES[c] for c, n in bill.items())}


def commission(st, ci):
    """The country's current commission; the first visit draws the quote."""
    w = st.setdefault("works", {}); k = str(ci)
    if k not in w: w[k] = {**_new_commission(), "built": 0}
    return w[k]


def visit_works(st, t):
    """A train pulls in at a carriage works: the first visit gets a quote."""
    ci = WORKS.get(t["loc"])
    if ci is None or ci not in UNIQUE_OF: return
    first = str(ci) not in st.get("works", {}); c = commission(st, ci)
    log(st, f"{tag(t, True)} is at {S(t['loc'])}." + (f" They quote about {usd(c['price'])} of materials for a {wname(st, UNIQUE_OF[ci])}." if first else "")
        + " 'works' shows what's needed; 'deliver' hands it over.")


def works_lines(st, ci):
    name = UNIQUE_OF[ci]; d = WAGONS[name]; base = WAGONS[d["base"]]; c = st.get("works", {}).get(str(ci))
    unit = "seats" if d.get("pax") else "units"
    out = [f"{COUNTRIES[ci]['name']}: the {wname(st, name)} - a {d['base']} holding {d['capacity']} {unit} (a regular one holds {base['capacity']}), "
           f"+{d['boost']:.0%} speed each in {COUNTRIES[ci]['name']}, stacking. You own {st['wagons'].get(name, 0)}."]
    if c is None: return out + [f"     Visit {S(WORKS_OF[ci])} to get a quote."]
    out.append(f"     Quote: about {usd(c['price'])} of materials ({c['built']} built so far). Delivered so far:")
    out += [f"       {k:<12} {c['got'][k]:>3} / {need:<3}   ({usd(PRICES[k])} each)" for k, need in c["bill"].items()]
    return out


def deliver(st, t, only=None, qty=None):
    """Hand over what the train carries (only what the commission still needs). Returns messages."""
    ci = WORKS.get(t["loc"])
    if ci is None or ci not in UNIQUE_OF: return ["There's no carriage works here - 'works' lists them."]
    c = commission(st, ci); done = []
    for k in list(c["bill"]):
        if only and k != only: continue
        have = t["cargo"].get(k, 0); n = min(c["bill"][k] - c["got"][k], have, qty or 10 ** 9)
        if n <= 0: continue
        basis = t["cost"].get(k, 0.0) * n / have
        t["cargo"][k] -= n; t["cost"][k] = t["cost"].get(k, 0.0) - basis
        if t["cargo"][k] <= 0: del t["cargo"][k]; t["cost"].pop(k, None)
        c["got"][k] += n; done.append(f"{n} {k}")
    msgs = ["Delivered " + ", ".join(done) + "." if done else "Nothing your train carries is still needed here."]
    if all(c["got"][k] >= c["bill"][k] for k in c["bill"]):
        name = UNIQUE_OF[ci]; st["wagons"][name] = st["wagons"].get(name, 0) + 1; c["built"] += 1; old = c["price"]
        c.update(_new_commission())
        msgs.append(f"Finished! A {wname(st, name)} rolls out of the works and into your depot ({c['built']} built so far). "
                    f"The works now quote about {usd(c['price'])} for the next one (that one was {usd(old)}).")
    return msgs
