"""Your staff talk to each other, rarely, about what is going on.

Every so often (real minutes apart, and only if you've hired at least two people and flavour is on) two of your staff have
a short exchange. What it is about comes from what is really happening: the latest news event (a strike, a drought, a
boom, a rival's big haul, a new line, a line electrified), the weather where your train is, a festival or the season, low
fuel, being held up behind another train, someone new on the team, or just general chatter. Some conversations need two
particular jobs (a mechanic and a driver, say). The scripts are in data/crewtalk.json."""
import json, os, random, time

from ..core.config import NEW, OPT, ROOT
from ..core.ui import paint, stamp
from ..economy.staff import ROLES
from ..fleet import fuel
from ..world.grades import state
from ..world.seasons import active_festival, season_kind
from ..world.weather import kind_in, where_country

try:
    with open(os.path.join(ROOT, "data", "crewtalk.json"), encoding="utf-8") as f: TEXT = json.load(f)
except (OSError, ValueError):
    TEXT = {}
TOPICS = TEXT.get("topics", {})
GAP = TEXT.get("gap_s", [2400, 4800])
WEATHER = {"thunderstorm": "storm", "violent_storm": "storm", "hail": "storm", "light_snow": "snow", "snow": "snow", "deep_snow": "snow", "sleet": "snow",
           "heat": "heat", "fish": "fish", "the_wet": "the_wet", "mist": "mist"}
_next = time.time() + random.uniform(*GAP)


def live(st):
    """{topic: weight} for what is worth talking about right now."""
    w = {"general": 1.0}; now = st["t"]; t = st["trains"][st["active"]]
    r = st.get("recent")
    if r and now - r["t"] <= TEXT.get("recent_s", 2400): w[r["kind"]] = 3.0
    k = WEATHER.get(kind_in(st, where_country(st, t)))
    if k: w[k] = 3.0 if k in ("fish", "the_wet") else 2.0
    f = active_festival()
    if f: w["festival:" + f["name"]] = 2.5; w["festival"] = 1.0
    w["season:" + season_kind()] = 0.7
    if fuel.active(st) and fuel.ensure(t) < 0.3 * fuel.tank(t): w["fuel_low"] = 2.0
    h = t.get("held")
    if h and now < h["until"]: w["held"] = 2.5
    rh = st.get("recent_hire")
    if rh and now - rh["t"] <= 3600: w["newhire"] = 3.0
    if state(st).get("electric_all"): w["electric_all"] = max(w.get("electric_all", 0), 0.6)
    return w


def _who(conv, crew):
    """(A, B) as (role, member) pairs for a conversation the current crew can have, else None."""
    pair = conv.get("who")
    if pair: return ((pair[0], crew[pair[0]]), (pair[1], crew[pair[1]])) if pair[0] in crew and pair[1] in crew else None
    a, b = random.sample(list(crew.items()), 2); return a, b


def _label(role, m):
    first = m["name"] if m["species"] == "Igor" else m["name"].split()[0]
    return f"{first} ({role})"


def talk(st):
    """Play one conversation if there is one to have. Returns True if it did."""
    crew = st.get("staff", {})
    if len(crew) < 2: return False
    weights = {k: v for k, v in live(st).items() if any(_who(c, crew) for c in TOPICS.get(k, []))}
    if not weights: return False
    topic = random.choices(list(weights), list(weights.values()))[0]
    options = [c for c in TOPICS[topic] if (not c.get("who")) or all(r in crew for r in c["who"])]
    conv = random.choice(options); (ra, ma), (rb, mb) = _who(conv, crew)
    for line in conv["lines"]:
        who, text = (_label(ra, ma), line[3:]) if line.startswith("A: ") else (_label(rb, mb), line[3:])
        NEW.append(paint(f"[{stamp()}] {who}: {text}", "2"))
    return True


def tick(st):
    """Called as the game runs: now and then, two of your staff have a word."""
    global _next
    if time.time() < _next: return
    _next = time.time() + random.uniform(*GAP)
    if OPT.get("flavour", True): talk(st)
