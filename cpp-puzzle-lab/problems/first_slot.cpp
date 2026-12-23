// First Slot (binary search on a sorted array).
//
// A sorted (non-decreasing) list of n slot numbers. For each of q queries x,
// print the 1-based position of the first slot whose number is >= x,
// or n + 1 if every slot is smaller than x.
//
// Input:  n q (0 <= n <= 2e5, 1 <= q <= 2e5), n slot numbers (|a| <= 1e18, sorted),
//         q query values x (|x| <= 1e18).
// Output: q lines.
// Complexity: O(n + q log n). n = 0 is allowed: every answer is 1.
#include <algorithm>
#include <iostream>
#include <vector>

#include "puzzle/puzzle.hpp"

int main() {
    puzzle::StreamGuard guard(std::cin);
    puzzle::Reader in(std::cin);
    try {
        int n = in.need_int<int>(), q = in.need_int<int>();
        if (n < 0 || q < 0) throw std::runtime_error("negative n/q");
        std::vector<long long> a(static_cast<std::size_t>(n));
        for (auto& x : a) x = in.need_int<long long>();
        if (!std::is_sorted(a.begin(), a.end())) throw std::runtime_error("slots not sorted");
        for (int k = 0; k < q; ++k) {
            long long x = in.need_int<long long>();
            // Search indices [0, n-1]; first_true returns n when no slot qualifies.
            int idx = n == 0 ? 0 : puzzle::first_true<int>(0, n - 1, [&](int m) { return a[static_cast<std::size_t>(m)] >= x; });
            std::cout << idx + 1 << '\n';
        }
    } catch (const std::exception& ex) {
        std::cerr << "input error: " << ex.what() << '\n';
        return 2;
    }
}
