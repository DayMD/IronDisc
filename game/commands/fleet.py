"""Your trains: the list, swapping, the shop, trailers, names, paint, repairs, listening, and the carriage works."""

from ..fleet.fuel import active as fuel_active, detail as fuel_detail, ensure as fuel_ensure, flavour_line as fuel_line, gauge as fuel_gauge, refuel as fuel_refuel, tank as fuel_tank
from ..core.data import COUNTRIES, DEPOT, MODELS, UNIQUE_OF, WAGONS, WORKS, WORKS_OF
from ..core.ui import BUSY, paint, usd
from ..economy.passengers import pax_cap
from ..economy.staff import book, perk
from ..fleet.liveries import LIVERIES, available, find_livery, label, livery_of, repaint, set_name, tag
from ..fleet.repairs import PARTS, band, listen_lines, quote, repair, worst
from ..fleet.trains import act, add_train, attached, cap, free_wagons, max_wagons, set_consist, train_line, wagon_price
from ..fleet.works import deliver, wname, works_lines
from ..world.world import S, find_cargo, find_country, find_train, find_wagon


def cmd_fuel(st, args=()):
    for line in fuel_detail(st, act(st)): print(line)


def cmd_refuel(st, args=()):
    t = act(st)
    if not fuel_active(st): return print("The whole network is electric: there is nothing to refuel.")
    if t["dest"] is not None and not t["wait"]: return print("Refuel while the train is standing in a station.")
    fuel_ensure(t); want = None
    if args and args[0].lower() != "full":
        pct = args[0].rstrip("%")
        if not pct.isdigit() or not 0 < int(pct) <= 100: return print("Usage: refuel [full | <percent>%]")
        want = fuel_tank(t) * int(pct) / 100 - t["fuel"]
        if want < 1: return print("The tank has at least that much already.")
    n, cost = fuel_refuel(st, t, want)
    if not n: return print("Nothing taken on: the tank is full, or you can't pay for any.")
    print(fuel_line(st, t, n, cost)); print(f"  Fuel gauge: {fuel_gauge(st, t)}")


def cmd_autofuel(st, args=()):
    if args and args[0].lower() in ("on", "off"): st["fuel_auto"] = args[0].lower() == "on"
    print("Trains top up by themselves when the tank won't do the next stretch." if st.get("fuel_auto", True) else "Trains will NOT top up by themselves: use 'refuel', or crawl when the tank runs out.")


def cmd_trains(st, args=()):
    for t in st["trains"]: print(train_line(st, t))
    if len(st["trains"]) > 1:
        print(f"  (* = your active train; the others wait in the depot at {S(DEPOT)} - drive there and 'train <n>' to swap)")


def cmd_shop(st, args=()):
    print("\n   #  Model                   Speed   Max trailers       Price")
    for i, (n, sp, mx, pr, pax) in enumerate(MODELS):
        print(f"  {i + 1:>2}  {n:<22} {sp:>4}km/h {mx:>9}   {usd(pr):>10}" + ("   passenger coaches only" if pax else ""))
    print(f"buytrain <model#> to buy: it waits in the depot at {S(DEPOT)} until you swap to it there ('train <n>'). New trains have no trailers.")


def cmd_buytrain(st, args):
    if not args or not args[0].isdigit() or not 1 <= int(args[0]) <= len(MODELS):
        return print("Usage: buytrain <model#>   (see 'shop')")
    mi = int(args[0]) - 1
    if st["money"] < MODELS[mi][3]: return print("Not enough money.")
    st["money"] -= MODELS[mi][3]; book(st, "trains", -MODELS[mi][3]); add_train(st, mi, DEPOT); n = len(st["trains"])
    print(f"Bought train #{n} ({MODELS[mi][0]}). It waits in the depot at {S(DEPOT)}: drive your active train there and 'train {n}' to swap. "
          "It has no trailers yet ('trailers' shows what to fit).")


def cmd_train(st, args=()):
    t = act(st)
    if args:
        i = find_train(st, " ".join(args))
        if i is None: return print("No such train - 'trains' lists them.")
        if i == st["active"]: print(f"{tag(t, True)} is already your active train.")
        elif t["loc"] != DEPOT or t["dest"] is not None:
            return print(f"You can only change trains at the depot ({S(DEPOT)}) - drive {tag(t)} there first.")
        elif t["cargo"] or t["pax"]:
            return print("Sell, deliver or 'unload' your cargo and passengers before leaving this train in the depot.")
        else:
            t["consist"] = {}; st["active"] = i
            print(f"{tag(t, True)} goes into the depot and its trailers return to your pool. {tag(st['trains'][i], True)} is now your active train.")
    t = act(st); print(f"Active train: #{t['id']} {label(t, MODELS[t['model']][0])} at {S(t['loc'])}. Everything you do now applies to it.")
    cmd_trains(st)


def cmd_trailers(st, args=()):
    t = act(st); m = MODELS[t["model"]]
    print(paint(f"\n== Train #{t['id']} {label(t, m[0])}: {attached(t)}/{max_wagons(st, t)} trailers, capacity {cap(t)} units + {pax_cap(t)} seats ==", "1;36"))
    for w, n in t["consist"].items():
        if n: print(f"  {wname(st, w, width=22)} x{n:<3} {n * WAGONS[w]['capacity']:>4} {'seats' if WAGONS[w].get('pax') else 'units'}   carries {', '.join(WAGONS[w]['carries'])}")
    if not attached(t): print("  no trailers - 'buytrailer' some, then 'fit' them")
    if m[4]: print("  (a passenger train: it only pulls passenger coaches)")
    spare = [f"{free_wagons(st, w)} {wname(st, w)}" for w in WAGONS if free_wagons(st, w) > 0]
    print("Depot (owned, not on any train): " + (", ".join(spare) or "none"))
    owned = sum(n for x, n in st["wagons"].items() if not WAGONS[x].get("unique"))
    print(f"\nTrailer shop (every regular trailer you own makes the next one dearer - you own {owned}):")
    for w, d in WAGONS.items():
        if not d.get("unique"):
            print(f"  {w:<22} {usd(wagon_price(st, w)):>9}   {d['capacity']} {'seats' if d.get('pax') else 'units'}, carries {', '.join(d['carries'])}   (you own {st['wagons'].get(w, 0)})")
    if UNIQUE_OF:
        print("\nUnique carriages (built at each country's carriage works - 'works'; gold = your train is in its home country):")
        for w, d in WAGONS.items():
            if d.get("unique"):
                print(f"  {wname(st, w, width=22)} {d['capacity']:>3} {'seats' if d.get('pax') else 'units'}, +{d['boost']:.0%} speed each in {COUNTRIES[d['host']]['name']}   (you own {st['wagons'].get(w, 0)})")
    print("buytrailer <type|cargo> [n]   fit <type|cargo> <n|max>   swap <old> <new> [n]   detach <type|cargo|all>")
    print("Fitting and removing trailers is free, but only while the train is at a station. Your depot of spare trailers is available at every station.")


def cmd_buytrailer(st, args=()):
    w = find_wagon(" ".join(args[:1])) if args else None
    if w is None: return print("Usage: buytrailer <trailer type or cargo> [n]   (see 'trailers')")
    if WAGONS[w].get("unique"):
        return print(f"The {wname(st, w)} can't be bought - it's built at {S(WORKS_OF[WAGONS[w]['host']])} from materials you deliver ('works' says what they need).")
    want = int(args[1]) if len(args) > 1 and args[1].isdigit() else 1
    bought, spent = 0, 0.0
    while bought < want and st["money"] >= wagon_price(st, w):
        pr = wagon_price(st, w); st["money"] -= pr; spent += pr; bought += 1
        st["wagons"][w] = st["wagons"].get(w, 0) + 1
    if not bought: return print(f"A {w} costs {usd(wagon_price(st, w))} - you have {usd(st['money'])}.")
    book(st, "trailers", -spent)
    t = act(st); err = set_consist(st, t, w, t["consist"].get(w, 0) + bought)
    print(f"Bought {bought} {w} for {usd(spent)}. " + (f"Fitted to {tag(t)}." if not err else f"In the depot ({err})."), end=" ")
    print(f"The next one costs {usd(wagon_price(st, w))}.")


def cmd_fit(st, args=()):
    t = act(st); w = find_wagon(args[0]) if args else None
    if w is None or len(args) < 2 or not (args[1] == "max" or args[1].isdigit()):
        return print("Usage: fit <trailer type or cargo> <n|max>   - how many of that trailer the active train pulls (free)")
    n = t["consist"].get(w, 0) + min(free_wagons(st, w), max_wagons(st, t) - attached(t)) if args[1] == "max" else int(args[1])
    err = set_consist(st, t, w, n)
    print(f"Can't: {err}." if err else f"{tag(t, True)} now pulls {t['consist'].get(w, 0)} {wname(st, w)}"
          f" ({attached(t)}/{max_wagons(st, t)} trailers, capacity {cap(t)}).")


def cmd_swap(st, args=()):
    t = act(st); a = find_wagon(args[0]) if args else None; b = find_wagon(args[1]) if len(args) > 1 else None
    if a is None or b is None or a == b: return print("Usage: swap <old type> <new type> [n]   - change trailer types on the active train, free")
    have = t["consist"].get(a, 0)
    k = min(int(args[2]) if len(args) > 2 and args[2].isdigit() else have, have, free_wagons(st, b))
    if k <= 0: return print(f"Nothing to swap: the train pulls {have} {a} and the depot has {free_wagons(st, b)} spare {b}.")
    err = set_consist(st, t, a, have - k) or set_consist(st, t, b, t["consist"].get(b, 0) + k)
    print(f"Can't: {err}." if err else f"Swapped {k} {wname(st, a)} for {k} {wname(st, b)} on {tag(t)}. Capacity now {cap(t)}.")


def cmd_detach(st, args=()):
    t = act(st)
    if not args: return print("Usage: detach <trailer type|cargo|all> [n|all]   - take trailers off the active train (back to your depot)")
    if args[0].lower() == "all": wanted = list(t["consist"].items())
    else:
        w = find_wagon(args[0])
        if w is None: return print("Unknown trailer type - 'trailers' lists them.")
        have = t["consist"].get(w, 0); wanted = [(w, min(int(args[1]), have) if len(args) > 1 and args[1].isdigit() else have)]
    done = []
    for w, n in wanted:
        err = set_consist(st, t, w, t["consist"].get(w, 0) - n)
        if err: print(f"Can't take off the {w}: {err}.")
        elif n: done.append(f"{n} {wname(st, w)}")
    print(f"Took {', '.join(done)} off {tag(t)}; they're back in your depot. Capacity now {cap(t)}." if done
          else "Nothing taken off.")


def cmd_works(st, args=()):
    t = act(st); here = WORKS.get(t["loc"]) if t["dest"] is None else None
    ci = find_country(" ".join(args)) if args else here
    if not UNIQUE_OF: return print("There are no carriage works in this world.")
    if args and ci is None: return print("Unknown country - 'countries' lists them.")
    print(paint("\n== Carriage works ==", "1;36"))
    for k in ([ci] if ci is not None else sorted(UNIQUE_OF)):
        for line in works_lines(st, k): print(("  " if line.startswith(" ") else "") + line)
        if ci is None: print()
    if ci is None: print("Visit a works to get its quote; 'deliver' hands over materials your train carries. 'works <country>' for one.")
    elif here == ci: print("\nYou're at the works: 'deliver [cargo] [n]' hands over what your train carries.")


def cmd_deliver(st, args=()):
    t = act(st)
    if t["dest"] is not None: return print(BUSY)
    c = find_cargo(args[0]) if args else None
    if args and not c: return print("Unknown cargo.")
    q = int(args[1]) if len(args) > 1 and args[1].isdigit() else None
    for line in deliver(st, t, c, q): print(line)
    ci = WORKS.get(t["loc"])
    if ci in UNIQUE_OF:
        for line in works_lines(st, ci)[1:]: print(line)


def cmd_listen(st, args=()):
    t = act(st)
    print(paint(f"\n== Listening to {tag(t)} ({MODELS[t['model']][0]}) ==", "1;36"))
    for line in listen_lines(t): print("  " + line)
    if worst(t) >= 45: print("\nIt sounds as though a visit to a workshop ('repair') would do it good.")


def cmd_repair(st, args=()):
    t = act(st)
    if t["dest"] is not None and not t["wait"]: return print("Repairs are done at a station - wait until the train stops.")
    q = quote(t, perk(st, "mechanic", "repair", 1.0))
    if not args:
        print(paint(f"\n== The workshop looks over {tag(t)} ==", "1;36"))
        for p in PARTS: print(f"  {p.capitalize():<10} {({'fresh': 'like new', 'sound': 'sound', 'worn': 'worn', 'tired': 'tired', 'failing': 'failing'})[band(t['wear'].get(p, 0.0))]:<9} {usd(q[p]):>8} to mend")
        print(f"  {'Everything':<20} {usd(sum(q.values())):>8}\n'repair all' or 'repair <part>'. The workshop never takes more than 80% of your cash, and a worn train still runs.")
        return
    word = args[0].lower(); which = None if word in ("all", "everything") else next((p for p in PARTS if p.startswith(word)), "?")
    if which == "?": return print("Parts: " + ", ".join(PARTS) + " (or 'all').")
    for line in repair(st, t, which): print(line)


def cmd_name(st, args=()):
    t = act(st)
    if not args:
        return print(f"Train #{t['id']} " + (f"is called {tag(t)}." if t.get("name") else "has no name.") + " 'name <name>' fits a plate (up to 24 letters); 'name clear' removes it.")
    if t["dest"] is not None and not t["wait"]: return print("Fit a name plate while the train is standing in a station.")
    print(set_name(st, t, " ".join(args)))


def cmd_livery(st, args=()):
    t = act(st); cur = livery_of(t)
    if not args:
        print(paint(f"\n== Liveries for {tag(t)} ({MODELS[t['model']][0]}), now in {cur['name']} ==", "1;36"))
        for L in LIVERIES.values():
            ok, why = available(st, t, L); own = L["id"] in t.get("owned", ["plain"])
            shown = paint(f"{L['name']:<24}", L["code"]) if L.get("code") else f"{L['name']:<24}"
            cost = "yours" if own else (usd(L["price"]) if ok else "locked")
            print(f"  {'*' if L['id'] == cur['id'] else ' '} {shown} {cost:>7}  " + (paint(why, "2") if not ok else L["text"]))
        return print(f"'livery <name>' repaints at the paint shed in the depot ({S(DEPOT)}). Paint you own can be put back for free.")
    L = find_livery(" ".join(args))
    if not L: return print("No such livery - 'livery' lists them.")
    if t["loc"] != DEPOT or t["dest"] is not None: return print(f"The paint shed is at the depot ({S(DEPOT)}) - bring the train there.")
    ok, why = available(st, t, L)
    if not ok: return print(f"Not yet: {why}.")
    print(repaint(st, t, L))
