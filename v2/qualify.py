"""Solo qualifiers for Pratiyogita. Run only reviewed bots in an isolated environment."""
import argparse
import csv
from pathlib import Path
from duel import Arena, CENTER, COST, HOME, Player, distances


def trial(path, seed):
    arena = Arena(seed)
    # Keep the second slot outside all reachable cells. It never moves or blocks beams.
    arena.pos[1] = (-10, -10)
    player = Player(str(path), None)
    try:
        sensors = player.ask(None)
        if (not isinstance(sensors, list) or len(sensors) != len(set(sensors))
                or sum(COST.get(k, 99) for k in sensors) > 3):
            raise ValueError("invalid sensors")
        for _ in range(240):
            action = player.ask(arena.sense(0, sensors))
            if action not in ("F", "L", "R", "W"):
                raise ValueError("invalid move")
            arena.advance([action, "W"])
            if arena.token[0] and arena.pos[0] == HOME[0]:
                return 1, 1, arena.turn, 0
        objective = HOME[0] if arena.token[0] else CENTER
        return 0, int(arena.token[0]), 240, distances(arena.floor, objective)[arena.pos[0]]
    finally:
        player.proc.kill()
        player.proc.wait()


def ranking(row):
    name, wins, tokens, turns, remaining = row[:5]
    return -wins, -tokens, turns, remaining


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--seeds", type=int, nargs=3, required=True)
    parser.add_argument("--out", default="scores.csv")
    args = parser.parse_args()
    if len(set(args.seeds)) != 3 or len({p.stem for p in args.files}) != len(args.files):
        parser.error("Use three different seeds and unique team filenames.")
    rows = []
    for path in args.files:
        try:
            results = [trial(path, seed) for seed in args.seeds]
        except Exception as error:
            print(path, "INVALID", error)
            continue
        totals = [sum(column) for column in zip(*results)]
        details = [value for result in results for value in result]
        rows.append([path.stem, *totals, *details])
    rows.sort(key=ranking)
    fields = ["finishes", "tokens", "turns", "remaining"]
    with open(args.out, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["team", *fields, *[f"{s}_{k}" for s in args.seeds for k in fields]])
        writer.writerows(rows)
    for row in rows:
        print(*row[:5])
    if len(rows) < 2:
        print("Practice results saved. See the CSV for each maze.")
    elif len(rows) > 2 and ranking(rows[1]) == ranking(rows[2]):
        print("Tie at cutoff. Run tied bots on three new seeds.")
    else:
        print("Finalists:", rows[0][0], rows[1][0])


if __name__ == "__main__":
    main()
