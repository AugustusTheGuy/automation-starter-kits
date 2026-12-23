// Signal Groups (union-find).
//
// n stations. Process q operations:
//   1 a b   link stations a and b (their groups become one group)
//   2 a b   print "YES" if a and b are in the same group, else "NO"
//   3       print the current number of groups
//
// Input:  n q (1 <= n, q <= 2e5), then q operations (1 <= a, b <= n).
// Output: one line per type 2/3 operation.
// Complexity: O((n + q) * alpha(n)) time, effectively linear; O(n) memory.
// Edge cases: a = b is allowed; linking two stations already in one group changes nothing.
#include <exception>
#include <iostream>

#include "puzzle/puzzle.hpp"

int main() {
    puzzle::StreamGuard guard(std::cin);
    try {
        constexpr int MAX_N = 200'000;
        puzzle::Reader in(std::cin);
        const int n = in.need_int<int>(1, MAX_N), q = in.need_int<int>(1, MAX_N);
        puzzle::DSU groups(n);
        for (int k = 0; k < q; ++k) {
            const int type = in.need_int<int>(1, 3);
            if (type == 3) {
                std::cout << groups.components() << '\n';
                continue;
            }
            const int a = in.need_int<int>(1, n) - 1;
            const int b = in.need_int<int>(1, n) - 1;
            if (type == 1) groups.unite(a, b);
            else std::cout << (groups.same(a, b) ? "YES" : "NO") << '\n';
        }
        in.need_end();
    } catch (const std::exception& ex) {
        std::cerr << "input error: " << ex.what() << '\n';
        return 2;
    }
}
