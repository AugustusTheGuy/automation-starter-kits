// Unit tests for the puzzle library, including edge cases and randomised
// cross-checks against brute-force implementations. No test framework needed.
#include <algorithm>
#include <cstdlib>
#include <exception>
#include <iomanip>
#include <iostream>
#include <limits>
#include <numeric>
#include <random>
#include <sstream>
#include <stdexcept>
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

// True if f throws an E. Any other exception escapes and fails the run.
template <class E = std::exception, class F>
static bool throws(F f) {
    try {
        f();
    } catch (const E&) {
        return true;
    }
    return false;
}

// Uniform value in [lo, hi]. The slight modulo bias does not matter here, and unlike
// std::uniform_int_distribution the sequence is the same with every standard library.
static int pick(std::mt19937& rng, int lo, int hi) {
    return lo + static_cast<int>(rng() % static_cast<unsigned>(hi - lo + 1));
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
    CHECK(checked_mul<long long>(LLMIN, 1) == LLMIN);
    CHECK(checked_mul<long long>(-1, LLMAX) == -LLMAX);
    // Every 8-bit pair, compared with the exact result in int.
    {
        bool add_ok = true, mul_ok = true;
        const auto fits = [](int x) { return x >= -128 && x <= 127; };
        for (int a = -128; a <= 127; ++a)
            for (int b = -128; b <= 127; ++b) {
                const auto x = static_cast<signed char>(a), y = static_cast<signed char>(b);
                const auto sum = checked_add(x, y), product = checked_mul(x, y);
                add_ok = add_ok && sum.has_value() == fits(a + b) && (!sum || *sum == a + b);
                mul_ok = mul_ok && product.has_value() == fits(a * b) && (!product || *product == a * b);
            }
        CHECK(add_ok);
        CHECK(mul_ok);
    }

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
    CHECK(!Reader::parse_int<int>("--1"));
    CHECK(!Reader::parse_int<int>("+-1"));
    CHECK(Reader::parse_int<int>("-0") == 0);
    CHECK(Reader::parse_int<int>("0000000000000042") == 42);
    CHECK(!Reader::parse_int<long long>("-9223372036854775809"));
    {
        bool ok = true;  // every value around the 8-bit range
        for (int v = -300; v <= 300; ++v) {
            const auto parsed = Reader::parse_int<signed char>(std::to_string(v));
            ok = ok && parsed.has_value() == (v >= -128 && v <= 127) && (!parsed || *parsed == v);
        }
        CHECK(ok);
    }
    {
        std::istringstream ss("  7\n-3 abc ");
        Reader r(ss);
        CHECK(r.need_int<int>() == 7);
        CHECK(r.need_int<long long>() == -3);
        CHECK(throws<std::runtime_error>([&] { r.need_int<int>(); }));  // "abc"
        CHECK(throws<std::runtime_error>([&] { r.need_int<int>(); }));  // end of input
    }
    {
        std::istringstream ss("1 5 6 end");
        Reader r(ss);
        CHECK(r.need_int<int>(1, 5) == 1);
        CHECK(r.need_int<int>(1, 5) == 5);
        CHECK(throws<std::runtime_error>([&] { r.need_int<int>(1, 5); }));
        CHECK(throws<std::runtime_error>([&] { r.need_end(); }));
        r.need_end();  // only whitespace is left, so this must not throw
    }
    {
        std::istringstream ss("\xff\xfe");  // bytes that would compare equal to EOF as signed char
        std::string tok;
        Reader r(ss);
        CHECK(r.read_token(tok) && tok == "\xff\xfe");
        CHECK(!r.read_token(tok));
    }
    {
        std::istringstream ss;
        std::ostringstream tied;
        ss.tie(&tied);
        ss >> std::hex;
        const auto flags = ss.flags();
        {
            StreamGuard g(ss);
            CHECK(ss.tie() == nullptr);
            ss >> std::dec;
        }
        CHECK(ss.tie() == &tied);
        CHECK(ss.flags() == flags);
    }

    // binary search on half-open ranges
    CHECK(first_true<int>(0, 10, [](int x) { return x >= 4; }) == 4);
    CHECK(first_true<int>(0, 10, [](int) { return false; }) == 10);
    CHECK(first_true<int>(0, 10, [](int) { return true; }) == 0);
    CHECK(first_true<int>(5, 5, [](int) { return true; }) == 5);
    CHECK(throws<std::invalid_argument>([] { first_true<int>(1, 0, [](int) { return true; }); }));
    CHECK(last_true<int>(1, 11, [](int x) { return x <= 6; }) == 6);
    CHECK(!last_true<int>(1, 11, [](int) { return false; }));
    CHECK(last_true<int>(1, 11, [](int) { return true; }) == 10);
    CHECK(!last_true<int>(3, 3, [](int) { return true; }));
    // The whole 64-bit range: hi - lo does not fit the type.
    for (const long long at : {LLMIN, LLMIN + 1, -1LL, 0LL, 5LL, LLMAX - 1, LLMAX}) {
        CHECK(first_true<long long>(LLMIN, LLMAX, [at](long long x) { return x >= at; }) == at);
        CHECK(last_true<long long>(LLMIN, LLMAX, [at](long long x) { return x < at; }) ==
              (at == LLMIN ? std::nullopt : std::optional(at - 1)));
    }
    static_assert(first_true<int>(0, 100, [](int x) { return x * x >= 50; }) == 8);
    {
        std::vector<int> a{1, 2, 2, 5};
        CHECK(lower_bound_index(a, 2) == 1);
        CHECK(upper_bound_index(a, 2) == 3);
        CHECK(lower_bound_index(a, 9) == 4);
        std::vector<int> empty;
        CHECK(lower_bound_index(empty, 1) == 0);
    }

    // two pointers vs brute force, with small values and values up to 1e18
    {
        std::mt19937_64 rng(12345);
        const auto pick64 = [&rng](long long limit) {
            return static_cast<long long>(rng() % static_cast<unsigned long long>(2 * limit + 1)) - limit;
        };
        for (int trial = 0; trial < 300; ++trial) {
            const bool big = trial % 2 == 0;
            std::vector<long long> a(rng() % 12);
            for (auto& x : a) x = pick64(big ? 1'000'000'000'000'000'000 : 10);
            const long long limit = pick64(big ? 1'000'000'000'000'000'000 : 15);
            long long brute = 0;
            for (std::size_t i = 0; i < a.size(); ++i)
                for (std::size_t j = i + 1; j < a.size(); ++j) brute += a[i] <= limit - a[j];  // cannot overflow
            std::sort(a.begin(), a.end());
            CHECK(count_pairs_sum_at_most(a, limit) == brute);
        }
        CHECK(count_pairs_sum_at_most({}, 5) == 0);
        CHECK(count_pairs_sum_at_most({1}, 5) == 0);
        // Sums that overflow 64 bits in both directions.
        CHECK(count_pairs_sum_at_most({LLMAX, LLMAX}, LLMAX) == 0);
        CHECK(count_pairs_sum_at_most({LLMIN, LLMIN}, LLMIN) == 1);
        CHECK(count_pairs_sum_at_most({LLMIN, LLMIN, LLMAX, LLMAX}, -1) == 5);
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
        CHECK(throws<std::invalid_argument>([] { DSU bad(-1); }));
        DSU zero(0);
        CHECK(zero.components() == 0);
    }
    // union-find vs relabelling every member of a group
    {
        std::mt19937 rng(31);
        const int n = 40;
        DSU d(n);
        std::vector<int> label(idx(n));
        std::iota(label.begin(), label.end(), 0);
        for (int step = 0; step < 200; ++step) {
            const int a = pick(rng, 0, n - 1), b = pick(rng, 0, n - 1);
            const int la = label[idx(a)], lb = label[idx(b)];
            if (step % 5 == 0) {
                CHECK(d.unite(a, b) == (la != lb));
                std::replace(label.begin(), label.end(), la, lb);
            }
            CHECK(d.same(a, b) == (label[idx(a)] == label[idx(b)]));
            CHECK(d.size_of(a) == std::count(label.begin(), label.end(), label[idx(a)]));
        }
    }

    // Fenwick vs naive, for every size up to 20 (both constructors)
    {
        std::mt19937 rng(7);
        for (int n = 0; n <= 20; ++n) {
            std::vector<long long> a(idx(n));
            for (auto& x : a) x = pick(rng, -50, 50);
            Fenwick built(a), grown(n);
            for (int i = 0; i < n; ++i) grown.add(i, a[idx(i)]);
            for (int round = 0; round < 2; ++round) {
                for (int l = 0; l < n; ++l)
                    for (int r = l; r < n; ++r) {
                        const long long want = std::accumulate(a.begin() + l, a.begin() + r + 1, 0LL);
                        CHECK(built.range_sum(l, r) == want);
                        CHECK(grown.range_sum(l, r) == want);
                    }
                if (n == 0) break;
                const int i = pick(rng, 0, n - 1);
                a[idx(i)] += 1000;
                built.add(i, 1000);
                grown.add(i, 1000);
            }
            CHECK(built.size() == n && built.prefix(-1) == 0);
            CHECK(built.range_sum(5, 4) == 0);
            CHECK(throws<std::out_of_range>([&] { built.add(n, 1); }));
            CHECK(throws<std::out_of_range>([&] { built.add(-1, 1); }));
            CHECK(throws<std::out_of_range>([&] { built.prefix(n); }));
            CHECK(throws<std::out_of_range>([&] { built.range_sum(0, n); }));
        }
        CHECK(throws<std::invalid_argument>([] { Fenwick bad(-1); }));
    }

    // segment tree with a non-commutative operation (string concatenation), so that a wrong
    // combination order fails, for every range of every size up to 20
    {
        const auto concat = [](const std::string& x, const std::string& y) { return x + y; };
        for (int n = 0; n <= 20; ++n) {
            std::vector<std::string> a;
            for (int i = 0; i < n; ++i) a.push_back(std::string(1, static_cast<char>('a' + i)));
            SegTree seg(a, concat, std::string());
            for (int round = 0; round < 2; ++round) {
                for (int l = 0; l <= n; ++l)
                    for (int r = l; r <= n; ++r)
                        CHECK(seg.query(l, r) == std::accumulate(a.begin() + l, a.begin() + r, std::string()));
                if (n == 0) break;
                a[idx(n / 2)] = "XY";
                seg.set(n / 2, "XY");
            }
            CHECK(seg.size() == n);
            CHECK(throws<std::out_of_range>([&] { seg.set(-1, ""); }));
            CHECK(throws<std::out_of_range>([&] { seg.set(n, ""); }));
            CHECK(throws<std::out_of_range>([&] { seg.query(0, n + 1); }));
            CHECK(throws<std::out_of_range>([&] { seg.query(-1, 0); }));
            CHECK(throws<std::out_of_range>([&] { seg.query(1, 0); }));
        }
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
        CHECK(throws<std::out_of_range>([&] { bfs(g, 6); }));
        CHECK(throws<std::out_of_range>([&] { dijkstra(g, -1); }));
        CHECK(throws<std::out_of_range>([&] { g.neighbors(6); }));

        // Weights near the 64-bit limit.
        Graph heavy(4, true);
        heavy.add_edge(0, 1, LLMAX - 1);
        CHECK(dijkstra(heavy, 0)[1] == LLMAX - 1);  // the largest representable distance
        Graph at_limit(2, true);
        at_limit.add_edge(0, 1, LLMAX);  // exactly INF: reachable, so it must not be reported as unreachable
        CHECK(throws<std::overflow_error>([&] { dijkstra(at_limit, 0); }));
        heavy.add_edge(1, 2, LLMAX);
        CHECK(throws<std::overflow_error>([&] { dijkstra(heavy, 0); }));  // 2 is reachable, but too far
        heavy.add_edge(0, 2, 7);
        CHECK(dijkstra(heavy, 0)[2] == 7);  // the overflowing detour is not the shortest path
        CHECK(dijkstra(heavy, 0)[3] == INF);

        // random graphs: Dijkstra vs Bellman-Ford, and BFS vs the same with unit weights
        std::mt19937 rng(2024);
        for (int trial = 0; trial < 60; ++trial) {
            struct Arc { int u, v; long long w; };
            const bool directed = trial % 2 == 0;
            const int n = pick(rng, 1, 15);
            Graph rg(n, directed);
            std::vector<Arc> arcs;
            for (int k = pick(rng, 0, 40); k > 0; --k) {
                const Arc e{pick(rng, 0, n - 1), pick(rng, 0, n - 1), pick(rng, 0, 19)};
                rg.add_edge(e.u, e.v, e.w);
                arcs.push_back(e);
                if (!directed) arcs.push_back({e.v, e.u, e.w});
            }
            const auto bellman_ford = [&](bool unit) {
                std::vector<long long> best(idx(n), INF);
                best[0] = 0;
                for (int round = 0; round < n; ++round)
                    for (const Arc& e : arcs)
                        if (best[idx(e.u)] != INF) best[idx(e.v)] = std::min(best[idx(e.v)], best[idx(e.u)] + (unit ? 1 : e.w));
                return best;
            };
            CHECK(dijkstra(rg, 0) == bellman_ford(false));
            const auto hops = bfs(rg, 0);
            const auto want = bellman_ford(true);
            for (int v = 0; v < n; ++v) CHECK(hops[idx(v)] == (want[idx(v)] == INF ? -1 : want[idx(v)]));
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
        CHECK(coin_change_min({0, -3, 2}, 4) == 2);
        CHECK(throws<std::invalid_argument>([] { coin_change_min({1}, 50'000'001); }));
        CHECK(throws<std::invalid_argument>([] { knapsack_01({-1}, {1}, 3); }));
        CHECK(throws<std::invalid_argument>([] { knapsack_01({1}, {1}, -1); }));
        CHECK(knapsack_01({1, 1}, {-5, 3}, 2) == 3);  // items with negative value are left out
        CHECK(knapsack_01({1, 1}, {LLMAX - 1, 1}, 2) == LLMAX);
        CHECK(knapsack_01({1, 1}, {LLMAX, LLMAX}, 1) == LLMAX);
        CHECK(throws<std::overflow_error>([] { knapsack_01({1, 1}, {LLMAX, 1}, 2); }));
    }
    // knapsack and LIS vs every subset, coin change vs a set of reachable sums
    {
        std::mt19937 rng(5);
        for (int trial = 0; trial < 80; ++trial) {
            const int n = pick(rng, 0, 9), capacity = pick(rng, 0, 20);
            std::vector<long long> w(idx(n)), v(idx(n));
            for (auto& x : w) x = pick(rng, 0, 9);
            for (auto& x : v) x = pick(rng, 0, 9);
            long long best = 0;
            int longest = 0;
            for (unsigned mask = 0; mask < (1U << n); ++mask) {
                long long weight = 0, value = 0;
                int length = 0;
                std::optional<long long> last;
                bool increasing = true;
                for (int i = 0; i < n; ++i)
                    if (mask >> i & 1U) {
                        weight += w[idx(i)];
                        value += v[idx(i)];
                        increasing = increasing && (!last || *last < v[idx(i)]);
                        last = v[idx(i)];
                        ++length;
                    }
                if (weight <= capacity) best = std::max(best, value);
                if (increasing) longest = std::max(longest, length);
            }
            CHECK(knapsack_01(w, v, capacity) == best);
            CHECK(lis_length(v) == longest);

            const std::vector<long long> coins{pick(rng, 1, 9), pick(rng, 1, 9)};
            const int amount = pick(rng, 0, 40);
            std::optional<long long> fewest;
            for (long long i = 0; i * coins[0] <= amount; ++i)
                if (const long long rest = amount - i * coins[0]; rest % coins[1] == 0)
                    fewest = std::min(fewest.value_or(LLMAX), i + rest / coins[1]);
            CHECK(coin_change_min(coins, amount) == fewest.value_or(-1));
        }
    }

    std::cout << "puzzle library tests: " << checks << " checks passed\n";
}
