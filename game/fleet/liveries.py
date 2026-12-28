"""Names and liveries for your locomotives: cosmetic, but they follow the train everywhere.

A train can carry a name plate ('name <text>', anywhere you're standing in a station) and a livery ('livery', at the paint
shed in the depot). A livery colours the train's name wherever it appears, and now and then the crowd notices it. Some
liveries need a train that has earned them (kilometres run, or your total takings); the festival ones are sold only while
the festival is on, and are yours to keep. The list and the crowd's remarks live in data/liveries.json."""
import json, os, re

from ..world.grades import state
from ..core.config import OPT, ROOT
from ..world.seasons import active_festival
from ..economy.staff import book
from ..core.ui import paint, usd

try:
    with open(os.path.join(ROOT, "data", "liveries.json"), encoding="utf-8") as f: TEXT = json.load(f)
except (OSError, ValueError):
    TEXT = {}
LIVERIES = {x["id"]: x for x in TEXT.get("liveries", [])}
PLAIN = "plain"
MAXLEN = 24
NAME_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 '&.-]*$")


def livery_of(t): return LIVERIES.get(t.get("livery") or PLAIN) or {"id": PLAIN, "name": "Works Black", "code": "", "lines": []}


def colour(t, text):
    """The text in the train's livery colour. Only the foreground is reset afterwards, so dim or bold lines stay dim or bold."""
    code = livery_of(t).get("code")
    return f"\033[{code}m{text}\033[39m" if code and OPT["color"] else text


def tag(t, cap=False):
    """How a message names a train: its own name in its livery colour, or 'train #3'."""
    if t.get("name"): return colour(t, t["name"])
    return ("Train" if cap else "train") + f" #{t['id']}"


def label(t, model):
    """The train's name for lists: 'Iron Whisker (Steam Shunter)', or just the model if it has no name."""
    return colour(t, t["name"]) + f" ({model})" if t.get("name") else model


def livery_lines(t):
    """What the crowd might say about this train's name plate and paint."""
    out = list(TEXT.get("named", [])) if t.get("name") else []
    return out + (livery_of(t).get("lines", []) if t.get("livery", PLAIN) != PLAIN else [])


def set_name(st, t, text):
    """Give train t a name (or clear it). Returns a message."""
    text = " ".join(text.replace('"', "").split())
    if text.lower() in ("clear", "none", "-", "remove"):
        t["name"] = None; return f"The name plate comes off train #{t['id']}."
    if len(text) > MAXLEN: return f"A name plate only has room for {MAXLEN} letters."
    if not NAME_OK.match(text) or text.isdigit(): return "Names use letters, numbers, spaces and ' & . - (and can't be only a number)."
    if any(o is not t and (o.get("name") or "").lower() == text.lower() for o in st["trains"]): return "Another of your trains already has that name."
    t["name"] = text
    return f"The name plate is fitted: {colour(t, text)}."


def find_livery(word):
    """A livery by id or by (the start of) its name, ignoring case and punctuation."""
    q = re.sub(r"[^a-z0-9]", "", word.lower())
    if not q: return None
    flat = lambda x: re.sub(r"[^a-z0-9]", "", x["name"].lower())
    exact = [x for x in LIVERIES.values() if q in (flat(x), x["id"].replace("_", ""))]
    return (exact or [x for x in LIVERIES.values() if flat(x).startswith(q)] or [None])[0]


def available(st, t, L):
    """(True, '') if train t may wear livery L now, else (False, why not)."""
    if L["id"] in t.get("owned", [PLAIN]) or not L.get("unlock"): return True, ""
    u = L["unlock"]
    if t.get("km", 0.0) < u.get("km", 0): return False, f"{t.get('km', 0.0):,.0f} of {u['km']:,} km run with this train"
    if st["earned"] < u.get("earned", 0): return False, f"{usd(st['earned'])} of {usd(u['earned'])} earned in total"
    if u.get("electrified") and not state(st).get("electric_all"): return False, "electrify every line on the network"
    fest = active_festival()
    if "festival" in u and (fest or {}).get("name") != u["festival"]: return False, f"sold only during {u['festival']}"
    return True, ""


def repaint(st, t, L):
    """Pay for (if new) and apply livery L. Returns a message."""
    owned = t.setdefault("owned", [PLAIN])
    if L["id"] in owned:
        t["livery"] = L["id"]; return f"Back in {L['name']}, at no charge: you already own the paint."
    if st["money"] < L["price"]: return f"{L['name']} costs {usd(L['price'])} - you have {usd(st['money'])}."
    st["money"] -= L["price"]; book(st, "paint", -L["price"]); owned.append(L["id"]); t["livery"] = L["id"]
    return f"The paint shed gets to work: {tag(t)} comes out in {L['name']} ({usd(L['price'])})."
