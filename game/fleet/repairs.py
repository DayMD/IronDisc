"""Wear and repairs: trains wear out with distance, load and rough weather, and tell you so by sound.

Four parts wear (engine, wheels, brakes, couplings). Wear is never shown as a number: you hear it ('listen', and now and
then a line while you drive) and a workshop quote puts a price on it. Badly worn parts slow the train - but never below
FLOOR. Trains never break down, repairs are always optional, and the workshop takes at most 80% of your cash, so wear can
never leave you stranded without money."""
import json, math, os, random, time

from .liveries import tag
from ..economy.staff import book, perk
from ..core.config import NEW, ROOT
from ..core.data import MODELS, WAGONS
from ..core.ui import log, paint, stamp, usd

# rate: wear (percent) per km; perf: how much a fully worn part slows the train; cost: its share of an overhaul
PARTS = {"engine": {"rate": 0.015, "perf": 0.20, "cost": 0.40}, "wheels": {"rate": 0.0225, "perf": 0.12, "cost": 0.25},
         "brakes": {"rate": 0.018, "perf": 0.04, "cost": 0.15}, "couplings": {"rate": 0.013, "perf": 0.04, "cost": 0.20}}
BANDS = [(88, "failing"), (70, "tired"), (45, "worn"), (20, "sound"), (0, "fresh")]
FLOOR = 0.65         # a train is never slowed below this fraction of its speed, however worn
PAYS_UP_TO = 0.8     # the workshop never takes more than this share of your cash
OVERHAUL = 0.08      # a full overhaul of a completely worn train costs this share of its price (at least $60)

try:
    with open(os.path.join(ROOT, "data", "repairs.json"), encoding="utf-8") as f: TEXT = json.load(f)
except (OSError, ValueError):
    TEXT = {}
_next = time.time() + random.uniform(240, 600)


def new_wear(): return {p: 0.0 for p in PARTS}

def band(w): return next(n for lo, n in BANDS if w >= lo)

def worst(t): return max((t.get("wear") or {}).values(), default=0.0)


def wear_factor(t):
    """Speed factor from worn parts: nothing until a part is 40% worn, then more and more, never below FLOOR."""
    w = t.get("wear") or {}
    return max(FLOOR, 1 - sum(d["perf"] * max(0.0, (w.get(p, 0.0) - 40) / 60) for p, d in PARTS.items()))


def add_wear(t, km, extra=1.0):
    """A trip of km wears every part - more when heavily loaded (and `extra` for rough weather)."""
    held = sum(t["cargo"].values()) + sum(t["pax"].values()); room = sum(n * WAGONS[w]["capacity"] for w, n in t["consist"].items())
    f = (1 + 0.4 * min(1.0, held / room if room else 0.0)) * extra; w = t.setdefault("wear", new_wear())
    for p, d in PARTS.items(): w[p] = min(100.0, w.get(p, 0.0) + d["rate"] * km * f)


def quote(t, mult=1.0):
    """What the workshop would charge to mend each part completely (a good mechanic brings it down)."""
    base = max(60.0, OVERHAUL * MODELS[t["model"]][3]); w = t.get("wear") or {}
    return {p: base * d["cost"] * w.get(p, 0.0) / 100 * mult for p, d in PARTS.items()}


def repair(st, t, which=None):
    """Mend one part, or everything worst-first, with the money the workshop will take (at most 80% of your cash)."""
    q = quote(t, perk(st, "mechanic", "repair", 1.0)); parts = sorted((p for p in q if (which is None or p == which) and q[p] >= 1), key=lambda p: -q[p])
    if not parts: return ["Nothing there needs the workshop."]
    budget = st["money"] * PAYS_UP_TO; spent = 0.0; done = []; short = False
    for p in parts:
        pay = min(q[p], budget - spent)
        if pay < 1: short = True; break
        t["wear"][p] = 0.0 if pay >= q[p] - 0.01 else t["wear"][p] * (1 - pay / q[p])
        spent += pay; done.append(p if pay >= q[p] - 0.01 else f"{p} (partly)"); short = short or pay < q[p] - 0.01
    st["money"] -= spent; book(st, "repairs", -spent)
    if not done: return ["The workshop won't take your last coins. Earn a little more and come back - the train will keep running meanwhile."]
    out = [_workshop_line(), f"They see to the {', '.join(done)} for {usd(spent)}."]
    if short: out.append("That's all your purse would stretch to (the workshop never takes more than 80% of your cash). The rest will keep.")
    return out


def _workshop_line():
    """What the fitters say and do; very now and then, something about a Gripley."""
    if TEXT.get("workshop_rare") and random.random() < 0.07: return random.choice(TEXT["workshop_rare"])
    return random.choice(TEXT.get("workshop", ["The fitters get to work."]))


GNOME_EVERY = 24 * 3600     # real seconds, on average, between visits from the gnomes


def tick_gnomes(st, dt):
    """Very rarely, small quick gnomes hop aboard your train, mend its most worn part, and are gone again."""
    g = TEXT.get("gnomes")
    if not g or random.random() >= 1 - math.exp(-dt / GNOME_EVERY): return
    t = st["trains"][st["active"]]; wear = t.get("wear") or {}
    if not wear: return
    p = max(wear, key=wear.get); moving = t["dest"] is not None and not t["wait"]
    lines = [random.choice(g["moving" if moving else "parked"])]
    if wear[p] >= 15: wear[p] = 0.0; lines += [random.choice(g["work"]).format(part=p), random.choice(g["leave"]).format(part=p)]
    else: lines.append(random.choice(g["nothing"]))
    for l in lines: NEW.append(paint(f"[{stamp()}] {l}", "0"))


def sound(t, p):
    lines = TEXT.get("sounds", {}).get(p, {}).get(band((t.get("wear") or {}).get(p, 0.0)), [])
    return random.choice(lines) if lines else ""


def listen_lines(t): return [f"{p.capitalize():<10} {sound(t, p)}" for p in PARTS if sound(t, p)]


def arrival_note(st, t):
    """A tired train pulling in says so."""
    b = band(worst(t))
    if b in ("tired", "failing") and t.get("noted") != b:         # once per step down, not on every arrival
        log(st, f"{tag(t, True)} comes in rattling on " + ("tired" if b == "tired" else "failing") + " parts - the workshop here ('repair') could help.")
    t["noted"] = b if b in ("tired", "failing") else None


def tick_condition(st, dt):
    """Now and then, while you're driving, you hear how the train is getting on (worse parts sound worse)."""
    global _next
    if time.time() < _next: return
    _next = time.time() + random.uniform(240, 600)
    t = st["trains"][st["active"]]
    if t["dest"] is None or t["wait"] or not TEXT: return                # you only hear it while it runs
    wear = t.get("wear") or {}
    if worst(t) < 20 and random.random() < 0.6: return                   # a healthy train mostly keeps quiet
    p = random.choices(list(wear), [0.1 + w * w for w in wear.values()])[0]; line = sound(t, p)
    if line: NEW.append(paint(f"[{stamp()}] {line}", "2" if band(wear[p]) in ("fresh", "sound") else "0"))
