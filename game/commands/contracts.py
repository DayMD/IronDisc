"""Contracts: the board, accepting, delivering and giving up."""

from ..core.ui import paint
from ..economy.contracts import MAX_ACTIVE, abandon, accept, active_line, board, deliver, offer_lines, standing_line
from ..fleet.trains import act


def _id(word):
    word = (word or "").lstrip("#")
    return int(word) if word.isdigit() else None


def cmd_contracts(st, args=()):
    sub = args[0].lower() if args else ""
    if sub in ("accept", "take"):
        oid = _id(args[1] if len(args) > 1 else None)
        return print(accept(st, oid) if oid else "Usage: contract accept <number>   (the # on the board)")
    if sub in ("deliver", "hand", "give"):
        for line in deliver(st, act(st), _id(args[1]) if len(args) > 1 else None): print(line)
        return
    if sub in ("abandon", "drop", "cancel"):
        oid = _id(args[1] if len(args) > 1 else None)
        return print(abandon(st, oid) if oid else "Usage: contract abandon <number>")
    if args and sub not in ("list", "board", "show"): return print("Usage: contracts | contract accept <n> | contract deliver [n] | contract abandon <n>")
    b = board(st); print(paint("\n== Contracts ==", "1;36"))
    if standing_line(st): print("  Standing: " + standing_line(st))
    if b["offers"]:
        print("  ON THE BOARD ('contract accept <number>'; the deadline is set when you accept, from where your train is):")
        for o in sorted(b["offers"], key=lambda o: (not o["big"], o["id"])):
            for line in offer_lines(st, o): print(line)
    else: print("  Nothing on the board just now; towns post orders every so often.")
    if b["active"]:
        print(f"  RUNNING ({len(b['active'])}/{MAX_ACTIVE}):")
        for a in sorted(b["active"], key=lambda a: a["deadline"]): print(active_line(st, a))
        print("  'contract deliver' at the town hands over what you carry; each unit is paid as it arrives.")
