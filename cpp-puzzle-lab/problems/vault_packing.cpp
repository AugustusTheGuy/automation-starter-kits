// Vault Packing (0/1 knapsack DP).
//
// n items, each with weight w[i] and value v[i]. Choose a subset whose total weight
// is at most W and whose total value is maximised. Print that maximum value.
//
// Input:  n W (0 <= n <= 500, 0 <= W <= 10000), then n lines w v (0 <= w <= 1e9, 0 <= v <= 1e9).
// Output: one integer.
// Complexity: O(n*W) time, O(W) memory. Total value <= 500 * 1e9 fits in 64-bit.
// Edge cases: n = 0 or W = 0 prints 0; zero-weight items are always taken if valuable.
#include <iostream>
#include <vector>

#include "puzzle/puzzle.hpp"

int main() {
    puzzle::StreamGuard guard(std::cin);
    puzzle::Reader in(std::cin);
    try {
        int n = in.need_int<int>();
        long long W = in.need_int<long long>();
        if (n < 0 || W < 0 || W > 10000) throw std::runtime_error("n/W out of range");
        std::vector<long long> w(static_cast<std::size_t>(n)), v(static_cast<std::size_t>(n));
        for (int i = 0; i < n; ++i) {
            w[static_cast<std::size_t>(i)] = in.need_int<long long>();
            v[static_cast<std::size_t>(i)] = in.need_int<long long>();
            if (w[static_cast<std::size_t>(i)] < 0 || v[static_cast<std::size_t>(i)] < 0) throw std::runtime_error("negative item");
        }
        std::cout << puzzle::knapsack_01(w, v, W) << '\n';
    } catch (const std::exception& ex) {
        std::cerr << "input error: " << ex.what() << '\n';
        return 2;
    }
}
