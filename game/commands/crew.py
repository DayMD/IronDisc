"""Staff and the books: staff, hire, replace, dismiss and the ledger."""

from ..core.data import DEPOT
from ..core.ui import paint, usd
from ..economy.staff import ROLES, board_here, board_lines, describe, dismiss, hire, hubs
from ..fleet.trains import act
from ..world.world import S


def _role(word):
    return next((r for r in ROLES if word and r.startswith(word.lower())), None)


def _here(st):
    """The station your train is standing in, or None while it is moving."""
    t = act(st); return t["loc"] if t["dest"] is None or t["wait"] else None


def cmd_staff(st, args=()):
    print(paint("\n== Staff ==", "1;36"))
    for role in ROLES: print(describe(st, role))
    s = _here(st); lines = board_lines(st, s) if s is not None else []
    if lines:
        for line in lines: print(line)
    else:
        print(f"\nPeople looking for work are on the hiring boards at the depot ({S(DEPOT)}) and at the hubs: " + ", ".join(S(h) for h in hubs(st) if h != DEPOT)
              + ".\nBe at one with your train and 'staff' shows who is there. There are no wages; they level up with the kilometres you run together, which takes a long time.")


def _take(st, args, replace):
    word = "replace" if replace else "hire"
    if not args or not args[0].isdigit(): return print(f"Usage: {word} <number>   (the number on the hiring board: be at the depot or a hub and type 'staff')")
    s = _here(st)
    if s is None or board_here(st, s) is None: return print(f"Staff are found on the hiring boards at the depot ({S(DEPOT)}) and at hubs: stop your train at one and type 'staff'.")
    for line in hire(st, int(args[0]), s, replace): print(line)


def cmd_hire(st, args=()): _take(st, args, False)


def cmd_replace(st, args=()): _take(st, args, True)


def cmd_dismiss(st, args=()):
    role = _role(args[0] if args else "")
    if role is None or role not in st["staff"]: return print("Usage: dismiss <role>   (see 'staff')")
    s = _here(st)
    if s is None or board_here(st, s) is None: return print(f"Staff are let go at a hiring board: the depot ({S(DEPOT)}) or a hub.")
    print(dismiss(st, role))


def cmd_ledger(st, args=()):
    if not st["staff"].get("accountant"): return print("You need an accountant to keep the books - find one on a hiring board ('staff').")
    led = st.get("ledger", {}); inc = {k: v for k, v in led.items() if v > 0 and not k.startswith("profit:")}; out = {k: v for k, v in led.items() if v < 0}
    print(paint("\n== The ledger ==", "1;36"))
    print("  Money in:  " + (", ".join(f"{k} {usd(v)}" for k, v in sorted(inc.items(), key=lambda kv: -kv[1])) or "nothing yet"))
    print("  Money out: " + (", ".join(f"{k} {usd(-v)}" for k, v in sorted(out.items(), key=lambda kv: kv[1])) or "nothing yet"))
    print(f"  Net: {usd(sum(inc.values()) + sum(out.values()))}")
    best = sorted(((v, k[7:]) for k, v in led.items() if k.startswith("profit:")), reverse=True)
    if best: print("  Cargo profit: " + ", ".join(f"{k} {usd(v)}" for v, k in best[:6]))
