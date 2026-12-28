"""The help text, the intro, and the help command."""

from ..core.data import DEPOT, QUICK_START, START, START_WAGON, START_WAGONS, STATIONS, WORLD_NAME


HELP = """
Stations and cargo can be given as a number or a name prefix (e.g. 'swine' = Swine Town). For multi-word names use
an underscore or quotes ('go sto_lat' or 'go "sto lat"'); plain 'go sto lat' works too.
You drive one train at a time (marked * in 'trains'). Spare trains wait in the depot: drive there, then 'train <n>' to swap.
  status (or Enter)           cash, trains, recent events and news
  trains / train <n>          list your trains / swap to train <n> or <name> (only possible at the depot)
  name <name> | name clear    give your train a name plate (up to 24 letters), at any station
  livery [name]               list liveries / repaint your train at the depot's paint shed (cosmetic; some must be earned)
  market [stn]                what's for sale and wanted at a station (default: where your train is)
  station [stn]               market + nearest destinations with real-time travel times
  cargo <c>                   best places to buy / sell a cargo (from your latest reports)
  fuel                        your fuel gauge (how exactly depends on your engineer) and the price here
  refuel [full|<n>%]          top up the tank at a station (trains also top up by themselves; 'autofuel on|off')
  track electrify <a> to <b>  electrify a line (huge, slow, and needs a Main line): no fuel on it; do them all and fuel is gone for good
  track [a to b]              quote a new line between two stations: land rights in cash, a bill of materials, and what it saves
  track build|deliver|cancel  pay for the land and open a site / hand over materials at either end / give a site up
  track lines                 where trains have held you up, and the lines you've upgraded
  track line <a> to <b>       a line's grade (speed limit) and capacity, and what the next upgrades cost
  track upgrade <a> to <b> grade|capacity   open a site to raise the speed limit / add loops, signals or a second track
  contracts                   the contract board: orders from towns, and now and then a big one from someone well known
  contract accept|deliver|abandon <n>   take an order (the deadline comes from your train's real route time) / hand over cargo at the town / give up
  clacks [station|all]        pay the clacks for a fresh price report from a distant station; remote prices are reports with an age
  chains                      production chains: what makes what (coal + ore -> steel -> goods...)
  map [country]               ASCII map of the world; 'map <country>' zooms in
  stations [country]          list of stations (optionally just one country)
  countries                   the countries: economies, their towns, distances between them
  trailers                    the active train's trailers, spare ones in the depot, and the trailer shop
  buytrailer <type|cargo> [n] buy trailers (each one you own makes the next dearer); it's fitted if there's room
  fit <type|cargo> <n|max>    set how many of that trailer the active train pulls (free, at a station)
  swap <old> <new> [n]        swap trailer types on the active train, free of charge
  detach <type|cargo|all> [n] take trailers off the active train (they wait in your depot)
  unload [cargo|passengers] [n]   dump cargo (or send passengers away) from the active train, unpaid
  passengers [stn]            passengers waiting at a station, where they want to go, and the fares (rush hours are busy)
  board <dest|all> [n|max]    board passengers for a destination - they get off, and pay, only at that station
  works [country]             carriage works: each country's unique carriage and what it needs (visit for a quote)
  deliver [cargo] [n|max]     at a carriage works, hand over materials from your train towards the unique carriage
  staff                       your mechanic, driver, engineer, accountant and clacks operator; at the depot or a hub it also shows who is looking for work
  hire <n> / replace <n>      take on candidate n from the hiring board (a vacant job) / swap them for whoever you have in that job; no wages, just a fee
  dismiss <role>              let someone go, at a hiring board
  ledger                      what you've earned and spent, and which cargo pays best (needs an accountant)
  listen                      hear how your train is wearing - worse parts sound worse
  repair [part|all]           at a station: the workshop's verdict and price, or mend the train (a worn train just runs slower)
  buy <cargo> <qty|max>       load cargo onto the active train
  sell [cargo] [qty]          sell what the station wants
  go <station> [stopping]     drive the active train there by rail, running through the stations on the way (they only stop
                              for passengers getting off; 'stopping' halts at every one, and 'go' alone carries on afterwards)
  route <station>             the way your train would take: each leg of track, the distance, the time
  shop / buytrain <model#>    look at / buy more trains (they wait in the depot)
  speed <1-10>                time scale: 1 = real-world train speeds, 5 = default, 10 = fastest
  updates [off|30|60|...]     progress reports while your train is moving (real seconds)
  news [on|off]               recent headlines / live news pop-ups
  weather                     the weather in every country (only deep snow and violent storms slow trains)
  calendar                    the season (the Disc has two of each a year), festivals coming up, and what they do
  flavour [on|off]            little station happenings (pure flavour text)
  watch                       live dashboard (Ctrl+C to leave)
  color [on|off]  save  reset  quit
"""


INTRO = "\n".join([f"=== IRON RAILS{': ' + WORLD_NAME if WORLD_NAME else ''} ===",
                   f"You own one steam shunter pulling {START_WAGONS} {START_WAGON}s, and $3,000, parked at {STATIONS[START][0]}. Quick start:",
                   "  map                                ASCII map of the world ('map <country>' zooms in)",
                   "  market                             see what's for sale where your train is"]
                  + [f"  {cmd:<34} {what}" for cmd, what in QUICK_START]
                  + ["  trailers                           what your train pulls; buy and fit other kinds to haul other cargo",
                     "  passengers                         people waiting at stations each want one particular stop; rush hours are busy",
                     f"  shop                               buy more trains - spares wait in the depot at {STATIONS[DEPOT][0]} ('train 2' swaps there)",
                     "Type 'help' for everything else. Updates and news appear on their own while the game is open."])


def cmd_help(st, args=()): print(HELP)
