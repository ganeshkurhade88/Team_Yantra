import collections, random
HOME = [(0, 13), (26, 13)]
CENTER = (13, 13)
DIR = [(0, -1), (1, 0), (0, 1), (-1, 0)]
COST = dict(front=1, sides=1, compass=1, odom=1, scan=2)


def step(p, d):
    dx, dy = DIR[d % 4]
    return p[0] + dx, p[1] + dy


def distances(floor, target):
    dist = {target: 0}
    queue = collections.deque([target])
    while queue:
        p = queue.popleft()
        for d in range(4):
            q = step(p, d)
            if q in floor and q not in dist:
                dist[q] = dist[p] + 1
                queue.append(q)
    return dist


def maze(seed):
    rng = random.Random(seed)
    while True:
        floor = set()
        for x in range(14):
            for y in range(27):
                if rng.random() > 0.32:
                    floor.update([(x, y), (26-x, 26-y)])
        floor.update(HOME + [CENTER, (1, 13), (25, 13)])
        dist = distances(floor, CENTER)
        # Keep the centre component only. A half-turn preserves this component.
        if len(dist) >= 350 and 15 <= dist.get(HOME[0], 0) <= 35:
            return set(dist)


class Arena:
    def __init__(self, seed):
        self.floor = maze(seed)
        self.pos = HOME.copy()
        self.heading = [1, 3]
        self.token = [False, False]
        self.blocked = [False, False]
        self.turn = 0

    def sense(self, i, sensors):
        x, y = self.pos[i]
        def beam(offset):
            p = self.pos[i]
            for clear in range(3):
                p = step(p, self.heading[i] + offset)
                if p not in self.floor or (p == self.pos[1-i] and p != CENTER):
                    return clear
            return 3
        left, front, right = [beam(d) for d in (-1, 0, 1)]
        values = dict(front=front, sides=[left > 0, right > 0],
                      compass=self.heading[i], odom=[x-HOME[i][0], y-13],
                      scan=[left, front, right])
        data = {k: values[k] for k in sensors}
        data.update(turn=self.turn, token=self.token[i], blocked=self.blocked[i])
        if self.turn == 0:
            data["start"] = self.heading[i]
        return data

    def advance(self, actions):
        dest = self.pos.copy()
        for i, action in enumerate(actions):
            if action == "F":
                q = step(self.pos[i], self.heading[i])
                if q in self.floor:
                    dest[i] = q
            elif action in ("L", "R"):
                self.heading[i] = (self.heading[i] + (1 if action == "R" else -1)) % 4
        clash = dest[0] == dest[1] and dest[0] != CENTER
        if clash or dest == self.pos[::-1]:
            dest = self.pos.copy()
        for i in range(2):
            self.blocked[i] = actions[i] == "F" and dest[i] == self.pos[i]
            self.token[i] |= dest[i] == CENTER
        self.pos = dest
        self.turn += 1

    def rank(self, i):
        goal = HOME[i] if self.token[i] else CENTER
        return (self.token[i], -distances(self.floor, goal)[self.pos[i]])

    def snapshot(self):
        return dict(pos=self.pos.copy(), heading=self.heading.copy(),
                    token=self.token.copy(), blocked=self.blocked.copy())


