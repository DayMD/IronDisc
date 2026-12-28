"""Building track: new lines and shortcuts, one at a time, paid for in cash and in cargo.

'track <a> to <b>' quotes a line between two stations: the land rights (cash, up front), and a bill of cargo for the
track bed, the bridges, the tunnels (shored up where the ground is hilly) and the sidings and signals at both ends.
It also shows how much shorter the journey would be. 'track build <a> to <b>' pays for the land and opens a site;
carry the materials to either end and 'track deliver' them. When the last arrives the navvies get to work, and when
they've finished the line joins the network for good: your trains, the other companies' trains and every journey
time follow it. The prices are meant to hurt; a good shortcut earns it back over a long game. Everything you can
tune is in data/track.json.

Existing lines can be upgraded the same way, one step at a time: their grade (the speed limit, which only your faster
locomotives feel) and their capacity (passing loops, signals, a second track: how much slower trains and oncoming
trains hold you up, see world/congestion.py). An upgrade is a site like a new line, for less. Numbers: data/lines.json."""
import json, os, random

from ..fleet.fuel import FUEL
from ..core.config import ROOT
from ..core.data import COUNTRIES, MODELS, PRICES, STATIONS
from ..core.ui import clock_at, fmt_t, log, paint, usd
from ..life.events import news
from ..world.congestion import traffic_word, weight
from ..world.grades import CAPS, DATA as L, GRADES, KINDS, key, level, set_level, state
from ..world.rails import path
from ..world.world import S, dist, real
from .staff import book

try:
    with open(os.path.join(ROOT, "data", "track.json"), encoding="utf-8") as f: T = json.load(f)
except (OSError, ValueError):
    T = {}
MIN_KM, MAX_KM = T.get("min_km", 30), T.get("max_km", 700)
MIN_SAVING, MAX_PROJECTS, RESERVE = T.get("min_saving", 0.12), T.get("max_projects", 3), T.get("reserve", 500)


def site(st): return state(st)


def _pair(a, b): return [min(a, b), max(a, b)]


def _linked(st, a, b): return _pair(a, b) in [_pair(*l) for l in st["links"]]


def _bill(spec, times=1.0):
    """{cargo: n} from a spec, for cargo the world has."""
    return {c: max(1, round(n * times)) for c, n in spec.items() if c in PRICES}


def _add(*bills):
    out = {}
    for b in bills:
        for c, n in b.items(): out[c] = out.get(c, 0) + n
    return out


def _terrain(ci): return T.get("terrain", {}).get(COUNTRIES[ci]["climate"], T.get("terrain", {}).get("default", 0.15))


def _features(a, b, km):
    """How many bridges and tunnels the ground between two towns needs. The same two towns always get the same ground."""
    rng = random.Random(f"{min(STATIONS[a][0], STATIONS[b][0])}|{max(STATIONS[a][0], STATIONS[b][0])}")
    bridges = round(km / T.get("bridge", {}).get("every_km", 90) * rng.uniform(0.5, 1.5))
    hills = (_terrain(STATIONS[a][5]) + _terrain(STATIONS[b][5])) / 2 * km / T.get("tunnel", {}).get("every_km", 110)
    return bridges, int(hills) + (1 if rng.random() < hills - int(hills) else 0)


def quote_upgrade(st, a, b, kind):
    """The price of the next grade or capacity step on the direct line a-b: (quote, None), or (None, why not)."""
    if not _linked(st, a, b): return None, f"There's no direct line between {S(a)} and {S(b)} to upgrade ('track lines' lists the ones that matter)."
    ladder = KINDS[kind]; cur = level(st, a, b, kind); what = {"grade": "grade", "cap": "capacity", "elec": "electrification"}[kind]
    if cur + 1 >= len(ladder): return None, (f"{S(a)} - {S(b)} is already electrified." if kind == "elec" else f"{S(a)} - {S(b)} already has the best {what} there is: {ladder[cur]['name']}.")
    if any(p.get("kind", "line") == kind and _pair(a, b) == _pair(p["a"], p["b"]) for p in site(st)["projects"]): return None, f"There's already a site open for that upgrade ('track' lists them)."
    nxt = ladder[cur + 1]
    for k2, need_lv in nxt.get("requires", {}).items():
        if level(st, a, b, k2) < need_lv: return None, f"Electrifying needs at least a {KINDS[k2][need_lv]['name']} first (heavier loads, and the masts need proper track): 'track line {S(a)} to {S(b)}'."
    km = dist(st, a, b); bridges, tunnels = _features(a, b, km); parts = [[nxt["name"], _bill(nxt.get("bill", {}), km)]]
    work = _add(_bill(T.get("bridge", {}).get("bill", {}), bridges), _bill(T.get("tunnel", {}).get("bill", {}), tunnels))
    if nxt.get("works") and work: parts.append([{"grade": "Strengthening bridges and tunnels", "cap": "Widening bridges and tunnels", "elec": "Wiring bridges and tunnels (and raising the roofs)"}[kind], {c: max(1, round(n * nxt["works"])) for c, n in work.items()}])
    need = _add(*(x[1] for x in parts)); wealth = (COUNTRIES[STATIONS[a][5]]["wealth"] + COUNTRIES[STATIONS[b][5]]["wealth"]) / 2
    return {"kind": kind, "level": cur + 1, "name": nxt["name"], "text": nxt.get("text", ""), "a": a, "b": b, "km": round(km, 1), "bridges": bridges, "tunnels": tunnels, "parts": parts, "need": need,
            "land": round(nxt.get("land_per_km", 0) * km * wealth + nxt.get("survey", L.get("survey", 500))), "border": False, "now": None, "now_km": None, "value": sum(n * PRICES[c] for c, n in need.items()),
            "build_s": round(km * nxt.get("build_s_per_km", L.get("build_s_per_km", 12)) + L.get("build_s_base", 600))}, None


def quote(st, a, b):
    """The price of a line between a and b: (quote, None), or (None, why not)."""
    if a == b: return None, "A line needs two different stations."
    km = dist(st, a, b)
    if km < MIN_KM: return None, f"{S(a)} and {S(b)} are only {km:.0f} km apart: too close to be worth a line (the shortest is {MIN_KM} km)."
    if km > MAX_KM: return None, f"{km:.0f} km is too far for one line (the longest is {MAX_KM} km): build it in stages."
    if _linked(st, a, b): return None, f"{S(a)} and {S(b)} are already joined by a direct line."
    if any(_pair(a, b) == _pair(p["a"], p["b"]) for p in site(st)["projects"]): return None, "There is already a site open for that line ('track' lists them)."
    now = path(st, a, b); now_km = sum(dist(st, x, y) for x, y in zip(now, now[1:])) if now else None
    if now_km is not None and km > (1 - MIN_SAVING) * now_km:
        return None, (f"That wouldn't shorten the journey much: it is already {now_km:.0f} km by rail against {km:.0f} km direct "
                      f"(a new line has to save at least {MIN_SAVING:.0%}).")
    bridges, tunnels = _features(a, b, km)
    parts = [["Track bed, %d km" % round(km), _bill(T.get("bed_per_km", {}), km)]]
    if bridges: parts.append([f"{bridges} bridge" + "s" * (bridges > 1), _bill(T.get("bridge", {}).get("bill", {}), bridges)])
    if tunnels: parts.append([f"{tunnels} tunnel" + "s" * (tunnels > 1) + " (shored up)", _bill(T.get("tunnel", {}).get("bill", {}), tunnels)])
    parts.append(["Sidings and signals, both ends", _bill(T.get("sidings", {}).get("bill", {}), 2)])
    need = _add(*(p[1] for p in parts)); ca, cb = STATIONS[a][5], STATIONS[b][5]
    wealth = (COUNTRIES[ca]["wealth"] + COUNTRIES[cb]["wealth"]) / 2
    land = T.get("land_per_km", 160) * km * wealth + T.get("survey", 2000); border = ca != cb
    if border: land = land * (1 + T.get("border_pct", 0.25)) + T.get("treaty", 4000)
    works = bridges + tunnels
    return {"kind": "line", "a": a, "b": b, "km": round(km, 1), "bridges": bridges, "tunnels": tunnels, "parts": parts, "need": need, "land": round(land), "border": border,
            "value": sum(n * PRICES[c] for c, n in need.items()), "build_s": round(km * T.get("build_s_per_km", 20) + works * T.get("build_s_per_work", 900) + T.get("build_s_sidings", 600)),
            "now": now, "now_km": round(now_km, 1) if now_km else None}, None


def _list(bill): return ", ".join(f"{c} {n}" for c, n in bill.items()) or "nothing"


def quote_lines(st, q):
    a, b = q["a"], q["b"]
    if q["kind"] != "line":
        old = KINDS[q["kind"]][q["level"] - 1]; new = KINDS[q["kind"]][q["level"]]; lim = lambda x: (f", limit {x['limit']}" if x.get("limit") else ", no limit") if "limit" in x else ""
        return [paint(f"\n== Upgrade: {S(a)} - {S(b)} ({q['km']:.0f} km) ==", "1;36"), f"  {old['name']}{lim(old)}  ->  {new['name']}{lim(new)}: {q['text']}.",
                f"  Land and survey: {usd(q['land'])}, in cash. Materials, about {usd(q['value'])} at base prices, to deliver at {S(a)} or {S(b)}:"] + \
               [f"    {label[:44]:<44} {_list(bill)}" for label, bill in q["parts"]] + [f"    {'In all':<44} {_list(q['need'])}",
                f"  Building takes about {fmt_t(real(st, q['build_s']))} once the last of it is delivered. You have {usd(st['money'])}."]
    out = [paint(f"\n== A new line: {S(a)} - {S(b)} ==", "1;36"),
           f"  {q['km']:.0f} km as the line would run. By rail today: " + (f"{q['now_km']:.0f} km via {', '.join(S(i) for i in q['now'][1:-1]) or 'no stops'}, so the new line would save "
                                                                         f"{q['now_km'] - q['km']:.0f} km ({1 - q['km'] / q['now_km']:.0%})." if q["now_km"] else "no way at all."),
           f"  Land rights: {usd(q['land'])}, in cash (survey and negotiation {usd(T.get('survey', 2000))}" + (f"; across the border: +{T.get('border_pct', 0.25):.0%} and a {usd(T.get('treaty', 4000))} treaty" if q["border"] else "") + ")",
           f"  Materials, in all about {usd(q['value'])} at base prices, to deliver at {S(a)} or {S(b)}:"]
    out += [f"    {label:<34} {_list(bill)}" for label, bill in q["parts"]]
    out += [f"    {'In all':<34} {_list(q['need'])}",
            f"  Building takes about {fmt_t(real(st, q['build_s']))} once the last of it is delivered. You have {usd(st['money'])}."]
    return out


def start(st, a, b, kind="line"):
    """Pay for the land and open a site, for a new line or for an upgrade (kind 'grade' or 'cap')."""
    s = site(st)
    if len(s["projects"]) >= MAX_PROJECTS: return f"You already have {MAX_PROJECTS} sites open - finish (or 'track cancel') one first."
    q, why = quote(st, a, b) if kind == "line" else quote_upgrade(st, a, b, kind)
    if q is None: return why
    if st["money"] - q["land"] < RESERVE: return f"The land rights are {usd(q['land'])}, and you'd need to keep at least {usd(RESERVE)} for running costs (you have {usd(st['money'])})."
    st["money"] -= q["land"]; book(st, "track", -q["land"]); s["seq"] += 1
    s["projects"].append({"id": s["seq"], **{k: q[k] for k in ("kind", "a", "b", "km", "need", "land", "value", "build_s", "bridges", "tunnels")}, "parts": q["parts"], "level": q.get("level"), "name": q.get("name"),
                          "got": {c: 0 for c in q["need"]}, "invested": 0.0, "done_at": None, "saving": round(q["now_km"] - q["km"]) if q["now_km"] else None})
    what = "the land" if kind == "line" else f"the land for the {q['name']} upgrade"
    return (f"{what[0].upper() + what[1:]} is yours ({usd(q['land'])}) and the site is open: #{s['seq']}, {S(a)} - {S(b)}. Now the materials: {_list(q['need'])}. "
            f"Carry them to {S(a)} or {S(b)} and 'track deliver'.")


def _left(p): return {c: n - p["got"][c] for c, n in p["need"].items() if n > p["got"][c]}


def _pct(p): return sum(p["got"][c] * PRICES[c] for c in p["need"]) / max(1, p["value"])


def deliver(st, t, pid=None):
    """Hand over what the train carries that a site here still needs. Returns lines."""
    if t["dest"] is not None and not t["wait"]: return ["Deliver while the train is standing in the station."]
    here = [p for p in site(st)["projects"] if t["loc"] in (p["a"], p["b"]) and (pid is None or p["id"] == pid)]
    if not here: return [f"There is no track site at {S(t['loc'])}" + (f" with number #{pid}." if pid else ".") + " ('track' lists them.)"]
    lines = []
    for p in here:
        if p["done_at"] is not None: lines.append(f"Site #{p['id']} has all its materials; the navvies are at work."); continue
        done = []
        for c, left in _left(p).items():
            have = t["cargo"].get(c, 0); n = min(left, have)
            if n <= 0: continue
            basis = t["cost"].get(c, 0.0) * n / have; t["cost"][c] = t["cost"].get(c, 0.0) - basis; t["cargo"][c] -= n
            if t["cargo"][c] <= 0: del t["cargo"][c]; t["cost"].pop(c, None)
            p["got"][c] += n; p["invested"] += basis; done.append(f"{n} {c}")
        if done: lines.append(f"Site #{p['id']} ({S(p['a'])} - {S(p['b'])}): delivered {', '.join(done)}. Materials now {_pct(p):.0%} of the bill.")
        else: lines.append(f"Site #{p['id']} ({S(p['a'])} - {S(p['b'])}) still needs {_list(_left(p))}; your train carries none of it.")
        if not _left(p):
            p["done_at"] = st["t"] + p["build_s"]
            lines.append(paint(f"All the materials are in at #{p['id']}. The navvies start; the work should be done in {fmt_t(real(st, p['build_s']))} ({clock_at(real(st, p['build_s']))}).", "32"))
    return lines


def cancel(st, pid):
    s = site(st); p = next((x for x in s["projects"] if x["id"] == pid), None)
    if p is None: return "No such site."
    if p["done_at"] is not None: return "Too late to stop it: the navvies are already working."
    s["projects"].remove(p)
    return f"Site #{pid} closed. The land rights ({usd(p['land'])}) and the materials already delivered are lost."


def tick(st):
    """Every half-minute: a line the navvies have finished joins the network."""
    s = site(st)
    for p in [p for p in s["projects"] if p["done_at"] is not None and p["done_at"] <= st["t"]]:
        s["projects"].remove(p); pair = _pair(p["a"], p["b"])
        if p.get("kind", "line") != "line":
            set_level(st, p["a"], p["b"], p["kind"], p["level"]); g = GRADES[p["level"]] if p["kind"] == "grade" else None
            if p["kind"] == "elec":
                n, m = electrified_count(st)
                news(st, random.choice(FUEL.get("electric_line", ["{a} - {b} is now electric."])).format(a=S(p["a"]), b=S(p["b"])) + f" ({n} of {m} lines electrified.)"); _check_electric(st)
            else: news(st, f"{S(p['a'])} - {S(p['b'])} is now {p['name']}: {KINDS[p['kind']][p['level']].get('text', '')}" + ((f" (speed limit {g['limit']})" if g["limit"] else " (no speed limit)") if g else "") + ".")
            continue
        if not _linked(st, *pair):
            st["links"].append(pair); s["built"].append(pair)
            if s.get("electric_all"): set_level(st, p["a"], p["b"], "elec", 1)          # once the whole network is electric, so is every new line
        news(st, f"A new line is open between {S(p['a'])} and {S(p['b'])}: {p['km']:.0f} km" + (f", saving {p['saving']} km on the old route." if p.get("saving") else ".") + " " + random.choice(T.get("opened", [""])))


def arrival_note(st, t):
    """A site here that the train can supply."""
    for p in site(st)["projects"]:
        if t["loc"] in (p["a"], p["b"]) and p["done_at"] is None:
            have = {c: min(n, t["cargo"].get(c, 0)) for c, n in _left(p).items() if t["cargo"].get(c, 0) > 0}
            if have: log(st, f"Track site #{p['id']} ({S(p['a'])} - {S(p['b'])}) can use {_list(have)} - 'track deliver'")


def summary(st):
    ps = site(st)["projects"]
    if not ps: return ""
    open_ = [p["done_at"] for p in ps if p["done_at"] is not None]
    mats = [p for p in ps if p["done_at"] is None]
    bits = ([f"{len(mats)} waiting for materials ({sum(_pct(p) for p in mats) / len(mats):.0%} in)"] if mats else []) + ([f"{len(open_)} being built (first open in {fmt_t(real(st, max(0, min(open_) - st['t'])))})"] if open_ else [])
    return "Track: " + ", ".join(bits)


def project_lines(st, p):
    head = f"  #{p['id']:<3} {S(p['a'])} - {S(p['b'])}, {p['km']:.0f} km" + (f" (saves {p['saving']} km)" if p.get("saving") else "") + (f": upgrade to {p['name']}" if p.get("kind", "line") != "line" else "")
    if p["done_at"] is not None:
        return [head + f": all materials in, ready in {fmt_t(real(st, max(0, p['done_at'] - st['t'])))} ({clock_at(real(st, max(0, p['done_at'] - st['t'])))})"]
    return [head + f": materials {_pct(p):.0%} in. Still needed: {_list(_left(p))}", paint(f"        deliver at {S(p['a'])} or {S(p['b'])} with 'track deliver'", "2")]


def built_line(st):
    b = site(st)["built"]
    return ", ".join(f"{S(x)} - {S(y)} ({dist(st, x, y):.0f} km)" for x, y in b)


def remap(st, idx):
    """The world file gained towns: carry sites and your lines over to the new station numbers."""
    s = site(st)
    s["built"] = [[idx[x], idx[y]] for x, y in s["built"] if x in idx and y in idx]
    s["projects"] = [{**p, "a": idx[p["a"]], "b": idx[p["b"]]} for p in s["projects"] if p["a"] in idx and p["b"] in idx]
    for name in ("lines", "delays", "holds"):
        old = s.get(name, {}); s[name] = {}
        for k, v in old.items():
            x, y = (int(i) for i in k.split("-"))
            if x in idx and y in idx: s[name][key(idx[x], idx[y])] = v


def reapply(st):
    """After the network is redrawn, put your own lines back."""
    for x, y in site(st)["built"]:
        if not _linked(st, x, y): st["links"].append(_pair(x, y))


def electrified_count(st):
    """(lines electrified, lines in all)."""
    return sum(1 for a, b in st["links"] if level(st, a, b, "elec") >= 1), len(st["links"])


def _check_electric(st):
    """When the last line is electrified, fuel is gone for good."""
    s = site(st)
    if s.get("electric_all"): return
    n, m = electrified_count(st)
    if m and n >= m:
        s["electric_all"] = True; news(st, random.choice(FUEL.get("electric_all", ["The whole network is electric."])))


def line_lines(st, a, b):
    """Everything about one direct line, and what the next upgrades would cost."""
    if not _linked(st, a, b): return [f"There's no direct line between {S(a)} and {S(b)}."]
    G, C = GRADES[level(st, a, b, "grade")], CAPS[level(st, a, b, "cap")]; km = dist(st, a, b); t = st["trains"][st["active"]]; ms = MODELS[t["model"]][1]; k = key(a, b); s = site(st)
    out = [paint(f"\n== {S(a)} - {S(b)} ({km:.0f} km) ==", "1;36"),
           f"  Grade: {G['name']}, " + (f"speed limit {G['limit']}" if G["limit"] else "no speed limit") + (f" - your {MODELS[t['model']][0]} ({ms}) is held to {G['limit']} here" if G["limit"] and ms > G["limit"] else ""),
           f"  Capacity: {C['name']} - {C['text']}", f"  Traffic: {traffic_word(weight(st, a, b))}"]
    if s["delays"].get(k): out.append(f"  Held up here so far: {fmt_t(real(st, s['delays'][k]))} in {s['holds'].get(k, 0)} hold-up" + ("s" * (s["holds"].get(k, 0) != 1)))
    for kind, label in (("grade", "grade"), ("cap", "capacity"), ("elec", "step")):
        q, why = quote_upgrade(st, a, b, kind)
        word = {"grade": "grade", "cap": "capacity", "elec": "electric"}[kind]
        out.append(f"  Next {label}: {q['name']}, {q['text']}: land {usd(q['land'])} + materials about {usd(q['value'])}, {fmt_t(real(st, q['build_s']))} to build - 'track upgrade {S(a)} to {S(b)} {word}'" if q else f"  Next {label}: {why}")
    return out


def lines_lines(st):
    """Where you've been held up most, and the lines you have upgraded."""
    s = site(st); out = [paint("\n== Lines ==", "1;36")]
    worst = sorted(((v, k) for k, v in s["delays"].items() if v > 0), reverse=True)[:8]
    row = lambda k: (lambda a, b: f"  {S(a)} - {S(b)}  {dist(st, a, b):.0f} km  {GRADES[level(st, a, b, 'grade')]['name']}, {CAPS[level(st, a, b, 'cap')]['name'].lower()}{', electric' if level(st, a, b, 'elec') else ''}  ({traffic_word(weight(st, a, b))} traffic)")(*(int(i) for i in k.split("-")))
    if worst:
        out.append("  Where you've been held up most:")
        out += [f"{row(k)}  lost {fmt_t(real(st, v))} in {s['holds'].get(k, 0)}" for v, k in worst]
    else: out.append("  Nothing has held you up yet. Slower trains and oncoming trains will, on busy single track, and the faster your locomotive the more it costs.")
    up = [k for k, v in s["lines"].items() if v.get("grade", 0) or v.get("cap", 0) or v.get("elec", 0)]
    if up: out += ["  Upgraded:"] + [row(k) for k in up]
    n, m = electrified_count(st)
    out.append(f"  Electrified: {n} of {m} lines ({n / max(1, m):.1%})" + (" - the whole network is electric, and fuel is a memory." if site(st).get("electric_all") else "; electrify them all and fuel is gone for good (each needs a Main line first)."))
    out.append("  'track line <a> to <b>' shows a line and what upgrading it would cost; 'track upgrade <a> to <b> grade|capacity' starts the work.")
    return out
