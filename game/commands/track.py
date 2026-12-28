"""Track building: quote a line, pay for the land, deliver materials, give a site up."""

from ..core.ui import paint, usd
from ..economy.building import MAX_PROJECTS, T, built_line, cancel, deliver, line_lines, lines_lines, project_lines, quote, quote_lines, quote_upgrade, site, start
from ..fleet.trains import act
from ..world.world import S, find_station


def _stations(words):
    """Two stations from 'a to b' (names with spaces need the 'to') or from exactly two words (names with no spaces, or numbers)."""
    low = [w.lower() for w in words]
    if "to" in low: i = low.index("to"); left, right = " ".join(words[:i]), " ".join(words[i + 1:])
    elif len(words) == 2: left, right = words
    else: return None
    a, b = find_station(left), find_station(right)
    return (a, b) if a is not None and b is not None else None


KIND_WORDS = {"grade": "grade", "speed": "grade", "capacity": "cap", "cap": "cap", "electric": "elec", "electrify": "elec", "electrification": "elec", "wires": "elec"}


def cmd_track(st, args=()):
    sub = args[0].lower() if args else ""
    if sub in ("electrify", "electrification"): args = ("upgrade",) + tuple(args[1:]) + ("electric",); sub = "upgrade"
    if sub == "lines":
        for line in lines_lines(st): print(line)
        return
    if sub in ("line", "upgrade"):
        words, kind = list(args[1:]), None
        if words and words[-1].lower() in KIND_WORDS: kind = KIND_WORDS[words.pop().lower()]
        pair = _stations(words)
        if pair is None: return print(f"Usage: track {sub} <station> to <station>" + (" grade|capacity|electric" if sub == "upgrade" else " [grade|capacity|electric]"))
        if sub == "upgrade":
            if kind is None: return print("Say which: 'track upgrade <a> to <b> grade' (the speed limit), '... capacity' (loops, signals, a second track) or '... electric' (no more fuel). 'track line <a> to <b>' shows the prices.")
            return print(start(st, pair[0], pair[1], kind))
        if kind is None:
            for line in line_lines(st, *pair): print(line)
            return
        q, why = quote_upgrade(st, pair[0], pair[1], kind)
        for line in ([why] if q is None else quote_lines(st, q) + [f"  'track upgrade {S(pair[0])} to {S(pair[1])} { {'grade': 'grade', 'cap': 'capacity', 'elec': 'electric'}[kind] }' pays for the land and opens the site."]): print(line)
        return
    if sub == "deliver":
        pid = int(args[1].lstrip("#")) if len(args) > 1 and args[1].lstrip("#").isdigit() else None
        for line in deliver(st, act(st), pid): print(line)
        return
    if sub == "cancel":
        return print(cancel(st, int(args[1].lstrip("#"))) if len(args) > 1 and args[1].lstrip("#").isdigit() else "Usage: track cancel <site number>")
    if sub == "build" or args:
        pair = _stations(list(args[1:] if sub == "build" else args))
        if pair is None: return print("Usage: track <station> to <station>   (a quote)   |   track build <station> to <station>")
        if sub == "build": return print(start(st, *pair))
        q, why = quote(st, *pair)
        if q is None: return print(why)
        for line in quote_lines(st, q): print(line)
        return print(f"  'track build {S(pair[0])} to {S(pair[1])}' pays for the land and opens the site; the materials come after.")
    s = site(st); print(paint("\n== Track building ==", "1;36"))
    print(f"  'track <a> to <b>' quotes a new line (cost, materials, and how much shorter the journey gets); 'track build <a> to <b>' pays for the land and opens a site.")
    print(f"  Lines must be {T.get('min_km', 30)}-{T.get('max_km', 700)} km and save at least {T.get('min_saving', 0.12):.0%} on the route you have; up to {MAX_PROJECTS} sites at a time.")
    print("  Slower trains and oncoming trains hold you up on busy lines, a faster locomotive more: 'track lines' shows where, 'track line <a> to <b>' what an upgrade would do.")
    if s["projects"]:
        print(f"  SITES ({len(s['projects'])}/{MAX_PROJECTS}):")
        for p in s["projects"]:
            for line in project_lines(st, p): print(line)
    if s["built"]: print("  YOUR LINES: " + built_line(st))
    if not s["projects"] and not s["built"]: print("  No sites open and no lines of your own yet.")
