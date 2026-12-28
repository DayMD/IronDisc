"""Staff: a mechanic, a driver, an engineer, an accountant and a clacks operator, found on the hiring boards (data/staff.json).

Each does one job well - less wear, a faster train, more trailers, cheaper cargo and better fares, fresher reports - and
the driver and engineer also decide how exactly you're told journey times and the fuel level (economy/guess.py). There
are no wages: you pay a one-off fee, bigger for a more experienced person, and they stay until you let them go or
replace them. They get better with the kilometres you run together (five levels, and each takes far longer than the
last), so a seasoned candidate on a board is the quick way to a high level, at a price. The accountant also keeps the
ledger (what you earn and spend, and which cargo pays best).

Hiring boards are at the depot and at every hub (a station with at least board.hub_links lines). Each board shows a few
candidates of random role, species and level, who stay for some hours and are replaced as they go. Every name is used
once in a game and never again."""
import json, os, random, time

from ..core.config import NEW, OPT, ROOT
from ..core.data import DEPOT
from ..core.ui import fmt_t, log, paint, stamp, usd
from ..world.world import S, real

try:
    with open(os.path.join(ROOT, "data", "staff.json"), encoding="utf-8") as f: TEXT = json.load(f)
except (OSError, ValueError):
    TEXT = {}
ROLES = TEXT.get("roles", {})
BOARD = TEXT.get("board", {"size": 4, "hub_links": 4, "stay_h": [6, 18], "arrive_s": [900, 3600]})
RESERVE = 500                    # cash you must keep after paying a fee: staff are an investment, never a way to be stranded
_next = time.time() + random.uniform(900, 1800)


def level(st, role):
    """A hired member's level, or 0 if you haven't hired one."""
    m = st.get("staff", {}).get(role)
    return m["level"] if m else 0


def perk(st, role, key, default=1.0):
    """The value of a perk at the member's current level (the default if you haven't hired one)."""
    lv = level(st, role)
    return ROLES[role]["perks"][key][lv - 1] if lv and role in ROLES else default


def book(st, category, amount):
    """Record money in (positive) or out (negative) for the ledger."""
    led = st.setdefault("ledger", {}); led[category] = led.get(category, 0.0) + amount


def who(m):
    """'Ada Cobbleton the human'; an Igor's name already says what he is."""
    return m["name"] if m["name"].startswith(m["species"]) else f"{m['name']} the {m['species']}"


def _art(species): return "an" if species[0] in "AEIOUaeiou" else "a"


def fee(role, lv):
    """What a person of that level costs to take on: the role's price at level 1 times the level's multiplier."""
    return round(ROLES[role]["hire"] * TEXT.get("fee_mult", [1, 2.5, 5.5, 11, 22])[lv - 1] / 50) * 50


def describe(st, role):
    d = ROLES[role]; m = st.get("staff", {}).get(role)
    if not m: return f"  {d['title']:<16} nobody hired  - candidates from {usd(fee(role, 1))} on the hiring boards.  {d['text'][0]}"
    need = d["xp"]; prog = f"{m['xp']:,.0f} of {need[m['level'] - 1]:,} km to level {m['level'] + 1}" if m["level"] <= len(need) else "top level"
    return f"  {d['title']:<16} {who(m)}, level {m['level']} ({prog})\n{' ' * 19}{d['text'][m['level'] - 1]}"


# ---------------------------------------------------------------- names
def _roman(k): return ["", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"][k - 1] if k <= 10 else str(k)


def fresh_name(st, species):
    """A name nobody in this game has had: first + last (some species go by a single name, now and then), or with a numeral if they run out."""
    used = st.setdefault("staff_names", []); seen = set(used); n = TEXT["names"][species]

    def make():
        last = random.choice(n["last"]) if n.get("last") and random.random() < n.get("last_chance", 1.0) else ""
        if last and random.random() < n.get("double_last", 0.0): last = "-".join([last, random.choice([x for x in n["last"] if x != last])])
        return f"{random.choice(n['first'])} {last}".strip()
    for _ in range(400):
        name = make()
        if name not in seen: used.append(name); return name
    k = 2
    while True:                                          # every combination is taken (a very long game): add a numeral
        name = f"{make()} {_roman(k)}"
        if name not in seen: used.append(name); return name
        k += 1


# ---------------------------------------------------------------- the hiring boards
def labour(st): return st.setdefault("labour", {"seq": 0, "boards": {}})


def hubs(st):
    """Stations with a hiring board: the depot, and every station with enough lines to be a hub."""
    deg = {}
    for a, b in st["links"]: deg[a] = deg.get(a, 0) + 1; deg[b] = deg.get(b, 0) + 1
    return sorted({DEPOT} | {s for s, k in deg.items() if k >= BOARD.get("hub_links", 4)})


def _candidate(st):
    lab = labour(st); lab["seq"] += 1
    role = random.choice(list(ROLES)); lv = random.choices(range(1, 6), TEXT.get("level_odds", [0.45, 0.28, 0.17, 0.08, 0.02]))[0]; sp = random.choice(TEXT["species"])
    return {"id": lab["seq"], "role": role, "name": fresh_name(st, sp), "species": sp, "level": lv, "xp": 0.0 if lv == 1 else float(ROLES[role]["xp"][lv - 2]),
            "fee": fee(role, lv), "until": st["t"] + random.uniform(*BOARD["stay_h"]) * 3600}


def labour_tick(st):
    """Every half-minute: candidates who've waited long enough move on, and new ones turn up; a station that has just become a hub gets a full board."""
    lab = labour(st)
    for s in hubs(st):
        b = lab["boards"].get(str(s))
        if b is None:
            b = lab["boards"][str(s)] = {"cands": [], "next": 0.0}
            while len(b["cands"]) < BOARD["size"]:
                c = _candidate(st); c["until"] = st["t"] + random.uniform(0.2, 1.0) * (c["until"] - st["t"]); b["cands"].append(c)    # they've been waiting a while already
            b["next"] = st["t"] + random.uniform(*BOARD["arrive_s"])
        b["cands"] = [c for c in b["cands"] if c["until"] > st["t"]]
        if len(b["cands"]) < BOARD["size"] and st["t"] >= b["next"]:
            b["cands"].append(_candidate(st)); b["next"] = st["t"] + random.uniform(*BOARD["arrive_s"])


def board_here(st, s):
    """The hiring board at station s, or None."""
    return labour(st)["boards"].get(str(s)) if s in hubs(st) else None


def board_lines(st, s):
    b = board_here(st, s)
    if b is None: return []
    out = [paint(f"\n== Hiring board: {S(s)}" + (" (the depot)" if s == DEPOT else " (a hub)") + " ==", "1;36")]
    if not b["cands"]: out.append("  Nobody is looking for work here just now.")
    for i, c in enumerate(b["cands"], 1):
        d = ROLES[c["role"]]; cur = st.get("staff", {}).get(c["role"])
        out.append(f"  {i}. {who(c)}: {d['title'].lower()}, level {c['level']} - {usd(c['fee'])}   (stays about {fmt_t(real(st, c['until'] - st['t']))})")
        out.append(paint(f"       {d['text'][c['level'] - 1]}" + (f"  [you have {cur['name']}, level {cur['level']}]" if cur else ""), "2"))
    out.append("  'hire <n>' takes one on for a vacant post, 'replace <n>' swaps them for whoever you have in that job. No wages: the fee is all there is.")
    return out


def hire(st, n, s, replace=False):
    """Take on candidate n from the board at station s; with replace=True, in place of the current holder of that job. Returns lines."""
    b = board_here(st, s)
    if b is None: return [f"There's no hiring board at {S(s)}: they're at the depot ({S(DEPOT)}) and at hubs ('staff' lists them)."]
    if not 1 <= n <= len(b["cands"]): return ["No such candidate ('staff' shows the board)."]
    c = b["cands"][n - 1]; d = ROLES[c["role"]]; cur = st["staff"].get(c["role"])
    if cur and not replace: return [f"You already have {_art(d['title'])} {d['title'].lower()}: {who(cur)}, level {cur['level']}. 'replace {n}' swaps them for {c['name']}."]
    if st["money"] - c["fee"] < RESERVE: return [f"{c['name']} wants {usd(c['fee'])}, and you must keep at least {usd(RESERVE)} in hand (you have {usd(st['money'])})."]
    st["money"] -= c["fee"]; book(st, "hiring", -c["fee"]); out = []
    if cur: out.append(random.choice(TEXT["left"]).format(name=cur["name"]) + " (Replaced; no refund on what you paid for them.)")
    st["staff"][c["role"]] = {"name": c["name"], "species": c["species"], "level": c["level"], "xp": c["xp"]}; b["cands"].remove(c)
    st["recent_hire"] = {"t": st["t"], "role": c["role"]}
    return out + [random.choice(TEXT["signed"]).format(name=c["name"], art=_art(c["species"]), species=c["species"], title=d["title"].lower(), fee=usd(c["fee"])) + f" (Level {c['level']}.)"]


def dismiss(st, role):
    m = st["staff"].pop(role)
    return random.choice(TEXT["left"]).format(name=m["name"]) + " (No refund on what you paid for them.)"


# ---------------------------------------------------------------- saves
def migrate(st):
    """Older saves: no wages and no duty any more; remember every name already in use."""
    st.pop("next_wage", None); used = st.setdefault("staff_names", [])
    for m in st.get("staff", {}).values():
        m.pop("duty", None)
        if m["name"] not in used: used.append(m["name"])


def remap(st):
    """The world file gained towns: boards are by station number, so let them be rebuilt (the names already used stay used)."""
    labour(st)["boards"] = {}


# ---------------------------------------------------------------- working life
def train_work(st, km):
    """Staff learn from every kilometre the train runs; enough of them earns a promotion."""
    for role, m in st.get("staff", {}).items():
        m["xp"] += km; need = ROLES[role]["xp"]
        if m["level"] <= len(need) and m["xp"] >= need[m["level"] - 1]:
            m["level"] += 1
            log(st, TEXT["levelup"].format(name=m["name"], title=ROLES[role]["title"].lower(), level=m["level"]))


def tick_staff(st, dt):
    """Now and then your staff do something characteristic."""
    global _next
    if time.time() < _next: return
    _next = time.time() + random.uniform(900, 1800)
    crew = list(st.get("staff", {}).items())
    if not crew or not OPT.get("flavour", True) or not TEXT.get("quirks"): return
    r, m = random.choice(crew); roll = random.random(); pool = None
    if m["level"] == 1 and roll < 0.3: pool = TEXT.get("quirks_rookie", {}).get(r)                  # new at the job
    elif m["level"] >= 4 and roll < 0.3: pool = TEXT.get("quirks_veteran", {}).get(r)               # long at the job
    elif 0.3 <= roll < 0.5: pool = TEXT.get("quirks_species", {}).get(m["species"])                 # being a troll, or a gnome
    NEW.append(paint(f"[{stamp()}] " + random.choice(pool or TEXT["quirks"][r]).format(name=m["name"]), "2"))
