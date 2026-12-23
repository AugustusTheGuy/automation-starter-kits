// Maze Escape (BFS on an implicit grid graph).
//
// A maze is an R x C grid. '.' is open, '#' is a wall, 'S' is the start, 'E' is the exit.
// Each move goes up/down/left/right to an open cell. Print the minimum number of moves
// from S to E, or -1 if E cannot be reached.
//
// Input:  R C (1 <= R, C <= 1000), then R rows of C characters with exactly one S and one E.
// Output: one integer.
// Complexity: O(R*C) time and memory. Neighbours are computed from the coordinates, so no
// adjacency list is built. A border of walls removes the bounds checks from the inner loop.
#include <array>
#include <exception>
#include <iostream>
#include <queue>
#include <stdexcept>
#include <string>
#include <vector>

#include "puzzle/puzzle.hpp"

int main() {
    puzzle::StreamGuard guard(std::cin);
    try {
        puzzle::Reader in(std::cin);
        const int rows = in.need_int<int>(1, 1000), cols = in.need_int<int>(1, 1000);
        const int width = cols + 2;
        std::vector<char> grid(puzzle::idx((rows + 2) * width), '#');
        int start = -1, exit_cell = -1;
        for (int r = 1; r <= rows; ++r) {
            const std::string row = in.need_token();
            if (row.size() != puzzle::idx(cols)) throw std::runtime_error("grid row has the wrong length");
            for (int c = 1; c <= cols; ++c) {
                const char ch = row[puzzle::idx(c - 1)];
                const int cell = r * width + c;
                if (ch == 'S' || ch == 'E') {
                    int& marker = ch == 'S' ? start : exit_cell;
                    if (marker != -1) throw std::runtime_error("more than one S or E");
                    marker = cell;
                } else if (ch != '.' && ch != '#') {
                    throw std::runtime_error("unknown grid character");
                }
                grid[puzzle::idx(cell)] = ch;
            }
        }
        in.need_end();
        if (start == -1 || exit_cell == -1) throw std::runtime_error("missing S or E");

        const std::array<int, 4> steps{-width, width, -1, 1};
        std::vector<int> dist(grid.size(), -1);
        std::queue<int> q;
        dist[puzzle::idx(start)] = 0;
        q.push(start);
        while (!q.empty() && dist[puzzle::idx(exit_cell)] == -1) {
            const int cell = q.front();
            q.pop();
            for (const int step : steps) {
                const int next = cell + step;
                if (grid[puzzle::idx(next)] == '#' || dist[puzzle::idx(next)] != -1) continue;
                dist[puzzle::idx(next)] = dist[puzzle::idx(cell)] + 1;
                q.push(next);
            }
        }
        std::cout << dist[puzzle::idx(exit_cell)] << '\n';
    } catch (const std::exception& ex) {
        std::cerr << "input error: " << ex.what() << '\n';
        return 2;
    }
}
