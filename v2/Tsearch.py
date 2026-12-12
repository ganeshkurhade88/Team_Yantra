# Team ID: Tsearch  (VARIANT bot: token hidden at one of CANDIDATES)
# Five members and their contributions
# 1.
# 2.
# 3.
# 4.
# 5.
#
# Strategy: blind-maze navigation with the free-space assumption.
# Unknown cells are assumed open. Every turn we update our map from the sensors,
# run Dijkstra over (cell, heading) states (turns cost 1, like moves) toward the
# current goal, and take the first action of the best path.

import heapq
import itertools
import collections

SENSORS = ["scan", "odom"]   # 2 + 1 = 3 points. "odom" gives exact position.

# ---- switches (benchmark / confirm with organizers before changing) ---------
USE_SYMMETRY = False        # Mirror every learned cell through (8-x, 8-y).
                            # Layouts are documented as rotationally symmetric,
                            # but ask organizers whether this counts as "map access".
RETURN_KNOWN_ONLY = True    # After pickup, prefer a route over cells we have SEEN open.
UNKNOWN_PENALTY = -0.01     # Tie-break only: negative = slightly prefer unknown cells on equal-length paths (benchmarked best).
# -----------------------------------------------------------------------------

N = 9
DIR = [(0, -1), (1, 0), (0, 1), (-1, 0)]   # N, E, S, W
CENTER = (4, 4)
# Candidate token cells from Blue's point of view. Orange's are the mirror cells.
# Must match the --cands list given to duel2.py.
CANDIDATES = [(4, 4), (2, 2), (2, 6), (4, 1), (4, 7)]

memory = {}


def _step(p, d):
    dx, dy = DIR[d % 4]
    return (p[0] + dx, p[1] + dy)


def _inb(c):
    return 0 <= c[0] < N and 0 <= c[1] < N


def _mirror(c):
    return (N - 1 - c[0], N - 1 - c[1])


def _mark_open(c):
    m = memory
    cells = [c, _mirror(c)] if USE_SYMMETRY else [c]
    for q in cells:
        if _inb(q):
            m["open"].add(q)
            m["soft"].discard(q)


def _mark_soft(c):
    # Scan stopped here: a wall, the edge, or the opponent. A cell already seen
    # open is never downgraded (it may just be the opponent standing there).
    m = memory
    cells = [c, _mirror(c)] if USE_SYMMETRY else [c]
    for q in cells:
        if _inb(q) and q not in m["open"] and q not in m["hard"]:
            m["soft"].add(q)


def _mark_hard(c):
    m = memory
    cells = [c, _mirror(c)] if USE_SYMMETRY else [c]
    for q in cells:
        if _inb(q):
            m["hard"].add(q)
            m["soft"].discard(q)
            m["open"].discard(q)


def _init(s):
    m = memory
    h = s["start"]
    m["h"] = h
    m["home"] = (0, 4) if h == 1 else (8, 4)
    m["pos"] = m["home"]
    m["open"] = set()
    m["soft"] = set()
    m["hard"] = set()
    m["avoid"] = {}      # cell -> last turn it should be avoided (opponent in the way)
    m["last"] = None
    m["bumps"] = 0
    _mark_open(m["home"])
    m["cands"] = [c if h == 1 else _mirror(c) for c in CANDIDATES]
    m["visited"] = set()


def _update(s):
    m = memory
    turn = s["turn"]
    last = m["last"]
    h = m["h"]
    pos = m["pos"]
    if last == "L":
        h = (h - 1) % 4
    elif last == "R":
        h = (h + 1) % 4
    elif last == "F":
        target = _step(pos, h)
        if s["blocked"]:
            m["bumps"] += 1
            if target in m["open"]:
                m["avoid"][target] = turn + 1      # opponent, not a wall
            else:
                _mark_hard(target)                 # a real wall
        else:
            m["bumps"] = 0
            pos = target
            _mark_open(pos)
    if "odom" in s:
        pos = (m["home"][0] + s["odom"][0], m["home"][1] + s["odom"][1])
    m["h"], m["pos"] = h, pos
    _mark_open(pos)

    # Read the scan beams: cells passed are open, the stop cell is an obstacle.
    if "scan" in s:
        for off, d in zip((-1, 0, 1), s["scan"]):
            c = pos
            for _ in range(d):
                c = _step(c, h + off)
                _mark_open(c)
            if d < 3:
                _mark_soft(_step(c, h + off))


def _plan(start, goal, blocked, known_only, open_cells):
    """Dijkstra over (x, y, heading). Returns first action or None."""
    (sx, sy), sh = start
    best = {(sx, sy, sh): 0.0}
    heap = [(0.0, 0, sx, sy, sh, None)]
    tick = 0
    while heap:
        cost, _, x, y, h, first = heapq.heappop(heap)
        if best.get((x, y, h), 1e9) < cost:
            continue
        if (x, y) == goal:
            return first
        # forward
        nc = (x + DIR[h][0], y + DIR[h][1])
        if _inb(nc) and nc not in blocked:
            known = nc in open_cells
            if known or not known_only:
                nxt = cost + 1.0 + (0.0 if known else UNKNOWN_PENALTY)
                key = (nc[0], nc[1], h)
                if nxt < best.get(key, 1e9):
                    best[key] = nxt
                    tick += 1
                    heapq.heappush(heap, (nxt, tick, nc[0], nc[1], h, first or "F"))
        # turns
        for act, nh in (("L", (h - 1) % 4), ("R", (h + 1) % 4)):
            nxt = cost + 1.0
            key = (x, y, nh)
            if nxt < best.get(key, 1e9):
                best[key] = nxt
                tick += 1
                heapq.heappush(heap, (nxt, tick, x, y, nh, first or act))
    return None


def _bfs(src, blocked):
    dist = {src: 0}
    q = collections.deque([src])
    while q:
        p = q.popleft()
        for d in range(4):
            c = _step(p, d)
            if _inb(c) and c not in blocked and c not in dist:
                dist[c] = dist[p] + 1
                q.append(c)
    return dist


def _choose_target(pos, blocked):
    """Pick which unvisited candidate to head for next.
    Token is equally likely at any unvisited candidate, so choose the visiting
    order that minimises the EXPECTED length of (search + walk home)."""
    m = memory
    home = m["home"]
    live = [c for c in m["cands"] if c not in m["visited"] and c not in m["hard"]
            and (c in m["open"] or c not in m["soft"])]
    if not live:   # all remaining look like walls: be optimistic rather than stuck
        live = [c for c in m["cands"] if c not in m["visited"] and c not in m["hard"]]
    if not live:
        return None
    pts = [pos] + live + [home]
    D = {p: _bfs(p, blocked) for p in pts}
    big = 99
    def d(a, b):
        return D[a].get(b, big)
    if len(live) > 6:
        return min(live, key=lambda c: d(pos, c))
    best, best_first = None, None
    for order in itertools.permutations(live):
        cum, tot, here = 0, 0, pos
        for c in order:
            cum += d(here, c)
            tot += cum + d(c, home)
            here = c
        key = (tot, d(pos, order[0]))
        if best is None or key < best:
            best, best_first = key, order[0]
    return best_first


def decide(s):
    m = memory
    if "pos" not in m:
        _init(s)
    _update(s)
    turn = s["turn"]
    pos, h = m["pos"], m["h"]
    if not s["token"] and pos in m["cands"]:
        m["visited"].add(pos)       # we stand on it and hold no token: not here
    avoid = {c for c, t in m["avoid"].items() if t >= turn}
    hard = m["hard"]
    walls = hard | m["soft"] | avoid

    if s["token"]:
        goal = m["home"]
    else:
        goal = _choose_target(pos, walls)
        if goal is None:
            m["last"] = "W"
            return "W"
    start = (pos, h)
    attempts = []
    if s["token"] and RETURN_KNOWN_ONLY:
        attempts.append((walls, True))
    attempts.append((walls, False))
    attempts.append((hard | avoid, False))   # phantom-wall recovery
    attempts.append((hard, False))
    action = None
    for blocked, known_only in attempts:
        action = _plan(start, goal, blocked, known_only, m["open"])
        if action:
            break
    if action is None:
        action = "W"
    m["last"] = action
    return action
