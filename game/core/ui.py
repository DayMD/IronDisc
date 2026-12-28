"""Text output helpers: colours, number/time formatting, and printing from the clock thread."""

import sys, time
from .config import LOG, NEW, OPT, PROMPT


try:
    import readline          # line editing/history; lets live updates redraw a half-typed command
except ImportError:
    readline = None
BUSY = "The train is still on the road - wait until it reaches a station."


def fmt_t(s):
    s = int(max(0, s)); h, r = divmod(s, 3600); m, sec = divmod(r, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m {sec:02d}s"


def usd(x): return f"${x:,.0f}"


def fmt_cargo(d): return ", ".join(f"{n} {c}" for c, n in d.items()) or "empty"


LEGEND = "  (sell prices of the cargo you're carrying: green = profit, red = loss, orange = about break-even)"


def paint(text, code): return f"\033[{code}m{text}\033[0m" if OPT["color"] else text


def sgn(x): return f"{'+' if x >= 0 else '-'}${abs(x):,.0f}"


def pnl(x): return paint(sgn(x), "32" if x >= 0 else "31")        # green profit / red loss


def rate(text, price, ref):
    """Colour a sell price against its cost: green = profit, red = loss, orange = about break-even (within 3%)."""
    if ref is None: return text
    if abs(price - ref) <= 0.03 * ref: return paint(text, "38;5;208")
    return paint(text, "32" if price > ref else "31")

def stamp():                                  # real-world clock time, used to stamp log lines and news
    return time.strftime("%H:%M:%S")

def clock_at(real_secs, secs=True):           # real-world clock time `real_secs` seconds from now
    return time.strftime("%H:%M:%S" if secs else "%H:%M", time.localtime(time.time() + real_secs))

def log(st, msg):
    line = f"[{stamp()}] {msg}"
    LOG.append(line); NEW.append(line)
    del LOG[:-30]


def flush():
    if len(NEW) > 12:
        print(f"  ... {len(NEW) - 12} earlier events omitted"); del NEW[:-12]
    for line in NEW: print(line)
    NEW.clear()


def say(text):                                              # print from the clock thread without wrecking the prompt
    buf = readline.get_line_buffer() if readline else ""
    if sys.stdout.isatty(): sys.stdout.write("\r\033[K")
    sys.stdout.write(text + "\n" + PROMPT + buf); sys.stdout.flush()
