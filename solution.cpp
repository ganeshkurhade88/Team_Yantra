#include <algorithm>
#include <array>
#include <iostream>
#include <queue>
#include <string>
#include <tuple>
#include <unordered_map>
#include <utility>
#include <vector>

using namespace std;

struct State {
    int r, c, mask;
    bool operator==(const State& o) const {
        return r == o.r && c == o.c && mask == o.mask;
    }
};

struct StateHash {
    size_t operator()(const State& s) const {
        return (static_cast<size_t>(s.r) << 18) ^
               (static_cast<size_t>(s.c) << 12) ^
               static_cast<size_t>(s.mask);
    }
};

pair<int, vector<pair<int, int>>> exactCollectTokensBFS(
    const vector<string>& grid,
    pair<int, int> start,
    const vector<pair<int, int>>& tokens
) {
    int rows = static_cast<int>(grid.size());
    int cols = static_cast<int>(grid[0].size());
    int k = static_cast<int>(tokens.size());
    int full_mask = (1 << k) - 1;

    vector<vector<int>> token_bit(rows, vector<int>(cols, -1));
    for (int i = 0; i < k; ++i) {
        token_bit[tokens[i].first][tokens[i].second] = i;
    }

    int init_mask = 0;
    if (token_bit[start.first][start.second] != -1) {
        init_mask |= (1 << token_bit[start.first][start.second]);
    }
    if (init_mask == full_mask) {
        return {0, {start}};
    }

    State start_state{start.first, start.second, init_mask};
    queue<State> q;
    q.push(start_state);

    unordered_map<State, State, StateHash> parent;
    unordered_map<State, bool, StateHash> seen;
    seen[start_state] = true;
    parent[start_state] = State{-1, -1, -1};

    const array<pair<int, int>, 4> dirs{{{ -1, 0 }, { 1, 0 }, { 0, -1 }, { 0, 1 }}};

    while (!q.empty()) {
        State cur = q.front();
        q.pop();

        if (cur.mask == full_mask) {
            vector<pair<int, int>> path;
            State trace = cur;
            while (trace.r != -1) {
                path.push_back({trace.r, trace.c});
                trace = parent[trace];
            }
            reverse(path.begin(), path.end());
            return {static_cast<int>(path.size()) - 1, path};
        }

        for (auto [dr, dc] : dirs) {
            int nr = cur.r + dr;
            int nc = cur.c + dc;
            if (nr >= 0 && nr < rows && nc >= 0 && nc < cols && grid[nr][nc] != '#') {
                int nmask = cur.mask;
                if (token_bit[nr][nc] != -1) {
                    nmask |= (1 << token_bit[nr][nc]);
                }
                State nxt{nr, nc, nmask};
                if (!seen[nxt]) {
                    seen[nxt] = true;
                    parent[nxt] = cur;
                    q.push(nxt);
                }
            }
        }
    }

    return {-1, {}};
}

int main() {
    vector<string> maze_9x9 = {
        "S.......T",
        ".###.###.",
        ".#...T.#.",
        ".#.#####.",
        "...T.....",
        ".#####.#.",
        ".#...#.#.",
        ".#.###.#.",
        "T......T."
    };

    pair<int, int> start_pos{0, 0};
    vector<pair<int, int>> tokens;
    for (int r = 0; r < 9; ++r) {
        for (int c = 0; c < 9; ++c) {
            if (maze_9x9[r][c] == 'T') {
                tokens.push_back({r, c});
            }
        }
    }

    auto [steps, path] = exactCollectTokensBFS(maze_9x9, start_pos, tokens);
    cout << "Exact BFS steps: " << steps << ", path nodes: " << path.size() << "\n";
    return 0;
}
