# Maze Duel — Handoff / Living Notes

> **Purpose:** let anyone (human or AI) pick up this project cold.
> **Rule for editors:** update this file whenever a plan, understanding, decision or open question changes. Add a line to the Changelog at the bottom.
> **Last updated:** 12 Dec 2026 (session 1, official bot done; hidden-token VARIANT added in `variant/`)

---

## 1. One-paragraph summary

Vihang Drone Club event **Pratiyogita 01 / Maze Duel**. We write ONE Python file (`<TEAMID>.py`, e.g. `T03.py`) that controls a blind robot in a hidden 9×9 grid maze. The robot must reach the centre cell (4,4) to auto-collect its token, then return to its own start cell. Fewer turns is better. Round 1 is solo qualification on 3 unseen mazes; the top two teams then duel on one shared maze. Submission deadline: **3:10 PM IST** on the event day.

## 2. Source of truth

**Authoritative:** the supplied files only (`Team-Guide.pdf`, `START-HERE.txt`, `duel.py`, `qualify.py`, `worker.py`, `team.py`, `arena.html`).

**Discarded:** an early problem statement said "tokens spawn anywhere / robot searches for tokens". That was incomplete and wrong. There is exactly **one token, always at (4,4)**. Confirmed by the user.

## 3. Rules that matter (verified against the files)

### Arena
- 9×9 grid, `(0,0)` top-left, x increases east, y increases south.
- Headings: North=0, East=1, South=2, West=3.
- Blue starts at (0,4) facing east; Orange at (8,4) facing west. Qualification always uses Blue.
- Token at (4,4). Entering it collects automatically; `s["token"]` is True from the **next** call and stays True.
- Finish = be on your own start cell while carrying the token. No pickup/drop command.
- Max 240 turns (120 simulated seconds).

### Actions (return one uppercase string per call)
`F` forward 1 cell · `L` turn left 90° · `R` turn right 90° · `W` wait. **Every action, including turning, costs one turn.** A U-turn = 2 turns.

### Sensors
Choose unique keys in `SENSORS`, total cost ≤ 3.

| Key | Cost | Returns |
|---|---|---|
| `front` | 1 | clear cells ahead, 0–3 |
| `sides` | 1 | `[left_clear, right_clear]` booleans |
| `compass` | 1 | current heading 0–3 |
| `odom` | 1 | `[dx, dy]` from own base, grid axes (for Orange dx is negative when moving inland) |
| `scan` | 2 | `[left, front, right]` clear distances, each capped at 3 |

Beams are stopped by walls, the grid edge and the opposing robot (the opponent is ignored while on the centre cell).

### Free feedback (always in `s`)
- `turn` (starts at 0)
- `token` (bool)
- `blocked` (True if last turn's `F` failed — wall, or opponent collision)
- `start` (initial heading, **turn 0 only**)

### Interface/limits
- File defines `SENSORS = []`, `memory = {}`, `def decide(s): return "W"`.
- Python 3.8+, stdlib only, fresh process per robot per maze.
- Startup < 2 s, each reply < 250 ms. No `input()`, no main loop.
- Header comment: team ID, five members and contributions.
- Crash/timeout/illegal action/invalid sensors → one unchanged retry, then invalid.

### Disqualifiers
Manual control, map or seed access, external files, network calls, extra processes, referee changes. (So: **no compiled C/C++ called from the bot**, and **no hard-coding practice-seed layouts**.)

### Scoring
- **Round 1 (solo, Blue, 3 unseen mazes), in order:** more finishes → more tokens → fewer total turns (unfinished run = 240) → lower remaining shortest-path distance. Top two advance.
- **Round 2 (duel, one new maze):** first home with token wins; at timeout a token carrier leads; then shorter remaining path. Equal → rerun with sides swapped; second draw → higher qualifier.
- **Collisions:** walls and occupied destinations block. Swapping cells or entering the same cell → both stay put (centre is shared and allowed). Following into a vacated cell is fine.

## 4. Maze structure (from `duel.py`, for understanding only)

- Layout is rotationally symmetric: floor cell (x,y) implies (8−x, 8−y).
- About 32% of cells are walls, generated randomly then mirrored, so mazes have **loops** (not a perfect maze).
- Always connected; shortest path from home to centre is between 6 and 12 steps (Manhattan is only 4, so detours are common).
- Home cells, centre, (1,4) and (7,4) are always floor.
- Practice seeds are 9, 12, 27. Qualification seeds are unseen.

## 5. Key insights so far

1. **Position can be dead-reckoned with zero sensor points.** Heading comes from `start` on turn 0 (east → Blue at (0,4), west → Orange at (8,4)). Then track our own L/R, and apply F only if `blocked` is False next turn. This also works through opponent collisions.
2. Therefore sensor budget goes to **map knowledge**: `scan` (2 pts) is the best value. A spare point could be `odom` as a cross-check.
3. **Turns cost.** Algorithms that physically backtrack (LC 489 style: L,L,F,L,L = 5 actions per step back) are expensive.
4. **Target is known (4,4).** Full-map exploration (LC 1778 style) wastes turns. Goal-directed search is better.
5. **Wall-following fails** here: loops plus an interior goal.
6. State space is tiny: 9×9×4 headings = 324 states. Re-running Dijkstra/A* every turn should fit in 250 ms (**not yet timed**), so full D* Lite incremental machinery is probably unnecessary.

## 6. Research findings (algorithm candidates)

| Candidate | Verdict | Notes |
|---|---|---|
| LeetCode 1778 Shortest Path in a Hidden Grid | Partial fit | DFS to build map + BFS. Target unknown there, so it explores everything. Useful: map-then-plan pattern. |
| LeetCode 489 Robot Room Cleaner | Partial fit | Relative coordinates + heading tracking trick. Strategy (cover everything, physical backtrack) is wrong for us. |
| Wall follower | Rejected | Fails with loops and interior goal. |
| **A\* / Dijkstra with free-space assumption, replan on new info (D\* Lite family)** | **Best fit** | Unknown cells assumed open; replan when `scan`/`blocked` reveals walls. Plan over (cell, heading) so turn cost is priced. |

References: LC 1778 and 489 solutions (doocs, flykiller, algo.monster); D\* Lite (Koenig & Likhachev, "Fast Replanning for Navigation in Unknown Terrain"); mdeyo/d-star-lite on GitHub (not audited).
C/C++ is only useful for offline benchmarking. The submission must be pure Python.

## 7. Implemented design (`T03.py`)

Status: **implemented, working, benchmarked.** Rename the file and the `# Team ID` line to the assigned ID and fill in the five names before submitting.

1. `SENSORS = ["scan", "odom"]`. `odom` gives exact position; heading is tracked from `start` plus our own L/R. (`scan` alone with dead-reckoning performs identically, so either works.)
2. Map in `memory`: `open` (cells seen open), `soft` (scan stopped here: wall *or* opponent), `hard` (confirmed by a failed forward move into a never-seen-open cell).
3. A cell seen open is never downgraded to wall (it may just be the opponent standing there). A failed `F` into a known-open cell is treated as the opponent and avoided for one turn.
4. Each turn: Dijkstra over (x, y, heading), turns cost 1, unknown cells assumed open, goal = (4,4) then own base. Returns the first action. Fallbacks if no path: ignore soft walls, then ignore avoids.
5. Switches at the top of the file: `USE_SYMMETRY` (default **False**), `RETURN_KNOWN_ONLY` (True), `UNKNOWN_PENALTY` (-0.01, a tie-break that slightly prefers unknown cells).

## 8. Open questions / decisions

| # | Question | Status |
|---|---|---|
| Q1 | May the bot use rotational symmetry? Documented in the guide, but may conflict with the "map access" ban. | **Open.** User chose Option B: keep the switch, ask organizers, default OFF until confirmed. If allowed, set `USE_SYMMETRY = True`. |
| Q2 | Sensors: `scan` only vs `scan`+`odom`. | Resolved: identical results. Keeping `scan`+`odom` (exact position, no dead-reckoning drift risk). |
| Q3 | Post-pickup route: known-only vs optimistic. | Resolved: identical results. Keeping known-only (guaranteed route). |

## 9. Benchmark results (300 mazes, seeds 1-300, solo as Blue)

Lower bound = full-map oracle (knows the maze, optimal turns incl. heading): **20.9 turns mean**.

| Variant | Finishes | Mean turns | vs oracle |
|---|---|---|---|
| Default (no symmetry) | 300/300 | 23.8 | 1.13x |
| Symmetry ON | 300/300 | 22.6 | 1.08x |
| Scan only (dead-reckon) | 300/300 | 23.8 | 1.13x |

- Worst single `decide()` call: about 3 ms (limit 250 ms).
- Official `qualify.py T03.py --seeds 9 12 27`: 3 finishes, 3 tokens, 76 turns (37 + 19 + 20). Blank template gives 0 / 0 / 720 as documented.
- Duels (`duel.py`, 80 seeds each): two identical default bots always **draw** (same finish turn, expected in a symmetric maze). Symmetry-ON vs default: symmetry bot won 30, lost 0, drew 50 (same on either side). No crashes, timeouts or deadlocks.
- Not benchmarked: a DFS-then-BFS (LC 1778 style) baseline. The 1.13x figure shows the free-space replanning is already close to optimal.

## 10. Next steps

1. Ask organizers about symmetry (Q1) and set `USE_SYMMETRY` accordingly.
2. Rename to the real team ID, fill the header with five names and contributions.
3. Re-run `qualify.py` and `duel.py` once on the renamed file.
4. Possible refinement (low value, we are at 1.13x): duel-specific play such as blocking or racing tactics.
5. Submit before 3:10 PM IST.

## 11. Commands

```
cp -n team.py T03.py          # once only
python3 qualify.py T03.py --seeds 9 12 27
python3 duel.py T03.py T03.py --seed 9
```
Blank template expectation: 0 finishes, 0 tokens, 720 turns total.

## 12. Files

`team.py` template · `duel.py` referee · `qualify.py` solo scorer · `worker.py` process wrapper · `arena.html`/`replay.html` viewer · `scores.csv` sample output · `Team-Guide.pdf` rules v1.1 · `START-HERE.txt` quickstart.

## 12b. VARIANT: hidden token among candidate cells (sandbox only, NOT the official rules)

User request: put the token at one of a few chosen places and watch the bots find it. Everything is in `variant/`; the official `duel.py`, `arena.html`, `T03.py` are untouched.

- `duel2.py`: referee. Candidate list `CANDS = [(4,4),(2,2),(2,6),(4,1),(4,7)]`. Blue's token = one candidate, Orange's = its mirror (8-x, 8-y), so duels stay fair. Choose with `--token x,y`, otherwise picked from the candidates by seed. `--cands 4,4:2,2:...` changes the list. Prints the token cells.
- `arena2.html`: viewer. Faint squares = candidate spots, gold pad (blue/orange tinted) = the real token cells.
- `Tsearch.py`: bot. ASSUMPTION: the bot knows the candidate list (`CANDIDATES`, must match `--cands`) but not which one holds the token. It visits candidates in the order that minimises the expected search+return length (tries all orders, re-decided every turn), marks a candidate visited when it stands on it holding no token, then returns home. `TsearchSym.py` = same with `USE_SYMMETRY = True`.
- `bench2.py`: solo benchmark over every candidate on 150 mazes.

Results: 644 runs, 0 failures, mean **26.9 turns** (symmetry 26.4) vs 19.8 for an oracle that knows where the token is; slowest decision 4-6 ms. Duels, identical bots: always draw (symmetric). Symmetry bot (Blue) vs plain bot (Orange), 60 seeds: 8 wins, 2 losses, 50 draws, so symmetry helps but is not a guaranteed win here.
Replays: `replay_seed3_token_top.html`, `replay_seed12_token_top.html` (draws), `replay_seed10_blueSym_beats_orange.html` (a decided race). Run your own: `python3 duel2.py Tsearch.py Tsearch.py --seed 7 --token 2,6`.
Open question: should the bot know the candidates? If not, it needs general exploration instead (different algorithm).

## 13. Changelog

- **Session 1 (12 Dec 2026):** Read all files. Corrected problem statement (single token at (4,4)). Researched LC 1778/489/D\* Lite. Chose A*/Dijkstra replanning as design direction. Created this file. Q1 (symmetry) pending.
- **Session 1, later:** Implemented `T03.py` (Dijkstra over cell+heading, free-space assumption, symmetry switch). Benchmarked 300 seeds + 80 duels (section 9). Q2 and Q3 resolved; Q1 pending organizer answer. User chose Option B (switch, default OFF).
- **Session 1, later still:** Added hidden-token variant (`variant/`: duel2.py, arena2.html, Tsearch.py, TsearchSym.py, bench2.py, 3 replays). Assumes bot knows candidate list.
