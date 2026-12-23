// First Slot (binary search on a sorted array).
//
// A sorted (non-decreasing) list of n slot numbers. For each of q queries x,
// print the 1-based position of the first slot whose number is >= x,
// or n + 1 if every slot is smaller than x.
//
// Input:  n q (0 <= n <= 2e5, 1 <= q <= 2e5), n slot numbers (|a| <= 1e18, sorted),
//         q query values x (|x| <= 1e18).
// Output: q lines.
// Complexity: O(n + q log n) time, O(n) memory.
// Edge cases: n = 0 makes every answer 1; duplicates return the leftmost position.
#include <algorithm>
#include <exception>
#include <iostream>
#include <stdexcept>
#include <vector>

#include "puzzle/puzzle.hpp"

int main() {
    puzzle::StreamGuard guard(std::cin);
    try {
        constexpr int MAX_N = 200'000;
        constexpr long long MAX_VALUE = 1'000'000'000'000'000'000;
        puzzle::Reader in(std::cin);
        const int n = in.need_int<int>(0, MAX_N), q = in.need_int<int>(1, MAX_N);
        std::vector<long long> slots(puzzle::idx(n));
        for (long long& s : slots) s = in.need_int<long long>(-MAX_VALUE, MAX_VALUE);
        if (!std::is_sorted(slots.begin(), slots.end())) throw std::runtime_error("slots are not sorted");
        for (int k = 0; k < q; ++k) {
            const auto x = in.need_int<long long>(-MAX_VALUE, MAX_VALUE);
            std::cout << puzzle::first_true(0, n, [&](int i) { return slots[puzzle::idx(i)] >= x; }) + 1 << '\n';
        }
        in.need_end();
    } catch (const std::exception& ex) {
        std::cerr << "input error: " << ex.what() << '\n';
        return 2;
    }
}
