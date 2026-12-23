// Toll Route (Dijkstra shortest path).
//
// n cities, m two-way roads. Road i connects u v with a non-negative toll w.
// Print the cheapest toll from city s to city t, or -1 if t is unreachable.
// Multiple roads between the same pair and self-loops are allowed.
//
// Input:  n m s t (1 <= n <= 2e5, 0 <= m <= 4e5, 1 <= s, t <= n)
//         then m lines: u v w (1 <= u, v <= n, 0 <= w <= 1e9)
// Output: one integer.
// Complexity: O((n + m) log m) time, O(n + m) memory.
// Range: a shortest path has at most n - 1 roads, so its toll is below 2e14.
#include <exception>
#include <iostream>

#include "puzzle/puzzle.hpp"

int main() {
    puzzle::StreamGuard guard(std::cin);
    try {
        puzzle::Reader in(std::cin);
        const int n = in.need_int<int>(1, 200'000), m = in.need_int<int>(0, 400'000);
        const int s = in.need_int<int>(1, n) - 1;
        const int t = in.need_int<int>(1, n) - 1;
        puzzle::Graph roads(n);
        for (int i = 0; i < m; ++i) {
            const int u = in.need_int<int>(1, n) - 1;
            const int v = in.need_int<int>(1, n) - 1;
            roads.add_edge(u, v, in.need_int<long long>(0, 1'000'000'000));
        }
        in.need_end();
        const long long toll = puzzle::dijkstra(roads, s)[puzzle::idx(t)];
        std::cout << (toll == puzzle::INF ? -1 : toll) << '\n';
    } catch (const std::exception& ex) {
        std::cerr << "input error: " << ex.what() << '\n';
        return 2;
    }
}
