// Unit tests for the puzzle library, including edge cases and randomised
// cross-checks against brute-force implementations. No test framework needed.
#include <cassert>
#include <iostream>
#include <limits>
#include <numeric>
#include <random>
#include <sstream>
#include <string>
#include <vector>

#include "puzzle/puzzle.hpp"

static int checks = 0;
#define CHECK(cond)                                                              \
    do {                                                                         \
        ++checks;                                                                \
        if (!(cond)) {                                                           \
            std::cerr << "CHECK failed: " #cond " at line " << __LINE__ << '\n'; \
            std::exit(1);                                                        \
        }                                                                        \
    } while (0)

template <class F>
static bool throws(F f) {
    try {
        f();
    } catch (const std::exception&) {
        return true;
    }
    return false;
}

int main() {
    using namespace puzzle;
    constexpr long long LLMAX = std::numeric_limits<long long>::max();
    constexpr long long LLMIN = std::numeric_limits<long long>::min();

    // checked arithmetic
    CHECK(checked_add<int>(2, 3) == 5);
    CHECK(!checked_add<int>(std::numeric_limits<int>::max(), 1));
    CHECK(!checked_add<int>(std::numeric_limits<int>::min(), -1));
    CHECK(checked_add<long long>(LLMAX, 0) == LLMAX);
    CHECK(!checked_mul<long long>(LLMAX, 2));
    CHECK(!checked_mul<long long>(LLMIN, -1));
    CHECK(!checked_mul<long long>(LLMIN, 2));
    CHECK(checked_mul<long long>(-3, 4) == -12);
    CHECK(checked_mul<int>(0, std::numeric_limits<int>::min()) == 0);

    // integer parsing
    CHECK(Reader::parse_int<int>("0") == 0);
    CHECK(Reader::parse_int<int>("-2147483648") == std::numeric_limits<int>::min());
    CHECK(Reader::parse_int<int>("2147483647") == std::numeric_limits<int>::max());
    CHECK(!Reader::parse_int<int>("2147483648"));
    CHECK(!Reader::parse_int<int>("-2147483649"));
    CHECK(Reader::parse_int<long long>("-9223372036854775808") == LLMIN);
    CHECK(Reader::parse_int<long long>("9223372036854775807") == LLMAX);
    CHECK(!Reader::parse_int<long long>("9223372036854775808"));
    CHECK(!Reader::parse_int<long long>("99999999999999999999999"));
    CHECK(Reader::parse_int<int>("+42") == 42);
    CHECK(!Reader::parse_int<int>(""));
    CHECK(!Reader::parse_int<int>("-"));
    CHECK(!Reader::parse_int<int>("12a"));
    CHECK(!Reader::parse_int<int>("1.5"));
    {
        std::istringstream ss("  7\n-3 abc ");
        Reader r(ss);
        CHECK(r.need_int<int>() == 7);
        CHECK(r.need_int<long long>() == -3);
        CHECK(throws([&] { r.need_int<int>(); }));
        CHECK(throws([&] { r.need_int<int>(); }));  // EOF
    }
    {
        std::ostringstream out;
        {
            StreamGuard g(std::cin);
            out << "raii";
        }
        CHECK(out.str() == "raii");
    }

    // binary search
    CHECK(first_true<int>(0, 9, [](int x) { return x >= 4; }) == 4);
    CHECK(first_true<int>(0, 9, [](int) { return false; }) == 10);
    CHECK(first_true<int>(0, 9, [](int) { return true; }) == 0);
    CHECK(first_true<int>(5, 5, [](int) { return false; }) == 6);
    CHECK(first_true<long long>(LLMAX - 3, LLMAX, [](long long x) { return x == LLMAX; }) == LLMAX);
    CHECK(first_true<long long>(LLMIN, LLMIN + 3, [](long long x) { return x >= LLMIN + 2; }) == LLMIN + 2);
    CHECK(last_true<int>(1, 10, [](int x) { return x <= 6; }) == 6);
    CHECK(last_true<int>(1, 10, [](int) { return false; }) == 0);
    {
        std::vector<int> a{1, 2, 2, 5};
        CHECK(lower_bound_index(a, 2) == 1);
        CHECK(upper_bound_index(a, 2) == 3);
        CHECK(lower_bound_index(a, 9) == 4);
        std::vector<int> empty;
        CHECK(lower_bound_index(empty, 1) == 0);
    }

    // two pointers vs brute force, including values near 1e18 (sum would overflow)
    {
        std::mt19937_64 rng(12345);
        for (int trial = 0; trial < 300; ++trial) {
            int n = static_cast<int>(rng() % 12);
            bool big = trial % 2 == 0;
            std::vector<long long> a(static_cast<std::size_t>(n));
            for (auto& x : a) x = big ? static_cast<long long>(rng() % 2000000000000000001ULL) - 1000000000000000000LL
                                      : static_cast<long long>(rng() % 21) - 10;
            long long B = big ? static_cast<long long>(rng() % 2000000000000000001ULL) - 1000000000000000000LL
                              : static_cast<long long>(rng() % 31) - 15;
            long long brute = 0;
            for (int i = 0; i < n; ++i)
                for (int j = i + 1; j < n; ++j) {
                    long double s = static_cast<long double>(a[static_cast<std::size_t>(i)]) + static_cast<long double>(a[static_cast<std::size_t>(j)]);
                    if (s <= static_cast<long double>(B)) ++brute;
                }
            std::sort(a.begin(), a.end());
            CHECK(count_pairs_sum_at_most(a, B) == brute);
        }
        CHECK(count_pairs_sum_at_most({}, 5) == 0);
        CHECK(count_pairs_sum_at_most({1}, 5) == 0);
    }

    // union-find
    {
        DSU d(6);
        CHECK(d.components() == 6);
        CHECK(d.unite(0, 1));
        CHECK(!d.unite(1, 0));
        d.unite(2, 3);
        d.unite(1, 3);
        CHECK(d.same(0, 2));
        CHECK(!d.same(0, 4));
        CHECK(d.size_of(3) == 4);
        CHECK(d.components() == 3);
        CHECK(d.same(5, 5));
        CHECK(throws([&] { d.find(6); }));
        CHECK(throws([&] { d.find(-1); }));
        CHECK(throws([] { DSU bad(-1); }));
        DSU zero(0);
        CHECK(zero.components() == 0);
    }

    // Fenwick vs naive
    {
        std::mt19937 rng(7);
        const int n = 50;
        std::vector<long long> a(n);
        for (auto& x : a) x = static_cast<int>(rng() % 100) - 50;
        Fenwick f(a);
        for (int step = 0; step < 500; ++step) {
            if (rng() % 2) {
                int i = static_cast<int>(rng() % n);
                long long d = static_cast<int>(rng() % 20) - 10;
                a[static_cast<std::size_t>(i)] += d;
                f.add(i, d);
            } else {
                int l = static_cast<int>(rng() % n), r = static_cast<int>(rng() % n);
                if (l > r) std::swap(l, r);
                long long s = std::accumulate(a.begin() + l, a.begin() + r + 1, 0LL);
                CHECK(f.range_sum(l, r) == s);
            }
        }
        CHECK(f.range_sum(5, 4) == 0);
        CHECK(f.prefix(-1) == 0);
        CHECK(throws([&] { f.add(n, 1); }));
        Fenwick empty(0);
        CHECK(empty.size() == 0);
    }

    // segment tree (min and sum) vs naive
    {
        std::mt19937 rng(99);
        const int n = 37;  // non-power-of-two size
        std::vector<int> a(n);
        for (auto& x : a) x = static_cast<int>(rng() % 1000);
        auto mn = [](int x, int y) { return std::min(x, y); };
        SegTree seg(a, mn, std::numeric_limits<int>::max());
        for (int step = 0; step < 500; ++step) {
            int i = static_cast<int>(rng() % n);
            if (step % 3 == 0) {
                a[static_cast<std::size_t>(i)] = static_cast<int>(rng() % 1000);
                seg.set(i, a[static_cast<std::size_t>(i)]);
            }
            int l = static_cast<int>(rng() % (n + 1)), r = static_cast<int>(rng() % (n + 1));
            if (l > r) std::swap(l, r);
            int want = std::numeric_limits<int>::max();
            for (int k = l; k < r; ++k) want = std::min(want, a[static_cast<std::size_t>(k)]);
            CHECK(seg.query(l, r) == want);
        }
        CHECK(throws([&] { seg.set(-1, 0); }));
        SegTree empty(std::vector<int>{}, mn, 0);
        CHECK(empty.query(0, 0) == 0);
    }

    // graphs: BFS, Dijkstra, components
    {
        Graph g(6);
        g.add_edge(0, 1, 4);
        g.add_edge(0, 2, 1);
        g.add_edge(2, 1, 2);
        g.add_edge(1, 3, 1);
        g.add_edge(2, 3, 5);
        g.add_edge(4, 5, 7);
        auto d = dijkstra(g, 0);
        CHECK(d[0] == 0 && d[1] == 3 && d[2] == 1 && d[3] == 4);
        CHECK(d[4] == INF && d[5] == INF);
        auto b = bfs(g, 0);
        CHECK(b[3] == 2 && b[4] == -1);
        CHECK(count_components(g) == 2);
        Graph self(1);
        CHECK(dijkstra(self, 0)[0] == 0);
        Graph zero_w(3, true);
        zero_w.add_edge(0, 1, 0);
        zero_w.add_edge(1, 2, 0);
        CHECK(dijkstra(zero_w, 2)[0] == INF);  // directed: no way back
        CHECK(throws([&] { g.add_edge(0, 9); }));
        CHECK(throws([&] { g.add_edge(0, 1, -1); }));
        CHECK(throws([&] { bfs(g, 6); }));

        // random Dijkstra vs Bellman-Ford
        std::mt19937 rng(2024);
        for (int trial = 0; trial < 60; ++trial) {
            int n = 1 + static_cast<int>(rng() % 15);
            Graph rg(n, trial % 2 == 0);
            struct E { int u, v; long long w; };
            std::vector<E> edges;
            int m = static_cast<int>(rng() % 40);
            for (int k = 0; k < m; ++k) {
                int u = static_cast<int>(rng() % n), v = static_cast<int>(rng() % n);
                long long w = static_cast<long long>(rng() % 20);
                rg.add_edge(u, v, w);
                edges.push_back({u, v, w});
            }
            auto dd = dijkstra(rg, 0);
            std::vector<long long> bf(static_cast<std::size_t>(n), INF);
            bf[0] = 0;
            for (int it = 0; it < n; ++it)
                for (auto e : edges) {
                    if (bf[static_cast<std::size_t>(e.u)] + e.w < bf[static_cast<std::size_t>(e.v)]) bf[static_cast<std::size_t>(e.v)] = bf[static_cast<std::size_t>(e.u)] + e.w;
                    if (trial % 2 && bf[static_cast<std::size_t>(e.v)] + e.w < bf[static_cast<std::size_t>(e.u)]) bf[static_cast<std::size_t>(e.u)] = bf[static_cast<std::size_t>(e.v)] + e.w;
                }
            CHECK(dd == bf);
        }
    }

    // dynamic programming
    {
        CHECK(knapsack_01({2, 3, 4, 5}, {3, 4, 5, 6}, 5) == 7);
        CHECK(knapsack_01({}, {}, 10) == 0);
        CHECK(knapsack_01({1}, {5}, 0) == 0);
        CHECK(knapsack_01({0, 0}, {5, 7}, 0) == 12);
        CHECK(knapsack_01({1, 1}, {1000000000, 1000000000}, 2) == 2000000000LL);
        CHECK(throws([] { knapsack_01({1}, {1, 2}, 3); }));
        CHECK(lis_length(std::vector<int>{10, 9, 2, 5, 3, 7, 101, 18}) == 4);
        CHECK(lis_length(std::vector<int>{}) == 0);
        CHECK(lis_length(std::vector<int>{3, 3, 3}) == 1);
        CHECK(coin_change_min({1, 3, 4}, 6) == 2);
        CHECK(coin_change_min({2}, 3) == -1);
        CHECK(coin_change_min({2}, 0) == 0);
        CHECK(coin_change_min({5}, -1) == -1);
    }

    std::cout << "puzzle library tests: " << checks << " checks passed\n";
}
