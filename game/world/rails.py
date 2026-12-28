"""The rail network: which stations are joined by track, the shortest route between two stations, and how long it takes.

Links come from the world file ("links": [["Town A", "Town B"], ...]) and, unless it says "auto_links": false, are drawn
from the map: a minimum spanning tree (everything connected by the shortest possible track), each station's two nearest
neighbours (so there are loops, not just branches), and trunk lines from every country to its two nearest neighbouring
countries. A train runs along the track, leg by leg, through every station on the way."""
import heapq

from .grades import leg_speed
from ..core.data import AUTO_LINKS, COUNTRIES, LINKS, MODELS, START_PAIR, STATIONS
from .world import dist

_cache = {"key": None, "adj": None}


def make_links(st):
    """The track: a sorted list of (station, station) pairs."""
    n = len(st["markets"]); edges = {tuple(sorted(p)) for p in LINKS if max(p) < n}
    if START_PAIR: edges.add(tuple(sorted(START_PAIR)))          # the quick-start route is always a direct line
    if AUTO_LINKS:
        parent = list(range(n))

        def root(x):
            while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
            return x
        for d, i, j in sorted((dist(st, i, j), i, j) for i in range(n) for j in range(i + 1, n)):
            if root(i) != root(j): parent[root(i)] = root(j); edges.add((i, j))
        for i in range(n):
            for j in sorted((j for j in range(n) if j != i), key=lambda j: dist(st, i, j))[:2]:
                if dist(st, i, j) <= 300: edges.add(tuple(sorted((i, j))))
        members = [[i for i in range(n) if STATIONS[i][5] == ci] for ci in range(len(COUNTRIES))]
        for a in range(len(COUNTRIES)):
            near = sorted((min((dist(st, i, j), i, j) for i in members[a] for j in members[b]), b)
                          for b in range(len(COUNTRIES)) if b != a and members[a] and members[b])[:2]
            for (d, i, j), _ in near: edges.add(tuple(sorted((i, j))))
    return sorted(edges)


def adjacency(st):
    """station -> [(neighbour, km)]"""
    key = (id(st["links"]), len(st["links"]), id(st["markets"]))
    if _cache["key"] != key:
        adj = {i: [] for i in range(len(st["markets"]))}
        for i, j in st["links"]:
            d = dist(st, i, j); adj[i].append((j, d)); adj[j].append((i, d))
        _cache["key"], _cache["adj"] = key, adj
    return _cache["adj"]


def path(st, a, b):
    """The shortest way by rail from station a to station b: a list of stations (a first, b last), or None if no track joins them."""
    adj = adjacency(st); best = {a: 0.0}; prev = {}; heap = [(0.0, a)]
    while heap:
        d, i = heapq.heappop(heap)
        if i == b: break
        if d > best.get(i, 1e18): continue
        for j, w in adj[i]:
            if d + w < best.get(j, 1e18): best[j] = d + w; prev[j] = i; heapq.heappush(heap, (d + w, j))
    if b not in best: return None
    out = [b]
    while out[-1] != a: out.append(prev[out[-1]])
    return out[::-1]


def rail_dist(st, a, b):
    """Kilometres of track between two stations (the straight line if nothing joins them)."""
    p = path(st, a, b)
    return sum(dist(st, x, y) for x, y in zip(p, p[1:])) if p else dist(st, a, b)


def route_time(st, model, a, b):
    """Game seconds a train of this model needs for the trip at normal speed: 3 minutes to get going, then the track."""
    p = path(st, a, b)
    if not p: return float("inf")
    return 180 + sum(dist(st, x, y) * 180 / leg_speed(st, MODELS[model][1], x, y) for x, y in zip(p, p[1:]))
