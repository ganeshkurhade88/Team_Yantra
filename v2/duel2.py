import argparse
import collections
import json
from pathlib import Path
import random
import select
import subprocess
import sys
import time
import uuid
import webbrowser

ROOT = Path(__file__).resolve().parent
HOME = [(0, 4), (8, 4)]
CENTER = (4, 4)
DIR = [(0, -1), (1, 0), (0, 1), (-1, 0)]
COST = dict(front=1, sides=1, compass=1, odom=1, scan=2)
# VARIANT: the token sits at one of a few candidate cells (default list below).
# Blue's token is at T, Orange's token is at the mirror cell (8-x, 8-y), so the duel stays fair.
CANDS = [(4, 4), (2, 2), (2, 6), (4, 1), (4, 7)]


def mirror(p):
    return 8 - p[0], 8 - p[1]


def pick_token(floor, seed, cands, forced=None):
    if forced is not None:
        if forced not in floor:
            raise SystemExit("token cell %s is a wall in this maze (seed %d)" % (forced, seed))
        return forced
    ok = [c for c in cands if c in floor]
    return random.Random(seed).choice(ok)   # seed here is the TOKEN seed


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
        for x in range(5):
            for y in range(9):
                if rng.random() > 0.32:
                    floor.update([(x, y), (8-x, 8-y)])
        floor.update(HOME + [CENTER, (1, 4), (7, 4)])
        dist = distances(floor, CENTER)
        if len(dist) == len(floor) and 6 <= dist[HOME[0]] <= 12:
            return floor


class Arena:
    def __init__(self, seed, token=CENTER):
        self.floor = maze(seed)
        self.tokens = [token, mirror(token)]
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
                      compass=self.heading[i], odom=[x-HOME[i][0], y-4],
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
            self.token[i] |= dest[i] == self.tokens[i]
        self.pos = dest
        self.turn += 1

    def rank(self, i):
        goal = HOME[i] if self.token[i] else self.tokens[i]
        return (self.token[i], -distances(self.floor, goal)[self.pos[i]])

    def snapshot(self):
        return dict(pos=self.pos.copy(), heading=self.heading.copy(),
                    token=self.token.copy(), blocked=self.blocked.copy())


class Player:
    def __init__(self, path, node):
        self.node = node
        args = [sys.executable, "-u", str(ROOT / "worker.py"), path]
        if node:
            prefix = "match_" + uuid.uuid4().hex[:10]
            args.append(prefix)
            self.pub = node.create_publisher(String, "/" + prefix + "/sense", 10)
            self.sub = node.create_subscription(String, "/" + prefix + "/action", self.receive, 10)
        self.proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def receive(self, msg):
        index, action = json.loads(msg.data)
        if index == self.index:
            self.answer = action

    def ask(self, data):
        timeout = (10 if self.node else 2) if data is None else 0.25
        if not self.node:
            self.proc.stdin.write(json.dumps(data) + "\n")
            self.proc.stdin.flush()
            if select.select([self.proc.stdout], [], [], timeout)[0]:
                return json.loads(self.proc.stdout.readline())
        else:
            self.index = -1 if data is None else data["turn"]
            self.answer = None
            msg = String(data=json.dumps([self.index, data]))
            end = time.monotonic() + timeout
            while time.monotonic() < end and self.proc.poll() is None:
                self.pub.publish(msg)
                rclpy.spin_once(self.node, timeout_sec=0.04)
                if self.answer is not None:
                    return self.answer
        raise TimeoutError("No response from " + self.proc.args[3])


def run(args, players):
    sensors = []
    for p in players:
        keys = p.ask(None)
        if (not isinstance(keys, list) or len(keys) != len(set(keys))
                or sum(COST.get(k, 99) for k in keys) > 3):
            raise ValueError("Invalid sensors in " + p.proc.args[3])
        sensors.append(keys)
    token_seed = args.token_seed
    if token_seed is None:                      # fresh random token every run
        token_seed = random.SystemRandom().randrange(10**6)
    token = pick_token(maze(args.seed), token_seed, CANDS, args.token)
    arena = Arena(args.seed, token)
    print("token cells (blue, orange):", arena.tokens, "| repeat this run with --token-seed", token_seed, flush=True)
    frames = [arena.snapshot()]
    for turn in range(240):
        actions = [p.ask(arena.sense(i, sensors[i])) for i, p in enumerate(players)]
        if any(a not in ("F", "L", "R", "W") for a in actions):
            raise ValueError(f"Bad action at turn {turn}: {actions}")
        arena.advance(actions)
        frames.append(arena.snapshot())
        if any(arena.token[i] and arena.pos[i] == HOME[i] for i in range(2)):
            break
    ranks = [arena.rank(i) for i in range(2)]
    result = "Draw" if ranks[0] == ranks[1] else ("Blue wins" if ranks[0] > ranks[1] else "Orange wins")
    data = dict(floor=list(arena.floor), frames=frames, tokens=arena.tokens,
                marks=sorted(set(CANDS) | {mirror(c) for c in CANDS}), result=result, seed=args.seed,
                names=[Path(f).stem for f in (args.blue, args.orange)], sensors=sensors)
    output = Path(args.out).resolve()
    payload = json.dumps(data).replace("<", r"\u003c")
    output.write_text((ROOT/"arena2.html").read_text().replace("MATCH_DATA", payload))
    print(output, flush=True)
    if args.headless:
        print(result, arena.turn, ranks)
    else:
        webbrowser.open(output.as_uri())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("blue", nargs="?", default="team.py")
    parser.add_argument("orange", nargs="?", default="team.py")
    parser.add_argument("--seed", type=int, default=9)
    parser.add_argument("--out", default="replay.html")
    parser.add_argument("--token", default=None, help="Blue token cell as x,y, e.g. 2,6 (Orange gets the mirror). Default: a NEW random candidate every run")
    parser.add_argument("--token-seed", type=int, default=None, help="repeat a previous random token choice (printed after every run)")
    parser.add_argument("--cands", default=None, help="candidate cells, e.g. 4,4:2,2:2,6 (the bot must use the same list)")
    parser.add_argument("--ros", action="store_true")
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()
    if args.cands:
        CANDS[:] = [tuple(map(int, c.split(","))) for c in args.cands.split(":")]
    if args.token:
        args.token = tuple(map(int, args.token.split(",")))
    node = None
    players = []
    if args.ros:
        import rclpy
        from std_msgs.msg import String
        rclpy.init(args=[])
        node = rclpy.create_node("maze_referee")
    try:
        for file in (args.blue, args.orange):
            players.append(Player(file, node))
        run(args, players)
    finally:
        for p in players:
            p.proc.kill()
            p.proc.wait()
        if node:
            node.destroy_node()
            rclpy.shutdown()
