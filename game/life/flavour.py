"""Flavour text: harmless random happenings, now and then. Never affects the game.

One message turns up every 10-20 minutes (a random gap): usually something ordinary, sometimes a cameo by a named
character, very rarely something strange. Only your active train (see 'train') gets any. What you get depends on where you are: a parked train sees its station's
world (by industry and country); a train you're driving sees the scenery around the nearest town (city streets,
farmland, desert, mine spoil heaps...). The wording lives in data/flavour.json - add lines there. The news also gets
the occasional rumour about who was behind it ('news_garnish')."""
import json, math, os, random, time

from ..fleet.fuel import FUEL, active as fuel_active, electrified
from ..world.seasons import active_festival, season_kind
from ..fleet.liveries import livery_lines, tag
from ..economy.passengers import pax_aboard, period, waiting
from ..world.weather import kind_in
from ..core.config import NEW, OPT, ROOT
from ..core.data import COUNTRIES, MODELS, SETTINGS, STATIONS
from ..core.ui import paint, stamp
from ..world.world import S

FLAVOUR_FILE = os.path.join(ROOT, "data", "flavour.json")
GAP = (600, 1200)       # real seconds between flavour messages: a random time in this range (10 to 20 minutes)
FIRST_GAP = (300, 600)  # the first one after you start the game
KINDS = (("common", 0.75), ("cameo", 0.20), ("strange", 0.05))   # how often each kind turns up
FAR_KM = 140            # further than this from any town, a moving train is in open country
LOCAL_KM = 220          # ... and further than this, it no longer sees any one country's scenery
# what the land around a town looks like, by industry (a world file can say "setting" on a town or industry instead)
DEFAULT_SETTING = {"City": "urban", "Town": "urban", "Market Town": "urban", "Harbour": "coast", "Fishery": "coast",
                   "Farm": "farmland", "Pig Farm": "farmland", "Cotton Farm": "farmland", "Spice Plantation": "farmland",
                   "Coal Mine": "mining", "Iron Mine": "mining", "Copper Mine": "mining", "Quarry": "mining",
                   "Treacle Mine": "mining", "Logging Camp": "forest", "Sand Pit": "desert", "Oil Wells": "desert"}
RURAL = {"countryside", "farmland", "forest", "mining", "desert"}   # anything else (urban, industrial, coast) counts as built-up

try:
    with open(FLAVOUR_FILE, encoding="utf-8") as f: TEXT = json.load(f)
except (OSError, ValueError):
    TEXT = {}           # no file (or a broken one): the game simply runs without flavour text
RUSH = ("morning rush hour", "evening rush hour")
_next = time.time() + random.uniform(*FIRST_GAP)
_period = None


class _Safe(dict):
    def __missing__(self, key): return "{" + key + "}"


def _setting(i): return SETTINGS.get(STATIONS[i][0]) or DEFAULT_SETTING.get(STATIONS[i][1], "industrial")


def _flat(v, zone):
    """Lists that come as {'any': [...], 'rural': [...]}: 'rural' lines only out in the country."""
    return v if isinstance(v, list) else v.get("any", []) + (v.get("rural", []) if zone == "rural" else [])


def _pool(kind, travelling, country, industry, setting, wx=None):
    """The lines to draw from for this kind of happening in this place."""
    zone = "rural" if setting in RURAL else "urban"
    if kind == "common" and wx:                                  # the weather where you are gets a look in
        lines = TEXT.get("weather", {}).get(wx)
        if lines and random.random() < (0.8 if wx in ("fish", "the_wet") else 0.4): return lines
    if kind == "strange":
        return _flat(TEXT.get("travelling_strange", []), zone) if travelling else TEXT.get("strange", [])
    if kind == "cameo":
        local = TEXT.get("travelling_cameos_by_country" if travelling else "cameos_by_country", {}).get(country, [])
        if local and random.random() < 0.9: return local        # named characters mostly turn up on their own patch
        return _flat(TEXT.get("travelling_cameos", []), zone) if travelling else TEXT.get("cameos", [])
    if not travelling:
        special = TEXT.get("by_industry", {}).get(industry, [])
        return special if special and random.random() < 0.5 else TEXT.get("common", [])
    local = TEXT.get("by_country" if zone == "rural" else "by_country_urban", {}).get(country, [])
    if local and random.random() < 0.4: return local
    scen = TEXT.get("scenery", {})
    return (scen.get(setting) or scen.get("countryside", [])) + scen.get("any", [])


def _special_lines(st):
    """The festival that's on (by today's date), or failing that the season, gets a look in."""
    fest = active_festival(); lines = TEXT.get("festivals", {}).get(fest["name"]) if fest else None
    if lines and random.random() < 0.5: return lines
    lines = TEXT.get("seasons", {}).get(season_kind())
    return lines if lines and random.random() < 0.25 else []


def _commuter_lines(st, t, travelling):
    """Commuter scenes for the time of day: the platform when people are waiting, the coach when passengers are aboard."""
    cm = TEXT.get("commuters", {})
    name, weekend = period(); here = (not travelling) and sum(waiting(st, t["loc"]).values()) >= 5; aboard = pax_aboard(t) > 0
    out = []
    for where, on in (("platform", here), ("aboard", aboard)):
        if on: out += cm.get(where, {}).get(name, []) + (cm.get(where, {}).get("weekend", []) if weekend else [])
    return out


def _emit(st, t, kind="common", travelling=False):
    """Show one happening for train t: at its station, or out of the window of a moving train."""
    a = t["loc"]; b = t["dest"] if travelling else a; near = a
    if travelling:                                   # where is the train, and what is it passing?
        left, tot = t["arrive"] - st["t"], t["arrive"] - t["depart"]
        f = max(0.0, min(1.0, 1 - left / tot)) if tot else 1.0
        ma, mb = st["markets"][a], st["markets"][b]
        x, y = ma["x"] + (mb["x"] - ma["x"]) * f, ma["y"] + (mb["y"] - ma["y"]) * f
        d, near = min((math.hypot(st["markets"][i]["x"] - x, st["markets"][i]["y"] - y), i) for i in range(len(STATIONS)))
        setting = "countryside" if d > FAR_KM else _setting(near)
        country = COUNTRIES[STATIONS[near][5]]["name"] if d <= LOCAL_KM else None
    else:
        setting, country = _setting(a), COUNTRIES[STATIONS[a][5]]["name"]
    com = _commuter_lines(st, t, travelling) if kind == "common" else []
    special = _special_lines(st) if kind == "common" else []
    extra = (livery_lines(t) + (FUEL.get("gauge_flavour", []) if fuel_active(st) else FUEL.get("electric_rail", []))) if kind == "common" else []
    wires = FUEL.get("wires", []) if travelling and electrified(st, a, b) else []
    if com and random.random() < (0.6 if period()[0] in RUSH else 0.35): pool = com        # commuters, in season
    elif special: pool = special
    elif extra and random.random() < 0.15: pool = extra                                       # the crowd notices the name or the paint, the gauge, the wires
    elif wires and random.random() < 0.25: pool = wires                                       # running under the wire
    else: pool = _pool(kind, travelling, country, STATIONS[a][1], setting, kind_in(st, STATIONS[near][5]))
    if not pool: return
    others = [i for i in range(len(STATIONS)) if i != a]
    text = random.choice(pool).format_map(_Safe({
        "train": tag(t), "model": MODELS[t["model"]][0], "from": S(a), "to": S(t.get("goal") or b), "near": S(near),
        "station": S(near), "other": S(random.choice(others)), "country": COUNTRIES[STATIONS[near][5]]["name"],
        "cargo": next(iter(t["cargo"]), "cargo").lower()}))
    NEW.append(paint(f"[{stamp()}] {text}", "2"))


def tick_flavour(st, dt):
    """Called every clock tick: a line when the time of day turns over (rush hour begins...), and when the random
    timer runs out, one happening for the active train."""
    global _next, _period
    if not TEXT or not OPT.get("flavour", True): return
    name = period()[0]
    if _period is not None and name != _period:
        line = TEXT.get("commuters", {}).get("change", {}).get(name)
        if line: NEW.append(paint(f"[{stamp()}] {line}", "2"))
    _period = name
    if time.time() < _next: return
    t = st["trains"][st["active"]]
    _emit(st, t, random.choices([k for k, _ in KINDS], [w for _, w in KINDS])[0], t["dest"] is not None and not t["wait"])
    _next = time.time() + random.uniform(*GAP)


