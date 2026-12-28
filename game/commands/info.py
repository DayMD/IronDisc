"""Looking around: status, the map, stations, countries, industries, the calendar, weather and the news."""

from ..economy.guess import when
from ..core.config import LOG, NEWS, OPT
from ..core.data import COUNTRIES, MODELS, NOTES, PRICES, STATIONS
from ..core.ui import clock_at, fmt_t, paint, stamp, usd
from ..economy.building import summary as track_line
from ..economy.contracts import summary as contracts_line
from ..economy.passengers import rush
from ..world.rails import adjacency, rail_dist, route_time
from ..world.seasons import season_line
from ..world.weather import weather_line, weather_report
from ..world.world import S, cl, dist, find_country, real
from .common import show_market, where_arg
from .fleet import cmd_trains


def cmd_status(st, args=()):
    print(f"\nCash {paint(usd(st['money']), '33')}   Total earned {usd(st['earned'])}   "
          f"Clock {stamp()} ({rush()[1]})   Time scale {st['scale']}/10")
    cmd_trains(st)
    print(weather_line(st))
    print(season_line(st))
    if contracts_line(st): print(contracts_line(st))
    if track_line(st): print(track_line(st))
    for title, lines in (("Recent events", LOG[-6:]), ("Latest news", NEWS[-3:])):
        if lines:
            print(f"\n{title}:")
            for line in lines: print("  " + line)


def cmd_map(st, args=()):
    ci = find_country(" ".join(args)) if args else None
    if args and ci is None: return print("Unknown country - 'countries' lists them.")
    idx = [i for i in range(len(STATIONS)) if ci is None or STATIONS[i][5] == ci]
    mk = st["markets"]; pad = 60
    x0, x1 = min(mk[i]["x"] for i in idx) - pad, max(mk[i]["x"] for i in idx) + pad
    y0, y1 = min(mk[i]["y"] for i in idx) - pad, max(mk[i]["y"] for i in idx) + pad
    cols, rows = 118, 36
    sc = min((cols - 4) / (x1 - x0), 2 * (rows - 1) / (y1 - y0))          # one row is about two columns tall
    grid = [[" "] * cols for _ in range(rows)]; hidden = 0
    for i in idx:
        label = f"{i + 1}{cl(STATIONS[i][5])}"; w = len(label)
        r0 = int((mk[i]["y"] - y0) * sc / 2); c0 = min(cols - w, int((mk[i]["x"] - x0) * sc)); spot = None
        for dc in range(8):
            spot = next(((r, c0 + dc) for r in (r0, r0 - 1, r0 + 1, r0 - 2, r0 + 2)
                         if 0 <= r < rows and c0 + dc + w < cols and all(ch == " " for ch in grid[r][c0 + dc:c0 + dc + w + 1])), None)
            if spot: break
        if spot: grid[spot[0]][spot[1]:spot[1] + w] = list(label)
        else: hidden += 1
    for i, j in st["links"]:                                           # the track, in dots, round the labels
        if ci is not None and (STATIONS[i][5] != ci or STATIONS[j][5] != ci): continue
        (x1, y1), (x2, y2) = [(int((mk[k]["x"] - x0) * sc), int((mk[k]["y"] - y0) * sc / 2)) for k in (i, j)]
        steps = max(abs(x2 - x1), abs(y2 - y1), 1)
        for n in range(steps + 1):
            x, y = round(x1 + (x2 - x1) * n / steps), round(y1 + (y2 - y1) * n / steps)
            if 0 <= y < rows and 0 <= x < cols and grid[y][x] == " ": grid[y][x] = "."
    print("+" + "-" * cols + "+")
    for row in grid: print("|" + "".join(row) + "|")
    print("+" + "-" * cols + "+")
    legend = [f"{cl(k)} = {COUNTRIES[k]['name']}" for k in sorted({STATIONS[i][5] for i in idx})]
    for k in range(0, len(legend), 5): print("  " + "    ".join(legend[k:k + 5]))
    if hidden: print(f"({hidden} stations hidden by crowding - try 'map <country>')")
    print("Number = station, letter = country, dots = track. 'stations' lists them; 'route <station>' plans a journey by rail.")


def cmd_stations(st, args=()):
    ci = find_country(" ".join(args)) if args else None
    if args and ci is None: return print("Unknown country - 'countries' lists them.")
    print("\n  #  Station              Country         Industry          You can BUY                You can SELL")
    for i, s in enumerate(STATIONS):
        if ci is not None and s[5] != ci: continue
        m = st["markets"][i]
        buy = ", ".join(m["prod"]) or "-"; sell = ", ".join(m["dem"]) or "-"
        print(f"{i + 1:>3}  {s[0]:<20} {COUNTRIES[s[5]]['name']:<15} {s[1]:<17} {buy:<26} {sell}")


def cmd_station(st, args=()):
    s = where_arg(st, args)
    if s is None: return print("Usage: station [name|number]")
    print(paint(f"\n== {s + 1}. {S(s)} ({STATIONS[s][1]}, {COUNTRIES[STATIONS[s][5]]['name']}) ==", "1;36"))
    here = [f"#{t['id']}" for t in st["trains"] if t["loc"] == s and t["dest"] is None]
    if STATIONS[s][0] in NOTES: print(paint("  " + NOTES[STATIONS[s][0]], "2"))
    print("Trains here: " + (", ".join(here) or "none"))
    show_market(st, s)
    print("\nTrack from here: " + ", ".join(f"{S(j)} {km:.0f} km" for j, km in sorted(adjacency(st)[s], key=lambda x: x[1])))
    best = max((t["model"] for t in st["trains"]), key=lambda mi: MODELS[mi][1])
    print(f"\nNearest stations by rail (travel time for your fastest train, the {MODELS[best][0]}):")
    for i in sorted((i for i in range(len(STATIONS)) if i != s), key=lambda i: rail_dist(st, s, i))[:8]:
        print(f"  {i + 1:>2}. {S(i):<20} {rail_dist(st, s, i):4.0f} km   {when(st, route_time(st, best, s, i), f'list:{best}:{s}:{i}', False)}")


def cmd_news(st, args=()):
    if args and args[0].lower() in ("on", "off"):
        OPT["news"] = args[0].lower() == "on"
        return print("Live news pop-ups " + ("on." if OPT["news"] else "off ('news' still lists headlines)."))
    print(paint("\n== News ==", "1;35"))
    for line in NEWS[-10:] or ["Nothing yet - a quiet day on the rails."]: print("  " + line)
    live = [e for e in st["fx"] if e["until"] > st["t"]]
    if live:
        print("\nActive right now:")
        for e in live: print(f"  {e['txt']} ({fmt_t(real(st, e['until'] - st['t']))} left, until {clock_at(real(st, e['until'] - st['t']), False)})")


def cmd_chains(st, args=()):
    def places(pred): return [S(i) for i, s in enumerate(STATIONS) if pred(s)]
    def walk(c, ind):
        end = places(lambda s: c in s[3])
        if end: print(f"{ind}sold to: {', '.join(end)}")
        outs = {}
        for i, s in enumerate(STATIONS):
            if c in s[4]: outs.setdefault(s[4][c] + (s[1],), []).append(S(i))
        for (o, ratio, kind), where in outs.items():
            print(f"{ind}-> {paint(o, '1')} (x{ratio:g}) made at {kind}: {', '.join(where)}")
            walk(o, ind + "     ")
    print(paint("\n== Production chains ==", "1;36"))
    for c in PRICES:
        src = places(lambda s: c in s[2])
        if src:
            print(f"\n{paint(c, '1;33')} - produced at: {', '.join(src)}")
            walk(c, "   ")
    print("\nDeliver an input to an industry and it makes the output, which you can then buy there.")


def cmd_countries(st, args=()):
    print(paint("\n== Countries ==", "1;36"))
    members = [[i for i, s in enumerate(STATIONS) if s[5] == ci] for ci in range(len(COUNTRIES))]
    for ci, c in enumerate(COUNTRIES):
        e = st["countries"][ci]["econ"]
        mood = "booming" if e > 1.15 else "strong" if e > 1.05 else "stable" if e > 0.95 else "weak" if e > 0.85 else "in recession"
        towns = [f"{i + 1} {S(i)}" for i in members[ci]]
        print(f"\n{cl(ci)}) {c['name']}   wealth x{c['wealth']:g}   economy {e:.2f} ({mood}) - towns pay x{c['wealth'] * e:.2f}")
        for k in range(0, len(towns), 5): print("     " + ", ".join(towns[k:k + 5]))
    print("\nNearest neighbours (distance between the closest towns):")
    for a, ca in enumerate(COUNTRIES):
        near = sorted((min(dist(st, i, j) for i in members[a] for j in members[b]), COUNTRIES[b]["name"])
                      for b in range(len(COUNTRIES)) if b != a)[:3]
        print(f"  {ca['name']}: " + ", ".join(f"{n} {d:.0f} km" for d, n in near))


def cmd_weather(st, args=()):
    print(paint("\n== Weather ==", "1;36"))
    for line in weather_report(st): print(line)


def cmd_calendar(st, args=()):
    from ..world.seasons import calendar_lines
    print(paint("\n== The Disc's year ==", "1;36"))
    for line in calendar_lines(st): print(line)
