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
// Complexity: O((n + q) log n). Range sums stay within about +-6e14, inside 64-bit.
#include <algorithm>
#include <iostream>
#include <limits>
#include <vector>

#include "puzzle/puzzle.hpp"

int main() {
    puzzle::StreamGuard guard(std::cin);
    puzzle::Reader in(std::cin);
    try {
        int n = in.need_int<int>(), q = in.need_int<int>();
        if (n < 1 || q < 0) throw std::runtime_error("n/q out of range");
        std::vector<long long> a(static_cast<std::size_t>(n));
        for (auto& x : a) x = in.need_int<long long>();
        puzzle::Fenwick fen(a);
        auto mx = [](long long x, long long y) { return std::max(x, y); };
        puzzle::SegTree seg(a, mx, std::numeric_limits<long long>::min());
        for (int k = 0; k < q; ++k) {
            int type = in.need_int<int>();
            if (type == 1) {
                int i = in.need_int<int>();
                long long x = in.need_int<long long>();
                if (i < 1 || i > n) throw std::runtime_error("index out of range");
                fen.add(i - 1, x);
                a[static_cast<std::size_t>(i - 1)] += x;
                seg.set(i - 1, a[static_cast<std::size_t>(i - 1)]);
            } else if (type == 2 || type == 3) {
                int l = in.need_int<int>(), r = in.need_int<int>();
                if (l < 1 || r > n || l > r) throw std::runtime_error("range out of bounds");
                if (type == 2) std::cout << fen.range_sum(l - 1, r - 1) << '\n';
                else std::cout << seg.query(l - 1, r) << '\n';
            } else {
                throw std::runtime_error("unknown operation");
            }
        }
    } catch (const std::exception& ex) {
        std::cerr << "input error: " << ex.what() << '\n';
        return 2;
    }
}
