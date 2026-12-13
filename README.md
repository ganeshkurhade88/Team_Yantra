# Team Yantra · Pratiyogita 01 · Maze Duel

**Problem Statement:**
- A Maze with Walls and a randomly generated Token
- A robot with atmost 3 sensors from [front, left, right, scan, odom]
- The robot should pick the token and come back to the start point in minimum number of steps within a low duration of time

This is our entry (team ID **T02**) for the Maze Duel at Vihang Drone Club's Pratiyogita 01. The whole bot is a single Python file: [`T02.py`](T02.py).

## The problem

- Grid maze, robot starts on its own home cell facing east.
- Token sits on the centre cell. Step on it and you pick it up automatically. Step back on your home cell and you're done.
- Every action costs one turn: `F` forward, `L`/`R` turn 90°, `W` wait. Turns are not free, a U-turn costs two.
- 240 turns max. Fewer turns wins.
- The robot sees nothing of the map. We get at most **3 sensor points** per bot: `scan` (2 points: distance to wall on the left, front and right, capped at 3), `odom` (1 point: position from our own start), plus free flags `blocked`, `token`, `turn`.
- Practice mazes are 9×9 and 27×27, and the real layouts can differ, so no hardcoded routes. The bot isn't told the board size.

## How the bot thinks

Nothing fancy, we just refuse to waste turns.

1. **Remember everything it sees.** Every `scan` beam tells us which cells are open and where a wall stopped it. Everything goes in `memory`.
2. **Pretend unknown cells are open.** We plan straight at the centre as if the maze had no unseen walls. If a wall shows up, we just plan again. Replanning every turn means no separate "explore mode" and "go mode".
3. **Plan over (cell, heading, carrying token).** This is Dijkstra on that state space where a move and a turn both cost 1. So the bot knows a U-turn is expensive and prefers straight corridors. It plans to the centre *and back home* as one trip.
4. **Use the symmetry.** The layouts are rotationally symmetric about the centre, so a cell we've seen also tells us about its twin on the other side. The bot uses that to guess unseen cells (switch: `USE_SYMMETRY` in `T02.py`).
5. **No size assumption.** Coordinates are relative to our own start. The centre is guessed at distance `HINT = 4` (the 9×9 case) and dropped if the map proves it wrong, then the bot searches along its start row. That's how one file runs both 9×9 and 27×27.
6. **Play nice with the other robot.** A failed move into a cell we know is open means the opponent is standing there, so we route around it for a few turns. If both bots are jammed, the bots wait on alternating turns so they don't mirror each other forever.

Why not the textbook stuff? We looked at LeetCode 1778 (Shortest Path in a Hidden Grid) and 489 (Robot Room Cleaner). Both map the *whole* maze first, and 489 backs up physically, which is brutal when every turn costs. Wall-following fails because the maze has loops and the goal is in the middle. Replanning with the free-space assumption (the D\* Lite idea, without the bookkeeping) was the one that fit.

## Run it

From the repo root:

```
(cd Pratiyogita-Team && python3 practice.py ../T02.py)
```

The `( )` opens a subshell, so you end up back in the repo root afterwards. It opens the organizer's practice dashboard in the browser, press **Run both** to see the 9×9 and the 27×27 run.

Terminal only, no browser:

```
(cd Pratiyogita-Team && python3 practice.py ../T02.py --check)
```

Needs Python 3.10+ for the dashboard. On Linux the organizer's worker needs `libseccomp2`. Developed on Gentoo with Python 3.14.

## Results

Official practice mazes (`--check`):

| Maze | Result | Turns |
|---|---|---|
| 9×9 | Finished | 20 |
| 27×27 | Finished | 78 |

Bigger test, solo, many random mazes from the organizer's generator (a bot that knows the whole map would be the best possible, we compare against that):

| Size | Mazes | Finished | Mean turns | vs best possible |
|---|---|---|---|---|
| 9×9 | 300 | all | 22.6 | 1.08× |
| 27×27 | 40 | all | 84.1 | 1.41× |

Slowest single decision was about 4 ms (limit is 250 ms). T02 against a copy of itself drew 150/150 duels on 9×9, which is what you expect from a symmetric maze.

## What's in the repo

| Path | What it is |
|---|---|
| `T02.py` | **The submission.** Controller for any N×N maze. |
| `Pratiyogita-Team/` | Organizer's practice package: dashboard (`practice.py`), simulator, starter `team.py`. |
| `duel.py`, `qualify.py`, `worker.py`, `arena.html`, `team.py`, `Team-Guide.pdf`, `START-HERE.txt` | Organizer's original 9×9 referee, qualifier and rules. |
| `v2/` | Our experiments: a variant referee (`duel2.py`) where the token sits at one of several spots, a search bot for it (`Tsearch.py`), and replays. |
| `MAZE-DUEL-HANDOFF.md` | Running project notes: rules, decisions, benchmarks. Read this to pick the project up. |

## How we got here

```
543ebf6 Initial commit: Added C++ and Python solution to Maze problem
865f0ef Used the actual problem statement and simulator from the provided source
        and set a simple token searching algorithm on the given layout
c009d00 Added multiple token placement to test diverse routing
2ac7f70 Made the algorithm independent of fixed 9x9 grid into any nxn grid
```

The first commit (`solution.cpp` and `solution.py`) came from when the problem statement was vague and we couldn't make sense of it. It is just a plain BFS that knows the whole hard-coded 9×9 map and prints the minimum number of steps to collect the tokens (35 on that map). Nothing was simulated, it's text output only, and it isn't a blind-robot controller. The real work started at the second commit.

After that we took the real rules and simulator, tested multiple token positions to stress the routing, then made the bot size-independent.

## Honest limitations

- **Symmetry is a judgement call.** The guide says layouts are rotationally symmetric and also bans "map access". We read the first as public information, but it is the organizers' call. If they say no, set `USE_SYMMETRY = False` in `T02.py`. The bot still works (it's a little slower).
- **It assumes the token is the centre cell, straight ahead of the start on the same row.** That's what every practice maze has. A layout where the token moves would need a different search (the `v2/` experiments cover that).
- **Mixed-bot duels can livelock.** Against our own earlier bot, about 2–3% of 9×9 seeds ended in both robots circling each other until the 240-turn limit. Against itself it never happened. We haven't fully tracked this down.

---

Rules allowed AI and documentation, and we used AI as a helper for research, programming, testing and benchmarking.
