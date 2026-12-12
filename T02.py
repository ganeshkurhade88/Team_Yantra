# Team ID: T02
# Five members and their contributions
# 1. Member 1 - Sensor strategy and rotational symmetry mapping
# 2. Member 2 - Turn-aware state-space Dijkstra pathfinding
# 3. Member 3 - Opponent detection and clash/deadlock resolution
# 4. Member 4 - Solo qualifier testing and parameter tuning
# 5. Member 5 - Practice duel validation and replay analysis
"""Works on any N x N maze without being told N.

Coordinates are relative to our own start: x = forward from the start, y = right.
Assumption: the token is straight ahead of the start on the same row (the centre).
"""
import heapq

SENSORS = ["scan", "odom"]
memory = {}

HINT = 4              # token distance tried first (4 = the 9x9 arena)
USE_SYMMETRY = True   # guess unseen cells from their rotated twin
DIRS = ((1, 0), (0, 1), (-1, 0), (0, -1))  # forward, right, back, left


def _init(s):
    memory.clear()
    memory.update(flip=1 if s.get("start", 1) == 1 else -1, h=0, last="W",
                  floor={(0, 0)}, wall=set(), seen=set(), avoid={},
                  mid=HINT, confirmed=False, blocks=0,
                  xmax=HINT, ymin=0, ymax=0)


def _note(cell, is_floor):
    x, y = cell
    if x < 0:
        return
    if is_floor:
        memory["floor"].add(cell)
        memory["wall"].discard(cell)
    elif cell not in memory["floor"]:
        memory["wall"].add(cell)
    else:
        return
    memory["xmax"] = max(memory["xmax"], x)
    memory["ymin"] = min(memory["ymin"], y)
    memory["ymax"] = max(memory["ymax"], y)


def _status(cell, guess):
    """True = open, False = wall, None = unknown."""
    if cell in memory["floor"]:
        return True
    if cell in memory["wall"]:
        return False
    mid = memory["mid"]
    if guess and USE_SYMMETRY and mid is not None:
        twin = (2 * mid - cell[0], -cell[1])
        if twin[0] < 0 or twin in memory["wall"]:
            return False
        if twin in memory["floor"]:
            return True
    return None


def _update(s):
    if s["turn"] == 0 or "floor" not in memory:
        _init(s)
    elif memory["last"] in ("L", "R"):
        memory["h"] = (memory["h"] + (1 if memory["last"] == "R" else -1)) % 4
    pos = (s["odom"][0] * memory["flip"], s["odom"][1] * memory["flip"])
    h = memory["h"]
    memory["seen"].add(pos)
    _note(pos, True)
    memory["avoid"] = {c: t - 1 for c, t in memory["avoid"].items() if t > 1}

    for turn, clear in zip((-1, 0, 1), s["scan"]):
        dx, dy = DIRS[(h + turn) % 4]
        for k in range(1, clear + 1):
            _note((pos[0] + dx * k, pos[1] + dy * k), True)
        if clear < 3:
            _note((pos[0] + dx * (clear + 1), pos[1] + dy * (clear + 1)), False)

    if s["blocked"]:
        memory["blocks"] += 1
        ahead = (pos[0] + DIRS[h][0], pos[1] + DIRS[h][1])
        if ahead in memory["floor"]:
            memory["avoid"][ahead] = 3      # the other robot
        else:
            _note(ahead, False)
    else:
        memory["blocks"] = 0

    # Is the guessed centre still possible?
    if s["token"] and not memory["confirmed"]:
        # Pickup happened on the previous move: that cell is the centre.
        memory.update(mid=memory["prev"][0], confirmed=True)
    elif not memory["confirmed"] and memory["mid"] is not None:
        mid = memory["mid"]
        wrong = (mid, 0) in memory["seen"] or (mid, 0) in memory["wall"]
        wrong = wrong or any((2 * mid - x, -y) in memory["floor"] for x, y in memory["wall"]
                             if (x, y) != ahead_of(pos, h))
        if wrong:
            memory["mid"] = None
    memory["prev"] = pos
    return pos, h


def ahead_of(pos, h):
    return pos[0] + DIRS[h][0], pos[1] + DIRS[h][1]


def _plan(pos, heading, has_token, guess):
    """Dijkstra over (cell, heading, token). Every move and turn costs one.

    If the centre is guessed, plan there AND back as one trip. Otherwise head
    for the nearest unchecked cell on the start row.
    """
    mid, seen = memory["mid"], memory["seen"]
    xmax, ymin, ymax = memory["xmax"] + 2, memory["ymin"] - 2, memory["ymax"] + 2
    start = (pos, heading, has_token)
    dist, first = {start: 0.0}, {}
    queue = [(0.0, -pos[0], -pos[1], (heading + 3) % 4, has_token, pos, heading)]
    cells, bonus = {}, {}

    def status(cell):
        if cell not in cells:
            cells[cell] = _status(cell, guess)
        return cells[cell]

    while queue:
        cost, _, _, _, tok, cell, h = heapq.heappop(queue)
        state = (cell, h, tok)
        if cost > dist[state]:
            continue
        if state in first:
            if tok and cell == (0, 0):
                return first[state]
            if not tok and mid is None and cell[1] == 0 and cell[0] > 0 and cell not in seen:
                return first[state]
        moves = [("L", cell, (h - 1) % 4, tok, 1.0001), ("R", cell, (h + 1) % 4, tok, 1.0001)]
        nxt = ahead_of(cell, h)
        if 0 <= nxt[0] <= xmax and ymin <= nxt[1] <= ymax and status(nxt) is not False:
            step = 1.0
            if status(nxt) is None:
                step += 0.65 if tok else 0.22
            if nxt in memory["avoid"]:
                step += 10.0 * (1 + memory["blocks"])
            if nxt not in bonus:
                bonus[nxt] = sum(status((nxt[0] + dx, nxt[1] + dy)) is None for dx, dy in DIRS)
            step += 0.0002 * (4 - bonus[nxt])
            moves.append(("F", nxt, h, tok or nxt == (mid, 0), step))
        for action, ncell, nh, ntok, step in moves:
            nstate = (ncell, nh, ntok)
            ncost = cost + step
            if ncost < dist.get(nstate, 1e9):
                dist[nstate] = ncost
                first[nstate] = first.get(state, action)
                heapq.heappush(queue, (ncost, -ncell[0], -ncell[1], (nh + 3) % 4, ntok, ncell, nh))
    return None


def decide(s):
    pos, h = _update(s)
    action = _plan(pos, h, s["token"], True) or _plan(pos, h, s["token"], False)
    if action is None:
        # A wall was probably the other robot: forget walls and look again.
        memory["wall"].clear()
        memory["mid"] = memory["mid"] if memory["confirmed"] else None
        action = _plan(pos, h, s["token"], False) or "R"
    if s["blocked"] and action == "F":
        if (s["turn"] + (memory["flip"] > 0) + memory["blocks"]) % 2:
            action = "W"
    memory["last"] = action
    return action
