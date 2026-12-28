"""Creating, loading and saving a game."""

import json, os, random, time
from ..economy.clacks import snapshot
from ..economy.staff import labour_tick, migrate as staff_migrate, remap as staff_remap
from ..economy.building import reapply as building_reapply, remap as building_remap
from ..economy.contracts import remap as contracts_remap, seed as seed_contracts
from ..world.seasons import season_index
from ..world.rails import make_links
from ..fleet.repairs import new_wear
from ..world.weather import new_weather
from ..core.config import OPT, SAVE
from ..core.data import (
    COUNTRIES, DEPOT, H, MODELS, OLD_MODEL_NAMES, POSITIONS, PRICES, START, START_MODEL,
    START_WAGON, START_WAGONS, STATIONS, W
)
from ..fleet.trains import add_train
from ..world.world import place_stations


def _new_market(i, x, y):
    """A fresh market for station i at map position (x, y)."""
    _, _, makes, needs, proc, _ = STATIONS[i]
    mult = lambda: round(random.uniform(0.9, 1.1), 3)
    prod, dem = {}, {}
    for c, r in makes.items():
        prod[c] = {"stock": random.randint(60, 160), "rate": r, "cap": 300, "mult": mult()}
    for c, (out, _) in proc.items():
        prod.setdefault(out, {"stock": random.randint(20, 80), "rate": 0, "cap": 300, "mult": mult()})
        dem[c] = {"sat": 0.0, "mult": mult()}
    for c in needs:
        dem[c] = {"sat": 0.0, "mult": mult()}
    return {"x": x, "y": y, "prod": prod, "dem": dem, "pax": {}}


def new_game():
    st = {"money": 3000.0, "t": 0.0, "last": time.time(), "earned": 0.0, "markets": [], "trains": [],
          "scale": 5, "active": 0, "fx": [], "next_ev": random.uniform(240, 480), "wagons": {START_WAGON: START_WAGONS},
          "world": [s[0] for s in STATIONS], "countries": [{"econ": 1.0} for _ in COUNTRIES],
          "weather": new_weather(), "next_wx": 300.0, "next_rt": 30.0, "works": {}, "staff": {}, "ledger": {}, "festival": None, "season_seen": 0}
    st["markets"] = [_new_market(i, x, y) for i, (x, y) in enumerate(place_stations())]
    st["links"] = make_links(st)
    st["known"] = {str(i): snapshot(st, i) for i in range(len(st["markets"]))}       # the start-of-game survey
    st["traffic"] = {"trips": [], "next": 120.0}
    seed_contracts(st); labour_tick(st)                   # the first people on the hiring boards
    add_train(st, START_MODEL, START)
    st["trains"][0]["consist"] = {START_WAGON: START_WAGONS}
    return st


def _remap(st, names):
    """The world file gained towns since this save: carry everything over to the new station numbers."""
    idx = {o: names.index(n) for o, n in enumerate(st["world"])}                    # old station number -> new
    mk = [None] * len(names)
    for o, m in enumerate(st["markets"]):
        m["pax"] = {str(idx[int(k)]): v for k, v in m.get("pax", {}).items() if int(k) in idx}; mk[idx[o]] = m
    for i in range(len(names)):
        if mk[i] is None: mk[i] = _new_market(i, *(POSITIONS[i] or (random.randint(30, W - 30), random.randint(30, H - 30))))
    st["known"] = {str(idx[int(k)]): {**v, "pax": {str(idx[int(d)]): n for d, n in v.get("pax", {}).items() if int(d) in idx}}
                   for k, v in st.get("known", {}).items() if int(k) in idx}
    st["traffic"] = {"trips": [], "next": st["t"] + 120}                    # other trains are remembered by station number: let them go
    contracts_remap(st, idx); building_remap(st, idx); staff_remap(st)
    st["markets"] = mk; st["links"] = make_links(st); building_reapply(st)           # new towns mean new track
    for t in st["trains"]:
        t["loc"] = idx[t["loc"]]; t["dest"] = idx[t["dest"]] if t["dest"] is not None else None
        t["route"] = [idx[r] for r in t.get("route", [])]; t["goal"] = idx[t["goal"]] if t.get("goal") is not None else None
        t["pax"] = {f"{idx[int(a)]}>{idx[int(b)]}": n for k, n in t.get("pax", {}).items() for a, b in [k.split(">")] if int(a) in idx and int(b) in idx}
    for e in st["fx"]:
        if e.get("s") is not None and e["s"] in idx: e["s"] = idx[e["s"]]
    st["world"] = names


def load():
    if os.path.exists(SAVE):
        try:
            with open(SAVE, encoding="utf-8") as f: st = json.load(f)
            names, old = [s[0] for s in STATIONS], st.get("world") or []
            if "x" in st["markets"][0] and old != names and len(set(old)) == len(old) and set(old) <= set(names) and len(st["markets"]) == len(old):
                added = [n for n in names if n not in old]; _remap(st, names)       # towns were added to the world file
                print("New in your world since you last played: " + ", ".join(added) + ".")
            if st.get("world") != names or "x" not in st["markets"][0]:
                print("Your save doesn't match the current world (data/world.json) - starting a new game.")
            else:
                st["last"] = time.time()   # the clock only runs while the game is open
                OPT.update({k: v for k, v in st.get("opts", {}).items() if k in SAVED_OPTS})        # your settings come back
                for k, v in (("scale", 5), ("active", 0), ("fx", []), ("next_ev", st["t"] + 300)): st.setdefault(k, v)
                if len(st.get("weather", [])) != len(COUNTRIES): st["weather"] = new_weather()
                st.setdefault("next_wx", st["t"] + 300); st.setdefault("next_rt", st["t"] + 30); st.setdefault("works", {}); st.setdefault("staff", {}); st.setdefault("ledger", {}); st.setdefault("festival", None); st.setdefault("season_seen", season_index(st))
                if not st.get("links"): st["links"] = make_links(st)
                if len(st.get("countries", [])) != len(COUNTRIES): st["countries"] = [{"econ": 1.0} for _ in COUNTRIES]
                mnames = [m[0] for m in MODELS]
                for t in st["trains"]:            # models are saved by name so the list can grow or be reordered
                    t["model_name"] = t.get("model_name") or OLD_MODEL_NAMES[t["model"]]; t["model"] = mnames.index(t["model_name"])
                if "wagons" not in st:            # saved before trailers existed: refit every train with the starting trailers
                    st["wagons"] = {}
                    for t in st["trains"]:
                        n = min(START_WAGONS, MODELS[t["model"]][2])
                        t["consist"] = {START_WAGON: n}; st["wagons"][START_WAGON] = st["wagons"].get(START_WAGON, 0) + n
                        t["cargo"] = {}; t["cost"] = {}; t.pop("carriages", None)
                    print("Trailers are new: your trains were refitted with " + f"{START_WAGONS} {START_WAGON}s each (cargo aboard was unloaded).")
                for t in st["trains"]:
                    t.setdefault("consist", {}); t.setdefault("pax", {}); t.setdefault("wear", new_wear()); t.setdefault("route", []); t.setdefault("goal", None); t.setdefault("stop_all", False)
                    t.pop("auto", None)                 # no more automation
                    if t.get("wait"): t["wait"] = False; t["dest"] = None
                spare = [t for t in st["trains"] if t["id"] - 1 != st["active"]]
                if any(t["loc"] != DEPOT or t["dest"] is not None or t["cargo"] or t["pax"] for t in spare):
                    for t in spare: t.update(loc=DEPOT, dest=None, wait=False, cargo={}, cost={}, pax={}, consist={})
                    print(f"Only one train runs at a time now: your spare trains were moved to the depot at {STATIONS[DEPOT][0]}.")
                    t.setdefault("cost", {c: PRICES[c] * 0.8 * n for c, n in t["cargo"].items()})
                for i, m in enumerate(st["markets"]):   # pick up edits made to world.json
                    m.setdefault("pax", {})
                    _, _, makes, needs, proc, _ = STATIONS[i]
                    for c, r in makes.items():
                        m["prod"].setdefault(c, {"stock": 0.0, "rate": r, "cap": 300, "mult": 1.0})["rate"] = r
                    for c, (out, _) in proc.items():
                        m["prod"].setdefault(out, {"stock": 0.0, "rate": 0, "cap": 300, "mult": 1.0})
                        m["dem"].setdefault(c, {"sat": 0.0, "mult": 1.0})
                    for c in needs: m["dem"].setdefault(c, {"sat": 0.0, "mult": 1.0})
                st.setdefault("traffic", {"trips": [], "next": st["t"] + 120})
                if "contracts" not in st: seed_contracts(st)
                staff_migrate(st); labour_tick(st)                      # no wages now; boards for the depot and the hubs
                for t in st["trains"]:                                     # names, liveries and distance run (older saves have none)
                    t.setdefault("name", None); t.setdefault("livery", "plain"); t.setdefault("owned", ["plain"]); t.setdefault("km", 0.0)
                known = st.setdefault("known", {})                       # old saves, and towns added since: a first survey report
                for i in range(len(st["markets"])):
                    if str(i) not in known: known[str(i)] = snapshot(st, i)
                return st, True
        except (OSError, ValueError, KeyError, IndexError):
            print("Save file unreadable - starting fresh.")
    return new_game(), False


SAVED_OPTS = ("every", "news", "flavour")      # settings kept in the save: progress-update interval, news pop-ups, flavour text


def save(st):
    st["opts"] = {k: OPT[k] for k in SAVED_OPTS if k in OPT}
    try:
        with open(SAVE + ".tmp", "w", encoding="utf-8") as f: json.dump(st, f)
        os.replace(SAVE + ".tmp", SAVE)
    except OSError:
        print("(warning: could not write save file)")


