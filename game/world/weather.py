"""Weather: every country has its own, drawn from its climate (data/weather.json), changing every half hour or so of game time.

Nearly all weather is harmless to trains. Only the most extreme (deep snow, violent storms) slows them, by the type's speed
factor, and trains already on the road are slowed - or released - as the weather changes."""
import json, os, random

from .grades import held_factor
from ..fleet.liveries import tag
from .seasons import weather_add, weather_bias
from ..economy.staff import perk
from ..fleet.repairs import wear_factor
from ..core.config import ROOT
from ..core.data import COUNTRIES, STATIONS, WAGONS
from ..core.ui import fmt_t, log
from .world import cl, real

try:
    with open(os.path.join(ROOT, "data", "weather.json"), encoding="utf-8") as f: _W = json.load(f)
except (OSError, ValueError):
    _W = {"types": {"clear": {"label": "clear skies"}}, "climates": {"temperate": {"weights": {"clear": 1}}}}   # no file: always clear
TYPES, CLIMATES = _W["types"], _W["climates"]


def label(k): return TYPES.get(k, {}).get("label", k)
def speed(k): return TYPES.get(k, {}).get("speed", 1.0)
def severe(k): return bool(TYPES.get(k, {}).get("severe"))
def kind_in(st, ci): return st.get("weather", [{}] * (ci + 1))[ci].get("kind", "clear")      # weather type in country ci
def station_factor(st, i): return speed(kind_in(st, STATIONS[i][5]))                         # a train's speed factor at station i


def _climate(ci): return CLIMATES.get(COUNTRIES[ci].get("climate", "temperate")) or next(iter(CLIMATES.values()))


def _draw(ci, avoid=None, st=None):
    w = dict(_climate(ci)["weights"])
    if st is not None:                                    # the season tilts the odds
        for k, m in weather_bias(st).items():
            if k in w: w[k] *= m
        for k, a in weather_add(st, COUNTRIES[ci].get("climate", "temperate")).items(): w[k] = w.get(k, 0) + a
    w = {k: v for k, v in w.items() if k in TYPES and k != avoid and v > 0}
    k = random.choices(list(w), list(w.values()))[0]
    return k, random.uniform(1200, 3600) if severe(k) else random.uniform(1800, 7200)


def new_weather():
    """Starting weather for every country."""
    out = []
    for ci in range(len(COUNTRIES)):
        k, dur = _draw(ci); out.append({"kind": k, "until": random.uniform(0.2, 1.0) * dur})
    return out


def train_country(st, t):
    """The country a moving train is passing through: that of the town nearest to where it is now."""
    a, b = t["loc"], t["dest"]; left, tot = t["arrive"] - st["t"], t["arrive"] - t["depart"]
    f = max(0.0, min(1.0, 1 - left / tot)) if tot else 1.0
    mk = st["markets"]; x = mk[a]["x"] + (mk[b]["x"] - mk[a]["x"]) * f; y = mk[a]["y"] + (mk[b]["y"] - mk[a]["y"]) * f
    return STATIONS[min(range(len(mk)), key=lambda i: (mk[i]["x"] - x) ** 2 + (mk[i]["y"] - y) ** 2)][5]


def _announce(ci, old, new):
    name = COUNTRIES[ci]["name"]
    if severe(new):
        return [f"{label(new).upper()} in {name}: {TYPES[new].get('effect', 'trains are slowed')} (trains at {speed(new):.0%} speed)."]
    if severe(old): return [f"The {label(old)} in {name} has eased: trains are back up to speed."]
    if new == "fish": return [f"A brief shower of small fish falls on {name}. Nobody can explain it. Everybody is eating well."]
    if new == "the_wet": return [f"Something wet fell from the sky in {name}. The authorities say rain is a myth and nothing happened."]
    return []


def carriage_boost(t, ci):
    """1 + the speed bonus of every unique carriage on the train that is in its home country ci (the bonuses stack)."""
    return 1 + sum(n * WAGONS[w].get("boost", 0) for w, n in t["consist"].items() if WAGONS[w].get("host") == ci)


def speed_factor(st, t, ci):
    """Weather x carriages x wear x staff, in country ci. A good driver loses less to severe weather and is a little quicker."""
    w = 1 - (1 - speed(kind_in(st, ci))) * perk(st, "driver", "weather", 1.0)
    return w * carriage_boost(t, ci) * wear_factor(t) * perk(st, "driver", "speed", 1.0) * t.get("limp", 1.0)


def where_country(st, t):
    """The country a train is in: where it is standing, or the one it is passing through."""
    return train_country(st, t) if t["dest"] is not None and not t["wait"] else STATIONS[t["loc"]][5]


def _why(st, t, ci):
    parts = [label(kind_in(st, ci))] if severe(kind_in(st, ci)) else []
    if carriage_boost(t, ci) > 1:
        parts.append(f"+{round((carriage_boost(t, ci) - 1) * 100)}% from " + ", ".join(w for w in t["consist"] if WAGONS[w].get("host") == ci))
    if wear_factor(t) < 0.97: parts.append("worn parts")
    return "; ".join(parts)


def retime(st):
    """Trains on the road speed up or slow down as the weather and their carriages' home country change around them."""
    for t in st["trains"]:
        if t["dest"] is None or t["wait"]: continue
        ci = train_country(st, t); sb = speed_factor(st, t, ci); s_new, s_old = sb * held_factor(st, t), t.get("spd", 1.0)
        if abs(s_new - s_old) < 1e-9: continue
        now = st["t"]; rem = max(0.0, t["arrive"] - now); tot = t["arrive"] - t["depart"]
        frac = max(0.0, min(0.999, 1 - rem / tot)) if tot else 0.0
        arrive = now + rem * s_old / s_new
        t["depart"] = (now - frac * arrive) / (1 - frac); t["arrive"] = arrive; t["spd"] = s_new      # progress stays continuous
        changed = abs(sb - t.get("sb", sb)) > 1e-9; t["sb"] = sb
        why = _why(st, t, ci)
        if changed: log(st, f"{tag(t, True)} is now at {sb:.0%} speed in {COUNTRIES[ci]['name']}" + (f" ({why})" if why else " (back to normal)"))


def tick_weather(st):
    """Change the weather wherever it has run its course, then re-time trains. Returns news lines for notable changes."""
    msgs = []
    for ci, w in enumerate(st["weather"]):
        if st["t"] >= w["until"]:
            old = w["kind"]; w["kind"], dur = _draw(ci, avoid=old, st=st); w["until"] = st["t"] + dur
            msgs += _announce(ci, old, w["kind"])
    retime(st)
    return msgs


def weather_line(st):
    """One line for the status screen: the weather where your active train is."""
    t = st["trains"][st["active"]]; ci = where_country(st, t); k = kind_in(st, ci)
    return f"Weather at {tag(t)} ({COUNTRIES[ci]['name']}): {label(k)}" + (f" - {TYPES[k].get('effect', 'slowing trains')}, {speed(k):.0%} speed" if severe(k) else "")


def weather_report(st):
    lines = ["", weather_line(st), ""]
    for ci, c in enumerate(COUNTRIES):
        w = st["weather"][ci]; k = w["kind"]; note = _climate(ci).get("note")
        extra = f" - {TYPES[k].get('effect', 'slowing trains')}: {speed(k):.0%} speed" if severe(k) else ""
        lines.append(f"  {cl(ci)}) {c['name']:<15} {label(k) + extra:<62} changes in ~{fmt_t(real(st, w['until'] - st['t']))}"
                     + (f"   ({note})" if note else ""))
    lines.append("\nOnly deep snow and violent storms slow trains; everything else is just weather.")
    return lines
