"""Seasons and festivals (data/seasons.json), following the REAL calendar.

The Disc's sun passes over each side of it in turn, so a Disc year has TWO of each season: eight in all. The year here is the
real year (365 days), cut into eight equal seasons of 365/8 days (about 46 days), counted from 1 January. Season and festival come
straight from today's date, so they are always right - even if you come back to the game months later. Seasons nudge the weather,
harvests, what people want to buy and how many travel; festivals fall on fixed dates and are forecast a few days ahead.
(To try another date: set the environment variable IRON_RAILS_DATE=YYYY-MM-DD.)"""
import datetime, json, os, random, time

from ..core.config import ROOT
from ..core.data import PEOPLE, PRICES, STATIONS
from ..core.ui import fmt_t
from .world import S, real

try:
    with open(os.path.join(ROOT, "data", "seasons.json"), encoding="utf-8") as f: TEXT = json.load(f)
except (OSError, ValueError):
    TEXT = {}
SEASONS = TEXT.get("seasons") or [{"name": "Spring", "kind": "spring"}]
FESTIVALS = TEXT.get("festivals", [])
YEAR_DAYS = 365.0
SEASON_DAYS = YEAR_DAYS / len(SEASONS)               # 365/8 days
SHIFT = float(TEXT.get("year_offset_days", 0))       # move the start of the Disc's year relative to 1 January
NOTICE = datetime.timedelta(days=TEXT.get("notice_days", 4))
_cache = {"key": None, "val": None}


def _now():
    d = os.environ.get("IRON_RAILS_DATE")
    if d:
        try: return datetime.datetime.strptime(d, "%Y-%m-%d") + datetime.timedelta(hours=12)
        except ValueError: pass
    return datetime.datetime.now()


def refresh(): _cache["key"] = None


def _fmt(dt): return dt.strftime("%d %b").lstrip("0")


def windows(now=None):
    """(start, end, festival) for the festivals around now - last year's, this year's and next year's - in date order."""
    now = now or _now(); out = []
    for yr in (now.year - 1, now.year, now.year + 1):
        for f in FESTIVALS:
            m, d = map(int, f["start"].split("-")); start = datetime.datetime(yr, m, d)
            out.append((start, start + datetime.timedelta(days=f["days"]), f))
    return sorted(out, key=lambda w: w[0])


def active_festival(now=None):
    now = now or _now()
    return next((f for s, e, f in windows(now) if s <= now < e), None)


def season_bounds(now=None):
    """(index, start, end) of the season it is today."""
    now = now or _now(); day = (now - datetime.datetime(now.year, 1, 1)).total_seconds() / 86400
    pos = (min(day, YEAR_DAYS - 1e-6) - SHIFT) % YEAR_DAYS          # the 366th day of a leap year stays in the last season
    idx = int(pos // SEASON_DAYS) % len(SEASONS)
    start = now - datetime.timedelta(days=pos - idx * SEASON_DAYS)
    return idx, start, start + datetime.timedelta(days=SEASON_DAYS)


def _state():
    """(season index, active festival) for today's date - recomputed at most every twenty seconds."""
    key = (int(time.time() // 20), os.environ.get("IRON_RAILS_DATE"))
    if _cache["key"] != key: _cache.update(key=key, val=(season_bounds()[0], active_festival()))
    return _cache["val"]


# the `st` argument is kept so callers needn't care: the date, not the game clock, decides
def season_index(st=None): return _state()[0]
def season_name(st=None): return SEASONS[season_index()]["name"]
def season_kind(st=None): return SEASONS[season_index()]["kind"]
def year(st=None): return _now().year
def the(name): return ("The " if name.startswith("Second") else "") + name           # "The Second Autumn", but just "Autumn"
def _kind(st=None): return TEXT.get("kinds", {}).get(season_kind(), {})


def season_mult(st, table, cargo):
    """Harvests ('prod') and demand by cargo: the season's, times the festival's if one is on."""
    m = _kind().get(table, {}).get(cargo, 1.0); f = _state()[1]
    return m * (f.get(table, {}).get(cargo, 1.0) if f else 1.0)


def season_pax(st=None):
    f = _state()[1]; return _kind().get("pax", 1.0) * (f.get("pax", 1.0) if f else 1.0)


def weather_bias(st=None): return _kind().get("weather", {})
def weather_add(st, climate): return _kind().get("weather_add", {}) if climate in TEXT.get("add_to", []) else {}


def hint(f):
    """A short plain description of what a festival does."""
    bits = []
    if f.get("pax", 1) > 1.05: bits.append("more passengers")
    if f.get("pax", 1) < 0.95: bits.append("fewer passengers")
    if f.get("demand"): bits.append("demand for " + ", ".join(f["demand"]))
    if f.get("prod"): bits.append("bumper " + ", ".join(f["prod"]))
    return "; ".join(bits)


def tick_calendar(st):
    """Season changes, festival forecasts, starts and ends, and the odd local crowd. Returns news lines."""
    out = []; now = _now(); idx, start, end = season_bounds(now); key = f"{now.year}:{idx}"
    seen = st.get("season_seen")
    if isinstance(seen, str) and seen != key:
        out.append(f"{the(SEASONS[idx]['name'])} begins: {_kind().get('blurb', '')}")
    st["season_seen"] = key
    fest = st.get("festival"); cur = active_festival(now)
    if fest and (not cur or cur["name"] != fest["name"]):
        if fest.get("end") and now - datetime.datetime.fromisoformat(fest["end"]) < datetime.timedelta(days=1): out.append(f"{fest['name']} is over for another year.")
        st["festival"] = fest = None
    for s, e, f in windows(now):
        k = f"{f['name']}:{s.year}"
        if s - NOTICE <= now < s and st.get("fest_note") != k:
            st["fest_note"] = k; days = (s - now).total_seconds() / 86400
            out.append(f"{f['name']} is coming: it begins on {_fmt(s)} (in {'under a day' if days < 1 else f'{days:.0f} days'}). Expect {hint(f)}.")
        if s <= now < e and not (fest and fest["key"] == k):
            st["festival"] = fest = {"key": k, "name": f["name"], "end": e.isoformat()}
            out.append(f["news"] + f" It runs until {_fmt(e - datetime.timedelta(days=1))}.")
    if TEXT.get("surges") and random.random() < 0.06:                    # a local crowd somewhere (game time, like other events)
        towns = [j for j in range(len(STATIONS)) if PEOPLE[j] >= 12]; sg = random.choice(TEXT["surges"])
        if towns:
            j = random.choice(towns)
            st["fx"].append({"k": "pax", "c": None, "s": j, "cn": None, "m": sg["mult"], "until": st["t"] + 2700, "txt": f"Crowds at {S(j)}: passengers x{sg['mult']:g}"})
            out.append(sg["text"].format(town=S(j)) + f" It will last about {fmt_t(real(st, 2700))}.")
    return out


def season_line(st=None):
    now = _now(); idx, start, end = season_bounds(now); f = _state()[1]
    return (f"Season: {SEASONS[idx]['name']} ({idx + 1} of {len(SEASONS)}), until {_fmt(end - datetime.timedelta(days=1))}"
            + (f" | on now: {f['name']}" if f else ""))


def calendar_lines(st=None):
    now = _now(); idx, start, end = season_bounds(now); left = (end - now).total_seconds() / 86400
    out = [f"{SEASONS[idx]['name']} (season {idx + 1} of {len(SEASONS)}): {_fmt(start)} to {_fmt(end - datetime.timedelta(days=1))}, {_kind().get('blurb', '')}",
           f"The Disc has two of each season, so the real year ({YEAR_DAYS:.0f} days) is cut into eight of about {SEASON_DAYS:.0f} days, counted from 1 January.",
           f"{the(SEASONS[(idx + 1) % len(SEASONS)]['name'])} begins on {_fmt(end)}, in {left:.0f} days."]
    f = active_festival(now)
    if f: out.append(f"On now: {f['name']}: {hint(f)}.")
    out.append("\nFestivals coming up:")
    for s, e, ff in [w for w in windows(now) if w[1] > now][:4]:
        out.append(f"  {ff['name']:<18} {_fmt(s)} - {_fmt(e - datetime.timedelta(days=1))}" + ("  (on now)" if s <= now else f"  (in {max(0, (s - now).days)} days)") + f"   {hint(ff)}")
    day0 = datetime.datetime(now.year, 1, 1) + datetime.timedelta(days=SHIFT)
    out.append("\nThe year: " + ", ".join(f"{s['name']} {_fmt(day0 + datetime.timedelta(days=k * SEASON_DAYS))}" for k, s in enumerate(SEASONS)))
    return out
