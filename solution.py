from collections import deque
from typing import List, Tuple, Optional

DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


def bfs_shortest_path(
    grid: List[str], start: Tuple[int, int], goal: Tuple[int, int]
) -> Optional[List[Tuple[int, int]]]:
    """Returns shortest path (list of (r, c) including start & goal) or None if unreachable."""
    rows, cols = len(grid), len(grid[0])
    if start == goal:
        return [start]

    q = deque([start])
    parent = {start: None}

    while q:
        r, c = q.popleft()
        for dr, dc in DIRS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] != "#":
                nxt = (nr, nc)
                if nxt not in parent:
                    parent[nxt] = (r, c)
                    if nxt == goal:
                        path = []
                        cur = goal
                        while cur is not None:
                            path.append(cur)
                            cur = parent[cur]
                        path.reverse()
                        return path
                    q.append(nxt)
    return None


def exact_collect_all_tokens_bfs(
    grid: List[str], start: Tuple[int, int], tokens: List[Tuple[int, int]]
) -> Tuple[int, List[Tuple[int, int]]]:
    """
    Exact minimum steps to claim ALL reachable tokens when len(tokens) is small (e.g. <= 10).
    Returns (steps, path_of_cells). Steps = -1 if not all tokens can be claimed.
    """
    rows, cols = len(grid), len(grid[0])
    token_to_bit = {pos: i for i, pos in enumerate(tokens)}
    full_mask = (1 << len(tokens)) - 1

    init_mask = 1 << token_to_bit[start] if start in token_to_bit else 0
    if init_mask == full_mask:
        return 0, [start]

    # State: (r, c, mask)
    start_state = (start[0], start[1], init_mask)
    q = deque([start_state])
    parent = {start_state: None}

    while q:
        r, c, mask = q.popleft()
        if mask == full_mask:
            path = []
            cur = (r, c, mask)
            while cur is not None:
                path.append((cur[0], cur[1]))
                cur = parent[cur]
            path.reverse()
            return len(path) - 1, path

        for dr, dc in DIRS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] != "#":
                nmask = mask
                if (nr, nc) in token_to_bit:
                    nmask |= 1 << token_to_bit[(nr, nc)]
                nxt_state = (nr, nc, nmask)
                if nxt_state not in parent:
                    parent[nxt_state] = (r, c, mask)
                    q.append(nxt_state)

    return -1, []


def greedy_nearest_token_plan(
    grid: List[str], start: Tuple[int, int], tokens: List[Tuple[int, int]]
) -> Tuple[int, List[Tuple[int, int]], List[Tuple[int, int]]]:
    """
    Fast heuristic for many tokens or dynamic spawns: repeatedly moves via shortest BFS
    path to the closest reachable unclaimed token.
    Returns (total_steps, full_path, unclaimed_tokens).
    """
    remaining = set(tokens)
    cur = start
    full_path = [cur]
    total_steps = 0

    if cur in remaining:
        remaining.remove(cur)

    while remaining:
        best_path = None
        best_target = None

        for tok in remaining:
            p = bfs_shortest_path(grid, cur, tok)
            if p is not None and (best_path is None or len(p) < len(best_path)):
                best_path = p
                best_target = tok

        if best_path is None:
            break  # Remaining tokens are walled off

        # Append steps excluding current position
        full_path.extend(best_path[1:])
        total_steps += len(best_path) - 1
        cur = best_target

        # Claim any token along the traversed path too
        for cell in best_path:
            remaining.discard(cell)

    return total_steps, full_path, list(remaining)


if __name__ == "__main__":
    maze_9x9 = [
        "S.......T",
        ".###.###.",
        ".#...T.#.",
        ".#.#####.",
        "...T.....",
        ".#####.#.",
        ".#...#.#.",
        ".#.###.#.",
        "T......T.",
    ]
    start_pos = (0, 0)
    token_coords = [
        (r, c)
        for r, row in enumerate(maze_9x9)
        for c, ch in enumerate(row)
        if ch == "T"
    ]

    steps, path = exact_collect_all_tokens_bfs(maze_9x9, start_pos, token_coords)
    print("Exact BFS steps:", steps, "Path length:", len(path))

