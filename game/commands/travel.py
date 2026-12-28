"""Getting about: go, route, and the passengers who ride with you."""

from ..economy.guess import leg_key, when
from ..core.data import COUNTRIES, MODELS, STATIONS
from ..core.ui import BUSY, clock_at, fmt_t, paint, usd
from ..economy.clacks import market_view
from ..economy.market import fx
from ..economy.passengers import board_pax, fare, pax_aboard, pax_cap, rush, waiting
from ..fleet.liveries import tag
from ..fleet.trains import act, dispatch
from ..world.grades import line_note
from ..world.rails import path, rail_dist, route_time
from ..world.seasons import season_pax
from ..world.world import S, dist, find_station, real
from .common import where_arg


def cmd_go(st, args=()):
    t = act(st); args = list(args)
    stopping = bool(args) and args[-1].lower() in ("stopping", "stops", "calling")
    if stopping: args.pop()
    if t["dest"] is not None: return print(BUSY)
    s = find_station(" ".join(args)) if args else t.get("goal")
    if s is None: return print("Usage: go <station> [stopping]      ('go' on its own carries on after a stop)")
    if s == t["loc"]: return print("Already there.")
    a = t["loc"]
    if not dispatch(st, t, s, stopping): return print(f"No track joins {S(a)} and {S(s)}.")
    via = [S(t["dest"])] + [S(i) for i in t["route"][:-1]] if t["route"] else []
    eta = route_time(st, t["model"], a, s) / t["spd"]
    print(f"{tag(t, True)} sets off for {S(s)}" + (f" via {', '.join(via)}" if via else "") + (" (stopping at every station)" if stopping and via else "")
          + f": {rail_dist(st, a, s):.0f} km by rail, ETA {when(st, eta, leg_key(t))}.")


def cmd_passengers(st, args=()):
    s = where_arg(st, args)
    if s is None: return print("Usage: passengers [station]")
    t = act(st); mult, label = rush(); mult *= season_pax(st) * fx(st, "pax", None, s); v = market_view(st, s); q = {int(k): n for k, n in v["pax"].items() if n >= 1} if v else {}
    print(paint(f"\n== Passengers at {S(s)}: {label} (demand x{mult:.2g}) ==", "1;36"))
    if v and st["t"] - v["t"] >= 60: print(paint(f"  (a clacks report, {fmt_t(real(st, st['t'] - v['t']))} old)", "2"))
    for j, n in sorted(q.items(), key=lambda kv: -kv[1])[:15]:
        print(f"  to {S(j):<20} {n:>4} waiting   {usd(fare(st, s, j)):>6} each   {rail_dist(st, s, j):5.0f} km   {when(st, route_time(st, t['model'], s, j), 'pax:%d:%d:%d' % (t['model'], s, j), False)}")
    if not q: print("  nobody waiting right now - the quiet hours bring fewer passengers.")
    aboard = {}
    for key, n in t["pax"].items(): d = int(key.split(">")[1]); aboard[d] = aboard.get(d, 0) + n
    print(f"\n{tag(t, True)}: {pax_aboard(t)}/{pax_cap(t)} seats taken" + (" - for " + ", ".join(f"{S(d)} ({n})" for d, n in aboard.items()) if aboard else ""))
    if not pax_cap(t): print("  no passenger coaches yet - 'buytrailer passenger', then 'fit passenger <n>' at a station.")
    print("board <destination> [n|max]    board all    (passengers only get off, and only pay, at their own destination)")


def cmd_board(st, args=()):
    t = act(st)
    if t["dest"] is not None and not t["wait"]: return print("Passengers can only board while the train is standing in a station.")
    if not args: return print("Usage: board <destination> [n|max]   |   board all")
    s = t["loc"]; q = waiting(st, s); args = list(args)
    if args[0].lower() == "all": targets = [(j, 10 ** 9) for j in sorted(q, key=lambda j: -q[j])]
    else:
        n = 10 ** 9
        if len(args) > 1 and (args[-1].isdigit() or args[-1] == "max"): n = int(args[-1]) if args[-1].isdigit() else n; args = args[:-1]
        j = find_station(" ".join(args))
        if j is None or j == s: return print("Unknown destination (or that's where you already are).")
        targets = [(j, n)]
    boarded = [f"{k} for {S(j)}" for j, n in targets for k in [board_pax(st, t, j, n)] if k]
    if boarded: print(f"Boarded {', '.join(boarded)}. Seats taken {pax_aboard(t)}/{pax_cap(t)}. They get off, and pay, at their own station.")
    elif not pax_cap(t): print("No passenger coaches on this train - 'buytrailer passenger', then 'fit passenger <n>'.")
    elif pax_aboard(t) >= pax_cap(t): print("The train is full.")
    else: print("Nobody is waiting for that destination.")


def cmd_route(st, args=()):
    s = find_station(" ".join(args)) if args else None
    if s is None: return print("Usage: route <station>   - how your train would get there by rail")
    t = act(st); p = path(st, t["loc"], s)
    if s == t["loc"]: return print("You're already there.")
    if not p: return print(f"No track joins {S(t['loc'])} and {S(s)}.")
    print(paint(f"\n== By rail from {S(t['loc'])} to {S(s)} ==", "1;36"))
    for x, y in zip(p, p[1:]): print(f"  {S(x):<22} -> {S(y):<22} {dist(st, x, y):5.0f} km   ({COUNTRIES[STATIONS[y][5]]['name']}){line_note(st, MODELS[t['model']][1], x, y)}")
    guess = when(st, route_time(st, t['model'], t['loc'], s), 'route:%d:%d:%d' % (t['model'], t['loc'], s), False)
    print(f"  {len(p) - 1} leg{'s' if len(p) > 2 else ''}, {rail_dist(st, t['loc'], s):.0f} km: {guess} for a {MODELS[t['model']][0]} at normal speed (weather, wear and carriages change that).")
