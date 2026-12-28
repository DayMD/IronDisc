"""The clacks: what you know about prices and queues far away.

You see a station's market live only while your train stands in it. Everywhere else you have the last report you got: the
start-of-game survey, what you saw when you last left, a message you paid for ('clacks <station>'), or - with a clacks
operator on the staff - regular updates from towers within reach (closer and fresher with level). Reports show their age,
so prices at a distant station may have moved by the time you arrive."""
from ..core.data import STATIONS
from .market import buy_price, fx, sell_price
from .passengers import waiting
from .staff import book, level, perk
from ..core.ui import fmt_t, usd
from ..world.world import S, dist, real


def snapshot(st, i):
    """A report on station i as it is right now: what it sells and at what price, what it wants, who is waiting."""
    m = st["markets"][i]
    return {"t": st["t"],
            "prod": {c: {"stock": int(p["stock"]), "cap": p["cap"], "price": buy_price(st, i, c), "f": fx(st, "prod", c, i)} for c, p in m["prod"].items()},
            "dem": {c: {"price": sell_price(st, i, c), "f": fx(st, "demand", c, i)} for c in m["dem"]},
            "pax": {str(j): n for j, n in waiting(st, i).items()}}


def refresh_known(st, i): st.setdefault("known", {})[str(i)] = snapshot(st, i)


def market_view(st, i):
    """Station i as you can see it: live if your train stands in it, else the last report (None if you've never had one)."""
    t = st["trains"][st["active"]]
    if t["loc"] == i and t["dest"] is None: return snapshot(st, i)
    return st.get("known", {}).get(str(i))


def known_prices(st, c):
    """Buy prices of cargo c at every station you have a report for."""
    out = []
    for i in range(len(STATIONS)):
        v = market_view(st, i)
        if v and c in v["prod"]: out.append(v["prod"][c]["price"])
    return out


def update_known(st):
    """A clacks operator's towers keep reports fresh: stations within reach, as often as the operator's level allows."""
    if not level(st, "clacks"): return
    refresh = perk(st, "clacks", "refresh", 1e18); reach = perk(st, "clacks", "reach", 0)
    t = st["trains"][st["active"]]; known = st.setdefault("known", {})
    for i in range(len(STATIONS)):
        k = known.get(str(i))
        if dist(st, t["loc"], i) <= reach and (k is None or st["t"] - k["t"] >= refresh): refresh_known(st, i)


STALE = 300          # game-seconds: a report younger than this is still good enough that 'clacks all' won't charge for it


def fee(st, i):
    t = st["trains"][st["active"]]; return round(10 + 0.02 * dist(st, t["loc"], i), 2)


def _afford(st, f, what):
    """Clacks messages never eat more than a quarter of your cash (a $15 message is always allowed)."""
    if f <= max(15, 0.25 * st["money"]) and f <= st["money"]: return None
    return f"{what} costs {usd(f)} - that's more than you should spend on news right now (you have {usd(st['money'])})."


def send(st, i):
    """Pay the tower to clack a message to station i and back: a fresh report."""
    f = fee(st, i); no = _afford(st, f, f"A clacks message to {S(i)}")
    if no: return [no]
    st["money"] -= f; book(st, "clacks", -f); refresh_known(st, i)
    return [f"The tower clacks away to {S(i)} and back ({usd(f)}). The report is fresh."]


def send_all(st):
    """Ask every tower whose report is out of date. Reports that are already fresh aren't charged for."""
    t = st["trains"][st["active"]]; known = st.get("known", {})
    todo = [i for i in range(len(STATIONS)) if str(i) not in known or st["t"] - known[str(i)]["t"] >= STALE]
    if not todo: return ["Every report you hold is already fresh - nothing to ask."]
    f = round(sum(5 + 0.003 * dist(st, t["loc"], i) for i in todo), 2); no = _afford(st, f, f"Asking {len(todo)} towers")
    if no: return [no]
    st["money"] -= f; book(st, "clacks", -f)
    for i in todo: refresh_known(st, i)
    return [f"{len(todo)} towers clack back ({usd(f)}). Your reports are all fresh."]


def summary(st):
    ages = [st["t"] - st["known"][str(i)]["t"] for i in range(len(STATIONS)) if str(i) in st.get("known", {})]
    op = st.get("staff", {}).get("clacks")
    out = [f"You hold reports on {len(ages)} of {len(STATIONS)} stations" + (f": freshest {fmt_t(real(st, min(ages)))} old, oldest {fmt_t(real(st, max(ages)))} old." if ages else ".")]
    out.append("Your train's station is always live. " + (f"{op['name']} the clacks operator (level {op['level']}) keeps towers in reach up to date." if op
               else "Hire a clacks operator ('staff') to keep reports fresh, or pay per message."))
    return out
