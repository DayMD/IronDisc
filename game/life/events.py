"""News and random world events (runs on products, strikes, rival railways, delays)."""

import random
from ..world.grades import leg_left
from ..economy.guess import leg_key, when
from ..fleet.liveries import tag
from .flavour import TEXT
from ..core.config import NEW, NEWS, OPT
from ..core.data import COUNTRIES, PRICES, RIVALS, STATIONS
from ..core.ui import clock_at, fmt_t, paint, stamp
from ..world.world import S, real


EVENT_LENGTH = 3.0   # how much longer price/production events last (1.0 = original length)


RECENT_KEYS = (("paying handsomely", "contract"), ("A new line is open", "newline"), ("lines electrified", "electric"), ("ELECTRIFICATION", "electric_all"), ("Every line is now electric", "electric_all"))
GARNISH_KEYS = (("RUN ON", "run"), ("desperate for", "local"), ("NATIONAL STRIKE", "nstrike"), ("STRIKE", "strike"),
                ("Bumper", "bumper"), ("ECONOMIC BOOM", "nboom"), ("RECESSION", "recession"), ("DROUGHT", "drought"),
                ("Railway hauled", "rival"), ("delayed by", "delay"))


def news(st, msg):
    for key, kind in GARNISH_KEYS + RECENT_KEYS:             # remember what has just happened, for your staff to talk about
        if key in msg: st["recent"] = {"kind": kind, "t": st["t"]}; break
    for key, kind in GARNISH_KEYS:                       # now and then, a rumour about who was involved
        if key in msg:
            lines = TEXT.get("news_garnish", {}).get(kind)
            if lines and OPT.get("flavour", True) and random.random() < 0.6: msg += " " + random.choice(lines)
            break
    line = f"[{stamp()}] NEWS: {msg}"
    NEWS.append(line); del NEWS[:-40]
    if OPT["news"]: NEW.append(paint(line, "35"))


def add_fx(st, k, c, s, m, dur, txt, cn=None):    # cn = country index when the effect covers a whole country
    dur *= EVENT_LENGTH
    st["fx"].append({"k": k, "c": c, "s": s, "cn": cn, "m": m, "until": st["t"] + dur, "txt": txt})
    return f"{fmt_t(real(st, dur))} (until {clock_at(real(st, dur), False)})"


def country_event(st):                                      # something happens to a whole country
    ci = random.randrange(len(COUNTRIES)); name = COUNTRIES[ci]["name"]; r = random.random(); dur = random.uniform(1200, 2400)
    if r < 0.35:
        m = round(random.uniform(1.2, 1.4), 2)
        d = add_fx(st, "demand", None, None, m, dur, f"Boom in {name}: sells for x{m:g} there", ci)
        news(st, f"ECONOMIC BOOM in {name}! Towns there pay {m:g}x for everything for about {d}.")
    elif r < 0.65:
        m = round(random.uniform(0.65, 0.85), 2)
        d = add_fx(st, "demand", None, None, m, dur, f"Recession in {name}: sells for x{m:g} there", ci)
        news(st, f"RECESSION in {name}! Towns there pay only {m:g}x for about {d}.")
    elif r < 0.85:
        for c in ("Grain", "Livestock", "Cotton", "Fish"):
            d = add_fx(st, "prod", c, None, 0.3, dur, f"Drought in {name}: {c} output x0.3", ci)
        news(st, f"DROUGHT in {name}! Farm and fishing output is down to 30% for about {d}.")
    else:
        d = add_fx(st, "prod", None, None, 0.4, dur, f"National strike in {name}: output x0.4", ci)
        news(st, f"NATIONAL STRIKE in {name}! Industry there runs at 40% for about {d}.")


def world_event(st):
    st["fx"] = [e for e in st["fx"] if e["until"] > st["t"]]
    r = random.random(); n = len(STATIONS); mk = st["markets"]
    raw = [i for i in range(n) if any(p["rate"] for p in mk[i]["prod"].values())]
    if random.random() < 0.12: return country_event(st)
    if r < 0.25:                                            # run on a product, everywhere
        c = random.choice(list(PRICES)); m = round(random.uniform(1.4, 1.9), 1)
        d = add_fx(st, "demand", c, None, m, random.uniform(900, 1800), f"Run on {c}: sells for x{m:g} everywhere")
        news(st, f"RUN ON {c.upper()}! Buyers everywhere are paying {m:g}x for {c} for about {d}.")
    elif r < 0.40:                                          # one town suddenly wants something
        s = random.choice([i for i in range(n) if mk[i]["dem"]]); c = random.choice(list(mk[s]["dem"]))
        m = round(random.uniform(1.5, 2.2), 1)
        d = add_fx(st, "demand", c, s, m, random.uniform(600, 1200), f"{S(s)} is desperate for {c}: x{m:g}")
        news(st, f"{S(s)} is desperate for {c} - paying {m:g}x for about {d}.")
    elif r < 0.55:                                          # strike
        s = random.choice(raw)
        d = add_fx(st, "prod", None, s, 0.0, random.uniform(600, 1500), f"Strike at {S(s)}: output halted")
        news(st, f"STRIKE at {S(s)} ({STATIONS[s][1]})! Output halted for about {d}.")
    elif r < 0.65:                                          # bumper output
        s = random.choice(raw); m = round(random.uniform(2.0, 3.0), 1)
        d = add_fx(st, "prod", None, s, m, random.uniform(600, 1500), f"Bumper output at {S(s)}: x{m:g}")
        news(st, f"Bumper output at {S(s)} ({STATIONS[s][1]}): production x{m:g} for about {d}.")
    elif r < 0.85:                                          # a rival company moves a big load: a real train, see traffic.py
        from .traffic import spawn
        spawn(st, big=True)
    else:                                                   # delays
        moving = [t for t in st["trains"] if t["dest"] is not None and not t["wait"]]
        if moving:
            t = random.choice(moving); d = random.uniform(60, 240); t["arrive"] += d
            why = random.choice(["Signal failure", "Landslip", "Snow on the line", "Cattle on the track"])
            news(st, f"{why}! {tag(t, True)} is delayed by {fmt_t(real(st, d))} - ETA now {when(st, leg_left(st, t), leg_key(t))}.")
        else:
            news(st, f"The {random.choice(RIVALS)} Railway announces a new express service. No effect on you - yet.")
