"""Everything the player can type, grouped by topic. CMDS is the command table; HELP and INTRO are the texts.

  info     Looking around: status, the map, stations, countries, industries, the calendar, weather and the news.
  trade    Buying, selling and price information: the market, cargo comparisons, buy, sell, unload, and the clacks.
  travel   Getting about: go, route, and the passengers who ride with you.
  fleet    Your trains: the list, swapping, the shop, trailers, names, paint, repairs, listening, and the carriage works.
  contracts Orders from towns, and the rare big ones: the board, accept, deliver, abandon.
  track    New lines and shortcuts: quote, pay for the land, deliver materials.
  crew     Staff and the books: staff, hire, dismiss and the ledger.
  settings How the game runs: time scale, updates, news and flavour switches, colour, and starting over.
  help     The help text, the intro, and the help command."""

from ..runtime.state import save
from .contracts import cmd_contracts
from .crew import cmd_dismiss, cmd_hire, cmd_ledger, cmd_replace, cmd_staff
from .fleet import (
    cmd_autofuel,
    cmd_fuel,
    cmd_refuel,
    cmd_buytrailer,
    cmd_buytrain,
    cmd_deliver,
    cmd_detach,
    cmd_fit,
    cmd_listen,
    cmd_livery,
    cmd_name,
    cmd_repair,
    cmd_shop,
    cmd_swap,
    cmd_trailers,
    cmd_train,
    cmd_trains,
    cmd_works
)
from .help import HELP, INTRO, cmd_help
from .info import (
    cmd_calendar,
    cmd_chains,
    cmd_countries,
    cmd_map,
    cmd_news,
    cmd_station,
    cmd_stations,
    cmd_status,
    cmd_weather
)
from .settings import cmd_color, cmd_flavour, cmd_reset, cmd_speed, cmd_updates, cmd_watch
from .track import cmd_track
from .trade import cmd_buy, cmd_cargo, cmd_clacks, cmd_market, cmd_sell, cmd_unload
from .travel import cmd_board, cmd_go, cmd_passengers, cmd_route


CMDS = {"replace": cmd_replace, "fuel": cmd_fuel, "refuel": cmd_refuel, "autofuel": cmd_autofuel, "track": cmd_track, "contracts": cmd_contracts, "contract": cmd_contracts, "status": cmd_status, "map": cmd_map, "stations": cmd_stations, "station": cmd_station,
        "countries": cmd_countries, "country": cmd_countries, "trailers": cmd_trailers, "wagons": cmd_trailers, "carriages": cmd_trailers, "upgrade": cmd_trailers,
        "buytrailer": cmd_buytrailer, "buywagon": cmd_buytrailer, "repair": cmd_repair, "repairs": cmd_repair, "workshop": cmd_repair, "fix": cmd_repair, "staff": cmd_staff, "crew": cmd_staff, "hire": cmd_hire, "dismiss": cmd_dismiss, "ledger": cmd_ledger, "listen": cmd_listen, "inspect": cmd_listen, "route": cmd_route, "works": cmd_works, "factory": cmd_works, "deliver": cmd_deliver, "passengers": cmd_passengers, "pax": cmd_passengers, "board": cmd_board, "fit": cmd_fit, "swap": cmd_swap, "detach": cmd_detach, "remove": cmd_detach, "unfit": cmd_detach,
        "unload": cmd_unload, "dump": cmd_unload,
        "market": cmd_market, "items": cmd_market, "cargo": cmd_cargo, "clacks": cmd_clacks, "telegraph": cmd_clacks, "chains": cmd_chains,
        "industries": cmd_chains, "trains": cmd_trains, "name": cmd_name, "rename": cmd_name, "livery": cmd_livery, "liveries": cmd_livery, "train": cmd_train, "use": cmd_train,
        "buy": cmd_buy, "sell": cmd_sell, "go": cmd_go, "shop": cmd_shop,
        "buytrain": cmd_buytrain, "watch": cmd_watch, "speed": cmd_speed, "timescale": cmd_speed,
        "updates": cmd_updates, "flavour": cmd_flavour, "news": cmd_news, "weather": cmd_weather, "calendar": cmd_calendar, "season": cmd_calendar, "date": cmd_calendar, "wx": cmd_weather, "color": cmd_color, "colour": cmd_color,
        "reset": cmd_reset, "help": cmd_help, "commands": cmd_help, "?": cmd_help,
        "save": lambda st, a: (save(st), print("Saved."))}
