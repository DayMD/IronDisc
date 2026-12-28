#!/usr/bin/env python3
"""IRON RAILS - a text-based idle train trading game (standard library only).

Run:  python3 play.py     then type 'help'."""

import os, shlex, sys, threading

if sys.version_info < (3, 7): sys.exit("Iron Rails needs Python 3.7 or newer (this is %d.%d)." % sys.version_info[:2])

from game.commands import CMDS, INTRO, cmd_status
from game.core.config import LOCK, PROMPT, STOP
from game.runtime.engine import advance, ticker
from game.runtime.state import load, save
from game.core.ui import flush


def main():
    os.system("")   # enables ANSI/clear on some Windows terminals
    for stream in (sys.stdout, sys.stderr):                 # never die on a character the console can't show
        try: stream.reconfigure(errors="replace")
        except (AttributeError, ValueError): pass
    st, loaded = load()
    print("\nSaved game loaded - the clock starts now. Type 'help' for the list of commands." if loaded else INTRO)
    cmd_status(st); save(st)
    threading.Thread(target=ticker, args=(st,), daemon=True).start()
    while True:
        try: line = input("\n" + PROMPT).strip()
        except (EOFError, KeyboardInterrupt): break
        with LOCK:
            advance(st); flush()
            try: parts = shlex.split(line)
            except ValueError: parts = line.split()
            if not parts:
                cmd_status(st)
            elif parts[0].lower() in ("quit", "exit", "q"):
                break
            else:
                fn = CMDS.get(parts[0].lower())
                try:
                    if fn: fn(st, parts[1:])
                    else: print("Unknown command - type 'help'.")
                except (IndexError, ValueError):
                    print("Missing or bad arguments - type 'help'.")
            save(st)
    STOP.set()
    with LOCK: advance(st); save(st)
    print("\nSaved. The game is paused while it's closed - trains only move while you're playing.")


if __name__ == "__main__":
    main()
