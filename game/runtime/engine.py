"""The simulation clock: advances time, fires arrivals and events, runs the background ticker."""

import random, time
from ..economy.guess import leg_key, when
from ..economy.clacks import update_known
from ..life.traffic import tick as traffic_tick
from ..economy.building import tick as building_tick
from ..world.congestion import tick as congestion_tick
from ..economy.contracts import tick as contracts_tick
from ..fleet.liveries import tag
from ..world.seasons import tick_calendar
from ..economy.staff import labour_tick, tick_staff
from ..life.crewtalk import tick as crew_chat
from ..fleet.repairs import tick_condition, tick_gnomes
from ..world.weather import retime, tick_weather
from ..economy.passengers import tick_passengers
from ..life.flavour import tick_flavour
from ..core.config import LOCK, NEW, OPT, SPEEDS, STOP
from ..life.events import news, world_event
from ..economy.market import tick_markets
from .state import save
from ..fleet.trains import arrive, eta_left
from ..core.ui import clock_at, fmt_t, paint, say
from ..world.world import S, dist, real


def _tick(st, dt):
    tick_markets(st, dt); tick_passengers(st, dt)


def run_until(st, target):
    while True:
        due = [t for t in st["trains"] if t["dest"] is not None and t["arrive"] <= target]
        t = min(due, key=lambda x: x["arrive"], default=None)
        cand = [(st["next_ev"], "event"), (st["next_wx"], "weather"), (st["next_rt"], "retime")] + ([(t["arrive"], "arrival")] if t else [])
        when, what = min(cand)
        if when > target: break
        _tick(st, when - st["t"]); st["t"] = max(st["t"], when)
        if what == "event": world_event(st); st["next_ev"] = st["t"] + random.uniform(240, 600)
        elif what == "weather":
            for msg in tick_weather(st) + tick_calendar(st): news(st, msg)
            st["next_wx"] = st["t"] + 300
        elif what == "retime": congestion_tick(st); retime(st); update_known(st); traffic_tick(st); contracts_tick(st); building_tick(st); labour_tick(st); st["next_rt"] = st["t"] + 30
        else: arrive(st, t)
    _tick(st, target - st["t"]); st["t"] = max(st["t"], target)


def advance(st):
    now = time.time(); dt = max(0.0, now - st["last"]); st["last"] = now
    run_until(st, st["t"] + dt * SPEEDS[st["scale"]])
    tick_flavour(st, dt)
    tick_condition(st, dt)
    tick_gnomes(st, dt)
    tick_staff(st, dt); crew_chat(st)


def progress_lines(st):
    out = []
    for t in st["trains"]:
        if t["dest"] is None or t["wait"]: continue
        left = t["arrive"] - st["t"]; tot = t["arrive"] - t["depart"]; eta = eta_left(st, t)
        frac = max(0.0, min(1.0, 1 - left / tot)) if tot else 1.0; km = dist(st, t["loc"], t["dest"])
        goal = f" (on to {S(t['goal'])})" if t.get("goal") not in (None, t["dest"]) else ""
        out.append(paint(f"  >> {tag(t, True)} {S(t['loc'])} -> {S(t['dest'])}{goal}: {km * frac:.0f}/{km:.0f} km of this stretch "
                         f"({frac * 100:.0f}%), ETA {when(st, eta, leg_key(t))}", "36"))
    return out


def ticker(st):                                             # runs the clock while you sit at the prompt
    last = time.time(); n = 0
    while not STOP.wait(1.0):
        with LOCK:
            advance(st)
            lines = list(NEW); NEW.clear()
            if OPT["every"] and time.time() - last >= OPT["every"]:
                last = time.time(); lines += progress_lines(st)
            n += 1
            if n % 30 == 0: save(st)
        if lines: say("\n".join(lines))
