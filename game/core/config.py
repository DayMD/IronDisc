"""Settings, speeds, save path and the state shared between modules."""

import os, sys, threading


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _world_file():                      # --world <file>, or $IRON_RAILS_WORLD, or data/world.json
    arg = os.environ.get("IRON_RAILS_WORLD", "")
    if "--world" in sys.argv[1:] and sys.argv.index("--world") + 1 < len(sys.argv):
        arg = sys.argv[sys.argv.index("--world") + 1]
    if not arg: return os.path.join(ROOT, "data", "world.json")
    for cand in (arg, os.path.join(ROOT, arg), os.path.join(ROOT, "data", arg)):
        if os.path.isfile(cand): return os.path.abspath(cand)
    raise SystemExit(f"World file not found: {arg}")


WORLD_FILE = _world_file()
_stem = os.path.splitext(os.path.basename(WORLD_FILE))[0]
SAVE = os.path.join(ROOT, "iron_rails_save.json" if _stem == "world" else f"iron_rails_save_{_stem}.json")
WAIT = 30                # game-seconds an automated train waits for cargo before retrying
LOG, NEWS, NEW = [], [], []   # train events / world news / lines waiting to be shown
LOCK, STOP = threading.RLock(), threading.Event()   # the clock thread and the prompt share the game state
PROMPT = "> "
OPT = {"every": 60, "scope": "all", "news": True, "flavour": True,
       "color": sys.stdout.isatty() and "NO_COLOR" not in os.environ}   # progress-update interval (real secs), scope, live news
# game-seconds per real second for time scale 1..10 (5 = default pace, 1 = real-world train speeds)
SPEEDS = {1: 0.05, 2: 0.1, 3: 0.25, 4: 0.5, 5: 1.0, 6: 2.0, 7: 4.0, 8: 8.0, 9: 16.0, 10: 30.0}
