"""How the game runs: time scale, updates, news and flavour switches, colour, and starting over."""

import os
import time
from ..core.config import LOG, NEW, OPT, SPEEDS
from ..runtime.engine import advance
from ..runtime.state import new_game, save
from .info import cmd_status


def cmd_speed(st, args=()):
    try: v = int(args[0])
    except (IndexError, ValueError): v = 0
    if not 1 <= v <= 10:
        return print(f"Time scale is {st['scale']}/10 (x{SPEEDS[st['scale']]:g}). Usage: speed <1-10>   "
                     "(1 = real-world train speeds, 5 = default, 10 = fastest)")
    st["scale"] = v; print(f"Time scale set to {v}/10 (x{SPEEDS[v]:g} the default pace).")


def cmd_watch(st, args=()):
    last = time.time()
    try:
        while True:
            advance(st); NEW.clear()
            os.system("cls" if os.name == "nt" else "clear")
            cmd_status(st); print("\n(Ctrl+C to return to the prompt)")
            if time.time() - last > 10: save(st); last = time.time()
            time.sleep(1)
    except KeyboardInterrupt:
        print()


def cmd_reset(st, args):
    global_reset = input("Delete your save and start over? Type 'yes' to confirm: ").strip().lower()
    if global_reset == "yes":
        st.clear(); st.update(new_game()); LOG.clear(); print("New game started.")


def cmd_updates(st, args=()):
    for a in (x.lower() for x in args):
        if a in ("off", "0"): OPT["every"] = 0
        elif a.isdigit() and 10 <= int(a) <= 3600: OPT["every"] = int(a)
        else: return print("Usage: updates [off|<seconds, e.g. 30 or 60>]")
    print("Progress updates: " + (f"every {OPT['every']}s (real time) while your train is moving" if OPT["every"] else "off") + ".")


def cmd_flavour(st, args=()):
    OPT["flavour"] = (args[0].lower() == "on") if args else not OPT.get("flavour", True)
    print("Station flavour text " + ("on." if OPT["flavour"] else "off.") + " (just for fun - it never affects the game)")


def cmd_color(st, args=()):
    OPT["color"] = (args[0].lower() == "on") if args else not OPT["color"]
    print("Colours " + ("on." if OPT["color"] else "off."))
