"""Helpers several commands share: which station an argument means, what you paid for what you carry, and the market display."""

from ..fleet.fuel import active as fuel_active, price as fuel_price
from ..core.ui import LEGEND, fmt_t, paint, rate, usd
from ..economy.contracts import station_lines
from ..economy.clacks import known_prices, market_view
from ..economy.passengers import rush
from ..fleet.trains import act
from ..world.world import S, find_station, real


def where_arg(st, args): return find_station(" ".join(args)) if args else act(st)["loc"]


def carried(st, c):
    """What the active train paid per unit for the cargo it is carrying (None if it carries none)."""
    t = act(st); n = t["cargo"].get(c, 0)
    return t["cost"].get(c, 0.0) / n if n else None


def show_market(st, s):
    v = market_view(st, s)
    if v is None: return print(f"  No report from here yet - go there, hire a clacks operator ('staff'), or 'clacks {S(s).lower().replace(' ', '_')}'.")
    age = st["t"] - v["t"]
    if age >= 60: print(paint(f"  (a clacks report, {fmt_t(real(st, age))} old - prices may have moved since)", "2"))
    if v["prod"]: print("  FOR SALE (you buy):")
    for c, p in v["prod"].items():
        f = p["f"]; note = "" if f == 1 else (" - output halted" if f == 0 else f" - output x{f:g}")
        prices = known_prices(st, c); pr = p["price"]; avg = sum(prices) / len(prices) if prices else pr; diff = (pr / avg - 1) * 100
        vs = "" if abs(diff) < 1 else f", {abs(diff):.0f}% {'below' if diff < 0 else 'above'}"
        print(f"    {c:<10} {p['stock']:>4}/{p['cap']}   {usd(pr):>6} each  (avg {usd(avg)}{vs}){note}")
    if v["dem"]: print("  WANTED (you sell):")
    for c, d in v["dem"].items():
        f = d["f"]; note = "" if f == 1 else f" (x{f:g} demand!)"
        print(f"    {c:<10} {rate(usd(d['price']).rjust(6), d['price'], carried(st, c))} each{note}")
    if any(carried(st, c) is not None for c in v["dem"]): print(paint(LEGEND, "2"))
    w = sum(v["pax"].values())
    if w: print(f"  PASSENGERS: {w} waiting ({rush()[1]}) - 'passengers' shows where they want to go")
    for line in station_lines(st, s): print(paint(line, "33"))
    if fuel_active(st): print(paint(f"  FUEL here: coal ${fuel_price(st, s, 'coal'):.2f}, diesel ${fuel_price(st, s, 'diesel'):.2f} a unit", "2"))
