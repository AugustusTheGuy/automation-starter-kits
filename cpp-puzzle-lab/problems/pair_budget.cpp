// Pair Budget (sort + two pointers, with overflow-safe comparisons).
//
// n items with prices (possibly negative discounts). Count unordered pairs of
// distinct items whose combined price is at most B.
//
// Input:  n B (0 <= n <= 2e5, |B| <= 1e18), then n prices (|p| <= 1e18).
// Output: one integer (at most n*(n-1)/2 < 2^35, so the count needs 64 bits).
// Complexity: O(n log n) time, O(n) memory.
// Edge cases: n < 2 prints 0. Two prices sum to at most 2e18, which fits 64 bits; the library
// routine also uses checked addition, so it stays correct for any 64-bit prices.
#include <algorithm>
#include <exception>
#include <iostream>
#include <vector>

#include "puzzle/puzzle.hpp"

int main() {
    puzzle::StreamGuard guard(std::cin);
    try {
        constexpr long long MAX_VALUE = 1'000'000'000'000'000'000;
        puzzle::Reader in(std::cin);
        const int n = in.need_int<int>(0, 200'000);
        const auto budget = in.need_int<long long>(-MAX_VALUE, MAX_VALUE);
        std::vector<long long> prices(puzzle::idx(n));
        for (long long& p : prices) p = in.need_int<long long>(-MAX_VALUE, MAX_VALUE);
        in.need_end();
        std::sort(prices.begin(), prices.end());
        std::cout << puzzle::count_pairs_sum_at_most(prices, budget) << '\n';
    } catch (const std::exception& ex) {
        std::cerr << "input error: " << ex.what() << '\n';
        return 2;
    }
}
