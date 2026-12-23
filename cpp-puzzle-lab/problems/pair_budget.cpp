// Pair Budget (sort + two pointers, with overflow-safe comparisons).
//
// n items with prices (possibly negative discounts). Count unordered pairs of
// distinct items whose combined price is at most B.
//
// Input:  n B (0 <= n <= 2e5, |B| <= 1e18), then n prices (|p| <= 1e18).
// Output: one integer (the count; at most n*(n-1)/2 < 2^35).
// Complexity: O(n log n). Price sums can reach 2e18, so comparisons never add two
// prices in a way that could overflow: they use checked addition.
// Edge cases: n < 2 prints 0.
#include <algorithm>
#include <iostream>
#include <vector>

#include "puzzle/puzzle.hpp"

int main() {
    puzzle::StreamGuard guard(std::cin);
    puzzle::Reader in(std::cin);
    try {
        int n = in.need_int<int>();
        long long B = in.need_int<long long>();
        if (n < 0) throw std::runtime_error("negative n");
        std::vector<long long> p(static_cast<std::size_t>(n));
        for (auto& x : p) x = in.need_int<long long>();
        std::sort(p.begin(), p.end());
        std::cout << puzzle::count_pairs_sum_at_most(p, B) << '\n';
    } catch (const std::exception& ex) {
        std::cerr << "input error: " << ex.what() << '\n';
        return 2;
    }
}
