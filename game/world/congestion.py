"""Getting held up: slower trains ahead of you, and trains coming the other way on single track.

Every half-minute your moving train may meet or catch another train on the line it is running. A real company train
that is on the same stretch (see life/traffic.py) is used if there is one; otherwise it is one of the ordinary goods
and parcels trains that run on any busy line. How often depends on the line (hubs are busier), the time of day, how far
you travel (a fast train catches more), and the line's capacity:
  - meeting a train coming the other way: you wait in a loop, nearly stopped, for a while;
  - catching a slower train going your way: you are held to its speed until a loop or the next station, and only if you
    are the faster of the two (so a slow locomotive is never held up by a slow train).
Passing loops, signals and double track (economy/building.py) make the holds shorter, rarer, and with a second track
disappear altogether. Delays are kept per line, so 'track lines' can show where upgrades would pay. Numbers: data/lines.json."""
import math, random

from ..core.data import MODELS, RIVALS
from ..core.ui import fmt_t, log, paint
from ..economy.guess import leg_key, when
from ..economy.passengers import rush
from ..fleet.liveries import tag
from .grades import CAPS, DATA, TRAFFIC, key, leg_speed, level, state
from .world import S, dist, real


def weight(st, a, b):
    """How busy a line is: more at hubs, less in the quiet corners (1 is ordinary)."""
    deg = lambda i: sum(1 for x, y in st["links"] if i in (x, y))
    return max(TRAFFIC.get("weight_min", 0.6), min(TRAFFIC.get("weight_max", 2.2), (deg(a) + deg(b)) / 5))


def traffic_word(w): return "light" if w < 0.9 else "moderate" if w < 1.4 else "busy" if w < 1.9 else "very busy"


def _own(st, t, a, b): return leg_speed(st, MODELS[t["model"]][1], a, b) * t.get("sb", 1.0)


def _who():
    from ..life.traffic import TEXT as names
    if random.random() < 0.4 and names.get("names"): return f"{random.choice(names['names'])} ({random.choice(RIVALS)})"
    return f"{random.choice(DATA.get('ambient', ['a slow goods train']))} of the {random.choice(RIVALS)}"


def _hold(st, t, a, b, kind, who, blocker_speed=None):
    """Start a hold-up of the given kind ('meet' or 'follow') on the leg a-b, if it would cost enough to notice."""
    s = state(st); cap = level(st, a, b, "cap"); C = CAPS[cap]; km = dist(st, a, b); own = _own(st, t, a, b)
    if kind == "meet":
        lo, hi = TRAFFIC.get("meet_wait_s", [120, 300]); dur = random.uniform(lo, hi) * (1 - C["relief"]); factor = TRAFFIC.get("meet_factor", 0.1)
    else:
        factor = blocker_speed / own; tot = t["arrive"] - t["depart"]
        left = km * (1 - max(0.0, min(1.0, (st["t"] - t["depart"]) / tot))) if tot > 0 else km
        spacing = C.get("spacing", 0)
        stuck = min(left, spacing * random.uniform(0.4, 1.0)) if spacing else left * random.uniform(0.4, 1.0)
        dur = stuck * 180 / blocker_speed                                                # at the other train's speed, until you can pass
    dur = min(dur, max(0.0, t["arrive"] - st["t"]) / factor)                          # a hold can't outlast the leg
    lost = dur * (1 - factor)
    if lost < TRAFFIC.get("min_loss_s", 45): return False
    t["held"] = {"until": st["t"] + dur, "factor": factor, "kind": kind, "who": who}
    k = key(a, b); s["delays"][k] = s["delays"].get(k, 0.0) + lost; s["holds"][k] = s["holds"].get(k, 0) + 1
    msg = random.choice(DATA.get(kind, ["{you} is held up."])).format(you=tag(t, True), who=who, mins=fmt_t(real(st, lost)), pct=f"{factor:.0%}", where=f"on the way to {S(b)}")
    from ..fleet.trains import eta_left
    msg = msg[0].upper() + msg[1:] + f" ETA now {when(st, eta_left(st, t) + lost, leg_key(t))}."          # the ETA first, then the hint
    if s["hints"] < TRAFFIC.get("hints", 2) and cap < len(CAPS) - 1:
        s["hints"] += 1; msg += " " + DATA.get("hint", "").format(a=S(a), b=S(b))
    log(st, paint(msg, "33")); return True


def tick(st):
    """Every half-minute: end a hold-up that has run its course, or roll for a new one."""
    t = st["trains"][st["active"]]
    if t["dest"] is None or t["wait"]: t["held"] = None; t.pop("enc", None); return
    now = st["t"]; h = t.get("held"); last = t.get("enc", now); t["enc"] = now
    if h and now >= h["until"]:
        t["held"] = None; t["calm"] = now + TRAFFIC.get("calm_s", 120)
        from ..fleet.trains import eta_left
        msg = random.choice(DATA.get("clear_" + h["kind"], ["Moving again."])).format(you=tag(t, True), who=h["who"])
        return log(st, paint(msg[0].upper() + msg[1:] + f" ETA {when(st, eta_left(st, t), leg_key(t))}.", "1;32"))
    if h or now < t.get("calm", 0): return
    a, b = t["loc"], t["dest"]; cap = level(st, a, b, "cap"); C = CAPS[cap]; tk = f"{t['id']}:{int(t['depart'])}"
    own = _own(st, t, a, b)
    for r in st.get("traffic", {}).get("trips", []):                       # a real company train on this stretch, if there is one
        p = r["path"]
        if tk in r["seen"] or not r["t0"] <= now < r["t1"]: continue
        fwd = any(p[i] == a and p[i + 1] == b for i in range(len(p) - 1)); back = any(p[i] == b and p[i + 1] == a for i in range(len(p) - 1))
        if not (fwd or back) or random.random() > 0.3: continue
        r["seen"].append(tk)
        if C["rate"] <= 0:                                                  # double track: you just pass, and may notice
            from ..life.traffic import _say
            _say(st, "pass_same" if fwd else "pass_opposite", r, t)
        else:
            from ..life.traffic import SPEED
            if back: _hold(st, t, a, b, "meet", f"{r['name']} ({r['co']})")
            elif own > SPEED + 4: _hold(st, t, a, b, "follow", f"{r['name']} ({r['co']})", SPEED)
        return
    if C["rate"] <= 0: return
    km = own * min(90.0, max(0.0, now - last)) / 180                        # how far you've come since the last roll
    base = weight(st, a, b) * (0.6 + 0.4 * min(2.0, rush()[0])) * C["rate"]
    if random.random() < 1 - math.exp(-TRAFFIC.get("meet_per_km", 0.004) * base * km): _hold(st, t, a, b, "meet", _who())
    elif random.random() < 1 - math.exp(-TRAFFIC.get("follow_per_km", 0.005) * base * km):
        lo, hi = TRAFFIC.get("blocker_speed", [35, 70]); bs = random.uniform(lo, hi)
        if own > bs + 4: _hold(st, t, a, b, "follow", _who(), bs)
