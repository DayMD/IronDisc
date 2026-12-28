"""What you are told, and how well: guesses that your staff make sharper.

Journey times are quoted by your driver and the fuel gauge is read by your engineer. With nobody hired you get rough
guesses (to the nearest ten minutes, to the nearest quarter of a tank); each level of the worker narrows the error and
the rounding, until a level-5 driver quotes the time to the second and a level-5 engineer reads the fuel to the
kilometre. A guess is wrong by a fixed amount for each journey (and each reading of the gauge changes only as the
needle moves), so asking again doesn't average the error away. The tables are in data/guess.json."""
import hashlib, json, os

from ..core.config import ROOT
from ..core.ui import clock_at, fmt_t
from ..world.world import real
from .staff import level

try:
    with open(os.path.join(ROOT, "data", "guess.json"), encoding="utf-8") as f: D = json.load(f)
except (OSError, ValueError):
    D = {}
ETA = D.get("eta", {"err": [0.5, 0.35, 0.2, 0.1, 0.03, 0.0], "step": [600, 300, 120, 60, 10, 1], "words": [""] * 6, "suffix": [""] * 6})
GAUGE = D.get("gauge", {"err": [15, 10, 5, 2, 0.5, 0.0], "step": [25, 10, 5, 1, 1, 0.1], "range_err": [0] * 6, "range_step": [0] * 6, "words": [""] * 6})


def noise(key):
    """A number in [-1, 1] that depends only on the key."""
    return hashlib.md5(str(key).encode()).digest()[0] / 127.5 - 1


def leg_key(t):
    """The same guess for the whole of a stretch of a journey, wherever you ask."""
    return f"leg:{t['id']}:{int(t['depart'])}:{t['dest']}"


def _dur(r):
    """Rounded real seconds as a plain phrase: '35 s', '14 min', '1h 20m'."""
    r = int(r)
    if r >= 3600: h, m = divmod(r // 60, 60); return f"{h}h {m:02d}m" if m else f"{h}h"
    return f"{r // 60} min" if r >= 60 else f"{r} s"


def when(st, g, key, clock=True):
    """A journey time of g game seconds, as your driver would tell you."""
    lv = level(st, "driver"); secs = max(0.0, real(st, g)) * (1 + ETA["err"][lv] * noise(key)); step = ETA["step"][lv]
    if lv >= 5: return fmt_t(secs) + (f" ({clock_at(secs)})" if clock else "")
    if secs < step / 2 and lv < 3: return "a few minutes" if lv < 2 else "a couple of minutes"
    r = max(step, round(secs / step) * step); words = ETA["words"][lv]
    text = fmt_t(r) if lv >= 4 else _dur(r)
    return (words + " " if words else "") + text + ETA["suffix"][lv] + (f" (~{clock_at(r, False)})" if lv >= 4 and clock else "")


def percent(st, ratio, key):
    """A fuel level (0-1) as your engineer reads it from the gauge: (text, the figure shown as a fraction)."""
    lv = level(st, "engineer"); err, step = GAUGE["err"][lv], GAUGE["step"][lv]
    pct = max(0.0, min(100.0, ratio * 100 + err * noise(key)))
    pct = round(pct / step) * step if step >= 1 else round(pct, 1)
    words = GAUGE["words"][lv]; shown = f"{pct:.1f}" if step < 1 else f"{pct:.0f}"
    return (words + " " if words else "") + shown + "%"


def distance(st, km, key):
    """Range left, in km, as your engineer works it out. '' for levels that don't tell you."""
    lv = level(st, "engineer"); step = GAUGE["range_step"][lv]
    if not step: return ""
    km = max(0.0, km * (1 + GAUGE["range_err"][lv] * noise(key + "r")))
    return ("roughly " if lv == 3 else "about " if lv == 4 else "") + f"{max(0, round(km / step) * step):,.0f} km"
