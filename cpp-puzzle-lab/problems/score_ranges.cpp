// Score Ranges (Fenwick tree for range sums + segment tree for range maximum).
//
// n players start with scores a[1..n]. Process q operations:
//   1 i x     add x to player i's score
//   2 l r     print the sum of scores of players l..r
//   3 l r     print the maximum score among players l..r
//
// Input:  n q (1 <= n, q <= 2e5), a[1..n] (|a| <= 1e9), then q operations
//         (1 <= l <= r <= n, 1 <= i <= n, |x| <= 1e9).
// Output: one line per type 2/3 operation.
// Complexity: O(n + q log n) time, O(n) memory.
// Range: every sum is within (n + q) * 1e9 = 4e14 of zero, well inside 64 bits.
#include <algorithm>
#include <exception>
#include <iostream>
#include <limits>
#include <vector>

#include "puzzle/puzzle.hpp"

int main() {
    puzzle::StreamGuard guard(std::cin);
    try {
        constexpr int MAX_N = 200'000;
        constexpr long long MAX_VALUE = 1'000'000'000;
        puzzle::Reader in(std::cin);
        const int n = in.need_int<int>(1, MAX_N), q = in.need_int<int>(1, MAX_N);
        std::vector<long long> score(puzzle::idx(n));
        for (long long& a : score) a = in.need_int<long long>(-MAX_VALUE, MAX_VALUE);
        puzzle::Fenwick sums(score);
        const auto larger = [](long long x, long long y) { return std::max(x, y); };
        puzzle::SegTree maxima(score, larger, std::numeric_limits<long long>::min());
        for (int k = 0; k < q; ++k) {
            const int type = in.need_int<int>(1, 3);
            if (type == 1) {
                const int i = in.need_int<int>(1, n) - 1;
                const auto x = in.need_int<long long>(-MAX_VALUE, MAX_VALUE);
                sums.add(i, x);
                score[puzzle::idx(i)] += x;
                maxima.set(i, score[puzzle::idx(i)]);
            } else {
                const int l = in.need_int<int>(1, n);
                const int r = in.need_int<int>(l, n);
                std::cout << (type == 2 ? sums.range_sum(l - 1, r - 1) : maxima.query(l - 1, r)) << '\n';
            }
        }
        in.need_end();
    } catch (const std::exception& ex) {
        std::cerr << "input error: " << ex.what() << '\n';
        return 2;
    }
}
