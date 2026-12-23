// Maze Escape (BFS on a grid graph).
//
// A maze is an R x C grid. '.' is open, '#' is a wall, 'S' is the start, 'E' is the exit.
// Each move goes up/down/left/right to an open cell. Print the minimum number of moves
// from S to E, or -1 if E cannot be reached.
//
// Input:  R C (1 <= R, C <= 1000), then R rows of C characters.
// Output: one integer.
// Complexity: O(R*C) time and memory.
#include <iostream>
#include <string>
#include <vector>

#include "puzzle/puzzle.hpp"

int main() {
    puzzle::StreamGuard guard(std::cin);
    puzzle::Reader in(std::cin);
    try {
        int R = in.need_int<int>(), C = in.need_int<int>();
        if (R < 1 || C < 1 || R > 1000 || C > 1000) throw std::runtime_error("grid size out of constraints");
        std::vector<std::string> g(static_cast<std::size_t>(R));
        int s = -1, e = -1;
        for (int r = 0; r < R; ++r) {
            if (!in.read_token(g[static_cast<std::size_t>(r)]) || static_cast<int>(g[static_cast<std::size_t>(r)].size()) != C)
                throw std::runtime_error("bad grid row");
            for (int c = 0; c < C; ++c) {
                char ch = g[static_cast<std::size_t>(r)][static_cast<std::size_t>(c)];
                if (ch == 'S') s = r * C + c;
                if (ch == 'E') e = r * C + c;
            }
        }
        if (s < 0 || e < 0) throw std::runtime_error("missing S or E");
        puzzle::Graph graph(R * C);
        const int dr[] = {-1, 1, 0, 0}, dc[] = {0, 0, -1, 1};
        auto open = [&](int r, int c) { return g[static_cast<std::size_t>(r)][static_cast<std::size_t>(c)] != '#'; };
        for (int r = 0; r < R; ++r)
            for (int c = 0; c < C; ++c) {
                if (!open(r, c)) continue;
                for (int k = 0; k < 4; ++k) {
                    int nr = r + dr[k], nc = c + dc[k];
                    if (nr >= 0 && nr < R && nc >= 0 && nc < C && open(nr, nc) && (nr > r || nc > c))
                        graph.add_edge(r * C + c, nr * C + nc);
                }
            }
        std::cout << puzzle::bfs(graph, s)[static_cast<std::size_t>(e)] << '\n';
    } catch (const std::exception& ex) {
        std::cerr << "input error: " << ex.what() << '\n';
        return 2;
    }
}
