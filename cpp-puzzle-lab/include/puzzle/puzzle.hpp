// cpp-puzzle-lab — reusable contest-style library (header-only, C++20, no dependencies).
#pragma once

#include <algorithm>
#include <concepts>
#include <cstddef>
#include <cstdint>
#include <istream>
#include <limits>
#include <optional>
#include <ostream>
#include <queue>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

namespace puzzle {

// ---------------------------------------------------------------- concepts
template <class T>
concept Integer = std::integral<T> && !std::same_as<std::remove_cv_t<T>, bool>;

template <class T>
concept SignedInteger = Integer<T> && std::signed_integral<T>;

template <class F, class T>
concept IndexPredicate = Integer<T> && std::predicate<F, T>;

// ------------------------------------------------------- checked arithmetic
// Return std::nullopt instead of invoking undefined behaviour on overflow.
template <SignedInteger T>
constexpr std::optional<T> checked_add(T a, T b) noexcept {
    if ((b > 0 && a > std::numeric_limits<T>::max() - b) ||
        (b < 0 && a < std::numeric_limits<T>::min() - b))
        return std::nullopt;
    return static_cast<T>(a + b);
}

template <SignedInteger T>
constexpr std::optional<T> checked_mul(T a, T b) noexcept {
    if (a == 0 || b == 0) return T{0};
    bool ov;
    if (a > 0) ov = b > 0 ? a > std::numeric_limits<T>::max() / b : b < std::numeric_limits<T>::min() / a;
    else ov = b > 0 ? a < std::numeric_limits<T>::min() / b : a < std::numeric_limits<T>::max() / b;
    if (ov) return std::nullopt;
    return static_cast<T>(a * b);
}

// ------------------------------------------------------------- fast I/O
// RAII: restores the stream's tie and flags on destruction.
class StreamGuard {
public:
    explicit StreamGuard(std::ios& s) : s_(s), tie_(s.tie(nullptr)), flags_(s.flags()) {
        std::ios::sync_with_stdio(false);
    }
    StreamGuard(const StreamGuard&) = delete;
    StreamGuard& operator=(const StreamGuard&) = delete;
    StreamGuard(StreamGuard&&) = delete;
    StreamGuard& operator=(StreamGuard&&) = delete;
    ~StreamGuard() {
        s_.tie(tie_);
        s_.flags(flags_);
    }

private:
    std::ios& s_;
    std::ostream* tie_;
    std::ios::fmtflags flags_;
};

// Token reader. Integers are parsed by hand with overflow detection, so a value
// that does not fit the requested type is reported instead of wrapping.
class Reader {
public:
    explicit Reader(std::istream& in) : in_(in) {}

    // Returns false at end of input.
    bool read_token(std::string& out) {
        out.clear();
        int c = in_.get();
        while (c != EOF && is_space(c)) c = in_.get();
        if (c == EOF) return false;
        while (c != EOF && !is_space(c)) {
            out.push_back(static_cast<char>(c));
            c = in_.get();
        }
        return true;
    }

    // Throws std::runtime_error on malformed input (missing/invalid/out-of-range token).
    template <SignedInteger T>
    T need_int() {
        std::string tok;
        if (!read_token(tok)) throw std::runtime_error("unexpected end of input");
        auto v = parse_int<T>(tok);
        if (!v) throw std::runtime_error("invalid integer token: " + tok);
        return *v;
    }

    template <SignedInteger T>
    static std::optional<T> parse_int(const std::string& tok) noexcept {
        if (tok.empty()) return std::nullopt;
        std::size_t i = 0;
        bool neg = false;
        if (tok[0] == '+' || tok[0] == '-') {
            neg = tok[0] == '-';
            i = 1;
            if (tok.size() == 1) return std::nullopt;
        }
        using U = std::make_unsigned_t<T>;
        const U limit = neg ? static_cast<U>(-(std::numeric_limits<T>::min() + 1)) + 1u
                            : static_cast<U>(std::numeric_limits<T>::max());
        U acc = 0;
        for (; i < tok.size(); ++i) {
            char ch = tok[i];
            if (ch < '0' || ch > '9') return std::nullopt;
            U d = static_cast<U>(ch - '0');
            if (acc > (limit - d) / 10u) return std::nullopt;  // would overflow
            acc = static_cast<U>(acc * 10u + d);
        }
        if (!neg) return static_cast<T>(acc);
        if (acc == limit) return std::numeric_limits<T>::min();
        return static_cast<T>(-static_cast<T>(acc));
    }

private:
    static bool is_space(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    std::istream& in_;
};

// ------------------------------------------------------------ binary search
// Smallest x in [lo, hi] for which pred(x) is true, or hi + 1 if none.
// Requires pred monotonic (false...false true...true). The midpoint is computed
// without overflow for any signed index type.
template <SignedInteger T, class F>
    requires IndexPredicate<F, T>
constexpr T first_true(T lo, T hi, F pred) {
    T answer = hi;
    bool found = false;
    while (lo <= hi) {
        T mid = lo + (hi - lo) / 2;
        if (pred(mid)) {
            answer = mid;
            found = true;
            if (mid == std::numeric_limits<T>::min()) break;
            hi = mid - 1;
        } else {
            if (mid == std::numeric_limits<T>::max()) break;
            lo = mid + 1;
        }
    }
    if (found) return answer;
    return hi == std::numeric_limits<T>::max() ? hi : static_cast<T>(hi + 1);
}

// Largest x in [lo, hi] for which pred(x) is true, or lo - 1 if none.
// Requires pred monotonic (true...true false...false). Caller must ensure lo > min.
template <SignedInteger T, class F>
    requires IndexPredicate<F, T>
constexpr T last_true(T lo, T hi, F pred) {
    while (lo <= hi) {
        T mid = lo + (hi - lo) / 2;
        if (pred(mid)) lo = mid + 1;
        else hi = mid - 1;
    }
    return hi;
}

template <class T>
std::ptrdiff_t lower_bound_index(const std::vector<T>& a, const T& x) {
    return std::lower_bound(a.begin(), a.end(), x) - a.begin();
}
template <class T>
std::ptrdiff_t upper_bound_index(const std::vector<T>& a, const T& x) {
    return std::upper_bound(a.begin(), a.end(), x) - a.begin();
}

// -------------------------------------------------------------- two pointers
// Count pairs (i, j), i < j, with a[i] + a[j] <= limit in a non-decreasing array.
// O(n). The count is long long and cannot overflow for n < 2^32.
inline long long count_pairs_sum_at_most(const std::vector<long long>& a, long long limit) {
    long long count = 0;
    if (a.size() < 2) return 0;
    std::size_t i = 0, j = a.size() - 1;
    while (i < j) {
        auto s = checked_add(a[i], a[j]);
        bool ok = s ? *s <= limit : a[j] < 0;  // overflow means a hugely positive sum
        if (ok) {
            count += static_cast<long long>(j - i);
            ++i;
        } else {
            --j;
        }
    }
    return count;
}

// ---------------------------------------------------------------- union-find
// Disjoint set union with union by size and path halving.
class DSU {
public:
    explicit DSU(int n) {
        if (n < 0) throw std::invalid_argument("DSU size must be non-negative");
        parent_.resize(static_cast<std::size_t>(n));
        for (int i = 0; i < n; ++i) parent_[static_cast<std::size_t>(i)] = i;
        size_.assign(static_cast<std::size_t>(n), 1);
        comps_ = n;
    }

    int find(int x) {
        check(x);
        while (parent_[x] != x) {
            parent_[x] = parent_[parent_[x]];
            x = parent_[x];
        }
        return x;
    }
    // Returns true if a merge happened.
    bool unite(int a, int b) {
        a = find(a);
        b = find(b);
        if (a == b) return false;
        if (size_[a] < size_[b]) std::swap(a, b);
        parent_[b] = a;
        size_[a] += size_[b];
        --comps_;
        return true;
    }
    bool same(int a, int b) { return find(a) == find(b); }
    int size_of(int x) { return size_[static_cast<std::size_t>(find(x))]; }
    int components() const noexcept { return comps_; }
    int size() const noexcept { return static_cast<int>(parent_.size()); }

private:
    void check(int x) const {
        if (x < 0 || x >= size()) throw std::out_of_range("DSU index out of range");
    }
    std::vector<int> parent_;
    std::vector<int> size_;
    int comps_ = 0;
};

// -------------------------------------------------------------- Fenwick tree
// Binary indexed tree over 0-based indices: point add, prefix sum, range sum. O(log n).
class Fenwick {
public:
    explicit Fenwick(int n) : n_(n) {
        if (n < 0) throw std::invalid_argument("Fenwick size must be non-negative");
        t_.assign(static_cast<std::size_t>(n) + 1, 0);
    }

    explicit Fenwick(const std::vector<long long>& a) : Fenwick(static_cast<int>(a.size())) {
        for (int i = 1; i <= n_; ++i) {  // O(n) construction
            t_[static_cast<std::size_t>(i)] += a[static_cast<std::size_t>(i - 1)];
            int j = i + (i & -i);
            if (j <= n_) t_[static_cast<std::size_t>(j)] += t_[static_cast<std::size_t>(i)];
        }
    }

    void add(int i, long long delta) {
        check_index(i);
        for (int x = i + 1; x <= n_; x += x & -x) t_[static_cast<std::size_t>(x)] += delta;
    }
    // Sum of a[0..i], inclusive; prefix(-1) == 0.
    long long prefix(int i) const {
        if (i < -1 || i >= n_) throw std::out_of_range("Fenwick prefix index");
        long long s = 0;
        for (int x = i + 1; x > 0; x -= x & -x) s += t_[static_cast<std::size_t>(x)];
        return s;
    }
    // Sum of a[l..r], inclusive. Empty range (l > r) sums to 0.
    long long range_sum(int l, int r) const {
        if (l > r) return 0;
        check_index(l);
        check_index(r);
        return prefix(r) - prefix(l - 1);
    }
    int size() const noexcept { return n_; }

private:
    void check_index(int i) const {
        if (i < 0 || i >= n_) throw std::out_of_range("Fenwick index out of range");
    }
    int n_;
    std::vector<long long> t_;
};

// ------------------------------------------------------------- segment tree
// Iterative segment tree for range queries over a monoid (associative op + identity).
template <class T, class Op>
    requires std::is_invocable_r_v<T, Op, const T&, const T&>
class SegTree {
public:
    SegTree(std::vector<T> a, Op op, T identity)
        : n_(static_cast<int>(a.size())), op_(std::move(op)), id_(std::move(identity)), t_(2 * a.size(), id_) {
        for (int i = 0; i < n_; ++i) t_[static_cast<std::size_t>(n_ + i)] = std::move(a[static_cast<std::size_t>(i)]);
        for (int i = n_ - 1; i > 0; --i)
            t_[static_cast<std::size_t>(i)] = op_(t_[static_cast<std::size_t>(2 * i)], t_[static_cast<std::size_t>(2 * i + 1)]);
    }
    void set(int i, T v) {
        if (i < 0 || i >= n_) throw std::out_of_range("SegTree index out of range");
        std::size_t x = static_cast<std::size_t>(i + n_);
        t_[x] = std::move(v);
        for (x /= 2; x > 0; x /= 2) t_[x] = op_(t_[2 * x], t_[2 * x + 1]);
    }
    // Query on the half-open range [l, r). Empty ranges return the identity.
    T query(int l, int r) const {
        l = std::max(l, 0);
        r = std::min(r, n_);
        T left = id_, right = id_;
        long long L = static_cast<long long>(l) + n_, R = static_cast<long long>(r) + n_;
        for (; L < R; L /= 2, R /= 2) {
            if (L & 1) left = op_(left, t_[static_cast<std::size_t>(L++)]);
            if (R & 1) right = op_(t_[static_cast<std::size_t>(--R)], right);
        }
        return op_(left, right);
    }
    int size() const noexcept { return n_; }

private:
    int n_;
    Op op_;
    T id_;
    std::vector<T> t_;
};

template <class T, class Op>
SegTree(std::vector<T>, Op, T) -> SegTree<T, Op>;

// ------------------------------------------------------------------- graphs
struct Edge {
    int to;
    long long w;
};

// Adjacency-list graph with checked vertex ids and non-negative weights.
class Graph {
public:
    explicit Graph(int n, bool directed = false) : directed_(directed) {
        if (n < 0) throw std::invalid_argument("Graph size must be non-negative");
        adj_.resize(static_cast<std::size_t>(n));
    }

    void add_edge(int u, int v, long long w = 1) {
        check(u);
        check(v);
        if (w < 0) throw std::invalid_argument("negative edge weight");
        adj_[static_cast<std::size_t>(u)].push_back({v, w});
        if (!directed_) adj_[static_cast<std::size_t>(v)].push_back({u, w});
    }
    int size() const noexcept { return static_cast<int>(adj_.size()); }
    const std::vector<Edge>& neighbors(int u) const { return adj_[static_cast<std::size_t>(u)]; }

private:
    void check(int u) const {
        if (u < 0 || u >= size()) throw std::out_of_range("Graph vertex out of range");
    }
    std::vector<std::vector<Edge>> adj_;
    bool directed_;
};

inline constexpr long long INF = std::numeric_limits<long long>::max() / 4;

// BFS distances (edge count) on an unweighted graph; -1 = unreachable. O(V + E).
inline std::vector<int> bfs(const Graph& g, int src) {
    if (src < 0 || src >= g.size()) throw std::out_of_range("bfs source out of range");
    std::vector<int> d(static_cast<std::size_t>(g.size()), -1);
    std::queue<int> q;
    d[static_cast<std::size_t>(src)] = 0;
    q.push(src);
    while (!q.empty()) {
        int u = q.front();
        q.pop();
        for (const auto& e : g.neighbors(u))
            if (d[static_cast<std::size_t>(e.to)] < 0) {
                d[static_cast<std::size_t>(e.to)] = d[static_cast<std::size_t>(u)] + 1;
                q.push(e.to);
            }
    }
    return d;
}

// Dijkstra for non-negative weights; INF = unreachable. O((V + E) log V).
inline std::vector<long long> dijkstra(const Graph& g, int src) {
    if (src < 0 || src >= g.size()) throw std::out_of_range("dijkstra source out of range");
    std::vector<long long> d(static_cast<std::size_t>(g.size()), INF);
    using P = std::pair<long long, int>;
    std::priority_queue<P, std::vector<P>, std::greater<P>> pq;
    d[static_cast<std::size_t>(src)] = 0;
    pq.push({0, src});
    while (!pq.empty()) {
        auto [du, u] = pq.top();
        pq.pop();
        if (du != d[static_cast<std::size_t>(u)]) continue;  // stale entry
        for (const auto& e : g.neighbors(u)) {
            long long nd = du + e.w;  // safe: non-negative weights with INF/4 headroom
            if (nd < d[static_cast<std::size_t>(e.to)]) {
                d[static_cast<std::size_t>(e.to)] = nd;
                pq.push({nd, e.to});
            }
        }
    }
    return d;
}

// Connected components of the graph (edges treated as undirected).
inline int count_components(const Graph& g) {
    DSU d(g.size());
    for (int u = 0; u < g.size(); ++u)
        for (const auto& e : g.neighbors(u)) d.unite(u, e.to);
    return d.components();
}

// -------------------------------------------------------- dynamic programming
// 0/1 knapsack: max value with total weight <= capacity. O(n * capacity) time, O(capacity) space.
inline long long knapsack_01(const std::vector<long long>& w, const std::vector<long long>& v, long long capacity) {
    if (w.size() != v.size()) throw std::invalid_argument("knapsack: size mismatch");
    if (capacity < 0) throw std::invalid_argument("knapsack: negative capacity");
    if (capacity > 50'000'000) throw std::invalid_argument("knapsack: capacity too large");
    std::vector<long long> dp(static_cast<std::size_t>(capacity) + 1, 0);
    for (std::size_t i = 0; i < w.size(); ++i) {
        if (w[i] < 0) throw std::invalid_argument("knapsack: negative weight");
        if (w[i] > capacity) continue;
        for (long long c = capacity; c >= w[i]; --c) {
            std::size_t ci = static_cast<std::size_t>(c), pi = static_cast<std::size_t>(c - w[i]);
            dp[ci] = std::max(dp[ci], dp[pi] + v[i]);
        }
    }
    return dp[static_cast<std::size_t>(capacity)];
}

// Length of the longest strictly increasing subsequence. O(n log n).
template <class T>
int lis_length(const std::vector<T>& a) {
    std::vector<T> tails;
    for (const auto& x : a) {
        auto it = std::lower_bound(tails.begin(), tails.end(), x);
        if (it == tails.end()) tails.push_back(x);
        else *it = x;
    }
    return static_cast<int>(tails.size());
}

// Minimum number of coins to make exactly 'amount' (unlimited supply). -1 if impossible.
inline long long coin_change_min(const std::vector<long long>& coins, long long amount) {
    if (amount < 0) return -1;
    if (amount > 50'000'000) throw std::invalid_argument("coin change: amount too large");
    constexpr long long UNREACH = std::numeric_limits<long long>::max() / 2;
    std::vector<long long> dp(static_cast<std::size_t>(amount) + 1, UNREACH);
    dp[0] = 0;
    for (long long a = 1; a <= amount; ++a)
        for (long long c : coins)
            if (c > 0 && c <= a) {
                long long prev = dp[static_cast<std::size_t>(a - c)];
                if (prev + 1 < dp[static_cast<std::size_t>(a)]) dp[static_cast<std::size_t>(a)] = prev + 1;
            }
    long long r = dp[static_cast<std::size_t>(amount)];
    return r >= UNREACH ? -1 : r;
}

}  // namespace puzzle
