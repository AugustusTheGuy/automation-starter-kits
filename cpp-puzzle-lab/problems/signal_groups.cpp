// Signal Groups (union-find).
//
// n stations. Process q operations:
//   1 a b   link stations a and b (they become one group)
//   2 a b   print "YES" if a and b are in the same group, else "NO"
//   3       print the current number of groups
//
// Input:  n q (1 <= n, q <= 2e5), then q operations (1 <= a, b <= n).
// Output: one line per type 2/3 operation.
// Complexity: O((n + q) * alpha(n)), effectively linear.
#include <iostream>

#include "puzzle/puzzle.hpp"

int main() {
    puzzle::StreamGuard guard(std::cin);
    puzzle::Reader in(std::cin);
    try {
        int n = in.need_int<int>(), q = in.need_int<int>();
        if (n < 1 || q < 0) throw std::runtime_error("n/q out of range");
        puzzle::DSU d(n);
        for (int k = 0; k < q; ++k) {
            int type = in.need_int<int>();
            if (type == 3) {
                std::cout << d.components() << '\n';
                continue;
            }
            int a = in.need_int<int>(), b = in.need_int<int>();
            if (a < 1 || a > n || b < 1 || b > n) throw std::runtime_error("station out of range");
            if (type == 1) d.unite(a - 1, b - 1);
            else if (type == 2) std::cout << (d.same(a - 1, b - 1) ? "YES" : "NO") << '\n';
            else throw std::runtime_error("unknown operation");
        }
    } catch (const std::exception& ex) {
        std::cerr << "input error: " << ex.what() << '\n';
        return 2;
    }
}
