// Vault Packing (0/1 knapsack DP).
//
// n items, each with weight w[i] and value v[i]. Choose a subset whose total weight
// is at most W and whose total value is maximised. Print that maximum value.
//
// Input:  n W (0 <= n <= 500, 0 <= W <= 10000), then n lines w v (0 <= w, v <= 1e9).
// Output: one integer.
// Complexity: O(n*W) time, O(n + W) memory.
// Range: the total value is at most 500 * 1e9 = 5e11, which needs 64 bits.
// Edge cases: n = 0 prints 0; zero-weight items are taken even when W = 0.
#include <exception>
#include <iostream>
#include <vector>

#include "puzzle/puzzle.hpp"

int main() {
    puzzle::StreamGuard guard(std::cin);
    try {
        constexpr long long MAX_VALUE = 1'000'000'000;
        puzzle::Reader in(std::cin);
        const int n = in.need_int<int>(0, 500);
        const auto capacity = in.need_int<long long>(0, 10'000);
        std::vector<long long> weight(puzzle::idx(n)), value(puzzle::idx(n));
        for (std::size_t i = 0; i < weight.size(); ++i) {
            weight[i] = in.need_int<long long>(0, MAX_VALUE);
            value[i] = in.need_int<long long>(0, MAX_VALUE);
        }
        in.need_end();
        std::cout << puzzle::knapsack_01(weight, value, capacity) << '\n';
    } catch (const std::exception& ex) {
        std::cerr << "input error: " << ex.what() << '\n';
        return 2;
    }
}
