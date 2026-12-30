# Iron Rails
Text-based idle train trading game. Python 3.7+, standard library only.

    python3 play.py                              # the Discworld (data/world.json)
    python3 play.py --world classic_world.json   # another world file from data/

## Swapping the world
The whole map - cargo, industries, countries, towns, their coordinates, the starting town - lives in one JSON file.
Replace `data/world.json`, or drop extra world files into `data/` and pick one with `--world`.
Every world keeps its own save file (`iron_rails_save.json` for world.json, otherwise `iron_rails_save_<name>.json`).
The file explains its own format in its `_readme` field. Towns appended to the end of the last country are picked up by an existing save; changing or reordering other towns starts a new game. Towns with `x`/`y` sit where you put them (travel times follow
the distances); towns without are scattered at random, clustered by country.

## One train at a time
You drive a single train - everything you type applies to it, and there is no automation. Trains you buy wait in the depot (at Swine Town; a
world file can move it with `start.depot`). Drive your train back to the depot and `train <n>` to swap: the old train is stored, and its
trailers go back to your pool for the next one.

## Trailers
Every cargo rides in its own kind of trailer (grain wagon, hopper, tank wagon...). You start with 5 of one kind; a train can pull
only so many (10 for the starting shunter). Buy more with `buytrailer` (each one you own makes the next dearer), then `fit`, `swap` or `detach`
them between trains and types - free, but only while the train is at a station (your spare trailers are available at every station). Trailer types and prices are in the world file (`wagons`).

## Passengers
People wait at stations, each wanting to go to one particular station, and there are far more of them at rush hour (real-world
clock) than at 3am. `passengers` shows who is waiting and the fare; buy `Passenger Coach`es, `fit` them, `board` a destination and drive
there - passengers only get off, and only pay, at their own stop.
The Commuter Tank, Ankh-Morpork Flyer and Grand Trunk Express are passenger-only trains.

## Weather
Every country has its own weather, drawn from its climate (`data/weather.json`). Almost all of it is harmless to trains: only deep snow and
violent storms slow them, and trains on the road slow down or recover as the weather where they are changes. `weather` shows every country.

## Carriage works
Every country has a carriage works and its own unique carriage - bigger than a regular trailer (more units or seats), and each one adds
a speed bonus (they stack) while your train is in its home country. Visit a works (`works`) for a quote: a bill of industrial and
commercial materials worth about ten regular trailers, fixed until the carriage is finished. `deliver` hands over what your train carries.
Unique carriages show purple in the menus, and gold while your train is in their home country.

## Wear and repairs
Trains wear out with distance (more when heavily loaded or in rough weather). You never see numbers: `listen` and the odd line while you drive
say how the engine, wheels, brakes and couplings sound, and the worse they are the worse they sound. Badly worn parts slow the train a
little (never below 65% of its speed), and a station workshop (`repair`) mends them for money. Trains never break down, repairs are
always optional, and the workshop never takes more than 80% of your cash - wear can't leave you stranded.

## The rail network
Stations are joined by track, shown as dots on `map`. `go <station>` finds the shortest route and runs your train along it, leg by leg,
through every station on the way (it only halts to let passengers off at their own stop; `go <station> stopping` halts at every one, and
`go` alone carries on). `route <station>` shows the legs and the time. Travel times and passenger fares follow the track, not the crow.
The track comes from the world file (`links`) plus a generated network (`auto_links`).

## Staff
Five jobs: a mechanic (less wear, cheaper repairs), a driver (a little faster, less hurt by severe weather), an engineer (more trailers, cheaper trailers), an
accountant (cheaper cargo, better fares, and the `ledger`) and a clacks operator (fresher reports on far-off markets). The driver and engineer also change what
you are told: see *What you're told* below.

There are **no wages**. Staff are found on the **hiring boards** at the depot and at every hub (a station with at least four lines, so the set grows as you build
track): stop your train there and `staff` shows who is looking for work. Each board has a few candidates, each with a random job, species and level (mostly
level 1, rarely 5), who stay for some hours and are replaced as they move on. You pay a one-off fee that rises steeply with their level, from $2,000 for a level-1
mechanic to many tens of thousands for a level-5 specialist: `hire <n>` takes one on for a vacant job and `replace <n>` swaps them for whoever you already have in it
(no refund on the old one; `dismiss <role>` lets someone go). They level up with the kilometres you run together, and each level takes far longer than the last
(7,500, 30,000, 75,000 and 175,000 km), so buying an experienced person is the quick way to a high level. Every name is used once in a game, and never again.
Fees, thresholds, odds and the names are in `data/staff.json`.

Your staff are characters. Each now and then does something of their own (a mechanic talking to the wheels, a driver with a lucky pebble), and what they do depends
on who they are: new starters fumble, veterans of level 4 and up are legends, and a troll is a different sort of crew member from a gnome. Rarely, two of them have
a short conversation, about what is really going on: a strike or a drought in the news, a rival's big haul, a new line, the weather where your train is, a festival
or the season, low fuel, being held up behind a goods train, or a new face on the team. Some only happen between particular jobs. `flavour off` silences all of it.
The conversations are in `data/crewtalk.json` and the individual lines in `data/staff.json`.

## Seasons and festivals
The Disc has two of each season a year (the sun passes over each side in turn), so the real year is cut into eight seasons of 365/8 days
counted from 1 January. The season and festival come straight from today's date, so they are always right, even after months away.
Seasons tilt the weather (deep snow comes in winter), harvests, what people want to buy and how many travel. Fixed-date festivals
(Fools' Day, Blossom Week, Midsummer Fair, The Regatta, Harvest Festival, Soul Cake Tuesday, Frost Market, Hogswatch) are forecast a few days
ahead; now and then a town fills with crowds too. `calendar` shows it all (`IRON_RAILS_DATE=2026-12-24` previews another date).
Everything is in `data/seasons.json`.

## Information: the clacks
You only see a station's market live while your train stands in it. Everywhere else you have the last *report*: the start-of-game survey, what
you saw as you left, a message you paid for (`clacks <station>`), or regular updates from a hired clacks operator (towers within reach, fresher
at higher levels). Reports show their age, so a distant price may have moved by the time you get there.

## Names, liveries and other trains
`name <name>` fits a name plate to your active train (any station; `name clear` takes it off) and `livery` lists the paint on offer. Repainting is
done at the depot's paint shed and is cosmetic: the colour follows the train's name through the status lines, messages and the crowd's remarks.
Some liveries have to be earned (kilometres run by that train, or your total takings); the festival ones are sold only while the festival is on, and
are yours to keep. `train <n>` also takes a train's name. The paint is in `data/liveries.json`.

You are not alone on the line. Other companies' trains (`rivals` in the world file) run all the time, and what they carry is real: a freight train
takes cargo off a stockpile when it leaves and delivers it when it arrives (knocking the price down there and feeding the industry that uses it), and a
commuter train takes some of the people waiting at a station. They favour the area around your train. You hear about one only when you can see it:
standing in the station as it leaves or arrives, or on the same stretch of track as it, and never more than once every few minutes. The wording is in
`data/traffic.json`, and `flavour off` hides it (the stock still moves). A station is left alone for half an hour after a train has loaded there.

## Contracts
`contracts` shows the board: orders from towns, each for a quantity of some cargo at a price well above what the town pays now, with a bonus for
finishing the job. Every order names a producer you can really reach. `contract accept <n>` takes it, and only then is the deadline set, from the real
route time of your own train from where it stands, with generous slack and room for several trips if the order is bigger than one load. Buy the cargo
anywhere, take it to the town and `contract deliver`: each unit is paid as it arrives, the bonus with the last. You can run three at once.

A contract that runs out costs you only standing with that country (never a fine, and you keep what you were already paid); giving one up before
you've delivered anything costs nothing. Finished contracts build standing (Stranger, Known, Trusted, Valued, Honoured), and a better standing in a
country means bigger, better-paid orders from it. Ordinary orders favour cargo your trailers can carry. Once you're earning, a lucrative one turns up now
and then: a named customer (Lord Vetinari, Nanny Ogg, Dick Simnel...) wanting a much bigger load for a much better price, announced in the news and
open for longer. Wording and patrons are in `data/contracts.json`.

## Track building
New lines and shortcuts are built one at a time, and they are meant to be expensive. `track <a> to <b>` gives a quote for a direct line between two
stations: the land rights (cash, dearer in richer countries, with a survey fee, and more again across a border), a bill of cargo for the track bed,
bridges, tunnels (shored up where the ground is hilly) and sidings and signals at both ends, and how much shorter the journey would become. A line has to
be 30-700 km long and save at least 12% on the route you already have. `track build <a> to <b>` pays for the land and opens a site (up to three at a time;
you must keep a little cash back). Carry the materials to either end and `track deliver` them; when the last arrives the navvies take a while to finish, and
then the line joins the network for good: your trains, the other companies' trains, passengers and contracts all follow it, and it shows on the `map`.
The same two towns always get the same bridges and tunnels. A big shortcut can cost well over a hundred thousand and thousands of units of cargo, and the
ones that save the most are the ones that cut out the longest detours. Prices, quantities and build times are in `data/track.json`.

## Held up, and line upgrades
Lines are not empty. Slower trains run on them and trains come the other way, and on busy single track they hold you up: you wait in a loop for an
oncoming train, or get stuck behind a slower one until you can pass. It happens more on busy lines (the hubs), at rush hour, and the faster your locomotive
the more it costs, since a fast train catches more traffic and loses more speed behind it. A slow locomotive is never held up by a slow train. Every hold-up
is logged against its line. The ETA you are shown while held up already includes the time the hold will cost, and a bold green "under way again" message with the
new ETA tells you the moment you are moving.

Every line has a **grade**, its speed limit (Light railway 120, Main line 170, Express line 230, High-speed line none), and a **capacity** (single track,
passing loops, loops and clacks signals, double track). Slow trains never notice the limit, but your faster locomotives are held to it, and a Maglev on a
Light railway runs at under half speed. Better capacity makes hold-ups shorter and rarer, and a second track removes them. `track lines` shows where you've
been held up most; `track line <a> to <b>` shows a line and what its next upgrades would cost; `track upgrade <a> to <b> grade` or `... capacity` buys the
next step. An upgrade is a site just like a new line (land in cash, a bill of cargo to deliver, time to build), only cheaper, and each step needs the one
before it. `route` marks any line with a limit that holds your train back. Journey times and contract deadlines use the line limits too. Everything is in
`data/lines.json`: limits, bills, how often trains meet, how long holds last.

## Fuel
Steam locomotives burn coal and the rest burn diesel. Each model has a tank and a burn rate (`data/fuel.json`): more with a heavy load, in rough weather and with a
worn engine, so a good mechanic saves fuel too. When a stretch begins and the tank won't do for it, the train tops up by itself at the local price (a stop of a
few minutes; `autofuel off` leaves it to you with `refuel`). You are never stranded: if you can't pay, the stationmaster lends a ration, and a train that really
runs short just crawls the rest of the stretch at a third of its speed. Burn is light (the starter train's round trip from Swine Town to Sto Kerrig uses about a tenth of its tank) and ranges are long, so topping up is occasional rather than constant. `fuel` shows
your gauge and the price here, and the market shows what coal and diesel cost at that station.

**Electrification** is the end-game. `track electrify <a> to <b>` electrifies a line (it needs at least a Main line first): trains burn no fuel on it. It is meant to
be enormous: overhead wire, copper, steel, cement and tools by the thousand units for every line, land rights, and an hour or two of building for each. Electrify
every line on the network and fuel is gone for good (no gauge, no refuelling, no more fuel stops), new lines are built electric from then on, and you are given a
livery for it.

## What you're told
Journey times and the fuel gauge are only as exact as your staff make them. With no driver, you're given rough guesses (to the nearest ten minutes, and they can be half
wrong); each level of driver narrows the error and the rounding, adds a clock time at level 4, and at level 5 quotes the time to the second. The fuel gauge is the
engineer's: a rough percentage at first (to the nearest quarter of a tank), then a finer one, then the range left in km, and at level 5 the fuel to the kilometre.
A guess is wrong by a fixed amount for each journey, so asking again doesn't help. Promises and facts stay exact: contract deadlines, event durations, build times.
The tables are in `data/guess.json`.

## Layout
    play.py            entry point and the prompt loop
    data/world.json    THE WORLD (Discworld): cargo, industry types, countries and towns
    data/classic_world.json   the original made-up world, with randomised positions
    data/flavour.json  little happenings, scenery, commuter scenes by time of day, named-character cameos and news rumours (flavour only) - add your own lines
    game/core/         the foundation
        config.py        settings, time-scale table, which world/save file to use, shared state
        data.py          loads the world file; train models live here (with their trailer limits)
        ui.py            colours, formatting, printing from the clock thread
    game/runtime/      running the game
        state.py         new game, save, load
        engine.py        the simulation clock and background ticker
    game/fleet/        your trains
        trains.py        buying/selling cargo, trailers, travel
        liveries.py      names and paint
        fuel.py          coal and diesel: tanks, burn, topping up, the gauge, electrified track (data/fuel.json)
        repairs.py       wear, the sounds a worn train makes, and workshop repairs
        works.py         carriage works: quotes, deliveries and the unique carriages
    game/world/        the Disc itself
        world.py         map positions, distances, travel times, name lookups
        rails.py         the track: links, shortest routes, journey times
        grades.py        a line's grade (speed limit) and capacity, and the arithmetic
        congestion.py    getting held up behind or waiting for other trains; delays per line
        weather.py       each country's weather and the extreme kinds that slow trains
        seasons.py       the eight seasons, festivals and local crowds (data/seasons.json)
    game/economy/      money and people
        market.py        prices, stockpiles, country economies, how events change prices
        passengers.py    waiting passengers, rush hours, boarding, fares
        clacks.py        what you know about far-off prices: reports, clacks messages, the operator
        guess.py         journey-time guesses and fuel-gauge readings, sharper with better staff (data/guess.json)
        staff.py         the hiring boards, fees, unique names, five levels and perks (data/staff.json)
        contracts.py     orders from towns and the rare lucrative ones: offers, deadlines, delivery, standing
        building.py      new lines: quotes, land rights, materials, construction
    game/life/         things that happen around you
        events.py        news, random world events and national events
        crewtalk.py      rare conversations between your staff about what is going on (data/crewtalk.json)
        flavour.py       picks when trains notice something (no effect on the game)
        traffic.py       other companies' trains, and the stock they really move
    game/commands/     everything you can type, one file per topic
        __init__.py      the command table (CMDS)
        info.py          status, map, stations, countries, industries, calendar, weather, news
        trade.py         market, cargo, buy, sell, unload, clacks
        travel.py        go, route, passengers, board
        fleet.py         trains, trailers, shop, names, paint, repairs, carriage works
        contracts.py     the contract board, accept, deliver, abandon
        track.py         track quote, build, deliver, cancel
        crew.py          staff, hire, replace, dismiss, ledger
        settings.py      speed, updates, news/flavour switches, colour, reset
        help.py          help text and intro
        common.py        helpers several commands share
