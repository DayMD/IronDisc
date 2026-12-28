"""Buying, selling and price information: the market, cargo comparisons, buy, sell, unload, and the clacks."""

from ..core.data import COUNTRIES, PRICES, STATIONS, WAGON_OF
from ..core.ui import BUSY, LEGEND, fmt_cargo, fmt_t, paint, pnl, rate, usd
from ..economy.clacks import market_view, send, send_all, summary
from ..economy.passengers import pax_aboard
from ..fleet.liveries import tag
from ..fleet.trains import act, cap, do_buy, do_sell, type_cap
from ..world.world import S, find_cargo, find_station, real
from .common import carried, show_market, where_arg


def cmd_cargo(st, args):
    c = find_cargo(args[0]) if args else None
    if not c: return print("Usage: cargo <name>   (" + ", ".join(PRICES) + ")")
    print(paint(f"\n== {c} (base value {usd(PRICES[c])}) - from your latest reports ==", "1;36"))
    ref = carried(st, c); buys, sells, none = [], [], 0
    for i in range(len(STATIONS)):
        v = market_view(st, i)
        if v is None: none += 1; continue
        age = st["t"] - v["t"]
        if c in v["prod"]: buys.append((v["prod"][c]["price"], i, v["prod"][c]["stock"], age))
        if c in v["dem"]: sells.append((v["dem"][c]["price"], i, age))
    old = lambda age: "" if age < 60 else f"   [{fmt_t(real(st, age))} old]"
    if ref is not None: print(f"  You paid {usd(ref)} each for the {c} you're carrying.")
    for pr, i, stock, age in sorted(buys): print(f"  BUY  at {i + 1:>2}. {S(i):<20} stock {stock:>4}   {usd(pr)}{old(age)}")
    for pr, i, age in sorted(sells, reverse=True): print(f"  SELL at {i + 1:>2}. {S(i):<20}                {rate(usd(pr), pr, ref)}{old(age)}")
    if ref is not None: print(paint(LEGEND, "2"))
    if not buys: print("  Nobody sells this directly - sell its raw ingredients to an industry that makes it!")
    if none: print(f"  ({none} stations have never reported.) Reports marked old may be out of date: 'clacks <station>', or hire a clacks operator.")


def cmd_buy(st, args):
    t = act(st)
    if len(args) < 2: return print("Usage: buy <cargo> <qty|max>   (loads your active train)")
    c = find_cargo(args[0])
    if not c: return print("Unknown cargo.")
    if t["dest"] is not None: return print(BUSY)
    if c not in st["markets"][t["loc"]]["prod"]: return print(f"{S(t['loc'])} has no {c} for sale.")
    q = 10 ** 9 if args[1] == "max" else int(args[1]) if args[1].isdigit() else 0
    if type_cap(t, WAGON_OF[c]) == 0:
        return print(f"{tag(t, True)} has no {WAGON_OF[c]} to carry {c}. Fit some with 'fit {c.lower()} <n>' (buy them with 'buytrailer').")
    n, cost = do_buy(st, t, c, q)
    print(f"Bought {n} {c} for {usd(cost)}." if n else "Couldn't buy any (no stock, no space, or no money).")


def cmd_sell(st, args=()):
    t = act(st)
    if t["dest"] is not None: return print(BUSY)
    c = find_cargo(args[0]) if args else None
    if args and not c: return print("Unknown cargo.")
    q = int(args[1]) if len(args) > 1 and args[1].isdigit() else None
    sold, total, profit = do_sell(st, t, c, q)
    print(f"Sold {fmt_cargo(sold)} for {usd(total)} (profit {pnl(profit)})." if sold else f"{S(t['loc'])} doesn't want that.")


def cmd_market(st, args=()):
    s = where_arg(st, args)
    if s is None: return print("Usage: market [station]   (default: where your active train is)")
    t = act(st)
    print(paint(f"\n== Market: {S(s)} ({STATIONS[s][1]}, {COUNTRIES[STATIONS[s][5]]['name']}) ==", "1;36"))
    show_market(st, s)
    print(f"  {tag(t, True)} carries: {fmt_cargo(t['cargo'])} ({sum(t['cargo'].values())}/{cap(t)})")


def cmd_unload(st, args=()):
    t = act(st); only_pax = bool(args) and args[0].lower().startswith("pass")
    c = None if (not args or only_pax) else find_cargo(args[0])
    if args and not only_pax and not c: return print("Unknown cargo.")
    q = int(args[1]) if len(args) > 1 and args[1].isdigit() else None
    dumped = {}
    for k in list(t["cargo"]):
        if only_pax or (c and k != c): continue
        n = min(t["cargo"][k], q or 10 ** 9); basis = t["cost"].get(k, 0.0) * n / t["cargo"][k]
        t["cargo"][k] -= n; t["cost"][k] = t["cost"].get(k, 0.0) - basis
        if t["cargo"][k] <= 0: del t["cargo"][k]; t["cost"].pop(k, None)
        dumped[k] = n
    pax = pax_aboard(t) if (not args or only_pax) else 0
    if pax: t["pax"] = {}
    parts = ([fmt_cargo(dumped)] if dumped else []) + ([f"{pax} passengers"] if pax else [])
    print(f"Dumped {', '.join(parts)} - no payment, just gone." if parts else "Nothing to unload.")


def cmd_clacks(st, args=()):
    if not args:
        print(paint("\n== The clacks ==", "1;36"))
        for line in summary(st): print("  " + line)
        return print("  'clacks <station>' gets a fresh report (about $10 plus 2 cents a km); 'clacks all' asks every tower.")
    word = " ".join(args)
    if word.lower() in ("all", "everything"):
        for line in send_all(st): print(line)
        return
    s = find_station(word)
    if s is None: return print("Unknown station.")
    for line in send(st, s): print(line)
    show_market(st, s)
