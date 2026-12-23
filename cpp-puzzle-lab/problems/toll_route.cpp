// Toll Route (Dijkstra shortest path).
//
// n cities, m two-way roads. Road i connects u v with a non-negative toll w.
// Print the cheapest toll from city s to city t, or -1 if t is unreachable.
// Multiple roads between the same pair and self-loops are allowed.
//
// Input:  n m s t (1 <= n <= 2e5, 0 <= m <= 4e5, 1 <= s, t <= n)
//         then m lines: u v w (1 <= u, v <= n, 0 <= w <= 1e9)
// Output: one integer.
// Complexity: O((n + m) log n). Distances fit in 64-bit (<= 4e5 * 1e9 = 4e14).
#include <iostream>

#include "puzzle/puzzle.hpp"

int main() {
    puzzle::StreamGuard guard(std::cin);
    puzzle::Reader in(std::cin);
    try {
        int n = in.need_int<int>(), m = in.need_int<int>(), s = in.need_int<int>(), t = in.need_int<int>();
        if (n < 1 || m < 0 || s < 1 || s > n || t < 1 || t > n) throw std::runtime_error("parameters out of range");
        puzzle::Graph g(n);
        for (int i = 0; i < m; ++i) {
            int u = in.need_int<int>(), v = in.need_int<int>();
            long long w = in.need_int<long long>();
            if (u < 1 || u > n || v < 1 || v > n || w < 0) throw std::runtime_error("edge out of range");
            g.add_edge(u - 1, v - 1, w);
        }
        long long d = puzzle::dijkstra(g, s - 1)[static_cast<std::size_t>(t - 1)];
        std::cout << (d >= puzzle::INF ? -1 : d) << '\n';
    } catch (const std::exception& ex) {
        std::cerr << "input error: " << ex.what() << '\n';
        return 2;
    }
}
