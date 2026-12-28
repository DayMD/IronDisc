"""Game content, loaded from a world file (default data/world.json): cargo, trailer types, industries, countries and towns.
The train models are defined here.

Swap worlds by replacing data/world.json, or keep several in data/ and run:  python3 play.py --world classic_world.json
Towns may give "x"/"y" map coordinates (km); towns without them are scattered at random, clustered by country.
Trailers: each cargo travels in one trailer type ("wagons" in the world file). Cargo that no trailer type covers goes
into a catch-all "General Wagon", which is also all a world file without "wagons" gets."""
import json

from .config import WORLD_FILE

DATA_FILE = WORLD_FILE


def _load():
    try:
        with open(WORLD_FILE, encoding="utf-8") as f: w = json.load(f)
    except (OSError, ValueError) as e:
        raise SystemExit(f"Could not read {WORLD_FILE}: {e}")
    prices = dict(w["cargo"]); stations, positions, notes, seen = [], [], {}, set()
    for ci, country in enumerate(w["countries"]):
        for t in country["towns"]:
            ind = w["industries"].get(t["type"])
            if ind is None: raise SystemExit(f"world file: unknown industry '{t['type']}' (town {t['name']})")
            if t["name"] in seen: raise SystemExit(f"world file: duplicate town name '{t['name']}'")
            seen.add(t["name"])
            makes = dict(t.get("makes", ind.get("makes", {})))
            needs = list(t.get("needs", ind.get("needs", [])))
            proc = {k: tuple(v) for k, v in t.get("process", ind.get("process", {})).items()}
            for c in [*makes, *needs, *proc, *(o for o, _ in proc.values())]:
                if c not in prices: raise SystemExit(f"world file: unknown cargo '{c}' at {t['name']}")
            stations.append((t["name"], t["type"], makes, needs, proc, ci))
            positions.append((t["x"], t["y"]) if "x" in t and "y" in t else None)
            if t.get("note"): notes[t["name"]] = t["note"]
    names = [s[0] for s in stations]
    start = w.get("start", {}); start_name = start.get("town", names[0])
    if start_name not in names: raise SystemExit(f"world file: start town '{start_name}' not found")
    pair, quick = None, []
    if start.get("route"):
        c, a, b = start["route"]
        if c not in prices or a not in names or b not in names:
            raise SystemExit("world file: start.route must be [cargo, from town, to town]")
        pair = (names.index(a), names.index(b))
        quick = [(f"buy {c.lower()} max", f"load {c.lower()} here at {a}"),
                 (f"go {b.lower().replace(' ', '_')}", f"drive to {b} (a few minutes)"), ("sell", "sell what the station wants")]
    wagons = {}
    for name, d in w.get("wagons", {}).items():
        if d.get("passengers"):                    # a passenger coach: seats instead of cargo capacity
            wagons[name] = {"carries": ["Passengers"], "price": d.get("price", 450), "capacity": d.get("capacity", 20), "pax": True}
            continue
        bad = [c for c in d["carries"] if c not in prices]
        if bad: raise SystemExit(f"world file: trailer '{name}' carries unknown cargo {bad}")
        wagons[name] = {"carries": list(d["carries"]), "price": d.get("price", 400), "capacity": d.get("capacity", 8)}
    freight = {n: d for n, d in wagons.items() if not d.get("pax")}
    rest = [c for c in prices if not any(c in d["carries"] for d in freight.values())]
    if rest or not freight:                 # cargo that no trailer carries goes into a catch-all type
        wagons.setdefault("General Wagon", {"carries": [], "price": 400, "capacity": 8})["carries"] += rest
    if not any(d.get("pax") for d in wagons.values()):      # every world gets a passenger coach
        wagons["Passenger Coach"] = {"carries": ["Passengers"], "price": 450, "capacity": 20, "pax": True}
    wagon_of = {}
    for name, d in wagons.items():
        if not d.get("pax"):
            for c in d["carries"]: wagon_of.setdefault(c, name)
    start_wagon = start.get("wagon", next(n for n, d in wagons.items() if not d.get("pax")))
    if start_wagon not in wagons: raise SystemExit(f"world file: start wagon '{start_wagon}' is not a trailer type")
    countries = [{"name": c["name"], "wealth": c.get("wealth", 1.0), "climate": c.get("climate", "temperate")} for c in w["countries"]]
    mp = w.get("map", {"width": 1800, "height": 1100})
    return (mp["width"], mp["height"], prices, list(w.get("rivals", ["A rival"])), countries, stations, positions,
            notes, names.index(start_name), pair, quick, w.get("name", ""), wagons, wagon_of, start_wagon,
            start.get("wagons", 5))


(W, H, PRICES, RIVALS, COUNTRIES, STATIONS, POSITIONS, NOTES, START, START_PAIR, QUICK_START, WORLD_NAME,
 WAGONS, WAGON_OF, START_WAGON, START_WAGONS) = _load()
# STATIONS rows: name, industry, produces {cargo: units/min}, demands [cargo], processes {input: (output, ratio)}, country index
# POSITIONS: fixed (x, y) per station from the world file, or None (placed at random)
# WAGONS: trailer type -> {carries: [cargo], price: base price, capacity: units each}; WAGON_OF: cargo -> its trailer type

WAGON_GROWTH = 1.08   # every trailer you own makes the next one 8% dearer (the starting ones count)

# name, speed (km/h), max trailers, price, passenger coaches only - cheapest first. (Saves refer to a model by name, so
# this list can be reordered.)
MODELS = [
    ("Narrow Gauge Pug", 30, 6, 1200, False),
    ("Steam Shunter", 40, 10, 2500, False),
    ("Iron Girder", 60, 12, 6000, False),
    ("Commuter Tank", 80, 10, 8000, True),
    ("Mixed Traffic Loco", 70, 16, 9000, False),
    ("Heavy Haulage Mogul", 35, 30, 22000, False),
    ("Diesel Freighter", 110, 22, 30000, False),
    ("Clacks Express", 180, 8, 60000, False),
    ("Ankh-Morpork Flyer", 150, 14, 65000, True),
    ("Electric Express", 160, 30, 100000, False),
    ("Thaumic Locomotive", 220, 20, 260000, False),
    ("Grand Trunk Express", 210, 20, 300000, True),
    ("Maglev Hauler", 250, 40, 400000, False),
]
START_MODEL = next(i for i, m in enumerate(MODELS) if m[0] == "Steam Shunter")
START_WAGONS = min(START_WAGONS, MODELS[START_MODEL][2])
OLD_MODEL_NAMES = ["Steam Shunter", "Mixed Traffic Loco", "Diesel Freighter", "Electric Express", "Maglev Hauler"]   # saves from before names


def _settings():
    """Optional 'setting' on a town or industry in the world file (urban, industrial, coast, farmland, countryside,
    mining, forest, desert): steers which scenery text a train sees there."""
    with open(WORLD_FILE, encoding="utf-8") as f: w = json.load(f)
    return {t["name"]: t.get("setting") or w["industries"][t["type"]].get("setting")
            for c in w["countries"] for t in c["towns"] if t.get("setting") or w["industries"][t["type"]].get("setting")}


SETTINGS = _settings()


DEFAULT_PEOPLE = {"City": 30, "Town": 14, "Market Town": 12, "Harbour": 10}    # passengers generated per minute; anywhere else 2


def _people():
    """Passengers per minute at each town (a town or industry in the world file may say "people"), in station order."""
    with open(WORLD_FILE, encoding="utf-8") as f: w = json.load(f)
    return [t.get("people", w["industries"][t["type"]].get("people", DEFAULT_PEOPLE.get(t["type"], 2)))
            for c in w["countries"] for t in c["towns"]]


PEOPLE = _people()


def _depot():
    """Where spare trains wait and where you swap trains: start.depot in the world file, else the start town."""
    with open(WORLD_FILE, encoding="utf-8") as f: w = json.load(f)
    names = [t["name"] for c in w["countries"] for t in c["towns"]]
    name = w.get("start", {}).get("depot") or w.get("start", {}).get("town") or names[0]
    if name not in names: raise SystemExit(f"world file: depot town '{name}' not found")
    return names.index(name)


DEPOT = _depot()


def _extras():
    """Each country's carriage works (a town whose industry says works: true) and its unique carriage, from the world file.
    A unique carriage is a bigger version of one regular trailer type: same cargo, more capacity, plus a speed bonus."""
    with open(WORLD_FILE, encoding="utf-8") as f: w = json.load(f)
    works, unique, i = {}, {}, 0
    for ci, c in enumerate(w["countries"]):
        for t in c["towns"]:
            if w["industries"][t["type"]].get("works"): works[i] = ci
            i += 1
    for ci, c in enumerate(w["countries"]):
        d = c.get("carriage")
        if not d: continue
        base = WAGONS.get(d["base"])
        if base is None or base.get("unique"): raise SystemExit(f"world file: carriage '{d['name']}' needs a regular trailer type as its base")
        WAGONS[d["name"]] = {"carries": list(base["carries"]), "price": 0, "capacity": d.get("capacity", base["capacity"] * 2),
                             "pax": base.get("pax", False), "unique": True, "host": ci, "base": d["base"], "boost": d.get("boost", 0.04)}
        unique[ci] = d["name"]
    return works, unique


WORKS, UNIQUE_OF = _extras()                                  # station index -> country; country -> its unique carriage
WORKS_OF = {ci: i for i, ci in WORKS.items()}                 # country -> its works' station index
FAMILY = {w: d.get("base", w) for w, d in WAGONS.items()}      # a unique carriage's family is the regular type it enlarges


def _links():
    """Rail links named in the world file ("links": [["Town A", "Town B"], ...]) and whether to add the automatic ones too."""
    with open(WORLD_FILE, encoding="utf-8") as f: w = json.load(f)
    idx = {t["name"]: i for i, t in enumerate(t for c in w["countries"] for t in c["towns"])}
    out = []
    for a, b in w.get("links", []):
        if a not in idx or b not in idx: raise SystemExit(f"world file: link {a} - {b} names an unknown town")
        out.append((idx[a], idx[b]))
    return out, w.get("auto_links", True)


LINKS, AUTO_LINKS = _links()
